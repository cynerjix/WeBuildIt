---
name: rea-games
description: Reverse-engineer how a game plays (its rules, numbers, order of events) and rebuild that behavior in our Roblox game, with tests that prove the rebuild does what the spec says. Use when the user wants to clone, remake, "rea" or understand how a game works, or picks "Reverse-engineer it" on a reference game. Based on erkamyaman/rea-games (MIT), adapted to Roblox.
---
# rea-games for Roblox

You rebuild a game from what it **does**, never from its art, names or code, and you prove the rebuild matches.
Loop: gather evidence → write `GAME.md` → build pure logic from it → test it → break it on purpose → build the game.
Original workflow and spec format: `upstream/SKILL.md` and `upstream/game-md.md` in this folder (read both).

## 1. Rules first (Planner)
- Clean room: copy BEHAVIOR (rules, timings, numbers), never assets, names, logos, UI art, music, or code. Our game
  gets its own name, look and theme (style-guide). A trademarked name never goes in our game.
- Roblox games can't be opened or recorded by us, so every number is labelled **observed** (seen in evidence,
  with where) or **estimated** (our guess, with why). Never present a guess as observed.
- If the user owns the original or it's open source (its licence allows reuse), say so in GAME.md. If the
  licence is unclear, rebuild the behavior only and say so.

## 2. Evidence (Scout)
Games outside Roblox (Steam, mobile, console) work too: research them with `submit_research(..., not_roblox=true)`
(Codex: `@research <name or link> | <question> | not roblox`) so nothing is looked up on Roblox, and give a store,
wiki or gameplay-video link when you have one. Rebuild the behaviour in Roblox; never its names, art, music or text.
Collect into `vault/research/<game>/evidence.md`, each item with its source:
- the user's screenshots and videos (vault/uploads; videos come as frames, use the timestamps),
- the game's page (description, update log, badges, gamepasses = what's for sale and for how much),
- wikis, DevForum posts, YouTube guides/speedruns (numbers people measured: walk speed, prices, timers, rates).
Measure from frames when you can: count frames between events for timings, read numbers off the UI.

## 3. `vault/research/<game>/GAME.md` (Planner, from the evidence)
Use upstream's section order: Title + Original line, What was recorded (here: what evidence), State that is
compared, Constants (each with observed/estimated + source), Randomness (what's random, what drives it), Order of
operations in one step (one tick / one action, with formulas), Quirks (keep the fun ones), Not modelled and why
it's safe, Coverage, Not covered. Write it so a Scripter could build the rules without ever seeing the original.

## 4. Pure logic + proof (Scripter)
- `src/shared/<Game>Rules.luau`: the rules as plain functions on plain tables. No Instances, no wait/clock,
  no `math.random` inside: time step (`dt`) and an `rng` function are passed in. Studio scripts call it.
- `tests/rea_<game>.luau` (runs headless with `luau`, same gate as tests/game_logic.luau): cases written from
  GAME.md: inputs + a fixed list of random numbers (the "tape") → the exact state expected after each step.
  Cover every item/enemy kind, win, lose, restart, the edges (empty, full, max speed), one step before each ending.
- Comparisons are exact unless GAME.md says why a tolerance is needed and how much.
- **Break it on purpose** three ways (a constant, an off-by-one, a wrong order) and confirm the tests FAIL with a
  value difference each time, then undo. Put the three results in your report. A test that can't fail proves nothing.

## 5. Build and check the real thing
Map/UI/VFX/sound helpers build our own look on top of the rules. Playtester compares the feel against the
evidence (timings in the first minute, difficulty curve). Differences go back into GAME.md as observed numbers.

## Report honestly
What's covered, what's estimated, which tests exist, the 3 break results, what doesn't match yet.

## Open-source browser originals
If the original is an open-source web game, the full upstream pipeline (record with a fake clock and seeded
random, verify frame by frame) is the gold standard, but it needs shell + Node 22 + Playwright. Say so in the
plan and give the owner the commands from `upstream/README.txt`; the team works from the spec meanwhile.
