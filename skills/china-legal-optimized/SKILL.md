---
name: china-legal-optimized
description: "中国大陆法务综合精简内核（v2.0.0 MIT），提供企业级合同审核与 OOXML 批注校验、法律咨询、合规评估与确定性法律计算。覆盖九大领域：(1)合同法务-立场声明/框架拷问/五类路由/Playbook偏离分级/NDA分诊/超长合同L0-L2分层审查与.docx批注零篡改校验 (2)劳动人事-2025劳动争议司法解释二/规章制度民主程序/N/N+1/2N精确计算 (3)AI与医疗数据合规-个保法敏感医疗信息/2025 AI生成内容标识办法/AI+医疗卫生规范/2026最高法涉AI意见/SaMD注册边界/医院DPA (4)工程招投标-中标合同成立/黑白合同/资质挂靠分包/2024-2025背靠背付款条款无效规则 (5)公司治理-2023修订公司法与5年认缴过渡期 (6)知识产权 (7)民事诉讼与法定期间计算 (8)个人法务 (9)物业管理。触发词：合同审核、审查合同、批注合同、背靠背条款、招标投标、医疗AI合规、SaMD、AI标识、DPA、劳动纠纷、经济补偿、N+1、2N、竞业限制、股权架构、注册资本、起诉流程、诉讼时效、上诉期、物业管理、legal review、contract review、China law。"
version: 2.0.0
license: MIT
platforms: [linux, macos]
tags: [legal, china-law, contract-review, labor, ai-compliance, engineering-bidding, deterministic-calc]
---

# 中国法务精简内核（China Legal Optimized v2.0.0）

> **非律师定位声明**：本技能仅提供基于中国大陆公开法律法规的信息梳理、合同风险审查框架与确定性计算工具，**不构成执业律师的正式法律意见**。涉及刑事风险、人身安全、时效临界、重大利益、已涉诉/仲裁或不可逆签署决策时，必须立即升级并咨询执业律师。

---

## 一、五阶段强制编排流水线（总控入口：`verification/gates.md`）

任何实质分析或文档审查开始前，必须先加载 `verification/gates.md` 并装配全部 10 份协议模块（`verification/*` 5 份 + `cross-cutting/*` 5 份），严格按以下五步闭环执行：

### 阶段 ①：`grill-framework` 事实确认 + 强制立场声明
加载 `cross-cutting/grill-framework.md` 与 `cross-cutting/non-lawyer-gate.md`，在正文分析前先输出 **📋 事实确认块**（标注 `✅ confirmed` / `⚠️ assumed` / `❓ unknown`）：
- **五基础要素**：管辖地（省/市）、时间线（签约/争议/送达日）、主体身份、标的金额、程序状态。
- **强制立场声明**（合同/谈判/争议场景必答）：明确**代表哪一方**（甲方/乙方、发包方/承包方、雇主/员工）、**必守底线（Must-Keep）** 与 **可退让项（Tradeables）**。
- **缺失阻断**：关键事实 `unknown` 时优先追问；单轮不可补全时强制进入 `provisional mode`（仅做带显式假设的方向性分析），涉及法定期间触发日缺失时由计算器返回 `needs_confirmation`，严禁猜测确定日期或数额（红线 ④、⑦）。

### 阶段 ②：领域路由 + 可选外置企业 `Playbook` 探测
按用户需求加载对应 `references/*.md`（可按跨领域需要组合加载，严禁臆造条号）：

| 领域 | 典型场景 | 参考文档 |
|---|---|---|
| 合同法务 | 商业/租赁/服务/采购合同、NDA 三级分诊、超长合同 L0–L2 分层与 `.docx` 批注 | `references/contracts.md` |
| 劳动人事 | 经济补偿 `N`/`N+1`/`2N`、2025 劳动争议司法解释（二）、规章制度与解雇调岗 | `references/labor.md` |
| AI、数据与医疗健康 | 医疗敏感个人信息、AI 内容标识办法、AI+医疗卫生、涉 AI 司法意见、SaMD、医院 DPA | `references/ai-data-healthcare.md` |
| 工程勘察设计与招投标 | 招投标中标合同成立、黑白合同、资质挂靠分包、验收陷阱、2024–2025“背靠背”条款 | `references/engineering-bidding.md` |
| 公司治理 | 2023 修订《公司法》5 年实缴制、国务院令第 784 号过渡期、股权架构与三会治理 | `references/corporate.md` |
| 知识产权 | 专利、商标、著作权、商业秘密与侵权救济 | `references/ip.md` |
| 民事诉讼 | 立案管辖、诉讼时效、上诉期、证据规则、保全与执行 | `references/litigation.md` |
| 个人法务 | 婚姻家事与彩礼新规、遗产继承、房产交易、消费维权 | `references/personal.md` |
| 物业管理 | 业主大会/业委会、物业费、维修资金（严格区分全国框架 L1 与地方标准 L3） | `references/property.md` |

- **外置企业 Playbook 探测**：若宿主会话上下文或工作区显式提供了组织自有合同审查 `Playbook` / 条款基准线，须优先加载作为己方立场与偏离分级基准；若无外置 Playbook，则执行本技能通用审查基准。

### 阶段 ③：`volatility-classes` 判级 + `web-research-gate` 公开源动态核验
加载 `verification/volatility-classes.md`、`verification/web-research-gate.md`、`verification/version-schema.md` 与 `cross-cutting/source-tags.md`：
- **L0/L1**（稳定原则/现行条文结构）：须标 `[法条原文：《法名》第X条]`；条号不确切时标 `[条号待核]`，严禁编造条号（红线 ①）。
- **L2/L3**（现行效力、2024–2026 修法/司法解释、地方标准、LPR、社平工资、税率、诉讼费与管辖门槛）：**MUST** 通过宿主动态联网能力（优先 `web-research-router` 或宿主公开搜索）按 4 级官方源瀑布实时核验，回填 `[检索·YYYY-MM-DD·来源]`。
- **多租户隔离铁律**：在企业或第三方隔离环境中检索时，必须显式限定外部公开检索源（如传入 `--sources exa,tavily,brave,github`），**严禁**查询宿主个人知识库或内部工单，且搜索词必须脱敏。
- **Fail-Closed 降级**：检索失败或无网时一律标注 `[未核验·需查证：官方入口]`，严禁用模型记忆数字兜底（红线 ②）。

### 阶段 ④：确定性工具链强制闭环（纯 Python 3.9+ 标准库）
凡触发以下两类操作，**必须**通过本技能确定性脚本完成并核验退出码：

1. **金额与法定期间计算（红线 ⑪，严禁 AI 心算）** — 调用 `scripts/legal_calc.py`：
   - 经济补偿/赔偿金：`python3 scripts/legal_calc.py severance --mode N|N+1|2N --monthly-wage <数额> --start-date YYYY-MM-DD --end-date YYYY-MM-DD [--last-month-wage <数额>] [--local-social-avg-wage <当地核验值>] --json`（缺失社平工资时不传该参，脚本输出 `unprovided_verify_local`，严禁硬编码默认数）。
   - 逾期利息/违约金：`python3 scripts/legal_calc.py overdue-interest --principal <本金> --start-date YYYY-MM-DD --end-date YYYY-MM-DD --annual-rate-pct <年化%> [--multiplier <倍数>] [--lpr-annual-pct <同期LPR%>] --json`。
   - 法定期间截止日：`python3 scripts/legal_calc.py deadline --type <civil_appeal_judgment|civil_appeal_ruling|labor_arbitration_apply|labor_litigation_after_arb|civil_statute_limitation|custom_days|custom_months> [--trigger-date YYYY-MM-DD --trigger-confirmed] --json`（未确认触发日时 Fail-Closed 返回 `needs_confirmation`）。

2. **`.docx` 原生批注防篡改校验（红线 ⑫）** — 联动宿主 `docx` 技能输出 OOXML 批注或修订版后，交付前必跑 `scripts/verify_docx_comments.py`：
   - 默认 `comments-only` 模式（合同正文及页眉页脚零静默修改、禁止擅自插入 `w:ins`/`w:del`、批注 ID 与范围锚点严格闭合）：
     `python3 scripts/verify_docx_comments.py --orig <原合同.docx> --reviewed <批注版.docx> --mode comments-only --json`
   - 仅当用户明确要求 Track Changes 修订模式时切换 `--mode redlines`（仍强制检验批注锚点闭合）。

### 阶段 ⑤：`output-gate` 五项硬核 `Gate Stamp` + `output-checklist` + 12 条红线
成稿后必须依次过 `verification/output-gate.md`（硬阻断）、`cross-cutting/anti-patterns.md`（12 条负向红线）与 `cross-cutting/output-checklist.md`（6 项表达软自检）：
- 末尾 **MUST** 打印 `🔍 Gate Stamp`（①事实与立场确认 ②检索与工具核验 ③法条溯源 ④版本现行 ⑤免责升级）。
- **任一项出现 `❌` 绝不放行**：必须回正文补全、运行脚本校验、按规降级为 `⚠️` 或删除未证实断言后再输出。

---

## 二、合同审查快速执行规程（详版见 `references/contracts.md`）

1. **前置**：立场声明（代表方 + 底线/可退让项）+ 外置 Playbook 探测 + 四项框架拷问（单边义务、不对称退出、虚假前提、对等违约责任）。
2. **分层**：超长合同先抽 **L0 总账**（主体/标的/总价/付款节点/违约上限/管辖）与 **L1 条款坐标索引**，再对 🔴/关键 🟡 争点做 **L2 原文精审**；标准 NDA 走 **🟢 Green / 🟡 Yellow / 🔴 Red** 三级分诊。
3. **修改路由**：按最小必要修改原则标注 `replace` / `insert` / `delete` / `comment` / `report-only` 与风险等级（🔴 高 / 🟡 中 / 🟢 低）。
4. **交付校验**：若输出 `.docx` 批注稿，交付前必附 `verify_docx_comments.py` 通过结果。

---

## 高歧义决策判断锚点（零外部依赖）

- 判断锚点卡是针对少数高歧义取舍场景的固定问题树：写明触发条件、必须先跑的确定性脚本、逐条回答的决策问题与证据锚，以及不可越界的红线和停手条件。
- 例行确定性任务（法律咨询、计算、期间推算、`.docx` 批注校验、Playbook 标准一致项）不加载锚点卡，零额外延迟与上下文。
- 仅当命中下表高歧义触发条件时：先运行 L0 确定性脚本，再只加载 1 张匹配的 `decision-anchors/*.md`，逐条回答其问题树；红线与停手条件以卡片第 4 节为准。
- 每张判断锚点卡自带锁定红线（`immutable_redline: true`），后续迭代仅优化问题顺序与表达，不得改写或削弱锁定红线；全部流程以纯 Markdown 与本地 Python 脚本运行，零外部服务或框架依赖。

| 高歧义触发 | L0 脚本 | 锚点卡 |
|---|---|---|
| 可协商偏离（Negotiable Deviation）首选改法被拒，进入多轮让步 / 交换条件 / BATNA 停手线 | `scripts/legal_calc.py` | [`decision-anchors/negotiation-concession-ladder.md`](decision-anchors/negotiation-concession-ladder.md) |
| 无外置 Playbook，却被要求按公司立场取舍 | `scripts/legal_calc.py` | [`decision-anchors/no-playbook-baseline.md`](decision-anchors/no-playbook-baseline.md) |

---

## 三、目录索引与合规说明

- `verification/`：`gates.md` · `volatility-classes.md` · `web-research-gate.md` · `version-schema.md` · `output-gate.md`
- `cross-cutting/`：`grill-framework.md` · `source-tags.md` · `non-lawyer-gate.md` · `output-checklist.md` · `anti-patterns.md`
- `references/`：9 份领域参考文档 + `compliance-verification.md` + `cc-review-2026-06-01.md`
- `decision-anchors/`：2 张高歧义判断锚点卡（见上方「高歧义决策判断锚点」路由表）
- `scripts/`：`legal_calc.py` · `verify_docx_comments.py`（纯 Python 3.9+ 标准库，零第三方依赖）
- `tests/`：`test_china_legal_v2.py`（全链路单元测试与静态契约校验）

---

*本技能为纯 MIT Clean-Room 原创实现，仅提供法律信息参考，不构成执业律师正式法律意见。*
