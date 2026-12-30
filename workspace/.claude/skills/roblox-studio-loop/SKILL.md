---
name: roblox-studio-loop
description: Use whenever you change a Roblox game through the Studio MCP. The build -> run -> playtest -> read logs -> screenshot -> fix loop, so nothing is called done without being seen working.
---
# Studio MCP verify loop

The Studio MCP lets you do 4 things to the live game. Use all of them, in this order:

1. **Run code live** - run small Luau snippets to inspect state before you change anything
   (`print(#workspace:GetChildren())`, find what already exists, check names/paths).
2. **Make the change** - prefer editing files in `src/` (Rojo syncs them). Only create
   instances directly in Studio for things that aren't code (parts, models, UI layout).
3. **Playtest** - start a playtest, let it run a few seconds, stop it.
4. **Read logs** - read the output. Any red error = not done. Warnings: fix if they're yours.
5. **Screenshot** - for anything visual (models, UI, VFX) take a screenshot and actually look
   at it. Check it matches what was asked.

Repeat 2-5 until clean. Max 5 rounds, then report what's still broken.

## Rules
- Never say "done" without a clean playtest log.
- Don't spam playtests, batch your changes first.
- If the MCP isn't connected, say so plainly and stop. Don't pretend.
- When you report back, include: what changed, playtest result, screenshot taken y/n.
