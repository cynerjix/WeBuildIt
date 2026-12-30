---
name: model-blueprints
description: Use before making ANY 3D model, weapon, prop or building. Write a numeric blueprint from three reference views (hero shot, exploded view, 360 turnaround), then build from the numbers, not by eyeballing images.
---
# Blueprint first, then build

Models built by "looking at a picture" come out the wrong size and shape. Models built from a blueprint match.

## 1. Three reference images (request with request_asset kind "texture", one request per view)
- **Hero shot**: the money angle, 3/4 view, plain background, no effects.
- **Exploded view**: every part pulled apart and labeled (barrel rings, body, grip, core, scope, stock…).
- **360 turnaround**: front, side, back, top, same scale, orthographic look.
Same style line in all three prompts.

In the village's Create panel this is the **Design Spec Method** and it's gated: the Asset Artist draws
refs/hero.svg, refs/turnaround.svg and refs/exploded.svg, the USER approves them (or asks for changes / swaps in a
picture), and only then is the spec written and the model built. Never spec or build unapproved references.

## 2. The blueprint / spec (copy vault/blueprints/_template.md → vault/blueprints/<Name>.md, or spec.md in Create)
The spec answers, in markdown: 1 Overview (one paragraph) · 2 Proportions (L:H:W, every part as % of total length)
· 3 Parts list back to front (shape, size, how it attaches, EXACT counts) · 4 Colours (hex for every material and
glow) · 5 Glow parts (what lights up, how bright) · 6 Moving parts (what pivots/slides/animates) · 7 Conflicts
(where the images disagree, trust the hero). If it's not a number, the builder guesses; guesses are where models break.
For Roblox also:
- Overall size in **studs** (length × height × width) and the size next to an avatar.
- **Exact part counts** (e.g. 3 barrel rings, 2 side vents, 1 energy core).
- Every part: name, primitive or mesh, size, position (offset from the pivot), rotation.
- **Colours as hex** (body, accent, glow) and **materials** (SmoothPlastic, Neon, Glass, Metal).
- **Moving parts and glows**: what spins/slides, speed, which parts are Neon/emit light, VFX attachments.
- Pivot and grip point. Triangle budget if it'll be a mesh.

## 3. Build from the blueprint
- Parts: build in Studio (MCP) exactly to the numbers, group as a Model with PrimaryPart.
- Mesh: hand the blueprint to the ai-3d-model-pipeline (Blender cleanup uses the same numbers).
- Check: screenshot next to an R15 avatar from the same 4 angles as the turnaround. Compare to the refs,
  list differences, fix, repeat. Then send to the Critic (critic-loop).
