# china-legal-optimized v2.0 — 合规清算核查表

> 2026-06-01 · CC 通过 `gh api repos/{repo}/license` 逐仓库实测
> 个人使用场景下，NC 限制不构成阻塞，但公开发布时需排除 NC 来源

## 仓库级许可证（gh api 实测）

| 仓库 | 实测许可 | 商用 | NOTICE | 对 MIT 相容性 |
|------|---------|------|--------|-------------|
| anthropics/claude-for-legal (7.9k★) | Apache-2.0 | ✅ | 仅 LICENSE | ✅ 相容，须带 attribution |
| CSlawyer1985/claude-for-legal-ZH (415★) | Apache-2.0 | ✅ | 仅 LICENSE | ✅ 相容，须带 attribution |
| zh-xx/legal-assistant-skills (127★) | Apache-2.0 | ✅ | 仅 LICENSE | ✅ 相容，须带 attribution |
| evolsb/claude-legal-skill (303★) | MIT | ✅ | — | ✅ 相容 |
| └─ 穿透→ CUAD 数据集 | CC BY 4.0 | ✅ | — | ✅ 须署名 Atticus |
| cat-xierluo/legal-skills (277★) | CC-BY-NC / NC-SA | ❌ | — | ❌ 文件级不可用 |

> cat-xierluo 无仓库级 LICENSE（gh 报 null），READ 声明 per-skill 双轨：工具类=MIT、法律类=CC-BY-NC

## 逐项吸收边界

| # | 吸收模块 | 来源 | 许可 | 吸收边界 |
|---|---------|------|------|---------|
| 1 | claim-chart | anthropics | Apache-2.0 | ✅ 个人可用 · 需 attribution |
| 2 | dsar-response | anthropics | Apache-2.0 | ✅ 个人可用 · 需 attribution |
| 3 | litigation-analysis | cat-xierluo | CC-BY-NC-SA | ⚠️ 个人可用 · 不可分发 · 方法论 clean-room |
| 4 | risk-visualization | zh-xx | Apache-2.0 | ✅ 个人可用 · 需 attribution |
| 5 | corp due-diligence | CSlawyer1985 | Apache-2.0 | ✅ 个人可用 · 需 attribution |
| 6 | employment termination | CSlawyer1985 | Apache-2.0 | ✅ 个人可用 · 需 attribution |
| 7 | 10 核心规则文件 | CSlawyer1985 | Apache-2.0 | ⚠️ 法条从官方源重抓，方法论可用 |
| 8 | contract-copilot | cat-xierluo | CC BY-NC 4.0 | ⚠️ 个人可用 · 不可分发 · 概念 clean-room |
| 9 | CUAD 41 风险类别 | evolsb→CUAD | MIT + CC BY 4.0 | ✅ 个人可用 · 双署名 |
| 10 | 冷启动面试 | anthropics | Apache-2.0 | ✅ 个人可用 · 需 attribution |
| 11 | non-lawyer gate | anthropics | Apache-2.0 | ✅ 个人可用 · 需 attribution |
| 12 | 六维度风险评价 | CSlawyer1985 | Apache-2.0 | ✅ 个人可用 · 需 attribution |

## 关键结论

1. **NC 红线只在 cat-xierluo（#3、#8）** — CC-BY-NC 禁止商用，#3 叠加 SA
2. **cat-xierluo 方法论走 clean-room** — 「三层输出」「四步流程」是思想，不受保护
3. **Apache-2.0 三仓库均无 NOTICE** — 义务：保留 LICENSE 副本 + 版权声明
4. **#7 法条正文弃用第三方** — 从国家法律法规数据库 (flk.npc.gov.cn) 官方源重抓
5. **SKILL.md license 吸收后改复合声明** — `MIT AND Apache-2.0`
