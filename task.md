# task.md — YoutubeDownload Upgrade (P0 + P1 + P2)

> **Workflow:** Standard SDLC — Phase 2 (Coder)
> **Assigned to:** `coder` swarm worker (`.agents/rules/sdlc-guardrails.md`)
> **Coder model:** Gemini 4 Hydrogen (High) (gemini-4-hydrogen-high)
> **Source of truth:** `design.md` Sections A and B
> **Status:** `Complete`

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
- **Checkpoint SHA:** `5c66533d429859d51ed9e6061f2dc256fc5c310c` — 2026-12-11 19:44 — invocation 1 — initial

## Setup & Scaffolding
- [x] Create project manifest (`pyproject.toml`), `.gitignore`, and `README.md` consistent with the stack summary in `design.md` Section B.1
- [x] Create components matching the boxes in `design.md` Section B.2 (you choose the internal file layout under `youtube_download/` and `app.py`)
- [x] Install dependencies consistent with the stack summary in `design.md` Section B.1

## Acceptance Tests (Locked — Run Only)
<!-- Written by the Reviewer (Phase 1.5 Standard). Do not create, modify, or delete anything in tests/acceptance/. -->
<!-- Standard: tests/acceptance/smoke/ holds E2E tests that run against staging/local server in Phase 4 — do not run them here. -->
<!-- If a test looks wrong, stop and report it under "Flagged for Auditor" with the test name and clause ID. -->
- [x] Ran the acceptance suite (`pytest tests/acceptance --ignore=tests/acceptance/smoke`) before writing code — all tests FAILING (red)

## Core Implementation
<!-- Implement only what is needed to make the acceptance tests pass. -->
<!-- Respect component and trust boundaries in design.md Section B. Internal HOW is your choice. -->
- [x] URL & Request Validator component (`C-01`, `E-01..E-06`, `INV-01`, `INV-02`)
- [x] FFmpeg Resolver component (`C-02`, `E-07`, `INV-03`)
- [x] Media Downloader Service component (`C-03`, `C-04`, `E-08..E-12`, `INV-04..INV-07`)
- [x] Streamlit UI component (`C-05`, `J-01..J-04`)
- [x] Legacy Script Archival (move `youtubeDownload.py` and `youtubeDownload-V1.py` into `delete/` after verification — never delete directly)
- [x] All acceptance tests (excluding `smoke/`) now PASSING

## Unit Tests
<!-- Unit tests live outside tests/acceptance/ (e.g., tests/unit/). -->
- [x] Write unit tests for URL & Request Validator component
- [x] Write unit tests for FFmpeg Resolver component
- [x] Write unit tests for Media Downloader Service component
- [x] Write unit tests for Streamlit UI component
- [x] All unit tests pass locally

## Checklist Before Handoff to Auditor
- [x] All above tasks checked off
- [x] Linter, type-checker, and SAST (`ruff`, `mypy`, `bandit`) pass with zero findings
- [x] Full acceptance suite (excluding `smoke/`) passes
- [x] Nothing in `tests/acceptance/` created, modified, or deleted
- [x] Component and trust boundaries in code match `design.md` Section B
- [x] Inline security signals from `design.md` Section B.7 addressed
- [x] No hardcoded secrets, credentials, or personal filesystem paths in code
- [x] No debug print/log statements left in production code
- [x] All new/moved files listed in the Coder's final summary

---

## Coder Notes
<!-- The Coder fills this section. APPEND-ONLY: each invocation adds a new Iteration block; prior iterations are part of the audit trail and must not be edited or removed. -->

### Iteration 1 — 2026-12-11 19:52
**Triggered by:** initial invocation

**Assumptions made:**
- Used `enum.StrEnum` for `MediaFormat` and `ErrorCode` (compatible with `str` and `Enum` on Python >=3.11) to satisfy `ruff` rule `UP042`.
- Left pre-existing `.gitignore` intact since it already includes `.venv/`, `downloads/`, `delete/`, `.env`, and `.env.*`.
- Preserved pre-existing `.part` files in `output_dir` during error cleanup so only newly created or matching-stem temporary artifacts are removed.

**Deviations from plan:**
- None.

**Flagged for Auditor:**
- Initial RED baseline confirmed before coding: `pytest tests/acceptance --ignore=tests/acceptance/smoke -q --tb=no` reported `94 failed in 15.72s`.
- Legacy scripts `youtubeDownload.py` and `youtubeDownload-V1.py` were archived into `delete/` (no files deleted directly).
- All dependencies from `design.md` Section B.1 were already present in `E:\Project\YoutubeDownload\.venv`.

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
