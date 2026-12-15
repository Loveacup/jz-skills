<div align="center">

<img src="assets/banner.svg" alt="jz-skills v2.0: curated, framework-agnostic AI agent skills showcase for cherry-picking into any CLI or IDE" width="1200" />

# jz-skills

**Curated, framework-agnostic AI agent skills you can cherry-pick into any CLI or IDE, one folder at a time.**

[![Curated Skills: 10](https://img.shields.io/badge/Curated%20Skills-10-10B981.svg)](#curated-skills)
[![Companion Repos: 5](https://img.shields.io/badge/Companion%20Repos-5-38BDF8.svg)](#companion-repos)
[![License: MIT](https://img.shields.io/badge/License-MIT-64748B.svg)](LICENSE)

English | [简体中文](README.zh-CN.md)

[Ecosystem](#ecosystem) · [Curated skills](#curated-skills) · [Companion repos](#companion-repos) · [Quick start](#quick-start) · [Details & migration](#deep-dives)

</div>

---

<a id="overview"></a>
`jz-skills` v2.0 is a curated, framework-agnostic showcase of **Agent Skills**—self-contained folders anchored by a `SKILL.md` instruction file plus optional references, scripts, templates, and data files that AI coding CLIs and IDE agents load on demand. Instead of cloning a monolithic runtime or binding yourself to one orchestrator, pick any single `skills/<name>/` folder and copy or symlink it into your global `~/.agents/skills/` directory (or a project's `.agents/skills/`).

Every skill in this repository is built to run standalone across mainstream coding CLIs and IDEs (Claude Code, Codex, Cursor, Gemini CLI, OpenCode, Hermes, Antigravity, Kiro, Pi, and similar skill-aware hosts). Need to audit a vendor agreement under Chinese law? Link `skills/china-legal-optimized/`. Need a verifiable single-stock research note, a traceable quality postmortem, or archival curation of ten years of browser bookmarks? Pull only `skills/equity-research-report/`, `skills/cqi-plan-writer/`, or `skills/bookmark-organizer/` and let the skill's own stage gates drive the work.

---

<a id="ecosystem"></a>
## Ecosystem map

<p align="center">
  <img src="assets/ecosystem-map.svg" alt="Ecosystem map separating the 10 curated showcase skills inside jz-skills from the 5 independent public companion repositories" width="1100" />
</p>

*Conceptual map: `jz-skills` hosts 10 self-contained domain skills under `skills/`, while 5 larger specialist toolkits live in their own independent public repositories with dedicated versioning and licenses.*

- **Inside `skills/` (10 curated skills)**: Domain-focused playbooks, guardrails, and lightweight helper scripts you can cherry-pick individually right from this repository.
- **Independent companion repositories (5 public repos)**: Fast-evolving engineering, document-conversion, 3D-printing, and skill-governance toolkits graduated into standalone repositories so each ships its own CLI, tests, and release cadence.

---

<a id="curated-skills"></a>
## Curated skills (10)

| Skill | Focus & core workflow | Best for | Key boundaries & notes |
| :--- | :--- | :--- | :--- |
| [`equity-research-report`](skills/equity-research-report/SKILL.md) | Reproducible single-stock deep research across 5 hard stage gates: security identity check, timestamped evidence ledger, financial/moat/reverse-DCF analysis, optional target-specific scenario forecast & backtest, and conclusion-first Chinese Markdown + charts + A4 PDF delivery. | Deep company analysis, long-term strategy notes, and requested scenario modeling | Research & scenario modeling only—never investment advice, return guarantees, or automated trading. Works standalone; optional companion CLI tooling auto-enhances runs when installed on `$PATH`. |
| [`china-legal-optimized`](skills/china-legal-optimized/SKILL.md) | Mainland China legal lean kernel (v2.0.0 MIT) across 9 domains (contracts, labor + 2025 Interpretation II, AI/data/healthcare + SaMD/DPA, engineering & bidding + 2024–2025 pay-when-paid rules, corporate, IP, civil litigation, personal, property) with 5 hard stage gates, OOXML `.docx` comment integrity checks, and deterministic Python 3.9+ calculation scripts. | Enterprise contract review, `.docx` redline auditing, statutory calculations (`N`/`N+1`/`2N`, overdue interest, deadlines), and compliance triage | Legal information reference only, never formal legal advice. Enforces non-lawyer disclaimers, public-source-only statutory web verification, deterministic script execution (no AI mental math or silent `.docx` body edits), and escalation to licensed counsel on high-stakes or active disputes. |
| [`destiny-matrix`](skills/destiny-matrix/SKILL.md) | Character-first multi-dimensional analysis framework (v3) combining Jungian 8 cognitive functions and John Beebe's 8 archetypes with deterministic Python calculations across Chinese BaZi, Zi Wei Dou Shu, and Western astrology, plus a 4-panel self-audit and single-file HTML narrative output. | Structured personality-anchored life-rhythm analysis and relationship dynamics | Treats traditional systems as corroborating lenses rather than fatalistic prediction; enforces an anti-fatalism phrase check and requires Python calculation scripts (`scripts/cast_chart.py`) rather than hand calculation. |
| [`cqi-plan-writer`](skills/cqi-plan-writer/SKILL.md) | Domain-agnostic Continuous Quality Improvement (CQI) and postmortem methodology with 4 specialized profiles (Agent Skills, Incidents, Systems, Processes), mandatory 8-element issue traceability (`Signal → Impact → Root Cause → Fix → Verify → Before → After → Lessons Learned`), confidence tagging, and `0–1` issue-backlog health scoring. | Postmortems, recurring defect tracking, and full-document quality plan revisions | Enforces full-document refactoring on updates (moving closed threads to an appendix instead of appending patches), requires live source/test verification over stale audits, and labels health scores strictly as issue-backlog scores. |
| [`goalgen`](skills/goalgen/SKILL.md) | Pure specification compiler that turns vague multi-agent or single-CLI intent into an auditable goal contract through a 7-step fail-closed pipeline: intake, role binding, cross-CLI capability matching, human or adversarial AI confirmation gates, 25-checkpoint self-review, and compact one-page + 19-field schema emission. | Drafting verifiable multi-agent or single-CLI execution briefs with explicit acceptance triples | Pure generator: produces goal contracts only and never executes tasks or launches other CLIs. Requires `criterion / verifier / threshold` acceptance triples and includes `scripts/validate_data.py` to validate its JSON data layer. |
| [`dual-link-pm`](skills/dual-link-pm/SKILL.md) | Lightweight multi-entity project portfolio system (v1.0.1 MIT, bilingual en/zh) built on dual-linked Markdown (`INV-01` Single Source of Truth), orthogonal Delivery × Acceptance × Payment state decoupling (`INV-02`), an 18-field YAML frontmatter contract, native Obsidian Bases (`.base`) cross-entity views, non-reusable weekly decision/action IDs, and a zero-dependency Python 3.9+ validator & `init-entity` scaffolder. | Lean multi-entity project tracking, commercial delivery/acceptance/payment rollups, and Obsidian Bases dashboards | Enforces `null` for unverified dates/collection percentages (zero fabrication), 28-day staleness detection, single-writer assistant discipline, and three quantitative Phase-2 gates (`PM-GATE-01/02/03`) before adopting Plane, Vikunja, or Leantime. |
| [`bookmark-organizer`](skills/bookmark-organizer/SKILL.md) | Archival browser bookmark curation built on a 3-layer actionability ontology—**Workbench** (daily access), **Library** (searchable references), and **Strata** (historical eras)—delivering a re-importable Chrome Bookmarks JSON, aggregate governance report, and full delete/rename ledgers. | Curating years of accumulated browser bookmarks without losing history | Read-only source handling, exact input-to-output URL conservation, global-context judgment (no chunked classification), structural caps (depth `<= 3`, folder `<= 50`, zero "Misc" buckets, emptied inbox), and aggregate-only reporting for sensitive folders. |
| [`blip-transfer`](skills/blip-transfer/SKILL.md) | macOS file transfer workflow for the installed Blip desktop app via an unofficial, version-checked local headless RPC CLI (supporting new regular-file sends even while the Mac screen is locked) plus a separate unlocked-session Swift GUI helper and shared device/contact reconciliation. | Authorized file sends through Blip on macOS from skill-aware CLIs | **macOS Blip desktop app only.** Built-in privacy and safety hard gates: personal device inventories stay in private local storage (`~/.agents/private/blip-transfer/devices.json`), unknown entries require human kind + ownership confirmation, every send requires fresh per-request authorization, and unsupported sandboxes fail closed without bypass. |
| [`calendar-manager`](skills/calendar-manager/SKILL.md) | Schedules events and Apple Reminders through macOS EventKit, turns screenshots and transcripts into plans, and verifies original iCloud CalDAV attachments (RFC 8607) by SHA-256 after download. | Booking intake, conflict checks, tentative event updates and ticket verification | **Calendar access requires an explicit allowlist.** Private settings, routing rules and the optional preference helper's `memory.json` stay outside the repository. Memory never grants calendar access. Updates replace alerts in place. Phone access requires a device check. |
| [`expert-learning-guide`](skills/expert-learning-guide/SKILL.md) | Adaptive professional Q&A, concept explanation, and structured tutoring that calibrates depth, concrete examples, misconception boundaries, and optional single-question active recall to the user's actual task and background. | Learning an unfamiliar domain, clarifying complex mechanisms, or guided practice | Single-file, zero-dependency skill. Treats clear understanding as a complete outcome without forcing 30-day curricula or quizzes, distinguishes facts from inferences, and flags high-risk medical/legal/financial boundaries clearly. |

---

<a id="companion-repos"></a>
## Independent companion repositories (5)

These five independent public companion repositories grew out of the same ecosystem and are maintained separately with their own releases, tests, and licenses:

| Repository | Role & capabilities | License |
| :--- | :--- | :--- |
| [`Loveacup/overlord-mode`](https://github.com/Loveacup/overlord-mode) | Tiered adversarial engineering skill (`L1` / `L2` / `L3`) with `0-Token` deterministic seed fuzzing, property-test ratchets, cold red-team audits, parallel `Arena` worktrees, and post-green code subtraction. | MIT |
| [`Loveacup/3d-print-modeling`](https://github.com/Loveacup/3d-print-modeling) | Open-ended 3D printing project skill covering requirements, parametric CAD modeling, visualization, print optimization, collaboration, and continuous learning loops. | See repo |
| [`Loveacup/2pdf`](https://github.com/Loveacup/2pdf) | Styled PDF typesetting (Markdown/HTML to PDF, PNG, or WeChat-ready HTML), PDF editing (merge, split, rotate, watermark, encrypt), form filling, and light text/table extraction with isolated setup. | See repo |
| [`Loveacup/2md`](https://github.com/Loveacup/2md) | Document-to-Markdown conversion (PDF, PPTX, DOCX, XLSX, scans) with extracted image assets, visual transcription, and structured Marker parsing interfaces. | See repo |
| [`Loveacup/skill-authoring`](https://github.com/Loveacup/skill-authoring) | Portable Agent Skill authoring, evaluation, governance, and experience-driven evolution methodology. | MIT |

*License note: Each independent repository governs its own code and third-party dependencies—consult the target repository's `LICENSE` rather than assuming `jz-skills`'s MIT license covers it.*

---

<a id="quick-start"></a>
## Quick start

### 1. Clone and verify repository integrity

```sh
git clone https://github.com/Loveacup/jz-skills.git
cd jz-skills

# Verify the v2.0 layout, skill frontmatter, and links locally
python3 scripts/verify_repo.py
```

### 2. Cherry-pick a single skill into your CLI or project

Pick one skill folder name first, then either **symlink** (tracks `git pull` updates automatically) or **copy** (frozen local snapshot) into your global `~/.agents/skills/` or a project's `.agents/skills/` (substitute `.claude/skills/`, `.dsh/skills/`, or your CLI's skill directory if different):

```sh
# Assign the exact skill folder you want to install
SKILL_NAME="expert-learning-guide"

# Option A: Symlink into global ~/.agents/skills/ (tracks updates from this clone)
mkdir -p ~/.agents/skills
ln -s "$(pwd)/skills/${SKILL_NAME}" "$HOME/.agents/skills/${SKILL_NAME}"

# Option B: Copy a standalone snapshot into a specific project
TARGET_REPO="/path/to/your-project"
mkdir -p "${TARGET_REPO}/.agents/skills"
cp -R "skills/${SKILL_NAME}" "${TARGET_REPO}/.agents/skills/${SKILL_NAME}"
```

### 3. Optional skill-specific dependencies

- Most skills are pure Markdown workflows or use Python 3 standard library only (`expert-learning-guide`, `china-legal-optimized`, `cqi-plan-writer`, `goalgen`, `dual-link-pm`, `bookmark-organizer`).
- `destiny-matrix` uses optional Python calculation packages (`lunar_python`, `iztro-py`, `pyswisseph`, `geonamescache`, `timezonefinder`) documented in `skills/destiny-matrix/SKILL.md`.
- `blip-transfer` requires macOS with the Blip desktop app installed and one-time private inventory initialization (`python3 skills/blip-transfer/scripts/inventory.py init`).
- `calendar-manager` requires Python 3.11+. For EventKit use macOS 14+, Swift and full access for the requested data. Discover calendars first, then create a private allowlist using the [example configuration](skills/calendar-manager/examples/config.example.json).
- Where a skill supports optional companion helper CLIs (such as structured decision-card or PDF/Markdown tooling), it detects and uses them automatically when present on `$PATH` while remaining usable standalone without them.

---

<a id="deep-dives"></a>
## Structure, migration & details

Detailed per-skill file inventories, the v1-to-v2 restructuring notes, and a ready-to-paste AI setup prompt are folded below.

<details>
<summary>Inside each skill (references, scripts &amp; templates)</summary>

```text
jz-skills/
├── assets/
│   ├── banner.svg                          # Hero banner
│   └── ecosystem-map.svg                   # 10 showcase skills + 5 companion repos map
├── scripts/
│   └── verify_repo.py                      # Local layout, frontmatter, link, asset, and privacy verifier
├── skills/
│   ├── equity-research-report/             # 13 files: SKILL.md + references/ (6) + modules/ (5) + templates/report.md
│   ├── china-legal-optimized/              # 27 files: SKILL.md + references/ (11) + cross-cutting/ (5) + verification/ (5) + scripts/ (2) + tests/ (1) + 2 docs
│   ├── destiny-matrix/                     # 45 files: SKILL.md + scripts/ (7) + references/ (15) + memory/ (6) + tests/ (3) + _archive/v1/ (11) + 2 docs
│   ├── cqi-plan-writer/                    # 11 files: SKILL.md + references/ (8: 4 profiles, scoring, signals, sync) + templates/ (2)
│   ├── goalgen/                            # 11 files: SKILL.md + data/ (6) + references/ (2) + scripts/validate_data.py + tests/test_required.py
│   ├── dual-link-pm/                       # 18 files: SKILL.md + references/ (2) + templates/ (4) + examples/starter-vault/ (9) + scripts/validate_pm_vault.py + tests/test_dual_link_pm.py
│   ├── bookmark-organizer/                 # 4 files: SKILL.md + scripts/bookmark-cli.py + references/ (2)
│   ├── blip-transfer/                      # 13 files: SKILL.md + scripts/ (5: blip-rpc.py, inventory.py, annotate.py, blip.swift, verified-builds.json) + references/ (5) + tests/ (2)
│   ├── calendar-manager/                   # 26 files: SKILL.md + scripts/ (8) + references/ (10) + examples/ (3) + tests/ (4)
│   └── expert-learning-guide/              # 1 file: self-contained SKILL.md
├── LICENSE                                 # MIT License
├── README.md                               # English documentation
└── README.zh-CN.md                         # Simplified Chinese documentation
```

</details>

<details>
<summary>v1 to v2 restructuring &amp; migration notes</summary>

Earlier `v1` revisions of `jz-skills` served as a multi-platform personal hub organized by host directories (`shared/`, `hermes/`, `omp/`, `pi/`, and host-specific deployment scripts). In **`v2.0`**, the repository was intentionally streamlined into a clean, framework-agnostic public showcase (`skills/<name>/`):

- **Graduated to independent public repositories**:
  - `overlord-mode` → [`Loveacup/overlord-mode`](https://github.com/Loveacup/overlord-mode)
  - `3d-print-modeling` → [`Loveacup/3d-print-modeling`](https://github.com/Loveacup/3d-print-modeling)
  - `2pdf` → [`Loveacup/2pdf`](https://github.com/Loveacup/2pdf)
  - `2md` → [`Loveacup/2md`](https://github.com/Loveacup/2md)
  - `skill-authoring` → [`Loveacup/skill-authoring`](https://github.com/Loveacup/skill-authoring)
- **Archived public experiments**: Early multi-agent governance profile experiments are preserved in the public archive [`Loveacup/hermes-s6m-a2a`](https://github.com/Loveacup/hermes-s6m-a2a).
- **Retired & environment-specific skills**: Host-bound, personal-infrastructure, or superseded v1 skills were retired from active `main` so every folder left in `skills/` stays portable and free of private environment assumptions. Legacy v1 history was retired and archived offline when resetting `main` to a clean `v2.0` baseline so the public repository stays lightweight and portable.

</details>

<details>
<summary>AI agent setup prompt (pick and install a skill safely)</summary>

Paste this prompt into an AI coding agent inside a local `jz-skills` clone to let it inspect and install only the skill(s) you want:

```text
Inspect this jz-skills v2.0 checkout and help me cherry-pick the right skill(s) for my workflow.

1. Run read-only checks first: list `skills/` and run `python3 scripts/verify_repo.py` to confirm repository integrity without modifying any files outside this clone.
2. Ask me two brief questions: which skill(s) from `skills/` I want to enable, and whether to symlink or copy them into global `~/.agents/skills/` or a specific project's `.agents/skills/`.
3. Read the selected skill's `SKILL.md` to check platform requirements (for example, `blip-transfer` is macOS Blip desktop only) and optional dependencies, then show the exact target paths and commands before making any changes.
4. Preserve all unrelated existing skills, never overwrite unmanaged directories without my explicit approval, and keep any private runtime state (such as `blip-transfer` device inventories) strictly outside this repository.
```

</details>

---

<a id="license"></a>
## License

Released under the [MIT License](LICENSE). Independent companion repositories listed above are governed by their own licenses.
