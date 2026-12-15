---
id: anchor.legal.negotiation-concession-ladder
skill: china-legal-optimized
kind: decision-anchor
trigger:
  - "外置 Playbook 偏离分级结果为可协商偏离（Negotiable Deviation），且对方拒绝首选改法"
  - "同一条款进入第二轮及以上让步谈判"
  - "需要设定交换条件或 BATNA 停手线"
immutable_redline: true
redline_clauses:
  - "RL-01：不得改动、弱化或重新分级 Playbook 红线条款；红线项一律走红线升级（Redline Escalation）。"
  - "RL-02：任何金额、违约金、逾期利息与法定期间只引用 `legal_calc.py` 输出，不心算、不估算。"
  - "RL-03：每一级让步必须绑定对方的对等交换条件，不得无条件单方让步。"
  - "RL-04：越过 BATNA 停手线或授权上限时停止让步建议，升级业务负责人审批。"
  - "RL-05：本卡不替代执业律师意见，不改变 output-gate 的 Gate Stamp 放行规则。"
required_script: scripts/legal_calc.py
stop_conditions:
  - "让步对象属于 Playbook 红线条款"
  - "让步涉及的金额、违约或逾期条款尚未经 legal_calc.py 计算锚定，或 deadline 返回 needs_confirmation"
  - "立场声明中的必守底线（Must-Keep）或授权人缺失"
  - "对方条件已低于业务方确认的 BATNA 停手线"
owner_signoff_required: true
---

# 可协商偏离的多轮让步阶梯

## 1. 触发与适用边界

- 适用：组织提供了外置 Playbook，某条款被分级为「可协商偏离（Negotiable Deviation）」，首选改法被对方拒绝，需要设计第二轮及以后的让步、交换条件与停手线。
- 不适用：
  - 标准一致（Aligned）条款：无需谈判。
  - 红线升级（Redline Escalation）条款：按 `references/contracts.md` 1.4 升级管理层或执业律师，不进入本卡。
  - 组织未提供 Playbook：改用 `decision-anchors/no-playbook-baseline.md`。
  - 纯计算、期间推算或 `.docx` 批注校验：直接走脚本，不加载本卡。

## 2. L0 确定性前置（严禁跳过）

1. 已输出阶段 ① 的 📋 事实确认块与强制立场声明（代表方、必守底线 Must-Keep、可退让项 Tradeables）。
2. 已按 Playbook 给出该条款的偏离分级、首选改法与次优退让方案（Fallback），并标注合同条号（L1 坐标索引）。
3. 每一级让步只要涉及金额、违约金、逾期利息或期间，先运行 `scripts/legal_calc.py` 对应子命令（`severance` / `overdue-interest` / `deadline`，均带 `--json`），记录命令、退出码与输出字段；`deadline` 返回 `needs_confirmation` 时停在此处追问触发日。
4. 以上任一项缺失，不进入第 3 节。

## 3. 必须逐条回答的决策问题树与证据锚

| # | 决策问题 | 证据锚 |
|---|---|---|
| Q1 | 该条款是否确属可协商偏离？有没有任何一项落入 Playbook 红线？落入则停（RL-01）。 | Playbook 条目编号 + 合同条号原文（L2 精审段落） |
| Q2 | 首选改法是什么？对方拒绝的理由是什么，是否有书面记录？ | 对方回函/会议纪要原句 |
| Q3 | 让步阶梯：按己方成本从低到高排列每一级，每级写明「让出什么、换回什么、数额影响、授权人」。 | 每级数额影响引用 `legal_calc.py` 输出字段；授权人引用立场声明 |
| Q4 | 每级让步绑定的交换条件是什么（例如付款节点、责任上限对等、验收异议期、解除权对等）？没有交换条件的让步删除（RL-03）。 | 对应条款坐标 + 拟改文本 |
| Q5 | BATNA：谈判破裂时己方的替代方案是什么（不签、换交易对手、维持现合同）？停手线由谁书面确认？ | 业务负责人书面确认；未确认则停 |
| Q6 | 多轮让步累计后，是否仍在必守底线之内？累计数额是否重新计算？ | 累计口径重新运行 `legal_calc.py` 的输出 |
| Q7 | 每一级让步映射到哪类修改路由（`replace` / `insert` / `delete` / `comment` / `report-only`）？需业务方确认商业背景的项走 `comment`。 | 五类路由表（`references/contracts.md` 1.3） |

输出：一张让步阶梯表（级别 × 让出 × 换回 × 数额来源 × 授权人 × 停手线），末尾照常打印 Gate Stamp。

## 4. 不可越界红线与停手条件

以下条款为本卡的锁定红线（`immutable_redline: true`）：后续维护与迭代本卡时，仅允许优化第 1–3 节的问题顺序与措辞，严禁改写、弱化或删除下列任一条款：

- RL-01：不得改动、弱化或重新分级 Playbook 红线条款；红线项一律走红线升级（Redline Escalation）。
- RL-02：任何金额、违约金、逾期利息与法定期间只引用 `legal_calc.py` 输出，不心算、不估算。
- RL-03：每一级让步必须绑定对方的对等交换条件，不得无条件单方让步。
- RL-04：越过 BATNA 停手线或授权上限时停止让步建议，升级业务负责人审批。
- RL-05：本卡不替代执业律师意见，不改变 output-gate 的 Gate Stamp 放行规则。

停手条件（命中任一项立即停止输出让步建议，说明原因并列出需补的信息或审批人）：

- 让步对象属于 Playbook 红线条款。
- 让步涉及的数额或期间尚未经 `legal_calc.py` 计算锚定，或 `deadline` 返回 `needs_confirmation`。
- 必守底线或授权人缺失。
- 对方条件已低于业务方确认的 BATNA 停手线。
