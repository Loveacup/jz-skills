# goalgen 方法论与内置契约索引

`goalgen` 将多 agent 协作 goal 方法论（P1–P9 九条承重墙、capability-match、gate_mode 确认门、跨-CLI 驱动适配与拓扑模板）内嵌为自包含的数据契约：

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 7 步闭锁生成流程、紧凑一页纸输出与校验清单 |
| `data/cli-registry.json` | 15 字段 CLI 能力清单 + `cross_cli_drivers` + `execution_options` |
| `data/goal-schema.json` | 19 字段业务输出契约（14 必填项 + 8 可选业务字段 + `role_bindings` + `gate_modes`） |
| `data/pillars-checklist.json` | 5 维 × 5 = 25 自审检查点（安全红线为唯一硬阻断维度） |
| `data/gate-policy.json` | 6 类门确认模式策略（`human` / `auto` / `hybrid`）与不可逆门补偿控制 |
| `data/topology-templates/` | `星型.md` 与 `单CLI-STDD流水线.md` 角色槽位模板 |

> 证据态约定：`[C]` 已确认（official-doc / local-runtime-truth）/ `[I]` 设计推断。生成阶段只依据当前内置 `data/` 契约与目标运行环境的能力声明裁决，不得依赖已退役历史方案或自证放行。
