#!/usr/bin/env python3
"""Unit, boundary, security, and static contract tests for dual-link-pm."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import ast
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_ROOT / "scripts" / "validate_pm_vault.py"
STARTER_VAULT = SKILL_ROOT / "examples" / "starter-vault"

if str(SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SCRIPT.parent))
import validate_pm_vault  # noqa: E402

REQUIRED_18_FIELDS: Tuple[str, ...] = (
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


def run_cli(args: List[str]) -> Tuple[int, str, str]:
    """Execute validate_pm_vault.py with shell=False and bytecode disabled."""
    proc = subprocess.run(
        [sys.executable, "-B", str(SCRIPT)] + args,
        capture_output=True,
        text=True,
        shell=False,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def make_project_md(overrides: Optional[Dict[str, Optional[str]]] = None, body: str = "") -> str:
    """Build a valid 18-field project Markdown string with optional YAML line overrides."""
    fields: Dict[str, Optional[str]] = {
        "entity": "alpha",
        "domain": "projects",
        "type": "project",
        "project_id": "ALP-PRJ-001",
        "title": '"Demo Project"',
        "business_line": '"Core Platform"',
        "status": "active",
        "owner": '"Delivery Lead"',
        "delivery_status": "in_delivery",
        "acceptance_status": "unaccepted",
        "payment_status": "partial",
        "collection_pct": "50",
        "next_milestone": '"Complete beta rollout"',
        "due_date": "2026-12-30",
        "last_active": "2026-12-10",
        "blockers": "[]",
        "version": '"1.0"',
        "updated": "2026-12-14",
    }
    if overrides:
        for k, v in overrides.items():
            if v is None:
                fields.pop(k, None)
            else:
                fields[k] = v

    fm_lines = ["---"]
    for k, v in fields.items():
        if v is None:
            continue
        if v.startswith("\n"):
            fm_lines.append(f"{k}:{v}")
        else:
            fm_lines.append(f"{k}: {v}")
    fm_lines.append("---")
    if not body:
        body = "\n# Demo Project\n\nLinked to [[00_Action_Ledger]].\n"
    return "\n".join(fm_lines) + "\n" + body


def make_minimal_vault(root: Path, project_md: Optional[str] = None, ledger_md: Optional[str] = None) -> Path:
    """Create a minimal valid vault with one .base file, one ledger, and one project page."""
    proj_dir = root / "alpha" / "10_projects"
    proj_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(STARTER_VAULT / "00_Portfolio_Overview.base", root / "00_Portfolio_Overview.base")
    (proj_dir / "ALP-PRJ-001_Demo.md").write_text(
        project_md if project_md is not None else make_project_md(),
        encoding="utf-8",
    )
    default_ledger = (
        "---\n"
        "entity: alpha\n"
        "domain: projects\n"
        "type: action_ledger\n"
        'version: "1.0"\n'
        "updated: 2026-12-14\n"
        "---\n\n"
        "# Action Ledger\n\n"
        "| Global ID | Project | Summary | Owner | Target Date | Status | Source |\n"
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
        "| `ALP-26W50-A01` | [[ALP-PRJ-001_Demo]] | Follow up | Lead | 2026-12-20 | open | Sync |\n"
    )
    (proj_dir / "00_Action_Ledger.md").write_text(
        ledger_md if ledger_md is not None else default_ledger,
        encoding="utf-8",
    )
    return root


class TestStarterVault(unittest.TestCase):
    """Verify bundled fictional starter-vault passes validation and staleness rules."""

    def test_starter_vault_validate_and_fail_on_stale(self) -> None:
        rc, out, err = run_cli(
            ["validate", str(STARTER_VAULT), "--today", "2026-12-14", "--check-links", "--json"]
        )
        self.assertEqual(rc, 0, f"stderr={err}\nstdout={out}")
        data = json.loads(out)
        self.assertTrue(data["ok"])
        self.assertEqual(data["error_count"], 0)
        self.assertEqual(data["project_count"], 2)
        self.assertEqual(data["base_files_checked"], 3)
        self.assertEqual(data["markdown_files_checked"], 6)
        self.assertGreaterEqual(data["wikilinks_checked"], 10)

        stale_ids = [item["project_id"] for item in data["stale_projects"]]
        self.assertEqual(stale_ids, ["BET-PRJ-001"])
        self.assertEqual(data["stale_projects"][0]["days_since_active"], 34)

        rc_stale, out_stale, _ = run_cli(
            [
                "validate",
                str(STARTER_VAULT),
                "--today",
                "2026-12-14",
                "--check-links",
                "--fail-on-stale",
                "--json",
            ]
        )
        self.assertEqual(rc_stale, 1)
        data_stale = json.loads(out_stale)
        self.assertFalse(data_stale["ok"])
        self.assertEqual(data_stale["error_count"], 0)
        self.assertEqual(len(data_stale["stale_projects"]), 1)


class TestBoundariesAndNegativeCases(unittest.TestCase):
    """Limit +/- 1 boundary checks and exhaustive negative schema/link/security cases."""

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_staleness_boundary_27_vs_28_and_terminal_exemption(self) -> None:
        # 27 days before 2026-12-14 is 2026-11-17 -> NOT stale
        v27 = make_minimal_vault(
            self.tmp / "v27", project_md=make_project_md({"last_active": "2026-11-17"})
        )
        rc27, out27, _ = run_cli(
            ["validate", str(v27), "--today", "2026-12-14", "--fail-on-stale", "--json"]
        )
        self.assertEqual(rc27, 0, out27)
        self.assertEqual(json.loads(out27)["stale_projects"], [])

        # 28 days before 2026-12-14 is 2026-11-16 -> STALE
        v28 = make_minimal_vault(
            self.tmp / "v28", project_md=make_project_md({"last_active": "2026-11-16"})
        )
        rc28, out28, _ = run_cli(
            ["validate", str(v28), "--today", "2026-12-14", "--fail-on-stale", "--json"]
        )
        self.assertEqual(rc28, 1)
        d28 = json.loads(out28)
        self.assertEqual(len(d28["stale_projects"]), 1)
        self.assertEqual(d28["stale_projects"][0]["days_since_active"], 28)

        # Terminal states (done / archived) are exempt even at 100+ days quiet
        for terminal in ("done", "archived"):
            vt = make_minimal_vault(
                self.tmp / f"v_{terminal}",
                project_md=make_project_md({"status": terminal, "last_active": "2026-01-01"}),
            )
            rc_t, out_t, _ = run_cli(
                ["validate", str(vt), "--today", "2026-12-14", "--fail-on-stale", "--json"]
            )
            self.assertEqual(rc_t, 0, out_t)
            self.assertEqual(json.loads(out_t)["stale_projects"], [])

    def test_collection_pct_boundaries(self) -> None:
        for idx, good_val in enumerate(("0", "0.0", "50.5", "100", "null")):
            v = make_minimal_vault(
                self.tmp / f"cp_ok_{idx}",
                project_md=make_project_md({"collection_pct": good_val}),
            )
            rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 0, f"expected pass for collection_pct={good_val}: {out}")

        for idx, bad_val in enumerate(("-1", "-0.1", "100.1", "101", "true", "false", ".nan", ".inf", '"50"')):
            v = make_minimal_vault(
                self.tmp / f"cp_bad_{idx}",
                project_md=make_project_md({"collection_pct": bad_val}),
            )
            rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 1, f"expected failure for collection_pct={bad_val}: {out}")

    def test_calendar_date_leap_year_and_invalid_today(self) -> None:
        v_leap = make_minimal_vault(
            self.tmp / "leap_ok",
            project_md=make_project_md({"due_date": "2024-02-29", "last_active": "2024-02-29", "updated": "2024-02-29"}),
        )
        rc_ok, out_ok, _ = run_cli(["validate", str(v_leap), "--today", "2024-03-01", "--json"])
        self.assertEqual(rc_ok, 0, out_ok)

        for idx, bad_date in enumerate(("2025-02-29", "2026-13-01", "2026-00-10", "2026-1-5")):
            v_bad = make_minimal_vault(
                self.tmp / f"date_bad_{idx}",
                project_md=make_project_md({"due_date": bad_date}),
            )
            rc_bad, out_bad, _ = run_cli(["validate", str(v_bad), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc_bad, 1, f"expected failure for due_date={bad_date}: {out_bad}")

        rc_today, _, _ = run_cli(["validate", str(v_leap), "--today", "2025-02-29", "--json"])
        self.assertEqual(rc_today, 2)

    def test_iso_week_and_sequence_boundaries(self) -> None:
        for idx, good_id in enumerate(("ALP-26W01-A01", "ALP-26W53-D99")):
            ledger = (
                "---\nentity: alpha\ndomain: projects\ntype: action_ledger\nversion: '1.0'\nupdated: 2026-12-14\n---\n"
                f"| `{good_id}` | [[ALP-PRJ-001_Demo]] | Task | Owner | 2026-12-20 | open | Sync |\n"
            )
            v = make_minimal_vault(self.tmp / f"wk_ok_{idx}", ledger_md=ledger)
            rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 0, f"expected pass for {good_id}: {out}")

        for idx, bad_id in enumerate(("ALP-26W00-A01", "ALP-26W54-A01", "ALP-26W10-A00", "ALP-26W10-D0")):
            ledger = (
                "---\nentity: alpha\ndomain: projects\ntype: action_ledger\nversion: '1.0'\nupdated: 2026-12-14\n---\n"
                f"| `{bad_id}` | [[ALP-PRJ-001_Demo]] | Task | Owner | 2026-12-20 | open | Sync |\n"
            )
            v = make_minimal_vault(self.tmp / f"wk_bad_{idx}", ledger_md=ledger)
            rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 1, f"expected failure for {bad_id}: {out}")

    def test_missing_each_of_18_required_fields_fails(self) -> None:
        for field in REQUIRED_18_FIELDS:
            v = make_minimal_vault(
                self.tmp / f"miss_{field}",
                project_md=make_project_md({field: None}),
            )
            rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 1, f"missing '{field}' should fail")
            data = json.loads(out)
            self.assertTrue(
                any(f"missing required field '{field}'" in e for e in data["errors"]),
                f"expected missing '{field}' error, got {data['errors']}",
            )

    def test_invalid_enums_and_blockers_types_fail(self) -> None:
        bad_cases = [
            ("status", "in_progress"),
            ("delivery_status", "shipped"),
            ("acceptance_status", "signed"),
            ("payment_status", "paid"),
            ("domain", "notes"),
            ("entity", "BadUpper"),
            ("blockers", '"not a list"'),
            ("blockers", "[123]"),
            ("version", "true"),
        ]
        for idx, (field, value) in enumerate(bad_cases):
            v = make_minimal_vault(
                self.tmp / f"enum_bad_{idx}",
                project_md=make_project_md({field: value}),
            )
            rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 1, f"expected failure for {field}={value}: {out}")

    def test_duplicate_project_id_and_duplicate_action_id_fail(self) -> None:
        v = make_minimal_vault(self.tmp / "dup_ids")
        (v / "alpha" / "10_projects" / "ALP-PRJ-002_Dup.md").write_text(
            make_project_md({"project_id": "ALP-PRJ-001"}),
            encoding="utf-8",
        )
        rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
        self.assertEqual(rc, 1)
        self.assertTrue(any("duplicate project_id" in e for e in json.loads(out)["errors"]))

        dup_ledger = (
            "---\nentity: alpha\ndomain: projects\ntype: action_ledger\nversion: '1.0'\nupdated: 2026-12-14\n---\n"
            "| `ALP-26W50-A01` | [[ALP-PRJ-001_Demo]] | First | Lead | 2026-12-20 | open | Sync |\n"
            "| `ALP-26W50-A01` | [[ALP-PRJ-001_Demo]] | Second | Lead | 2026-12-21 | open | Sync |\n"
        )
        v_aid = make_minimal_vault(self.tmp / "dup_aid", ledger_md=dup_ledger)
        rc2, out2, _ = run_cli(["validate", str(v_aid), "--today", "2026-12-14", "--json"])
        self.assertEqual(rc2, 1)
        self.assertTrue(any("duplicate global action/decision ID" in e for e in json.loads(out2)["errors"]))

    def test_corrupt_base_files_fail_closed(self) -> None:
        bad_bases = {
            "missing_views": 'filters: \'type == "project"\'\n',
            "empty_views": "views: []\n",
            "unknown_prop": (
                "views:\n"
                "  - type: table\n"
                '    name: "Bad"\n'
                "    order:\n"
                "      - nonexistent_field\n"
            ),
            "undefined_formula": (
                "views:\n"
                "  - type: table\n"
                '    name: "BadFormula"\n'
                "    order:\n"
                "      - formula.not_defined\n"
            ),
            "tab_indent": "views:\n\t- type: table\n",
            "unclosed_quote": 'filters: "unclosed\nviews:\n  - type: table\n    name: "x"\n',
        }
        for name, base_text in bad_bases.items():
            v = make_minimal_vault(self.tmp / f"base_{name}")
            (v / "00_Portfolio_Overview.base").write_text(base_text, encoding="utf-8")
            rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 1, f"expected failure for corrupt .base ({name}): {out}")

    def test_check_links_catches_broken_and_ignores_code_blocks(self) -> None:
        body_with_code = (
            "\n# Demo\n\n"
            "Real link: [[00_Action_Ledger|Ledger]]\n\n"
            "Inline example: `[[fake-inline-target]]`\n\n"
            "```markdown\n"
            "Fenced example: [[fake-fenced-target]]\n"
            "```\n"
        )
        v_ok = make_minimal_vault(self.tmp / "links_ok", project_md=make_project_md(body=body_with_code))
        rc_ok, out_ok, _ = run_cli(["validate", str(v_ok), "--today", "2026-12-14", "--check-links", "--json"])
        self.assertEqual(rc_ok, 0, out_ok)

        body_broken = "\n# Demo\n\nBroken link: [[Does_Not_Exist]]\n"
        v_bad = make_minimal_vault(self.tmp / "links_bad", project_md=make_project_md(body=body_broken))
        rc_bad, out_bad, _ = run_cli(["validate", str(v_bad), "--today", "2026-12-14", "--check-links", "--json"])
        self.assertEqual(rc_bad, 1)
        self.assertTrue(any("broken wikilink" in e for e in json.loads(out_bad)["errors"]))

    def test_symlink_escape_rejected_exit_2(self) -> None:
        outside = self.tmp / "outside_secret.md"
        outside.write_text("# Outside\n", encoding="utf-8")
        v = make_minimal_vault(self.tmp / "sym_vault")
        (v / "alpha" / "10_projects" / "escape.md").symlink_to(outside)

        rc, out, _ = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
        self.assertEqual(rc, 2, out)
        self.assertFalse(json.loads(out)["ok"])


class TestInitEntity(unittest.TestCase):
    """Test init-entity scaffolding, dry-run, no-overwrite, and traversal guards."""

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_dry_run_writes_nothing_then_create_and_validate_passes(self) -> None:
        vault = self.tmp / "new_vault"
        vault.mkdir()

        # Dry run writes nothing
        rc_dry, out_dry, _ = run_cli(
            [
                "init-entity",
                str(vault),
                "--entity",
                "gamma",
                "--prefix",
                "GAM",
                "--display-name",
                "Gamma Labs",
                "--dry-run",
                "--json",
            ]
        )
        self.assertEqual(rc_dry, 0, out_dry)
        d_dry = json.loads(out_dry)
        self.assertTrue(d_dry["ok"])
        self.assertEqual(d_dry["status"], "dry_run")
        self.assertEqual(len(d_dry["planned"]), 3)
        self.assertEqual(list(vault.iterdir()), [])

        # Real creation
        rc_create, out_create, _ = run_cli(
            [
                "init-entity",
                str(vault),
                "--entity",
                "gamma",
                "--prefix",
                "GAM",
                "--display-name",
                "Gamma Labs",
                "--json",
            ]
        )
        self.assertEqual(rc_create, 0, out_create)
        d_create = json.loads(out_create)
        self.assertTrue(d_create["ok"])
        self.assertEqual(d_create["status"], "created")
        self.assertEqual(len(d_create["created"]), 3)

        # Validate the newly scaffolded vault with --check-links
        rc_val, out_val, _ = run_cli(
            ["validate", str(vault), "--today", "2026-12-14", "--check-links", "--json"]
        )
        self.assertEqual(rc_val, 0, out_val)
        d_val = json.loads(out_val)
        self.assertTrue(d_val["ok"])
        self.assertEqual(d_val["base_files_checked"], 1)

        # Customize one file and re-run init-entity: must refuse overwrite
        idx_file = vault / "gamma" / "10_projects" / "00_Project_Index.md"
        sentinel = idx_file.read_text(encoding="utf-8") + "\n<!-- custom sentinel -->\n"
        idx_file.write_text(sentinel, encoding="utf-8")

        rc_dup, out_dup, _ = run_cli(
            [
                "init-entity",
                str(vault),
                "--entity",
                "gamma",
                "--prefix",
                "GAM",
                "--display-name",
                "Gamma Labs",
                "--json",
            ]
        )
        self.assertEqual(rc_dup, 1)
        d_dup = json.loads(out_dup)
        self.assertFalse(d_dup["ok"])
        self.assertEqual(d_dup["status"], "conflict_existing_files")
        self.assertEqual(len(d_dup["conflicts"]), 3)
        self.assertEqual(idx_file.read_text(encoding="utf-8"), sentinel)

    def test_init_entity_rejects_traversal_bad_args_and_symlink_escape_exit_2(self) -> None:
        vault = self.tmp / "guard_vault"
        vault.mkdir()
        outside = self.tmp / "outside_dir"
        outside.mkdir()

        bad_invocations = [
            ["--entity", "../evil", "--prefix", "EVL", "--display-name", "Evil"],
            ["--entity", ".hidden", "--prefix", "HID", "--display-name", "Hidden"],
            ["--entity", "BadUpper", "--prefix", "BAD", "--display-name", "Bad"],
            ["--entity", "ok_slug", "--prefix", "bad", "--display-name", "Bad Prefix"],
            ["--entity", "ok_slug", "--prefix", "A", "--display-name", "Too Short Prefix"],
            ["--entity", "ok_slug", "--prefix", "OKP", "--display-name", "Line1\nLine2"],
            ["--entity", "ok_slug", "--prefix", "OKP", "--display-name", "../escape"],
        ]
        for extra in bad_invocations:
            rc, out, _ = run_cli(["init-entity", str(vault)] + extra + ["--json"])
            self.assertEqual(rc, 2, f"expected exit 2 for {extra}: {out}")

        # Symlinked entity directory escaping vault root
        (vault / "sym_ent").symlink_to(outside)
        rc_sym, out_sym, _ = run_cli(
            [
                "init-entity",
                str(vault),
                "--entity",
                "sym_ent",
                "--prefix",
                "SYM",
                "--display-name",
                "Sym Entity",
                "--json",
            ]
        )
        self.assertEqual(rc_sym, 2, out_sym)


class TestRedTeamRegressions(unittest.TestCase):
    """Regression tests covering all 4 Concerns and 3 Nits from red-team audit."""

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_concern1_missing_frontmatter_on_project_filename_fails_and_utf8_bom_passes(self) -> None:
        # 1. Project filename without YAML frontmatter must fail closed (rc=1)
        v_missing = make_minimal_vault(self.tmp / "c1_missing")
        (v_missing / "alpha" / "10_projects" / "ALP-PRJ-002_NoFrontmatter.md").write_text(
            "# ALP-PRJ-002 Without Frontmatter\n\nLinked to [[00_Action_Ledger]].\n",
            encoding="utf-8",
        )
        rc, out, err = run_cli(
            ["validate", str(v_missing), "--today", "2026-12-14", "--check-links", "--json"]
        )
        self.assertEqual(rc, 1, f"stderr={err}\nstdout={out}")
        data = json.loads(out)
        self.assertFalse(data["ok"])
        self.assertTrue(
            any("missing YAML frontmatter" in e for e in data["errors"]),
            f"expected missing YAML frontmatter error, got {data['errors']}",
        )

        # 2. Valid project file with leading UTF-8 BOM (\ufeff) must pass and be counted
        v_bom = make_minimal_vault(
            self.tmp / "c1_bom",
            project_md="\ufeff" + make_project_md(),
        )
        rc_bom, out_bom, err_bom = run_cli(
            ["validate", str(v_bom), "--today", "2026-12-14", "--check-links", "--json"]
        )
        self.assertEqual(rc_bom, 0, f"stderr={err_bom}\nstdout={out_bom}")
        data_bom = json.loads(out_bom)
        self.assertTrue(data_bom["ok"])
        self.assertEqual(data_bom["project_count"], 1)

    def test_concern2_project_page_named_with_ledger_and_action_does_not_false_duplicate(self) -> None:
        v = make_minimal_vault(self.tmp / "c2_project_ledger_name")
        body = (
            "\n# General Ledger Action Hub\n\n"
            "Tracked in [[00_Action_Ledger]].\n\n"
            "- ALP-26W50-A01: Referenced from project page\n\n"
            "| Global ID | Note |\n"
            "| :--- | :--- |\n"
            "| ALP-26W50-A01 | Cross-referenced action |\n"
        )
        (v / "alpha" / "10_projects" / "ALP-PRJ-002_General_Ledger_Action_Hub.md").write_text(
            make_project_md({"project_id": "ALP-PRJ-002", "title": '"General Ledger Action Hub"'}, body=body),
            encoding="utf-8",
        )
        rc, out, err = run_cli(
            ["validate", str(v), "--today", "2026-12-14", "--check-links", "--json"]
        )
        self.assertEqual(rc, 0, f"stderr={err}\nstdout={out}")
        data = json.loads(out)
        self.assertTrue(data["ok"])
        self.assertEqual(data["project_count"], 2)
        self.assertEqual(data["error_count"], 0)

    def test_concern3_deeply_nested_yaml_fails_closed_without_recursion_traceback(self) -> None:
        deep_lines = [f"{'  ' * i}k{i}:" for i in range(600)]
        deep_lines.append(f"{'  ' * 600}leaf: 1")
        deep_yaml = "\n".join(deep_lines) + "\n"

        # Deeply nested .base file
        v_base = make_minimal_vault(self.tmp / "c3_deep_base")
        (v_base / "00_Portfolio_Overview.base").write_text(deep_yaml, encoding="utf-8")
        rc_b, out_b, err_b = run_cli(["validate", str(v_base), "--today", "2026-12-14", "--json"])
        self.assertEqual(rc_b, 1, f"stderr={err_b}\nstdout={out_b}")
        self.assertNotIn("Traceback", err_b)
        d_b = json.loads(out_b)
        self.assertFalse(d_b["ok"])
        self.assertTrue(any("nesting depth" in e for e in d_b["errors"]), d_b["errors"])

        # Deeply nested frontmatter in Markdown file
        v_fm = make_minimal_vault(
            self.tmp / "c3_deep_fm",
            project_md="---\n" + deep_yaml + "---\n\n# Deep FM\n",
        )
        rc_f, out_f, err_f = run_cli(["validate", str(v_fm), "--today", "2026-12-14", "--json"])
        self.assertEqual(rc_f, 1, f"stderr={err_f}\nstdout={out_f}")
        self.assertNotIn("Traceback", err_f)
        d_f = json.loads(out_f)
        self.assertFalse(d_f["ok"])
        self.assertTrue(any("nesting depth" in e for e in d_f["errors"]), d_f["errors"])

    def test_concern4_init_entity_unicode_newline_wikilink_and_regular_file_ancestor(self) -> None:
        vault = self.tmp / "c4_vault"
        vault.mkdir()

        bad_names = [
            "Gamma\u2028Labs",
            "Gamma\u2029Labs",
            "Gamma\x85Labs",
            "Gamma ]] [[Evil_Broken",
            "Gamma|Pipe",
        ]
        for bad_dn in bad_names:
            rc, out, err = run_cli(
                [
                    "init-entity",
                    str(vault),
                    "--entity",
                    "gamma",
                    "--prefix",
                    "GAM",
                    "--display-name",
                    bad_dn,
                    "--json",
                ]
            )
            self.assertEqual(rc, 2, f"expected rc=2 for {bad_dn!r}: out={out} err={err}")
            self.assertNotIn("Traceback", err)
            self.assertFalse(json.loads(out)["ok"])

        # Target entity path exists as a regular file -> both dry-run and real run fail with rc=2, no overwrite
        blocker_file = vault / "gamma"
        sentinel_text = "do-not-overwrite-regular-file\n"
        blocker_file.write_text(sentinel_text, encoding="utf-8")

        for extra_flags in (["--dry-run", "--json"], ["--json"]):
            rc_f, out_f, err_f = run_cli(
                [
                    "init-entity",
                    str(vault),
                    "--entity",
                    "gamma",
                    "--prefix",
                    "GAM",
                    "--display-name",
                    "Gamma Labs",
                ]
                + extra_flags
            )
            self.assertEqual(rc_f, 2, f"flags={extra_flags} out={out_f} err={err_f}")
            self.assertNotIn("Traceback", err_f)
            self.assertFalse(json.loads(out_f)["ok"])
            self.assertEqual(blocker_file.read_text(encoding="utf-8"), sentinel_text)

    def test_nit1_wikilink_into_ignored_dirs_is_rejected(self) -> None:
        v = make_minimal_vault(
            self.tmp / "n1_ignored",
            project_md=make_project_md(body="\n# Demo\n\nBad link: [[.trash/deleted]]\n"),
        )
        trash_dir = v / ".trash"
        trash_dir.mkdir()
        (trash_dir / "deleted.md").write_text("# Deleted Note\n", encoding="utf-8")

        rc, out, err = run_cli(
            ["validate", str(v), "--today", "2026-12-14", "--check-links", "--json"]
        )
        self.assertEqual(rc, 1, f"stderr={err}\nstdout={out}")
        data = json.loads(out)
        self.assertFalse(data["ok"])
        self.assertTrue(
            any("broken wikilink [[.trash/deleted]]" in e for e in data["errors"]),
            data["errors"],
        )

    def test_nit2_unquoted_apostrophes_in_flow_list_parse_cleanly(self) -> None:
        parsed_two = validate_pm_vault.parse_yaml_mapping("blockers: [Alice's task, Bob's task]")
        self.assertEqual(parsed_two["blockers"], ["Alice's task", "Bob's task"])

        parsed_one = validate_pm_vault.parse_yaml_mapping("blockers: [Alice's task]")
        self.assertEqual(parsed_one["blockers"], ["Alice's task"])

        for idx, val in enumerate(("[Alice's task, Bob's task]", "[Alice's task]")):
            v = make_minimal_vault(
                self.tmp / f"n2_apostrophe_{idx}",
                project_md=make_project_md({"blockers": val}),
            )
            rc, out, err = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 0, f"val={val} stderr={err}\nstdout={out}")
            self.assertTrue(json.loads(out)["ok"])

    def test_nit3_body_warning_line_numbers_include_frontmatter_offset(self) -> None:
        body = (
            "\n"
            "# Line after frontmatter\n"
            "\n"
            "Bad action ID: ALP-26W99-A01\n"
            "Broken link: [[Missing_Exact_Line]]\n"
        )
        md_text = make_project_md(body=body)
        lines = md_text.splitlines()
        expected_action_line = next(i for i, ln in enumerate(lines, 1) if "ALP-26W99-A01" in ln)
        expected_link_line = next(i for i, ln in enumerate(lines, 1) if "Missing_Exact_Line" in ln)
        self.assertGreater(expected_action_line, 20)
        self.assertEqual(expected_link_line, expected_action_line + 1)

        v = make_minimal_vault(self.tmp / "n3_line_offsets", project_md=md_text)
        rc, out, err = run_cli(
            ["validate", str(v), "--today", "2026-12-14", "--check-links", "--json"]
        )
        self.assertEqual(rc, 1, f"stderr={err}\nstdout={out}")
        errors = json.loads(out)["errors"]
        self.assertTrue(
            any(f":{expected_action_line}: invalid ISO week" in e for e in errors),
            f"expected line {expected_action_line} in {errors}",
        )
        self.assertTrue(
            any(f":{expected_link_line}: broken wikilink [[Missing_Exact_Line]]" in e for e in errors),
            f"expected line {expected_link_line} in {errors}",
        )


ZH_LEDGER_HEAD = (
    "---\ntitle: 示例行动项台账\ntype: tracker\n---\n\n"
    "| 全局ID | 事项 | 负责人 | 状态 |\n|:--|:--|:--|:--|\n"
)


class TestV101Bilingual(unittest.TestCase):
    """v1.0.1: bilingual state enums, Chinese ledgers, prefix-less IDs, empty frontmatter, zh scaffolding."""

    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self) -> None:
        self._td.cleanup()

    def _validate(self, vault: Path, *extra: str) -> Tuple[int, Dict]:
        rc, out, err = run_cli(["validate", str(vault), "--today", "2026-12-14", "--json", *extra])
        return rc, json.loads(out) if out else {"stderr": err}

    def _zh_states(self) -> Dict[str, Optional[str]]:
        return {"delivery_status": "交付中", "acceptance_status": "未验收", "payment_status": "未开票"}

    def test_locale_enums_mixing_and_enforcement(self) -> None:
        v_zh = make_minimal_vault(self.tmp / "zh", project_md=make_project_md(self._zh_states()))
        for extra in ((), ("--locale", "auto"), ("--locale", "zh")):
            rc, data = self._validate(v_zh, *extra)
            self.assertEqual(rc, 0, data)
            self.assertEqual(data["project_count"], 1)
        rc_en, data_en = self._validate(v_zh, "--locale", "en")
        self.assertEqual(rc_en, 1)
        self.assertEqual(data_en["error_count"], 3)

        v_en = make_minimal_vault(self.tmp / "en")
        self.assertEqual(self._validate(v_en, "--locale", "en")[0], 0)
        rc_zh, data_zh = self._validate(v_en, "--locale", "zh")
        self.assertEqual(rc_zh, 1)
        self.assertTrue(all("--locale zh is enforced" in e for e in data_zh["errors"]), data_zh)

        for loc in ("auto", "en", "zh"):
            v_mix = make_minimal_vault(
                self.tmp / f"mix_{loc}", project_md=make_project_md({"payment_status": "未开票"})
            )
            rc_mix, data_mix = self._validate(v_mix, "--locale", loc)
            self.assertEqual(rc_mix, 1)
            self.assertTrue(any("mixed-language" in e for e in data_mix["errors"]), data_mix)

        # auto allows different pages to each be pure en or pure zh; forced locales reject the other page
        v_both = make_minimal_vault(self.tmp / "both")
        zh_page = make_project_md({"project_id": "ALP-PRJ-002", **self._zh_states()})
        (v_both / "alpha" / "10_projects" / "ALP-PRJ-002_Zh.md").write_text(zh_page, encoding="utf-8")
        rc_b, data_b = self._validate(v_both)
        self.assertEqual(rc_b, 0, data_b)
        self.assertEqual(data_b["project_count"], 2)
        self.assertEqual(self._validate(v_both, "--locale", "en")[0], 1)
        self.assertEqual(self._validate(v_both, "--locale", "zh")[0], 1)

        for bad in ("已完成", "交付", "Delivered"):
            v_bad = make_minimal_vault(self.tmp / f"bad_{bad}", project_md=make_project_md({"delivery_status": bad}))
            self.assertEqual(self._validate(v_bad)[0], 1, bad)
        rc_loc, _, _ = run_cli(["validate", str(v_en), "--locale", "fr", "--json"])
        self.assertEqual(rc_loc, 2)

    def test_chinese_ledger_prefixless_ids_placeholders_and_duplicates(self) -> None:
        proj_dir = Path("alpha") / "10_projects"
        ledger = ZH_LEDGER_HEAD + (
            "| 26W30-A01 | 示例事项 | 示例负责人 | 进行中，转 26W31-A01 |\n"
            "| `26W31-A01` | 示例事项 | 示例负责人 | 进行中 |\n"
            "| ALPHA-26W31-D01 | 示例决策 | 示例负责人 | 已定 |\n"
            "| 26Wnn-Dxx | 占位符 | — | — |\n"
            "- 26W32-A02 列表项\n"
        )
        v = make_minimal_vault(self.tmp / "zh_ledger")
        (v / proj_dir / "00_示例行动项台账.md").write_text(ledger, encoding="utf-8")
        rc, data = self._validate(v)
        self.assertEqual(rc, 0, data)
        self.assertEqual(data["action_ids_checked"], 1 + 4)  # default English ledger row + four real IDs

        for idx, name in enumerate(("示例追踪台账.md", "示例行动台账.md", "示例决策台账.md")):
            dup = ZH_LEDGER_HEAD + "| 26W30-A01 | 甲 | — | — |\n| 26W30-A01 | 乙 | — | — |\n"
            vd = make_minimal_vault(self.tmp / f"dup_{idx}")
            (vd / proj_dir / name).write_text(dup, encoding="utf-8")
            rc_d, data_d = self._validate(vd)
            self.assertEqual(rc_d, 1, name)
            self.assertTrue(any("duplicate global action/decision ID '26W30-A01'" in e for e in data_d["errors"]))

        # Cross-file duplicate between a Chinese ledger and the English ledger
        vx = make_minimal_vault(self.tmp / "dup_cross")
        (vx / proj_dir / "00_示例行动项台账.md").write_text(
            ZH_LEDGER_HEAD + "| ALP-26W50-A01 | 重复 | — | — |\n", encoding="utf-8"
        )
        self.assertEqual(self._validate(vx)[0], 1)

        for idx, bad in enumerate(("26W00-A01", "26W54-D01", "26W10-A00")):
            vb = make_minimal_vault(self.tmp / f"wk_{idx}")
            (vb / proj_dir / "00_示例行动项台账.md").write_text(
                ZH_LEDGER_HEAD + f"| {bad} | 越界 | — | — |\n", encoding="utf-8"
            )
            self.assertEqual(self._validate(vb)[0], 1, bad)

    def test_action_id_regex_does_not_match_dates_urls_or_versions(self) -> None:
        def ids(text: str) -> List[str]:
            return [item[1] for item in validate_pm_vault._find_action_ids(text)]

        negatives = (
            "2026W50-A01",
            "https://example.com/26W50-A01",
            "v1.26W50-A01",
            "26W50-A01.5",
            "26W50-A01-extra",
            "lower-26W50-A01",
            "x26W50-A01",
            "26W50-A01x",
            "26Wnn-Axx",
            "YYWnn-Dxx",
            "2026-12-14",
            "a=26W50-A01",
            "https://x.io/26W50-A01",
            "26W50-A01-x",
        )
        for text in negatives:
            self.assertEqual(ids(text), [], text)
        for text, expected in (
            ("决策 26W50-D01。", ["26W50-D01"]),
            ("(26W50-A02)", ["26W50-A02"]),
            ("`ALPHA-26W50-A03`", ["ALPHA-26W50-A03"]),
            ("转26W31-A01", ["26W31-A01"]),
            ("see 26W50-A04.", ["26W50-A04"]),
            ("BETA-26W50-A01", ["BETA-26W50-A01"]),
            # Prefixed IDs keep v1.0.0 word-boundary detection, so they are still validated in these contexts
            ("ID:ALP-26W99-A01", ["ALP-26W99-A01"]),
            ("#ALP-26W00-A01", ["ALP-26W00-A01"]),
            ("ALP-26W50-A01/ALP-26W99-A02", ["ALP-26W50-A01", "ALP-26W99-A02"]),
            ("a=ALP-26W99-A01", ["ALP-26W99-A01"]),
            ("?q=ALP-26W99-A01", ["ALP-26W99-A01"]),
            ("ALP-26W99-A01-x", ["ALP-26W99-A01"]),
            ("ALP-26W99-A01.v2", ["ALP-26W99-A01"]),
            ("https://x.io/ALP-26W50-A01", ["ALP-26W50-A01"]),
        ):
            self.assertEqual(ids(text), expected, text)

    def test_prefixed_ids_in_any_context_fail_week_check(self) -> None:
        for idx, text in enumerate(
            (
                "ID:ALP-26W99-A01",
                "#ALP-26W00-A01",
                "ALP-26W50-A01/ALP-26W99-A02",
                "a=ALP-26W99-A01",
                "?q=ALP-26W99-A01",
                "ALP-26W99-A01-x",
                "ALP-26W99-A01.v2",
                "https://x.io/ALP-26W99-A01",
            )
        ):
            v = make_minimal_vault(self.tmp / f"ctx_{idx}")
            (v / "示例纪要.md").write_text(f"# 示例纪要\n\n参考 {text}\n", encoding="utf-8")
            rc, data = self._validate(v)
            self.assertEqual(rc, 1, text)
            self.assertTrue(any("invalid ISO week" in e for e in data["errors"]), (text, data["errors"]))

    def test_prefixless_id_unique_vault_wide_and_distinct_from_prefixed(self) -> None:
        # Same prefix-less ID in two entities' ledgers is a duplicate (vault-wide scope)
        v = make_minimal_vault(self.tmp / "bare_cross")
        (v / "alpha" / "10_projects" / "00_示例行动项台账.md").write_text(
            ZH_LEDGER_HEAD + "| 26W30-A01 | 甲 | — | — |\n", encoding="utf-8"
        )
        beta_dir = v / "beta" / "10_projects"
        beta_dir.mkdir(parents=True)
        (beta_dir / "00_示例行动项台账.md").write_text(
            ZH_LEDGER_HEAD + "| 26W30-A01 | 乙 | — | — |\n", encoding="utf-8"
        )
        rc, data = self._validate(v)
        self.assertEqual(rc, 1)
        self.assertTrue(any("duplicate global action/decision ID '26W30-A01'" in e for e in data["errors"]))

        # Prefixed and prefix-less spellings are different IDs
        v2 = make_minimal_vault(self.tmp / "bare_vs_prefixed")
        (v2 / "alpha" / "10_projects" / "00_示例行动项台账.md").write_text(
            ZH_LEDGER_HEAD + "| 26W50-A01 | 甲 | — | — |\n", encoding="utf-8"
        )
        rc2, data2 = self._validate(v2)
        self.assertEqual(rc2, 0, data2)
        self.assertEqual(data2["action_ids_checked"], 2)

    def test_non_string_state_values_report_errors_without_crash(self) -> None:
        for idx, (field, value) in enumerate(
            (
                ("delivery_status", "[交付中]"),
                ("acceptance_status", "\n  a: b"),
                ("payment_status", "3"),
                ("delivery_status", "null"),
                ("status", "[active]"),
                ("status", "\n  a: b"),
            )
        ):
            v = make_minimal_vault(self.tmp / f"nonstr_{idx}", project_md=make_project_md({field: value}))
            rc, out, err = run_cli(["validate", str(v), "--today", "2026-12-14", "--json"])
            self.assertEqual(rc, 1, (field, value, err))
            self.assertNotIn("Traceback", err)
            errors = json.loads(out)["errors"]
            self.assertTrue(any(f"'{field}'" in e for e in errors), (field, value, errors))

    def test_tab_only_blank_lines_match_space_blank_lines_and_tab_indent_fails(self) -> None:
        for blank in ("   ", "\t", " \t "):
            parsed = validate_pm_vault.parse_yaml_mapping(f"a: 1\n{blank}\nb: 2\n")
            self.assertEqual(parsed, {"a": 1, "b": 2}, repr(blank))
            fm, _, _ = validate_pm_vault.extract_frontmatter(f"---\n{blank}\n---\nbody\n")
            self.assertEqual(fm, {}, repr(blank))
        for bad in ("a:\n\tb: 1\n", "\ta: 1\n", "a: 1\n \tb: 2\n"):
            with self.assertRaises(validate_pm_vault.YamlParseError):
                validate_pm_vault.parse_yaml_mapping(bad)
        v = make_minimal_vault(self.tmp / "tab_fm")
        (v / "示例纪要.md").write_text("---\n\t\n---\n正文\n", encoding="utf-8")
        self.assertEqual(self._validate(v)[0], 0)
        (v / "示例纪要2.md").write_text("---\ntitle: x\n\tkey: v\n---\n正文\n", encoding="utf-8")
        rc, data = self._validate(v)
        self.assertEqual(rc, 1)
        self.assertTrue(any("tab indentation" in e for e in data["errors"]), data)

    def test_project_lookalike_filenames_with_empty_or_missing_header_fail_closed(self) -> None:
        names = ("alp-PRJ-001_x.md", "ABCDEFGHI-PRJ-001_x.md", "ALP-PRJ-X_x.md", "A-PRJ-001_x.md", "示例-PRJ-001_x.md")
        for idx, name in enumerate(names):
            for jdx, header in enumerate(("---\n---\n", "---\n# type: project\n---\n")):
                v = make_minimal_vault(self.tmp / f"look_{idx}_{jdx}")
                (v / "alpha" / "10_projects" / name).write_text(header + "# x\n", encoding="utf-8")
                rc, data = self._validate(v)
                self.assertEqual(rc, 1, (name, header))
                self.assertTrue(any("empty YAML frontmatter" in e for e in data["errors"]), (name, data))
            vm = make_minimal_vault(self.tmp / f"look_missing_{idx}")
            (vm / "alpha" / "10_projects" / name).write_text("# x\n", encoding="utf-8")
            rc_m, data_m = self._validate(vm)
            self.assertEqual(rc_m, 1, name)
            self.assertTrue(any("missing YAML frontmatter" in e for e in data_m["errors"]), (name, data_m))

    def test_ledger_type_protection_for_chinese_names(self) -> None:
        path = Path("示例行动项台账.md")
        for protected in ("project", "project_index", "governance", "note"):
            self.assertFalse(validate_pm_vault._is_ledger_file(path, {"type": protected}), protected)
        self.assertTrue(validate_pm_vault._is_ledger_file(path, {"type": "tracker"}))
        self.assertTrue(validate_pm_vault._is_ledger_file(path, {}))
        self.assertTrue(validate_pm_vault._is_ledger_file(path, None))
        self.assertFalse(validate_pm_vault._is_ledger_file(Path("示例会议纪要.md"), {}))
        self.assertTrue(validate_pm_vault._is_ledger_file(Path("00_Action_Ledger.md"), None))

        # A governance page named like a ledger must not register duplicate definitions
        v = make_minimal_vault(self.tmp / "gov")
        (v / "alpha" / "10_projects" / "00_行动项台账规范.md").write_text(
            "---\ntype: governance\n---\n| 26W30-A01 | 示例 |\n| 26W30-A01 | 示例 |\n", encoding="utf-8"
        )
        rc, data = self._validate(v)
        self.assertEqual(rc, 0, data)
        self.assertEqual(data["action_ids_checked"], 1)

    def test_empty_frontmatter_note_passes_but_project_and_base_fail_closed(self) -> None:
        proj_dir = Path("alpha") / "10_projects"
        for idx, header in enumerate(("---\n---\n", "---\n\n   \n---\n", "---\n# 注释\n---\n")):
            v = make_minimal_vault(self.tmp / f"note_{idx}")
            (v / "示例纪要.md").write_text(header + "# 示例纪要\n\n正文。\n", encoding="utf-8")
            rc, data = self._validate(v)
            self.assertEqual(rc, 0, data)
            self.assertEqual(data["project_count"], 1)

            vp = make_minimal_vault(self.tmp / f"proj_{idx}")
            (vp / proj_dir / "ALPHA-PRJ-002_示例项目.md").write_text(header + "# 示例项目\n", encoding="utf-8")
            rc_p, data_p = self._validate(vp)
            self.assertEqual(rc_p, 1)
            self.assertTrue(any("empty YAML frontmatter" in e for e in data_p["errors"]), data_p)

        for idx, base_text in enumerate(("", "\n\n", "# 仅注释\n", "- a\n- b\n", "plain scalar\n")):
            vb = make_minimal_vault(self.tmp / f"base_{idx}")
            (vb / "00_Empty.base").write_text(base_text, encoding="utf-8")
            rc_b, data_b = self._validate(vb)
            self.assertEqual(rc_b, 1, repr(base_text))
            self.assertTrue(any("00_Empty.base: YAML parse error" in e for e in data_b["errors"]), data_b)

        for idx, bad in enumerate(("---\nkey: [unclosed\n---\n", "---\n\tkey: v\n---\n", "---\n- a\n---\n")):
            vn = make_minimal_vault(self.tmp / f"badyaml_{idx}")
            (vn / "示例纪要.md").write_text(bad + "正文\n", encoding="utf-8")
            rc_n, data_n = self._validate(vn)
            self.assertEqual(rc_n, 1, bad)
            self.assertTrue(any("frontmatter YAML parse error" in e for e in data_n["errors"]), data_n)

        # Unterminated header still fails closed
        vu = make_minimal_vault(self.tmp / "unterminated")
        (vu / "示例纪要.md").write_text("---\n\n正文\n", encoding="utf-8")
        self.assertEqual(self._validate(vu)[0], 1)

    def test_init_entity_zh_scaffold_validates_and_projects_dir(self) -> None:
        vault = self.tmp / "zh_vault"
        vault.mkdir()
        base_args = ["init-entity", str(vault), "--entity", "alpha_zh", "--prefix", "ALPHA", "--display-name", "XX企业"]
        rc_dry, out_dry, _ = run_cli(base_args + ["--lang", "zh", "--dry-run", "--json"])
        self.assertEqual(rc_dry, 0, out_dry)
        d_dry = json.loads(out_dry)
        self.assertEqual(d_dry["projects_dir"], "10_项目")
        self.assertEqual(len(d_dry["planned"]), 4)
        self.assertEqual(list(vault.iterdir()), [])

        rc, out, _ = run_cli(base_args + ["--lang", "zh", "--json"])
        self.assertEqual(rc, 0, out)
        created = json.loads(out)["created"]
        self.assertIn("alpha_zh/10_项目/00_行动项台账.md", created)
        self.assertIn("alpha_zh/10_项目/00_项目总表.md", created)
        self.assertTrue(any(p.endswith(".base") for p in created))

        # Fill a real Chinese project page from the skeleton; the vault must validate in zh and auto
        proj = vault / "alpha_zh" / "10_项目" / "ALPHA-PRJ-001_示例项目.md"
        proj.write_text(
            make_project_md(
                {"entity": "alpha_zh", "project_id": "ALPHA-PRJ-001", **self._zh_states()},
                body="\n# 示例项目\n\n[[00_项目总表]] · [[00_行动项台账]]\n",
            ),
            encoding="utf-8",
        )
        for extra in ((), ("--locale", "zh")):
            rc_v, data_v = self._validate(vault, "--check-links", *extra)
            self.assertEqual(rc_v, 0, data_v)
            self.assertEqual(data_v["project_count"], 1)
            self.assertEqual(data_v["base_files_checked"], 1)

        rc_dup, out_dup, _ = run_cli(base_args + ["--lang", "zh", "--json"])
        self.assertEqual(rc_dup, 1)
        self.assertEqual(len(json.loads(out_dup)["conflicts"]), 4)

        # Custom single-segment projects dir, and default en keeps the v1.0.0 layout
        rc_c, out_c, _ = run_cli(
            ["init-entity", str(vault), "--entity", "beta", "--prefix", "BETA", "--display-name", "Beta",
             "--projects-dir", "20_交付项目", "--json"]
        )
        self.assertEqual(rc_c, 0, out_c)
        self.assertTrue((vault / "beta" / "20_交付项目" / "00_Action_Ledger.md").is_file())
        rc_e, out_e, _ = run_cli(
            ["init-entity", str(vault), "--entity", "gamma", "--prefix", "GAM", "--display-name", "Gamma", "--dry-run", "--json"]
        )
        self.assertEqual(json.loads(out_e)["planned"][0], "gamma/10_projects/00_Project_Index.md")
        self.assertEqual(self._validate(vault, "--check-links")[0], 0)

    def test_init_entity_rejects_unsafe_projects_dir(self) -> None:
        vault = self.tmp / "pd_vault"
        vault.mkdir()
        bad_values = (
            "", " ", "a/b", "a\\b", "..", "a..b", "../x", ".hidden", "x.", " lead", "trail ",
            "a\x00b", "a\nb", "a\tb", "a\u2215b", "a\uff0fb", "a\u29f8b", "a\u2044b", "a\uff3cb",
            "a\u200bb", "a\u2028b", "a:b", "a|b", "x" * 65,
            "a\u3000b", "a b", "\u2025", "\uff0e\uff0e", "a\u2100b", "\uff41", "CON", "con", "nul.txt",
            "Aux", "COM1", "lpt9.md", "PRN.tar.gz",
        )
        for idx, bad in enumerate(bad_values):
            self.assertIsNotNone(validate_pm_vault._validate_projects_dir(bad), repr(bad))
            rc, code_out = validate_pm_vault.run_init_entity(
                vault, f"ent{idx}", "ENT", "Ent", dry_run=False, lang="zh", projects_dir_name=bad
            )
            self.assertEqual(rc, 2, repr(bad))
        rc_cli, _, _ = run_cli(
            ["init-entity", str(vault), "--entity", "ent", "--prefix", "ENT", "--display-name", "Ent",
             "--projects-dir", "../escape", "--json"]
        )
        self.assertEqual(rc_cli, 2)
        rc_lang, _, _ = run_cli(
            ["init-entity", str(vault), "--entity", "ent", "--prefix", "ENT", "--display-name", "Ent", "--lang", "fr"]
        )
        self.assertEqual(rc_lang, 2)
        self.assertEqual(list(vault.iterdir()), [])
        for good in ("10_项目", "projects", "20_交付项目", "a.b", "CONSOLE", "COM10", "10_projects"):
            self.assertIsNone(validate_pm_vault._validate_projects_dir(good), good)


class TestSkillStaticContracts(unittest.TestCase):
    """Static structure, Python 3.9 compatibility, and generic public compliance checks."""

    def test_skill_md_line_limit_frontmatter_and_no_wikilinks(self) -> None:
        skill_md = SKILL_ROOT / "SKILL.md"
        text = skill_md.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 180, f"SKILL.md has {len(lines)} lines (> 180)")
        self.assertIn("name: dual-link-pm", text)
        self.assertIn('version: "1.0.1"', text)
        self.assertIn("license: MIT", text)
        self.assertNotIn("[[", text, "SKILL.md must use relative Markdown links, not wikilinks")

    def test_script_executable_and_py39_syntax_clean(self) -> None:
        self.assertTrue(SCRIPT.is_file())
        mode = SCRIPT.stat().st_mode
        self.assertTrue(bool(mode & stat.S_IXUSR), "validate_pm_vault.py must be executable")
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("from __future__ import annotations", source)
        self.assertIn("sys.dont_write_bytecode = True", source)
        tree = ast.parse(source, filename=str(SCRIPT))
        match_cls = getattr(ast, "Match", None)
        if match_cls is not None:
            for node in ast.walk(tree):
                self.assertNotIsInstance(node, match_cls, "Python 3.10+ match syntax disallowed")
        self.assertNotIn("datetime.UTC", source)
        self.assertNotIn("shell=True", source)

    def test_zero_generic_public_compliance_violations(self) -> None:
        generic_patterns = (
            ("non_commercial_license", re.compile(r"CC[\s-]+BY[\s-]+NC", re.IGNORECASE)),
            ("bare_users_path", re.compile(r"/Users\x2f")),
            ("bare_volumes_path", re.compile(r"/Volumes\x2f")),
            ("generic_bot_id", re.compile(r"\bbot-[0-9]+\b", re.IGNORECASE)),
            (
                "non_example_email",
                re.compile(
                    r"\b[A-Za-z0-9._%+-]+@(?!example\.(?:com|org|net)\b|users\.noreply\.github\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
                ),
            ),
        )
        for dp, dns, fns in os.walk(SKILL_ROOT):
            dns[:] = [d for d in dns if d not in {"__pycache__", ".git"}]
            for fn in fns:
                p = Path(dp) / fn
                try:
                    content = p.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    continue
                for label, pattern in generic_patterns:
                    self.assertIsNone(
                        pattern.search(content),
                        f"forbidden generic pattern ({label}) in {p.relative_to(SKILL_ROOT)}",
                    )


if __name__ == "__main__":
    unittest.main()
