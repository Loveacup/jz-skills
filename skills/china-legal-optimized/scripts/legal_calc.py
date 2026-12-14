#!/usr/bin/env python3
"""Deterministic Mainland China legal calculator (pure Python 3.9+ stdlib).

Supports:
  - severance: N / N+1 / 2N with Labor Contract Law Art. 47 & Art. 97 pre/post-2008 segmentation
  - overdue-interest: exact Decimal interest calculation + optional 4x LPR protection benchmark
  - deadline: statutory litigation/arbitration deadlines with fail-closed trigger confirmation
"""

from __future__ import annotations

import argparse
import calendar
import datetime
import json
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

CUTOFF_2008 = datetime.date(2008, 1, 1)
TWO_PLACES = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")
ZERO = Decimal("0")
HALF = Decimal("0.5")
ONE = Decimal("1")
TWO = Decimal("2")
THREE = Decimal("3")
FOUR = Decimal("4")
TWELVE = Decimal("12")
HUNDRED = Decimal("100")
DAYS_PER_YEAR = Decimal("365")

# Strict safety bounds (fail-closed exit 2 on extreme / overflow inputs)
MAX_MONEY = Decimal("1000000000000000")  # 1e15
MAX_YEARS = Decimal("1000")
MAX_RATE_PCT = Decimal("100000")
MAX_MULTIPLIER = Decimal("1000")
MAX_DAYS = 365000
MAX_MONTHS = 12000

WEEKDAY_ZH: Tuple[str, ...] = (
    "星期一",
    "星期二",
    "星期三",
    "星期四",
    "星期五",
    "星期六",
    "星期日",
)
WEEKDAY_EN: Tuple[str, ...] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)

STATUTORY_DEADLINES: Dict[str, Dict[str, Any]] = {
    "civil_appeal_judgment": {
        "unit": "days",
        "value": 15,
        "basis": "《中华人民共和国民事诉讼法》第171条（不服第一审判决的上诉期为判决书送达之日起15日）",
        "trigger_event": "第一审判决书送达签收之日",
    },
    "civil_appeal_ruling": {
        "unit": "days",
        "value": 10,
        "basis": "《中华人民共和国民事诉讼法》第171条（不服第一审裁定的上诉期为裁定书送达之日起10日）",
        "trigger_event": "第一审裁定书送达签收之日",
    },
    "labor_arbitration_apply": {
        "unit": "months",
        "value": 12,
        "basis": "《中华人民共和国劳动争议调解仲裁法》第27条（劳动争议申请仲裁的时效期间为1年；拖欠劳动报酬存续期间另有特别规则）",
        "trigger_event": "知道或者应当知道权利被侵害之日（拖欠报酬终止情形为劳动关系终止之日）",
    },
    "labor_litigation_after_arb": {
        "unit": "days",
        "value": 15,
        "basis": "《中华人民共和国劳动争议调解仲裁法》第50条（对非终局仲裁裁决不服的起诉期为收到仲裁裁决书之日起15日）",
        "trigger_event": "收到劳动仲裁裁决书之日",
    },
    "civil_statute_limitation": {
        "unit": "months",
        "value": 36,
        "basis": "《中华人民共和国民法典》第188条（向人民法院请求保护民事权利的普通诉讼时效期间为3年）",
        "trigger_event": "知道或者应当知道权利受到损害以及义务人之日",
    },
    "custom_days": {
        "unit": "days",
        "value": None,
        "basis": "自定义按日计算期间（参照《民法典》第201条，开始当日不计入，自下一日开始计算）",
        "trigger_event": "已确认的期间起算触发日",
    },
    "custom_months": {
        "unit": "months",
        "value": None,
        "basis": "自定义按月计算期间（参照《民法典》第202条，到期月对应日为末日，无对应日以月末日为末日）",
        "trigger_event": "已确认的期间起算触发日",
    },
}


class InputValidationError(ValueError):
    """Raised when CLI inputs fail strict fail-closed validation."""


def quantize_money(value: Decimal) -> Decimal:
    """Round money values to 2 decimal places using ROUND_HALF_UP."""
    try:
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    except (InvalidOperation, OverflowError, ValueError) as exc:
        raise InputValidationError(f"numeric overflow while rounding value {value}: {exc}") from exc


def quantize_rate(value: Decimal) -> Decimal:
    """Round percentage rate values to 4 decimal places using ROUND_HALF_UP."""
    try:
        return value.quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
    except (InvalidOperation, OverflowError, ValueError) as exc:
        raise InputValidationError(f"numeric overflow while rounding rate {value}: {exc}") from exc


def parse_decimal(
    raw: str,
    field_name: str,
    *,
    allow_zero: bool = False,
    max_value: Optional[Decimal] = None,
) -> Decimal:
    """Parse finite bounded Decimal value; fail closed on NaN, Infinity, or out-of-range values."""
    text = raw.strip()
    try:
        val = Decimal(text)
    except InvalidOperation as exc:
        raise InputValidationError(f"invalid numeric value for {field_name}: {raw!r}") from exc
    if not val.is_finite():
        raise InputValidationError(f"non-finite numeric value for {field_name}: {raw!r}")
    if allow_zero:
        if val < ZERO:
            raise InputValidationError(f"{field_name} must be >= 0, got {val}")
    else:
        if val <= ZERO:
            raise InputValidationError(f"{field_name} must be > 0, got {val}")
    if max_value is not None and val > max_value:
        raise InputValidationError(f"{field_name} exceeds safe upper bound ({max_value}), got {val}")
    return val


def parse_iso_date(raw: str, field_name: str) -> datetime.date:
    """Parse strict YYYY-MM-DD calendar date."""
    text = raw.strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        raise InputValidationError(f"invalid ISO date (expected YYYY-MM-DD) for {field_name}: {raw!r}")
    try:
        return datetime.date.fromisoformat(text)
    except ValueError as exc:
        raise InputValidationError(f"invalid calendar date for {field_name}: {raw!r}") from exc


def add_months(base: datetime.date, months: int) -> datetime.date:
    """Add calendar months with Civil Code Art. 202 month-end clamping and overflow guard."""
    if abs(months) > MAX_MONTHS:
        raise InputValidationError(f"month offset exceeds safe upper bound ({MAX_MONTHS}): {months}")
    zero_based = (base.month - 1) + months
    year = base.year + (zero_based // 12)
    month = (zero_based % 12) + 1
    if year < datetime.MINYEAR or year > datetime.MAXYEAR:
        raise InputValidationError(f"resulting calendar year out of supported range: {year}")
    try:
        max_day = calendar.monthrange(year, month)[1]
        return datetime.date(year, month, min(base.day, max_day))
    except (OverflowError, ValueError) as exc:
        raise InputValidationError(f"date overflow while adding {months} month(s): {exc}") from exc


def add_days(base: datetime.date, days: int) -> datetime.date:
    """Add calendar days with strict upper-bound and calendar overflow guard."""
    if abs(days) > MAX_DAYS:
        raise InputValidationError(f"day offset exceeds safe upper bound ({MAX_DAYS}): {days}")
    try:
        return base + datetime.timedelta(days=days)
    except (OverflowError, ValueError) as exc:
        raise InputValidationError(f"date overflow while adding {days} day(s): {exc}") from exc


def diff_calendar_ymd(start: datetime.date, end: datetime.date) -> Tuple[int, int, int]:
    """Compute exact (full_years, remaining_full_months, remaining_days) for end >= start."""
    if end < start:
        raise InputValidationError(f"end date {end.isoformat()} precedes start date {start.isoformat()}")
    if end == start:
        return 0, 0, 0
    total_months = (end.year - start.year) * 12 + (end.month - start.month)
    if total_months > MAX_MONTHS:
        raise InputValidationError(f"date span exceeds safe upper bound ({MAX_MONTHS} months)")
    if add_months(start, total_months) > end:
        total_months -= 1
    anchor = add_months(start, total_months)
    rem_days = (end - anchor).days
    return total_months // 12, total_months % 12, rem_days


def art47_n_from_dates(start: datetime.date, end: datetime.date) -> Tuple[Decimal, Dict[str, int]]:
    """Compute Labor Contract Law Art. 47 N coefficient for a date segment."""
    years, months, days = diff_calendar_ymd(start, end)
    if years == 0 and months == 0 and days == 0:
        n_val = ZERO
    elif months == 0 and days == 0:
        n_val = Decimal(years)
    elif months < 6:
        n_val = Decimal(years) + HALF
    else:
        n_val = Decimal(years) + ONE
    return n_val, {"years": years, "months": months, "days": days}


def art47_n_from_years(years_val: Decimal) -> Decimal:
    """Compute Labor Contract Law Art. 47 N coefficient from numeric years."""
    if years_val == ZERO:
        return ZERO
    whole = int(years_val)
    frac = years_val - Decimal(whole)
    if frac == ZERO:
        return Decimal(whole)
    if frac < HALF:
        return Decimal(whole) + HALF
    return Decimal(whole) + ONE


def handle_severance(args: argparse.Namespace) -> Dict[str, Any]:
    """Execute severance calculation (N / N+1 / 2N)."""
    monthly_wage = parse_decimal(args.monthly_wage, "--monthly-wage", max_value=MAX_MONEY)
    last_month_wage: Optional[Decimal] = None
    if args.last_month_wage is not None:
        last_month_wage = parse_decimal(args.last_month_wage, "--last-month-wage", max_value=MAX_MONEY)

    local_social_avg: Optional[Decimal] = None
    if args.local_social_avg_wage is not None:
        local_social_avg = parse_decimal(
            args.local_social_avg_wage, "--local-social-avg-wage", max_value=MAX_MONEY
        )

    has_years = args.years is not None
    has_start = args.start_date is not None
    has_end = args.end_date is not None

    if has_years and (has_start or has_end):
        raise InputValidationError("cannot combine --years with --start-date/--end-date")
    if not has_years and not (has_start and has_end):
        raise InputValidationError("provide either --years or both --start-date and --end-date")

    warnings: List[str] = []
    assumptions: List[str] = [
        "每段工龄按《劳动合同法》第47条换算：0日计0，不满6个月计0.5，满6个月不满1年计1.0。",
        "若适用3倍社平封顶，先按分四舍五入确定月基数上限 cap_3x = round(3 × 社平工资, 2)，再乘以对应分段年数，确保展示基数与汇总金额精确对账。",
    ]

    pre_n_raw = ZERO
    post_n_raw = ZERO
    segmented_2008 = False
    pre_detail: Optional[Dict[str, Any]] = None
    post_detail: Optional[Dict[str, Any]] = None
    input_tenure: Dict[str, Any]

    if has_years:
        years_dec = parse_decimal(args.years, "--years", allow_zero=True, max_value=MAX_YEARS)
        post_n_raw = art47_n_from_years(years_dec)
        input_tenure = {"mode": "years", "years": str(years_dec)}
        assumptions.append("未提供具体入职日期，默认按2008年1月1日之后适用《劳动合同法》第47条计算。")
    else:
        start_dt = parse_iso_date(args.start_date, "--start-date")
        end_dt = parse_iso_date(args.end_date, "--end-date")
        if end_dt < start_dt:
            raise InputValidationError(
                f"--end-date ({end_dt.isoformat()}) must be >= --start-date ({start_dt.isoformat()})"
            )
        total_y, total_m, _total_d = diff_calendar_ymd(start_dt, end_dt)
        input_tenure = {
            "mode": "dates",
            "start_date": start_dt.isoformat(),
            "end_date": end_dt.isoformat(),
        }
        if start_dt < CUTOFF_2008:
            segmented_2008 = True
            pre_end = min(end_dt, CUTOFF_2008)
            pre_n_raw, pre_ymd = art47_n_from_dates(start_dt, pre_end)
            pre_detail = {
                "start_date": start_dt.isoformat(),
                "end_date": pre_end.isoformat(),
                "calendar_span": pre_ymd,
                "n_months": str(pre_n_raw),
            }
            assumptions.append(
                "入职早于2008-01-01，依《劳动合同法》第97条按2008-01-01分段；2008年前段不适用3倍社平与12年双重封顶（各地对2008年前不满6个月的实务口径可能存在差异，请结合管辖地核验）。"
            )
            if end_dt > CUTOFF_2008:
                post_n_raw, post_ymd = art47_n_from_dates(CUTOFF_2008, end_dt)
                post_detail = {
                    "start_date": CUTOFF_2008.isoformat(),
                    "end_date": end_dt.isoformat(),
                    "calendar_span": post_ymd,
                    "n_months": str(post_n_raw),
                }
                if total_y == 0 and total_m < 6 and pre_n_raw > ZERO and post_n_raw > ZERO:
                    warnings.append(
                        "总在职时长不满6个月，但因跨越2008-01-01节点机械拆分为前后两段各自进位（0.5+0.5=1.0），实务中存在合并按总工龄0.5个月处理的争议，请务必人工复核并核对当地裁判口径。"
                    )
            else:
                post_n_raw = ZERO
                post_detail = {
                    "start_date": CUTOFF_2008.isoformat(),
                    "end_date": CUTOFF_2008.isoformat(),
                    "calendar_span": {"years": 0, "months": 0, "days": 0},
                    "n_months": "0",
                }
        else:
            post_n_raw, post_ymd = art47_n_from_dates(start_dt, end_dt)
            post_detail = {
                "start_date": start_dt.isoformat(),
                "end_date": end_dt.isoformat(),
                "calendar_span": post_ymd,
                "n_months": str(post_n_raw),
            }

    cap_3x: Optional[Decimal] = None
    dual_cap_applied = False
    if local_social_avg is None:
        social_avg_status = "unprovided_verify_local"
        post_base = monthly_wage
        post_n_used = post_n_raw
        warnings.append(
            "未提供当地上年度职工月平均工资（L3地方标准），未执行3倍社平工资及12年双重封顶校验；请先经公开官方源核验当地社平工资后复算。"
        )
    else:
        social_avg_status = "provided"
        cap_3x = quantize_money(local_social_avg * THREE)
        if monthly_wage > cap_3x:
            dual_cap_applied = True
            post_base = cap_3x
            post_n_used = min(post_n_raw, TWELVE)
        else:
            post_base = monthly_wage
            post_n_used = post_n_raw

    pre_amount = quantize_money(monthly_wage * pre_n_raw)
    post_amount = quantize_money(post_base * post_n_used)
    n_total = quantize_money(pre_amount + post_amount)

    notice_pay = ZERO
    notice_pay_basis: Optional[str] = None
    if args.mode == "N":
        total_amount = n_total
    elif args.mode == "N+1":
        if last_month_wage is not None:
            notice_pay = quantize_money(last_month_wage)
            notice_pay_basis = "last_month_wage_uncapped (《劳动合同法实施条例》第20条按上一个月工资标准)"
        else:
            notice_pay = quantize_money(monthly_wage)
            notice_pay_basis = "monthly_wage_fallback (未单独提供 --last-month-wage，暂按月平均工资估算，核验上月实际工资后复算)"
            warnings.append("N+1 模式未单独提供 --last-month-wage，代通知金暂按 --monthly-wage 计算。")
        total_amount = quantize_money(n_total + notice_pay)
    elif args.mode == "2N":
        total_amount = quantize_money(n_total * TWO)
        if segmented_2008:
            warnings.append(
                "2N 赔偿金跨越 2008-01-01：依据《劳动合同法实施条例》第25条，赔偿金计算年限自用工之日起计算，部分地区法院对2N是否分段及是否统一适用3倍社平/12年双封顶存在司法实践分歧，请务必核验管辖地最新裁判口径。"
            )
    else:
        raise InputValidationError(f"unsupported mode: {args.mode}")

    return {
        "status": "ok",
        "calculator": "severance",
        "mode": args.mode,
        "input": {
            "monthly_wage": str(quantize_money(monthly_wage)),
            "last_month_wage": str(quantize_money(last_month_wage)) if last_month_wage is not None else None,
            "local_social_avg_wage": str(quantize_money(local_social_avg)) if local_social_avg is not None else None,
            "tenure": input_tenure,
        },
        "social_avg_wage_status": social_avg_status,
        "cap_3x_monthly_wage": str(cap_3x) if cap_3x is not None else None,
        "dual_cap_applied": dual_cap_applied,
        "segmented_2008": segmented_2008,
        "segments": {
            "pre_2008": {
                "detail": pre_detail,
                "wage_base": str(quantize_money(monthly_wage)),
                "n_used": str(pre_n_raw),
                "capped": False,
                "amount": str(pre_amount),
            },
            "post_2008": {
                "detail": post_detail,
                "wage_base": str(quantize_money(post_base)),
                "n_raw": str(post_n_raw),
                "n_used": str(post_n_used),
                "capped": dual_cap_applied,
                "amount": str(post_amount),
            },
        },
        "n_base_total": str(n_total),
        "notice_pay": str(notice_pay) if args.mode == "N+1" else None,
        "notice_pay_basis": notice_pay_basis,
        "total_amount": str(total_amount),
        "statutory_basis": "《中华人民共和国劳动合同法》第40条、第47条、第87条、第97条；《劳动合同法实施条例》第20条、第25条",
        "assumptions": assumptions,
        "warnings": warnings,
    }


def handle_overdue_interest(args: argparse.Namespace) -> Dict[str, Any]:
    """Execute overdue interest / liquidated damages calculation with optional 4x LPR check."""
    principal = parse_decimal(args.principal, "--principal", max_value=MAX_MONEY)

    has_days = args.days is not None
    has_start = args.start_date is not None
    has_end = args.end_date is not None

    if has_days and (has_start or has_end):
        raise InputValidationError("cannot combine --days with --start-date/--end-date")
    if not has_days and not (has_start and has_end):
        raise InputValidationError("provide either --days or both --start-date and --end-date")

    start_iso: Optional[str] = None
    end_iso: Optional[str] = None
    if has_days:
        if args.days <= 0 or args.days > MAX_DAYS:
            raise InputValidationError(f"--days must be in 1..{MAX_DAYS}, got {args.days}")
        days = int(args.days)
    else:
        start_dt = parse_iso_date(args.start_date, "--start-date")
        end_dt = parse_iso_date(args.end_date, "--end-date")
        days = (end_dt - start_dt).days
        if days <= 0 or days > MAX_DAYS:
            raise InputValidationError(
                f"day span between --start-date and --end-date must be in 1..{MAX_DAYS}, got {days}"
            )
        start_iso = start_dt.isoformat()
        end_iso = end_dt.isoformat()

    has_annual = args.annual_rate_pct is not None
    has_daily = args.daily_rate_pct is not None
    if has_annual == has_daily:
        raise InputValidationError("provide exactly one of --annual-rate-pct or --daily-rate-pct")

    if args.rate_source_date is not None:
        parse_iso_date(args.rate_source_date, "--rate-source-date")
    if args.lpr_source_date is not None:
        parse_iso_date(args.lpr_source_date, "--lpr-source-date")

    warnings: List[str] = []
    if has_annual:
        annual_rate_pct = parse_decimal(
            args.annual_rate_pct, "--annual-rate-pct", allow_zero=True, max_value=MAX_RATE_PCT
        )
        multiplier = (
            parse_decimal(args.multiplier, "--multiplier", max_value=MAX_MULTIPLIER)
            if args.multiplier is not None
            else ONE
        )
        effective_annual_pct = annual_rate_pct * multiplier
        interest_raw = principal * (effective_annual_pct / HUNDRED) * Decimal(days) / DAYS_PER_YEAR
        rate_mode = "annual"
        formula = f"{quantize_money(principal)} * ({annual_rate_pct}% * {multiplier}) * {days} / 365"
    else:
        if args.multiplier is not None:
            raise InputValidationError("--multiplier can only be used with --annual-rate-pct")
        daily_rate_pct = parse_decimal(
            args.daily_rate_pct, "--daily-rate-pct", allow_zero=True, max_value=MAX_RATE_PCT
        )
        effective_annual_pct = daily_rate_pct * DAYS_PER_YEAR
        interest_raw = principal * (daily_rate_pct / HUNDRED) * Decimal(days)
        rate_mode = "daily"
        formula = f"{quantize_money(principal)} * {daily_rate_pct}% * {days}"

    interest = quantize_money(interest_raw)
    total_payable = quantize_money(principal + interest)

    lpr_4x_pct: Optional[Decimal] = None
    exceeds_4x_lpr: Optional[bool] = None
    interest_at_4x_lpr: Optional[Decimal] = None
    lpr_annual: Optional[Decimal] = None
    if args.lpr_annual_pct is not None:
        lpr_annual = parse_decimal(args.lpr_annual_pct, "--lpr-annual-pct", max_value=MAX_RATE_PCT)
        lpr_4x_raw = lpr_annual * FOUR
        lpr_4x_pct = quantize_rate(lpr_4x_raw)
        exceeds_4x_lpr = effective_annual_pct > lpr_4x_raw
        interest_at_4x_lpr = quantize_money(
            principal * (lpr_4x_raw / HUNDRED) * Decimal(days) / DAYS_PER_YEAR
        )
        if exceeds_4x_lpr:
            warnings.append(
                f"约定折算年利率 {quantize_rate(effective_annual_pct)}% 超过同期 LPR 4 倍参考上限 {lpr_4x_pct}%，存在被司法调减风险。"
            )
    else:
        warnings.append("未提供 --lpr-annual-pct（L3实时数值），未执行 4×LPR 司法保护参考线比对。")

    return {
        "status": "ok",
        "calculator": "overdue-interest",
        "rate_mode": rate_mode,
        "input": {
            "principal": str(quantize_money(principal)),
            "start_date": start_iso,
            "end_date": end_iso,
            "days": days,
            "annual_rate_pct": args.annual_rate_pct,
            "multiplier": args.multiplier if args.multiplier is not None else ("1" if has_annual else None),
            "daily_rate_pct": args.daily_rate_pct,
            "rate_source_date": args.rate_source_date,
            "lpr_annual_pct": str(lpr_annual) if lpr_annual is not None else None,
            "lpr_source_date": args.lpr_source_date,
        },
        "effective_annual_rate_pct": str(quantize_rate(effective_annual_pct)),
        "formula": formula,
        "interest": str(interest),
        "total_payable": str(total_payable),
        "lpr_4x_annual_pct": str(lpr_4x_pct) if lpr_4x_pct is not None else None,
        "exceeds_4x_lpr": exceeds_4x_lpr,
        "interest_at_4x_lpr_cap": str(interest_at_4x_lpr) if interest_at_4x_lpr is not None else None,
        "assumptions": [
            "按实际天数 / 365（或约定日利率 × 实际天数）使用 Decimal(ROUND_HALF_UP) 精确到分。",
            "4×LPR 系司法实践常见保护上限参考，具体违约金调减仍需结合《民法典》第585条及案件实际损失综合判断。",
        ],
        "warnings": warnings,
    }


def handle_deadline(args: argparse.Namespace) -> Dict[str, Any]:
    """Execute statutory deadline calculation with fail-closed trigger confirmation."""
    spec = STATUTORY_DEADLINES[args.type]
    unit = spec["unit"]
    value: Optional[int] = spec["value"]

    if args.type == "custom_days":
        if args.days is None or args.days <= 0 or args.days > MAX_DAYS:
            raise InputValidationError(f"--type custom_days requires --days in 1..{MAX_DAYS}")
        if args.months is not None:
            raise InputValidationError("--months cannot be used with --type custom_days")
        value = int(args.days)
    elif args.type == "custom_months":
        if args.months is None or args.months <= 0 or args.months > MAX_MONTHS:
            raise InputValidationError(f"--type custom_months requires --months in 1..{MAX_MONTHS}")
        if args.days is not None:
            raise InputValidationError("--days cannot be used with --type custom_months")
        value = int(args.months)
    else:
        if args.days is not None or args.months is not None:
            raise InputValidationError(f"--days/--months are only allowed for custom_* types, not {args.type}")

    parsed_trigger: Optional[datetime.date] = None
    if args.trigger_date is not None:
        parsed_trigger = parse_iso_date(args.trigger_date, "--trigger-date")

    if parsed_trigger is None or not args.trigger_confirmed:
        missing: List[str] = []
        if parsed_trigger is None:
            missing.append("trigger_date（法定起算触发日期）")
        if not args.trigger_confirmed:
            missing.append("trigger_confirmed（当事人/文书送达回证等明确确认状态）")
        return {
            "status": "needs_confirmation",
            "calculator": "deadline",
            "deadline_type": args.type,
            "period": {"unit": unit, "value": value},
            "trigger_date": parsed_trigger.isoformat() if parsed_trigger is not None else None,
            "trigger_confirmed": bool(args.trigger_confirmed),
            "deadline_date": None,
            "statutory_basis": spec["basis"],
            "missing_confirmations": missing,
            "confirmation_prompt": (
                f"无法在未确认法定起算日时给出确定截止日。请核实并确认【{spec['trigger_event']}】"
                "（例如送达回证签收日期、收到仲裁裁决书日期或知道权利受损及义务人之日），"
                "确认后请同时传入 --trigger-date YYYY-MM-DD 与 --trigger-confirmed 重新核算。"
            ),
        }

    assert value is not None
    if unit == "days":
        deadline_dt = add_days(parsed_trigger, value)
        rule_note = "依《民法典》第201条，按日计算期间，开始的当日不计入，自下一日开始计算。"
    else:
        deadline_dt = add_months(parsed_trigger, value)
        rule_note = "依《民法典》第202条，按年/月计算期间，到期月对应日为末日；无对应日的以月末日为末日。"

    wd = deadline_dt.weekday()
    return {
        "status": "ok",
        "calculator": "deadline",
        "deadline_type": args.type,
        "period": {"unit": unit, "value": value},
        "trigger_date": parsed_trigger.isoformat(),
        "trigger_confirmed": True,
        "deadline_date": deadline_dt.isoformat(),
        "weekday_en": WEEKDAY_EN[wd],
        "weekday_zh": WEEKDAY_ZH[wd],
        "is_weekend": wd >= 5,
        "statutory_basis": spec["basis"],
        "calculation_rule": rule_note,
        "holiday_shift_note": (
            "依《民法典》第203条，期间最后一日是法定休假日的，以法定休假日结束的次日为期间的最后一日。"
            "本脚本仅按日历推算，请务必结合国务院当年官方节假日安排与调休公告核验是否顺延至下一工作日！"
        ),
    }


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Deterministic Mainland China legal calculator (pure Python 3.9+ stdlib)."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_sev = subparsers.add_parser("severance", help="Compute N / N+1 / 2N severance compensation.")
    p_sev.add_argument("--mode", choices=("N", "N+1", "2N"), required=True)
    p_sev.add_argument("--monthly-wage", required=True, help="12-month average gross monthly wage.")
    p_sev.add_argument("--start-date", help="Employment start date (YYYY-MM-DD).")
    p_sev.add_argument("--end-date", help="Employment end date (YYYY-MM-DD).")
    p_sev.add_argument("--years", help="Numeric tenure in years (mutually exclusive with dates).")
    p_sev.add_argument("--last-month-wage", help="Last month's wage for N+1 notice pay.")
    p_sev.add_argument("--local-social-avg-wage", help="Verified local municipal average monthly wage.")
    p_sev.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_int = subparsers.add_parser("overdue-interest", help="Compute overdue interest and 4x LPR benchmark.")
    p_int.add_argument("--principal", required=True, help="Principal amount (> 0).")
    p_int.add_argument("--start-date", help="Interest accrual start date (YYYY-MM-DD).")
    p_int.add_argument("--end-date", help="Interest accrual end date (YYYY-MM-DD).")
    p_int.add_argument("--days", type=int, help="Exact overdue days (> 0; mutually exclusive with dates).")
    p_int.add_argument("--annual-rate-pct", help="Annual interest rate in percent (e.g., 3.1 for 3.1%%).")
    p_int.add_argument("--multiplier", help="Optional rate multiplier (e.g., 1.5 for 1.5x LPR).")
    p_int.add_argument("--rate-source-date", help="Optional rate publication date (YYYY-MM-DD).")
    p_int.add_argument("--daily-rate-pct", help="Daily interest rate in percent (e.g., 0.05 for 0.05%%/day).")
    p_int.add_argument("--lpr-annual-pct", help="Verified 1-year LPR in percent for 4x cap reference.")
    p_int.add_argument("--lpr-source-date", help="Optional LPR publication date (YYYY-MM-DD).")
    p_int.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_ddl = subparsers.add_parser("deadline", help="Compute statutory legal deadlines (fail-closed).")
    p_ddl.add_argument(
        "--type",
        choices=tuple(STATUTORY_DEADLINES.keys()),
        required=True,
        help="Statutory deadline type.",
    )
    p_ddl.add_argument("--days", type=int, help="Number of days (for custom_days).")
    p_ddl.add_argument("--months", type=int, help="Number of months (for custom_months).")
    p_ddl.add_argument("--trigger-date", help="Statutory trigger date (YYYY-MM-DD).")
    p_ddl.add_argument(
        "--trigger-confirmed",
        action="store_true",
        help="Explicitly confirm the trigger date is verified from facts/documents.",
    )
    p_ddl.add_argument("--json", action="store_true", help="Emit JSON output.")

    return parser


def format_text(result: Dict[str, Any]) -> str:
    """Format human-readable plain text output."""
    calc = result.get("calculator")
    lines: List[str] = [f"[{calc}] status={result.get('status')}"]
    if calc == "severance":
        lines.append(f"mode={result['mode']} total_amount={result['total_amount']} n_base={result['n_base_total']}")
        lines.append(
            f"social_avg_wage_status={result['social_avg_wage_status']} dual_cap_applied={result['dual_cap_applied']}"
        )
    elif calc == "overdue-interest":
        lines.append(
            f"formula={result['formula']} interest={result['interest']} total_payable={result['total_payable']}"
        )
        if result["lpr_4x_annual_pct"] is not None:
            lines.append(
                f"lpr_4x_annual_pct={result['lpr_4x_annual_pct']}% exceeds_4x_lpr={result['exceeds_4x_lpr']}"
            )
    elif calc == "deadline":
        if result["status"] == "needs_confirmation":
            lines.append(result["confirmation_prompt"])
        else:
            lines.append(
                f"deadline_date={result['deadline_date']} ({result['weekday_zh']} / {result['weekday_en']})"
            )
            lines.append(result["holiday_shift_note"])
    for warn in result.get("warnings", []):
        lines.append(f"WARNING: {warn}")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "severance":
            result = handle_severance(args)
        elif args.command == "overdue-interest":
            result = handle_overdue_interest(args)
        elif args.command == "deadline":
            result = handle_deadline(args)
        else:
            raise InputValidationError(f"unknown command: {args.command}")
    except (InputValidationError, InvalidOperation, OverflowError, ValueError) as exc:
        err_payload = {"status": "error", "error": str(exc)}
        if getattr(args, "json", False):
            print(json.dumps(err_payload, ensure_ascii=False, indent=2), file=sys.stderr)
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
