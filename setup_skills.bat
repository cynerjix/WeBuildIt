@echo off
REM Updates bundled skills and installs the ones we can't redistribute (no license in their repos)
REM The skills CLI is pinned so a hijacked "latest" can't run on your machine. Bump it on purpose.
set SKILLS_CLI=skills@1.10.1
set ROOT=%~dp0
cd /d %ROOT%workspace
call npx -y %SKILLS_CLI% add https://github.com/gamedev-skills/awesome-gamedev-agent-skills --skill roblox-luau --agent claude-code -y
call npx -y %SKILLS_CLI% add nonlooped/roblox-suite --agent claude-code -y
call npx -y %SKILLS_CLI% add brockmartin/roblox-game-skill --agent claude-code -y
call npx -y %SKILLS_CLI% add sentinelcore/roblox-skills --skill roblox-gui --agent claude-code -y
call npx -y %SKILLS_CLI% add sentinelcore/roblox-skills --skill roblox-remote-events --agent claude-code -y
REM safety check: anything that looks like malware gets moved to .claude\skills-quarantine (nothing is deleted)
set PY=%ROOT%.venv\Scripts\python.exe
if not exist "%PY%" set PY=python
"%PY%" "%ROOT%skillscan.py" "%ROOT%workspace\.claude"
echo Done. Toolchain next: run "rokit install" in the workspace folder.
