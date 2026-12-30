# Skills for working on this app

For the developer or AI changing the app, not for the game helpers. Read the SKILL.md you need.

Don't move these into `.claude/skills` in the repo root: the helpers run in `workspace/`, Claude Code also loads skills
from the folders above it, so every helper job would carry them (measured with `tools/token_baseline.py`).

Sources, commits, licences and SHA-256 of every file: `skills-lock.json`.
webapp-testing (anthropics/skills) was checked too but left out: `tools/` already has Playwright scripts.
