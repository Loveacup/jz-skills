---
name: 已知问题与 workaround
description: v3 已知尾巴清单，遇到错误时优先查本文件
type: reference
---

# 已知问题与 Workaround

## v3.0 遗留尾巴（待 v3.1）

### 1. geonamescache 缺县级城市
**现象**：湘乡 / 余姚 / 淮安 / 绍兴 / Seattle / San Francisco 解析失败
**Workaround**：CLI 用 `--lat= --lon= --tz=` 显式指定
**长期解决**：v3.1 接入 OpenStreetMap Nominatim 或扩充内置 fallback DB

### 2. Chiron 凯龙星报错 `seas_18.se1 not found`
**现象**：occasional Chiron 字段错误，其他行星不受影响
**根因**：swisseph asteroid 星历表文件缺失
**Workaround**：忽略 Chiron 一项，或下载 swisseph asteroid 文件
**长期解决**：v3.1 在 calc_planet 失败时回退到 Moshier flag

### 3. 毛泽东命宫地支算法争议
**现象**：回归测试中 actual=申，公开命例流传=卯
**根因**：民间流传的毛泽东出生时辰（卯时？申时？）本就有争议，不是排盘算法 bug
**Workaround**：baseline 已 nullable 标注
**长期解决**：除非有官方档案，否则永远存疑

### 4. 飞星派紫微校验未做
**现状**：v3 默认三合派（iztro-py），输出明示"如需飞星派四化分析，请另调用飞星派工具校验"
**长期解决**：v3.1 接入 `lzm0x219/ziwei` 作为飞星派校验层

## 工程层兼容性

### macOS 系统 Python 3.9 vs PEP 604 类型注解
**踩坑**：astro_calc.py 用 `dict | None`，macOS `/usr/bin/python3` (3.9) 不支持，函数定义时即编译失败
**解决**：文件顶部加 `from __future__ import annotations`（已加 v3.1.1）
**预防**：所有脚本顶部都应加这一行作为预防

### cast_chart.py subprocess 调用问题
**现象**：cast_chart.py 用 `subprocess.run(['python3', ...])` 在 macOS 命中 3.9
**Workaround**：astro_calc.py 已加 `from __future__ import annotations` 解决
**更稳的方案**：改 cast_chart.py 用 `sys.executable` 替代 `'python3'`（v3.1 计划）

## 库行为陷阱

### lunar_python 子时换日默认是"夜子时归当日"
**踩坑**：v2 注释写错了（说是早子时），v3 实测确认是夜子时归当日（即 23:xx 出生归当日，而非传统的归次日）
**当前**：v3 `--zi-hour-rule` 参数化，`early` 为默认推荐值（与传统八字主流一致），`late` 调用 lunar_python 原生行为
**注意**：lunar_python 的 "default" 与传统"早子时主流"是反的

### iztro-py 不是 iztro.js 的官方移植
**踩坑**：iztro-py 由社区维护，飞星四化 / 小限 算法有细节偏差
**Workaround**：v3 输出明示派别"三合派（iztro-py 默认）"
**严格场景**：用 PyMiniRacer 跑原版 JS（v3.1 候选）

### Placidus 高纬度爆炸
**踩坑**：北欧 / 阿拉斯加 / 南极出生（|lat| > 60°）Placidus 制会算出畸形宫位
**解决**：v3 自动 fallback Whole Sign，输出标注"高纬度自动 fallback"

## 数据层注意

### geonamescache 时区与 DST
**现象**：geonamescache 返回的 tz_name 是 IANA 格式（如 `America/New_York`），需要用 `zoneinfo` 转 UTC offset 才能含 DST
**已在 _common.py 处理**：`get_utc_offset_at()` 用 zoneinfo 计算指定时刻的 UTC 偏移

### lunar_python 假设北京时间
**现象**：海外华人出生（如 1985 年纽约）若直接传入本地时间，lunar_python 会按北京时间排盘
**已在 cast_chart.py 处理**：先真太阳时校正再传入

## Agent 并行注意

### TaskCreate 失败 + Agent 启动成功的陷阱
**v3 踩坑**：一个 message 里 TaskCreate × N + Agent × N，TaskCreate 全失败但 Agent 全启动了。我没意识到 Agent 已在跑，重发了一次 → 12 个 agent 在跑（应 7 个），多个 agent 同时改 SKILL.md / jung_calc.py
**所幸**：结果一致没冲突
**预防**：单条消息 TaskCreate × N + Agent × N 时，若 TaskCreate 全失败，必须立即停手核实 Agent 是否启动了

### Agent 卡 stall（无进展 600s 被 watchdog 杀）
**v3 踩坑**：Agent H 第一次 600s 没进展被杀
**预防**：大文件重写任务给 agent 时，明确指令"直接 Write 一次性输出，不要分多次 Edit"
**Watchdog 阈值**：600 秒无 stream 输出
