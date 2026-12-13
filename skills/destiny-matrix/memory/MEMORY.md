# Destiny Matrix · Skill 记忆索引

> 进入 skill 时优先读本文件，再按需读对应条目。

## 当前版本

**v3.0.0**（2026-05-11 完成，性格本位骨架）

## 核心理念（不可妥协）

**性格决定命运，玄学辅证，命运可塑。**

- 荣格八维是「主语」，八字/紫微/占星是「谓语与状语」
- 玄学不"决定"任何事，只"印证 / 映照 / 解释"性格
- 命运可塑（Jung 个体化进程，反对宿命论）

详见 [`../references/character-first-manifesto.md`](../references/character-first-manifesto.md)

## 索引

| 条目 | 何时读 |
|:---|:---|
| [project-evolution.md](project-evolution.md) | 维护 skill / 理解 v1→v2→v3 决策 |
| [conventions.md](conventions.md) | 写代码 / 写文档前 / 修 bug 前 |
| [known-issues.md](known-issues.md) | 遇到错误 / 边界场景 |
| [analysis-sessions/](analysis-sessions/) | 重新分析已分析过的命主 |

## 快速命令

```bash
# 一键三体系排盘
python3 scripts/cast_chart.py 1993-09-30 17:30 f 杭州

# 荣格性格签名
python3 scripts/jung_calc.py Se=2 Si=1 Ne=4 Ni=8 Te=7 Ti=3 Fe=2 Fi=5 --age=32

# 合盘
python3 scripts/synastry_calc.py --person-a-jung=a.json --person-b-jung=b.json ...

# 回归测试
python3 tests/run_regression.py
```

## 关键决策一句话回顾

- **D1**: 性格本位写入 frontmatter description（不藏起来）
- **D2**: 无测试数据时 Tier 1-3 全支持
- **D3**: 玄学解释力评级硬性要求每章必出现
- **D4**: 命书第一章固定性格画像（35-45% 篇幅）
- **D5**: 反宿命论显性 + 措辞落地
- **D6**: 玄学三维默认等分 15%
- **D7**: 终极课题必给具体可塑路径
- **D8**: 《果老星宗》"体用相参"重读：「体」= 性格本位

## 默认派别

- 八字：早子时（`--zi-hour-rule=early`）
- 紫微：三合派（iztro-py 默认）
- 占星：Placidus（高纬度 >60° 自动 fallback Whole Sign）+ True Node
