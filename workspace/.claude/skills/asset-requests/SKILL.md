---
name: asset-requests
description: Use whenever the game needs something you can't make with code or parts - a texture, flipbook, icon, sound, music, 3D model, or animation. Request it from the user with a precise prompt and wait for the asset id.
---
# Requesting assets

You can't run paid AI generators, and uploading to Roblox goes through the owner's account. So for
images, sounds, models and animations:

1. Call `request_asset(kind, name, prompt, notes, file)`:
   - kind: texture | flipbook | icon | sound | music | model | animation | decal
   - name: the key it will have in AssetIds (PascalCase, e.g. SlashSheet, CoinPickup)
   - prompt: ready to paste into an AI generator, with style line, size, frames, length, budget
   - notes: where it's used and how it'll be checked
   - file: if YOU already made the file (Blender FBX export, a PNG, an OGG), give its path in the game
     folder, e.g. `models/Dog_rigged.fbx`. When the owner turned on auto-upload, the app uploads it to
     their Roblox account by itself and messages you the id. Uploads take: Model .fbx/.glb/.gltf/.rbxm,
     Decal .png/.jpg/.bmp/.tga, Audio .mp3/.ogg/.wav/.flac, Video .mp4/.mov, Animation .rbxm/.rbxmx,
     or a Blender .fbx animation WITH its .anim.json next to it (blender-pipeline: export_anim_json.py).
2. Build everything else with a placeholder: `AssetIds.SlashSheet or "rbxassetid://0"` and make the
   code survive a missing id.
3. When the user pastes the id in the Assets panel, it lands in `src/shared/config/AssetIds.luau`
   and you get a message. Then wire it in, playtest, screenshot.
