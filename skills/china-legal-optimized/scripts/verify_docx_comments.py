#!/usr/bin/env python3
"""Verify OOXML .docx contract integrity after native comment / redline review.

Pure Python 3.9+ stdlib (zipfile + xml.parsers.expat + xml.etree.ElementTree + hashlib).
Exit codes:
  0: Verification passed
  1: Integrity or comment-anchor violation detected
  2: Invalid input, missing/corrupt/encrypted .docx, duplicate/unsafe zip entry,
     oversized XML part, DTD/entity payload, or malformed XML (fail-closed)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
import xml.parsers.expat as expat
import zipfile
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W_PREFIX = f"{{{W_NS}}}"
MAX_XML_BYTES = 50 * 1024 * 1024  # 50 MiB single-entry decompression guard
MAX_TOTAL_XML_BYTES = 64 * 1024 * 1024  # 64 MiB cumulative XML decompression guard per archive
HEADER_FOOTER_RE = re.compile(r"^word/(?:header|footer)\d*\.xml$")
EXTRA_STORY_PARTS = ("word/footnotes.xml", "word/endnotes.xml")
FORBIDDEN_XML_DECL_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)


class DocxInputError(ValueError):
    """Raised when an input file cannot be safely opened or parsed as OOXML .docx."""


def w_tag(local: str) -> str:
    """Return Clark-notated WordprocessingML tag."""
    return f"{W_PREFIX}{local}"


def validate_zip_entries(zf: zipfile.ZipFile, archive_name: str) -> None:
    """Fail-closed check against duplicate entries, path traversal, and encrypted entries."""
    seen_raw: Set[str] = set()
    seen_lower: Set[str] = set()

    for info in zf.infolist():
        name = info.filename
        if "\x00" in name:
            raise DocxInputError(f"unsafe NUL byte in zip entry name in {archive_name}: {name!r}")
        if "\\" in name:
            raise DocxInputError(f"unsafe backslash in zip entry name in {archive_name}: {name!r}")
        if name.startswith("/"):
            raise DocxInputError(f"unsafe leading slash in zip entry name in {archive_name}: {name!r}")
        segments = name.split("/")
        if ".." in segments:
            raise DocxInputError(f"path traversal segment '..' in zip entry name in {archive_name}: {name!r}")

        lower_name = name.lower()
        if name in seen_raw or lower_name in seen_lower:
            raise DocxInputError(f"duplicate zip entry detected (archive smuggling) in {archive_name}: {name!r}")
        seen_raw.add(name)
        seen_lower.add(lower_name)

        if info.flag_bits & 0x1:
            raise DocxInputError(f"encrypted zip entry is unsupported in {archive_name}: {name!r}")


def read_zip_member_bounded(
    zf: zipfile.ZipFile,
    member_name: str,
    budget_state: Dict[str, int],
    archive_name: str,
) -> bytes:
    """Read a zip member with per-entry and cumulative uncompressed byte caps."""
    try:
        info = zf.getinfo(member_name)
    except KeyError as exc:
        raise DocxInputError(f"missing zip entry {member_name!r} in {archive_name}") from exc

    if info.file_size > MAX_XML_BYTES:
        raise DocxInputError(
            f"XML entry {member_name!r} exceeds per-entry size guard ({info.file_size} > {MAX_XML_BYTES} bytes)"
        )
    if budget_state["total_xml_bytes"] + info.file_size > MAX_TOTAL_XML_BYTES:
        raise DocxInputError(
            f"cumulative XML bytes in {archive_name} exceed guard ({MAX_TOTAL_XML_BYTES} bytes)"
        )

    chunks: List[bytes] = []
    entry_total = 0
    try:
        with zf.open(info, "r") as stream:
            while True:
                chunk = stream.read(65536)
                if not chunk:
                    break
                entry_total += len(chunk)
                budget_state["total_xml_bytes"] += len(chunk)
                if entry_total > MAX_XML_BYTES:
                    raise DocxInputError(
                        f"XML entry {member_name!r} decompressed size exceeds {MAX_XML_BYTES} bytes"
                    )
                if budget_state["total_xml_bytes"] > MAX_TOTAL_XML_BYTES:
                    raise DocxInputError(
                        f"cumulative XML decompressed size in {archive_name} exceeds {MAX_TOTAL_XML_BYTES} bytes"
                    )
                chunks.append(chunk)
    except (zipfile.BadZipFile, zlib.error, RuntimeError, OSError, EOFError) as exc:
        raise DocxInputError(
            f"corrupt or unreadable zip member {member_name!r} in {archive_name}: {exc}"
        ) from exc

    return b"".join(chunks)


def _reject_dtd_and_entities(data: bytes, label: str) -> None:
    """Fail-closed scan for DOCTYPE / ENTITY declarations before ElementTree parsing."""
    # Fast raw-byte / decoded pre-check (handles UTF-8 and UTF-16 BOM payloads).
    if b"<!doctype" in data.lower() or b"<!entity" in data.lower():
        raise DocxInputError(f"forbidden XML DOCTYPE/ENTITY declaration in {label}")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            decoded_utf16 = data.decode("utf-16", errors="ignore")
        except UnicodeError:
            decoded_utf16 = ""
        if FORBIDDEN_XML_DECL_RE.search(decoded_utf16):
            raise DocxInputError(f"forbidden UTF-16 XML DOCTYPE/ENTITY declaration in {label}")

    parser = expat.ParserCreate()

    def _forbid_doctype(*_args: Any) -> None:
        raise DocxInputError(f"forbidden XML DOCTYPE declaration in {label}")

    def _forbid_entity(*_args: Any) -> None:
        raise DocxInputError(f"forbidden XML ENTITY declaration in {label}")

    def _forbid_unparsed(*_args: Any) -> None:
        raise DocxInputError(f"forbidden XML unparsed entity declaration in {label}")

    def _forbid_notation(*_args: Any) -> None:
        raise DocxInputError(f"forbidden XML notation declaration in {label}")

    def _forbid_external(*_args: Any) -> int:
        raise DocxInputError(f"forbidden XML external entity reference in {label}")

    parser.StartDoctypeDeclHandler = _forbid_doctype
    parser.EntityDeclHandler = _forbid_entity
    parser.UnparsedEntityDeclHandler = _forbid_unparsed
    parser.NotationDeclHandler = _forbid_notation
    parser.ExternalEntityRefHandler = _forbid_external

    try:
        parser.Parse(data, True)
    except DocxInputError:
        raise
    except expat.ExpatError as exc:
        raise DocxInputError(f"malformed XML in {label}: {exc}") from exc


def parse_xml_bytes(data: bytes, label: str) -> ET.Element:
    """Safely parse XML bytes with DTD/entity expansion blocked (Python 3.9+ safe)."""
    _reject_dtd_and_entities(data, label)
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise DocxInputError(f"malformed XML in {label}: {exc}") from exc


def _collect_direct_paragraph_texts(p_elem: ET.Element) -> Tuple[str, str]:
    """Collect direct w:t text and direct w:delText text belonging to this w:p."""
    t_parts: List[str] = []
    del_parts: List[str] = []
    t_tag = w_tag("t")
    del_t_tag = w_tag("delText")
    p_tag = w_tag("p")

    def walk(node: ET.Element) -> None:
        for child in node:
            if child.tag == p_tag:
                # Nested paragraph (e.g., inside textbox) is emitted at its own w:p entry.
                continue
            if child.tag == t_tag and child.text:
                t_parts.append(child.text)
            elif child.tag == del_t_tag and child.text:
                del_parts.append(child.text)
            else:
                walk(child)

    walk(p_elem)
    return "".join(t_parts), "".join(del_parts)


def _sha256_lines(lines: List[str]) -> str:
    """Compute canonical SHA-256 digest for a list of paragraph strings."""
    canonical = json.dumps(lines, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def extract_story_metrics(xml_bytes: bytes, label: str) -> Dict[str, Any]:
    """Extract normalized paragraphs, delText digests, tracked changes, and comment anchors."""
    root = parse_xml_bytes(xml_bytes, label)

    paragraphs: List[str] = []
    del_paragraphs: List[str] = []
    for p_elem in root.iter(w_tag("p")):
        t_str, del_str = _collect_direct_paragraph_texts(p_elem)
        paragraphs.append(t_str)
        del_paragraphs.append(del_str)

    text_sha256 = _sha256_lines(paragraphs)
    del_text_sha256 = _sha256_lines(del_paragraphs)

    ins_count = 0
    del_count = 0
    move_from_count = 0
    move_to_count = 0

    range_starts: List[str] = []
    range_ends: List[str] = []
    comment_refs: List[str] = []
    range_order_errors: List[str] = []
    open_ranges: Set[str] = set()

    id_attr = w_tag("id")
    t_ins = w_tag("ins")
    t_del = w_tag("del")
    t_move_from = w_tag("moveFrom")
    t_move_to = w_tag("moveTo")
    t_range_start = w_tag("commentRangeStart")
    t_range_end = w_tag("commentRangeEnd")
    t_ref = w_tag("commentReference")

    for elem in root.iter():
        tag = elem.tag
        if tag == t_ins:
            ins_count += 1
        elif tag == t_del:
            del_count += 1
        elif tag == t_move_from:
            move_from_count += 1
        elif tag == t_move_to:
            move_to_count += 1
        elif tag == t_range_start:
            cid = elem.attrib.get(id_attr)
            if cid is None or not cid.strip():
                range_order_errors.append(f"{label}: commentRangeStart missing w:id")
            else:
                cid = cid.strip()
                range_starts.append(cid)
                open_ranges.add(cid)
        elif tag == t_range_end:
            cid = elem.attrib.get(id_attr)
            if cid is None or not cid.strip():
                range_order_errors.append(f"{label}: commentRangeEnd missing w:id")
            else:
                cid = cid.strip()
                range_ends.append(cid)
                if cid not in open_ranges:
                    range_order_errors.append(
                        f"{label}: commentRangeEnd w:id={cid!r} appears without matching prior commentRangeStart"
                    )
                else:
                    open_ranges.remove(cid)
        elif tag == t_ref:
            cid = elem.attrib.get(id_attr)
            if cid is None or not cid.strip():
                range_order_errors.append(f"{label}: commentReference missing w:id")
            else:
                comment_refs.append(cid.strip())

    return {
        "paragraphs": paragraphs,
        "del_paragraphs": del_paragraphs,
        "paragraph_count": len(paragraphs),
        "text_sha256": text_sha256,
        "del_text_sha256": del_text_sha256,
        "tracked_changes": {
            "ins": ins_count,
            "del": del_count,
            "moveFrom": move_from_count,
            "moveTo": move_to_count,
        },
        "range_starts": range_starts,
        "range_ends": range_ends,
        "comment_refs": comment_refs,
        "range_order_errors": range_order_errors,
    }


def _find_duplicates(items: List[str]) -> List[str]:
    """Return sorted list of duplicated IDs."""
    seen: Set[str] = set()
    dups: Set[str] = set()
    for item in items:
        if item in seen:
            dups.add(item)
        else:
            seen.add(item)
    return sorted(dups)


def inspect_docx(path: Path) -> Dict[str, Any]:
    """Inspect a .docx archive and return parsed document, headers/footers, extra stories, and comments."""
    if not path.exists() or not path.is_file():
        raise DocxInputError(f"file does not exist or is not a regular file: {path}")
    if path.suffix.lower() != ".docx":
        raise DocxInputError(f"expected a .docx file, got: {path.name}")

    try:
        zf = zipfile.ZipFile(path, "r")
    except (zipfile.BadZipFile, zlib.error, RuntimeError, OSError) as exc:
        raise DocxInputError(f"cannot open .docx zip archive {path.name}: {exc}") from exc

    budget_state = {"total_xml_bytes": 0}
    with zf:
        validate_zip_entries(zf, path.name)
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            raise DocxInputError(f"missing required part 'word/document.xml' in {path.name}")

        doc_metrics = extract_story_metrics(
            read_zip_member_bounded(zf, "word/document.xml", budget_state, path.name),
            f"{path.name}:word/document.xml",
        )

        hf_parts: Dict[str, Dict[str, Any]] = {}
        for part_name in sorted(n for n in names if HEADER_FOOTER_RE.match(n)):
            hf_parts[part_name] = extract_story_metrics(
                read_zip_member_bounded(zf, part_name, budget_state, path.name),
                f"{path.name}:{part_name}",
            )

        extra_parts: Dict[str, Dict[str, Any]] = {}
        for part_name in EXTRA_STORY_PARTS:
            if part_name in names:
                extra_parts[part_name] = extract_story_metrics(
                    read_zip_member_bounded(zf, part_name, budget_state, path.name),
                    f"{path.name}:{part_name}",
                )

        defined_comment_ids: List[str] = []
        comments_xml_errors: List[str] = []
        if "word/comments.xml" in names:
            c_root = parse_xml_bytes(
                read_zip_member_bounded(zf, "word/comments.xml", budget_state, path.name),
                f"{path.name}:word/comments.xml",
            )
            id_attr = w_tag("id")
            for c_elem in c_root.iter(w_tag("comment")):
                cid = c_elem.attrib.get(id_attr)
                if cid is None or not cid.strip():
                    comments_xml_errors.append(f"{path.name}:word/comments.xml: w:comment missing w:id")
                else:
                    defined_comment_ids.append(cid.strip())

    return {
        "document": doc_metrics,
        "headers_footers": hf_parts,
        "extra_stories": extra_parts,
        "defined_comment_ids": defined_comment_ids,
        "comments_xml_errors": comments_xml_errors,
        "total_xml_bytes": budget_state["total_xml_bytes"],
    }


def _snippet(text: str, limit: int = 120) -> str:
    """Truncate long paragraph text for compact diff reporting."""
    if len(text) <= limit:
        return text
    return text[:limit] + "..."


def diff_paragraphs(orig_paras: List[str], rev_paras: List[str]) -> List[Dict[str, Any]]:
    """Return exact paragraph index diffs between original and reviewed paragraph lists."""
    diffs: List[Dict[str, Any]] = []
    max_len = max(len(orig_paras), len(rev_paras))
    for idx in range(max_len):
        orig_txt = orig_paras[idx] if idx < len(orig_paras) else None
        rev_txt = rev_paras[idx] if idx < len(rev_paras) else None
        if orig_txt != rev_txt:
            diffs.append(
                {
                    "index": idx,
                    "orig_snippet": _snippet(orig_txt) if orig_txt is not None else None,
                    "reviewed_snippet": _snippet(rev_txt) if rev_txt is not None else None,
                }
            )
    return diffs


def audit_comments(rev_info: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Verify strict comment ID bijection and range closure across all story XML parts."""
    defined_list: List[str] = rev_info["defined_comment_ids"]
    all_starts: List[str] = []
    all_ends: List[str] = []
    all_refs: List[str] = []
    order_errors: List[str] = list(rev_info["comments_xml_errors"])

    story_list = (
        [rev_info["document"]]
        + list(rev_info["headers_footers"].values())
        + list(rev_info["extra_stories"].values())
    )
    for story in story_list:
        all_starts.extend(story["range_starts"])
        all_ends.extend(story["range_ends"])
        all_refs.extend(story["comment_refs"])
        order_errors.extend(story["range_order_errors"])

    dup_defined = _find_duplicates(defined_list)
    dup_starts = _find_duplicates(all_starts)
    dup_ends = _find_duplicates(all_ends)
    dup_refs = _find_duplicates(all_refs)

    defined_set = set(defined_list)
    start_set = set(all_starts)
    end_set = set(all_ends)
    ref_set = set(all_refs)

    dangling_references = sorted(ref_set - defined_set)
    orphan_definitions = sorted(defined_set - ref_set)
    unclosed_range_starts = sorted(start_set - end_set)
    unmatched_range_ends = sorted(end_set - start_set)
    dangling_range_ids = sorted((start_set | end_set) - defined_set)

    errors: List[str] = list(order_errors)
    if dup_defined:
        errors.append(f"duplicate w:comment IDs in word/comments.xml: {dup_defined}")
    if dup_starts:
        errors.append(f"duplicate commentRangeStart IDs: {dup_starts}")
    if dup_ends:
        errors.append(f"duplicate commentRangeEnd IDs: {dup_ends}")
    if dup_refs:
        errors.append(f"duplicate commentReference IDs: {dup_refs}")
    if dangling_references:
        errors.append(f"dangling commentReference IDs missing from word/comments.xml: {dangling_references}")
    if orphan_definitions:
        errors.append(f"orphan w:comment definitions never referenced in document: {orphan_definitions}")
    if unclosed_range_starts:
        errors.append(f"unclosed commentRangeStart IDs missing commentRangeEnd: {unclosed_range_starts}")
    if unmatched_range_ends:
        errors.append(f"unmatched commentRangeEnd IDs missing commentRangeStart: {unmatched_range_ends}")
    if dangling_range_ids:
        errors.append(f"commentRangeStart/End IDs missing from word/comments.xml: {dangling_range_ids}")

    summary = {
        "defined_count": len(defined_list),
        "referenced_count": len(all_refs),
        "range_start_count": len(all_starts),
        "range_end_count": len(all_ends),
        "duplicate_defined_ids": dup_defined,
        "duplicate_range_start_ids": dup_starts,
        "duplicate_range_end_ids": dup_ends,
        "duplicate_reference_ids": dup_refs,
        "dangling_references": dangling_references,
        "orphan_definitions": orphan_definitions,
        "unclosed_range_starts": unclosed_range_starts,
        "unmatched_range_ends": unmatched_range_ends,
        "dangling_range_ids": dangling_range_ids,
        "order_errors": order_errors,
        "valid": len(errors) == 0,
    }
    return summary, errors


def _sum_tracked_changes(info: Dict[str, Any]) -> Dict[str, int]:
    """Aggregate tracked change element counts across document, headers/footers, and extra stories."""
    totals = {"ins": 0, "del": 0, "moveFrom": 0, "moveTo": 0}
    stories = (
        [info["document"]]
        + list(info["headers_footers"].values())
        + list(info["extra_stories"].values())
    )
    for story in stories:
        tc = story["tracked_changes"]
        for key in totals:
            totals[key] += tc[key]
    return totals


def _compare_story_map(
    orig_map: Dict[str, Dict[str, Any]],
    rev_map: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Compare two maps of named story parts (headers/footers or footnotes/endnotes)."""
    diffs: Dict[str, Any] = {}
    orig_keys = set(orig_map.keys())
    rev_keys = set(rev_map.keys())
    if orig_keys != rev_keys:
        diffs["part_set_mismatch"] = {
            "only_in_orig": sorted(orig_keys - rev_keys),
            "only_in_reviewed": sorted(rev_keys - orig_keys),
        }
    for part_name in sorted(orig_keys & rev_keys):
        o_part = orig_map[part_name]
        r_part = rev_map[part_name]
        part_diff: Dict[str, Any] = {}
        if o_part["text_sha256"] != r_part["text_sha256"]:
            part_diff["orig_sha256"] = o_part["text_sha256"]
            part_diff["reviewed_sha256"] = r_part["text_sha256"]
            part_diff["diff_paragraphs"] = diff_paragraphs(o_part["paragraphs"], r_part["paragraphs"])
        if o_part["del_text_sha256"] != r_part["del_text_sha256"]:
            part_diff["orig_del_sha256"] = o_part["del_text_sha256"]
            part_diff["reviewed_del_sha256"] = r_part["del_text_sha256"]
            part_diff["diff_del_paragraphs"] = diff_paragraphs(
                o_part["del_paragraphs"], r_part["del_paragraphs"]
            )
        if part_diff:
            diffs[part_name] = part_diff
    return diffs


def verify_pair(orig_path: Path, rev_path: Path, mode: str) -> Dict[str, Any]:
    """Compare orig.docx and reviewed.docx under comments-only or redlines mode."""
    orig_info = inspect_docx(orig_path)
    rev_info = inspect_docx(rev_path)

    errors: List[str] = []

    orig_doc = orig_info["document"]
    rev_doc = rev_info["document"]
    body_sha_match = orig_doc["text_sha256"] == rev_doc["text_sha256"]
    body_del_sha_match = orig_doc["del_text_sha256"] == rev_doc["del_text_sha256"]
    body_diffs = diff_paragraphs(orig_doc["paragraphs"], rev_doc["paragraphs"])
    body_del_diffs = diff_paragraphs(orig_doc["del_paragraphs"], rev_doc["del_paragraphs"])

    orig_tc = _sum_tracked_changes(orig_info)
    rev_tc = _sum_tracked_changes(rev_info)
    delta_tc = {k: rev_tc[k] - orig_tc[k] for k in rev_tc}

    hf_diffs = _compare_story_map(orig_info["headers_footers"], rev_info["headers_footers"])
    extra_diffs = _compare_story_map(orig_info["extra_stories"], rev_info["extra_stories"])

    comment_audit, comment_errors = audit_comments(rev_info)
    errors.extend(comment_errors)

    if mode == "comments-only":
        if not body_sha_match:
            errors.append(
                f"body text SHA256 mismatch in comments-only mode ({len(body_diffs)} differing paragraph(s))"
            )
        if not body_del_sha_match:
            errors.append(
                f"deleted text (w:delText) SHA256 mismatch in comments-only mode ({len(body_del_diffs)} differing paragraph(s))"
            )
        if hf_diffs:
            errors.append(f"header/footer mismatch in comments-only mode: {sorted(hf_diffs.keys())}")
        if extra_diffs:
            errors.append(f"footnotes/endnotes mismatch in comments-only mode: {sorted(extra_diffs.keys())}")
        changed_tc = {k: v for k, v in delta_tc.items() if v != 0}
        if changed_tc:
            errors.append(
                f"tracked changes altered in comments-only mode (forbidden): {changed_tc}"
            )

    ok = len(errors) == 0
    return {
        "ok": ok,
        "status": "pass" if ok else "fail",
        "mode": mode,
        "orig_file": orig_path.name,
        "reviewed_file": rev_path.name,
        "body_text": {
            "orig_sha256": orig_doc["text_sha256"],
            "reviewed_sha256": rev_doc["text_sha256"],
            "sha256_match": body_sha_match,
            "orig_del_sha256": orig_doc["del_text_sha256"],
            "reviewed_del_sha256": rev_doc["del_text_sha256"],
            "del_sha256_match": body_del_sha_match,
            "orig_paragraph_count": orig_doc["paragraph_count"],
            "reviewed_paragraph_count": rev_doc["paragraph_count"],
            "diff_count": len(body_diffs),
            "diff_paragraphs": body_diffs,
            "diff_del_paragraphs": body_del_diffs,
        },
        "headers_footers": {
            "orig_parts": sorted(orig_info["headers_footers"].keys()),
            "reviewed_parts": sorted(rev_info["headers_footers"].keys()),
            "clean": len(hf_diffs) == 0,
            "diffs": hf_diffs,
        },
        "extra_stories": {
            "orig_parts": sorted(orig_info["extra_stories"].keys()),
            "reviewed_parts": sorted(rev_info["extra_stories"].keys()),
            "clean": len(extra_diffs) == 0,
            "diffs": extra_diffs,
        },
        "tracked_changes": {
            "orig": orig_tc,
            "reviewed": rev_tc,
            "introduced": delta_tc,
            "delta": delta_tc,
        },
        "comment_audit": comment_audit,
        "errors": errors,
    }


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(
        description="Verify OOXML .docx contract integrity for comments-only or redlines review."
    )
    parser.add_argument("--orig", type=Path, required=True, help="Path to original .docx file.")
    parser.add_argument("--reviewed", type=Path, required=True, help="Path to reviewed .docx file.")
    parser.add_argument(
        "--mode",
        choices=("comments-only", "redlines"),
        default="comments-only",
        help="Verification mode (default: comments-only).",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args(argv)

    try:
        report = verify_pair(args.orig, args.reviewed, args.mode)
    except DocxInputError as exc:
        err_payload = {"ok": False, "status": "error", "error": str(exc)}
        if args.json:
            print(json.dumps(err_payload, ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(
            f"[{status}] mode={report['mode']} body_match={report['body_text']['sha256_match']} "
            f"del_match={report['body_text']['del_sha256_match']} "
            f"extra_clean={report['extra_stories']['clean']} "
            f"diff_paragraphs={report['body_text']['diff_count']} "
            f"comments={report['comment_audit']['defined_count']} "
            f"tc_delta={report['tracked_changes']['delta']}"
        )
        for err in report["errors"]:
            print(f"  - {err}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
