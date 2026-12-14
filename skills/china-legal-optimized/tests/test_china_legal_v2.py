#!/usr/bin/env python3
"""Comprehensive unit, adversarial, and static contract tests for china-legal-optimized v2.0.0."""

from __future__ import annotations

import ast
import json
import os
import re
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_ROOT / "scripts"
LEGAL_CALC = SCRIPTS_DIR / "legal_calc.py"
VERIFY_DOCX = SCRIPTS_DIR / "verify_docx_comments.py"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>
"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
"""


def run_cli(script: Path, args: List[str]) -> Tuple[int, str, str]:
    """Run a skill script as a subprocess without shell invocation or bytecode generation."""
    proc = subprocess.run(
        [sys.executable, "-B", str(script)] + args,
        capture_output=True,
        text=True,
        shell=False,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def build_docx(
    target_path: Path,
    document_body_xml: str,
    *,
    comments_xml: Optional[str] = None,
    header1_body_xml: Optional[str] = None,
    footnotes_body_xml: Optional[str] = None,
    endnotes_body_xml: Optional[str] = None,
    raw_overrides: Optional[Dict[str, bytes]] = None,
    extra_entries: Optional[List[Tuple[str, bytes]]] = None,
) -> Path:
    """Create a valid minimal OOXML .docx file using stdlib zipfile."""
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>{document_body_xml}</w:body></w:document>'
    ).encode("utf-8")

    parts: Dict[str, bytes] = {
        "[Content_Types].xml": CONTENT_TYPES_XML.encode("utf-8"),
        "_rels/.rels": RELS_XML.encode("utf-8"),
        "word/document.xml": doc_xml,
    }
    if comments_xml is not None:
        parts["word/comments.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:comments xmlns:w="{W_NS}">{comments_xml}</w:comments>'
        ).encode("utf-8")
    if header1_body_xml is not None:
        parts["word/header1.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:hdr xmlns:w="{W_NS}">{header1_body_xml}</w:hdr>'
        ).encode("utf-8")
    if footnotes_body_xml is not None:
        parts["word/footnotes.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:footnotes xmlns:w="{W_NS}">{footnotes_body_xml}</w:footnotes>'
        ).encode("utf-8")
    if endnotes_body_xml is not None:
        parts["word/endnotes.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:endnotes xmlns:w="{W_NS}">{endnotes_body_xml}</w:endnotes>'
        ).encode("utf-8")
    if raw_overrides:
        parts.update(raw_overrides)

    with zipfile.ZipFile(target_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in parts.items():
            zf.writestr(name, data)
        if extra_entries:
            for name, data in extra_entries:
                zf.writestr(name, data)
    return target_path


class TestLegalCalcSeverance(unittest.TestCase):
    """Tests for legal_calc.py severance subcommand."""

    def test_standard_n_and_2n_and_n_plus_1(self) -> None:
        rc, out, err = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "15000",
                "--start-date",
                "2020-03-01",
                "--end-date",
                "2026-01-01",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc, 0, err)
        data = json.loads(out)
        self.assertEqual(data["n_base_total"], "90000.00")
        self.assertEqual(data["total_amount"], "90000.00")
        self.assertEqual(data["social_avg_wage_status"], "provided")
        self.assertFalse(data["dual_cap_applied"])

        rc2, out2, err2 = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "2N",
                "--monthly-wage",
                "15000",
                "--start-date",
                "2020-03-01",
                "--end-date",
                "2026-01-01",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc2, 0, err2)
        self.assertEqual(json.loads(out2)["total_amount"], "180000.00")

        rc3, out3, err3 = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N+1",
                "--monthly-wage",
                "15000",
                "--last-month-wage",
                "16500",
                "--start-date",
                "2020-03-01",
                "--end-date",
                "2026-01-01",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc3, 0, err3)
        d3 = json.loads(out3)
        self.assertEqual(d3["notice_pay"], "16500.00")
        self.assertEqual(d3["total_amount"], "106500.00")

    def test_art47_half_and_full_year_boundaries(self) -> None:
        rc1, out1, _ = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "10000",
                "--start-date",
                "2024-01-01",
                "--end-date",
                "2024-06-30",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc1, 0)
        d1 = json.loads(out1)
        self.assertEqual(d1["segments"]["post_2008"]["n_used"], "0.5")
        self.assertEqual(d1["total_amount"], "5000.00")

        rc2, out2, _ = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "10000",
                "--start-date",
                "2024-01-01",
                "--end-date",
                "2024-07-01",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc2, 0)
        d2 = json.loads(out2)
        self.assertEqual(d2["segments"]["post_2008"]["n_used"], "1")
        self.assertEqual(d2["total_amount"], "10000.00")

        rc3, out3, _ = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "10000",
                "--start-date",
                "2024-01-01",
                "--end-date",
                "2024-01-01",
                "--json",
            ],
        )
        self.assertEqual(rc3, 0)
        self.assertEqual(json.loads(out3)["total_amount"], "0.00")

        rc4, out4, _ = run_cli(
            LEGAL_CALC,
            ["severance", "--mode", "N", "--monthly-wage", "10000", "--years", "0.49", "--json"],
        )
        self.assertEqual(rc4, 0)
        self.assertEqual(json.loads(out4)["total_amount"], "5000.00")

        rc5, out5, _ = run_cli(
            LEGAL_CALC,
            ["severance", "--mode", "N", "--monthly-wage", "10000", "--years", "0.5", "--json"],
        )
        self.assertEqual(rc5, 0)
        self.assertEqual(json.loads(out5)["total_amount"], "10000.00")

    def test_pre_post_2008_split_and_dual_cap_limit_plus_minus_one(self) -> None:
        rc, out, err = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "40000",
                "--start-date",
                "1998-01-01",
                "--end-date",
                "2024-01-01",
                "--local-social-avg-wage",
                "8000",
                "--json",
            ],
        )
        self.assertEqual(rc, 0, err)
        d = json.loads(out)
        self.assertTrue(d["segmented_2008"])
        self.assertTrue(d["dual_cap_applied"])
        self.assertEqual(d["segments"]["pre_2008"]["amount"], "400000.00")
        self.assertEqual(d["segments"]["post_2008"]["n_used"], "12")
        self.assertEqual(d["segments"]["post_2008"]["amount"], "288000.00")
        self.assertEqual(d["total_amount"], "688000.00")

        rc_eq, out_eq, _ = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "30000",
                "--years",
                "15",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc_eq, 0)
        d_eq = json.loads(out_eq)
        self.assertFalse(d_eq["dual_cap_applied"])
        self.assertEqual(d_eq["total_amount"], "450000.00")

        rc_gt, out_gt, _ = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "30001",
                "--years",
                "15",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc_gt, 0)
        d_gt = json.loads(out_gt)
        self.assertTrue(d_gt["dual_cap_applied"])
        self.assertEqual(d_gt["total_amount"], "360000.00")

    def test_3x_cap_exact_cent_reconciliation_and_cross_2008_warnings(self) -> None:
        # 10000.004 * 3 = 30000.012 -> cap_3x rounded to 30000.01 -> * 12 == 360000.12 (exact)
        rc, out, err = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "50000",
                "--years",
                "15",
                "--local-social-avg-wage",
                "10000.004",
                "--json",
            ],
        )
        self.assertEqual(rc, 0, err)
        d = json.loads(out)
        self.assertEqual(d["cap_3x_monthly_wage"], "30000.01")
        self.assertEqual(d["segments"]["post_2008"]["wage_base"], "30000.01")
        self.assertEqual(d["total_amount"], "360000.12")

        # 2N crossing 2008-01-01 must emit Art. 25 judicial divergence warning
        rc_2n, out_2n, err_2n = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "2N",
                "--monthly-wage",
                "20000",
                "--start-date",
                "2006-01-01",
                "--end-date",
                "2012-01-01",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc_2n, 0, err_2n)
        d_2n = json.loads(out_2n)
        self.assertTrue(any("25" in w and "2008" in w for w in d_2n["warnings"]))

        # 2-day employment crossing 2008-01-01 triggers double-rounding manual review warning
        rc_short, out_short, err_short = run_cli(
            LEGAL_CALC,
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "10000",
                "--start-date",
                "2007-12-31",
                "--end-date",
                "2008-01-02",
                "--local-social-avg-wage",
                "10000",
                "--json",
            ],
        )
        self.assertEqual(rc_short, 0, err_short)
        d_short = json.loads(out_short)
        self.assertTrue(any("0.5+0.5=1.0" in w for w in d_short["warnings"]))

    def test_missing_local_social_avg_wage_flags_unprovided(self) -> None:
        rc, out, _ = run_cli(
            LEGAL_CALC,
            ["severance", "--mode", "N", "--monthly-wage", "50000", "--years", "15", "--json"],
        )
        self.assertEqual(rc, 0)
        d = json.loads(out)
        self.assertEqual(d["social_avg_wage_status"], "unprovided_verify_local")
        self.assertFalse(d["dual_cap_applied"])
        self.assertTrue(len(d["warnings"]) >= 1)

    def test_invalid_and_overflow_inputs_fail_closed_exit_2(self) -> None:
        bad_cases = [
            ["severance", "--mode", "N", "--monthly-wage", "0", "--years", "3", "--json"],
            ["severance", "--mode", "N", "--monthly-wage", "-100", "--years", "3", "--json"],
            ["severance", "--mode", "N", "--monthly-wage", "NaN", "--years", "3", "--json"],
            ["severance", "--mode", "N", "--monthly-wage", "Infinity", "--years", "3", "--json"],
            ["severance", "--mode", "N", "--monthly-wage", "1e30", "--years", "3", "--json"],
            ["severance", "--mode", "N", "--monthly-wage", "10000", "--years", "1e30", "--json"],
            ["severance", "--mode", "N", "--monthly-wage", "10000", "--years", "-1", "--json"],
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "10000",
                "--start-date",
                "2025-05-01",
                "--end-date",
                "2025-04-01",
                "--json",
            ],
            [
                "severance",
                "--mode",
                "N",
                "--monthly-wage",
                "10000",
                "--years",
                "2",
                "--start-date",
                "2023-01-01",
                "--end-date",
                "2025-01-01",
                "--json",
            ],
        ]
        for case in bad_cases:
            rc, _, _ = run_cli(LEGAL_CALC, case)
            self.assertEqual(rc, 2, f"expected exit 2 for {case}")


class TestLegalCalcOverdueInterest(unittest.TestCase):
    """Tests for legal_calc.py overdue-interest subcommand."""

    def test_annual_multiplier_daily_and_4x_lpr_cap(self) -> None:
        rc, out, err = run_cli(
            LEGAL_CALC,
            [
                "overdue-interest",
                "--principal",
                "100000",
                "--days",
                "365",
                "--annual-rate-pct",
                "3.0",
                "--multiplier",
                "1.5",
                "--lpr-annual-pct",
                "3.0",
                "--json",
            ],
        )
        self.assertEqual(rc, 0, err)
        d = json.loads(out)
        self.assertEqual(d["interest"], "4500.00")
        self.assertEqual(d["total_payable"], "104500.00")
        self.assertEqual(d["lpr_4x_annual_pct"], "12.0000")
        self.assertFalse(d["exceeds_4x_lpr"])

        rc2, out2, err2 = run_cli(
            LEGAL_CALC,
            [
                "overdue-interest",
                "--principal",
                "200000",
                "--days",
                "100",
                "--daily-rate-pct",
                "0.05",
                "--lpr-annual-pct",
                "3.0",
                "--json",
            ],
        )
        self.assertEqual(rc2, 0, err2)
        d2 = json.loads(out2)
        self.assertEqual(d2["interest"], "10000.00")
        self.assertTrue(d2["exceeds_4x_lpr"])

        rc_at, out_at, _ = run_cli(
            LEGAL_CALC,
            [
                "overdue-interest",
                "--principal",
                "100000",
                "--start-date",
                "2026-01-01",
                "--end-date",
                "2026-04-11",
                "--annual-rate-pct",
                "12.00",
                "--lpr-annual-pct",
                "3.0",
                "--json",
            ],
        )
        self.assertEqual(rc_at, 0)
        self.assertFalse(json.loads(out_at)["exceeds_4x_lpr"])

        rc_over, out_over, _ = run_cli(
            LEGAL_CALC,
            [
                "overdue-interest",
                "--principal",
                "100000",
                "--start-date",
                "2026-01-01",
                "--end-date",
                "2026-04-11",
                "--annual-rate-pct",
                "12.01",
                "--lpr-annual-pct",
                "3.0",
                "--json",
            ],
        )
        self.assertEqual(rc_over, 0)
        self.assertTrue(json.loads(out_over)["exceeds_4x_lpr"])

    def test_invalid_and_overflow_overdue_interest_inputs(self) -> None:
        bad_cases = [
            ["overdue-interest", "--principal", "0", "--days", "10", "--annual-rate-pct", "5", "--json"],
            ["overdue-interest", "--principal", "1e30", "--days", "10", "--annual-rate-pct", "5", "--json"],
            ["overdue-interest", "--principal", "1000", "--days", "0", "--annual-rate-pct", "5", "--json"],
            [
                "overdue-interest",
                "--principal",
                "1000",
                "--days",
                "9999999999",
                "--annual-rate-pct",
                "5",
                "--json",
            ],
            ["overdue-interest", "--principal", "1000", "--days", "10", "--annual-rate-pct", "-1", "--json"],
            [
                "overdue-interest",
                "--principal",
                "1000",
                "--days",
                "10",
                "--annual-rate-pct",
                "5",
                "--daily-rate-pct",
                "0.01",
                "--json",
            ],
        ]
        for case in bad_cases:
            rc, _, _ = run_cli(LEGAL_CALC, case)
            self.assertEqual(rc, 2, f"expected exit 2 for {case}")


class TestLegalCalcDeadline(unittest.TestCase):
    """Tests for legal_calc.py deadline subcommand."""

    def test_fail_closed_needs_confirmation(self) -> None:
        rc1, out1, _ = run_cli(LEGAL_CALC, ["deadline", "--type", "civil_appeal_judgment", "--json"])
        self.assertEqual(rc1, 0)
        d1 = json.loads(out1)
        self.assertEqual(d1["status"], "needs_confirmation")
        self.assertIsNone(d1["deadline_date"])

        rc2, out2, _ = run_cli(
            LEGAL_CALC,
            [
                "deadline",
                "--type",
                "civil_appeal_judgment",
                "--trigger-date",
                "2026-10-01",
                "--json",
            ],
        )
        self.assertEqual(rc2, 0)
        d2 = json.loads(out2)
        self.assertEqual(d2["status"], "needs_confirmation")
        self.assertIsNone(d2["deadline_date"])

    def test_all_statutory_types_leap_year_and_overflow_guards(self) -> None:
        cases = [
            ("civil_appeal_judgment", "2026-10-01", "2026-10-16"),
            ("civil_appeal_ruling", "2026-10-01", "2026-10-11"),
            ("labor_litigation_after_arb", "2026-10-01", "2026-10-16"),
            ("labor_arbitration_apply", "2024-02-29", "2025-02-28"),
            ("civil_statute_limitation", "2024-02-29", "2027-02-28"),
        ]
        for dtype, trigger, expected in cases:
            rc, out, err = run_cli(
                LEGAL_CALC,
                [
                    "deadline",
                    "--type",
                    dtype,
                    "--trigger-date",
                    trigger,
                    "--trigger-confirmed",
                    "--json",
                ],
            )
            self.assertEqual(rc, 0, err)
            d = json.loads(out)
            self.assertEqual(d["status"], "ok")
            self.assertEqual(d["deadline_date"], expected, f"mismatch for {dtype}")
            self.assertIn("203", d["holiday_shift_note"])

        rc_cm, out_cm, _ = run_cli(
            LEGAL_CALC,
            [
                "deadline",
                "--type",
                "custom_months",
                "--months",
                "1",
                "--trigger-date",
                "2024-01-31",
                "--trigger-confirmed",
                "--json",
            ],
        )
        self.assertEqual(rc_cm, 0)
        self.assertEqual(json.loads(out_cm)["deadline_date"], "2024-02-29")

        overflow_cases = [
            ["deadline", "--type", "custom_days", "--days", "0", "--json"],
            [
                "deadline",
                "--type",
                "custom_days",
                "--days",
                "9999999999",
                "--trigger-date",
                "2026-01-01",
                "--trigger-confirmed",
                "--json",
            ],
            [
                "deadline",
                "--type",
                "custom_months",
                "--months",
                "999999",
                "--trigger-date",
                "2026-01-01",
                "--trigger-confirmed",
                "--json",
            ],
            [
                "deadline",
                "--type",
                "civil_statute_limitation",
                "--trigger-date",
                "9998-01-01",
                "--trigger-confirmed",
                "--json",
            ],
        ]
        for case in overflow_cases:
            rc_bad, _, _ = run_cli(LEGAL_CALC, case)
            self.assertEqual(rc_bad, 2, f"expected exit 2 for {case}")


class TestVerifyDocxComments(unittest.TestCase):
    """Tests for verify_docx_comments.py OOXML integrity and security checker."""

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)
        self.base_body = (
            "<w:p><w:r><w:t>第一条 合同标的与价款。</w:t></w:r></w:p>"
            "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>表格条款：付款期限为验收后15日内。</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
            "<w:p><w:r><w:t>第二条 违约责任与争议解决。</w:t></w:r></w:p>"
        )
        self.base_header = "<w:p><w:r><w:t>合同编号：HT-2026-001</w:t></w:r></w:p>"
        self.base_footnotes = (
            '<w:footnote w:id="1"><w:p><w:r><w:t>脚注说明：含税价款。</w:t></w:r></w:p></w:footnote>'
        )
        self.base_endnotes = (
            '<w:endnote w:id="1"><w:p><w:r><w:t>尾注说明：以书面签章为准。</w:t></w:r></w:p></w:endnote>'
        )
        self.orig = build_docx(
            self.tmp / "orig.docx",
            self.base_body,
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes,
            endnotes_body_xml=self.base_endnotes,
        )

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_clean_native_comments_pass(self) -> None:
        rev_body = (
            "<w:p>"
            '<w:commentRangeStart w:id="0"/>'
            "<w:r><w:t>第一条 合同标的与价款。</w:t></w:r>"
            '<w:commentRangeEnd w:id="0"/>'
            '<w:r><w:commentReference w:id="0"/></w:r>'
            "</w:p>"
            "<w:tbl><w:tr><w:tc><w:p>"
            '<w:commentRangeStart w:id="1"/>'
            "<w:r><w:t>表格条款：付款期限为验收后15日内。</w:t></w:r>"
            '<w:commentRangeEnd w:id="1"/>'
            '<w:r><w:commentReference w:id="1"/></w:r>'
            "</w:p></w:tc></w:tr></w:tbl>"
            "<w:p><w:r><w:t>第二条 违约责任与争议解决。</w:t></w:r></w:p>"
        )
        comments = (
            '<w:comment w:id="0"><w:p><w:r><w:t>建议明确含税口径。</w:t></w:r></w:p></w:comment>'
            '<w:comment w:id="1"><w:p><w:r><w:t>建议补充逾期付款利息。</w:t></w:r></w:p></w:comment>'
        )
        rev = build_docx(
            self.tmp / "clean_commented.docx",
            rev_body,
            comments_xml=comments,
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes,
            endnotes_body_xml=self.base_endnotes,
        )
        rc, out, err = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc, 0, err)
        d = json.loads(out)
        self.assertTrue(d["ok"])
        self.assertTrue(d["body_text"]["sha256_match"])
        self.assertTrue(d["extra_stories"]["clean"])
        self.assertEqual(d["comment_audit"]["defined_count"], 2)

    def test_single_punctuation_body_edit_fails_with_exact_index(self) -> None:
        rev_body = self.base_body.replace("争议解决。", "争议解决！")
        rev = build_docx(
            self.tmp / "punct_edit.docx",
            rev_body,
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes,
            endnotes_body_xml=self.base_endnotes,
        )
        rc, out, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc, 1)
        d = json.loads(out)
        self.assertFalse(d["ok"])
        self.assertEqual(len(d["body_text"]["diff_paragraphs"]), 1)
        self.assertEqual(d["body_text"]["diff_paragraphs"][0]["index"], 2)

    def test_footnotes_and_endnotes_tampering_and_ins_rejected(self) -> None:
        # Tamper footnote text + sneak <w:ins> into endnotes
        rev = build_docx(
            self.tmp / "fn_tamper.docx",
            self.base_body,
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes.replace("含税价款", "不含税价款"),
            endnotes_body_xml=(
                '<w:endnote w:id="1"><w:p><w:r><w:t>尾注说明：以书面签章为准。</w:t></w:r>'
                '<w:ins w:id="5" w:author="X"><w:r><w:t>附加免责</w:t></w:r></w:ins></w:p></w:endnote>'
            ),
        )
        rc, out, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc, 1)
        d = json.loads(out)
        self.assertFalse(d["extra_stories"]["clean"])
        self.assertEqual(d["tracked_changes"]["delta"]["ins"], 1)

        # Dropping footnotes part silently must also fail
        rev_missing = build_docx(
            self.tmp / "fn_missing.docx",
            self.base_body,
            header1_body_xml=self.base_header,
            endnotes_body_xml=self.base_endnotes,
        )
        rc2, out2, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev_missing), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc2, 1)
        self.assertIn("part_set_mismatch", json.loads(out2)["extra_stories"]["diffs"])

    def test_silent_deletion_of_existing_del_and_deltext_edit_fail(self) -> None:
        orig_with_del = build_docx(
            self.tmp / "orig_del.docx",
            '<w:p><w:r><w:t>第一条 价款条款。</w:t></w:r>'
            '<w:del w:id="1" w:author="A"><w:r><w:delText>旧违约金条款</w:delText></w:r></w:del></w:p>',
        )
        # 1. Silently drop the <w:del> block (v == -1)
        rev_drop_del = build_docx(
            self.tmp / "rev_drop_del.docx",
            "<w:p><w:r><w:t>第一条 价款条款。</w:t></w:r></w:p>",
        )
        rc1, out1, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(orig_with_del), "--reviewed", str(rev_drop_del), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc1, 1)
        d1 = json.loads(out1)
        self.assertFalse(d1["body_text"]["del_sha256_match"])
        self.assertEqual(d1["tracked_changes"]["delta"]["del"], -1)

        # 2. Keep <w:del> count same, but silently mutate <w:delText> content
        rev_edit_del = build_docx(
            self.tmp / "rev_edit_del.docx",
            '<w:p><w:r><w:t>第一条 价款条款。</w:t></w:r>'
            '<w:del w:id="1" w:author="A"><w:r><w:delText>篡改后的删除文本</w:delText></w:r></w:del></w:p>',
        )
        rc2, out2, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(orig_with_del), "--reviewed", str(rev_edit_del), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc2, 1)
        self.assertFalse(json.loads(out2)["body_text"]["del_sha256_match"])

    def test_sneaky_tracked_changes_fail_in_comments_only_and_pass_in_redlines(self) -> None:
        rev_body = (
            "<w:p>"
            '<w:commentRangeStart w:id="0"/>'
            "<w:r><w:t>第一条 合同标的与价款。</w:t></w:r>"
            '<w:ins w:id="10" w:author="Reviewer"><w:r><w:t>（含税）</w:t></w:r></w:ins>'
            '<w:commentRangeEnd w:id="0"/>'
            '<w:r><w:commentReference w:id="0"/></w:r>'
            "</w:p>"
            "<w:tbl><w:tr><w:tc><w:p>"
            '<w:del w:id="11" w:author="Reviewer"><w:r><w:delText>表格条款：</w:delText></w:r></w:del>'
            "<w:r><w:t>付款期限为验收后15日内。</w:t></w:r>"
            "</w:p></w:tc></w:tr></w:tbl>"
            "<w:p><w:r><w:t>第二条 违约责任与争议解决。</w:t></w:r></w:p>"
        )
        comments = '<w:comment w:id="0"><w:p><w:r><w:t>已补税率。</w:t></w:r></w:p></w:comment>'
        rev = build_docx(
            self.tmp / "redlined.docx",
            rev_body,
            comments_xml=comments,
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes,
            endnotes_body_xml=self.base_endnotes,
        )

        rc_co, out_co, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc_co, 1)
        d_co = json.loads(out_co)
        self.assertEqual(d_co["tracked_changes"]["delta"]["ins"], 1)
        self.assertEqual(d_co["tracked_changes"]["delta"]["del"], 1)

        rc_rl, out_rl, err_rl = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev), "--mode", "redlines", "--json"],
        )
        self.assertEqual(rc_rl, 0, err_rl)
        d_rl = json.loads(out_rl)
        self.assertTrue(d_rl["ok"])
        self.assertEqual(d_rl["tracked_changes"]["reviewed"]["ins"], 1)
        self.assertEqual(d_rl["tracked_changes"]["reviewed"]["del"], 1)

    def test_dangling_ref_orphan_comment_and_unclosed_range_fail(self) -> None:
        rev_dangling = build_docx(
            self.tmp / "dangling.docx",
            self.base_body + '<w:p><w:r><w:commentReference w:id="99"/></w:r></w:p>',
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes,
            endnotes_body_xml=self.base_endnotes,
        )
        rc1, out1, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev_dangling), "--mode", "redlines", "--json"],
        )
        self.assertEqual(rc1, 1)
        self.assertIn("99", json.loads(out1)["comment_audit"]["dangling_references"])

        rev_orphan = build_docx(
            self.tmp / "orphan.docx",
            self.base_body,
            comments_xml='<w:comment w:id="7"><w:p><w:r><w:t>孤儿批注</w:t></w:r></w:p></w:comment>',
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes,
            endnotes_body_xml=self.base_endnotes,
        )
        rc2, out2, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev_orphan), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc2, 1)
        self.assertIn("7", json.loads(out2)["comment_audit"]["orphan_definitions"])

        rev_unclosed = build_docx(
            self.tmp / "unclosed.docx",
            '<w:p><w:commentRangeStart w:id="0"/><w:r><w:t>第一条 合同标的与价款。</w:t></w:r>'
            '<w:r><w:commentReference w:id="0"/></w:r></w:p>'
            "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>表格条款：付款期限为验收后15日内。</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
            "<w:p><w:r><w:t>第二条 违约责任与争议解决。</w:t></w:r></w:p>",
            comments_xml='<w:comment w:id="0"><w:p><w:r><w:t>未闭合</w:t></w:r></w:p></w:comment>',
            header1_body_xml=self.base_header,
            footnotes_body_xml=self.base_footnotes,
            endnotes_body_xml=self.base_endnotes,
        )
        rc3, out3, _ = run_cli(
            VERIFY_DOCX,
            ["--orig", str(self.orig), "--reviewed", str(rev_unclosed), "--mode", "comments-only", "--json"],
        )
        self.assertEqual(rc3, 1)
        self.assertIn("0", json.loads(out3)["comment_audit"]["unclosed_range_starts"])

    def test_security_smuggling_traversal_xxe_bomb_deflate_and_encrypted_fail_closed_exit_2(self) -> None:
        # 1. Duplicate zip entry smuggling (same filename written twice)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            dup_docx = build_docx(
                self.tmp / "dup.docx",
                self.base_body,
                extra_entries=[
                    (
                        "word/document.xml",
                        f'<w:document xmlns:w="{W_NS}"><w:body><w:p><w:r><w:t>smuggled</w:t></w:r></w:p></w:body></w:document>'.encode(
                            "utf-8"
                        ),
                    )
                ],
            )
        rc_dup, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(dup_docx), "--json"])
        self.assertEqual(rc_dup, 2)

        # 2. Path traversal entry
        trav_docx = build_docx(
            self.tmp / "trav.docx",
            self.base_body,
            extra_entries=[("../escape.txt", b"bad")],
        )
        rc_trav, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(trav_docx), "--json"])
        self.assertEqual(rc_trav, 2)

        # 3. Billion Laughs / DOCTYPE ENTITY payload
        billion_laughs = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<!DOCTYPE lolz ['
            b'<!ENTITY lol "lol">'
            b'<!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">'
            b"]>"
            b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            b"<w:body><w:p><w:r><w:t>&lol2;</w:t></w:r></w:p></w:body></w:document>"
        )
        xxe_docx = build_docx(
            self.tmp / "xxe.docx",
            self.base_body,
            raw_overrides={"word/document.xml": billion_laughs},
        )
        rc_xxe, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(xxe_docx), "--json"])
        self.assertEqual(rc_xxe, 2)

        # 4. Cumulative XML decompression cap (> 64 MiB across two 35 MiB entries)
        big_text = "A" * (35 * 1024 * 1024)
        big_doc = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<w:document xmlns:w="{W_NS}"><w:body><w:p><w:r><w:t>{big_text}</w:t></w:r></w:p></w:body></w:document>'
        ).encode("utf-8")
        big_hdr = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<w:hdr xmlns:w="{W_NS}"><w:p><w:r><w:t>{big_text}</w:t></w:r></w:p></w:hdr>'
        ).encode("utf-8")
        bomb_docx = build_docx(
            self.tmp / "bomb.docx",
            self.base_body,
            raw_overrides={"word/document.xml": big_doc, "word/header1.xml": big_hdr},
        )
        rc_bomb, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(bomb_docx), "--json"])
        self.assertEqual(rc_bomb, 2)

        # 5. Corrupt Deflate stream inside valid ZIP container
        bad_deflate = self.tmp / "bad_deflate.docx"
        build_docx(bad_deflate, self.base_body)
        raw = bytearray(bad_deflate.read_bytes())
        # Corrupt compressed bytes of word/document.xml using its local header offset
        with zipfile.ZipFile(bad_deflate, "r") as zf:
            info = zf.getinfo("word/document.xml")
            header_off = info.header_offset
        fn_len, ex_len = struct.unpack_from("<HH", raw, header_off + 26)
        data_off = header_off + 30 + fn_len + ex_len
        for idx in range(data_off, min(data_off + 24, len(raw))):
            raw[idx] ^= 0xFF
        bad_deflate.write_bytes(bytes(raw))
        rc_def, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(bad_deflate), "--json"])
        self.assertEqual(rc_def, 2)

        # 6. Encrypted ZIP entry (set encryption bit 0x1 in local & central headers)
        enc_docx = self.tmp / "encrypted.docx"
        build_docx(enc_docx, self.base_body)
        enc_raw = bytearray(enc_docx.read_bytes())
        # Flip general purpose bit 0 in all PK\x03\x04 (offset +6) and PK\x01\x02 (offset +8) headers
        pos = 0
        while True:
            idx = enc_raw.find(b"PK\x03\x04", pos)
            if idx == -1:
                break
            enc_raw[idx + 6] |= 0x01
            pos = idx + 4
        pos = 0
        while True:
            idx = enc_raw.find(b"PK\x01\x02", pos)
            if idx == -1:
                break
            enc_raw[idx + 8] |= 0x01
            pos = idx + 4
        enc_docx.write_bytes(bytes(enc_raw))
        rc_enc, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(enc_docx), "--json"])
        self.assertEqual(rc_enc, 2)

        # 7. Non-zip corrupt file & malformed XML
        corrupt = self.tmp / "corrupt.docx"
        corrupt.write_bytes(b"not a zip archive at all")
        rc_cor, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(corrupt), "--json"])
        self.assertEqual(rc_cor, 2)

        bad_xml = build_docx(
            self.tmp / "bad_xml.docx",
            self.base_body,
            raw_overrides={"word/document.xml": b"<w:document><unclosed>"},
        )
        rc_xml, _, _ = run_cli(VERIFY_DOCX, ["--orig", str(self.orig), "--reviewed", str(bad_xml), "--json"])
        self.assertEqual(rc_xml, 2)


class TestSkillStaticContracts(unittest.TestCase):
    """Static structural, version, Python 3.9, architecture consistency, and Clean-Room checks."""

    def test_skill_md_size_and_frontmatter(self) -> None:
        skill_md = SKILL_ROOT / "SKILL.md"
        text = skill_md.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 250, f"SKILL.md has {len(lines)} lines (> 250)")
        self.assertIn("name: china-legal-optimized", text)
        self.assertIn("version: 2.0.0", text)
        self.assertIn("license: MIT", text)

    def test_all_cited_relative_paths_exist(self) -> None:
        rel_pattern = re.compile(
            r"\b((?:verification|cross-cutting|references|scripts|tests)/[A-Za-z0-9._-]+\.(?:md|py))\b"
        )
        for doc in (SKILL_ROOT / "SKILL.md", SKILL_ROOT / "verification" / "gates.md"):
            content = doc.read_text(encoding="utf-8")
            cited = sorted(set(rel_pattern.findall(content)))
            self.assertTrue(len(cited) >= 5, f"expected relative citations in {doc.name}")
            for rel in cited:
                target = SKILL_ROOT / rel
                self.assertTrue(target.is_file(), f"cited path {rel} in {doc.name} does not exist")

    def test_ten_protocol_files_are_active_v2_and_free_of_drift_or_wikilinks(self) -> None:
        protocol_files = sorted((SKILL_ROOT / "verification").glob("*.md")) + sorted(
            (SKILL_ROOT / "cross-cutting").glob("*.md")
        )
        self.assertEqual(len(protocol_files), 10)
        for p in protocol_files:
            text = p.read_text(encoding="utf-8")
            self.assertIn("status: active", text, f"{p.name} missing status: active")
            self.assertIn("version: 2.0.0", text, f"{p.name} missing version: 2.0.0")
            self.assertIn("last_reviewed: 2026-12-14", text, f"{p.name} missing last_reviewed: 2026-12-14")
            self.assertNotIn("status: draft", text, f"{p.name} still marked draft")
            self.assertNotIn("[[", text, f"{p.name} contains raw Obsidian wikilink")
            self.assertNotIn("knowledge/", text, f"{p.name} contains stale knowledge/ drift")
            self.assertNotIn("framework/", text, f"{p.name} contains stale framework/ drift")
            self.assertNotIn("VERSION.yaml", text, f"{p.name} contains stale VERSION.yaml drift")

    def test_all_references_have_uniform_frontmatter(self) -> None:
        ref_files = sorted((SKILL_ROOT / "references").glob("*.md"))
        self.assertGreaterEqual(len(ref_files), 10)
        for p in ref_files:
            text = p.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"{p.name} missing YAML frontmatter")
            self.assertIn("last_reviewed: 2026-12-14", text, f"{p.name} missing last_reviewed")

    def test_scripts_executable_and_py39_syntax_clean(self) -> None:
        for script in (LEGAL_CALC, VERIFY_DOCX):
            self.assertTrue(script.is_file())
            mode = script.stat().st_mode
            self.assertTrue(bool(mode & stat.S_IXUSR), f"{script.name} not executable")
            source = script.read_text(encoding="utf-8")
            self.assertIn("from __future__ import annotations", source)
            tree = ast.parse(source, filename=str(script))
            match_cls = getattr(ast, "Match", None)
            if match_cls is not None:
                for node in ast.walk(tree):
                    self.assertNotIsInstance(node, match_cls, f"Python 3.10+ match in {script.name}")
            self.assertNotIn("datetime.UTC", source)
            self.assertNotIn("shell=True", source)

    def test_zero_generic_license_or_local_privacy_patterns(self) -> None:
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
                        f"forbidden generic pattern ({label}) detected in {p.relative_to(SKILL_ROOT)}",
                    )


if __name__ == "__main__":
    unittest.main()
