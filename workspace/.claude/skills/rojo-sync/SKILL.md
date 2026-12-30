---
name: rojo-sync
description: Use when writing Luau code for this project. Code lives as files in src/ and Rojo syncs it into Studio, instead of editing scripts inside Studio.
---
# Rojo workflow

- `default.project.json` maps: `src/server` -> ServerScriptService, `src/client` ->
  StarterPlayer.StarterPlayerScripts, `src/shared` -> ReplicatedStorage.Shared.
- The user runs `rojo serve` and clicks Connect in the Rojo Studio plugin. After that,
  saving a file updates Studio in about a second.
- File names decide the script type:
  `*.server.luau` = Script, `*.client.luau` = LocalScript, `*.luau` = ModuleScript,
  `init.server.luau` makes the folder itself the Script.
- **Edit code in files, not in Studio.** Anything you type into a synced script in Studio gets
  overwritten on the next sync.
- Non-code stuff (parts, models, GUIs built by hand) lives in Studio, not in src/.
- If a change doesn't show up in Studio: check that rojo serve is running. Don't
  "fix" it by pasting code into Studio.
- Check before calling it done: `selene src` and `stylua --check src` if they're installed.
