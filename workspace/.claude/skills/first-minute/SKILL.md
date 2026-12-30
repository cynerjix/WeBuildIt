---
name: first-minute
description: Use when planning, building or testing what a brand-new player experiences in their first 60 seconds (FTUE / onboarding). Planner writes it, builders follow it, Playtester times it.
---
# The first minute

Most Roblox players decide within a minute whether to stay. The plan for that minute lives in
`vault/design/first-minute.md` (a second-by-second table + rules). Treat it like a spec.

## Planner: write it
- Fill the table from 0s to 60s: what they see, what guides them (arrow/glow/beam/short text), reward, owner.
- Hard rules: an action within 5s without reading, first reward before 15s, first upgrade before 60s,
  next goal visible by 60s, ≤6 words per instruction, no shop/gamepass prompt in the first minute.
- Every row needs an owner, and the plan needs a task for each row's owner. Set `status: planned`.

## Builders: follow it
- Build the guidance you own (arrow, glow, beam, tutorial text, reward pop, sound). Placeholders are fine
  but the guidance must exist. Don't add anything that interrupts the first minute.

## Playtester: time it (every round)
1. Fresh data: new player (clear the profile or use a new test account / `Profile` reset if available).
2. Start a playtest. Note the clock when you spawn. Screenshot at 0, 5, 15, 30, 45, 60s.
3. Play like a 12 year old who can't read English well: follow only what's on screen.
4. Record: time of first action, first reward, first upgrade, when you saw the next goal, and every moment
   you didn't know what to do (with the second it happened + screenshot).
5. PASS only if all four hit their times and nothing confused you for more than 3 seconds.
6. Update the "Last timed test" block in first-minute.md and write details in vault/playtests/<date>.md.
   For each FIX, assign_task the row's owner with the exact change.
