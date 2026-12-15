---
name: dual-link-pm
description: "Lightweight multi-entity project management built on dual-linked Markdown, native Obsidian Bases (.base) views, and a zero-dependency Python 3.9+ validator (v1.0.1 MIT, bilingual en/zh enums and scaffolds). Enforces Single Source of Truth (INV-01), orthogonal Delivery × Acceptance × Payment state tracking (INV-02), an 18-field YAML frontmatter contract with null-for-unknown anti-fabrication, non-reusable weekly decision/action IDs, 28-day staleness detection, and three quantitative Phase-2 gates (PM-GATE-01/02/03) before adopting Plane, Vikunja, or Leantime. Triggers: dual-link PM, Obsidian Bases project tracking, project ledger, multi-entity portfolio board, delivery acceptance payment tracking, action item ledger, 双链项目管理, 项目台账, 交付验收回款."
version: "1.0.1"
license: MIT
platforms: [linux, macos, windows]
tags: [project-management, obsidian, obsidian-bases, markdown, knowledge-graph, workflow]
---

# Dual-Link Project Management (`dual-link-pm` v1.0.1)

Lightweight, git-friendly, multi-entity project portfolio management powered by **structured dual-linked Markdown + native Obsidian Bases (`.base`) + a single-writer AI assistant + deterministic stdlib validation**.

## 1. When to Use & When Not to Use

- **Use this skill when**:
  - Managing 1 to ~15 active projects per organizational entity with a lean team (`< 5` simultaneous self-service editors per entity).
  - You need executive portfolio rollups across multiple entities without duplicating status into spreadsheets or dual trackers.
  - Projects involve commercial milestones where technical delivery, formal acceptance, and financial collection progress independently.
  - Collaborators query updates via IM chats while managers inspect live multi-dimensional tables in Obsidian desktop.
- **Do not use this skill as the sole tracker when**:
  - Any Phase-2 hard gate in Section 6 (`PM-GATE-01/02/03`) is objectively met—graduate execution tracking to Plane, Vikunja, or Leantime while keeping strategic docs and playbooks in Markdown.
  - You require automated ERP billing, real-time multi-user concurrent row locking, or external client portal logins.

## 2. Core Architectural Invariants

1. **`INV-01` — Single Source of Truth (SSOT)**:
   - Every formal project lives in exactly one canonical project page (`<entity>/10_projects/<PREFIX>-PRJ-<NNN>_<ShortTitle>.md`).
   - Entity boards (scaffolded from [templates/00_Entity_Project_Board.base](templates/00_Entity_Project_Board.base)) and the cross-entity portfolio view ([templates/00_Portfolio_Overview.base](templates/00_Portfolio_Overview.base)) are pure read projections over those Markdown files—never maintain a second manual status tracker.
2. **`INV-02` — Orthogonal Delivery × Acceptance × Payment Decoupling**:
   - **Never equate "shipped/delivered" with "accepted", and never equate "accepted" with "paid/settled".**
   - Track all three axes independently (`delivery_status`, `acceptance_status`, `payment_status`) plus verified `collection_pct`.
3. **28-Day Staleness Auto-Alert**:
   - Any non-terminal project (`status` not in `done` / `archived`) with `(today - last_active).days >= 28` is flagged as stale.
4. **Non-Reusable Action & Decision IDs**:
   - Record decisions as `<PREFIX>-<YY>W<WW>-D<NN>` and action items as `<PREFIX>-<YY>W<WW>-A<NN>` (`WW` from `01` to `53`, `NN >= 01`). The prefix-less form `<YY>W<WW>-[AD]<NN>` (e.g. `26W50-A01`) is also accepted. Closed or cancelled IDs are never reused. Prefix-less IDs are unique across the whole vault; the prefixed and prefix-less spellings count as different IDs.
   - Ledgers are files with `type: action_ledger`, or named with `ledger` / `action` / `行动项` / `追踪台账` / `行动台账` / `决策台账`; `type: project`, `project_index`, `governance`, or `note` is never treated as a ledger. Placeholders such as `26Wnn-Axx` are ignored.

Detailed governance rules live in [references/methodology.md](references/methodology.md).

## 3. 18-Field Frontmatter Contract & Anti-Fabrication

Every `type: project` Markdown page MUST include all **18 fields** (exact names and enums enforced by [scripts/validate_pm_vault.py](scripts/validate_pm_vault.py)):

| Group | Fields & Allowed Values |
| :--- | :--- |
| **Identity (5)** | `entity` (lowercase slug), `domain: "projects"`, `type: "project"`, `project_id` (globally unique, e.g. `ALP-PRJ-001`), `title` |
| **Lifecycle (3)** | `business_line`, `status` (`active` \| `blocked` \| `paused` \| `done` \| `archived`), `owner` |
| **INV-02 Orthogonal States (4)** | `delivery_status` (`not_started` \| `in_delivery` \| `delivered` \| `rework_required`), `acceptance_status` (`unaccepted` \| `preliminary` \| `pending_final` \| `accepted`), `payment_status` (`unbilled` \| `partial` \| `pending_final_payment` \| `settled`), `collection_pct` (`0`–`100` number or `null`) |
| **Execution & Risk (4)** | `next_milestone`, `due_date` (`YYYY-MM-DD` or `null`), `last_active` (`YYYY-MM-DD`), `blockers` (list of strings, or `[]`) |
| **Metadata (2)** | `version` (int or string, e.g. `1` or `v1`), `updated` (`YYYY-MM-DD`) |

**Bilingual orthogonal states (v1.0.1)**: each state field also accepts a Chinese enum. Delivery `未启动` \| `交付中` \| `已交付` \| `待整改`; acceptance `未验收` \| `初验` \| `待终验` \| `已终验`; payment `未开票` \| `部分回款` \| `待尾款` \| `已结清`. The three fields on one page must all be English or all Chinese. `validate --locale auto` (default) allows each page its own language; `--locale en` / `--locale zh` force the whole vault to one language.

**Empty frontmatter**: an empty header (`---` followed by `---`, or only blanks/comments) on an ordinary note is treated as `{}`. Any file whose name contains `-PRJ-` (case-insensitive) with a missing or empty header, empty or non-mapping `.base` files, and any non-empty malformed YAML still fail.

**Anti-fabrication rule**: When `collection_pct` or `due_date` is unverified, write `null`—never invent percentages or target dates. When `owner` is unassigned, use an explicit pending marker such as `"[TBD]"` rather than fabricating a person.

## 4. Single-Writer AI Assistant & Dual-Surface Delivery

- **Single-writer discipline**: One designated assistant per entity updates frontmatter, project logs, and the action ledger sequentially, bumping `version` and `updated` on every substantive change to prevent conflicting edits.
- **IM / chat surface (lightweight on-demand brief)**: When stakeholders ask for progress, blockers, or collection risks in IM chats, render a self-contained single-page HTML summary from the latest Markdown files on demand—collaborators need neither Obsidian nor direct vault filesystem access.
- **Desktop management surface (native Obsidian Bases)**: Open the portfolio root directory (such as [examples/starter-vault/00_Portfolio_Overview.base](examples/starter-vault/00_Portfolio_Overview.base)) as a dedicated Obsidian vault and browse the portfolio overview and per-entity board views directly. See [references/obsidian-bases-guide.md](references/obsidian-bases-guide.md).

## 5. Deterministic Toolchain (`scripts/validate_pm_vault.py`)

Pure Python 3.9+ standard library (zero third-party packages, fail-closed on malformed YAML, invalid calendar dates, unknown `.base` properties, symlink escapes, or broken wikilinks):

```sh
# 1. Validate the bundled starter vault (18 fields, .base views, action IDs, wikilinks, staleness)
python3 scripts/validate_pm_vault.py validate examples/starter-vault --today 2026-12-14 --check-links --json

# 2. Enforce CI failure whenever any non-terminal project is stale (>= 28 days)
python3 scripts/validate_pm_vault.py validate examples/starter-vault --today 2026-12-14 --check-links --fail-on-stale

# 3. Preview scaffolding a new organizational entity without writing files
python3 scripts/validate_pm_vault.py init-entity /path/to/vault --entity gamma --prefix GAM --display-name "Gamma Labs" --dry-run --json

# 4. Scaffold a new entity (never overwrites existing files)
python3 scripts/validate_pm_vault.py init-entity /path/to/vault --entity gamma --prefix GAM --display-name "Gamma Labs" --json

# 5. Validate a Chinese vault, forcing Chinese state enums everywhere
python3 scripts/validate_pm_vault.py validate /path/to/vault --locale zh --today 2026-12-14 --json

# 6. Scaffold a Chinese entity (index, ledger, project page skeleton, .base board) under 10_项目/
python3 scripts/validate_pm_vault.py init-entity /path/to/vault --entity alpha --prefix ALPHA --display-name "XX企业" --lang zh --json
```

`init-entity` options: `--lang en|zh` (default `en`, identical to v1.0.0 output) and `--projects-dir <name>` (default `10_projects` for `en`, `10_项目` for `zh`). `--projects-dir` must be one directory name: empty values, any whitespace (including U+3000), `/`, `\`, `..`, control or invisible characters, Unicode slash look-alikes (e.g. U+2215, U+FF0F, U+29F8), names that change under NFKC normalization (e.g. `‥`, `．．`), a leading `.`, and Windows reserved names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`, any case, with or without extension) are rejected with exit code `2`.

## 6. Phase-2 Hard Gates for Heavy Open-Source PM (`PM-GATE-01/02/03`)

Only evaluate migrating execution tracking to **Plane**, **Vikunja**, or **Leantime** when at least one quantitative gate is objectively confirmed by real counts:

| Gate ID | Dimension | Quantitative Hard Threshold |
| :--- | :--- | :--- |
| **`PM-GATE-01`** | Self-service editors per entity | `>= 5` active collaborators in the same entity editing project tables concurrently |
| **`PM-GATE-02`** | Active portfolio velocity | `>= 15–20` concurrent active projects in one entity **and** `>= 30` weekly status changes |
| **`PM-GATE-03`** | Permissions or scheduling complexity | Mandatory row/role-level access isolation (e.g. external vendor portals) or multi-level critical-path Gantt scheduling |

Even after crossing a Phase-2 gate, preserve `INV-01`: treat the external PM tool as an execution projection adapter while strategic context, decisions, and retrospectives stay in Markdown.

## 7. High-Ambiguity Decision Anchors (Zero External Dependencies)

- A decision-anchor card is a fixed question tree for one high-ambiguity trade-off: it states when it triggers, which deterministic script must run first, the decision questions to answer with evidence, and the redlines and stop conditions that cannot be crossed.
- Routine deterministic work (frontmatter updates, ledger entries, board queries, validation, scaffolding) skips anchor cards: zero extra latency or context.
- Only when a trigger below matches: run the L0 deterministic script first, then load exactly 1 matching `decision-anchors/*.md` and answer its question tree item by item; its section 4 redlines and stop conditions are binding.
- Each card carries locked redlines (`immutable_redline: true`). Later iterations may only reorder or reword the questions in sections 1–3; they must never rewrite, weaken, or remove a locked redline. Everything runs on plain Markdown and the local Python validator, with zero external services or framework dependencies.

| High-ambiguity trigger | L0 script | Anchor card |
| :--- | :--- | :--- |
| Cross-department priority conflict, scope creep, or a high-risk item that is 待物证核验 (awaiting objective evidence) or has no precedent | `scripts/validate_pm_vault.py` | [decision-anchors/cross-dept-tradeoff-and-escalation.md](decision-anchors/cross-dept-tradeoff-and-escalation.md) |

## 8. Skill Directory Map

- [references/methodology.md](references/methodology.md) — Full governance specification, 18-field schema, ID rules, staleness alert, and Phase-2 gates
- [references/obsidian-bases-guide.md](references/obsidian-bases-guide.md) — Native `.base` syntax (`filters`, `formulas`, `properties`, `views`, `groupBy`) and entity scaling
- [templates/00_Portfolio_Overview.base](templates/00_Portfolio_Overview.base) · [templates/00_Entity_Project_Board.base](templates/00_Entity_Project_Board.base) · [templates/project-page.md](templates/project-page.md) · [templates/action-items-ledger.md](templates/action-items-ledger.md)
- [examples/starter-vault/00_Portfolio_Overview.base](examples/starter-vault/00_Portfolio_Overview.base) — Ready-to-open two-entity (`alpha` / `beta`) fictional Obsidian vault
- [decision-anchors/cross-dept-tradeoff-and-escalation.md](decision-anchors/cross-dept-tradeoff-and-escalation.md) — High-ambiguity decision-anchor card (see Section 7)
- [scripts/validate_pm_vault.py](scripts/validate_pm_vault.py) — Deterministic stdlib validator and `init-entity` scaffolder
- [tests/test_dual_link_pm.py](tests/test_dual_link_pm.py) — Automated unit, boundary, security, and compliance test suite
