---
name: self-playing-trailer
description: Use for game trailers, store videos and thumbnails. The game plays its own trailer from a scene script (free, repeatable), with a beat grid, shot list, rehearsal pass, and thumbnails taken from real in-game shots. Based on YorusDevs.
---
# Self-playing trailer (YorusDevs workflow)

His first trailer cost nothing: the game plays it by itself, he just records.

## Scene as a script
- Pick the music first, set BPM, and write the trailer on a **beat grid** (bars), not seconds.
- `src/client/scenes/<Name>.luau`: camera keys (CFrame, FOV, easing), actors cloned from templates,
  events (play animation, VFX, sound, move, show/hide) at bar positions, and shots marked
  `trailer`, `thumbnail`, or `test`.
- Print a **shot list** (bar + seconds) to `vault/trailer.md` before building.

## Make every take identical
- Camera and events are pure functions of time, so two runs give the same frames.
- **Rehearsal**: run the whole scene once behind a black screen with sounds off so every asset
  is loaded, then play the real take. Late-loading textures are the #1 ruined take.
- Preload assets, stream around every camera position, reset camera/clones/screen even after errors.

## Recording traps
- Hide Studio UI, the selection box, and the blue focus outline. Hide the HUD unless it's the point.
- Record at 16:9, steady framerate. Follow Roblox's rules for store videos.

## Thumbnails
Take thumbnails **from real in-game shots** (marked `thumbnail`) so they match the game.
Check them at small sizes (256x144, 160x90): still readable? Not stretched?
