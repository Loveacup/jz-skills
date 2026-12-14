---
entity: __ENTITY_SLUG__
domain: projects
type: project
project_id: __PREFIX__-PRJ-001
title: "__PROJECT_TITLE__"
business_line: "__BUSINESS_LINE__"
status: active
owner: "[TBD]"
delivery_status: not_started
acceptance_status: unaccepted
payment_status: unbilled
collection_pct: null
next_milestone: "Confirm kickoff scope and milestone schedule"
due_date: null
last_active: 2026-12-14
blockers: []
version: "1.0"
updated: 2026-12-14
---

# __PREFIX__-PRJ-001: __PROJECT_TITLE__

> **Navigation**: [[00_Project_Index|Project Index]] · [[00_Action_Ledger|Action Ledger]] · [[00_Entity_Project_Board.base|Entity Board]]

## 1. Scope & Objective

Summarize the project goal, target deliverable, and key stakeholders in 2–4 concise sentences.

## 2. Orthogonal State Snapshot (`INV-02`)

| Axis | Current State | Evidence / Notes |
| :--- | :--- | :--- |
| **Delivery** (`delivery_status`) | `not_started` | Document build/deployment milestones separately from sign-off. |
| **Acceptance** (`acceptance_status`) | `unaccepted` | Record formal acceptance criteria and sign-off dates here. |
| **Payment** (`payment_status`) | `unbilled` | Track invoice events and verified `collection_pct` (keep `null` if unverified). |

## 3. Key Milestones

| Milestone | Target Date | Status | Notes |
| :--- | :--- | :--- | :--- |
| Scope & baseline freeze | `TBD` | Planned | Update `due_date` once formally confirmed |

## 4. Active Blockers

- None currently recorded (`blockers: []`).

## 5. Linked Decisions & Action Items

Track all permanent `<PREFIX>-<YY>W<WW>-D<NN>` and `<PREFIX>-<YY>W<WW>-A<NN>` items in [[00_Action_Ledger]]:

- Decisions: *(link or list active decision IDs here)*
- Open Actions: *(link or list active action IDs here)*

## 6. Activity Log

- `2026-12-14` (`v1.0`): Initial project page created from template.
