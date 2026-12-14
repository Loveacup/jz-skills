# China Legal Optimized (`v2.0.0`) 安装与使用指南

## 环境要求

- 任意支持 Agent Skills（`SKILL.md`）的编码 CLI 或 IDE。
- **Python 3.9+**（仅使用 Python 标准库，零第三方 `pip` 依赖，兼容 macOS 系统 `/usr/bin/python3`）。
- （可选）公开联网检索工具（如 `web-research-router` 或宿主原生公开搜索能力），用于 L2/L3 法规现行效力与地方标准实时核验。

## 安装方式

将 `skills/china-legal-optimized/` 目录复制或软链接至你的技能目录即可（保持目录内 `SKILL.md`、`verification/`、`cross-cutting/`、`references/`、`scripts/` 完整结构）。

## 常用确定性脚本用法

### 1. 法律计算器 (`scripts/legal_calc.py`)

```bash
# 经济补偿金 N+1（含跨 2008 年分段与 3×社平双封顶检测）
python3 scripts/legal_calc.py severance \
  --mode N+1 \
  --monthly-wage 18000 \
  --last-month-wage 19500 \
  --start-date 2020-03-01 \
  --end-date 2026-08-31 \
  --local-social-avg-wage 11000 \
  --json

# 逾期付款利息与 4×LPR 司法保护参照线
python3 scripts/legal_calc.py overdue-interest \
  --principal 500000 \
  --start-date 2026-01-01 \
  --end-date 2026-07-01 \
  --annual-rate-pct 12 \
  --lpr-annual-pct 3.0 \
  --json

# 法定期间核算（必须提供明确已确认触发日 --trigger-confirmed，否则 Fail-Closed 返回 needs_confirmation）
python3 scripts/legal_calc.py deadline \
  --type civil_appeal_judgment \
  --trigger-date 2026-10-01 \
  --trigger-confirmed \
  --json
```

### 2. `.docx` 批注零篡改校验 (`scripts/verify_docx_comments.py`)

```bash
# comments-only 模式（默认）：验证合同正文与页眉页脚未改动、无隐蔽修订且批注锚点闭合
python3 scripts/verify_docx_comments.py \
  --orig contract_orig.docx \
  --reviewed contract_commented.docx \
  --mode comments-only \
  --json

# redlines 模式：允许 Track Changes 修订并统计增删数，同时仍强制校验批注锚点闭合
python3 scripts/verify_docx_comments.py \
  --orig contract_orig.docx \
  --reviewed contract_redlined.docx \
  --mode redlines \
  --json
```

## 回归验证

```bash
python3 -B -m unittest discover -s skills/china-legal-optimized/tests -v
```

> **提示**：本技能仅作法律信息参考，不构成正式法律意见；重大事项请委托执业律师。
