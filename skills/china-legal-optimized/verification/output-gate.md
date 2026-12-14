---
file: verification/output-gate.md
role: 输出闸门③ · Gate Stamp 总成（L4 汇聚点）
depends_on: [grill-framework, web-research-gate, source-tags, version-schema, non-lawyer-gate, volatility-classes]
consumed-by: [gates]
status: active
version: 2.0.0
last_reviewed: 2026-12-14
---

# 输出闸门 · Output Gate（闸门③ · Gate Stamp 总成）

> 验证层的**收口**。上游模块各自产出审计件——`grill` 出事实与立场确认块、`web-research` 出检索戳、`source-tags` 出溯源标签、`version-schema` 出时效判定、`non-lawyer-gate` 出免责/升级、`volatility` 定检查范围，外加确定性工具链（`scripts/legal_calc.py`、`scripts/verify_docx_comments.py`）的机器校验结果——本闸门将其汇成 **Gate Stamp**。**任一项为 `❌` → MUST NOT 直接输出。**

## 0. 核心铁律

```
成稿后 → 逐项核 5 项硬核（含确定性工具链约束）→ 生成 Gate Stamp（必打印）
   任一 ❌  →  回正文修正  或  显式降级声明（❌→⚠️）  或  删除该断言
   🔴 绝不「带 ❌ 输出」。
本闸门只管【事实正确性、合规性与工具闭环】；表达质量归 cross-cutting/output-checklist.md（软、不阻断）。
```

## 1. 五项硬核

| # | 硬核项 | ✅ 判据 | ❌ 阻断情形 | 验收的上游 |
|:-:|---|---|---|---|
| ① | **事实与立场确认** | grill 确认块在场（含管辖地/时间/主体/金额/程序及立场声明）+ 无未响应 `unknown` | 缺确认块 / 关键要素 `unknown` 却给确定结论 / 合同审查未声明代表立场 | `cross-cutting/grill-framework.md` |
| ② | **检索与工具核验** | 每个 L2/L3 带 `[检索·日期·来源]` 或合法降级；涉及金额/补偿/利息/期间计算已运行 `scripts/legal_calc.py`；涉及 `.docx` 批注已运行 `scripts/verify_docx_comments.py` 通过 | 凭记忆给 L3 数值；AI 心算金额/期间（红线 ⑪）；`.docx` 批注未跑校验或静默改正文（红线 ⑫） | `verification/web-research-gate.md` + `scripts/` |
| ③ | **法条溯源** | 每条法律断言**有且仅有一个**标签；L2/L3 不用 `[模型知识·需验证]`；条号现行或标 `[条号待核]` | 无标签断言 / L2–L3 用 `[模型知识·需验证]` / 编造或错配条号 | `cross-cutting/source-tags.md` |
| ④ | **版本现行** | 所引资料处于 fresh 状态且 `superseded_by=null`，无已废止法规混用 | 引用 stale 或已被取代资料而未重核 | `verification/version-schema.md` |
| ⑤ | **免责升级** | 标准免责在场 + 已触发的 HARD/SOFT 升级已按规响应 | 缺免责 / 命中 HARD 却无置顶警示或仍下确定结论 | `cross-cutting/non-lawyer-gate.md` |

> **贯穿**：`verification/volatility-classes.md` 判级决定 ②③④ 的检查范围；`cross-cutting/anti-patterns.md` 12 条红线（含 ⑪ 禁心算、⑫ 禁静默改 `.docx` 正文）任一命中即判对应硬核项为 `❌`。

## 2. 收口映射

```
grill (+立场) ────────────▶ ① 事实与立场确认 ┐
web-research + scripts ───▶ ② 检索与工具核验 │
source-tags ──────────────▶ ③ 法条溯源       ├──▶ 🔍 Gate Stamp（可审计签章）
version-schema ───────────▶ ④ 版本现行       │
non-lawyer-gate ──────────▶ ⑤ 免责升级       ┘
volatility ───────────────▶ 贯穿（②③④ 的判级依据）
```

## 3. Gate Stamp 格式

**状态符号**：`✅` 通过 ｜ `⚠️` 通过含标注（`assumed` / 合法降级 / `needs_confirmation`）｜ `❌` 未通过（**阻断**）｜ `N/A` 不适用 ｜ `🔴` 升级触发（⑤ 特有）。

**标准格式**（每次法律输出末尾 MUST 附）：
```
🔍 Gate Stamp
① 事实确认  ✅ 管辖地/时间/主体/立场已确认（金额 ⚠️ assumed 已标注）
② 检索核验  ✅ L2/L3 已公开源核验；计算经 scripts/legal_calc.py 复核 [检索·2026-12-14·官方源]
③ 法条溯源  ✅ 4/4 断言带标签，无 L2/L3 用 [模型知识·需验证]
④ 版本现行  ✅ 引 references/labor.md（v2.0.0 fresh） 〔未引资料则 N/A〕
⑤ 免责升级  ✅ 标准免责在场                            〔触发则 🔴 + 置顶警示〕
```

**含降级 / 工具待确认 / 升级的样例**：
```
🔍 Gate Stamp
① 事实确认  ⚠️ 管辖地 assumed=某地（已提示用户确认）
② 检索核验  ⚠️ 社平工资未提供（legal_calc.py 返回 unprovided_verify_local）；.docx 校验 PASS
③ 法条溯源  ✅ 3/3 断言带标签
④ 版本现行  N/A（未引静态参考资料）
⑤ 免责升级  🔴 触发 HARD（不可逆重大签约/时效临界）— 升级警示已置顶
```

## 4. ❌ 的处理（三条出路，绝不带病输出）

```
某项 = ❌
   ├─ 能修正？──是──▶ 回正文补全（追问 / 公开检索 / 运行脚本校验 / 补标签 / 加免责）→ 重新过闸 → ✅
   ├─ 不能修正 ──────▶ 显式降级声明（标 [未核验·需查证] 或 needs_confirmation）→ ❌ 转 ⚠️
   └─ 既不能修也不能合理降级 ──▶ 删除该断言 / 不给该结论
```
- **修正**（首选）= 真补全、真运行确定性脚本；**降级**（兜底）= 诚实披露局限；**删除**（最后）= 宁缺毋错。
- `⚠️` 为合法放行态；`❌` **永不放行**。

## 5. 与 output-checklist 的边界

| 维度 | `verification/output-gate.md`（本文件） | `cross-cutting/output-checklist.md` |
|---|---|---|
| 检查对象 | 事实**存在性、合规性与工具链闭环** | 表达**呈现质量与可读性** |
| 强度 | 硬闸门 · **阻断** · 必产 `Gate Stamp` | 软自检 · 不阻断 · 默认静默 |
| 顺序 | **先** | 后 |

## 6. 正例 / 反例

- **反例 ❌**：未经 `legal_calc.py` 直接心算 `N+1`；或在 `.docx` 批注中顺手改了违约金数字却未跑 `verify_docx_comments.py`；或漏标 L3 数值检索日期。
- **正例 ✅**：Gate Stamp 明确呈现确认块状态、公开检索戳、脚本校验状态、全量标签合规及免责/升级响应，可靠度一眼可审计。

---

*active v2.0.0 · last_reviewed 2026-12-14 — verification/output-gate.md*
