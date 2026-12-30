---
name: roblox-visual-refs
description: Look at real Roblox references before designing, starting with the owner's approved pictures that set the quality bar. Searches the village's roblox-ai library (2,500 checked pictures: UI styles, HUDs, shops, icons, thumbnails, models, rig sheets, VFX, animation poses, Roblox docs), 2,180 CC0 sound effects and 2,000 CC0 3D models. Use BEFORE designing any GUI, icon, thumbnail, logo, effect or picking a sound.
---

# Roblox visual references

The village keeps a checked copy of github.com/isaiahagi/roblox-ai. You reach it with two tools:

- `find_references(query, kind?, collection?)`: search by what you need ("pet shop", "settings menu", "damage numbers",
  "hit spark", "simulator thumbnail", "coin pickup"). kind: image | audio | video.
- `use_reference(path)`: an image is copied into `vault/refs/`; then **Read that file** to actually look at it.
  A CC0 sound (`sfx/cc0-audio/...`) with a `name` is saved to `audio/<name>` and queued for upload.

If the tools say the library isn't set up, carry on without it and don't ask the user about it.

## The quality bar (owner approved)

`find_references` puts pictures marked **OWNER APPROVED** first, with what makes each one good. `collection: approved` lists all.
- Look at one or two that fit your job before you start. Your result has to look as finished as they do.
- For UI, his favourites are the most detailed ones: art in every slot, layered panels, rarity colours, a header that breaks its frame.
- Before you hand work in, put your screenshot next to the approved one. Plain boxes, empty slots, default fonts or missing icons
  next to it = not done yet.
- When you search the web or GitHub for more references, only keep ones at this level. Skip plain, unfinished or unclear-license ones.
- Match the level, never the picture: own layout, own art, this game's colours.

## Free 3D models (CC0)

`find_references(query, kind="model")` finds low-poly props, characters, buildings and vehicles (KayKit, Quaternius).
`use_reference(path)` saves the .glb to `vault/models/`. Good for blockouts and filler props: match scale (1 unit is not always
1 stud), recolour to the style guide, check triangles against the perf budget. Hero pieces are still built for this game.

## How to use it well

1. Search 2-3 phrasings. Folder names carry meaning: `ui-styles/` and `style-refs/` are curated looks,
   `visual-refs/studs-ui/` is stud-style simulator UI, `game-refs/<genre>/` is thumbnails per genre, `model-refs/` finished models and
   rig sheets, `vfx/` effects, `animations/` and `motion-references/` poses and motion, `roblox-docs/` how Studio features look.
2. Look at 3-6 images. Write down what you take from each: layout, spacing, outline thickness, corner radius,
   colour palette, font weight, hierarchy (what reads first), button size on phone.
3. Build an ORIGINAL version in this game's style guide (`style-guide.md` wins over any reference).
4. In your note or plan, say which references you used (paths) and what you took from each.

## Rights (non-negotiable)

- Images are references only: never copy a logo, character, thumbnail or artwork 1:1, and never upload them.
- Only sounds under `sfx/cc0-audio/` are free (CC0) to put in the game. Other files: inspiration only.

## Sounds

Search with kind audio ("button click", "coin pickup", "level up", "whoosh"). Keep UI clicks short (under 0.3 s) and
quiet; reward sounds can be brighter. Write the chosen path next to the sound's name in `vault/sounds.md`.
