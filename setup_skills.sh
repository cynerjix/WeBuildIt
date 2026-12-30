#!/usr/bin/env bash

# Updates bundled skills and installs the ones we can't redistribute (no license in their repos)
# The skills CLI is pinned so a hijacked "latest" can't run on your machine. Bump it on purpose.
SKILLS_CLI="skills@1.10.1"
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/workspace"
npx -y "$SKILLS_CLI" add https://github.com/gamedev-skills/awesome-gamedev-agent-skills --skill roblox-luau --agent claude-code -y
npx -y "$SKILLS_CLI" add nonlooped/roblox-suite --agent claude-code -y
npx -y "$SKILLS_CLI" add brockmartin/roblox-game-skill --agent claude-code -y
npx -y "$SKILLS_CLI" add sentinelcore/roblox-skills --skill roblox-gui --agent claude-code -y
npx -y "$SKILLS_CLI" add sentinelcore/roblox-skills --skill roblox-remote-events --agent claude-code -y
# safety check: anything that looks like malware gets moved to .claude/skills-quarantine (nothing is deleted)
PY="$ROOT/.venv/bin/python"; [ -x "$PY" ] || PY=python3
"$PY" "$ROOT/skillscan.py" "$ROOT/workspace/.claude"
echo Done. Toolchain next: run "rokit install" in the workspace folder.
