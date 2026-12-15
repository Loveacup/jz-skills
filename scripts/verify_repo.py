#!/usr/bin/env python3
"""Verify repository structure, skill frontmatter, links, SVGs, cleanliness, and privacy."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

EXPECTED_SKILLS: Tuple[str, ...] = (
    "blip-transfer",
    "calendar-manager",
    "bookmark-organizer",
    "china-legal-optimized",
    "cqi-plan-writer",
    "destiny-matrix",
    "dual-link-pm",
    "equity-research-report",
    "expert-learning-guide",
    "goalgen",
)

REQUIRED_ROOT_DOCS: Tuple[str, ...] = (
    "LICENSE",
    "README.md",
    "README.zh-CN.md",
)

REQUIRED_SVG_ASSETS: Tuple[str, ...] = (
    "assets/banner.svg",
    "assets/ecosystem-map.svg",
)

PUBLIC_LOVEACUP_REPOS: Tuple[str, ...] = (
    "jz-skills",
    "overlord-mode",
    "3d-print-modeling",
    "2pdf",
    "2md",
    "skill-authoring",
    "hermes-s6m-a2a",
)

IGNORED_WALK_DIRS = frozenset({".git", ".agents"})

_PUBLIC_REPO_ALT = "|".join(re.escape(repo) for repo in PUBLIC_LOVEACUP_REPOS)

STRUCTURAL_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("bare_users_path", re.compile(r"/Users\x2f")),
    ("bare_volumes_path", re.compile(r"/Volumes\x2f")),
    ("lan_ip_192_168", re.compile(r"\b192\.168\.\d+\.")),
    ("tailscale_cgnat", re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.")),
    ("bot_id", re.compile(r"\bbot-[0-9]+\b", re.IGNORECASE)),
    ("sops_file", re.compile(r"\b[A-Za-z0-9._-]+\.sops(?:\.[A-Za-z0-9]+)?\b", re.IGNORECASE)),
    ("non_public_loveacup_repo", re.compile(rf"Loveacup/(?!(?:{_PUBLIC_REPO_ALT})\b)[A-Za-z0-9._-]+", re.IGNORECASE)),
    ("obsidian_named_vault", re.compile(r"Obsidian/[A-Za-z0-9._-]+")),
    (
        "email_addr",
        re.compile(
            r"\b[A-Za-z0-9._%+-]+@(?!example\.(?:com|org|net)\b|users\.noreply\.github\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
        ),
    ),
)

# One-way SHA-256 digests of forbidden lowercase ASCII tokens (never stored in plaintext).
DENY_TOKEN_SHA256 = frozenset(
    {
        "7624486602c719a14e6445692fdfd172f8bc6c8f655dbba2db384c9acfb4bf36",
        "4bf13885eb50c9d723c64960c4e796a1e452f28cfcbb71d50cf65dab9e23313d",
        "0f5a70e106a756494a93c761c44c1db6a93153365a23864e79e9ad4ec9d3771e",
        "b49036971c8544c2505e0cadb2ab444648891718ea20510193b45ecd5a4cfe44",
        "36f84433ac38571d1ca4a3d941ff2b253c9a915aeb2bb49c3303d8f967e3a32c",
        "0aa91e24f4dfc0ca9b18aeae853020ab2cb7aeadf718cfc06d869d5556a1a3c0",
        "d713101032f9d0286ae2577fa50a34b43b9cb9ccdda4b25c843c8a4da4edf7d0",
        "2fe67908458ced0b117e60b4d43904cd485cadc4aab840d7ab4d8e6197954df6",
        "8d8fce90a4d4c386e7ac5933ae280e46b464a33c831877de4b202b79555c937b",
        "ac9578da2c0198b04d618a8c203a5a73d2d6c49845974929e69b6903f76e9e9e",
        "13db20196c2f62da6fb6d0b9efcb15775c4aa38418375cd838c45c74e5485a45",
        "ced8d75472083e657c7e454dec8b5f50465f05e0bdefcc3fab6a986247283b5e",
        "f01dd20e403dafbf1ec5484d950bcef2903d1dea0b4d57fb5aa1a893ed078622",
        "940e2be9979ff605e5b2c0159f6408ad12c5f2a2cc4bf63f3a05db136d2c04b8",
        "d0b46b4a41102e14217dd839f824a904f4af3c3da0644db54269cc14aeb6185f",
        "05fd3d8d95feeb45c52ae1d61c1904a0ac82d794d3c2163a69ce94de482cf5e3",
        "aa23123a17d8421422d8742f8129a1b8167bb8d8a25a65736dbbb9dc12ba6e22",
        "4832feaca5c5fb3b70106d9776ddd495b76c3729c146ba36319a9b2642df3ad8",
        "39ac67bbdfa243ae711079a83fff87602959ee7187762d35685b29fa2e3c0c9b",
        "b0875e40505d6be85682207f73050acd67076e91d92ef8538f83544105c3de5f",
        "f4b3750a14d289f1728b6c35b4aea224f127ee51b34066ed3e77804d00185642",
        "80c3f88d981eb707fc92f9c1966ae292bcb263ce72ead7f8d4489ad1735acc8a",
        "af5476c6dc9786d182d2bb2c43d60fa4897f999e868724a70dfd3a9c39054fb0",
    }
)

# One-way SHA-256 digests of forbidden CJK phrases (checked via sliding n-grams).
DENY_CJK_SHA256 = frozenset(
    {
        "0a6445706069dde22c5235e65e08d4d19d522a2668033a183b8f63686c254ea1",
        "a0a540ab28b00f010f2bd1805809c266c1d0c208479dd5e6ec136ae1ba0494bc",
    }
)
DENY_CJK_LENGTHS: Tuple[int, ...] = (3, 4)

STRIP_EDGE_CHARS = "\"'`()[]{}<>.,;:!?~*_/\\|="
WORD_RE = re.compile(r"[A-Za-z0-9]+")
ALPHA_RE = re.compile(r"[A-Za-z]+")
DIGIT_RE = re.compile(r"[0-9]+")
COMPOUND_RE = re.compile(r"[A-Za-z0-9._-]+")
NON_WS_RE = re.compile(r"\S+")
SPLIT_DELIM_RE = re.compile(r"[/:#?&=]+")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")

INLINE_CODE_RE = re.compile(r"`[^`]*`")
NESTED_BADGE_RE = re.compile(r"\[!\[[^\]]*\]\(([^)]+)\)\]\(([^)]+)\)")
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
HTML_ATTR_RE = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
HTML_ID_RE = re.compile(r"""\b(?:id|name)\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
HEADING_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
PLACEHOLDER_RE = re.compile(r"^<[A-Za-z0-9_ -]+>$")

FORBIDDEN_SVG_TAGS = frozenset({"script", "image", "foreignobject"})
EXTERNAL_SVG_URL_RE = re.compile(r"url\s*\(\s*['\"]?(?!#)", re.IGNORECASE)


def _strip_quotes(value: str) -> str:
    """Remove matching surrounding single or double YAML quotes."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1].strip()
    return value


def parse_frontmatter(text: str) -> Tuple[Optional[Dict[str, str]], Optional[str]]:
    """Parse top-level YAML frontmatter fields using Python stdlib only."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "missing opening '---' delimiter"

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, "missing closing '---' delimiter"

    fm_lines = lines[1:end_idx]
    fields: Dict[str, str] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if "\t" in raw[: len(raw) - len(raw.lstrip(" \t"))]:
            return None, f"tab indentation in frontmatter line {i + 2}"
        if raw.startswith(" "):
            i += 1
            continue
        if ":" not in raw:
            return None, f"invalid YAML mapping on line {i + 2}"

        key, rest = raw.split(":", 1)
        key = key.strip()
        if not key:
            return None, f"empty YAML key on line {i + 2}"
        val = rest.strip()

        if val in ("|", "|-", ">", ">-"):
            block: List[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip():
                    block.append("")
                    i += 1
                    continue
                if nxt.startswith(" "):
                    block.append(nxt.strip())
                    i += 1
                    continue
                break
            fields[key] = " ".join(part for part in block if part).strip()
            continue

        if not val:
            nested: List[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip() or nxt.startswith(" "):
                    if nxt.strip():
                        nested.append(nxt.strip())
                    i += 1
                    continue
                break
            fields[key] = "\n".join(nested)
            continue

        fields[key] = _strip_quotes(val)
        i += 1

    return fields, None


def _local_xml_name(tag_or_attr: str) -> str:
    """Strip XML namespace prefix from a tag or attribute name."""
    return tag_or_attr.rsplit("}", 1)[-1].lower()


def validate_svg_file(svg_path: Path, rel_label: str) -> List[str]:
    """Parse an SVG with ElementTree and reject active or external references."""
    if not svg_path.is_file() or svg_path.stat().st_size == 0:
        return [f"missing or empty SVG asset: {rel_label}"]
    try:
        root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    except ET.ParseError as exc:
        return [f"invalid XML in SVG asset {rel_label}: {exc}"]

    if _local_xml_name(root.tag) != "svg":
        return [f"root XML tag is not <svg> in {rel_label}"]

    errors: List[str] = []
    for elem in root.iter():
        tag = _local_xml_name(elem.tag)
        if tag in FORBIDDEN_SVG_TAGS:
            errors.append(f"forbidden <{tag}> element in SVG {rel_label}")
        if elem.text and EXTERNAL_SVG_URL_RE.search(elem.text):
            errors.append(f"external url() reference in <{tag}> text in SVG {rel_label}")
        for attr_name, attr_val in elem.attrib.items():
            local_attr = _local_xml_name(attr_name)
            if local_attr.startswith("on"):
                errors.append(f"forbidden event attribute {attr_name!r} in SVG {rel_label}")
            if local_attr == "href" and not attr_val.strip().startswith("#"):
                errors.append(f"external href {attr_val!r} in SVG {rel_label}")
            if EXTERNAL_SVG_URL_RE.search(attr_val):
                errors.append(f"external url() attribute {attr_name!r} in SVG {rel_label}")
    return errors


def check_docs_and_assets(repo_root: Path) -> Tuple[List[str], int]:
    """Validate required root docs, SVG assets via XML parser, and no staging metadata."""
    errors: List[str] = []
    checked = 0

    for rel_path in REQUIRED_ROOT_DOCS:
        p = repo_root / rel_path
        checked += 1
        if not p.is_file() or p.stat().st_size == 0:
            errors.append(f"missing or empty required doc: {rel_path}")

    checked_svgs: Set[Path] = set()
    for rel_path in REQUIRED_SVG_ASSETS:
        p = repo_root / rel_path
        checked += 1
        checked_svgs.add(p.resolve())
        errors.extend(validate_svg_file(p, rel_path))

    assets_dir = repo_root / "assets"
    if assets_dir.is_dir():
        for extra_svg in sorted(assets_dir.glob("*.svg")):
            if extra_svg.resolve() not in checked_svgs:
                checked += 1
                errors.extend(validate_svg_file(extra_svg, str(extra_svg.relative_to(repo_root))))

    if (repo_root / "GITHUB_META.json").exists():
        errors.append("unexpected staging file in repository: GITHUB_META.json")

    return errors, checked


def check_skills_layout(repo_root: Path) -> List[str]:
    """Ensure skills/ contains exactly the expected skill directories."""
    errors: List[str] = []
    skills_dir = repo_root / "skills"
    if not skills_dir.is_dir():
        return ["missing skills/ directory"]

    actual_dirs: List[str] = []
    for entry in sorted(skills_dir.iterdir()):
        if entry.name == ".DS_Store" or entry.name.startswith("._"):
            continue
        if not entry.is_dir():
            errors.append(f"unexpected non-directory in skills/: {entry.name}")
            continue
        actual_dirs.append(entry.name)

    expected = sorted(EXPECTED_SKILLS)
    missing = sorted(set(expected) - set(actual_dirs))
    extra = sorted(set(actual_dirs) - set(expected))
    if missing:
        errors.append(f"missing expected skill directories: {', '.join(missing)}")
    if extra:
        errors.append(f"unexpected extra skill directories: {', '.join(extra)}")
    return errors


def check_frontmatter(repo_root: Path) -> Tuple[List[str], int]:
    """Validate SKILL.md YAML frontmatter (name and description) for every skill."""
    errors: List[str] = []
    checked = 0
    for skill in EXPECTED_SKILLS:
        skill_md = repo_root / "skills" / skill / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"skills/{skill}/SKILL.md: file missing")
            continue
        checked += 1
        fields, err = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        if err is not None or fields is None:
            errors.append(f"skills/{skill}/SKILL.md: {err}")
            continue
        name = fields.get("name", "").strip()
        desc = fields.get("description", "").strip()
        if not name:
            errors.append(f"skills/{skill}/SKILL.md: frontmatter 'name' missing or empty")
        elif name != skill:
            errors.append(f"skills/{skill}/SKILL.md: frontmatter 'name' ({name!r}) != {skill!r}")
        if not desc:
            errors.append(f"skills/{skill}/SKILL.md: frontmatter 'description' missing or empty")
    return errors, checked


def _collect_markdown_files(repo_root: Path) -> List[Path]:
    """Collect root markdown files and all markdown files under skills/."""
    md_files = sorted(p for p in repo_root.glob("*.md") if p.is_file())
    skills_dir = repo_root / "skills"
    if skills_dir.is_dir():
        for dp, dns, fns in os.walk(skills_dir):
            dns[:] = sorted(d for d in dns if d not in IGNORED_WALK_DIRS and d != "__pycache__")
            for fn in sorted(fns):
                if fn.endswith(".md"):
                    md_files.append(Path(dp) / fn)
    return md_files


def _strip_code_fence_and_extract_targets(text: str) -> List[Tuple[int, str]]:
    """Extract markdown, nested badge, and HTML src/href link targets outside code blocks."""
    results: List[Tuple[int, str]] = []
    fence_marker: Optional[str] = None
    for idx, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if fence_marker is None:
            if stripped.startswith("```"):
                fence_marker = "```"
                continue
            if stripped.startswith("~~~"):
                fence_marker = "~~~"
                continue
        else:
            if stripped.startswith(fence_marker):
                fence_marker = None
            continue

        cleaned = INLINE_CODE_RE.sub("", line)
        for img_target, outer_target in NESTED_BADGE_RE.findall(cleaned):
            results.append((idx, img_target.strip()))
            results.append((idx, outer_target.strip()))
        without_badges = NESTED_BADGE_RE.sub("", cleaned)
        for raw_target in LINK_RE.findall(without_badges):
            results.append((idx, raw_target.strip()))
        for raw_attr in HTML_ATTR_RE.findall(cleaned):
            results.append((idx, raw_attr.strip()))
    return results


def _collect_anchor_ids(text: str) -> Set[str]:
    """Collect explicit HTML id/name anchors and GitHub-style heading slugs."""
    anchors: Set[str] = set()
    counts: Dict[str, int] = {}
    fence_marker: Optional[str] = None
    for line in text.splitlines():
        stripped = line.lstrip()
        if fence_marker is None:
            if stripped.startswith(("```", "~~~")):
                fence_marker = stripped[:3]
                continue
        else:
            if stripped.startswith(fence_marker):
                fence_marker = None
            continue

        for explicit_id in HTML_ID_RE.findall(line):
            anchors.add(explicit_id)

        if stripped.startswith("#"):
            raw_heading = stripped.lstrip("#").strip()
            if not raw_heading:
                continue
            heading_plain = HEADING_LINK_RE.sub(r"\1", raw_heading).replace("`", "").strip().lower()
            slug = re.sub(r"[^\w\s-]", "", heading_plain).strip().replace(" ", "-")
            if not slug:
                continue
            idx = counts.get(slug, 0)
            anchors.add(slug if idx == 0 else f"{slug}-{idx}")
            counts[slug] = idx + 1
    return anchors


def _anchor_exists(anchor: str, anchors: Set[str]) -> bool:
    """Check whether raw or URL-decoded anchor exists in an anchor set."""
    if anchor in anchors:
        return True
    decoded = urllib.parse.unquote(anchor)
    return decoded in anchors or decoded.lower() in {a.lower() for a in anchors}


def check_markdown_links(repo_root: Path) -> Tuple[List[str], int, int]:
    """Verify all relative links and same-file/cross-file anchors across all markdown files."""
    errors: List[str] = []
    md_files = _collect_markdown_files(repo_root)
    links_checked = 0
    resolved_root = repo_root.resolve()
    anchor_cache: Dict[Path, Set[str]] = {}

    def get_anchors(path: Path) -> Set[str]:
        res = path.resolve()
        if res not in anchor_cache:
            anchor_cache[res] = _collect_anchor_ids(res.read_text(encoding="utf-8"))
        return anchor_cache[res]

    for md_file in md_files:
        rel_md = md_file.relative_to(repo_root)
        content = md_file.read_text(encoding="utf-8")
        current_anchors = get_anchors(md_file)

        for line_no, raw_target in _strip_code_fence_and_extract_targets(content):
            if not raw_target:
                continue
            token = raw_target.split()[0]
            if token.startswith(("http://", "https://", "mailto:", "data:")) or PLACEHOLDER_RE.match(token):
                continue

            if token.startswith("#"):
                links_checked += 1
                anchor = token[1:]
                if anchor and not _anchor_exists(anchor, current_anchors):
                    errors.append(f"{rel_md}:{line_no}: broken same-file anchor -> {raw_target}")
                continue

            cleaned_token = token.strip("<>")
            path_part, _, frag_part = cleaned_token.partition("#")
            if not path_part:
                continue

            links_checked += 1
            resolved = (md_file.parent / path_part).resolve()
            if not resolved.is_relative_to(resolved_root):
                errors.append(f"{rel_md}:{line_no}: link escapes repo root -> {raw_target}")
                continue
            if not resolved.exists():
                errors.append(f"{rel_md}:{line_no}: broken relative link -> {raw_target}")
                continue
            if frag_part and resolved.is_file() and resolved.suffix.lower() == ".md":
                target_anchors = get_anchors(resolved)
                if not _anchor_exists(frag_part, target_anchors):
                    errors.append(f"{rel_md}:{line_no}: broken cross-file anchor -> {raw_target}")

    return errors, len(md_files), links_checked


def scan_text_for_leaks(text: str) -> List[Tuple[int, str]]:
    """Detect structural leaks, hashed ASCII tokens (with punctuation stripping), and CJK phrases."""
    hits: List[Tuple[int, str]] = []
    for idx, line in enumerate(text.splitlines(), 1):
        for label, rgx in STRUCTURAL_PATTERNS:
            if rgx.search(line):
                hits.append((idx, f"structural:{label}"))

        low = line.lower()
        words = WORD_RE.findall(low)
        candidates = set(words)
        candidates.update(ALPHA_RE.findall(low))
        candidates.update(DIGIT_RE.findall(low))
        candidates.update(COMPOUND_RE.findall(low))
        for raw_tok in NON_WS_RE.findall(low):
            stripped = raw_tok.strip(STRIP_EDGE_CHARS)
            if not stripped:
                continue
            candidates.add(stripped)
            for part in SPLIT_DELIM_RE.split(stripped):
                part_clean = part.strip(STRIP_EDGE_CHARS)
                if part_clean:
                    candidates.add(part_clean)
        for i in range(len(words) - 1):
            candidates.add(f"{words[i]} {words[i + 1]}")

        for cand in candidates:
            digest = hashlib.sha256(cand.encode("utf-8")).hexdigest()
            if digest in DENY_TOKEN_SHA256:
                hits.append((idx, f"denylist_hash:{digest[:12]}"))

        for run in CJK_RUN_RE.findall(line):
            for n in DENY_CJK_LENGTHS:
                if len(run) >= n:
                    for pos in range(len(run) - n + 1):
                        digest = hashlib.sha256(run[pos : pos + n].encode("utf-8")).hexdigest()
                        if digest in DENY_CJK_SHA256:
                            hits.append((idx, f"cjk_hash:{digest[:12]}"))
    return hits


def check_repo_privacy_and_junk(repo_root: Path) -> Tuple[List[str], List[str], int]:
    """Scan all tracked/repo files for leaks and disallowed build/OS artifacts."""
    leak_errors: List[str] = []
    junk_errors: List[str] = []
    files_scanned = 0

    for dp, dns, fns in os.walk(repo_root):
        kept_dirs: List[str] = []
        for d in sorted(dns):
            if d in IGNORED_WALK_DIRS:
                continue
            if d == "__pycache__":
                rel_d = Path(dp, d).relative_to(repo_root)
                junk_errors.append(f"disallowed directory: {rel_d}")
                continue
            kept_dirs.append(d)
        dns[:] = kept_dirs

        for fn in sorted(fns):
            if fn == ".git":
                continue
            p = Path(dp) / fn
            rel = p.relative_to(repo_root)
            if fn == ".DS_Store" or fn.startswith("._") or fn.endswith(".pyc"):
                junk_errors.append(f"disallowed file artifact: {rel}")
                continue
            if p.is_symlink():
                leak_errors.append(f"unexpected symlink in repo: {rel}")
                continue
            files_scanned += 1
            try:
                content = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for line_no, reason in scan_text_for_leaks(content):
                leak_errors.append(f"{rel}:{line_no}: privacy/local trace ({reason})")
    return leak_errors, junk_errors, files_scanned


def verify_repo(repo_root: Path) -> Dict[str, object]:
    """Run all repository verification checks and return a structured report."""
    docs_errors, docs_checked = check_docs_and_assets(repo_root)
    layout_errors = check_skills_layout(repo_root)
    fm_errors, fm_checked = check_frontmatter(repo_root)
    link_errors, md_count, links_checked = check_markdown_links(repo_root)
    leak_errors, junk_errors, files_scanned = check_repo_privacy_and_junk(repo_root)

    all_errors = docs_errors + layout_errors + fm_errors + link_errors + leak_errors + junk_errors
    return {
        "ok": len(all_errors) == 0,
        "repo_root": str(repo_root),
        "expected_skills": list(EXPECTED_SKILLS),
        "docs_and_assets_checked": docs_checked,
        "skills_checked": fm_checked,
        "markdown_files_checked": md_count,
        "relative_links_checked": links_checked,
        "files_scanned": files_scanned,
        "error_count": len(all_errors),
        "errors": all_errors,
    }


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Verify jz-skills v2-showcase integrity.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON summary to stdout.")
    args = parser.parse_args(argv)

    report = verify_repo(args.root.resolve())
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        status = "PASS" if report["ok"] else "FAIL"
        print(
            f"[{status}] docs_assets={report['docs_and_assets_checked']} "
            f"skills={report['skills_checked']}/{len(EXPECTED_SKILLS)} "
            f"md_files={report['markdown_files_checked']} "
            f"links={report['relative_links_checked']} "
            f"files_scanned={report['files_scanned']} "
            f"errors={report['error_count']}"
        )
        for err in report["errors"]:  # type: ignore[union-attr]
            print(f"  - {err}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
