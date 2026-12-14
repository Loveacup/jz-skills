---
entity: __ENTITY_SLUG__
domain: projects
type: action_ledger
title: "__ENTITY_DISPLAY_NAME__ Decision & Action Ledger"
version: "1.0"
updated: 2026-12-14
---

# __ENTITY_DISPLAY_NAME__ Decision & Action Ledger

> **Navigation**: [[00_Project_Index|Project Index]] · [[00_Entity_Project_Board.base|Entity Board]]

## ID Governance Rules

- **Decisions**: `__PREFIX__-<YY>W<WW>-D<NN>` (e.g., `ALP-26W50-D01`)
- **Action Items**: `__PREFIX__-<YY>W<WW>-A<NN>` (e.g., `ALP-26W50-A01`)
- ISO week `<WW>` MUST be in `01..53`; sequence `<NN>` MUST be `>= 01`.
- **Never reuse an ID** after completion or cancellation.

## Active & Historical Ledger

| Global ID | Project | Summary | Owner | Target Date | Status | Source |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `__PREFIX__-26W50-D01` | [[__PREFIX__-PRJ-001_Example_Project]] | Confirm acceptance checklist criteria | Delivery Lead | 2026-12-18 | open | Weekly sync |
| `__PREFIX__-26W50-A01` | [[__PREFIX__-PRJ-001_Example_Project]] | Publish milestone verification packet | Project Owner | 2026-12-22 | open | Weekly sync |
