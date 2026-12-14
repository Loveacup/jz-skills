---
file: verification/gates.md
role: pipeline 编排总图 · 装配入口（控制流根 · 概念零依赖）
depends_on: []
orchestrates: [volatility-classes, source-tags, non-lawyer-gate, grill-framework, web-research-gate, version-schema, output-checklist, output-gate, anti-patterns]
consumed-by: [SKILL.md]
status: active
version: 2.0.0
last_reviewed: 2026-12-14
---

# 装配总图 · Gates（编排入口）

> `SKILL.md` 薄入口加载的第一份控制流总图。本文件编排 9 个协议模块、领域参考文档与确定性脚本的加载与触发，但不消费它们的内部定义（控制流根，概念零依赖、不构成环）。

## 0. 装配总则（常驻 vs 条件触发）

| 装配类别 | 文件 | 触发时机 |
|---|---|---|
| 🟢 **常驻 8** | `verification/gates.md` · `verification/volatility-classes.md` · `cross-cutting/source-tags.md` · `cross-cutting/grill-framework.md` · `cross-cutting/non-lawyer-gate.md` · `cross-cutting/output-checklist.md` · `cross-cutting/anti-patterns.md` · `verification/output-gate.md` | 会话装配即加载 |
| 🔶 **条件 2** | `verification/web-research-gate.md` | 断言判 **L2/L3** 或资料 **stale** |
| | `verification/version-schema.md` | 读取 `references/` 领域参考资料 |
| 🔧 **确定性工具 2** | `scripts/legal_calc.py` | 涉及金额、经济补偿、违约金、逾期利息、法定期间计算 |
| | `scripts/verify_docx_comments.py` | 涉及 `.docx` 原生批注 / 修订合同审查交付前验收 |

## 1. Pipeline 编排总图（含数据流）

```
SKILL.md 薄入口（v2.0.0）
   └─ 装配【常驻 8】
        │
        ▼
   闸门① grill ──── 确认 管辖地 / 时间线 / 主体 / 立场 ────┐
        │                                                   │ 运行时数据流（非概念依赖）
        ▼                                                   │
   领域路由 → references/*.md (+ 可选外置企业 Playbook)     │
        │                                                   │
        ▼                                                   ▼
   分析中 ──每断言──▶ volatility 判级
        │              ├─ L2/L3 ─▶ 🔶闸门② web-research ◀── 取 grill 的管辖地/时间构造公开检索 query
        │              └─ 读资料 ─▶ 🔶version-schema 核时效 ──(stale)──▶ 闸门②
        │
        ├─ 涉金额/期间计算 ────▶ 🔧 scripts/legal_calc.py（严禁 AI 心算）
        ├─ 涉 .docx 批注交付 ──▶ 🔧 scripts/verify_docx_comments.py（严禁静默改正文）
        ▼
   成稿 ─▶ 闸门③ output-gate（5 项硬核 → 🔍 Gate Stamp）─▶ output-checklist（表达自检）─▶ 输出
        ╎
        └╌╌ anti-patterns 全程贯穿（12 条负向红线）
```

> 实线 = 控制流；`◀──` = 运行时数据流（`grill` → `web-research` 传参由本编排层传递，非概念依赖边）。

## 2. 触发对照表

| 触发条件 | 启动模块 |
|---|---|
| 任何分析开始 | 闸门① `cross-cutting/grill-framework.md` + 常驻协议 |
| 断言判 L2/L3 | 🔶 闸门② `verification/web-research-gate.md` |
| 读 `references/` 资料 | 🔶 `verification/version-schema.md` |
| 资料 stale | `version-schema` → 闸门② |
| 涉及补偿/利息/违约金/法定期间计算 | 🔧 `scripts/legal_calc.py` |
| 涉及 `.docx` 批注审查交付 | 🔧 `scripts/verify_docx_comments.py` |
| 成稿验收 | 闸门③ `verification/output-gate.md` → `Gate Stamp` |
| 命中升级触发 | `cross-cutting/non-lawyer-gate.md` 升级 |
| 关键要素 unknown 且不可补 | `provisional mode` 或计算器 `needs_confirmation` |
| 全程 | `cross-cutting/anti-patterns.md` 12 条负向红线 |

## 3. Gate Stamp 归属（防环说明）

`Gate Stamp` 的格式定义在 `verification/output-gate.md`；本文件仅编排引用它。`gates ⇢ output-gate` 为控制流而非概念依赖，消除潜在循环依赖。

## 4. 关键架构裁定

- **标签 × 级别单一数据源**：以 `cross-cutting/source-tags.md` §3 为唯一数据源；`verification/volatility-classes.md` §3 只负责判定触发强度，不复制标签映射。
- **方法论与参考层版本治理**：验证层与跨领域 10 文件及 `references/` 各文件通过 frontmatter 的 `status` / `version` / `last_reviewed` 记录复审时点；涉及 L2/L3 事实或超过核验周期时，一律由闸门②实时联网核验，不以静态缓存替代最新生效法律。

## 5. SKILL.md 薄入口调用约定

```
SKILL.md（v2.0.0 精简内核）:
  1. 加载 verification/gates.md（本图）并装配常驻 8 文件
  2. 执行 pipeline：① grill + 强制立场声明 → ② 领域路由 (+ 可选外置 Playbook)
     → ③ volatility 判级 + 闸门②实时核验 → ④ 确定性脚本闭环（legal_calc / verify_docx_comments）
     → ⑤ output-gate（5 项 Gate Stamp）→ output-checklist → 输出
```

## 6. 十文件清单

```
verification/
  gates.md              🟢入口   本编排总图
  volatility-classes.md 🟢地基   L0–L3 挥发判级
  web-research-gate.md  🔶闸门②  L2/L3 实时检索 + 多租户隔离 + 4 级官方源瀑布
  version-schema.md     🔶       资料时效与 stale 判定
  output-gate.md        🟢闸门③  5 项硬核 + Gate Stamp 总成（含工具链闭环验收）
cross-cutting/
  source-tags.md        🟢       三层标签 + 引用规范（映射唯一数据源）
  grill-framework.md    🟢闸门①  事实确认块 + 立场声明
  non-lawyer-gate.md    🟢       免责 / 升级 / provisional
  output-checklist.md   🟢       6 项表达质量软自检
  anti-patterns.md      🟢贯穿   12 条负向红线（含禁心算、禁静默改 .docx 正文）
```

---

*active v2.0.0 · last_reviewed 2026-12-14 — verification/gates.md*
