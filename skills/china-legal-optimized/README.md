# China Legal Optimized (`v2.0.0` Lean Kernel)

> 纯 MIT 许可、Clean-Room 原创编写的中国大陆法务精简内核技能：以「事实与立场前置确认 → 公开官方源实时核验 → 纯 Python 标准库确定性工具闭环 → 五项硬核 Gate Stamp 验收」取代静态百科堆砌与 AI 心算。

## 核心架构

```
china-legal-optimized/
├── SKILL.md                           # 薄编排入口（v2.0.0，<= 250 行）
├── README.md                          # 本说明文档
├── INSTALL.md                         # 安装与快速上手指南
├── verification/                      # 5 份硬验证协议（active v2.0.0）
│   ├── gates.md                       #   五阶段控制流总图
│   ├── volatility-classes.md          #   L0–L3 挥发性判级
│   ├── web-research-gate.md           #   公开外部源检索闸门 + 多租户隔离 + 4 级官方源瀑布
│   ├── version-schema.md              #   资料时效与 stale 判定
│   └── output-gate.md                 #   5 项硬核 + 🔍 Gate Stamp 总成
├── cross-cutting/                     # 5 份跨领域协议（active v2.0.0）
│   ├── grill-framework.md             #   事实确认块 + 强制立场声明
│   ├── source-tags.md                 #   溯源标签唯一数据源 + 防错引规范
│   ├── non-lawyer-gate.md             #   非律师免责 / HARD 升级 / provisional mode
│   ├── output-checklist.md            #   6 项表达质量软自检
│   └── anti-patterns.md               #   12 条负向红线（含禁心算、禁静默改 .docx 正文）
├── references/                        # 9 份领域参考 + 2 份治理说明
│   ├── contracts.md                   #   企业级合同审查、NDA 分诊、L0–L2 分层与 OOXML 批注
│   ├── labor.md                       #   劳动人事 + 2025 劳动争议司法解释（二）（法释〔2025〕12 号）
│   ├── ai-data-healthcare.md          #   AI 内容标识、医疗健康数据、AI+医疗卫生、涉 AI 司法意见与 SaMD
│   ├── engineering-bidding.md         #   工程勘察设计、招投标合同成立与 2024–2025“背靠背”条款规则
│   ├── corporate.md                   #   2023 修订《公司法》5 年实缴制与国务院令第 784 号过渡期
│   ├── ip.md                          #   知识产权保护与侵权救济
│   ├── litigation.md                  #   民事诉讼流程、证据与法定期间联动
│   ├── personal.md                    #   婚姻家事、遗产继承、房产交易与消费维权
│   ├── property.md                    #   物业管理（全国框架 L1 与地方标准 L3 严格区分）
│   ├── compliance-verification.md     #   Clean-Room MIT 合规与多租户安全红线
│   └── cc-review-2026-06-01.md        #   v2.0 精简内核架构审查依据
├── scripts/                           # 纯 Python 3.9+ 标准库确定性工具链
│   ├── legal_calc.py                  #   经济补偿(N/N+1/2N)、逾期利息与 4×LPR、法定期间计算
│   └── verify_docx_comments.py        #   .docx 原生批注正文零篡改与锚点闭合校验
└── tests/
    └── test_china_legal_v2.py         #   unittest 自动化回归与静态契约测试
```

## v2.0.0 核心特性

1. **全链路可审计闸门**：每次输出强制经 `grill` 事实与立场确认、L2/L3 公开源核验、行内溯源标签及末尾 5 项硬核 `Gate Stamp`，杜绝带病输出。
2. **2024–2026 新法与司法解释对齐**：整合 2025 劳动争议司法解释（二）、2025 四部门 AI 内容标识办法、2025 五部门“人工智能+医疗卫生”实施意见、2026 最高法涉 AI 纠纷意见、2024 最高法“背靠背”条款批复与 2025 修订《保障中小企业款项支付条例》、2023 修订《公司法》及国务院令第 784 号。
3. **确定性工具链强制闭环（零第三方依赖，兼容 Python 3.9+）**：
   - `scripts/legal_calc.py`：以 `Decimal` 精确核算 `N`/`N+1`/`2N`（含跨 2008 年分段与 3×社平+12 年双封顶）、逾期利息与 4×LPR 参照线、以及法定诉讼/仲裁期间（未确认触发日时 Fail-Closed 返回 `needs_confirmation`）。
   - `scripts/verify_docx_comments.py`：解析 OOXML 校验 `comments-only` 模式下正文及页眉页脚零静默篡改、无偷偷插入 `w:ins`/`w:del`、批注 ID 与范围锚点严格闭合；同时支持 `redlines` 修订模式校验。
4. **多租户与隐私隔离**：联网核验限定公开外部源，严禁越权查询宿主私库或泄露未脱敏业务信息。

## 运行确定性测试

```bash
python3 -B -m unittest discover -s skills/china-legal-optimized/tests -v
```

## 重要免责声明

本技能仅提供公开法律法规信息参考与自动化校验框架，**不构成执业律师的正式法律意见**。涉及刑事风险、人身安全、时效临界、重大商事交易或已涉诉/仲裁案件，请立即咨询执业律师。
