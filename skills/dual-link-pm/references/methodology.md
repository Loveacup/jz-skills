---
title: Dual-Link Project Management Methodology
version: "1.0.1"
license: MIT
last_reviewed: 2026-12-14
---

# Dual-Link Project Management Methodology

This reference defines the normative governance rules behind `dual-link-pm`: a lightweight, zero-server, multi-entity project portfolio framework built on structured dual-linked Markdown, native Obsidian Bases (`.base`), and single-writer AI assistant discipline.

---

## 1. Single Source of Truth (`INV-01`)

1. **One canonical record per project**: Each active or historical project is stored as a single Markdown file under `<entity>/10_projects/<PREFIX>-PRJ-<NNN>_<ShortTitle>.md`.
2. **Views are read-only projections**: Cross-entity tables (`00_Portfolio_Overview.base`) and per-entity boards (`00_<Entity>_Board.base`) dynamically query YAML frontmatter via Obsidian Bases. Never maintain a parallel spreadsheet or duplicate status tracker that drifts from the canonical project page.
3. **Vault boundary hygiene**: Keep organizational project vaults strictly separated from personal note vaults so portfolio dashboards only aggregate governed entity records.

---

## 2. Orthogonal State Decoupling (`INV-02`)

In service, software, hardware, and engineering delivery, collapsing progress into a single "percent complete" or generic status hides commercial and operational risk. `dual-link-pm` enforces **three independent state axes** plus an explicit verified collection ratio:

| Axis | Frontmatter Key | Allowed Enum Values | Meaning |
| :--- | :--- | :--- | :--- |
| **Delivery** | `delivery_status` | `not_started`, `in_delivery`, `delivered`, `rework_required` | Actual technical / operational delivery state |
| **Acceptance** | `acceptance_status` | `unaccepted`, `preliminary`, `pending_final`, `accepted` | Formal stakeholder / client sign-off milestone |
| **Payment** | `payment_status` | `unbilled`, `partial`, `pending_final_payment`, `settled` | Invoicing and financial cash collection state |
| **Collection %** | `collection_pct` | `0`–`100` (int/float) or `null` | Verified cash collected percentage (`null` when unverified) |

**Chinese enums (v1.0.1)**: the same axes accept Chinese values, mapped one-to-one in the order above:

| Axis | Chinese values |
| :--- | :--- |
| `delivery_status` | `未启动`, `交付中`, `已交付`, `待整改` |
| `acceptance_status` | `未验收`, `初验`, `待终验`, `已终验` |
| `payment_status` | `未开票`, `部分回款`, `待尾款`, `已结清` |

Language rules:
- The three state fields on one project page must all use English or all use Chinese, under every locale.
- `validate --locale auto` (default) lets different pages use different languages; `--locale en` or `--locale zh` rejects any page in the other language.

**Hard rules**:
- Marking `delivery_status: delivered` **never** implies `acceptance_status: accepted`.
- Marking `acceptance_status: accepted` **never** implies `payment_status: settled`.
- A project that is technically delivered (`delivered`), awaiting final sign-off (`pending_final`), and only partially paid (`partial`, `collection_pct: 30`) MUST remain `status: active` (or `blocked` if stalled), never prematurely closed as `done`.

---

## 3. Complete 18-Field Frontmatter Superset

Every `type: project` Markdown page MUST define all 18 frontmatter keys below. Field names, data types, and enum strings are 100% synchronized across [../templates/project-page.md](../templates/project-page.md), `.base` formulas, and [../scripts/validate_pm_vault.py](../scripts/validate_pm_vault.py).

| # | Field | Type / Allowed Values | Nullable | Rules & Anti-Fabrication Contract |
|---:|---|---|---:|---|
| 1 | `entity` | `string` (`^[a-z][a-z0-9_-]{1,31}$`) | No | Lowercase organizational entity slug (e.g. `alpha`, `beta`). Primary `.base` grouping key. |
| 2 | `domain` | `string` (fixed `"projects"`) | No | Domain namespace discriminator for multi-domain vaults. |
| 3 | `type` | `string` (fixed `"project"`) | No | Primary `.base` global filter key (`type == "project"`). |
| 4 | `project_id` | `string` (globally unique) | No | Immutable ID across the entire vault (recommended `<PREFIX>-PRJ-<NNN>`, e.g. `ALP-PRJ-001`). |
| 5 | `title` | `string` (non-empty) | No | Human-readable project name. |
| 6 | `business_line` | `string` (non-empty) | No | Product line, division, or value stream. |
| 7 | `status` | `active` \| `blocked` \| `paused` \| `done` \| `archived` | No | Portfolio lifecycle state. |
| 8 | `owner` | `string` (non-empty) | No | Accountable role or owner handle. Use `"[TBD]"` if unconfirmed—never fabricate a name. |
| 9 | `delivery_status` | `not_started` \| `in_delivery` \| `delivered` \| `rework_required` | No | `INV-02` Axis 1: delivery execution progress. |
| 10 | `acceptance_status` | `unaccepted` \| `preliminary` \| `pending_final` \| `accepted` | No | `INV-02` Axis 2: formal acceptance sign-off state. |
| 11 | `payment_status` | `unbilled` \| `partial` \| `pending_final_payment` \| `settled` | No | `INV-02` Axis 3: billing and collection state. |
| 12 | `collection_pct` | `0`–`100` (`int` or finite `float`) or `null` | Yes | Verified cash collection percentage. Rejects booleans (`true`/`false`), negatives, `> 100`, `NaN`/`Inf`. Always write `null` when unknown. |
| 13 | `next_milestone` | `string` (non-empty) | No | Next concrete, verifiable deliverable or checkpoint. |
| 14 | `due_date` | `YYYY-MM-DD` (valid calendar date) or `null` | Yes | Hard target date. Must pass strict ISO calendar validation (rejects `2025-02-29`, `2026-13-01`). Write `null` if unconfirmed. |
| 15 | `last_active` | `YYYY-MM-DD` (valid calendar date) | No | Most recent date of substantive project movement. Drives the 28-day staleness rule. |
| 16 | `blockers` | `list[string]` (or `[]`) | No | Active blocking issues. Use empty list `[]` when unblocked; each item must be a non-empty string. |
| 17 | `version` | `int` (non-bool) or non-empty `string` | No | Revision marker (e.g. `1`, `"1.0"`, `"1.2"`), incremented on material updates. |
| 18 | `updated` | `YYYY-MM-DD` (valid calendar date) | No | Most recent maintenance date of the file. |

---

## 4. Non-Reusable Global IDs & Bidirectional Linking

### 4.1 Action & Decision ID Scheme

Every governance decision and actionable follow-up is assigned a permanent, globally unique identifier:

- **Decision ID**: `<PREFIX>-<YY>W<WW>-D<NN>` (e.g. `ALP-26W50-D01`)
- **Action Item ID**: `<PREFIX>-<YY>W<WW>-A<NN>` (e.g. `ALP-26W50-A01`)

Rules:
1. `<PREFIX>` matches the entity prefix (`^[A-Z][A-Z0-9]{1,7}$`).
2. `<YY>` is the two-digit year; `<WW>` is the ISO week number strictly in `01..53` (`W00` and `W54+` are invalid).
3. `<NN>` is a zero-padded sequence number `>= 01` (`00` is invalid).
4. **Never reuse IDs**: Completed, superseded, or cancelled IDs remain permanently retired in the ledger so historical cross-references never collide.
5. **Prefix-less form**: `<YY>W<WW>-[AD]<NN>` (e.g. `26W50-A01`) is accepted with the same week and sequence rules. A prefix-less ID must stand alone: text such as `2026W50-A01`, `v1.26W50-A01`, URL/path segments, or `26W50-A01-x` is not read as an ID. Placeholders like `26Wnn-Axx` are ignored. Prefixed IDs keep word-boundary detection, so `ID:ALP-26W99-A01` or `https://x.io/ALP-26W99-A01` is still checked and rejected for its invalid week.
6. **Uniqueness scope**: prefix-less IDs are unique across the whole vault (the same `26W30-A01` in two entities' ledgers is a duplicate). The prefixed and prefix-less spellings count as different IDs.
7. **Ledger detection**: a file is a ledger when `type` is `action_ledger` / `action-ledger` / `ledger`, or its name contains `ledger`, `action`, `行动项`, `追踪台账`, `行动台账`, or `决策台账`. Files typed `project`, `project_index`, `governance`, or `note` are never ledgers. In a ledger, the first table cell or the lead token of a `- ` / `* ` list item defines an ID, and every definition counts toward `action_ids_checked` and must be unique across the vault.

### 4.1a Frontmatter Edge Cases

- An empty frontmatter block (`---` then `---`, or only blank/comment lines) on an ordinary note is read as `{}` and passes.
- Any Markdown file whose name contains `-PRJ-` (case-insensitive) with missing or empty frontmatter fails, as does a `.base` file that is empty or not a mapping, and any non-empty YAML that fails to parse.
- Whitespace-only lines (spaces or tabs) are ignored inside YAML; tab indentation on a content line is still rejected.

### 4.1b Chinese Scaffolding

`init-entity --lang zh` writes `00_项目总表.md`, `00_行动项台账.md`, `00_项目单页模板.md` (project skeleton inside a code fence, so it is not counted as a project), and `00_<Entity>_项目看板.base` under `--projects-dir` (default `10_项目`; English default `10_projects`). The directory name must be a single safe path segment: no whitespace, separators or slash look-alikes, `..`, leading `.`, control/format characters, NFKC-unstable characters, or Windows reserved device names.

### 4.2 End-to-End Bidirectional Linking

Inside the Obsidian vault, maintain a closed three-node link triangle using standard Obsidian double-bracket wikilinks (linking sibling project pages, indexes, ledgers, and `.base` views by basename or vault path):

1. **Project Page** links to its entity's `00_Project_Index`, `00_Action_Ledger`, and `00_<Entity>_Board.base`.
2. **Project Index** (`00_Project_Index.md`) links to every project page in that entity, its `00_Action_Ledger`, and its `.base` board(s).
3. **Action Ledger** (`00_Action_Ledger.md`) links every row's `Project` column back to the canonical project page and links back to `00_Project_Index`.

Run `validate_pm_vault.py validate <vault> --check-links` after updates to guarantee zero dangling links.

---

## 5. Four-Week (28-Day) Staleness Alert Rule

Silent drift is the primary failure mode of lightweight Markdown trackers. A project triggers the **stale alert** when BOTH conditions hold:

1. `status` is **not** terminal (`status not in {"done", "archived"}`); **AND**
2. `(today - last_active).days >= 28` (configurable via `--stale-days`, default `28`).

Boundary semantics:
- `27` days elapsed → **not stale** (active within 4-week window).
- `28` days elapsed → **stale** (included in `stale_projects`, and causes non-zero exit when `--fail-on-stale` is set).
- `status: done` or `status: archived` → **exempt** regardless of `last_active`.

---

## 6. Single-Writer AI Assistant Discipline & Multi-Surface Delivery

### 6.1 Single-Writer Discipline
- Assign one AI assistant (or serialized automation worker) per entity to apply status updates sequentially to Markdown frontmatter and ledgers.
- Every update MUST:
  1. Preserve unknown fields as `null` (never interpolate unverified `collection_pct` or `due_date`).
  2. Increment `version` and refresh `updated` (and refresh `last_active` only on genuine project progress, not cosmetic formatting edits).
  3. Pass `validate_pm_vault.py validate <vault> --check-links` before concluding.

### 6.2 Multi-Surface Delivery Model
- **IM / Chat Collaboration Surface (on-demand HTML brief)**: When team members or executives request a status digest, blocker list, or collection summary in chat, render the current Markdown state into a clean single-file HTML brief on demand. Collaborators get zero-friction visibility without installing Obsidian or mounting the vault directory.
- **Desktop Portfolio Surface (native Obsidian `.base`)**: Portfolio owners open the vault root in Obsidian desktop to inspect live grouped tables, blocker queues, stale-day counters, and Delivery × Acceptance × Payment cross-views. See [obsidian-bases-guide.md](obsidian-bases-guide.md).

---

## 7. Phase-2 Graduation Gates (`PM-GATE-01/02/03`)

Lightweight dual-linked Markdown outperforms heavy SaaS/self-hosted PM tools for lean multi-entity portfolios. Evaluate adopting an open-source PM platform (**Plane**, **Vikunja**, or **Leantime**) **only** when at least one quantitative threshold below is verified by real operational metrics:

| Gate ID | Dimension | Quantitative Threshold | Operational Rationale |
| :--- | :--- | :--- | :--- |
| **`PM-GATE-01`** | Concurrent self-service editors | `>= 5` active members in the same entity requiring direct simultaneous table edits | Below 5 editors, chat + single-writer assistant produces far lower coordination overhead than administering multi-user PM accounts. |
| **`PM-GATE-02`** | Active portfolio scale & churn | `>= 15–20` concurrent active projects in a single entity **AND** `>= 30` weekly status changes | High-concurrency status churn creates serialization queues and merge friction on single-writer Markdown files. |
| **`PM-GATE-03`** | Access control or dependency scheduling | Hard requirement for **row/role-level permission isolation** (e.g. external clients/subcontractors restricted to own tasks) **OR** automated **multi-level critical-path Gantt** scheduling | Plain Markdown + Obsidian Bases cannot enforce multi-tenant row ACLs or recalculate cascading critical-path schedules natively. |

**Phase-2 Continuity Principle**: Even when an entity crosses a gate and deploys Plane, Vikunja, or Leantime, retain `INV-01` by treating the PM platform strictly as an execution-layer projection adapter while architecture notes, contracts, governance playbooks, and decision rationales continue to live in Markdown.
