#!/usr/bin/env python3
"""Deterministic stdlib validator and entity scaffolder for dual-link-pm vaults."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import datetime
import json
import math
import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

REQUIRED_PROJECT_FIELDS: Tuple[str, ...] = (
    "entity",
    "domain",
    "type",
    "project_id",
    "title",
    "business_line",
    "status",
    "owner",
    "delivery_status",
    "acceptance_status",
    "payment_status",
    "collection_pct",
    "next_milestone",
    "due_date",
    "last_active",
    "blockers",
    "version",
    "updated",
)

PROJECT_FIELD_SET = frozenset(REQUIRED_PROJECT_FIELDS)

ALLOWED_STATUS = frozenset({"active", "blocked", "paused", "done", "archived"})
TERMINAL_STATUS = frozenset({"done", "archived"})
ALLOWED_DELIVERY_STATUS = frozenset({"not_started", "in_delivery", "delivered", "rework_required"})
ALLOWED_ACCEPTANCE_STATUS = frozenset({"unaccepted", "preliminary", "pending_final", "accepted"})
ALLOWED_PAYMENT_STATUS = frozenset({"unbilled", "partial", "pending_final_payment", "settled"})
ALLOWED_DELIVERY_STATUS_ZH = frozenset({"未启动", "交付中", "已交付", "待整改"})
ALLOWED_ACCEPTANCE_STATUS_ZH = frozenset({"未验收", "初验", "待终验", "已终验"})
ALLOWED_PAYMENT_STATUS_ZH = frozenset({"未开票", "部分回款", "待尾款", "已结清"})
# (field, english enum, chinese enum) for the INV-02 orthogonal axes.
ORTHOGONAL_STATE_ENUMS: Tuple[Tuple[str, frozenset, frozenset], ...] = (
    ("delivery_status", ALLOWED_DELIVERY_STATUS, ALLOWED_DELIVERY_STATUS_ZH),
    ("acceptance_status", ALLOWED_ACCEPTANCE_STATUS, ALLOWED_ACCEPTANCE_STATUS_ZH),
    ("payment_status", ALLOWED_PAYMENT_STATUS, ALLOWED_PAYMENT_STATUS_ZH),
)
LOCALES = ("auto", "en", "zh")
LEDGER_NAME_KEYWORDS_ZH = ("行动项", "追踪台账", "行动台账", "决策台账")

ALLOWED_BASE_TOP_KEYS = frozenset({"filters", "formulas", "properties", "views"})
ALLOWED_BASE_FILE_PROPS = frozenset(
    {
        "file.name",
        "file.path",
        "file.folder",
        "file.ext",
        "file.mtime",
        "file.ctime",
        "file.size",
        "file.links",
        "file.tags",
        "file.backlinks",
    }
)
ALLOWED_FILTER_OPERATORS = frozenset({"and", "or", "not"})

ENTITY_SLUG_RE = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")
PREFIX_RE = re.compile(r"^[A-Z][A-Z0-9]{1,7}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INT_RE = re.compile(r"^[+-]?[0-9]+$")
FLOAT_RE = re.compile(r"^[+-]?(?:[0-9]+\.[0-9]+|[0-9]+(?:\.[0-9]+)?[eE][+-]?[0-9]+)$")
PROJECT_FILENAME_RE = re.compile(r"^[A-Z][A-Z0-9]{1,7}-PRJ-\d+")
# Prefixed IDs keep the v1.0.0 word-boundary semantics so they are validated wherever they appear.
ACTION_ID_PREFIXED_RE = re.compile(r"\b(?P<prefix>[A-Z][A-Z0-9]{1,7})-(?P<yy>\d{2})W(?P<week>\d{2})-(?P<kind>[AD])(?P<seq>\d+)\b")
# Prefix-less <YY>W<WW>-[AD]<NN> must stand alone: the lookarounds keep it from matching the tail of a
# prefixed ID or a token inside dates, URLs/paths, or dotted version strings.
ACTION_ID_BARE_RE = re.compile(
    r"(?<![A-Za-z0-9_\-/\\.:=?#&@%+])"
    r"(?P<yy>[0-9]{2})W(?P<week>[0-9]{2})-(?P<kind>[AD])(?P<seq>[0-9]+)"
    r"(?![A-Za-z0-9_])(?![.\-/][A-Za-z0-9])"
)
WIKILINK_RE = re.compile(r"!?\[\[([^\[\]\n]+)\]\]")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")

IGNORED_DIRS = frozenset({".git", ".obsidian", ".trash", "__pycache__"})
MAX_YAML_DEPTH = 64


class YamlParseError(ValueError):
    """Raised on malformed or unsupported YAML syntax (fail-closed)."""


class VaultBoundaryError(ValueError):
    """Raised when a path or symlink escapes the vault root boundary."""


def _strip_inline_comment(raw: str) -> str:
    """Strip an unquoted '#' inline comment preceded by start-of-string or whitespace."""
    in_single = False
    in_double = False
    escaped = False
    s = raw
    n = len(s)
    i = 0
    while i < n and s[i].isspace():
        i += 1
    in_flow = i < n and s[i] == "["
    at_token_start = True
    while i < n:
        ch = s[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            i += 1
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and s[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
            i += 1
            continue
        if ch == "#" and (i == 0 or s[i - 1].isspace()):
            return s[:i].rstrip()
        if at_token_start and ch == '"':
            in_double = True
            at_token_start = False
        elif at_token_start and ch == "'":
            in_single = True
            at_token_start = False
        elif in_flow and ch in ("[", ","):
            at_token_start = True
        elif ch.isspace():
            pass
        else:
            at_token_start = False
        i += 1
    return s.rstrip()


def _parse_single_quoted(s: str, line_no: int) -> str:
    """Parse a YAML single-quoted string with '' escape."""
    out: List[str] = []
    i = 1
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "'":
            if i + 1 < n and s[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            if i != n - 1:
                raise YamlParseError(f"line {line_no}: unexpected trailing text after single-quoted string")
            return "".join(out)
        out.append(ch)
        i += 1
    raise YamlParseError(f"line {line_no}: unclosed single-quoted string")


def _parse_double_quoted(s: str, line_no: int) -> str:
    """Parse a YAML double-quoted string with common escapes."""
    escapes = {
        '"': '"',
        "\\": "\\",
        "/": "/",
        "n": "\n",
        "r": "\r",
        "t": "\t",
    }
    out: List[str] = []
    i = 1
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\":
            if i + 1 >= n:
                raise YamlParseError(f"line {line_no}: dangling escape in double-quoted string")
            nxt = s[i + 1]
            if nxt not in escapes:
                raise YamlParseError(f"line {line_no}: unsupported escape '\\{nxt}' in double-quoted string")
            out.append(escapes[nxt])
            i += 2
            continue
        if ch == '"':
            if i != n - 1:
                raise YamlParseError(f"line {line_no}: unexpected trailing text after double-quoted string")
            return "".join(out)
        out.append(ch)
        i += 1
    raise YamlParseError(f"line {line_no}: unclosed double-quoted string")


def _parse_flow_list(s: str, line_no: int, depth: int = 0) -> List[Any]:
    """Parse an inline YAML flow sequence such as [] or ['a', 'b']."""
    if depth > MAX_YAML_DEPTH:
        raise YamlParseError(f"line {line_no}: maximum YAML nesting depth ({MAX_YAML_DEPTH}) exceeded")
    if not s.startswith("[") or not s.endswith("]"):
        raise YamlParseError(f"line {line_no}: unclosed flow list")
    inner = s[1:-1].strip()
    if not inner:
        return []

    parts: List[str] = []
    buf: List[str] = []
    bracket_depth = 0
    in_single = False
    in_double = False
    escaped = False
    at_token_start = True
    i = 0
    while i < len(inner):
        ch = inner[i]
        if in_double:
            buf.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            i += 1
            continue
        if in_single:
            buf.append(ch)
            if ch == "'":
                if i + 1 < len(inner) and inner[i + 1] == "'":
                    buf.append("'")
                    i += 2
                    continue
                in_single = False
            i += 1
            continue
        if at_token_start and ch == '"':
            in_double = True
            at_token_start = False
            buf.append(ch)
        elif at_token_start and ch == "'":
            in_single = True
            at_token_start = False
            buf.append(ch)
        elif ch == "[":
            bracket_depth += 1
            at_token_start = True
            buf.append(ch)
        elif ch == "]":
            bracket_depth -= 1
            if bracket_depth < 0:
                raise YamlParseError(f"line {line_no}: unmatched ']' in flow list")
            at_token_start = False
            buf.append(ch)
        elif ch == "," and bracket_depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            at_token_start = True
        elif ch == ",":
            at_token_start = True
            buf.append(ch)
        elif ch.isspace():
            buf.append(ch)
        else:
            at_token_start = False
            buf.append(ch)
        i += 1

    if in_single or in_double or bracket_depth != 0:
        raise YamlParseError(f"line {line_no}: malformed flow list")
    parts.append("".join(buf).strip())

    items: List[Any] = []
    for part in parts:
        if not part:
            raise YamlParseError(f"line {line_no}: empty item in flow list")
        items.append(_parse_scalar(part, line_no, depth=depth + 1))
    return items


def _parse_scalar(raw: str, line_no: int, depth: int = 0) -> Any:
    """Parse a YAML scalar or inline flow collection."""
    s = _strip_inline_comment(raw).strip()
    if not s:
        return None
    if s.startswith("["):
        return _parse_flow_list(s, line_no, depth=depth)
    if s.startswith("{"):
        if s == "{}":
            return {}
        raise YamlParseError(f"line {line_no}: unsupported inline mapping syntax")
    if s.startswith("'") or s.startswith('"'):
        if s[0] == "'":
            return _parse_single_quoted(s, line_no)
        return _parse_double_quoted(s, line_no)
    if s in ("null", "Null", "NULL", "~"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    low = s.lower()
    if low in (".nan", "nan"):
        return float("nan")
    if low in (".inf", "+.inf", "inf", "+inf"):
        return float("inf")
    if low in ("-.inf", "-inf"):
        return float("-inf")
    if INT_RE.match(s):
        return int(s)
    if FLOAT_RE.match(s):
        return float(s)
    if s.startswith(("]", "}", "!", "&", "*", "%", "@", "`")):
        raise YamlParseError(f"line {line_no}: disallowed YAML indicator in scalar {s!r}")
    return s


def _split_mapping_line(content: str, line_no: int) -> Optional[Tuple[str, str]]:
    """Split 'key: value' respecting quoted keys; return None if not a mapping entry."""
    in_single = False
    in_double = False
    escaped = False
    i = 0
    n = len(content)
    while i < n:
        ch = content[i]
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            i += 1
            continue
        if in_single:
            if ch == "'":
                if i + 1 < n and content[i + 1] == "'":
                    i += 2
                    continue
                in_single = False
            i += 1
            continue
        if ch == '"' and i == 0:
            in_double = True
            i += 1
            continue
        if ch == "'" and i == 0:
            in_single = True
            i += 1
            continue
        if ch == ":":
            if i + 1 == n or content[i + 1].isspace():
                raw_key = content[:i].strip()
                if not raw_key:
                    raise YamlParseError(f"line {line_no}: empty mapping key")
                if raw_key[0] == "'":
                    key = _parse_single_quoted(raw_key, line_no)
                elif raw_key[0] == '"':
                    key = _parse_double_quoted(raw_key, line_no)
                else:
                    key = raw_key
                rest = content[i + 1 :].strip()
                return key, rest
        i += 1
    if in_single or in_double:
        raise YamlParseError(f"line {line_no}: unclosed quote in mapping key")
    return None


def _tokenize_yaml(text: str, line_offset: int = 0) -> List[Tuple[int, int, str]]:
    """Tokenize YAML text into (line_no, indent, content) tuples; reject tabs."""
    tokens: List[Tuple[int, int, str]] = []
    for idx, raw_line in enumerate(text.splitlines(), 1):
        line_no = idx + line_offset
        stripped = raw_line.strip()
        if not stripped:
            continue
        leading_len = len(raw_line) - len(raw_line.lstrip(" \t"))
        leading = raw_line[:leading_len]
        if "\t" in leading:
            raise YamlParseError(f"line {line_no}: tab indentation is not allowed")
        if stripped.startswith("#"):
            continue
        tokens.append((line_no, leading_len, raw_line[leading_len:].rstrip()))
    return tokens


def _parse_block(tokens: Sequence[Tuple[int, int, str]], idx: int, depth: int = 0) -> Tuple[Any, int]:
    line_no, indent, content = tokens[idx]
    if depth > MAX_YAML_DEPTH:
        raise YamlParseError(f"line {line_no}: maximum YAML nesting depth ({MAX_YAML_DEPTH}) exceeded")
    if content == "-" or content.startswith("- "):
        return _parse_sequence(tokens, idx, indent, depth=depth)
    return _parse_mapping(tokens, idx, indent, depth=depth)


def _parse_sequence(
    tokens: Sequence[Tuple[int, int, str]], idx: int, seq_indent: int, depth: int = 0
) -> Tuple[List[Any], int]:
    items: List[Any] = []
    n = len(tokens)
    while idx < n:
        line_no, indent, content = tokens[idx]
        if indent < seq_indent:
            break
        if indent > seq_indent:
            raise YamlParseError(f"line {line_no}: unexpected indentation inside sequence")
        if not (content == "-" or content.startswith("- ")):
            break

        after = content[1:].lstrip(" ") if len(content) > 1 else ""
        item_col = indent + (len(content) - len(after)) if after else indent + 2
        idx += 1

        if not after:
            if idx < n and tokens[idx][1] > seq_indent:
                val, idx = _parse_block(tokens, idx, depth=depth + 1)
                items.append(val)
            else:
                items.append(None)
            continue

        pair = _split_mapping_line(after, line_no)
        if pair is not None:
            key, rest = pair
            mapping: Dict[str, Any] = {}
            rest_clean = _strip_inline_comment(rest).strip()
            if not rest_clean:
                if idx < n and (
                    tokens[idx][1] > item_col
                    or (
                        tokens[idx][1] == item_col
                        and (tokens[idx][2] == "-" or tokens[idx][2].startswith("- "))
                    )
                ):
                    val, idx = _parse_block(tokens, idx, depth=depth + 1)
                else:
                    val = None
            else:
                val = _parse_scalar(rest, line_no, depth=depth + 1)
                if idx < n and tokens[idx][1] > item_col:
                    raise YamlParseError(
                        f"line {tokens[idx][0]}: unexpected indentation after scalar value"
                    )
            mapping[key] = val

            while idx < n:
                sub_line, sub_indent, sub_content = tokens[idx]
                if sub_indent < item_col:
                    if sub_indent > seq_indent:
                        raise YamlParseError(
                            f"line {sub_line}: misaligned indentation inside sequence mapping"
                        )
                    break
                if sub_indent > item_col:
                    raise YamlParseError(
                        f"line {sub_line}: unexpected indentation inside sequence mapping"
                    )
                if sub_content == "-" or sub_content.startswith("- "):
                    raise YamlParseError(
                        f"line {sub_line}: unexpected sequence item inside sequence mapping"
                    )
                sub_pair = _split_mapping_line(sub_content, sub_line)
                if sub_pair is None:
                    raise YamlParseError(f"line {sub_line}: expected 'key: value' mapping entry")
                sub_key, sub_rest = sub_pair
                if sub_key in mapping:
                    raise YamlParseError(f"line {sub_line}: duplicate mapping key {sub_key!r}")
                idx += 1
                sub_rest_clean = _strip_inline_comment(sub_rest).strip()
                if not sub_rest_clean:
                    if idx < n and (
                        tokens[idx][1] > item_col
                        or (
                            tokens[idx][1] == item_col
                            and (tokens[idx][2] == "-" or tokens[idx][2].startswith("- "))
                        )
                    ):
                        sub_val, idx = _parse_block(tokens, idx, depth=depth + 1)
                    else:
                        sub_val = None
                else:
                    sub_val = _parse_scalar(sub_rest, sub_line, depth=depth + 1)
                    if idx < n and tokens[idx][1] > item_col:
                        raise YamlParseError(
                            f"line {tokens[idx][0]}: unexpected indentation after scalar value"
                        )
                mapping[sub_key] = sub_val

            items.append(mapping)
            continue

        items.append(_parse_scalar(after, line_no, depth=depth + 1))
        if idx < n and tokens[idx][1] > seq_indent:
            raise YamlParseError(
                f"line {tokens[idx][0]}: unexpected indentation after sequence scalar"
            )

    return items, idx


def _parse_mapping(
    tokens: Sequence[Tuple[int, int, str]], idx: int, map_indent: int, depth: int = 0
) -> Tuple[Dict[str, Any], int]:
    mapping: Dict[str, Any] = {}
    n = len(tokens)
    while idx < n:
        line_no, indent, content = tokens[idx]
        if indent < map_indent:
            break
        if indent > map_indent:
            raise YamlParseError(f"line {line_no}: unexpected indentation inside mapping")
        if content == "-" or content.startswith("- "):
            raise YamlParseError(f"line {line_no}: unexpected sequence item inside mapping")
        pair = _split_mapping_line(content, line_no)
        if pair is None:
            raise YamlParseError(f"line {line_no}: expected 'key: value' mapping entry")
        key, rest = pair
        if key in mapping:
            raise YamlParseError(f"line {line_no}: duplicate mapping key {key!r}")
        idx += 1
        rest_clean = _strip_inline_comment(rest).strip()
        if not rest_clean:
            if idx < n and (
                tokens[idx][1] > map_indent
                or (
                    tokens[idx][1] == map_indent
                    and (tokens[idx][2] == "-" or tokens[idx][2].startswith("- "))
                )
            ):
                val, idx = _parse_block(tokens, idx, depth=depth + 1)
            else:
                val = None
        else:
            val = _parse_scalar(rest, line_no, depth=depth + 1)
            if idx < n and tokens[idx][1] > map_indent:
                raise YamlParseError(
                    f"line {tokens[idx][0]}: unexpected indentation after scalar value"
                )
        mapping[key] = val
    return mapping, idx


def parse_yaml_mapping(text: str, line_offset: int = 0) -> Dict[str, Any]:
    """Parse a YAML document that must evaluate to a top-level mapping."""
    if text.startswith("\ufeff"):
        text = text[1:]
    tokens = _tokenize_yaml(text, line_offset=line_offset)
    if not tokens:
        raise YamlParseError("empty YAML document")
    if tokens[0][1] != 0:
        raise YamlParseError(f"line {tokens[0][0]}: top-level YAML entry must not be indented")
    val, next_idx = _parse_block(tokens, 0, depth=0)
    if next_idx != len(tokens):
        raise YamlParseError(f"line {tokens[next_idx][0]}: unexpected trailing YAML content")
    if not isinstance(val, dict):
        raise YamlParseError("top-level YAML document must be a mapping")
    return val


def extract_frontmatter(text: str) -> Tuple[Optional[Dict[str, Any]], str, int]:
    """Extract and parse Markdown YAML frontmatter; return (dict_or_None, body_text, body_line_offset)."""
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, 0
    end_idx: Optional[int] = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        raise YamlParseError("missing closing '---' frontmatter delimiter")
    fm_text = "\n".join(lines[1:end_idx])
    if not _tokenize_yaml(fm_text, line_offset=1):
        # Blank/comment-only property header (e.g. Obsidian's '---\n---'); callers fail-close project pages.
        fm: Dict[str, Any] = {}
    else:
        fm = parse_yaml_mapping(fm_text, line_offset=1)
    body = "\n".join(lines[end_idx + 1 :])
    return fm, body, end_idx + 1


def parse_strict_iso_date(value: Any) -> Optional[datetime.date]:
    """Parse a strict YYYY-MM-DD calendar date; return None if invalid."""
    if not isinstance(value, str) or not ISO_DATE_RE.match(value):
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def _is_within_root(path: Path, root_resolved: Path) -> bool:
    """Check whether resolved path stays strictly inside root_resolved."""
    try:
        resolved = path.resolve(strict=False)
    except OSError:
        return False
    return resolved.is_relative_to(root_resolved)


def scan_vault_files(vault_root: Path) -> Tuple[List[Path], List[Path]]:
    """Walk vault_root without following symlinks; fail-closed on escaping symlinks."""
    root_resolved = vault_root.resolve()
    md_files: List[Path] = []
    base_files: List[Path] = []

    for dp, dns, fns in os.walk(root_resolved, followlinks=False):
        current_dir = Path(dp)
        kept_dirs: List[str] = []
        for d in sorted(dns):
            if d in IGNORED_DIRS:
                continue
            d_path = current_dir / d
            if d_path.is_symlink():
                if not _is_within_root(d_path, root_resolved):
                    rel = d_path.relative_to(root_resolved)
                    raise VaultBoundaryError(f"symlink directory escapes vault root: {rel}")
                raise VaultBoundaryError(f"disallowed symlink directory inside vault: {d_path.relative_to(root_resolved)}")
            kept_dirs.append(d)
        dns[:] = kept_dirs

        for fn in sorted(fns):
            f_path = current_dir / fn
            if f_path.is_symlink():
                rel = f_path.relative_to(root_resolved)
                if not _is_within_root(f_path, root_resolved):
                    raise VaultBoundaryError(f"symlink file escapes vault root: {rel}")
                raise VaultBoundaryError(f"disallowed symlink file inside vault: {rel}")
            if fn.endswith(".md"):
                md_files.append(f_path)
            elif fn.endswith(".base"):
                base_files.append(f_path)

    return md_files, base_files


def _is_project_candidate(path: Path, fm: Optional[Dict[str, Any]]) -> bool:
    """Identify whether a Markdown file should be validated against the 18-field project contract."""
    if fm is None:
        return False
    fm_type = fm.get("type")
    if fm_type == "project":
        return True
    if fm_type in ("project_index", "action_ledger", "governance", "note"):
        return False
    if "project_id" in fm:
        return True
    if any(k in fm for k in ("delivery_status", "acceptance_status", "payment_status")):
        return True
    if PROJECT_FILENAME_RE.match(path.name):
        return True
    return False


def _looks_like_project_filename(name: str) -> bool:
    """Broad project-page heuristic used only for missing/empty frontmatter, so look-alikes fail closed."""
    return "-PRJ-" in name.upper()


def _is_ledger_file(path: Path, fm: Optional[Dict[str, Any]]) -> bool:
    """Identify whether a Markdown file is an action/decision ledger."""
    if fm is not None:
        fm_type = fm.get("type")
        if fm_type in ("action_ledger", "action-ledger", "ledger"):
            return True
        if fm_type in ("project", "project_index", "governance", "note"):
            return False
    low = path.name.lower()
    if "ledger" in low or "action" in low:
        return True
    return any(keyword in path.name for keyword in LEDGER_NAME_KEYWORDS_ZH)


def _validate_orthogonal_states(rel_label: str, fm: Dict[str, Any], locale: str) -> List[str]:
    """Validate delivery/acceptance/payment enums: one language per page, and per vault when locale is forced."""
    errors: List[str] = []
    langs: Dict[str, str] = {}
    for field, en_values, zh_values in ORTHOGONAL_STATE_ENUMS:
        if field not in fm:
            continue
        value = fm.get(field)
        if not isinstance(value, str):
            errors.append(f"{rel_label}: '{field}' must be a string enum value, got {value!r}")
            continue
        if value in en_values:
            lang = "en"
        elif value in zh_values:
            lang = "zh"
        else:
            if locale == "en":
                allowed = sorted(en_values)
            elif locale == "zh":
                allowed = sorted(zh_values)
            else:
                allowed = sorted(en_values) + sorted(zh_values)
            errors.append(f"{rel_label}: invalid '{field}' ({value!r}); allowed={allowed}")
            continue
        langs[field] = lang
        if locale != "auto" and lang != locale:
            errors.append(f"{rel_label}: '{field}' value {value!r} is {lang} but --locale {locale} is enforced")
    if len(set(langs.values())) > 1:
        detail = ", ".join(f"{k}={v}" for k, v in langs.items())
        errors.append(f"{rel_label}: mixed-language orthogonal states on one page ({detail}); use all en or all zh")
    return errors


def _validate_project_frontmatter(
    rel_label: str,
    fm: Dict[str, Any],
    today: datetime.date,
    stale_days: int,
    locale: str = "auto",
) -> Tuple[List[str], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """Validate all 18 required fields on a project page."""
    errors: List[str] = []

    for field in REQUIRED_PROJECT_FIELDS:
        if field not in fm:
            errors.append(f"{rel_label}: missing required field '{field}'")

    entity = fm.get("entity")
    if "entity" in fm:
        if not isinstance(entity, str) or not ENTITY_SLUG_RE.match(entity):
            errors.append(f"{rel_label}: invalid 'entity' ({entity!r}); must match {ENTITY_SLUG_RE.pattern}")

    if "domain" in fm and fm.get("domain") != "projects":
        errors.append(f"{rel_label}: 'domain' must be 'projects', got {fm.get('domain')!r}")

    if "type" in fm and fm.get("type") != "project":
        errors.append(f"{rel_label}: 'type' must be 'project', got {fm.get('type')!r}")

    project_id = fm.get("project_id")
    if "project_id" in fm:
        if not isinstance(project_id, str) or not project_id.strip():
            errors.append(f"{rel_label}: 'project_id' must be a non-empty string")

    for str_field in ("title", "business_line", "owner", "next_milestone"):
        if str_field in fm:
            val = fm.get(str_field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{rel_label}: '{str_field}' must be a non-empty string")

    status = fm.get("status")
    status_ok = isinstance(status, str) and status in ALLOWED_STATUS
    if "status" in fm and not status_ok:
        errors.append(f"{rel_label}: invalid 'status' ({status!r}); allowed={sorted(ALLOWED_STATUS)}")

    errors.extend(_validate_orthogonal_states(rel_label, fm, locale))

    if "collection_pct" in fm:
        cp = fm.get("collection_pct")
        if cp is not None:
            if isinstance(cp, bool) or not isinstance(cp, (int, float)):
                errors.append(f"{rel_label}: 'collection_pct' must be null or a number in 0..100, got {cp!r}")
            elif not math.isfinite(cp) or cp < 0 or cp > 100:
                errors.append(f"{rel_label}: 'collection_pct' out of range [0, 100]: {cp!r}")

    if "due_date" in fm:
        dd = fm.get("due_date")
        if dd is not None and parse_strict_iso_date(dd) is None:
            errors.append(f"{rel_label}: invalid 'due_date' ({dd!r}); expected YYYY-MM-DD or null")

    last_active_date: Optional[datetime.date] = None
    if "last_active" in fm:
        last_active_date = parse_strict_iso_date(fm.get("last_active"))
        if last_active_date is None:
            errors.append(f"{rel_label}: invalid 'last_active' ({fm.get('last_active')!r}); expected YYYY-MM-DD")

    if "updated" in fm:
        if parse_strict_iso_date(fm.get("updated")) is None:
            errors.append(f"{rel_label}: invalid 'updated' ({fm.get('updated')!r}); expected YYYY-MM-DD")

    if "blockers" in fm:
        blk = fm.get("blockers")
        if not isinstance(blk, list) or any(not isinstance(item, str) or not item.strip() for item in blk):
            errors.append(f"{rel_label}: 'blockers' must be a list of non-empty strings (or [])")

    if "version" in fm:
        ver = fm.get("version")
        if isinstance(ver, bool) or not (
            (isinstance(ver, int) and ver >= 0) or (isinstance(ver, str) and bool(ver.strip()))
        ):
            errors.append(f"{rel_label}: 'version' must be a non-empty string or integer, got {ver!r}")

    project_summary: Optional[Dict[str, Any]] = None
    stale_entry: Optional[Dict[str, Any]] = None
    if isinstance(project_id, str) and project_id.strip():
        project_summary = {
            "project_id": project_id,
            "entity": entity,
            "status": status,
            "file": rel_label,
        }
        if last_active_date is not None and status_ok and status not in TERMINAL_STATUS:
            days_quiet = (today - last_active_date).days
            if days_quiet >= stale_days:
                stale_entry = {
                    "project_id": project_id,
                    "entity": entity,
                    "status": status,
                    "last_active": last_active_date.isoformat(),
                    "days_since_active": days_quiet,
                    "file": rel_label,
                }

    return errors, project_summary, stale_entry


def _validate_base_filter_expr(rel_label: str, node: Any, context: str, depth: int = 0) -> List[str]:
    """Validate Obsidian Bases filter node structure (string or and/or/not dict)."""
    if depth > MAX_YAML_DEPTH:
        return [f"{rel_label}: maximum filter nesting depth ({MAX_YAML_DEPTH}) exceeded in {context}"]
    errors: List[str] = []
    if isinstance(node, str):
        if not node.strip():
            errors.append(f"{rel_label}: empty filter expression in {context}")
        return errors
    if isinstance(node, dict):
        if not node:
            errors.append(f"{rel_label}: empty filter mapping in {context}")
            return errors
        for op, val in node.items():
            if op not in ALLOWED_FILTER_OPERATORS:
                errors.append(f"{rel_label}: unknown filter operator {op!r} in {context}")
                continue
            if not isinstance(val, list) or not val:
                errors.append(f"{rel_label}: filter operator {op!r} in {context} must be a non-empty list")
                continue
            for idx, item in enumerate(val):
                errors.extend(
                    _validate_base_filter_expr(rel_label, item, f"{context}.{op}[{idx}]", depth=depth + 1)
                )
        return errors
    errors.append(f"{rel_label}: invalid filter type in {context}: expected string or mapping")
    return errors


def _is_known_base_field(field_name: str, formula_names: Set[str]) -> bool:
    """Check whether a .base referenced field is in the 18-field superset, formula.<k>, or file.*."""
    if field_name in PROJECT_FIELD_SET:
        return True
    if field_name in ALLOWED_BASE_FILE_PROPS:
        return True
    if field_name.startswith("formula."):
        return field_name[len("formula.") :] in formula_names
    return False


def _validate_base_file(rel_label: str, text: str) -> List[str]:
    """Validate structure, types, and referenced property keys of a .base file."""
    errors: List[str] = []
    try:
        data = parse_yaml_mapping(text)
    except YamlParseError as exc:
        return [f"{rel_label}: YAML parse error: {exc}"]

    for top_key in data:
        if top_key not in ALLOWED_BASE_TOP_KEYS:
            errors.append(f"{rel_label}: unknown top-level key {top_key!r}")

    if "filters" in data:
        errors.extend(_validate_base_filter_expr(rel_label, data["filters"], "filters"))

    formula_names: Set[str] = set()
    if "formulas" in data:
        formulas = data["formulas"]
        if not isinstance(formulas, dict):
            errors.append(f"{rel_label}: 'formulas' must be a mapping")
        else:
            for fname, fexpr in formulas.items():
                if not isinstance(fname, str) or not fname.strip():
                    errors.append(f"{rel_label}: invalid formula name {fname!r}")
                elif not isinstance(fexpr, str) or not fexpr.strip():
                    errors.append(f"{rel_label}: formula '{fname}' expression must be a non-empty string")
                else:
                    formula_names.add(fname)

    if "properties" in data:
        props = data["properties"]
        if not isinstance(props, dict):
            errors.append(f"{rel_label}: 'properties' must be a mapping")
        else:
            for prop_key, prop_cfg in props.items():
                if not _is_known_base_field(prop_key, formula_names):
                    errors.append(f"{rel_label}: unknown property reference {prop_key!r} in properties")
                if not isinstance(prop_cfg, dict):
                    errors.append(f"{rel_label}: property config for {prop_key!r} must be a mapping")

    if "views" not in data:
        errors.append(f"{rel_label}: missing required top-level key 'views'")
        return errors

    views = data["views"]
    if not isinstance(views, list) or len(views) == 0:
        errors.append(f"{rel_label}: 'views' must be a non-empty list")
        return errors

    for idx, view in enumerate(views):
        vctx = f"views[{idx}]"
        if not isinstance(view, dict):
            errors.append(f"{rel_label}: {vctx} must be a mapping")
            continue
        vtype = view.get("type")
        vname = view.get("name")
        if not isinstance(vtype, str) or not vtype.strip():
            errors.append(f"{rel_label}: {vctx}.type must be a non-empty string")
        if not isinstance(vname, str) or not vname.strip():
            errors.append(f"{rel_label}: {vctx}.name must be a non-empty string")
        if "filters" in view:
            errors.extend(_validate_base_filter_expr(rel_label, view["filters"], f"{vctx}.filters"))
        if "groupBy" in view:
            gb = view["groupBy"]
            if not isinstance(gb, dict):
                errors.append(f"{rel_label}: {vctx}.groupBy must be a mapping")
            else:
                gb_prop = gb.get("property")
                if not isinstance(gb_prop, str) or not _is_known_base_field(gb_prop, formula_names):
                    errors.append(f"{rel_label}: unknown groupBy property {gb_prop!r} in {vctx}")
                gb_dir = gb.get("direction")
                if gb_dir is not None and gb_dir not in ("ASC", "DESC"):
                    errors.append(f"{rel_label}: invalid groupBy direction {gb_dir!r} in {vctx}")
        if "order" in view:
            order = view["order"]
            if not isinstance(order, list) or not order:
                errors.append(f"{rel_label}: {vctx}.order must be a non-empty list")
            else:
                for col in order:
                    if not isinstance(col, str) or not _is_known_base_field(col, formula_names):
                        errors.append(f"{rel_label}: unknown column {col!r} in {vctx}.order")

    return errors


def _iter_non_code_lines(text: str, line_offset: int = 0) -> List[Tuple[int, str]]:
    """Return (line_no, line) pairs outside fenced code blocks with optional 1-based offset."""
    out: List[Tuple[int, str]] = []
    fence_char: Optional[str] = None
    fence_len = 0
    for idx, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if fence_char is None:
            if stripped.startswith("```"):
                fence_char = "`"
                fence_len = len(stripped) - len(stripped.lstrip("`"))
                continue
            if stripped.startswith("~~~"):
                fence_char = "~"
                fence_len = len(stripped) - len(stripped.lstrip("~"))
                continue
            out.append((idx + line_offset, line))
        else:
            if stripped.startswith(fence_char * fence_len) and stripped.lstrip(fence_char).strip() == "":
                fence_char = None
                fence_len = 0
    return out


def _find_action_ids(text: str) -> List[Tuple[int, str, str, str]]:
    """Return (start, full_id, week, seq) for prefixed and prefix-less action/decision IDs, in text order."""
    found = [
        (m.start(), m.group(0), m.group("week"), m.group("seq"))
        for rx in (ACTION_ID_PREFIXED_RE, ACTION_ID_BARE_RE)
        for m in rx.finditer(text)
    ]
    found.sort()
    return found


def _validate_action_ids_in_file(
    rel_label: str,
    body: str,
    is_ledger: bool,
    seen_definitions: Dict[str, str],
    line_offset: int = 0,
) -> Tuple[List[str], int]:
    """Validate action/decision ID syntax and global uniqueness across ledger files."""
    errors: List[str] = []
    defined_count = 0

    for line_no, line in _iter_non_code_lines(body, line_offset=line_offset):
        # Syntax check on all candidate IDs outside fenced code blocks.
        for _, full_id, week_str, seq_str in _find_action_ids(line):
            week_num = int(week_str)
            seq_num = int(seq_str)
            if not (1 <= week_num <= 53):
                errors.append(
                    f"{rel_label}:{line_no}: invalid ISO week in action/decision ID {full_id!r} (must be 01..53)"
                )
            if len(seq_str) < 2 or seq_num < 1:
                errors.append(
                    f"{rel_label}:{line_no}: invalid sequence in action/decision ID {full_id!r} (must be >= 01)"
                )

        if not is_ledger:
            continue

        stripped = line.strip()
        def_candidates: List[str] = []
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if cells and not re.match(r"^:?-{2,}:?$", cells[0]):
                first_cell = cells[0].strip("`*_ ")
                cell_ids = _find_action_ids(first_cell)
                if cell_ids:
                    def_candidates.append(cell_ids[0][1])
        elif stripped.startswith(("- ", "* ")):
            lead = stripped[2:].strip().lstrip("`*_ ")
            lead_ids = _find_action_ids(lead)
            if lead_ids and lead_ids[0][0] == 0:
                def_candidates.append(lead_ids[0][1])

        for item_id in def_candidates:
            defined_count += 1
            if item_id in seen_definitions:
                errors.append(
                    f"{rel_label}:{line_no}: duplicate global action/decision ID {item_id!r} "
                    f"(already defined in {seen_definitions[item_id]})"
                )
            else:
                seen_definitions[item_id] = f"{rel_label}:{line_no}"

    return errors, defined_count


def _build_link_index(vault_root: Path, md_files: Sequence[Path], base_files: Sequence[Path]) -> Dict[str, Any]:
    """Build lookup tables for Obsidian wikilink resolution within vault_root."""
    root_resolved = vault_root.resolve()
    rel_paths: Set[str] = set()
    by_name: Dict[str, List[str]] = {}
    by_md_stem: Dict[str, List[str]] = {}

    for p in list(md_files) + list(base_files):
        rel = p.resolve().relative_to(root_resolved).as_posix()
        rel_paths.add(rel)
        by_name.setdefault(p.name, []).append(rel)
        if p.suffix == ".md":
            by_md_stem.setdefault(p.stem, []).append(rel)

    return {
        "root": root_resolved,
        "rel_paths": rel_paths,
        "by_name": by_name,
        "by_md_stem": by_md_stem,
    }


def _resolve_wikilink(source_file: Path, target_path: str, link_index: Dict[str, Any]) -> bool:
    """Resolve an Obsidian wikilink target to an existing .md/.base file inside vault_root."""
    root_resolved: Path = link_index["root"]
    rel_paths: Set[str] = link_index["rel_paths"]
    by_name: Dict[str, List[str]] = link_index["by_name"]
    by_md_stem: Dict[str, List[str]] = link_index["by_md_stem"]

    norm = target_path.replace("\\", "/").strip()
    if not norm:
        return True

    candidates: List[Path] = []
    if norm.startswith("/"):
        stripped_root = norm.lstrip("/")
        candidates.append(root_resolved / stripped_root)
        if not stripped_root.endswith((".md", ".base")):
            candidates.append(root_resolved / f"{stripped_root}.md")
    else:
        candidates.append(source_file.parent / norm)
        if not norm.endswith((".md", ".base")):
            candidates.append(source_file.parent / f"{norm}.md")
        candidates.append(root_resolved / norm)
        if not norm.endswith((".md", ".base")):
            candidates.append(root_resolved / f"{norm}.md")

    for cand in candidates:
        try:
            res = cand.resolve(strict=False)
        except OSError:
            continue
        if not res.is_relative_to(root_resolved):
            return False
        rel_cand = res.relative_to(root_resolved).as_posix()
        if rel_cand in rel_paths:
            return True

    if "/" not in norm and norm not in (".", ".."):
        if norm in by_name or norm in by_md_stem:
            return True
    else:
        if ".." in norm.split("/"):
            return False
        suffixes = [f"/{norm}"]
        if not norm.endswith((".md", ".base")):
            suffixes.append(f"/{norm}.md")
        for rel in rel_paths:
            for suf in suffixes:
                if rel.endswith(suf):
                    return True

    return False


def _check_wikilinks_in_file(
    md_file: Path,
    rel_label: str,
    body: str,
    link_index: Dict[str, Any],
    line_offset: int = 0,
) -> Tuple[List[str], int]:
    """Check all [[wikilinks]] outside fenced code blocks and inline code spans."""
    errors: List[str] = []
    checked = 0
    for line_no, line in _iter_non_code_lines(body, line_offset=line_offset):
        cleaned = INLINE_CODE_RE.sub("", line)
        for match in WIKILINK_RE.finditer(cleaned):
            raw_inner = match.group(1).strip()
            target_no_alias = raw_inner.split("|", 1)[0].strip()
            target_path = target_no_alias.split("#", 1)[0].strip()
            if not target_path:
                continue
            checked += 1
            if not _resolve_wikilink(md_file, target_path, link_index):
                errors.append(f"{rel_label}:{line_no}: broken wikilink [[{raw_inner}]]")
    return errors, checked


def run_validate(
    vault_dir: Path,
    stale_days: int,
    today: datetime.date,
    check_links: bool,
    fail_on_stale: bool,
    locale: str = "auto",
) -> Tuple[int, Dict[str, Any]]:
    """Validate an entire dual-link-pm Obsidian vault and return (exit_code, report)."""
    if locale not in LOCALES:
        return 2, {"ok": False, "error": f"invalid locale {locale!r}; allowed={list(LOCALES)}"}
    if not vault_dir.exists() or not vault_dir.is_dir():
        return 2, {
            "ok": False,
            "error": f"vault directory does not exist or is not a directory: {vault_dir}",
        }

    root_resolved = vault_dir.resolve()
    try:
        md_files, base_files = scan_vault_files(root_resolved)
    except VaultBoundaryError as exc:
        return 2, {
            "ok": False,
            "vault_root": str(root_resolved),
            "error": str(exc),
        }

    errors: List[str] = []
    projects: List[Dict[str, Any]] = []
    stale_projects: List[Dict[str, Any]] = []
    seen_project_ids: Dict[str, str] = {}
    seen_action_ids: Dict[str, str] = {}
    action_ids_checked = 0
    wikilinks_checked = 0

    if not base_files:
        errors.append("no .base files found in vault")

    for base_path in base_files:
        rel = base_path.relative_to(root_resolved).as_posix()
        try:
            text = base_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}: unable to read .base file: {exc}")
            continue
        errors.extend(_validate_base_file(rel, text))

    link_index = _build_link_index(root_resolved, md_files, base_files) if check_links else {}

    for md_path in md_files:
        rel = md_path.relative_to(root_resolved).as_posix()
        try:
            text = md_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}: unable to read markdown file: {exc}")
            continue

        try:
            fm, body, body_line_offset = extract_frontmatter(text)
        except YamlParseError as exc:
            errors.append(f"{rel}: frontmatter YAML parse error: {exc}")
            continue

        if fm is None:
            if _looks_like_project_filename(md_path.name):
                errors.append(f"{rel}: project file missing YAML frontmatter")
        elif not fm:
            if _looks_like_project_filename(md_path.name):
                errors.append(f"{rel}: project file has empty YAML frontmatter")
        elif _is_project_candidate(md_path, fm):
            proj_errors, summary, stale_entry = _validate_project_frontmatter(rel, fm, today, stale_days, locale)
            errors.extend(proj_errors)
            if summary is not None:
                pid = summary["project_id"]
                if pid in seen_project_ids:
                    errors.append(f"{rel}: duplicate project_id {pid!r} (already used in {seen_project_ids[pid]})")
                else:
                    seen_project_ids[pid] = rel
                projects.append(summary)
            if stale_entry is not None:
                stale_projects.append(stale_entry)

        aid_errors, aid_count = _validate_action_ids_in_file(
            rel,
            body,
            is_ledger=_is_ledger_file(md_path, fm),
            seen_definitions=seen_action_ids,
            line_offset=body_line_offset,
        )
        errors.extend(aid_errors)
        action_ids_checked += aid_count

        if check_links:
            link_errs, link_count = _check_wikilinks_in_file(
                md_path, rel, body, link_index, line_offset=body_line_offset
            )
            errors.extend(link_errs)
            wikilinks_checked += link_count

    stale_failed = fail_on_stale and len(stale_projects) > 0
    ok = len(errors) == 0 and not stale_failed
    report: Dict[str, Any] = {
        "ok": ok,
        "vault_root": str(root_resolved),
        "today": today.isoformat(),
        "locale": locale,
        "stale_days": stale_days,
        "fail_on_stale": fail_on_stale,
        "check_links": check_links,
        "project_count": len(projects),
        "base_files_checked": len(base_files),
        "markdown_files_checked": len(md_files),
        "action_ids_checked": action_ids_checked,
        "wikilinks_checked": wikilinks_checked,
        "stale_projects": stale_projects,
        "error_count": len(errors),
        "errors": errors,
    }
    return (0 if ok else 1), report


def _entity_title_prefix(entity_slug: str) -> str:
    """Convert entity slug (e.g. 'gamma' or 'north_star') into CamelCase file prefix."""
    parts = [p for p in re.split(r"[-_]+", entity_slug) if p]
    return "".join(part[0].upper() + part[1:] for part in parts)


def _validate_display_name(display_name: str) -> Optional[str]:
    """Validate display_name against path traversal, control/newline chars, and wikilink/YAML injection."""
    stripped = display_name.strip()
    if not stripped:
        return "display-name must not be empty"
    if len(stripped) > 64:
        return "display-name must be <= 64 characters"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in display_name):
        return "display-name must not contain control characters or newlines"
    if any(ch in "\x85\u2028\u2029[]|" for ch in display_name) or len(display_name.splitlines()) != 1:
        return "display-name must not contain Unicode line breaks or wikilink characters"
    if ".." in display_name or "/" in display_name or "\\" in display_name:
        return "display-name must not contain path separators or '..'"
    if '"' in display_name or "'" in display_name:
        return "display-name must not contain quote characters"
    return None


# Slash/backslash look-alikes that some filesystems or sync tools may normalize into separators.
_UNICODE_PATH_SEPARATORS = frozenset("\u2044\u2215\u2216\u29f5\u29f8\u29f9\ufe68\uff0f\uff3c")
_WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}
)


def _validate_projects_dir(name: str) -> Optional[str]:
    """Validate --projects-dir as one safe directory segment (no traversal, separators, or hidden names)."""
    if not name or not name.strip():
        return "projects-dir must not be empty"
    if any(ch.isspace() for ch in name):
        return "projects-dir must not contain whitespace"
    if unicodedata.normalize("NFKC", name) != name:
        return "projects-dir must already be NFKC-normalized (no compatibility look-alike characters)"
    if len(name) > 64:
        return "projects-dir must be <= 64 characters"
    if "/" in name or "\\" in name or any(ch in _UNICODE_PATH_SEPARATORS for ch in name):
        return "projects-dir must be a single directory name without path separators"
    if ".." in name:
        return "projects-dir must not contain '..'"
    if name.startswith("."):
        return "projects-dir must not start with '.'"
    if name.endswith("."):
        return "projects-dir must not end with '.'"
    if any(unicodedata.category(ch) in ("Cc", "Cf", "Zl", "Zp") for ch in name):
        return "projects-dir must not contain control or invisible format characters"
    if any(ch in '<>:"|?*[]#^' for ch in name):
        return "projects-dir must not contain reserved filename or wikilink characters"
    if name.split(".", 1)[0].upper() in _WINDOWS_RESERVED_NAMES:
        return "projects-dir must not be a Windows reserved device name"
    return None


def _render_entity_board_base(entity_slug: str, display_name: str) -> str:
    """Render a clean per-entity Obsidian .base file."""
    return f"""filters:
  and:
    - 'type == "project"'
    - 'entity == "{entity_slug}"'

formulas:
  status_badge: 'if(status == "blocked", "🔴 Blocked", if(status == "active", "🟢 Active", if(status == "paused", "⏸ Paused", if(status == "done", "✅ Done", "📦 Archived"))))'
  blocker_count: 'if(blockers, list(blockers).length, 0)'
  collection_display: 'if(collection_pct.isEmpty(), "TBD", collection_pct.toFixed(0) + "%")'
  days_since_active: 'if(last_active, (today() - date(last_active)).days.round(0), "")'
  is_stale_28d: 'if(status != "done" && status != "archived" && last_active, (today() - date(last_active)).days >= 28, false)'

properties:
  project_id:
    displayName: "Project ID"
  file.name:
    displayName: "Project Page"
  business_line:
    displayName: "Business Line"
  formula.status_badge:
    displayName: "Status"
  owner:
    displayName: "Owner"
  delivery_status:
    displayName: "Delivery"
  acceptance_status:
    displayName: "Acceptance"
  payment_status:
    displayName: "Payment"
  formula.collection_display:
    displayName: "Collected"
  formula.blocker_count:
    displayName: "Blockers"
  next_milestone:
    displayName: "Next Milestone"
  due_date:
    displayName: "Due Date"
  last_active:
    displayName: "Last Active"
  formula.days_since_active:
    displayName: "Quiet Days"
  formula.is_stale_28d:
    displayName: "Stale (>=28d)"

views:
  - type: table
    name: "{display_name} Active Projects"
    filters:
      not:
        - 'status == "archived"'
    order:
      - project_id
      - file.name
      - business_line
      - formula.status_badge
      - owner
      - next_milestone
      - due_date
      - last_active
  - type: table
    name: "{display_name} Blocked & Stale (>=28d)"
    filters:
      or:
        - 'status == "blocked"'
        - 'if(blockers, list(blockers).length > 0, false)'
        - 'status != "done" && status != "archived" && last_active && (today() - date(last_active)).days >= 28'
    order:
      - project_id
      - file.name
      - formula.status_badge
      - formula.blocker_count
      - blockers
      - owner
      - formula.days_since_active
      - formula.is_stale_28d
  - type: table
    name: "{display_name} Delivery x Acceptance x Payment"
    filters:
      not:
        - 'status == "archived"'
    order:
      - project_id
      - file.name
      - delivery_status
      - acceptance_status
      - payment_status
      - formula.collection_display
      - due_date
      - next_milestone
"""


def _render_entity_index_md(
    entity_slug: str,
    prefix: str,
    display_name: str,
    board_filename: str,
    has_portfolio_base: bool,
    today_iso: str,
) -> str:
    """Render an entity project index Markdown page with zero dangling links."""
    nav_links = [
        f"[[{board_filename}|{display_name} Board]]",
        "[[00_Action_Ledger|Action Ledger]]",
    ]
    if has_portfolio_base:
        nav_links.append("[[00_Portfolio_Overview.base|Portfolio Overview]]")
    nav_line = " · ".join(nav_links)

    return f"""---
entity: {entity_slug}
domain: projects
type: project_index
title: "{display_name} Project Index"
version: "1.0"
updated: {today_iso}
---

# {display_name} — Project Index

> **Boards & Ledgers**: {nav_line}

## Active Projects

| Project ID | Page | Business Line | Status | Delivery | Acceptance | Payment |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| *(none yet)* | Add {prefix}-PRJ-001_<ShortTitle>.md | — | — | — | — | — |

## Governance Notes

- Canonical project state lives in each project page's 18-field YAML frontmatter (INV-01).
- Record permanent {prefix}-<YY>W<WW>-D<NN> and {prefix}-<YY>W<WW>-A<NN> items in [[00_Action_Ledger]].
"""


def _render_entity_ledger_md(
    entity_slug: str,
    prefix: str,
    display_name: str,
    board_filename: str,
    has_portfolio_base: bool,
    today_iso: str,
) -> str:
    """Render an entity decision and action ledger Markdown page."""
    nav_links = [
        "[[00_Project_Index|Project Index]]",
        f"[[{board_filename}|{display_name} Board]]",
    ]
    if has_portfolio_base:
        nav_links.append("[[00_Portfolio_Overview.base|Portfolio Overview]]")
    nav_line = " · ".join(nav_links)

    return f"""---
entity: {entity_slug}
domain: projects
type: action_ledger
title: "{display_name} Decision & Action Ledger"
version: "1.0"
updated: {today_iso}
---

# {display_name} — Decision & Action Ledger

> **Navigation**: {nav_line}

## ID Format

- Decisions: {prefix}-<YY>W<WW>-D<NN> (WW in 01..53, NN >= 01, never reused)
- Actions: {prefix}-<YY>W<WW>-A<NN> (WW in 01..53, NN >= 01, never reused)

## Decisions & Action Items

| Global ID | Project | Summary | Owner | Target Date | Status | Source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
"""


def _render_entity_board_base_zh(entity_slug: str, display_name: str) -> str:
    """Render a per-entity Obsidian .base file with Chinese labels and Chinese orthogonal-state enums."""
    return f"""filters:
  and:
    - 'type == "project"'
    - 'entity == "{entity_slug}"'

formulas:
  status_badge: 'if(status == "blocked", "🔴 阻塞", if(status == "active", "🟢 推进中", if(status == "paused", "⏸ 暂停", if(status == "done", "✅ 已完成", "📦 已归档"))))'
  blocker_count: 'if(blockers, list(blockers).length, 0)'
  collection_display: 'if(collection_pct.isEmpty(), "待确认", collection_pct.toFixed(0) + "%")'
  days_since_active: 'if(last_active, (today() - date(last_active)).days.round(0), "")'
  is_stale_28d: 'if(status != "done" && status != "archived" && last_active, (today() - date(last_active)).days >= 28, false)'

properties:
  project_id:
    displayName: "项目编号"
  file.name:
    displayName: "项目单页"
  business_line:
    displayName: "业务线"
  formula.status_badge:
    displayName: "状态"
  owner:
    displayName: "负责人"
  delivery_status:
    displayName: "交付"
  acceptance_status:
    displayName: "验收"
  payment_status:
    displayName: "回款"
  formula.collection_display:
    displayName: "回款比例"
  formula.blocker_count:
    displayName: "阻塞数"
  next_milestone:
    displayName: "下一里程碑"
  due_date:
    displayName: "截止日期"
  last_active:
    displayName: "最近推进"
  formula.days_since_active:
    displayName: "静默天数"
  formula.is_stale_28d:
    displayName: "静默超限(>=28天)"

views:
  - type: table
    name: "{display_name} 在办项目"
    filters:
      not:
        - 'status == "archived"'
    order:
      - project_id
      - file.name
      - business_line
      - formula.status_badge
      - owner
      - next_milestone
      - due_date
      - last_active
  - type: table
    name: "{display_name} 阻塞与静默(>=28天)"
    filters:
      or:
        - 'status == "blocked"'
        - 'if(blockers, list(blockers).length > 0, false)'
        - 'status != "done" && status != "archived" && last_active && (today() - date(last_active)).days >= 28'
    order:
      - project_id
      - file.name
      - formula.status_badge
      - formula.blocker_count
      - blockers
      - owner
      - formula.days_since_active
      - formula.is_stale_28d
  - type: table
    name: "{display_name} 交付 × 验收 × 回款"
    filters:
      not:
        - 'status == "archived"'
    order:
      - project_id
      - file.name
      - delivery_status
      - acceptance_status
      - payment_status
      - formula.collection_display
      - due_date
      - next_milestone
"""


def _render_entity_index_md_zh(
    entity_slug: str,
    prefix: str,
    display_name: str,
    board_filename: str,
    has_portfolio_base: bool,
    today_iso: str,
) -> str:
    """Render a Chinese entity project index page with zero dangling links."""
    nav_links = [
        f"[[{board_filename}|{display_name}项目看板]]",
        "[[00_行动项台账|行动项台账]]",
        "[[00_项目单页模板|项目单页模板]]",
    ]
    if has_portfolio_base:
        nav_links.append("[[00_Portfolio_Overview.base|组合总览]]")
    nav_line = " · ".join(nav_links)

    return f"""---
entity: {entity_slug}
domain: projects
type: project_index
title: "{display_name}项目总表"
version: "1.0"
updated: {today_iso}
---

# {display_name} — 项目总表

> **看板与台账**：{nav_line}

## 在办项目

| 项目编号 | 项目单页 | 业务线 | 状态 | 交付 | 验收 | 回款 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| *（暂无）* | 按模板新建 {prefix}-PRJ-001_<项目简称>.md | — | — | — | — | — |

## 治理说明

- 项目唯一真源是各项目单页的 18 字段 YAML 属性（INV-01）。
- 交付/验收/回款三态在同一页内统一使用中文枚举：交付 `未启动/交付中/已交付/待整改`，验收 `未验收/初验/待终验/已终验`，回款 `未开票/部分回款/待尾款/已结清`。
- 决策与行动项编号 {prefix}-<YY>W<WW>-D<NN> / {prefix}-<YY>W<WW>-A<NN>（或无前缀 <YY>W<WW>-A<NN>）统一登记在 [[00_行动项台账]]。
"""


def _render_entity_ledger_md_zh(
    entity_slug: str,
    prefix: str,
    display_name: str,
    board_filename: str,
    has_portfolio_base: bool,
    today_iso: str,
) -> str:
    """Render a Chinese decision and action ledger page."""
    nav_links = [
        "[[00_项目总表|项目总表]]",
        f"[[{board_filename}|{display_name}项目看板]]",
    ]
    if has_portfolio_base:
        nav_links.append("[[00_Portfolio_Overview.base|组合总览]]")
    nav_line = " · ".join(nav_links)

    return f"""---
entity: {entity_slug}
domain: projects
type: action_ledger
title: "{display_name}决策与行动项台账"
version: "1.0"
updated: {today_iso}
---

# {display_name} — 决策与行动项台账

> **导航**：{nav_line}

## 编号规则

- 决策：{prefix}-<YY>W<WW>-D<NN>（WW 取 01..53，NN >= 01，永不复用）
- 行动项：{prefix}-<YY>W<WW>-A<NN>（亦可省略前缀写作 <YY>W<WW>-A<NN>）

## 决策与行动项

| 全局编号 | 关联项目 | 事项 | 负责人 | 计划节点 | 状态 | 来源 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
"""


def _render_entity_project_template_md_zh(entity_slug: str, prefix: str, today_iso: str) -> str:
    """Render a Chinese project page skeleton kept inside a code fence so it is never counted as a project."""
    return f"""---
entity: {entity_slug}
domain: projects
type: note
title: "项目单页模板"
version: "1.0"
updated: {today_iso}
---

# 项目单页模板

复制下方骨架，另存为 `{prefix}-PRJ-<NNN>_<项目简称>.md`；未核实的回款比例与截止日期保持 `null`。

```yaml
---
entity: {entity_slug}
domain: projects
type: project
project_id: {prefix}-PRJ-001
title: "示例项目"
business_line: "示例业务线"
status: active
owner: "[待定]"
delivery_status: 未启动
acceptance_status: 未验收
payment_status: 未开票
collection_pct: null
next_milestone: "确认启动范围与里程碑计划"
due_date: null
last_active: {today_iso}
blockers: []
version: "1.0"
updated: {today_iso}
---
```

> **导航**：[[00_项目总表|项目总表]] · [[00_行动项台账|行动项台账]]
"""


def run_init_entity(
    vault_dir: Path,
    entity: str,
    prefix: str,
    display_name: str,
    dry_run: bool,
    lang: str = "en",
    projects_dir_name: Optional[str] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Scaffold a new entity directory without ever overwriting existing files."""
    if lang not in ("en", "zh"):
        return 2, {"ok": False, "error": f"invalid --lang {lang!r}; allowed=['en', 'zh']"}
    if projects_dir_name is None:
        projects_dir_name = "10_projects" if lang == "en" else "10_项目"
    pd_err = _validate_projects_dir(projects_dir_name)
    if pd_err is not None:
        return 2, {"ok": False, "error": pd_err}
    if not ENTITY_SLUG_RE.match(entity):
        return 2, {
            "ok": False,
            "error": f"invalid --entity {entity!r}; must match {ENTITY_SLUG_RE.pattern}",
        }
    if not PREFIX_RE.match(prefix):
        return 2, {
            "ok": False,
            "error": f"invalid --prefix {prefix!r}; must match {PREFIX_RE.pattern}",
        }
    dn_err = _validate_display_name(display_name)
    if dn_err is not None:
        return 2, {"ok": False, "error": dn_err}

    if not vault_dir.exists() or not vault_dir.is_dir():
        return 2, {
            "ok": False,
            "error": f"vault directory does not exist or is not a directory: {vault_dir}",
        }

    root_resolved = vault_dir.resolve()
    entity_dir = root_resolved / entity
    projects_dir = entity_dir / projects_dir_name

    for ancestor in (entity_dir, projects_dir):
        if ancestor.is_symlink():
            return 2, {
                "ok": False,
                "error": f"refusing to traverse symlink path inside vault: {ancestor.relative_to(root_resolved)}",
            }
        if not _is_within_root(ancestor, root_resolved):
            return 2, {
                "ok": False,
                "error": f"target directory escapes vault root: {ancestor}",
            }
        if ancestor.exists() and not ancestor.is_dir():
            return 2, {
                "ok": False,
                "error": f"target path exists as a non-directory file: {ancestor.relative_to(root_resolved)}",
            }

    title_prefix = _entity_title_prefix(entity)
    today_iso = datetime.date.today().isoformat()
    has_portfolio_base = (root_resolved / "00_Portfolio_Overview.base").is_file()
    name = display_name.strip()

    planned_files: List[Tuple[Path, str]]
    if lang == "en":
        board_filename = f"00_{title_prefix}_Board.base"
        planned_files = [
            (
                projects_dir / "00_Project_Index.md",
                _render_entity_index_md(entity, prefix, name, board_filename, has_portfolio_base, today_iso),
            ),
            (
                projects_dir / "00_Action_Ledger.md",
                _render_entity_ledger_md(entity, prefix, name, board_filename, has_portfolio_base, today_iso),
            ),
            (projects_dir / board_filename, _render_entity_board_base(entity, name)),
        ]
    else:
        board_filename = f"00_{title_prefix}_项目看板.base"
        planned_files = [
            (
                projects_dir / "00_项目总表.md",
                _render_entity_index_md_zh(entity, prefix, name, board_filename, has_portfolio_base, today_iso),
            ),
            (
                projects_dir / "00_行动项台账.md",
                _render_entity_ledger_md_zh(entity, prefix, name, board_filename, has_portfolio_base, today_iso),
            ),
            (projects_dir / "00_项目单页模板.md", _render_entity_project_template_md_zh(entity, prefix, today_iso)),
            (projects_dir / board_filename, _render_entity_board_base_zh(entity, name)),
        ]

    for target_path, _ in planned_files:
        if target_path.is_symlink() or not _is_within_root(target_path, root_resolved):
            return 2, {
                "ok": False,
                "error": f"target file path violates vault root boundary: {target_path}",
            }

    conflicts = [
        p.relative_to(root_resolved).as_posix() for p, _ in planned_files if p.exists() or p.is_symlink()
    ]
    planned_rel = [p.relative_to(root_resolved).as_posix() for p, _ in planned_files]

    if conflicts:
        return 1, {
            "ok": False,
            "status": "conflict_existing_files",
            "vault_root": str(root_resolved),
            "entity": entity,
            "prefix": prefix,
            "lang": lang,
            "projects_dir": projects_dir_name,
            "display_name": display_name.strip(),
            "dry_run": dry_run,
            "planned": planned_rel,
            "conflicts": conflicts,
            "created": [],
            "message": "Refused to overwrite existing target file(s).",
        }

    if dry_run:
        return 0, {
            "ok": True,
            "status": "dry_run",
            "vault_root": str(root_resolved),
            "entity": entity,
            "prefix": prefix,
            "lang": lang,
            "projects_dir": projects_dir_name,
            "display_name": display_name.strip(),
            "dry_run": True,
            "planned": planned_rel,
            "conflicts": [],
            "created": [],
        }

    try:
        projects_dir.mkdir(parents=True, exist_ok=True)
        created: List[str] = []
        for target_path, content in planned_files:
            with open(target_path, "x", encoding="utf-8") as fh:
                fh.write(content)
            created.append(target_path.relative_to(root_resolved).as_posix())
    except OSError as exc:
        return 2, {
            "ok": False,
            "error": f"filesystem error while scaffolding entity: {exc}",
        }

    return 0, {
        "ok": True,
        "status": "created",
        "vault_root": str(root_resolved),
        "entity": entity,
        "prefix": prefix,
        "lang": lang,
        "projects_dir": projects_dir_name,
        "display_name": display_name.strip(),
        "dry_run": False,
        "planned": planned_rel,
        "conflicts": [],
        "created": created,
    }


def _emit_output(report: Dict[str, Any], as_json: bool, command: str) -> None:
    if as_json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return
    if "error" in report:
        print(f"[ERROR] {report['error']}", file=sys.stderr)
        return
    if command == "validate":
        status = "PASS" if report["ok"] else "FAIL"
        print(
            f"[{status}] projects={report['project_count']} "
            f"bases={report['base_files_checked']} "
            f"md={report['markdown_files_checked']} "
            f"action_ids={report['action_ids_checked']} "
            f"wikilinks={report['wikilinks_checked']} "
            f"stale={len(report['stale_projects'])} "
            f"errors={report['error_count']}"
        )
        for item in report["stale_projects"]:
            print(
                f"  [STALE] {item['project_id']} ({item['file']}): "
                f"last_active={item['last_active']} ({item['days_since_active']}d)"
            )
        for err in report["errors"]:
            print(f"  [ERR] {err}")
    else:
        status = "OK" if report["ok"] else "CONFLICT"
        print(f"[{status}] status={report['status']} entity={report['entity']}")
        for path_str in report.get("created", []):
            print(f"  + {path_str}")
        for path_str in report.get("conflicts", []):
            print(f"  ! exists (not overwritten): {path_str}")
        if report.get("dry_run") and report["ok"]:
            for path_str in report.get("planned", []):
                print(f"  ~ planned: {path_str}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="validate_pm_vault.py",
        description="Validate dual-link-pm Obsidian vaults and scaffold new entities.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate 18-field projects, .base files, IDs, links, and staleness.")
    p_val.add_argument("vault_dir", type=Path, help="Root directory of the Obsidian PM vault.")
    p_val.add_argument("--stale-days", type=int, default=28, help="Staleness threshold in days (default: 28).")
    p_val.add_argument("--today", type=str, default=None, help="Reference date YYYY-MM-DD (default: today).")
    p_val.add_argument("--check-links", action="store_true", help="Verify all [[wikilinks]] resolve inside vault.")
    p_val.add_argument("--fail-on-stale", action="store_true", help="Return non-zero if any project is stale.")
    p_val.add_argument(
        "--locale",
        choices=LOCALES,
        default="auto",
        help="State enum language: auto (each page all-en or all-zh), en, or zh (default: auto).",
    )
    p_val.add_argument("--json", action="store_true", help="Emit JSON output to stdout.")

    p_init = sub.add_parser("init-entity", help="Scaffold a new organizational entity without overwriting files.")
    p_init.add_argument("vault_dir", type=Path, help="Root directory of the Obsidian PM vault.")
    p_init.add_argument("--entity", required=True, help="Lowercase entity slug (^[a-z][a-z0-9_-]{1,31}$).")
    p_init.add_argument("--prefix", required=True, help="Uppercase ID prefix (^[A-Z][A-Z0-9]{1,7}$).")
    p_init.add_argument("--display-name", required=True, help="Human-readable entity display name.")
    p_init.add_argument("--lang", choices=("en", "zh"), default="en", help="Scaffold language (default: en).")
    p_init.add_argument(
        "--projects-dir",
        default=None,
        help="Single-segment projects directory name (default: 10_projects for en, 10_项目 for zh).",
    )
    p_init.add_argument("--dry-run", action="store_true", help="Report planned files without writing to disk.")
    p_init.add_argument("--json", action="store_true", help="Emit JSON output to stdout.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate":
        if args.stale_days < 1:
            report = {"ok": False, "error": f"--stale-days must be >= 1, got {args.stale_days}"}
            _emit_output(report, args.json, "validate")
            return 2
        if args.today is not None:
            today_date = parse_strict_iso_date(args.today)
            if today_date is None:
                report = {"ok": False, "error": f"invalid --today date {args.today!r}; expected valid YYYY-MM-DD"}
                _emit_output(report, args.json, "validate")
                return 2
        else:
            today_date = datetime.date.today()

        rc, report = run_validate(
            vault_dir=args.vault_dir,
            stale_days=args.stale_days,
            today=today_date,
            check_links=args.check_links,
            fail_on_stale=args.fail_on_stale,
            locale=args.locale,
        )
        _emit_output(report, args.json, "validate")
        return rc

    if args.command == "init-entity":
        rc, report = run_init_entity(
            vault_dir=args.vault_dir,
            entity=args.entity,
            prefix=args.prefix,
            display_name=args.display_name,
            dry_run=args.dry_run,
            lang=args.lang,
            projects_dir_name=args.projects_dir,
        )
        _emit_output(report, args.json, "init-entity")
        return rc

    return 2


if __name__ == "__main__":
    sys.exit(main())
