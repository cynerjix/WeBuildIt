---
name: vfx-flipbooks
description: Use for slashes, hits, magic, explosions or any effect made from custom textures. White-mask textures, 4x4 flipbook sheets, stacked glow/body/core layers, color variants. Technique from YorusDevs.
---
# Layered flipbook VFX (YorusDevs workflow)

He made every effect in his game this way: AI draws the frames, Roblox tints and animates them.

## Textures
- Draw/generate effects as **white shapes on transparent** (a "mask"). Color comes from the emitter's
  Color in Roblox, so one texture gives every color variant (Frost, Ember, Poison...).
- Animated effects = a **flipbook sheet**: 16 frames in a 4x4 grid (or 2x2 / 8x8), square, power of two,
  max 1024 px (512 px with 128 px frames is plenty).
- Keep every frame **≥ 4 px away from its cell edge**. If a frame touches the edge you see a square
  box flicker around the effect in game. This is the #1 bug, check it first.
- No haze/glow baked into the texture background (it shows as a gray square). No empty frames.
- You (the agent) can't generate images. Write the frame-by-frame description and request the sheet
  with `request_asset` (kind texture), e.g. "4x4 flipbook, 16 frames, white slash arc grows in,
  holds, tears apart along the swing, tapered ends, 4 px clear margins, transparent background".

## In Roblox (ParticleEmitter)
- `FlipbookLayout = Grid4x4`, `FlipbookMode = OneShot` for hits, `Loop` for auras,
  `FlipbookFramerate` 20-30, `FlipbookStartRandom` for loops only.
- **Stack 3 emitters from the same sheet**: Glow (big, soft, low transparency), Body (main color),
  Core (small, bright white). Glow behind body behind core (`ZOffset`).
- Low graphics quality: drop the Glow layer first (fill rate). Respect a reduced-flashing setting
  (no random frame jumps).
- Put presets in `src/client/vfx/Presets.luau`: name → layers → texture id + per-variant colors.

## Check
Playtest, trigger the effect, screenshot mid-effect: no square box, layers stacked in the right order,
the hit reads in under 0.5 s, still readable with glow off.
