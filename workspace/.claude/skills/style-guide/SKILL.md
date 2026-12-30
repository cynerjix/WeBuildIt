---
name: style-guide
description: Use before making anything players see (models, UI, VFX, sound, lighting) and when reviewing visual work. The style guide keeps work from different agents looking like one game.
---
# One game, one look

The rules live in `vault/design/style-guide.md`. It wins over your own taste.

## Asset Artist: write it (round 1)
- Fill every section: mood line, 2-4 references (what to take from each), color table with hex codes,
  allowed materials, max 2 fonts, UI kit (corners, stroke, button sizes, panel behaviour), model detail level,
  VFX intensity, sound mood, a "Never" list. Use the user's uploaded images if there are any.
- Also save the machine-readable part as `vault/style.json`, e.g.
  `{"colors": ["#1d3557", "#f1faee", "#e63946"], "materials": ["SmoothPlastic", "Wood", "Neon"]}`
  (optional limits: `max_parts`, `max_lights`, `max_particle_rate`). The automatic Studio quality check then flags
  parts in other colors/materials after every building job, for free.
- Make one sample screen (a mock UI panel + a small scene) that follows it, screenshot it, send it to the
  critic, then set `status: approved`. Until then builders use plain placeholders.

## Everyone who builds
- Read the guide first. Use only its colors (exact hex), fonts and materials.
- Something you need isn't covered? Don't invent it: ask the artist (assign_task) to add it to the guide.

## Critic: enforce it
- Any color, font, material, corner/stroke style or effect intensity that isn't in the guide is a MUST-FIX.
  Quote the guide line it breaks.
- Use the quality audit's `style` section (fonts, UI colors, part colors, materials in use) to catch
  stray fonts and colors across the whole place, not just the screenshot you were sent.
