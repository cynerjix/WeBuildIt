---
name: blender-pipeline
description: Use when building or fixing 3D models, cleaning AI-generated meshes, rigging or animating in Blender through the Blender MCP, then getting the result into Roblox Studio.
---
# Blender pipeline (Blender MCP)

The app gives you Blender tools (server name `blender`, from github.com/ahujasid/mcp-for-blender) if your agent is
listed in `mcp_access.blender`. Only ONE agent uses Blender at a time; the app makes others wait. Keep each job short.

## Tools you'll use
- scene info / object info: see what's in the scene before changing it.
- execute Blender Python code (bpy): build and edit meshes, materials, modifiers, rigs, keyframes, exports.
- viewport screenshot: LOOK at your work after every big step (and send these to the Critic).
- optional generators/libraries if the user enabled them in the addon (Hyper3D Rodin, Hunyuan3D, Sketchfab,
  Poly Haven). Respect licenses; note the source in the blueprint.

## Modeling (with model-blueprints)
1. Start from `vault/blueprints/<Name>.md`. Work in Blender units = studs at scale 1 (export scale fixes it).
2. Build from the numbers (primitives → bevel → boolean/merge), or clean an AI mesh: delete junk, apply transforms,
   fix normals, fill holes, decimate to the triangle budget (ai-3d-model-pipeline).
3. Roblox rules: ≤ 20k triangles per MeshPart (aim far lower), Y-up in Roblox (export with the right axes),
   one material per part where possible, pivot at bottom (props) or grip (tools).
4. Screenshot 4 angles + next to a 2×2×5-stud avatar box for scale. Critic before export.
5. Export FBX to `workspace/models/<Name>.fbx` (+ `<Name>_icon.png` render from one fixed camera).

## Animation (animation-acceptance + critic-loop)
- Use an R15 rig (and R6 if the game allows) built to Roblox proportions; keyframe in Blender, check feet, grip,
  clipping, loops; screenshot key frames for the Critic; export FBX animation to `workspace/models/anims/`.

## Getting it into Roblox
Uploads use the owner's account. The app can do them by itself when auto-upload is on, so always pass `file`:
- Models: `request_asset(kind="model", name, prompt=..., file="models/<Name>.fbx")`.
- Animations: after exporting `models/anims/<Name>.fbx`, ALSO run `scripts/export_anim_json.py` (this skill's
  folder) inside Blender with ARMATURE, OUT=`<full path>/models/anims/<Name>.anim.json`, LOOP and PRIORITY set.
  Add timeline markers in Blender for events (e.g. "Hit"), they become KeyframeMarkers. Then
  `request_asset(kind="animation", name, prompt=..., file="models/anims/<Name>.fbx")`. The app turns the json
  into `<Name>.rbxmx` and uploads it as an Animation. Bone names must match the Roblox rig: R15 part names
  (UpperTorso, RightUpperArm...) for R15 rigs, or the bone names inside the imported skinned mesh.
- The prompt is the fallback if the upload can't run (owner imports it by hand).
When the id arrives, place it / play it on the rig, apply sizes/pivot from the blueprint, playtest, screenshot.
For animations check it really moves the right way (animation-acceptance): if it's mirrored or twisted, say so
in your report so the owner can import that one by hand.
