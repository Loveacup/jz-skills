# Destiny Matrix · 版本演进

---

## v3.0.0 — 2026-05-11

**哲学骨架翻转**：从「四维平权 · 交叉验证」 → 「**性格本位 · 玄学辅证 · 命运可塑**」

v2 把荣格八维与八字/紫微/占星视为四维平权，横向投票得出共振结论。v3 翻转为纵向递进：**荣格八维是「主语」，玄学三维是「谓语与状语」**。玄学不"决定"任何事，只"印证 / 映照 / 解释"性格的展开；性格可发展（Jung 个体化进程），所以命运可塑。

### 三大主线改动

#### ① 哲学骨架层（核心理念落地）

| 维度 | v2 实现 | v3 实现 |
|:---|:---|:---|
| 定位 | 四维平权 · 共振投票 | 性格本位 · 玄学辅证 |
| Phase 2 | 四维并行独立分析 | Phase 2.0 性格画像（必先） → 2.1/2.2/2.3 玄学三维围绕性格签名 |
| Phase 3 | "一致性评级" = 信心度 | "玄学三维印证性格签名" = 文化坐标清晰度 |
| 命运密码公式 | 四维证据共振 | **性格底色 × 玄学时机** |
| 终极课题 | 含糊综合 | 必出自荣格劣势/阴影整合 |
| 输出章节 | 散乱并列 | **8 章固定结构**（性格 35-45% + 玄学三维各 15%）|

新增哲学文档：
- `references/character-first-manifesto.md` — Heraclitus + Jung + 萨特 + 神经可塑性 + 《了凡四训》
- `references/character-inference-workflow.md` — Tier 1（必测）/ Tier 2（访谈反推 10 题）/ Tier 3（玄学反推规则表）

《果老星宗》"体用相参"被重新解读：「**体**」= 性格本质（荣格），「**用**」= 玄学时机注解。

#### ② 计算引擎层（脚本工具链工程化平权）

| 维度 | v2 | v3 |
|:---|:---|:---|
| 荣格八维 | ❌ 无脚本 | ✅ `jung_calc.py`（性格签名 + Beebe 8 原型 + Grip 五档评估 + 16 类型 SIGNATURES）|
| 公共工具 | ❌ 无 | ✅ `_common.py`（geonamescache + timezonefinder + DST + 真太阳时校正）|
| 八字 | 12 组调候（仅甲木）| **120 组调候**（10 日主全覆盖）+ **17 神煞**（按四柱分列）+ 早/夜子时参数 + 跨节气警告 |
| 紫微 | 默认派别隐式 | 派别明示（三合派）+ 闰月双盘（中分法 / 正玄山人法）+ 性格映射提示 |
| 占星 | P0 bug + 仅基础配点 | 修 bug + 高纬度 Whole Sign fallback + Lilith/福点/Vertex/True Node 全配点 + kerykeion SVG 圆盘 |
| 合盘 | ❌ 无 | ✅ `synastry_calc.py`（性格层主语 + 玄学三层辅证 + 16×16 配对矩阵）|
| 城市覆盖 | 70 硬编码 | geonamescache 25000+ 城市 + 模糊匹配 + zoneinfo DST-aware |

#### ③ 文档体系层

| 文件 | v2 | v3 | 增量 |
|:---|---:|---:|:---|
| `cognitive-functions.md` | 123 行 | **1100+ 行** | 9 倍扩展（8 功能子模式 + Beebe 临床 + Grip 16 类型 + 个体化进程 + 阿尼玛/阿尼姆斯）|
| `jung-classical-texts.md` | — | **~600 行** | Jung CW 6/9i/9ii/14/16 + Beebe + von Franz + Quenk + Thomson + Hartzler |
| `jung-relationship-dynamics.md` | — | **~1100 行** | 8 桥接对 + 16×16 矩阵 + 阿尼玛 4 阶段 + Beebe Child + Inferior 投射 |
| `cross-analysis-patterns.md` | 212 行 | **~600 行** | 三精细映射表（十神↔功能 / 紫微 14 主星↔Beebe / 行星↔功能）+ 玄学解释力评级 |
| `shensha-table.md` | — | **~360 行** | 17 神煞详解 + 性格映射 + 女命解读硬性规则 |
| `output-template.md` | 652 行 | **1050 行** | 8 章结构 + 3 SVG 资产（雷达图/Beebe 环/Grip 仪表盘）+ 64 主导功能隐喻 |

#### ④ 防幻觉机制（v3 新增）

借鉴 `weizeW/mingli-skills` 的 Phase-Gating + Adversarial Evaluator：

- **6 道 Phase Gate**：Phase 1→1.5→2.0→2.x→3→5 每层禁止跳过
- **4 判官独立审查**（八字/紫微/占星/荣格）：仅看原始 JSON 重新推论一次，分歧 > 1 必须披露
- **禁词清单**：`克夫/真命天子/这辈子注定/改命` 等 7 条禁止表述
- **质量自检 10 项**：性格章占比、玄学解释力评级、命运密码公式、可塑路径、判官分歧披露、未承诺具体年份事件等

#### ⑤ 评估与质量保障

- `tests/regression_baseline.json` 17 用例（12 名人 + 5 边界）
- `tests/run_regression.py` graceful 运行器
- `tests/README.md` 用法 + 失败处理指引
- **回归测试 16/17 PASS**（毛泽东命宫 WARN，公开命例本身有争议）

---

### 文件结构变化

```
新增（13 个）：
├── V3_PLAN.md                              # 施工蓝图
├── references/
│   ├── character-first-manifesto.md        # ★ 哲学宣言
│   ├── character-inference-workflow.md     # ★ Tier 1-3 性格采集
│   ├── jung-classical-texts.md             # ★ 荣格典籍
│   ├── jung-relationship-dynamics.md       # ★ 关系动力学
│   └── shensha-table.md                    # 八字神煞
├── scripts/
│   ├── _common.py                          # 公共工具
│   ├── jung_calc.py                        # ★ 荣格计算引擎
│   └── synastry_calc.py                    # 合盘脚本
├── tests/
│   ├── regression_baseline.json            # 17 用例
│   ├── run_regression.py
│   └── README.md
└── memory/                                 # skill 内部记忆系统

重写：
├── SKILL.md                                # v3 性格本位骨架
├── references/
│   ├── cognitive-functions.md              # 123 → 1100+ 行
│   ├── cross-analysis-patterns.md          # 212 → 600+ 行
│   └── output-template.md                  # 652 → 1050 行
└── scripts/
    ├── bazi_calc.py                        # 调候补全 + 神煞 + 子时规则
    ├── astro_calc.py                       # P0 bug 修复 + 扩展配点 + SVG
    ├── ziwei_calc.py                       # 派别明示 + 闰月双盘
    └── cast_chart.py                       # geonamescache + DST + 真太阳时

不变：
├── references/astrology-framework.md
├── references/bazi-framework.md
├── references/classical-texts.md
├── references/liunian-analysis.md
├── references/relationship-analysis.md
├── references/special-patterns.md
├── references/ziwei-framework.md
└── _archive/v1/
```

注：v2 没有专门归档（直接演进到 v3）；v1 完整备份保留在 `_archive/v1/`。

---

### 依赖变化

```bash
# v3 新增
pip install geonamescache timezonefinder kerykeion --break-system-packages

# v2 保留
pip install lunar_python iztro-py pyswisseph sxtwl --break-system-packages
```

---

### 工程指标对比

| 指标 | v2 | v3 |
|:---|---:|---:|
| 计算脚本数 | 4 | **7** |
| references 文档数 | 10 | **15** |
| 总代码行 | ~3800 | **~9500+** |
| 荣格框架行数 | 123 | **1100+** |
| 调候用神组数 | 12 | **120** |
| 神煞数 | 0 | **17** |
| Phase Gate | 0 | **6** |
| 回归测试覆盖 | 0 | **17 用例 / 94% PASS** |

---

### v3 已知尾巴（待 v3.1 处理）

- 毛泽东命宫地支 WARN（公开命例本身争议，需人工核定真实出生时辰）
- geonamescache 缺县级城市（湘乡/余姚/淮安/绍兴/Seattle/SF），目前用显式 lat/lon 绕过
- Chiron 凯龙星报错 `seas_18.se1 not found`（swisseph asteroid 星历表缺失）
- 飞星派紫微校验未做（v3 默认三合派）

---

### 致谢与参考

新增致谢：
- [g-battaglia/kerykeion](https://github.com/g-battaglia/kerykeion) — 占星 SVG 圆盘
- [weizeW/mingli-skills](https://github.com/weizeW/mingli-skills) — Phase-Gating + Adversarial Evaluator 范式
- [smogievogie/ziwei_iztro-mcpserver](https://github.com/smogievogie/ziwei_iztro-mcpserver) — 真太阳时算法
- [DestinyLinker/MingLi-Bench](https://github.com/DestinyLinker/MingLi-Bench) — 命例回归测试启发

---

## v2.0.0 — 2026-05-02

**核心定位升级**：从「自助算命工具」 → 「分析师的命书生成框架」

v1 假设对话方为命主本人；v2 改为「分析师代他人分析」场景：使用者掌握命主完整信息（含已知历史事件），最终输出为给命主本人阅读的成品命书。

---

### 三大主线改动

#### ① 计算引擎层

| 维度 | v1 实现 | v2 实现 | 主要增益 |
|:---|:---|:---|:---|
| 八字 | sxtwl + 自写起运 | `lunar_python` (主) + sxtwl (校验) | 起运精度从「整数岁」到「年-月-日」；内置纳音/藏干/十神/空亡/大运/流年 |
| 紫微 | 自写安星诀 (260 行) | `iztro-py` | 完整十四主星 + 杂耀 + 亮度（庙旺得利平不陷）+ 长生/博士/将前/岁前十二神 + `horoscope()` 一键拿大限/流年/流月/流日/流时 |
| 占星 | 无脚本（手算） | `pyswisseph` (新建 `astro_calc.py`) | 上升 + 10 大行星 + 12 宫 + 相位（瑞士星历，业界标准）|
| 调度 | 各脚本分别调用 | `cast_chart.py` 统一调度 | 一次输出三体系 JSON |

#### ② 方法论层

- **新增 `references/classical-texts.md`**：九大命理典籍按 destiny-matrix 框架重组
  - 《滴天髓》《子平真诠》《渊海子平》《穷通宝鉴》《三命通会》《神峰通考》《果老星宗》《千里命稿》《协纪辨方书》
  - 每条命理论断要求标注典籍出处，提升专业性与可追溯性
- **《果老星宗》"星命合参"** 写入概述：占星×四柱在传统命理中的理论根据，非现代拼接
- **Phase 1.5 时辰反查校准**：用分析师已知的命主历史事件反推时辰准确度
  - 应期吻合 → 排盘可信，进入完整分析
  - 不吻合 → 提示时辰修正方向（早/晚一时辰、夜子时归属、真太阳时校正）

#### ③ 输出层

- **「融合体专业叙事」取代信息堆叠**——技术内容直接化作叙事的肌理，无折叠分层
- **新增 `references/output-template.md`**：
  - HTML 骨架（CSS 模板，黑红灰审美）
  - 术语词典 60+ 条（6 个域：性格 / 感情 / 事业 / 财运 / 健康 / 流年）
  - 措辞柔化对照表 35+ 条
- **5 个写作技法**编码进模板：
  1. 术语带电出场（专业术语第一次出现时即时携带解释）
  2. 数据嵌入叙事（年龄/度数/权重作为句子骨头）
  3. 典籍作为重音（古文引用是高潮锤音，非脚注）
  4. 判断—解释—行动暗示三段式
  5. 古典化收束（章节末"四字短语+一句注解"）

---

### 文件结构变化

```
新增：
├── CHANGELOG.md
├── _archive/v1/                    # v1 完整备份
├── references/
│   ├── classical-texts.md          # 九大典籍
│   └── output-template.md          # HTML 骨架 + 术语词典 + 柔化表
└── scripts/
    ├── astro_calc.py               # pyswisseph 占星
    └── cast_chart.py               # 统一调度

重写：
├── SKILL.md                         # 重构为分析师模式
├── references/
│   ├── astrology-framework.md      # 重写（接入 pyswisseph）
│   ├── bazi-framework.md           # 更新（lunar_python 调用）
│   ├── cross-analysis-patterns.md  # 加入《果老星宗》星命合参段
│   └── ziwei-framework.md          # 更新（iztro-py 调用）
└── scripts/
    ├── bazi_calc.py                # 重写（lunar_python 主）
    └── ziwei_calc.py               # 重写（iztro-py）

不变：
├── references/cognitive-functions.md
├── references/liunian-analysis.md
├── references/relationship-analysis.md
└── references/special-patterns.md
```

---

### 不再支持的功能

| 项目 | 移除原因 |
|:---|:---|
| 交互式信息收集（9 步问答） | 分析师模式下，分析师掌握信息，无需 Claude 一步步问 |
| 历史事件校准（用户层版） | 朋友只看一次成品；已反向用为时辰校准 |
| 双版本输出（友好+专业） | 已被融合体叙事替代 |
| 折叠技术档案 | 已被融合体叙事替代 |

---

### 依赖变化

```bash
# v2 新增依赖
pip install lunar_python iztro-py pyswisseph --break-system-packages

# v1 依赖（保留作交叉校验）
pip install sxtwl --break-system-packages
```

---

## v1.x — 2025

初始版本。核心架构（四维交叉、感情专题、双轨时间线、调候用神）成熟于此版本。完整文件保存于 `_archive/v1/`。

主要参考与致谢：
- [SylarLong/iztro](https://github.com/SylarLong/iztro) — 紫微安星权威实现
- [6tail/lunar-python](https://github.com/6tail/lunar-python) — 八字标准库
- [jinchenma94/bazi-skill](https://github.com/jinchenma94/bazi-skill) — 九大典籍论命方法论
