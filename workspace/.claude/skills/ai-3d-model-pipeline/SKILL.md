---
name: ai-3d-model-pipeline
description: Use when the game needs custom 3D models (weapons, props, buildings, pets) made with AI image-to-3D tools and cleaned up for Roblox. Based on YorusDevs making 232 models for one game.
---
# AI 3D models for Roblox (YorusDevs workflow)

YorusDevs made 232 models for one game: AI image → AI 3D → one cleanup script → Roblox.

## 1. Reference images (you write these, the user generates them)
- One clean reference **per part/item**, plain background, **no effects** (no glow, smoke, sparks:
  the 3D tool turns them into geometry junk). Front 3/4 view, whole object in frame.
- Same style line in every prompt so the set matches.
- Write them as `request_asset` kind `model` with the prompt + target size in studs + triangle budget.

## 2. Limits before generating
- Set a **face/triangle budget** per model (props 1-3k, weapons 1.5-4k, hero items up to ~10k).
  Roblox MeshParts cap at 20k triangles and dense meshes kill mobile.
- **Dry run first**: list every model, its budget, size and cost, get the user's OK, then generate.

## 3. What always comes out wrong (check every model)
- Lying down / facing the wrong way / wrong axis (Blender Z-up vs Roblox Y-up).
- Wrong scale. Extra junk parts (a scabbard, a floor plane). Holes in the mesh. Way too dense.
- Pivot in a weird spot. No grip point for held items.

## 4. One script for every model
Same cleanup for all of them (in Blender, by the user or a Blender MCP): import → delete extras →
apply transforms → rotate to Roblox axes → scale to studs → fill holes → decimate to budget →
set pivot (bottom for props, grip for tools) → export FBX → render a transparent icon from one
fixed camera (icons all match). Keep a list of done models so reruns skip them.

## 5. In Roblox
- Import with the 3D Importer. Check size, pivot, and that a held item sits in the hand
  (RigidConstraint from RightGripAttachment to a `Grip` Attachment).
- Track everything in `src/shared/config/Models.luau` (name → asset id, size, pivot, grip).
- Screenshot each new model next to an avatar for scale.
