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


class TestSkillStaticContracts(unittest.TestCase):
    """Static structure, Python 3.9 compatibility, and generic public compliance checks."""

    def test_skill_md_line_limit_frontmatter_and_no_wikilinks(self) -> None:
        skill_md = SKILL_ROOT / "SKILL.md"
        text = skill_md.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 180, f"SKILL.md has {len(lines)} lines (> 180)")
        self.assertIn("name: dual-link-pm", text)
        self.assertIn('version: "1.0.0"', text)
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
