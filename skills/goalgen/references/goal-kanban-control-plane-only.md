# Goal + Kanban control-plane-only startup

Use this when a user asks to start a long-running project with Goal/Kanban/STDD, but explicitly chooses to build the tracking/control plane before implementation.

## Procedure

1. Generate a human-facing compact GOAL that states `control-plane-only` and lists explicit unblock conditions.
2. Create or switch to the project Kanban board.
3. Create cards for control, spec freeze, build, POC lanes, review, and closeout.
4. Keep implementation cards inert until the user explicitly says to unblock/start implementation.
5. Immediately verify board state after creation:

```bash
hermes kanban --board <board> list
ps aux | grep -E 'work kanban task (<ids>)' | grep -v grep || true
```

6. If any control-plane-only card is `ready` or `running`, stop it before reporting success:

```bash
hermes kanban --board <board> reclaim <task_id> --reason 'control-plane-only; prevent auto execution before explicit unblock'
hermes kanban --board <board> block <task_id> 'control-plane-only: wait for explicit user unblock before execution'
```

7. Write the board slug, card IDs, current states, and unblock conditions into the project planning doc.

## Why

Kanban dispatchers can claim newly-created runnable cards quickly. In some setups, a requested blocked initial state may not be enough to keep a card inert. For control-plane-only starts, verifying and blocking is part of the goal-generation workflow, not cleanup after the fact.
