# china-legal-optimized v2.0 — 完整架构草案

> 2026-06-01 · Hermes + CC 多轮设计审查后产出
> 状态：设计阶段，未执行。个人使用场景。

## 核心设计原则

1. **思维≠资料分离** — framework/ 稳定（法律人设计），knowledge/ 高频更新（AI + web-research-router 维护）
2. **资料最小化** — knowledge/ 只放高频引用核心条文，详细条文走实时检索
3. **闸门强制** — 任何输出涉数字/费率/地方标准 → 先过 verification gate
4. **来源可追溯** — 每条引用三层标签：[法条原文]/[数据库检索]/[模型知识·需验证]
5. **双轨设计** — 专精模块（Deep Track：6领域×完整方法论）vs 指引模块（Guide Track：2领域×三步线性）

## 三层架构

```
china-legal-optimized/v2.0
│
├── SKILL.md                      # 薄入口：识别领域 → 路由 → 闸门
├── CLAUDE.md.template            # 冷启动画像模板
│
├── framework/                    # 🧠 思维层 — 稳定
│   ├── contract-review/          # ① 合同审核 (Deep Track)
│   ├── litigation/               # ② 诉讼实务 (Deep Track)
│   ├── corporate/                # ③ 公司治理与并购 (Deep Track)
│   ├── labor/                    # ④ 劳动人事 (Deep Track)
│   ├── ip/                       # ⑤ 知识产权 (Deep Track)
│   ├── privacy-data/             # ⑥ 隐私与数据合规 (Deep Track)
│   ├── personal-law/             # ⑦ 个人法务 (Guide Track)
│   ├── property-management/      # ⑧ 物业管理 (Guide Track)
│   └── cross-cutting/            # 跨领域共用
│
├── knowledge/                    # 📚 资料层 — 高频更新
│   ├── civil-code/               #   民法典各编核心条文
│   ├── company-law-2024.md
│   ├── labor-law.md
│   ├── ip-law.md
│   ├── procedure-law.md
│   ├── judicial-interpretations/ #   司法解释（最频更新）
│   ├── local-standards/          #   地方标准（按需加载）
│   └── VERSION.yaml              #   每份文件截止日+核验日
│
└── verification/                 # 🔍 验证层
    ├── web-research-router.md    #   数字/费率/新法→先查
    ├── output-gate.md            #   5项强制检查
    └── version-tracker.md
```

## 外部吸收来源（12 项，来自 5 个仓库）

见 `references/compliance-verification.md` 逐项许可核查。

## 规模估算

| 层 | 文件数 | 预计行数 |
|----|--------|---------|
| 🧠 思维层 | ~35 | ~22,000 |
| 📚 资料层 | ~25 | ~12,000 |
| 🔍 验证层 | ~3 | ~1,500 |
| 📋 入口+画像 | ~2 | ~800 |
| **合计** | **~65** | **~36,000** |

> ⚠️ CC 审查建议：不要 65 文件齐发。推荐最小可行切片：
> 合规清算 → verification+自建 → litigation 单领域样板 → 横向复制

## CC 审查关键反馈

见 `references/cc-review-2026-06-01.md` 完整 8 条审查。
