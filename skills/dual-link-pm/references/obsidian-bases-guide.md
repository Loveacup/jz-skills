---
title: Obsidian Bases (.base) Authoring & Multi-Entity Guide
version: "1.0.0"
license: MIT
last_reviewed: 2026-12-14
---

# Obsidian Bases (`.base`) Authoring & Multi-Entity Guide

Obsidian Bases (`.base` files) define declarative, live database views over Markdown YAML frontmatter using YAML syntax. This guide documents the exact `.base` schema used by `dual-link-pm` and validated by [../scripts/validate_pm_vault.py](../scripts/validate_pm_vault.py).

---

## 1. Anatomy of a `.base` File

Every `.base` file in a `dual-link-pm` vault uses four top-level YAML sections:

1. **`filters`** *(optional at root, also allowed per view)*:
   - Restricts which Markdown notes appear in the base.
   - Global portfolio bases filter with a single expression: `filters: 'type == "project"'`.
   - Entity boards combine conditions with `and` / `or` / `not`:
     ```yaml
     filters:
       and:
         - 'type == "project"'
         - 'entity == "alpha"'
     ```
2. **`formulas`** *(optional)*:
   - Maps formula identifiers to Obsidian Bases expression strings.
   - Referenced elsewhere in `properties`, `views[*].order`, or `views[*].groupBy` using the `formula.<name>` prefix.
3. **`properties`** *(optional)*:
   - Configures display metadata (such as `displayName`) for frontmatter fields, `formula.<name>` keys, and built-in `file.*` properties (`file.name`, `file.path`, `file.folder`, `file.mtime`, `file.ctime`, `file.size`, `file.ext`, `file.links`, `file.tags`, `file.backlinks`).
4. **`views`** *(required, non-empty list)*:
   - Defines one or more rendered views (`type: table`, `name`, optional `filters`, optional `groupBy`, and column `order`).

---

## 2. Standard Formulas for `dual-link-pm`

All formulas below align 100% with the 18-field frontmatter schema in [methodology.md](methodology.md):

```yaml
formulas:
  entity_label: 'if(entity == "alpha", "Alpha Core", if(entity == "beta", "Beta Labs", entity))'
  status_badge: 'if(status == "blocked", "🔴 Blocked", if(status == "active", "🟢 Active", if(status == "paused", "⏸ Paused", if(status == "done", "✅ Done", "📦 Archived"))))'
  blocker_count: 'if(blockers, list(blockers).length, 0)'
  collection_display: 'if(collection_pct.isEmpty(), "TBD", collection_pct.toFixed(0) + "%")'
  days_since_active: 'if(last_active, (today() - date(last_active)).days.round(0), "")'
  is_stale_28d: 'if(status != "done" && status != "archived" && last_active, (today() - date(last_active)).days >= 28, false)'
```

### Formula Breakdown
- **`days_since_active`**: Computes elapsed days from `last_active` to `today()` using Obsidian Bases date arithmetic `(today() - date(last_active)).days.round(0)`.
- **`is_stale_28d`**: Evaluates to `true` when a non-terminal project has been quiet for at least 28 days—matching the deterministic `stale_projects` rule in `validate_pm_vault.py`.
- **`collection_display`**: Renders `null` / empty `collection_pct` as `"TBD"` instead of `0%`, preserving the anti-fabrication boundary between "unverified" and "zero collected".
- **`blocker_count`**: Safely counts elements in `blockers`, returning `0` for `[]` or empty values.

---

## 3. Recommended View Presets

### 3.1 Portfolio Overview (`00_Portfolio_Overview.base`)

See [../templates/00_Portfolio_Overview.base](../templates/00_Portfolio_Overview.base) and [../examples/starter-vault/00_Portfolio_Overview.base](../examples/starter-vault/00_Portfolio_Overview.base):

1. **Portfolio by Entity**: Uses `groupBy: { property: entity, direction: ASC }` to roll up every entity under one live table.
2. **Blocked & Stale (>=28d) Priority**: Uses an `or` view filter combining:
   - `'status == "blocked"'`
   - `'if(blockers, list(blockers).length > 0, false)'`
   - `'status != "done" && status != "archived" && last_active && (today() - date(last_active)).days >= 28'`
3. **Delivery × Acceptance × Payment Matrix**: Excludes `archived` projects (`filters: { not: ['status == "archived"'] }`) and displays `delivery_status`, `acceptance_status`, `payment_status`, and `formula.collection_display` side by side to surface commercial bottlenecks (such as delivered work stuck in `pending_final` acceptance or `partial` collection).

### 3.2 Per-Entity Board (`00_<Entity>_Board.base`)

See [../templates/00_Entity_Project_Board.base](../templates/00_Entity_Project_Board.base). Scopes the root `filters` to `and: ['type == "project"', 'entity == "<entity-slug>"']` and omits redundant cross-entity grouping while keeping the active board, blocked/stale queue, and orthogonal commercial view.

---

## 4. Adding a New Organizational Entity

Follow this three-step workflow to onboard a new entity (e.g. `gamma`, prefix `GAM`, display name `Gamma Labs`):

1. **Scaffold the entity directory**:
   ```sh
   python3 scripts/validate_pm_vault.py init-entity /path/to/vault \
     --entity gamma --prefix GAM --display-name "Gamma Labs" --json
   ```
   This creates `gamma/10_projects/00_Project_Index.md`, `gamma/10_projects/00_Action_Ledger.md`, and `gamma/10_projects/00_Gamma_Board.base` without overwriting any existing file.
2. **Register the friendly label in `00_Portfolio_Overview.base`** *(optional)*:
   Extend `formulas.entity_label` to map `"gamma"` to `"Gamma Labs"`; even before updating the formula, the fallback `entity` branch displays `"gamma"` automatically.
3. **Add project pages & validate**:
   Copy [../templates/project-page.md](../templates/project-page.md) into `gamma/10_projects/GAM-PRJ-001_<ShortTitle>.md`, link it from `00_Project_Index.md` and `00_Action_Ledger.md`, and run:
   ```sh
   python3 scripts/validate_pm_vault.py validate /path/to/vault --check-links --json
   ```

---

## 5. `.base` Validation Rules Checked by `validate_pm_vault.py`

To prevent silent Obsidian Bases regressions, the validator verifies every `.base` file in the vault:
- Valid YAML subset syntax (no tabs, balanced quotes, valid indentation, no duplicate keys).
- Only allowed top-level keys (`filters`, `formulas`, `properties`, `views`).
- `views` is present and is a non-empty list of mappings, each containing non-empty `type` and `name`.
- Every key in `properties`, every entry in `views[*].order`, and every `views[*].groupBy.property` resolves to one of:
  - the 18 standard frontmatter fields,
  - a `formula.<key>` defined in the same `.base` file's `formulas` map, or
  - a built-in Obsidian `file.*` property.
