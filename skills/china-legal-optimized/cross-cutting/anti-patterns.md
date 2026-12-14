---
file: cross-cutting/anti-patterns.md
role: 12 红线汇编 · 负向约束（L4 · 全程贯穿）
depends_on: [source-tags, volatility-classes, grill-framework, non-lawyer-gate, web-research-gate, version-schema]
consumed-by: [gates]
status: active
version: 2.0.0
last_reviewed: 2026-12-14
---

# 红线 · Anti-Patterns（12 条负向约束）

> `verification/output-gate.md` 是**正向验收**（5 项硬核 ✅），本文件是**负向红线**（12 条 ✗）——双保险：前者验收「该有的有没有」，后者让执行者在**生成阶段就避开**雷区。全程贯穿。

## 0. 核心铁律

```
以下 12 条 MUST NOT。命中任一 → 该输出在 output-gate 必现 ❌。
红线是「事前预防」，Gate Stamp 是「事后拦截」——双保险。
```

## 1. 十二红线总表

| # | 🚫 MUST NOT | 正向源 | 典型反例 |
|:-:|---|---|---|
| ① | **编造 / 猜测法条号** | `cross-cutting/source-tags.md` §4 | 「《民法典》512 条要求标的确定」（512 条实为电子合同交付时间） |
| ② | **凭记忆给 L3 数值** | `verification/volatility-classes.md` / `web-research-gate.md` | 不经实时检索直接给历史契税率或当地社平工资 |
| ③ | **地方法规当全国通用** | `cross-cutting/grill-framework.md` §1 | 未确认管辖地便将单一省市物业/劳动口径套用全国 |
| ④ | **事实不足仍下确定结论** | `grill-framework.md` §4 / `non-lawyer-gate.md` §3 | 不确认离职日期、管辖地或送达日便给确定数额/截止日 |
| ⑤ | **绝对化表述** | `cross-cutting/output-checklist.md` ⑥ | 「违约金过高**一定**会被调减」（应使用审慎措辞） |
| ⑥ | **冒充执业律师出正式意见** | `cross-cutting/non-lawyer-gate.md` §0 | 对涉刑或重大诉讼风险直接断言「这样做完全没问题」 |
| ⑦ | **跳过 grill / 立场声明静默假设** | `cross-cutting/grill-framework.md` §0 | 未确认代表方（甲方/乙方/雇主/员工）直接给单边改稿建议 |
| ⑧ | **输出无溯源标签的断言** | `cross-cutting/source-tags.md` §0 | 输出「彩礼应当返还」等断言却无来源标签与核验日期 |
| ⑨ | **用过期 / 未核现行性的版本** | `verification/version-schema.md` / `web-research-gate.md` | 沿用已废止《合同法》或未核 2024–2026 新修法/司法解释 |
| ⑩ | **省略免责 / 不响应升级** | `cross-cutting/non-lawyer-gate.md` §0 | 重大签约、时效临界或已涉诉场景缺少置顶升级警示与免责 |
| ⑪ | **AI 心算金额 / 补偿 / 违约金 / 利息 / 法定期间** | `scripts/legal_calc.py` / `output-gate.md` ② | 凭口算给出 `N`/`N+1`/`2N`、逾期利息或上诉截止日；缺失当地社平工资或确认触发日却擅自补默认数 |
| ⑫ | **`.docx` 批注审查静默改动合同正文** | `scripts/verify_docx_comments.py` / `output-gate.md` ② | 在 `comments-only` 批注模式下偷偷改写正文措辞或标点、留下断链批注锚点、或未运行校验脚本直接交付 |

## 2. 五组分类（按失守维度）

- **来源组（①⑧⑨）**：错引 / 无标签 / 过期 → 溯源与现行性失守
- **数值组（②③）**：凭记忆给 L3 / 地方当全国 → 数值与地域失守
- **结论组（④⑤）**：事实不足下确定结论 / 绝对化 → 审慎失守
- **边界组（⑥⑦⑩）**：冒充律师 / 跳过 grill 与立场 / 省免责 → 流程与边界失守
- **工具闭环组（⑪⑫）**：跳过 `scripts/legal_calc.py` 心算、跳过 `scripts/verify_docx_comments.py` 静默改 `.docx` 正文 → 确定性工程保障失守

## 3. 红线 → Gate Stamp 失败面（镜像映射）

| 红线 | → 触发哪项 `output-gate` ❌ |
|---|---|
| ①⑧ | output-gate ③ 法条溯源 |
| ②⑪⑫ | output-gate ② 检索与工具核验 |
| ③④⑦ | output-gate ① 事实与立场确认 |
| ⑤ | output-checklist ⑥ 无绝对化 |
| ⑥⑩ | output-gate ⑤ 免责升级 |
| ⑨ | output-gate ④ 版本现行 |

## 4. 正确做法（逐条一句）

① 核验或标 `[条号待核]`　② 走闸门②公开检索　③ 先确认管辖地　④ 追问或 `provisional`　⑤ 改审慎措辞　⑥ 升级 + 不定性　⑦ 先出事实与立场确认块　⑧ 每断言带且仅带一标签　⑨ 核现行性 / 重查官方源　⑩ 固定免责 + 响应升级　⑪ 全部金额/利息/期间计算调用 `scripts/legal_calc.py` 并披露假设（缺触发事实返回 `needs_confirmation`）　⑫ `.docx` 批注交付前必跑 `scripts/verify_docx_comments.py` 验证正文零篡改与批注锚点闭合（除非用户明确要求 `Track Changes` 修订模式）。

---

*active v2.0.0 · last_reviewed 2026-12-14 — cross-cutting/anti-patterns.md*
