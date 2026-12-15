<div align="center">

<img src="assets/banner.svg" alt="jz-skills v2.0：与框架解耦、按需即取的精选 AI Agent Skills 陈列仓横幅" width="1200" />

# jz-skills

**与框架解耦的精选 AI Agent Skills 陈列仓，按需挑取单个技能文件夹接入主流 CLI 与 IDE。**

[![精选技能：10](https://img.shields.io/badge/%E7%B2%BE%E9%80%89%E6%8A%80%E8%83%BD-10-10B981.svg)](#curated-skills)
[![独立伙伴仓：5](https://img.shields.io/badge/%E7%8B%AC%E7%AB%8B%E4%BC%99%E4%BC%B4%E4%BB%93-5-38BDF8.svg)](#companion-repos)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748B.svg)](LICENSE)

[English](README.md) | 简体中文

[生态版图](#ecosystem) · [10 个内置技能](#curated-skills) · [独立伙伴仓](#companion-repos) · [快速上手](#quick-start) · [目录详情与迁移](#deep-dives)

</div>

---

<a id="overview"></a>
`jz-skills` v2.0 是一个与具体框架解耦、拿来即用的 **Agent Skills（智能体技能）** 精选陈列仓——每个技能都是一个以 `SKILL.md` 为入口的自包含文件夹，按需附带参考手册、脚本、模板或数据契约，供 AI 编程 CLI 与 IDE 智能体按任务加载。用这套仓库不必整仓照搬，也无须绑定重型编排运行时：按需挑出单个 `skills/<name>/` 文件夹，复制或软链进全局 `~/.agents/skills/`（或项目 `.agents/skills/`），就能直接启用。

仓内全部技能均面向主流支持技能加载的 CLI 与 IDE（如 Claude Code、Codex、Cursor、Gemini CLI、OpenCode、Hermes、Antigravity、Kiro、Pi 等）设计。需要审一份中国法下的商业服务合同？只需软链 `skills/china-legal-optimized/`；需要做一份证据可溯源的个股深研报告、写一份 8 元素闭环的质量改进复盘，或把沉淀十年的浏览器书签策展成可重导入结构？只取 `skills/equity-research-report/`、`skills/cqi-plan-writer/` 或 `skills/bookmark-organizer/` 即可按各自阶段门禁直接跑通。

---

<a id="ecosystem"></a>
## 生态版图

<p align="center">
  <img src="assets/ecosystem-map.svg" alt="jz-skills 生态版图：展示仓内 skills 目录的 10 个精选技能与 5 个独立公开伙伴仓的定位分工" width="1100" />
</p>

*概念导航图：`jz-skills` 仓内 `skills/` 收录 10 个可独立取用的精选领域技能，另 5 个体量更大、迭代独立的专项工具仓在各自的公开 GitHub 仓库中单独维护与发版。*

- **仓内 `skills/`（10 个精选技能）**：聚焦垂直领域的工作流、验证门禁与轻量脚本，直接从本仓按目录挑取使用。
- **独立公开伙伴仓（5 个）**：面向工程对抗验证、文档双向转换、3D 打印建模与技能治理的独立专项仓库，各自拥有完整 CLI、测试套件与独立许可证。

---

<a id="curated-skills"></a>
## 10 个精选内置技能

| 技能 | 核心定位与工作流 | 适用场景 | 亮点约束与边界说明 |
| :--- | :--- | :--- | :--- |
| [`equity-research-report`](skills/equity-research-report/SKILL.md) | 可复现的个股深度研究流程，设 5 道阶段关卡：证券身份核验、带时点证据表、财务/护城河/反向 DCF 与催化剂分析、按需运行的本标的股价情景预测与回测、结论先行的中文 Markdown + 图表 + A4 PDF 交付。 | 个股基本面深研、长线竞争格局分析、指定窗口情景预测与研究报告 | 仅作深度研究与情景分析，绝不提供投资建议、收益保证或自动交易；未要求预测时不附带价格预测。独立可用，若环境已装可选配套辅助 CLI 可按技能说明自动增强。 |
| [`china-legal-optimized`](skills/china-legal-optimized/SKILL.md) | 中国大陆法务精简内核（v2.0.0 纯 MIT），覆盖九大领域（合同审查、劳动人事含 2025 司法解释二、AI/医疗数据合规与 SaMD/DPA、工程招投标与 2024–2025“背靠背”条款、公司治理、知识产权、民事诉讼、个人法务、物业管理），内置 5 项硬核 Gate Stamp、`.docx` 批注防篡改校验与 Python 3.9+ 确定性法律计算脚本。 | 企业合同审查、`.docx` 批注校验、`N`/`N+1`/`2N` 与逾期利息/法定期间计算、合规排雷 | 仅作法律信息参考，不构成正式法律意见。内置非律师免责硬门禁、多租户隔离公开源实时核验、严禁 AI 心算与静默改动 `.docx` 正文，以及高风险/涉诉升级执业律师机制。 |
| [`destiny-matrix`](skills/destiny-matrix/SKILL.md) | 性格本位的多维深度解析框架（v3）：以荣格八维认知功能与 John Beebe 八原型为主语，配合 Python 确定性排盘脚本覆盖八字、紫微斗数与西方占星三维印证，经四判官独立校验后输出单文件 HTML 叙事成品。 | 结合人格结构与时间节律的深度个人剖析与关系动力学梳理 | 坚持“玄学辅证而非宿命预言”与反宿命禁词清单；强制使用 `scripts/cast_chart.py` 等脚本计算而非手算，并给出具体可操作成长路径。 |
| [`cqi-plan-writer`](skills/cqi-plan-writer/SKILL.md) | 领域无关的持续质量改进（CQI）与事故复盘写作方法论，内置 4 套领域 Profile（Agent Skill、事故复盘、系统架构、业务流程），强制 8 元素问题追溯（`Signal → Impact → Root Cause → Fix → Verify → Before → After → Lessons Learned`）、置信度标注与 `0–1` 问题清单健康评分。 | 事故复盘（postmortem）、持续质量改进计划、系统与流程迭代追踪 | 回写强制全文重构（已完成项沉淀至附录而非打补丁堆叠）；要求直接查证源码与实跑结果而非盲信旧审计，并明确区分清单计分与实测可用率。 |
| [`goalgen`](skills/goalgen/SKILL.md) | 纯规格编译器：通过 7 步闭锁流程（意图采集 → 角色绑定 → 跨 CLI 能力匹配校验 → 人工或对抗式 AI 确认门接线 → 模板填充 → 25 检查点自审 → 产出）把模糊任务编成紧凑一页纸与 19 字段可裁决 goal 契约。 | 多 CLI 协作或单 CLI 长程任务的规范化任务书与验收边界编排 | **纯生成器边界**：只产出 goal 契约，绝不亲自执行任务或拉起其他 CLI。每条验收标准强制采用 `criterion / verifier / threshold` 三元组，附带 `scripts/validate_data.py` 校验数据层。 |
| [`dual-link-pm`](skills/dual-link-pm/SKILL.md) | 轻量级多实体双链项目管理体系（v1.0.1 纯 MIT，中英双语枚举与脚手架）：坚持结构化双链 Markdown 单真源（`INV-01`）与交付 × 验收 × 回款三态正交解耦（`INV-02`），内置 18 字段 Frontmatter 契约、原生 Obsidian Bases（`.base`）跨实体总览与单实体看板、永不复用的周次决策/行动项编码，以及零依赖纯 Python 3.9+ 校验与脚手架脚本。 | 多实体精益项目组合管理、交付/验收/回款解耦追踪与 Obsidian Bases 多维看板 | 未核实回款率与到期日强制填 `null`（零虚构）、内置 28 天静默自动预警与单写者 AI 助理纪律，并设定升级重型开源 PM（Plane / Vikunja / Leantime）的三条量化硬门槛（`PM-GATE-01/02/03`）。 |
| [`bookmark-organizer`](skills/bookmark-organizer/SKILL.md) | 把多年沉积的浏览器书签当作个人档案来策展的三层本体工作流——按行动性分为 **工作台**（高频直达）、**资料库**（可检索参考）与 **年轮**（按时代保真留存），产出可重导入的 Chrome Bookmarks JSON、聚合治理报告与删除/重命名双台账。 | 治理积累多年的大体积浏览器书签，兼顾高频效率与历史留存 | 原件只读、输入输出 URL 零丢失、判断类步骤全局上下文执行（禁止分块乱分）、硬性结构上限（深度 `<= 3`、单夹 `<= 50`、禁“杂项”桶、清空收件箱），敏感目录全程仅输出聚合计数。 |
| [`blip-transfer`](skills/blip-transfer/SKILL.md) | 面向 macOS 已安装 Blip 桌面端的文件传输技能：提供非官方、带版本探测的本地无头 RPC CLI（支持在 Mac 锁屏状态下发起新的常规文件传输）及独立的解锁桌面 Swift GUI 助手，并维护跨运行时共享的设备与联系人核对记录。 | 在 macOS 上通过编程 CLI 发起经用户当次授权的 Blip 文件发送 | **仅限 macOS Blip 桌面端。** 内置严格隐私与授权硬门禁：私人设备清单存于仓外本地文件（`~/.agents/private/blip-transfer/devices.json`），新条目必须由人工确认类型与归属，每次发送须当次明确授权，不支持的沙箱环境闭锁拒绝且绝不绕过。 |
| [`calendar-manager`](skills/calendar-manager/SKILL.md) | 通过 macOS EventKit 管理日程与 Apple 提醒事项，将截图、票据和录音转写整理为日程，通过 iCloud CalDAV（RFC 8607）上传原图并下载校验 SHA-256。 | 预约排期、冲突检查、占位日程更新与原图核验 | **日历白名单默认关闭。** 私人配置、路由规则和可选记忆助手的偏好文件 `memory.json` 均保存在仓外。记忆永不授予日历权限。更新时原地替换提醒，手机端可访问性需实机确认。 |
| [`expert-learning-guide`](skills/expert-learning-guide/SKILL.md) | 自适应专业问答、概念拆解与渐进式教学技能：按学习者的真实目的与当前基础动态选择核心框架、误区边界、类比机制与可选单题主动检索反馈，把“真正理解”本身视作完整终点。 | 快速入门陌生专业领域、厘清复杂概念机制或进行交互式练习 | 单文件零依赖技能。不强行套用 30 天计划或强迫测验；对时效性或高风险结论强调一手查证并区分事实、推断与建议，对医疗/法律/财务边界作清晰提示。 |

---

<a id="companion-repos"></a>
## 独立公开伙伴仓（5 个）

以下 5 个专项工具仓与本仓同源演化，现已在各自的独立公开仓库中维护与发布：

| 仓库 | 定位与核心能力 | 许可证 |
| :--- | :--- | :--- |
| [`Loveacup/overlord-mode`](https://github.com/Loveacup/overlord-mode) | 分级对抗式工程技能（`L1` / `L2` / `L3`），集成 `0-Token` 确定性种子模糊测试、属性测试棘轮、冷启动红队审计、并行 `Arena` 工作树与变绿后代码做减法。 | MIT |
| [`Loveacup/3d-print-modeling`](https://github.com/Loveacup/3d-print-modeling) | 开放式 3D 打印项目技能，贯通诉求澄清、参数化 CAD 建模、视觉表达、打印工艺优化、项目协作与持续知识回流。 | 见该仓 |
| [`Loveacup/2pdf`](https://github.com/Loveacup/2pdf) | Markdown/HTML 排版导出高颜值 PDF、PNG 或公众号 HTML，同时支持 PDF 合并、拆分、旋转、水印、加密、表单填写与轻量文本/表格提取（隔离环境安装）。 | 见该仓 |
| [`Loveacup/2md`](https://github.com/Loveacup/2md) | 本地文档（PDF、PPTX、DOCX、XLSX、扫描件）转 Markdown，支持图片资产提取、视觉转写描述及 Marker 结构化解析接口。 | 见该仓 |
| [`Loveacup/skill-authoring`](https://github.com/Loveacup/skill-authoring) | 可移植 Agent Skill 的编写规范、评测校验、技能集治理与经验驱动演化方法论。 | MIT |

*许可证提示：各独立仓库均受其自身 `LICENSE` 与上游依赖条款约束，使用前请以目标仓库内声明为准，勿默认套用本仓 MIT 许可证。*

---

<a id="quick-start"></a>
## 快速上手

### 1. 克隆并运行本地结构自检

```sh
git clone https://github.com/Loveacup/jz-skills.git
cd jz-skills

# 本地校验 v2.0 目录结构、技能 frontmatter 与相对链接
python3 scripts/verify_repo.py
```

### 2. 按需挑取单个技能接入你的 CLI 或项目

先指定需要启用的技能目录名，再按偏好选择**软链**（跟随 `git pull` 自动更新）或**拷贝**（独立冻结副本）到全局 `~/.agents/skills/` 或项目 `.agents/skills/`（如使用 `.claude/skills/`、`.dsh/skills/` 等宿主专属目录，替换对应目标路径即可）：

```sh
# 指定要安装的单个技能目录名
SKILL_NAME="expert-learning-guide"

# 方式 A：软链至全局 ~/.agents/skills/（随本克隆同步更新）
mkdir -p ~/.agents/skills
ln -s "$(pwd)/skills/${SKILL_NAME}" "$HOME/.agents/skills/${SKILL_NAME}"

# 方式 B：拷贝独立副本至指定项目目录
TARGET_REPO="/path/to/your-project"
mkdir -p "${TARGET_REPO}/.agents/skills"
cp -R "skills/${SKILL_NAME}" "${TARGET_REPO}/.agents/skills/${SKILL_NAME}"
```

### 3. 可选技能依赖说明

- 多数技能为纯 Markdown 工作流或仅依赖 Python 3 标准库（`expert-learning-guide`、`china-legal-optimized`、`cqi-plan-writer`、`goalgen`、`dual-link-pm`、`bookmark-organizer`）。
- `destiny-matrix` 排盘脚本按需使用 `lunar_python`、`iztro-py`、`pyswisseph`、`geonamescache`、`timezonefinder` 等 Python 包，详见 `skills/destiny-matrix/SKILL.md`。
- `blip-transfer` 仅适用于已安装 Blip 桌面端的 macOS，首次使用前需运行 `python3 skills/blip-transfer/scripts/inventory.py init` 初始化本地私人设备清单。
- `calendar-manager` 需要 Python 3.11+。EventKit 路径需要 macOS 14+、Swift 与相应完整访问权限。首次使用请先发现日历，再按[配置示例](skills/calendar-manager/examples/config.example.json)在仓外建立白名单。
- 部分技能（如研究与文档交付类）支持在环境已装配套辅助 CLI 时按技能内部说明自动增强，未安装时亦可独立运行。

---

<a id="deep-dives"></a>
## 目录详情、版本迁移与 AI 接入

各技能内部参考目录清单、`v1 → v2` 重构迁移说明与面向 AI 助手的按需安装提示词收纳在下方默认折叠区。

<details>
<summary>各技能内部目录与参考清单</summary>

```text
jz-skills/
├── assets/
│   ├── banner.svg                          # 首屏横幅
│   └── ecosystem-map.svg                   # 10 个精选技能与 5 个独立伙伴仓生态版图
├── scripts/
│   └── verify_repo.py                      # 本地目录结构、frontmatter、链接、资产与隐私自检脚本
├── skills/
│   ├── equity-research-report/             # 13 文件：SKILL.md + references/ (6) + modules/ (5) + templates/report.md
│   ├── china-legal-optimized/              # 27 文件：SKILL.md + references/ (11) + cross-cutting/ (5) + verification/ (5) + scripts/ (2) + tests/ (1) + 2 篇文档
│   ├── destiny-matrix/                     # 45 文件：SKILL.md + scripts/ (7) + references/ (15) + memory/ (6) + tests/ (3) + _archive/v1/ (11) + 2 篇文档
│   ├── cqi-plan-writer/                    # 11 文件：SKILL.md + references/ (8：4 套 Profile、评分、信号与同步) + templates/ (2)
│   ├── goalgen/                            # 11 文件：SKILL.md + data/ (6) + references/ (2) + scripts/validate_data.py + tests/test_required.py
│   ├── dual-link-pm/                       # 18 文件：SKILL.md + references/ (2) + templates/ (4) + examples/starter-vault/ (9) + scripts/validate_pm_vault.py + tests/test_dual_link_pm.py
│   ├── bookmark-organizer/                 # 4 文件：SKILL.md + scripts/bookmark-cli.py + references/ (2)
│   ├── blip-transfer/                      # 13 文件：SKILL.md + scripts/ (5：blip-rpc.py、inventory.py、annotate.py、blip.swift、verified-builds.json) + references/ (5) + tests/ (2)
│   ├── calendar-manager/                   # 26 文件：SKILL.md + scripts/ (8) + references/ (10) + examples/ (3) + tests/ (4)
│   └── expert-learning-guide/              # 1 文件：单文件自包含 SKILL.md
├── LICENSE                                 # MIT 许可证
├── README.md                               # 英文主文档
└── README.zh-CN.md                         # 简体中文完整镜像
```

</details>

<details>
<summary>v1 → v2 结构重构与迁移去向说明</summary>

早期的 `v1` 版本按宿主任命目录（`shared/`、`hermes/`、`omp/`、`pi/` 及多端同步脚本）组织，更偏向个人多端部署合集。升级至 **`v2.0`** 后，本仓精简为结构统一、与运行时解耦的 `skills/<name>/` 公开陈列仓：

- **已毕业至独立公开仓的技能**：
  - `overlord-mode` → [`Loveacup/overlord-mode`](https://github.com/Loveacup/overlord-mode)
  - `3d-print-modeling` → [`Loveacup/3d-print-modeling`](https://github.com/Loveacup/3d-print-modeling)
  - `2pdf` → [`Loveacup/2pdf`](https://github.com/Loveacup/2pdf)
  - `2md` → [`Loveacup/2md`](https://github.com/Loveacup/2md)
  - `skill-authoring` → [`Loveacup/skill-authoring`](https://github.com/Loveacup/skill-authoring)
- **已公开归档的早期实验**：早期多智能体治理配置实验已归档至公开仓 [`Loveacup/hermes-s6m-a2a`](https://github.com/Loveacup/hermes-s6m-a2a)。
- **已退役或强绑定私有环境的旧技能**：依赖特定个人环境或已被独立方案取代的 v1 技能已从活跃 `main` 分支移除，确保 `skills/` 中每个目录都保持可移植与开箱自明。在将 `main` 重置为干净的 `v2.0` 基线时，旧版 v1 历史已离线归档，以保持公开仓库轻量化与可移植性。

</details>

<details>
<summary>给 AI 助手的按需安装提示词</summary>

在本地克隆好的 `jz-skills` 目录中，可将下方提示词交给你的 AI 编程助手，由它协助安全挑选并安装单个技能：

```text
请检查当前 jz-skills v2.0 仓库，帮我按需挑选并接入合适的技能。

1. 先执行只读检查：列出 `skills/` 目录并运行 `python3 scripts/verify_repo.py` 确认仓库完整，不修改仓库外任何文件。
2. 只向我确认两个简短问题：需要启用 `skills/` 中的哪几个技能，以及希望以软链还是拷贝方式放入全局 `~/.agents/skills/` 或指定项目的 `.agents/skills/`。
3. 阅读目标技能的 `SKILL.md`，核对平台要求（例如 `blip-transfer` 仅支持 macOS Blip 桌面端）与可选依赖，并在执行写入前先列出精确目标路径与命令等待确认。
4. 完整保留既有无关技能，未经明确同意绝不覆盖未受管目录，并确保任何私人运行状态（如 `blip-transfer` 设备清单）严格保存在本仓库之外。
```

</details>

---

<a id="license"></a>
## 许可证

本仓库基于 [MIT License](LICENSE) 开源发布。上文列出的 5 个独立公开伙伴仓遵循各自仓库内的许可证条款。
