# task.md — YoutubeDownload Upgrade (P0 + P1 + P2)

> **Workflow:** Standard SDLC — Phase 2 (Coder)
> **Assigned to:** `coder` swarm worker (`.agents/rules/sdlc-guardrails.md`)
> **Coder model:** Gemini 4 Hydrogen (High) (gemini-4-hydrogen-high)
> **Source of truth:** `design.md` Sections A and B
> **Status:** `In Progress`

---

## Acceptance Baseline (filled by Reviewer — Phase 1.5 Standard)
<!-- Read-only for the Coder. The Auditor checks the directory is unchanged since the latest SHA below. -->
<!-- On re-baselining, add the new SHA as a new line; never delete earlier lines (audit trail). -->
- **Directory:** `tests/acceptance/`
- **Baseline SHA:** `29192cfa0c2cebadcd19e876865b3fb65fd5c207` — 2026-12-11 — initial baseline, approved by user (plan approved 2026-12-11)

## Coder Checkpoints (filled by Coordinator — before each Coder invocation)
<!-- Read-only for the Coder. The Auditor's boundary check compares against the latest line. Add one line per invocation; never delete earlier lines (audit trail). -->
<!-- Trigger: initial | rejected by <phase> | re-baseline | Phase 1 revision. Any commit after the latest checkpoint (re-baseline, Phase 1 revision) needs a new checkpoint before the Coder runs again. -->
<!-- Rejection limit: the first three "rejected by" lines need no decision. Before writing the fourth (and every later one), stop and ask the user; record the decision on that line, e.g. "rejected by Auditor — round 5 approved by [user]". -->
- **Checkpoint SHA:** `<pending>` — YYYY-MM-DD HH:MM — invocation 1 — initial

## Setup & Scaffolding
- [ ] Create project manifest (`pyproject.toml`), `.gitignore`, and `README.md` consistent with the stack summary in `design.md` Section B.1
- [ ] Create components matching the boxes in `design.md` Section B.2 (you choose the internal file layout under `youtube_download/` and `app.py`)
- [ ] Install dependencies consistent with the stack summary in `design.md` Section B.1

## Acceptance Tests (Locked — Run Only)
<!-- Written by the Reviewer (Phase 1.5 Standard). Do not create, modify, or delete anything in tests/acceptance/. -->
<!-- Standard: tests/acceptance/smoke/ holds E2E tests that run against staging/local server in Phase 4 — do not run them here. -->
<!-- If a test looks wrong, stop and report it under "Flagged for Auditor" with the test name and clause ID. -->
- [ ] Ran the acceptance suite (`pytest tests/acceptance --ignore=tests/acceptance/smoke`) before writing code — all tests FAILING (red)

## Core Implementation
<!-- Implement only what is needed to make the acceptance tests pass. -->
<!-- Respect component and trust boundaries in design.md Section B. Internal HOW is your choice. -->
- [ ] URL & Request Validator component (`C-01`, `E-01..E-06`, `INV-01`, `INV-02`)
- [ ] FFmpeg Resolver component (`C-02`, `E-07`, `INV-03`)
- [ ] Media Downloader Service component (`C-03`, `C-04`, `E-08..E-12`, `INV-04..INV-07`)
- [ ] Streamlit UI component (`C-05`, `J-01..J-04`)
- [ ] Legacy Script Archival (move `youtubeDownload.py` and `youtubeDownload-V1.py` into `delete/` after verification — never delete directly)
- [ ] All acceptance tests (excluding `smoke/`) now PASSING

## Unit Tests
<!-- Unit tests live outside tests/acceptance/ (e.g., tests/unit/). -->
- [ ] Write unit tests for URL & Request Validator component
- [ ] Write unit tests for FFmpeg Resolver component
- [ ] Write unit tests for Media Downloader Service component
- [ ] Write unit tests for Streamlit UI component
- [ ] All unit tests pass locally

## Checklist Before Handoff to Auditor
- [ ] All above tasks checked off
- [ ] Linter, type-checker, and SAST (`ruff`, `mypy`, `bandit`) pass with zero findings
- [ ] Full acceptance suite (excluding `smoke/`) passes
- [ ] Nothing in `tests/acceptance/` created, modified, or deleted
- [ ] Component and trust boundaries in code match `design.md` Section B
- [ ] Inline security signals from `design.md` Section B.7 addressed
- [ ] No hardcoded secrets, credentials, or personal filesystem paths in code
- [ ] No debug print/log statements left in production code
- [ ] All new/moved files listed in the Coder's final summary

---

## Coder Notes
<!-- The Coder fills this section. APPEND-ONLY: each invocation adds a new Iteration block; prior iterations are part of the audit trail and must not be edited or removed. -->

### Iteration 1 — YYYY-MM-DD HH:MM
**Triggered by:** initial invocation

**Assumptions made:**
-

**Deviations from plan:**
-

**Flagged for Auditor:**
-

<!--
On re-invocation (Auditor or Publisher rejected — coder_feedback.md present at repo root),
append a new block below; do not modify the block above:

### Iteration 2 — YYYY-MM-DD HH:MM
**Triggered by:** coder_feedback.md from Phase 3 Auditor

**Assumptions made:**
-

**Deviations from plan:**
-

**Flagged for Auditor:**
-
-->
