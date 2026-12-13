# 个股深度研究领域专属叠读模块索引（`modules/`）

> 本目录是 `equity-research-report` 的领域专属 `--overlay-dir` 叠读卡集合，与共享决策卡片四库底座（`dcard`）协同工作。任何叠读卡均不得覆盖或削弱 `SKILL.md` 中的非荐股／禁止自动交易红线与五阶段关卡。

## Core + Overlay 叠读契约

- **命令行入口**：在进入经营、估值、预测或成文前，将脱敏后的 `<=4000` 字符任务画像经标准输入送入：
  ```sh
  dcard bundle --skill equity-research-report --overlay-dir ./modules --media longform --profile-file - --format markdown
  ```
- **强制本地门与主笔覆盖权**：
  - `mod.eq-security-identity-and-filings` 标记为 `priority: "mandatory"` / `judge_mode: "skip_universal"`，不送外部判官、在阶段 1–2 本地强制执行。
  - 其余 3 张 `mod.eq-*` 卡标记为 `judge_mode: "4tier_module"`、`priority: "optional"`、`immutable_redline: false`，保留 `lead_override_allowed: true`；共享红线卡（如 `craft.self-explanatory-writing`）始终不可降级或覆盖。
  - **严格保留既有红线**：单条行情/指标查询不启动深度报告流程；下单、自动交易与荐股保证一律拒绝交易部分；未获预测请求不添加价格预测；不沿用他股或历史项目参数。
- **出站隐私与隔离降级（`fail_open_local`）**：
  - 外发判官画像严格限制在 `<=4000` 字符公开任务描述，严禁附带凭据、邮箱、电话、本地绝对路径或未公开私人草稿。
  - 在无 SOPS/age 密钥或无网络环境，`dcard bundle` 自动以 `provider_used: "fail_open_local"`、`batch_calls: 0`、退出码 `0` 本地完成打包，也可按需直接读取本目录与 `references/`。
- **实跑教训演进路由**：单股参数与个股细节留在输出目录与 [实跑问题账本](../references/two-run-lessons.md)；跨股票／跨技能复用的通用分析、证据或图表防线经 `>=2` 次独立运行验证且 `0` 冲突后，通过 `dcard evolve propose --source retro ...` 提交共享核心库评审。

## 全部 `mod.eq-*` 领域叠读模块卡

| ID | 文件 | 标题 | 分组 | 判官模式 / 优先级 | 适用媒介 | 触发信号 |
|---|---|---|---|---|---|---|
| `mod.eq-security-identity-and-filings` | [eq-security-identity-and-filings.md](eq-security-identity-and-filings.md) | 证券身份核验、A/H 双重上市消歧与一手披露时点门 | `universal_trigger` | `skip_universal` / `mandatory` | `longform, pdf, research` | 证券身份核验、股票代码交易所、AH双重上市、更名消歧、交易所公告日、股本分母口径 |
| `mod.eq-moat-and-unit-economics` | [eq-moat-and-unit-economics.md](eq-moat-and-unit-economics.md) | 竞争护城河财务锚定、单位经济与同业分层可比性 | `analysis` | `4tier_module` / `optional` | `longform, pdf, research` | 护城河、单位经济、资本配置、ROIC、同业可比组、利润质量、现金流背离 |
| `mod.eq-reverse-dcf-and-catalysts` | [eq-reverse-dcf-and-catalysts.md](eq-reverse-dcf-and-catalysts.md) | 反向 DCF 隐含预期、估值倍数校验与可证伪催化剂日历 | `analysis` | `4tier_module` / `optional` | `longform, pdf, research` | 反向DCF、隐含预期、估值倍数、催化剂日历、可证伪条件、情景目标价 |
| `mod.eq-scenario-forecast-and-backtest` | [eq-scenario-forecast-and-backtest.md](eq-scenario-forecast-and-backtest.md) | 情景树、样本外历史回测与显式失效触发器 | `analysis` | `4tier_module` / `optional` | `longform, pdf, research` | 情景预测、滚动回测、基准模型、分布校准、涨跌停约束、失效触发器 |
