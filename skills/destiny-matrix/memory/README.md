# Destiny Matrix · 会话记忆系统

skill 内部的轻量记忆系统，与全局 `~/.claude/projects/.../memory/` 解耦。

## 结构

```
memory/
├── README.md                   # 本文件
├── MEMORY.md                   # 索引（每次启动 skill 时优先读）
├── project-evolution.md        # skill 本身的演进决策记忆（v1→v2→v3）
├── conventions.md              # v3 工作规范与禁忌
├── known-issues.md             # 已知问题清单与 workaround
└── analysis-sessions/          # 命主分析会话记录（按命主分文件）
    └── README.md               # 命主会话记录写法
```

## 两类记忆

| 类型 | 路径 | 服务对象 |
|:---|:---|:---|
| **Skill 维护记忆** | `project-evolution.md` / `conventions.md` / `known-issues.md` | 后续修改 skill 本身的会话 |
| **命主分析记忆** | `analysis-sessions/<命主代号>.md` | 重新分析同一命主时的连续性 |

## 使用规则

- **进入 skill 时**：先读 `MEMORY.md` 索引，再读相关条目
- **重要决策后**：更新 `project-evolution.md` 记录决策理由
- **踩坑后**：写入 `known-issues.md`，附 workaround
- **新增规范后**：写入 `conventions.md`
- **完成命主分析后**：在 `analysis-sessions/` 下按命主写一份会话记录

## 不在这里存

- 全局基础设施（OpenClaw、Obsidian 等）→ 全局 memory
- 用户身份信息 → 全局 memory
- 通用工作流（GitHub 仓库打磨等）→ 全局 memory
