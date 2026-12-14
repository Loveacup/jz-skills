---
entity: beta
domain: projects
type: project
project_id: BET-PRJ-001
title: "Streaming Analytics Pipeline"
business_line: "Data Platform"
status: blocked
owner: "Data Platform Lead (Beta)"
delivery_status: in_delivery
acceptance_status: unaccepted
payment_status: unbilled
collection_pct: null
next_milestone: "Resolve upstream schema freeze and resume staging load test"
due_date: null
last_active: 2026-11-10
blockers:
  - "Waiting on upstream telemetry schema v3 sign-off"
  - "Staging cluster quota expansion pending infrastructure review"
version: "1.0"
updated: 2026-12-14
---

# BET-PRJ-001: Streaming Analytics Pipeline

> **Navigation**: [[00_Project_Index|Project Index]] · [[00_Action_Ledger|Action Ledger]] · [[00_Beta_Board.base|Beta Board]] · [[00_Portfolio_Overview.base|Portfolio Overview]]

## 1. Executive Summary

Near-real-time event ingestion and warehouse aggregation pipeline for internal operations telemetry. Currently `blocked` on upstream schema freeze and staging capacity, demonstrating both `null` anti-fabrication (`collection_pct: null`, `due_date: null`) and the 28-day staleness alert (`last_active: 2026-11-10` is 34 days prior to `2026-12-14`).

## 2. Orthogonal State Breakdown (`INV-02`)

| Axis | State | Verified Evidence |
| :--- | :--- | :--- |
| **Delivery** | `in_delivery` | Ingestion worker prototype complete; load testing paused on blockers. |
| **Acceptance** | `unaccepted` | Acceptance criteria pending schema v3 freeze. |
| **Payment** | `unbilled` (`null`) | Internal funding allocation and invoicing milestone not yet confirmed. |

## 3. Active Blockers

- Waiting on upstream telemetry schema v3 sign-off.
- Staging cluster quota expansion pending infrastructure review.

## 4. Linked Decisions & Action Items

All permanent IDs are governed in [[00_Action_Ledger]]:

- `BET-26W46-D01`: Pause staging benchmark until upstream telemetry schema v3 is frozen.
- `BET-26W46-A01`: Escalate staging cluster quota ticket and secure freeze date.

## 5. Activity Log

- `2026-11-10` (`v1.0`): Baseline ingestion prototype completed; paused pending schema freeze.
