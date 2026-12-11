# SDLC Project Configuration

- **Project:** YoutubeDownload
- **Default SDLC Tier:** Standard
- **Preferred Execution Mode:** Autonomous (`auto`)
- **Model Overrides:**
  - `coder` / `coder-*` (Stage 3): `Gemini 4 Hydrogen (High)` (`gemini-4-hydrogen-high`)
  - `publisher` (Stage 6): `Gemini 4 Hydrogen (High)` (`gemini-4-hydrogen-high`)
  - Other gates (`architect`, `reviewer`, `auditor`): inherit coordinator active model
- **Workflow Reminder:** Invoke the `sdlc-swarm` skill (`/sdlc-swarm`) for all new features and bug fixes so work follows the Universal-SDLC Standard tier gates and Antigravity `/swarm` guardrails.
