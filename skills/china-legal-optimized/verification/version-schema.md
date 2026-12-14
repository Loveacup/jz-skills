---
file: verification/version-schema.md
role: 资料时效元数据规范 + 过期判定（L3 · 条件触发）
depends_on: [volatility-classes, web-research-gate]
consumed-by: [output-gate, anti-patterns]
status: active
version: 2.0.0
last_reviewed: 2026-12-14
trigger: 仅当本次分析读取了 references/ 参考资料文件时启动
---

# 资料时效规范 · Version Schema（条件触发）

> 本文件规定 `references/*.md` 领域参考文档的 **YAML frontmatter 时效元数据规范** 与 **stale（过期）判定规则**：读取任意领域参考资料时必须先核验 `status`、`last_reviewed`、`volatility` 及可选 `superseded_by`；判定为 **stale** 时自动触发 `verification/web-research-gate.md` 公开源实时核验。**仅在读取 `references/` 资料时启动**（条件触发，非常驻）。

## 0. 核心铁律

```
references/*.md 每份领域参考资料 MUST 带规范 YAML frontmatter（含 version / status / last_reviewed / volatility）。
读取资料时 MUST 先判 stale：
   stale → 触发闸门② 重新核验，禁止直接引用过期内容（= anti-pattern ⑨）
无 frontmatter 或缺 last_reviewed 的资料 → 一律视为 stale。
```

## 1. `references/*.md` YAML Frontmatter 字段规范

```yaml
---
# ── 必填 ──
file: references/corporate.md    # 相对路径自描述
domain: corporate                # 领域标识
version: 2.0.0                   # 与当前技能主版本对齐
status: active                   # active | deprecated
last_reviewed: 2026-12-14        # 最近一次确认「现行有效」的复审日期（ISO 8601）
volatility: L2                   # 主挥发级（L0–L3，取自 verification/volatility-classes.md）

# ── 可选 ──
superseded_by: null              # 若已被新法/新文档取代，填取代者说明，否则为 null 或省略
notes: 含2023修订公司法与国务院令第784号过渡期
---
```

**字段类型**：日期一律 `YYYY-MM-DD`；`volatility ∈ {L0, L1, L2, L3}`；`status ∈ {active, deprecated}`；周期复核阈值见 §3。

## 2. 过期判定（stale）

**主判据**：
```
now − last_reviewed > verify_cycle(volatility)   →   stale
```

**其他强制 stale 情形**：
- 缺少 YAML frontmatter 或缺少 `last_reviewed` 字段
- `status != active` 或 `superseded_by` 为非空值
- 已知近期有新修法、新司法解释或地方新标准发布，可能波及该文档所载结论

**stale 触发动作**：
```
stale → 调 verification/web-research-gate.md 公开源重新核验
          ├─ 现行有效未变 → 本次引用带 [检索·YYYY-MM-DD·来源]，后续维护时更新 last_reviewed
          └─ 法规已修订/取代 → 本次引用严格以官方最新检索结果为准，并标记待更新
```

## 3. 周期复核阈值（与 `volatility` 挂钩）

挥发性越高、复核周期越短——与 `verification/volatility-classes.md` 保持内在一致：

| `volatility` | 建议复核周期 | 理由 |
|:-:|---|---|
| **L0** 静态原则 | `年度`（365 天） | 基础法理原则几乎不变 |
| **L1** 慢变结构 | `半年`（180 天） | 法典结构性条文随修法变动 |
| **L2** 修法/解释 | `季度`（90 天） | 司法解释、部门规章与过渡期更新较快 |
| **L3** 高挥发数值 | `实时`（不静态缓存） | 税率、社平工资、LPR、地方单价随时浮动 |

> 🔑 **关键决断：L3 高挥发数值不写入 `references/` 静态正文。** 任何 L3 数值（如契税率、当地社平工资、LPR、级别管辖标的额门槛、维修资金地方单价）均视为 `实时`，每次使用时必须经 `verification/web-research-gate.md` 公开源实时核验，不得直接沿用历史静态数字。

## 4. 读取流程

```
读取 references/X.md
   │
   ├─ 有完整 YAML frontmatter（含 status: active 与 last_reviewed）？──否──▶ 视为 stale ─▶ 闸门②
   ├─ superseded_by 非空或 status != active？──是──▶ stale ─▶ 闸门②
   ├─ now − last_reviewed > verify_cycle(volatility)？
   │      ├─ 是 ─▶ stale ─▶ 闸门②公开源重核
   │      └─ 否 ─▶ fresh
   └─ fresh 亦 MUST 按 volatility 标溯源标签（fresh ≠ 免标签；文中涉 L2/L3 具体口径仍须走闸门②）
```

## 5. 依赖方向与适用边界

- **上游依赖**：`verification/volatility-classes.md`（`volatility` 字段取值域）+ `verification/web-research-gate.md`（stale 触发公开源检索）。
- **适用边界**：
  - `references/*.md` 全部 11 份参考资料遵循本规范的 frontmatter 周期复核判定。
  - 协议层 10 份文件（`verification/*` 与 `cross-cutting/*`）通过各自 frontmatter 的 `status: active`、`version`、`last_reviewed` 随大版本与半年兜底复审维护，不触发数值型自动检索。

## 6. 下游接口约定

| 下游 | 取用本文件的什么 |
|---|---|
| `verification/output-gate.md` | Gate Stamp 第④项：核查所引 `references/*.md` 为 fresh 且无 `superseded_by` 失效冲突 |
| `cross-cutting/anti-patterns.md` | 红线 ⑨（引用过期或未核现行性的法规版本）引用本文件的 stale 判定 |

---

*active v2.0.0 · last_reviewed 2026-12-14 — verification/version-schema.md*
