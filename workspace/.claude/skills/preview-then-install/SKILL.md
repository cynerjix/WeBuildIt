---
name: preview-then-install
description: Use for weapons, VFX, characters, animations or any visual asset built with code. First build a browser 3D preview with a button per move for the user to review, then write one Luau installer script that recreates it 1:1 in Studio.
---
# Preview first, then install (the sword workflow)

## 1. Preview page: `vault/previews/<Name>.html`
- Put `<meta name="author" content="<your agent id>">` in the head so review feedback comes back to you.
- One self-contained HTML file using three.js from a CDN
  (`https://unpkg.com/three@0.170.0/build/three.module.js` via an importmap). Dark background, orbit camera.
- Build the model from parts that map to Roblox: boxes/cylinders/wedges = Parts, emissive = Neon,
  particles = ParticleEmitter-like sprites (match Rate, Lifetime, Speed, Size, Color, LightEmission).
- A button for every move/state: e.g. Idle, Slash, Advanced 1, Advanced 2, Ultimate, Dash, Block, Dodge,
  Stun, Knock-up, Death. Each plays the motion + its VFX.
- A visible "Copy Roblox installer" button that copies `installers/<Name>.lua` text (fetch it relative).
- Keep numbers in ONE config object at the top so the installer uses the same values.
The app lists previews in 🎨 Assets → 👀 Previews; the user approves or asks for changes.

## 2. Installer: `installers/<Name>.lua`
- One script the user (or the MCP run_code tool) runs in Studio's Command Bar. It builds:
  the Model (Parts/MeshParts with exact sizes, colors, materials), Attachments, ParticleEmitters/Trails/Beams
  with the same settings, a Tool if it's a weapon, and Animation objects with ids from AssetIds (or keyframe
  data it can rebuild).
- Idempotent: deletes the old version first. Puts things in ReplicatedStorage/Assets/<Name>.
- Roblox-safe VFX values: LightEmission 0-1, Rate sane for mobile, Texture ids from AssetIds.
- Code that runs in the game goes in src/ as normal (Rojo); the installer only builds instances.

## 3. Only after approval
Run the installer through the Studio MCP, screenshot in a playtest, then send to the Critic (critic-loop).
