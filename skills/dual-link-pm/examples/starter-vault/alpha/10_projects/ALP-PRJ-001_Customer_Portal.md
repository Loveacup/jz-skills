---
entity: alpha
domain: projects
type: project
project_id: ALP-PRJ-001
title: "Customer Self-Service Portal"
business_line: "Digital Channels"
status: active
owner: "Delivery Lead (Alpha)"
delivery_status: delivered
acceptance_status: pending_final
payment_status: partial
collection_pct: 30
next_milestone: "Complete final UAT sign-off packet and issue milestone #2 invoice"
due_date: 2026-12-30
last_active: 2026-12-10
blockers: []
version: "1.2"
updated: 2026-12-14
---

# ALP-PRJ-001: Customer Self-Service Portal

> **Navigation**: [[00_Project_Index|Project Index]] · [[00_Action_Ledger|Action Ledger]] · [[00_Alpha_Board.base|Alpha Board]] · [[00_Portfolio_Overview.base|Portfolio Overview]]

## 1. Executive Summary

Production rollout of the web self-service portal completed on schedule, demonstrating `INV-02` orthogonal tracking: technical delivery is `delivered`, formal acceptance remains `pending_final`, and only the 30% kickoff deposit has been collected (`partial`).

## 2. Orthogonal State Breakdown (`INV-02`)

| Axis | State | Verified Evidence |
| :--- | :--- | :--- |
| **Delivery** | `delivered` | Production release `v2.4` live since `2026-12-08`; zero P1 defects. |
| **Acceptance** | `pending_final` | Preliminary walkthrough passed; final UAT checklist under client review. |
| **Payment** | `partial` (`30%`) | Initial kickoff deposit received; remaining 70% contingent on final sign-off. |

## 3. Linked Decisions & Action Items

All permanent IDs are governed in [[00_Action_Ledger]]:

- `ALP-26W50-D01`: Keep project `active` until both final acceptance and milestone #2 invoice are closed.
- `ALP-26W50-A01`: Deliver signed UAT evidence bundle (target `2026-12-22`).
- `ALP-26W50-A02`: Issue milestone #2 invoice upon formal sign-off (target `2026-12-30`).

## 4. Activity Log

- `2026-12-10` (`v1.2`): Production cutover verified; transitioned `delivery_status` to `delivered` and `acceptance_status` to `pending_final`.
- `2026-12-01` (`v1.1`): Kickoff deposit confirmed (`collection_pct: 30`).
