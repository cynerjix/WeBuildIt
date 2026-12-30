"""Make library/cloud/files.jsonl.gz: the list of pictures, sounds and 3D models the app can fetch from GitHub one at a time.

    python tools/build_cloud_list.py --src /path/to/clones     (clones only need `git clone --filter=blob:none`)

Every file is listed with its git blob id at one checked commit. cloud.py refuses a download whose bytes don't match that id,
so nobody can swap a file later. Only refresh a commit after scanning it again.
"""
import argparse
import gzip
import json
import re
import io
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import refs  # noqa: E402

KAY = {"KayKit-Character-Pack-Adventures-1.0": "adventurers", "KayKit-Character-Pack-Skeletons-1.0": "skeletons",
       "KayKit-City-Builder-Bits-1.0": "city", "KayKit-Dungeon-Remastered-1.0": "dungeon", "KayKit-Furniture-Bits-1.0": "furniture",
       "KayKit-Halloween-Bits-1.0": "halloween", "KayKit-Restaurant-Bits-1.0": "restaurant", "KayKit-Space-Base-Bits-1.0": "space-base"}
QUAT_SKIP = {"buildings_pack_3", "modular_medieval_buildings_pack",      # not in that repo's license table
             "ultimate_space_pack"}      # packed with Draco, which Studio can't import

# Clean-up of the roblox-ai pictures (28 Dec 2026, every file measured and samples looked at). Left out:
# 6,000 numbered game icons/thumbnails (no searchable name, 256 px, other people's characters), 709 asset-store ads, mockups with
# plain circles for icons, sprite sheets, Studio menu screenshots. tools/cloud_left_out.txt adds single files: tiny, blank, copies, too quiet.
REFS_SKIP = re.compile(r"^game-refs/game-(icons|thumbnails)/|^previews/|^cutscenes/|^vfx/|^style-refs/.*/(mockup|sheet)-|"
                       r"^roblox-docs/(?!ui/|lighting-and-effects/|animation/|art/|modeling/|engine-api/|avatar-anatomy/|physics/|game-design/|environment/)")
LEFT_OUT = set((ROOT / "tools" / "cloud_left_out.txt").read_text(encoding="utf-8").split("\n"))
# more pictures from the sources the owner liked: (source, which files, name of the folder in the library)
MORE = [("proskills", r"^images/(ui-|dragon\.jpg)", "ui-styles/fantasy-rpg-pro-skills"), ("lazyvfx", r"^docs/(beats|before-after|layers)", "vfx/lazyboy-explained"),
        ("mobileui", r"^images/", "ui-styles/phone-overlap-before-after"), ("importkit", r"^docs/firetruck", "model-refs/blender-to-studio-before-after"),
        ("vfxstd", r"assets/reference/(layers|fault|property|rotation)", "vfx/standard-explained"), ("vfxstd", r"assets/textures/", "vfx-textures"),
        ("evann", r"^docs/images/(?!showcase|top-donators)", "ui-styles/ui-kits-evann"), ("studui", r"^assets/screenshots/(0|1)", "ui-styles/stud-ui-clean"),
        ("rbxui", r"^ejemplos/renders/", "ui-styles/rbx-ui-studio"), ("momentum", r"^pics/.*jpg$", "ui-styles/momentum"),
        ("lihfolk", r"45 Procedural Blender Assets/images/(?!.*(silhouette|dash|vfx))|14 3D Modeling/images/", "model-refs/lihfolk"),
        ("lihfolk", r"19 Concept Sheets/Rig Sheets/", "model-refs/rig-sheets"), ("lihfolk", r"45 Procedural Blender Assets/images/.*(dash|vfx)", "vfx/lihfolk"),
        ("kanz", r"^docs/showcase/(explosion|ground|light|slash|energy)", "vfx/kanzerog"),
        ("hydra", r"^06 Attachments/medieval-last-stand/(vfx|pass\d-.*(vfx|hits|arcs|charge))", "vfx/medieval-game"),
        ("hydra", r"^06 Attachments/medieval-last-stand/(anim|pass\d-.*poses)", "animations/medieval-game"),
        ("hydra", r"^06 Attachments/(medieval-last-stand/(ui-fit-(lobby|match)|game-)|shear-the-sheep/review/phone/ui|shear-the-sheep/ui/store-icons/overview)", "ui-styles/shipped-games"),
        ("hydra", r"^06 Attachments/(alexandria/(landmark_|cars_v3|bikes_v4)|shear-the-sheep/review/final/(farm|pasture|sheep))", "model-refs/shipped-games")]

U, M, A = "ui", "model", "animation"
_e, _h, _l = "docs/images/", "06 Attachments/", "LihFolk Vault V2/45 Procedural Blender Assets/images/"
_k = "addons/kaykit_"
_v, _s3, _s4 = "skills/roblox-vfx/assets/reference/", "skills/roblox-3d-model/exemples/apercus/", "skills/roblox-stud/exemples/apercus/"
_g = "examples/guofeng-card-rpg/assets/pages/"
# Neo's picks (28 Dec 2026). id, name, area, level (2 = his favourites), source, file, what makes it good
PICKS = [
    ("U1", "Daily rewards, simulator", U, 1, "momentum", "pics/daily.jpg", "Seven big day cards, claimed/locked states readable at a glance, day 7 is larger and rainbow."),
    ("U2", "Spin shop, simulator", U, 1, "momentum", "pics/shop.jpg", "One hero offer with odds and a timer on top, passes below, thick header with an icon breaking the edge."),
    ("U3", "Lucky wheel", U, 1, "momentum", "pics/wheel.jpg", "Wheel fills the screen, free-spin timer above, one main button, price buttons in a row below."),
    ("U4", "Stud buttons", U, 1, "momentum", "pics/buttons.jpg", "Stud texture, glass streak, thick dark outline, icon left of outlined text, same button in three sizes."),
    ("U5", "Daily rewards, stud", U, 1, "studui", "assets/screenshots/06-daily-rewards.jpg", "Card colour rises with value (blue, purple, orange, rainbow), one state label per card."),
    ("U6", "Season pass", U, 1, "studui", "assets/screenshots/08-season-pass.jpg", "Free and premium rows share columns, level bar at the bottom, claim and skip side by side."),
    ("U7", "Rebirth", U, 1, "studui", "assets/screenshots/07-rebirth.jpg", "Before and after with an arrow, requirement bar, one green action and one paid skip."),
    ("U8", "Restock shop and HUD", U, 1, "studui", "assets/screenshots/02-nest-shop-window.jpg", "Rows with picture, rarity colour, stock and two price buttons; HUD stays on the left edge."),
    ("U9", "Holiday shop", U, 2, "evann", _e + "christmas-shop.jpg", "The window IS a market stall: awning, lights, shelves; painted item icons in every slot, price pill under each, sale tags."),
    ("U10", "Unit collection", U, 2, "evann", _e + "sakura-units.jpg", "Portrait art in every card, rarity frame and glow, class tabs, big detail panel with stat bars and one green action."),
    ("U11", "Summon banner", U, 2, "evann", _e + "sakura-summon.jpg", "Wide painted banner, featured items row, pity progress bar, drop rates button, x1 and x10 with cost inside."),
    ("U12", "Admin panel", U, 2, "evann", _e + "admin-panel.jpg", "Icon sidebar, coloured stat tiles, two rows of big action tiles, crown breaking out of the header. Picture only: never use this kit's file."),
    ("U13", "Collection index", U, 2, "rbxui", "ejemplos/renders/collection-index.png", "Gradient location tabs, rarity-coloured frames, silhouettes for unknown items, detail card with odds and mutations."),
    ("U14", "Crafting", U, 2, "rbxui", "ejemplos/renders/crafting-bench.png", "Tiers in labelled rows, locked items dimmed, selected item gold, right panel says exactly what is missing."),
    ("U15", "Tabbed shop", U, 2, "hydra", _h + "shear-the-sheep/review/phone/ui13_RobuxStore_More.jpg", "Grey metal header, stud tabs, big outlined icons over a see-through dark panel, price or Browse on every card."),
    ("U16", "Pickaxe HUD", U, 2, "hydra", _h + "scripts/ui/pickaxe-hud/studio_result.jpg", "Themed frame (pickaxes and crystals grow out of the bar), painted menu icons, offers on the right, middle of the screen free."),
    ("M1", "Knight", M, 1, "kay:adventurers", _k + "character_pack_adventures/Samples/knight.png", "Big head, chunky hands and boots, three or four flat colours, soft bevels, weapons in the same proportions."),
    ("M2", "Mage", M, 1, "kay:adventurers", _k + "character_pack_adventures/Samples/mage.png", "One oversized shape (the hat) sells the role; clear silhouette from the back too."),
    ("M3", "Barbarian", M, 1, "kay:adventurers", _k + "character_pack_adventures/Samples/barbarian.png", "Role readable from outline alone: bear hood, cape, wide axe."),
    ("M4", "Skeleton warrior", M, 1, "kay:skeletons", _k + "character_pack_skeletons/Samples/warrior.png", "Same body plan as the heroes, glowing eyes as the one bright accent."),
    ("M5", "Dungeon treasure room", M, 1, "kay:dungeon", _k + "dungeon_remastered/Samples/dungeon_remastered_sample4.png", "Modular walls, props in clusters of three sizes, gold as the only bright colour leading the eye."),
    ("M6", "Graveyard", M, 1, "kay:halloween", _k + "halloween_bits/sample.png", "Uneven tiles, grey base with orange accents, one landmark building, fences frame the path."),
    ("M7", "Restaurant", M, 1, "kay:restaurant", _k + "restaurant_bits/sample.png", "Checker floor and two wall colours, rounded edges, every station recognisable by shape."),
    ("M8", "Furniture", M, 1, "kay:furniture", _k + "furniture_bits/sample.png", "Thick soft shapes, three colour families, nothing thinner than a hand."),
    ("M9", "City blocks", M, 1, "kay:city", _k + "city_builder_bits/sample.png", "Same building height rhythm with varied colours, awnings and roof props break up flat boxes."),
    ("M10", "Space base", M, 1, "kay:space-base", _k + "space_base_bits/sample.png", "White modules against orange ground, repeated round shapes, red and yellow only as accents."),
    ("M11", "Shop stand", M, 1, "lihfolk", _l + "p45_shop_stand.png", "Striped awning with scallops, crossed planks, sign with depth, goods on the counter, barrel to the side."),
    ("M12", "Log cabin", M, 1, "lihfolk", _l + "p45_log_cabin.png", "Real round logs with crossed corners, warm windows against cold snow, porch and chimney break the box."),
    ("M13", "Low-poly trees", M, 1, "lihfolk", _l + "p45_low_poly_trees.png", "Clean facets, three different silhouettes, trunk visible, two or three greens only."),
    ("M14", "Cute chicken", M, 1, "lihfolk", _l + "p45_chibi_chicken.png", "One round body, eyes with two highlights, blush, tiny wings and feet, stands on a small base."),
    ("M15", "Glowing owl", M, 1, "lihfolk", _l + "p45_void_owl_front.png", "Layered feathers in rows, neon edges only on tips and eyes, wide readable pose."),
    ("M16", "Portal gate", M, 1, "lihfolk", _l + "p45_celestial_gate.png", "Ring with carved runes, swirl inside, crystals of different sizes, steps lead in, two pillars frame it."),
    ("M17", "Bear, rough to finished", M, 1, "vynox", "docs/img/before_after.jpg", "Big planar facets that follow the muscles, face kept most detailed, 6 flat colours."),
    ("M18", "Bear, split into parts", M, 1, "vynox", "docs/img/parts.jpg", "One mesh per colour or moving part (body, claws, eyes, teeth, tongue, nose), so Studio can recolour each."),
    ("M19", "T-rex", M, 1, "quat", "docs/marketing/screenshots/dinosaurs-trex-sidebar.jpg", "Few large facets, lighter belly, teeth and claws as the only small detail."),
    ("M20", "Mech", M, 1, "quat", "docs/marketing/screenshots/mech-pack.jpg", "Painted wear at the edges, hazard stripes, joints visible so it can move."),
    ("M21", "Radio", M, 1, "el4", "docs/comparison/media/game-1-skills.webp", "Rounded box with a bevel on every edge, two main colours plus a metal accent, knobs and screws have depth."),
    # second round (28 Dec 2026): "add the stars"
    ("U17", "3D egg shop", U, 1, "menus3d", "pics/shop.png", "The whole window tilts in 3D; one hero egg with odds and a timer, price buttons in a row, close button on its own layer. Built with the immersive-ui skill."),
    ("U18", "3D merchant", U, 1, "menus3d", "pics/merchant.png", "Header breaks out of the frame, restock timer beside it, same card for every item with rarity colour and one green button."),
    ("U19", "3D daily rewards", U, 1, "menus3d", "pics/daily.png", "Stud tiles in two rows, today outlined, day 7 gold, one claim button hanging off the bottom edge."),
    ("U20", "3D pet index", U, 1, "menus3d", "pics/index.png", "Black silhouettes for missing pets, rarity-coloured tiles, big detail card right, progress bar under the grid."),
    ("U21", "3D pets drawer", U, 1, "menus3d", "pics/pets.png", "Slides in from the side: six rarity tiles, equipped badge in the corner, Equip Best below the frame."),
    ("U27", "Moon palace home, fantasy", U, 1, "fantasy", "examples/moon-palace-rpg/assets/pages/home-v1.png", "One painted scene, round framed icons on both edges, one big medallion button in the middle. Take the framing and ornament, not the character."),
    ("U28", "Hero home, fantasy", U, 1, "fantasy", _g + "home-v1.png", "Hero in the middle, currencies on top, icons at the edges, one wide gold button, five-tab bar with painted icons."),
    ("U29", "Card battle, fantasy", U, 1, "fantasy", _g + "battle-v1.png", "Enemies red-framed on top, yours below, active card glows gold, round skill buttons with cost under each."),
    ("U30", "Summon, fantasy", U, 1, "fantasy", _g + "gacha-v1.png", "One glowing object on a stage, pity counter and drop rates shown, x1 and x10 side by side with cost."),
    ("U31", "Item shop, fantasy", U, 1, "fantasy", _g + "shop-v1.png", "Painted item in every card, price plate attached under it, ornament only on frame corners, tabs down the left."),
    ("U32", "Bag, fantasy", U, 1, "fantasy", _g + "bag-v1.png", "Even grid with counts, selected slot gold, paper scroll on the right explains the item with sell and use."),
    ("U33", "Team setup, fantasy", U, 1, "fantasy", _g + "formation-v1.png", "Front and back row as two framed groups, bench on the right, total power on top, one gold save button."),
    ("U34", "Button and icon parts, fantasy", U, 1, "fantasy", "examples/guofeng-card-rpg/assets/sprites/home-ui-sheet.png", "The same button in three states and round icon frames as separate see-through pieces: make UI art this way."),
    ("M23", "One village kit, six styles", M, 1, "packsmith", "docs/themes.jpg", "Same tile size and shapes, only palette and roof change per theme; each set has one tall landmark and water."),
    ("M24", "Lumber camp kit", M, 1, "packsmith", "docs/lumbercamp-sheet.png", "What a complete kit needs: ground tiles, two or three variants per prop, same bevel and colours everywhere."),
    ("M42", "Harbour from a photo", M, 1, "packsmith", "docs/lofoten-from-photo.jpg", "How to turn a photo into blocks: keep roof angle, spacing and three colours, drop the rest."),
    ("M25", "Animated monsters", M, 1, "ichoris", "Creature-preview.png", "Ten outlines you can tell apart in black; planar facets, muted body with one accent. The models are in models/ichoris."),
    ("M47", "Pirate cove", M, 1, "polyfork", "covers/pirate-cove-2ebea4.jpg", "Ship as landmark, dock leads the eye to it, props in clusters, flat two-tone water."),
    ("M48", "Medieval Japan", M, 1, "polyfork", "covers/medieval-japan-cb01ad.jpg", "Castle on the highest corner, stream and paths split the map into areas, dark roofs tie it together."),
    ("M49", "Coral reef", M, 1, "polyfork", "covers/coral-reef-a7128a.jpg", "Orange coral against teal water, large coral in front, small fish and wreck far away for depth."),
    ("M50", "Dragon lair", M, 1, "polyfork", "covers/dragons-lair-dark-dragon-782570.jpg", "Brown bowl keeps the eye on the bright dragons, each with its own colour and element on the floor."),
    ("M51", "Halloween town", M, 1, "polyfork", "covers/halloween-night-46ade4.jpg", "Orange trees repeat across the map, one dark mansion as landmark, road makes the route clear."),
    ("M52", "Dungeon crypt", M, 1, "polyfork", "covers/dungeon-crypt-c27d93.jpg", "Rooms on different heights joined by a bridge, grey stone, torches as the only warm light."),
    ("M53", "Medieval village", M, 1, "polyfork", "covers/medieval-village-kit-ca0b43.jpg", "Timber frames, well and market in the open middle, uneven path stones, windmill behind."),
    ("M54", "Mars base", M, 1, "polyfork", "covers/space-base-kit-cf65de.jpg", "White and grey modules with an orange line on every edge, landing pad as centre."),
    ("M55", "Cozy farm", M, 1, "polyfork", "covers/cozy-farm-cc979f.jpg", "Fences make rooms outdoors, round faceted trees, small red and yellow accents."),
    ("M56", "Insect world", M, 1, "polyfork", "covers/insect-world-e44b9f.jpg", "Everyday things made huge (pot, matchbox, bottle cap) tell the scale without words."),
    ("M57", "Greek myths", M, 1, "polyfork", "covers/myths-of-olympus-d03622.jpg", "Three levels: sea, city, temple on clouds; the goal is visible from the start."),
    ("M58", "Christmas village", M, 1, "polyfork", "covers/christmas-village-fbc27a.jpg", "Red houses on white snow, tree in the middle, rail loop ties all areas together."),
    ("M59", "Japanese street", M, 1, "polyfork", "covers/japanese-suburban-city-street-baa482.jpg", "Grey street with pink trees only, wires and poles add detail for few triangles."),
    ("M60", "Dinosaur valley", M, 1, "polyfork", "covers/prehistoric-valley-8638dc.jpg", "Volcano as landmark, river guides the walk, a different animal in every area."),
    # third round (29 Dec 2026): all of vault 1 is the STANDARD for effects and animation (level 2), vault 3 for stud models
    ("A7", "Six anime effects", A, 2, "vfxstd", "docs/preview.jpg", "THE STANDARD. Black heart inside a bright shape, one vivid colour that covers more than the white, one hero drawing per beat."),
    ("A8", "Crimson slash sweep", A, 2, "vfxstd", _v + "example_CrimsonSweep.jpg", "Full size on its first frame, thick crescent with black back, then it tears into strokes instead of fading; over in 0.7 s."),
    ("A9", "Void barrage hits, night", A, 2, "vfxstd", _v + "example_VoidBarrage_timeline.jpg", "Quiet charge, five hits 0.15 to 0.23 s apart, each with a new shape and angle, biggest one last."),
    ("A10", "Void barrage hits, day", A, 2, "vfxstd", _v + "example_VoidBarrage_daylight.jpg", "Same effect still reads against a bright sky, because the core is black and the body is saturated."),
    ("A11", "Skyfall pillar beam ultimate", A, 2, "vfxstd", _v + "example_Skyfall_timeline.jpg", "Meteor falls, one ink impact frame, then the pillar with rings on the floor; the ending breaks up."),
    ("A12", "Power aura fire", A, 2, "vfxstd", _v + "example_PowerAura.jpg", "Drawn flames and a ring of brush strokes round the feet, character stays visible, dies from the bottom up."),
    ("A13", "Golden hatch pet reveal", A, 2, "vfxstd", _v + "example_GoldenHatch.jpg", "Small quiet ring first, then a flower bursts at full size in pink and gold, then petals fly out."),
    ("A14", "Comet projectile", A, 2, "vfxstd", _v + "comet.jpg", "Anything that flies has a head, a ribbon, two braided trails and an after-line, never one lonely beam."),
    ("A15", "Impact frames, day", A, 2, "vfxstd", _v + "impact_frames_day_map.jpg", "Eight styles, 0.10 to 0.12 s, one per combo, the world stays visible. Offer reduced flashes."),
    ("A16", "Impact frames, dark", A, 2, "vfxstd", _v + "impact_frames_dark_map.jpg", "The same eight on a dark map: ink, negative and red still read."),
    ("A17", "Rings and shockwaves", A, 2, "vfxstd", _v + "rings.jpg", "Drawn brush strokes, 85% of the size in the first fifth, then torn arc by arc. Never a plain circle that grows and fades."),
    ("A18", "Effect texture library", A, 1, "vfxstd", _v + "texture_library.jpg", "White hand-drawn shapes cut into back, body and hot layers. add_vfx_kit fetches the ones you name."),
    ("M61", "Seed shop", M, 1, "skidder", _s3 + "boutique_seeds_34.png", "Oversized leaf on the roof tells the story, thick beams, scalloped awning, goods in front, stone feet."),
    ("M62", "Seed shop at player height", M, 1, "skidder", _s3 + "boutique_seeds_joueur.png", "Counter at chest height of a 5.5-stud avatar, sign readable from the path."),
    ("M63", "Apple tree", M, 1, "skidder", _s3 + "pommier_34.png", "Crown made of big rounded cubes in three greens, roots spread, a few large apples."),
    ("M64", "Apple tree at player height", M, 1, "skidder", _s3 + "pommier_joueur.png", "Branches visible under the crown, so it isn't a ball on a stick."),
    ("M65", "Bench", M, 1, "skidder", _s3 + "banc_34.png", "Chunky planks with bevels and visible bolts, one small leaf as signature."),
    ("M66", "Bench inside Roblox", M, 1, "skidder", _s3 + "banc_dans_roblox.jpg", "How the same model looks in the game: colours a bit brighter, bevels still catch light."),
    ("M67", "Farm tycoon map", M, 1, "skidder", "skills/roblox-map/references/versions/PLANCHE_MAP_B.jpg", "Plots like cake slices round one plaza, landmark in the middle, cliffs and waterfall close the edge."),
    ("M68", "Stud barn", M, 1, "skidder", _s4 + "studio_grange.jpg", "Studs only on big flat faces, cream trim on every edge, warm light inside."),
    ("M69", "Stud patterns", M, 1, "skidder", _s4 + "studio_motifs.jpg", "Which stud size goes on which surface: walls, floor, cliff, blocks."),
    ("M70", "Stud terrain", M, 1, "skidder", _s4 + "studio_scene_damier.jpg", "Two-green checker floor, stepped earth plates with grass hanging over the edge."),
    ("M71", "Stud shop", M, 1, "skidder", _s4 + "boutique_stud.jpg", "The same seed shop with studs in the roof tiles: detail from pattern, not from more parts."),
    ("M72", "Stud cow", M, 1, "skidder", _s4 + "vache_stud.jpg", "Big head, two-highlight eyes, blocky body with stud texture, bell as the one bright spot."),
    # fourth round (29 Dec 2026): "add everything". Vault 1 stays the only level 2 for effects
    ("A19", "Lightning and rising crystals", A, 1, "waku", "media/vfx-preview.gif", "Charge ring first, white-out at the strike, coloured blocks rise in a wave from the centre. Code: add_vfx_kit wakuVFX."),
    ("A20", "Aura, energy beam and ghost dash", A, 1, "waku", "media/set-2-preview.gif", "Beam gathers in the hands before it fires; core, sheath and spiral strands; the dash leaves sharp copies of the real pose."),
    ("A21", "Portal, shield and ground quake", A, 1, "waku", "media/set-3-preview.gif", "Shield lines draw over a dome before it glows; portal burns in from two sparks; quake cracks race outward."),
    ("A22", "Dragon flying wing flap", A, 1, "proskills", "images/dragon-flies.gif", "Body rises on the down-stroke, wing tips trail the shoulders, neck and tail follow late, head stays on target."),
    ("A23", "Knight sword strike combo", A, 1, "proskills", "images/knight-strike.gif", "Long wind-up behind the head, hips turn before the arm, blade passes fast, weight ends low on the front leg."),
    ("A24", "Pillar ultimate", A, 1, "lazyvfx", "docs/pillar.gif", "Ring on the floor warns first, white core with cyan and pink edges, dark stage keeps it readable."),
    ("A25", "Flame aura on character", A, 1, "flame", "docs/media/aura.gif", "Dark red flames behind, orange in the middle, yellow core on the chest; works on a very bright map."),
    ("A26", "Fireball explosion", A, 1, "flame", "docs/media/fireball.gif", "0.22 s charge at the hand, arc with a tail, fire dome with rays, then scorched cracked floor."),
    ("A27", "Fire tornado", A, 1, "flame", "docs/media/inferno.gif", "Glowing ring marks the spot, narrow spiral that flares at the top, ribbons plus embers."),
    ("A28", "Fire slash", A, 1, "glowvfx", "examples/slash_fire_preview.gif", "Shown on dark and light: check every effect on both."),
    ("A29", "Fire hit burst", A, 1, "glowvfx", "examples/impact_fire_preview.gif", "Solid star first, then it splits into separate licks that fly out."),
    ("A30", "Punch cross R15", A, 1, "r15anim", "examples/punch_cross.gif", "Rear hip and foot drive the punch, other hand guards, quick return. Pose timing only, plain rig."),
    ("A31", "Crescent slash glow", A, 1, "easyvfx", "docs/hero/slash_v4.gif", "Crescent cools from white to orange as it breaks. Rendered outside Roblox: a guide for timing, not for looks."),
    ("A32", "Ground slam with dust", A, 1, "easyvfx", "docs/hero/ground_slam_v4.gif", "Flash, thin ring, then rocks and dust that last longest. Rendered outside Roblox: timing guide only."),
    ("A33", "Six basic effects", A, 1, "freevfx", "docs/images/six-effects.jpg", "What plain built-in Roblox textures can do: slash, explosion, lightning, ice, aura, slam."),
    ("A34", "Effect before and after fixing", A, 1, "freevfx", "docs/images/first-drafts.jpg", "1 and 3 are first tries, 2 and 4 are fixed: fewer soft blobs, more solid shapes thrown outward."),
    ("M76", "Phoenix", M, 1, "proskills", "images/phoenix.jpg", "Feathers in rows from yellow to dark red, long tail plumes, bright against a dark set."),
    ("M77", "Oni boss", M, 1, "proskills", "images/oni.jpg", "Boss three times the player's height, club wider than his chest, HUD keeps the middle free."),
    ("M78", "Blocky leaf dragon", M, 1, "monsters", "images/leaf-dragon.png", "Voxel blocks with a cream belly and big teeth. The model is in models/monster-pack."),
    ("M79", "Blocky ancient ent", M, 1, "monsters", "images/ancient-ent.png", "Tree crown as a hat, four arms, face glow as accent."),
    ("M80", "Blocky verdant king", M, 1, "monsters", "images/verdant-king.png", "Wooden crown, huge fists, leaves as shoulder armour: a boss outline from any side."),
    ("M81", "Blocky magic deer", M, 1, "monsters", "images/magic-deer.png", "Plain brown body, all colour saved for the glowing antlers."),
    ("A1", "R6 walk", A, 1, "dilly", "docs/stylized-r6-walk-preview.gif", "Hips lead, arms swing opposite the legs, small up-down, head stays level, loop has no jump."),
    ("A2", "Energy clash", A, 1, "kanz", "docs/showcase/energy-collision.webp", "Two colours meet, bright core with thin arcs around it, sparks thrown out, short white flash at contact."),
    ("A3", "Slash", A, 1, "kanz", "docs/showcase/slash.gif", "Quick wind-up, one thin bright arc, sparks at the hit, fades in under half a second."),
    ("A4", "Lightning", A, 1, "kanz", "docs/showcase/lightning.gif", "Charge on the character first, jagged main bolt with thinner branches, ring on the ground."),
    ("A5", "Ground slam", A, 1, "kanz", "docs/showcase/ground-slam.gif", "Pause before impact, debris and dust go outward along the floor, camera shake dies quickly."),
    ("A6", "Explosion", A, 1, "kanz", "docs/showcase/explosion.gif", "Flash, then fireball, then smoke, with solid debris on top; each layer lasts longer than the one before."),
]
SRC = {   # id: (repo, clone folder, title, license, may its files go into a game?)
    "refs": (refs.REPO.replace("https://github.com/", ""), "roblox-ai", "roblox-ai reference library", "references only", False),
    "momentum": ("momentumcash/momentums-ui-pack-v2", "ui/momentums-ui-pack-v2", "Momentum's UI Pack v2", "free, no reselling", False),
    "studui": ("TemporaryLooker22/Stud-UI-Clean-Roblox", "ui/Stud-UI-Clean-Roblox", "Stud UI Clean Roblox", "MIT", False),
    "evann": ("EvannT-acc/roblox-ui-kits", "ui/roblox-ui-kits", "Roblox UI Kits by EvannT", "MIT", False),
    "rbxui": ("MarkRuiz00/RbxUiStudio", "ui/RbxUiStudio", "RbxUiStudio", "MIT", False),
    "hydra": ("HydraStomper/roblox-dev-vault-public", "vaults/HydraStomper_roblox-dev-vault-public", "Roblox Dev Vault by HydraStomper", "CC BY 4.0", False),
    "lihfolk": ("lihfolk-cy/v2-vault", "vaults/lihfolk-cy_v2-vault", "LihFolk Vault V2", "CC BY 4.0", False),
    "vynox": ("VynoxGames/claude-roblox-blender-skill-uiverse", "ui/claude-roblox-blender-skill-uiverse", "VynoxGames Blender skill", "MIT", False),
    "el4": ("EL4CTEO/blender-skills", "ui/blender-skills", "blender-skills by EL4CTEO", "MIT", False),
    "dilly": ("dillydog580/animate-roblox-characters", "ui/animate-roblox-characters", "animate-roblox-characters", "MIT", False),
    "kanz": ("KanzeroG/roblox-vfx-animation", "ui/roblox-vfx-animation", "roblox-vfx-animation by KanzeroG", "MIT", False),
    "quat": ("trebeljahr/quaternius-showcase", "ui/quaternius-showcase", "Quaternius (via quaternius-showcase)", "CC0", True),
    "waku": ("retrospec13/waku-vfx-roblox", "look/retrospec13_waku-vfx-roblox", "wakuVFX textures by Waku Worldwide", "CC BY 4.0", False),
    "proskills": ("asdgjklnbl/roblox-pro-skills", "look/asdgjklnbl_roblox-pro-skills", "Roblox Pro Skills by asdgjklnbl", "MIT", False),
    "lazyvfx": ("lazyboy1234/roblox-vfx", "look/lazyboy1234_roblox-vfx", "roblox-vfx by lazyboy1234", "MIT", False),
    "flame": ("Sncwwy/Roblox-AI-Development-Skills", "look/Sncwwy_Roblox-AI-Development-Skills", "Roblox skills by Sncwwy", "MIT", False),
    "glowvfx": ("JLKunakorn/roblox-glow-vfx", "look/JLKunakorn_roblox-glow-vfx", "roblox-glow-vfx by JLKunakorn", "MIT", False),
    "r15anim": ("JLKunakorn/roblox-r15-animator", "look/JLKunakorn_roblox-r15-animator", "roblox-r15-animator by JLKunakorn", "MIT", False),
    "easyvfx": ("VuxSussy/EasyVFX", "look/VuxSussy_EasyVFX", "EasyVFX by VuxSussy", "MIT", False),
    "freevfx": ("dan-calin/roblox-ai-vfx", "look/dan-calin_roblox-ai-vfx", "Roblox AI VFX by dan-calin", "MIT", False),
    "monsters": ("flyxz-studio/Roblox-Monster-Pack", "look/flyxz-studio_Roblox-Monster-Pack", "Roblox Monster Pack by flyxz-studio", "MIT", True),
    "vfxstd": ("TwitchFizzyyyz/roblox-vfx-skill", "look/TwitchFizzyyyz_roblox-vfx-skill", "Roblox VFX Skill by TwitchFizzyyyz", "MIT", False),
    "skidder": ("SkidderPROMAX/roblox-skills", "look/SkidderPROMAX_roblox-skills", "Roblox skills by SkidderPROMAX", "MIT", False),
    "mobileui": ("16kfrosty123-eng/roblox-mobile-ui-skills", "look/16kfrosty123-eng_roblox-mobile-ui-skills", "Mobile UI skills by 16kfrosty123", "MIT", False),
    "importkit": ("HonzaVCX/roblox-blender-import-kit", "look/HonzaVCX_roblox-blender-import-kit", "Blender import kit by HonzaVCX", "MIT", False),
    "menus3d": ("momentumcash/3d-ui-pack", "look/momentumcash_3d-ui-pack", "3D UI Pack by momentumcash", "MIT", False),
    "fantasy": ("guiguiyan930-source/game-ui-design-workflow", "look/guiguiyan930-source_game-ui-design-workflow", "Game UI Design Workflow", "MIT", False),
    "polyfork": ("lucas-martinic/polyfork-catalog", "look/lucas-martinic_polyfork-catalog", "Polyfork kit covers", "references only", False),
    "packsmith": ("maku85/packsmith", "look/maku85_packsmith", "packsmith dungeon packs by maku85", "MIT", True),
    "ichoris": ("NfntyExpanson/Ichoris-Asset-Pack", "look/NfntyExpanson_Ichoris-Asset-Pack", "Ichoris Asset Pack by NfntyExpanson", "CC BY 4.0", True),
    **{f"kay:{v}": (f"KayKit-Game-Assets/{k}", f"ui/{k}", f"KayKit {v}", "CC0", True) for k, v in KAY.items()},
}


def tree(folder, rev):
    out = subprocess.run(["git", "-C", str(folder), "ls-tree", "-r", "-z", rev], capture_output=True, check=True).stdout.decode()
    return {path: meta.split()[2] for meta, path in (x.split("\t", 1) for x in out.split("\0") if x)}


def git_read(folder, sha):
    return subprocess.run(["git", "-C", str(folder), "cat-file", "blob", sha], capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    src = Path(ap.parse_args().src)
    sources, trees, rows = {}, {}, []
    for sid, (repo, folder, title, lic, game) in SRC.items():
        rev = refs.PIN if sid == "refs" else subprocess.run(["git", "-C", str(src / folder), "rev-parse", "HEAD"], capture_output=True,
                                                            text=True, check=True).stdout.strip()
        trees[sid] = tree(src / folder, rev)
        sources[sid] = {"repo": repo, "commit": rev, "title": title, "license": lic, "game": game}
    for path, sha in trees["refs"].items():
        if path.split("/")[0] in refs.COLLECTIONS and Path(path).suffix.lower() in refs.KINDS and "/." not in path \
                and not REFS_SKIP.search(path) and path not in LEFT_OUT:
            rows.append({"p": path, "s": "refs", "f": path, "b": sha})
    for pid, name, area, level, sid, f, why in PICKS:
        rows.append({"p": f"approved/{pid}-{slug(name)}{Path(f).suffix.lower()}", "s": sid, "f": f, "b": trees[sid][f],
                     "n": name, "a": area, "l": level, "y": why})
    picked = {(sid, f) for _, _, _, _, sid, f, _ in PICKS}
    names = {r["p"] for r in rows}
    for sid, rx, folder in MORE:
        for f, sha in sorted(trees[sid].items()):
            if re.search(rx, f) and Path(f).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif") and (sid, f) not in picked:
                p = f"{folder}/{slug(re.sub(r'^p45_|^ui[0-9]+_|[0-9]{4}-[0-9]{2}-[0-9]{2}', '', Path(f).stem))}{Path(f).suffix.lower()}"
                if p not in names:
                    names.add(p)
                    rows.append({"p": p, "s": sid, "f": f, "b": sha})
    seen = set()
    for sid in SRC:
        t = trees[sid]
        for f, sha in sorted(t.items()):
            if sid == "quat":
                if not f.startswith("public/glb/") or not f.endswith(".glb") or f.split("/")[2] in QUAT_SKIP:
                    continue
                group, name, deps = f.split("/")[2].replace("_pack", ""), Path(f).stem, []
            elif sid == "packsmith":
                m = re.fullmatch(r"examples/dungeon-exploration/assets/(\w+)/([\w-]+)\.glb", f)
                if not m:
                    continue
                group, name, deps = f"dungeon-{m[1]}", m[2], []
            elif sid == "monsters":
                if f == "MonsterPack_V1.rbxm":
                    rows.append({"p": "models/monster-pack/21-blocky-animated-forest-monsters-golem-slime-dragon-deer-wolf.rbxm", "s": sid, "f": f, "b": sha})
                continue
            elif sid == "ichoris":
                if f != "03-creatures.zip":
                    continue
                with zipfile.ZipFile(io.BytesIO(git_read(src / SRC[sid][1], sha))) as z:      # the finished set, 20 animated creatures
                    for n in sorted(z.namelist()):
                        if n.startswith("Morrow/") and n.endswith(".glb"):
                            nice = slug(re.sub(r"([a-z])([A-Z])", r"\1 \2", Path(n).stem))
                            rows.append({"p": f"models/ichoris/animated-monster-creature/{nice}.glb", "s": sid, "f": f, "b": sha, "z": n})
                continue
            elif sid.startswith("kay:"):
                if not re.search(r"\.(gltf|glb)$", f):
                    continue
                group, name, deps = sid[4:], Path(f).name.split(".")[0], []
                if f.endswith(".gltf"):
                    g = json.loads(git_read(src / SRC[sid][1], sha))
                    uris = [x["uri"] for x in g.get("buffers", []) + g.get("images", []) if "uri" in x and not x["uri"].startswith("data:")]
                    deps = [[u, f"{f.rsplit('/', 1)[0]}/{u}", t.get(f"{f.rsplit('/', 1)[0]}/{u}")] for u in uris]
                    if not all(d[2] for d in deps):
                        print("skipped (missing part)", f)
                        continue
            else:
                continue
            p = f"models/{'quaternius' if sid == 'quat' else 'packsmith' if sid == 'packsmith' else 'kaykit'}/{slug(group)}/{slug(re.sub(r'([a-z])([A-Z])', r'\1 \2', name))}.glb"
            if p in seen:
                continue
            seen.add(p)
            rows.append({"p": p, "s": sid, "f": f, "b": sha, **({"d": deps} if deps else {})})
    out = ROOT / "library" / "cloud"
    out.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n" for r in [{"sources": sources}] + rows).encode()
    with open(out / "files.jsonl.gz", "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", filename="", mtime=0) as g:
        g.write(data)
    n = {}
    for r in rows:
        k = r["p"].split("/")[0]
        n[k] = n.get(k, 0) + 1
    print(n, len(rows), "files,", (out / "files.jsonl.gz").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
