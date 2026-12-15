---
id: anchor.pm.cross-dept-tradeoff-and-escalation
skill: dual-link-pm
kind: decision-anchor
trigger:
  - "两个及以上部门对同一项目或同一资源提出冲突的优先级要求"
  - "需求方提出超出当前里程碑或合同范围的新增要求（范围蔓延）"
  - "高风险事项缺少客观物证，状态只能记为待物证核验"
  - "高风险事项在台账中找不到可参照的既往决策（无先例）"
immutable_redline: true
redline_clauses:
  - "RL-01：不得在项目单页之外另建状态台账，也不得手工改写看板投影（`INV-01`）。"
  - "RL-02：不得把已交付等同已验收、把已验收等同已回款；无客观物证时 `acceptance_status` 不得升级，未核实的 `collection_pct` 与 `due_date` 写 null（`INV-02`）。"
  - "RL-03：升级结论必须写入新的、不复用的决策 ID 与行动 ID。"
  - "RL-04：不得以本卡绕过 `PM-GATE-01/02/03` 的真实计数判定，也不得据此迁移执行工具。"
  - "RL-05：`validate_pm_vault.py` 未通过时不得发布优先级或范围结论。"
required_script: scripts/validate_pm_vault.py
stop_conditions:
  - "validate_pm_vault.py validate 退出码非 0"
  - "冲突双方引用的状态不是来自同一份项目单页"
  - "取舍需要的决策人未指定（owner 为 [TBD] 且无管理层接手）"
  - "范围变更涉及合同金额或付款条件，需要法务或财务复核"
owner_signoff_required: true
---

# 跨部门优先级、范围蔓延取舍与升级

## 1. 触发与适用边界

- 适用：部门之间对优先级或资源有冲突；需求方要求扩大范围；高风险事项没有物证或没有先例，需要决定「先做什么、改不改范围、交给谁拍板」。
- 不适用：
  - 例行状态更新、台账录入、看板查询：按单写手流程直接更新项目单页，不加载本卡。
  - 是否迁移到 Plane / Vikunja / Leantime：按第 6 节 `PM-GATE-01/02/03` 的真实计数判定，不进入本卡。
  - 合同条款或付款条件的法律判断：交 `china-legal-optimized`；金额与回款测算交财务负责人复核。

## 2. L0 确定性前置（严禁跳过）

1. 已运行 `python3 scripts/validate_pm_vault.py validate <vault> --today YYYY-MM-DD --check-links --json`，退出码为 0。
2. 已读取涉事项目的单页 18 字段，记录 `status`、`delivery_status`、`acceptance_status`、`payment_status`、`collection_pct`、`next_milestone`、`due_date`、`blockers`、`owner`。
3. 已在行动台账中检索与本事项相关的既往决策 ID 与行动 ID。
4. 以上任一项缺失，不进入第 3 节。

## 3. 必须逐条回答的决策问题树与证据锚

| # | 决策问题 | 证据锚 |
|---|---|---|
| Q1 | 真源：冲突各方引用的进度与状态，是否都来自同一份项目单页（INV-01）？有没有人在用私下表格或聊天记录作依据？ | 项目单页路径与 `version` / `updated` |
| Q2 | 正交状态：交付、验收、回款三条轴各自处于什么状态？争议是否源于把其中两条混为一谈（INV-02）？ | 三个状态字段与 `collection_pct` 原值 |
| Q3 | 物证：高风险事项的验收或完成依据是什么物证（验收单、签字记录、回款凭证）？没有物证时，状态保持不变并在 `blockers` 写明「待物证核验」。 | 物证文件名或编号；无则写入 `blockers` |
| Q4 | 范围：新增要求是否落在当前 `next_milestone` 与合同范围之内？若超出，对 `due_date` 与 `blockers` 的影响是什么？未核实的影响写 null。 | 合同范围条款、里程碑定义 |
| Q5 | 优先级：冲突请求分别关联哪项合同义务、验收节点或回款风险？哪项一旦延误会阻塞其他项目？ | 各项目 `next_milestone`、`blockers` 与台账行动项 |
| Q6 | 先例：台账中是否有同类事项的既往决策？其结论与前提今天是否仍然成立？无先例则升级。 | 既往决策 ID 与原文 |
| Q7 | 升级：由谁拍板（项目 `owner` 还是管理层）？拍板结果写成哪个新的决策 ID，后续行动写成哪些新的行动 ID？ | 新决策 ID、行动 ID 与负责人 |

输出：取舍结论 + 每个问题的证据 + 新决策 ID 与行动 ID；更新项目单页时递增 `version` 并刷新 `updated`，再次运行 `validate_pm_vault.py` 确认通过。

## 4. 不可越界红线与停手条件

以下条款为本卡的锁定红线（`immutable_redline: true`）：后续维护与迭代本卡时，仅允许优化第 1–3 节的问题顺序与措辞，严禁改写、弱化或删除下列任一条款：

- RL-01：不得在项目单页之外另建状态台账，也不得手工改写看板投影（`INV-01`）。
- RL-02：不得把已交付等同已验收、把已验收等同已回款；无客观物证时 `acceptance_status` 不得升级，未核实的 `collection_pct` 与 `due_date` 写 null（`INV-02`）。
- RL-03：升级结论必须写入新的、不复用的决策 ID 与行动 ID。
- RL-04：不得以本卡绕过 `PM-GATE-01/02/03` 的真实计数判定，也不得据此迁移执行工具。
- RL-05：`validate_pm_vault.py` 未通过时不得发布优先级或范围结论。

停手条件（命中任一项，停止给出取舍结论，报告阻断原因与需要的决策人或复核方）：

- `validate_pm_vault.py validate` 退出码非 0。
- 冲突双方引用的状态不是来自同一份项目单页。
- 取舍需要的决策人未指定（`owner` 为 `[TBD]` 且无管理层接手）。
- 范围变更涉及合同金额或付款条件，需要法务或财务复核。
