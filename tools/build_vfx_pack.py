"""Builds library/knowledge-seed/vfx-cinematic-2026-12.json: Roblox VFX and cinematics for the VFX & Animation and
Cinematic Builder helpers (particles, flipbooks, beams, trails, highlights, lighting/post effects, performance,
camera cutscenes, Moon Animator 2).

Research done on 2026-12-02 from Roblox's Creator Documentation and Roblox staff/DevForum posts. Paraphrased; facts are
"observed" with sources, recipes/blueprints are "inferred".

    python tools/build_vfx_pack.py
"""
import json
from pathlib import Path

PACK = "vfx-cinematic-2026-12"
OUT = Path(__file__).resolve().parent.parent / "library" / "knowledge-seed" / f"{PACK}.json"
S = {
    "effects": ("Roblox Creator Docs: Effects overview", "https://create.roblox.com/docs/en-us/effects.md"),
    "particles": ("Roblox Creator Docs: Particle emitters", "https://create.roblox.com/docs/effects/particle-emitters"),
    "particles_en": ("Roblox Creator Docs: Particle emitters (LightEmission)", "https://create.roblox.com/docs/en-us/effects/particle-emitters"),
    "particles_md": ("Roblox Creator Docs: Particle emitters (textures)", "https://create.roblox.com/docs/en-us/effects/particle-emitters.md"),
    "particles_tw": ("Roblox Creator Docs: Particle emitters (Brightness, ZOffset)", "https://create.roblox.com/docs/zh-tw/effects/particle-emitters"),
    "pe_ref": ("Roblox Creator Docs: ParticleEmitter reference", "https://create.roblox.com/docs/en-us/reference/engine/classes/ParticleEmitter.md"),
    "pe_ref_props": ("Roblox Creator Docs: ParticleEmitter (flipbook properties)", "https://create.roblox.com/docs/reference/engine/classes/ParticleEmitter#FlipbookLayout"),
    "flip_release": ("DevForum (Roblox staff): Particles' Flipbook release", "https://devforum.roblox.com/t/particles%E2%80%99-flipbook-release/2029388"),
    "flip_frames": ("DevForum (Roblox staff): flipbook frame sizes", "https://devforum.roblox.com/t/particles%E2%80%99-flipbook-release/2029388/60"),
    "flip_custom": ("DevForum: [Client Beta] custom flipbook layouts", "https://devforum.roblox.com/t/client-beta-optimize-your-particle-animations-with-custom-flipbook-layouts/4005128"),
    "flip_beta": ("DevForum (Roblox staff): Particle Flipbooks beta", "https://devforum.roblox.com/t/animated-particles-with-the-particle-flipbooks-beta/1718023"),
    "flip_edges": ("DevForum: flipbook frame edges", "https://devforum.roblox.com/t/animated-particles-with-the-particle-flipbooks-beta/1718023?page=4"),
    "beams": ("Roblox Creator Docs: Beams", "https://create.roblox.com/docs/effects/beams.md"),
    "beams_q": ("Roblox Creator Docs: Beams (quality by device)", "https://create.roblox.com/docs/en-us/effects/beams.md"),
    "beam_ref": ("Roblox Creator Docs: Beam reference (curves)", "https://create.roblox.com/docs/en-us/reference/engine/classes/Beam.md"),
    "laser": ("Roblox Creator Docs: Create laser beams with VFX", "https://create.roblox.com/docs/tutorials/use-case-tutorials/vfx/laser-traps-with-beams"),
    "trails": ("Roblox Creator Docs: Trails", "https://create.roblox.com/docs/en-us/effects/trails.md"),
    "hl_docs": ("Roblox Creator Docs: Highlighting objects", "https://create.roblox.com/docs/effects/highlighting"),
    "hl_255": ("DevForum (Roblox Rendering): Lights, camera, more highlights (Nov 2025)", "https://devforum.roblox.com/t/lights-camera-more-highlights/4061534"),
    "hl_mobile": ("DevForum (Roblox): Highlights support outlines on mobile", "https://devforum.roblox.com/t/highlights-now-support-outlines-on-mobile-client-beta/3059061"),
    "post": ("Roblox Creator Docs: Post-processing effects", "https://create.roblox.com/docs/en-us/environment/post-processing-effects"),
    "post_old": ("Roblox docs: Post-processing effects (Lighting vs Camera)", "https://developer.roblox.com/articles/post-processing-effects"),
    "posteffect": ("Roblox Creator Docs: PostEffect", "https://create.roblox.com/docs/reference/engine/classes/PostEffect.md"),
    "lights": ("Roblox Creator Docs: Light sources", "https://create.roblox.com/docs/en-us/effects/light-sources"),
    "perf_emit": ("DevForum: Performance considerations (Emit and quality)", "https://devforum.roblox.com/t/performance-considerations-improvements-and-optimizations-when-making-a-game/817499"),
    "perf_vfx": ("DevForum: How to optimize VFX at low graphics", "https://devforum.roblox.com/t/how-to-optimize-vfx-and-retain-quality-at-low-graphics/2804870"),
    "perf_count": ("DevForum: Particle FPS drop (particle counts)", "https://devforum.roblox.com/t/2640095"),
    "perf_req": ("DevForum: Improve the performance of ParticleEmitters", "https://devforum.roblox.com/t/improve-the-performance-of-particleemitters/3547121"),
    "cam_ref": ("Roblox docs: Camera (Scriptable + TweenService)", "https://developer.roblox.com/api-reference/class/Camera"),
    "cam_tut": ("DevForum: How to create camera cutscenes", "https://devforum.roblox.com/t/how-to-create-camera-cutscenes/1629318"),
    "cam_return": ("DevForum: Smooth transition from Scriptable back to Custom", "https://devforum.roblox.com/t/smooth-transition-from-camera-type-scriptable-to-custom/2311593"),
    "cam_scriptable": ("DevForum: Making a cutscene intro (Scriptable vs Attach)", "https://devforum.roblox.com/t/help-on-making-a-cutscene-intro/457786"),
    "cam_bars": ("DevForum: Rotating camera to object (cinematic bars, FOV tween)", "https://devforum.roblox.com/t/rotating-camera-to-object/3593417"),
    "moon_export": ("DevForum: Moon Animator 2 exports camera movement", "https://devforum.roblox.com/t/how-do-i-play-moon-2-files-effects-and-camera-movement/2878483"),
    "moon_props": ("DevForum: Moon Animator 2 property animations", "https://devforum.roblox.com/t/moon-animator-2-how-can-i-play-added-properties-in-game/3642565"),
    "moon2cut": ("DevForum: Moon2Cutscene (play Moon Animator 2 files)", "https://devforum.roblox.com/t/moon2cutscene-play-moon-animator-2-files/3001411"),
    "moon2mod": ("DevForum: Moon2Module", "https://devforum.roblox.com/t/moon2module-plugin-that-converts-your-moon-animator-projects-into-modulescripts/2975574"),
    "moon_ref": ("DevForum: Playing a camera animation (reference part)", "https://devforum.roblox.com/t/how-do-i-play-a-camera-animation/3618444"),
    "moon_start": ("DevForum: Getting started with Moon Animator 2", "https://devforum.roblox.com/t/getting-started-with-moon-animator-2-unofficial/476330?page=2"),
}


def src(*keys):
    return [{"title": S[k][0], "url": S[k][1], "accessed": "2026-12-02"} for k in keys]


E, LINKS = [], []


def page(key, title, summary, body, category, status, sources, kind="guide", tags=(), links=()):
    E.append({"key": key, "book": PACK, "title": title, "summary": summary, "body": body.strip(), "category": category,
              "status": status, "kind": kind, "scope": "global", "sources": sources, "tags": [PACK, *tags]})
    LINKS.extend([key, o, k] for o, k in links)


# ---------------------------------------------------------------- VFX
page("vfx-toolbox", "Roblox VFX toolbox: which object for which effect",
     "Particles for fire/smoke/sparks, beams between two attachments, trails behind moving things, highlights for outlines, lights and post effects for mood.",
     """
| Want | Use | Notes |
|---|---|---|
| Fire, smoke, sparks, magic dust, explosions | **ParticleEmitter** (2D images emitted into the world) | parent to a part or an Attachment (spawns at the attachment) |
| Lasers, waterfalls, force fields, guide beams | **Beam** between `Attachment0` and `Attachment1` | texture + color gradient, transparency fade, width and curve per end |
| Sword slashes, projectile streaks, footprints | **Trail** between two attachments on a moving part | texture length/mode, color, lifetime |
| "This is important / interactive" outline | **Highlight** | outline + fill, AlwaysOnTop or Occluded |
| Lamps, torches, screens | **PointLight / SpotLight / SurfaceLight** | color, brightness, shadows |
| Mood for everyone / one player | **Post effects** (Bloom, Blur, ColorCorrection, DepthOfField, SunRays) in Lighting / Camera | don't affect UI |
Effects are made by parenting effect objects to other objects or attachments.
""", "vfx", "observed", src("effects", "particles", "beams", "trails", "hl_docs", "lights", "post"), kind="report", tags=("vfx",))

page("vfx-particles", "ParticleEmitter: the properties that matter",
     "LightEmission 1 = additive glow, LightInfluence 0 = ignores world light, Squash for stretch, ZOffset for layering; max 400 particles/s per emitter (100 on mobile).",
     """
- **Rate** = particles per second; one emitter can make **up to 400 per second (100 on mobile)**. Or emit bursts with `:Emit(n)`.
- **Speed** (random min-max, studs/s) along **EmissionDirection**; **SpreadAngle**; **Acceleration**, **Drag**; **LockedToPart** / **VelocityInheritance** make particles move with their parent.
- **Lifetime**, **Size**, **Transparency**, **Color** can change over life (NumberSequence / ColorSequence). Transparency is one of the most important properties: fade in and out.
- **LightEmission**: 0 = normal blending, **1 = additive** (glows, brightens where particles overlap). A grayscale texture with no alpha looks right with LightEmission 1 (dark areas vanish).
- **LightInfluence 0** = not affected by world lighting (for glowing magic). **Brightness** sets emitted-light strength when LightInfluence is 0.
- **Squash**: non-uniform scaling over life (stretch sparks, squash impacts).
- **Orientation**: FacingCamera (default), FacingCameraWorldUp, VelocityParallel (streaks along motion), VelocityPerpendicular.
- **ZOffset**: moves particles toward/away from the camera without changing screen size, to layer several emitters or draw in front of / behind the parent.
- Textures: PNG with transparent background.
""", "vfx", "observed", src("particles", "particles_en", "particles_md", "particles_tw", "pe_ref"), tags=("vfx", "particles"),
     links=[("vfx-toolbox", "related")])

page("vfx-flipbooks", "Flipbooks: animated particle textures",
     "Sprite sheets in 2x2, 4x4, 8x8 (or custom) grids; in a 1024 texture frames are 512, 256 or 128 px; keep art ~8 px from frame edges.",
     """
- A flipbook animates a particle's texture over its life. **FlipbookLayout**: None, Grid2x2 (4 frames), Grid4x4 (16), Grid8x8 (64), or **Custom** (FlipbookSizeX × FlipbookSizeY).
- **FlipbookMode**: Loop, OneShot, PingPong, Random. **FlipbookFramerate** = frames per second. **FlipbookStartRandom** starts each particle on a random frame; with framerate 0 that turns one sheet into many static variations.
- Texture size: square power of two from 8×8 to 1024×1024 for the fixed grids. In a 1K sheet, frames are **512 px (2×2), 256 px (4×4), 128 px (8×8)**. More frames = smaller, blurrier frames.
- Custom layouts (client beta, 2026): non-square grids and non-square textures, e.g. 4×8 frames, to save memory.
- Keep each frame's art away from the frame edge (about 8 px on an 8×8 sheet), or neighbouring frames bleed in.
**Pick (inferred):** 4×4 at 1024 for hero explosions/impacts (256 px frames, 16 frames), 8×8 only for small or fast effects.
""", "vfx", "observed", src("particles", "pe_ref_props", "flip_release", "flip_frames", "flip_custom", "flip_beta", "flip_edges"), tags=("vfx", "flipbook"),
     links=[("vfx-particles", "extends")])

page("vfx-beams-trails", "Beams and trails",
     "Beams draw a texture along a Bezier curve between two attachments (lasers, waterfalls, guide lines); trails follow moving attachments (slashes, projectiles).",
     """
**Beams**
- A Beam connects two Attachments and draws a texture between them; texture, color gradient, transparency, width per end and curve.
- The curve is a cubic Bezier: CurveSize0/CurveSize1 and the attachments' orientation bend it.
- Uses: lasers (with a hitbox script for damage), waterfalls, force fields, obstacle paths, **tutorial guide beams** to a target.
- Visual quality can change with the player's graphics settings.
**Trails**
- Two attachments on a moving part; the trail draws behind them. Width = distance between the attachments.
- Uses: sword slashes, projectiles flying to targets, footprints. Set texture length/mode, color, lifetime.
**Recipe (inferred):** a tutorial "go here" beam: Attachment in the player's HumanoidRootPart → Attachment on the target, scrolling arrow texture (TextureSpeed), LightEmission 1, removed when the step is done.
""", "vfx", "observed", src("beams", "beams_q", "beam_ref", "laser", "trails"), tags=("vfx", "beams"),
     links=[("creator-tips-2026-12:tip-tutorial-show-dont-tell", "related")])

page("vfx-highlights", "Highlights: outlines and limits",
     "Up to 255 Highlights per experience since Nov 2025 (old docs say 31); each costs a draw call and visible ones add a post-processing pass; on mobile cost grows with screen coverage.",
     """
- A Highlight draws an outline and fill on a Model or part; **DepthMode** AlwaysOnTop (seen through walls) or Occluded.
- Limit: Roblox raised it to **255 Highlight instances per experience (from 31) on 10 Nov 2025**. Older docs still say 31, and the limit counts disabled ones too.
- Cost: each highlighted object is drawn separately (draw calls), and any visible highlight adds a post-processing pass. On mobile, cost rises with how much of the screen it covers; hidden/disabled highlights cost nothing to draw.
- Adding or removing a Highlight can trigger a geometry rebuild (spikes); toggle **Enabled** instead.
**Use (inferred):** one Highlight on a parent Model to outline many parts; reuse one highlight object and move its Adornee for "hover/selected" effects.
""", "vfx", "observed", src("hl_docs", "hl_255", "hl_mobile"), tags=("vfx", "highlight"))

page("vfx-lighting-post", "Lighting and post-processing for mood",
     "Post effects in Lighting affect everyone, in the Camera only that player; they don't touch UI and may switch off on low quality. Local lights can cast shadows.",
     """
- Post effects: **Bloom** (glow of bright light), **Blur**, **ColorCorrection** (brightness, contrast, saturation, TintColor), **DepthOfField** (blur what's out of focus), **SunRays**.
- In **Lighting** they show for every player (global mood); in **Workspace.CurrentCamera** only for that player (e.g. blur the world while a menu is open, a red tint when hurt).
- They change the 3D render only, not GUI. Some work differently or not at all at low graphics quality; set Studio's editor quality to max to preview.
- A Tonemapper preset can make the modern look (Default) or a pre-2019 look (Retro, with light brightness ≤ 1).
- Local lights: **PointLight** (sphere: bulbs, torches, fireballs), **SpotLight** (cone), **SurfaceLight** (from a face: screens, signs); all share Color, Brightness and **Shadows**.
**Use (inferred):** keep a "mood kit" per area (ColorCorrection + Atmosphere + one Bloom) and tween between kits when players enter zones; camera-local effects for hits, low health and menus.
""", "vfx", "observed", src("post", "post_old", "posteffect", "lights"), tags=("vfx", "lighting"))

page("vfx-performance", "VFX performance on phones",
     ":Emit() skips Roblox's automatic quality scaling, so scale bursts by the player's graphics level; keep bursts small (tens, not hundreds); client-only effects.",
     """
**Facts and reports:**
- Enabled emitters are scaled down automatically at lower graphics levels; **`:Emit()` ignores that**, so emit counts should be scaled by the player's quality level in your own VFX module.
- One emitter makes at most 400 particles/s (100/s on mobile).
- A developer measured that ~200-300 static particles from `:Emit()` could drop a test below 10 FPS; a common community rule of thumb is ~10-25 particles per burst per emitter.
- Off-screen particles aren't rendered.
**Rules for our VFX helper (inferred):**
1. All effects play on clients: the server fires one remote ("play effect X at Y"), each client builds/pools it.
2. A `VFX` module with `Emit(emitter, n)` that scales n by `UserSettings().GameSettings.SavedQualityLevel` (at least 1).
3. Pool effect models; don't Instance.new on every hit. Disable/destroy after Lifetime.Max.
4. Prefer fewer, bigger, well-textured particles (flipbooks) over many tiny ones.
5. Test on a phone preset in the emulator and a real low-end phone; stay inside the draw-call budget.
""", "performance", "observed", src("perf_emit", "perf_vfx", "perf_count", "perf_req", "particles"), tags=("vfx", "performance"),
     links=[("roblox-dev-2026-12:rd-performance-budget", "related")])

page("vfx-ability-blueprint", "Blueprint: an impact/ability effect players feel",
     "Anticipation → impact (flash, sparks, ring, camera kick, hit stop, sound) → linger; server says what happened, clients draw it.",
     """
Built from the game-feel guide and Roblox's effect objects (inferred):
1. **Anticipation (0.1-0.3 s):** charge glow (particles with LightEmission 1 + a PointLight ramping up), wind-up animation at Action priority.
2. **Impact (one frame + 0.2 s):** white flash (Highlight fill or a quick ColorCorrection on the target's client), spark burst `:Emit(12-20)`, a flipbook impact (4×4), a shockwave ring (a MeshPart scaled up with TweenService while fading), camera kick of 0.1-0.3 s, hit stop (pause attacker/target animations ~50-80 ms), layered sound.
3. **Linger (0.5-1 s):** smoke/dust with low LightEmission, embers, decal scorch that fades.
**Netcode:** client predicts its own cosmetic effect instantly; server validates the hit and broadcasts to others (UnreliableRemoteEvent is fine for pure cosmetics).
**Tests:** effect cleans itself up; no errors when the target dies mid-effect; under the particle budget at quality 1.
""", "vfx", "inferred", src("particles", "flip_release", "hl_docs", "post"), kind="mechanic", tags=("vfx", "blueprint"),
     links=[("game-design-2026-12:gd-game-feel", "uses"), ("vfx-performance", "uses"), ("roblox-dev-2026-12:rd-remotes", "related")])

# ---------------------------------------------------------------- Cinematics
page("cin-camera-basics", "Camera control for cinematics",
     "Set CameraType to Scriptable, tween Camera.CFrame/FieldOfView with TweenService, then tween back and restore Custom.",
     """
- While **CameraType = Scriptable**, Roblox's default camera scripts stop updating the camera, so your script owns it. That's the simplest and recommended way. (Attach/other types still let the player module move it.)
- Move it with `TweenService:Create(camera, TweenInfo.new(t, style, dir), {CFrame = target})`; wait for `.Completed` before the next shot. Tween **FieldOfView** for zooms (default 70).
- To follow an animated part (a camera rig or Moon export), set `camera.CFrame = part.CFrame` every `RenderStepped` while the cutscene runs.
- Save `camera.CameraType` and the camera's offset from the character first; at the end tween back to the saved CFrame, then set CameraType back to **Custom**, so there's no jump.
- Common extras: cinematic letterbox bars (two black frames tweening in), disabling player controls during the shot, a sound cue.
""", "animation", "observed", src("cam_ref", "cam_tut", "cam_return", "cam_scriptable", "cam_bars"), tags=("cinematic", "camera"))

page("cin-moon-animator", "Moon Animator 2 for cutscenes",
     "Moon Animator 2 animates rigs, parts and the camera; its export gives camera CFrame/FOV keyframes; runtime modules (Moon2Cutscene, Moon2Module) play them in-game.",
     """
- Moon Animator 2 (Studio plugin) can animate the camera; **File → Export** produces KeyframeSequences plus a folder of camera **CFrame and FOV** values that you play back with a script.
- Rig animations: export, then save to Roblox (you can set priority in Roblox's Animation Editor before publishing).
- It doesn't export **property animations** (transparency etc.) as playable data; community tools fill the gap: **Moon2Cutscene** (free, open source; plays Moon files in-game including rigs, parts, models, camera + FOV, vignette), **Moon2Module** (exports Moon projects to ModuleScripts), MoonLite.
- Camera data is in world space, so animate relative to a **reference part** if the cutscene has to play in different places.
- Blender → Moon is possible through community add-ons (version-sensitive).
""", "animation", "observed", src("moon_export", "moon_props", "moon2cut", "moon2mod", "moon_ref", "moon_start"), tags=("cinematic", "moon"),
     links=[("cin-camera-basics", "extends"), ("blender-roblox-2026-12:bl-rig-plugin", "related")])

page("cin-cutscene-blueprint", "Blueprint: a cutscene system that doesn't hurt retention",
     "Short, skippable, client-side, once per player, never in the first minute; letterbox + sound; always gives the camera back.",
     """
(inferred, built on the camera and onboarding pages)
- **When:** after the first reward (not before), on big moments (new area unlock, boss, event start). The first minutes decide retention, so an intro pan must be ≤ 5 s and skippable.
- **Where it runs:** only on the client of the player who should see it; the server just fires "play cutscene X".
- **Shape:** `Cutscene.Play(name)` → disable controls, letterbox in, camera shots (tweens or a Moon export relative to a reference part), sound/music cue, optional VFX → letterbox out, tween back, restore CameraType Custom and controls.
- **Skip:** a Skip button (tap/click/gamepad) jumps to the end state immediately.
- **Once:** remember "seen" in the player's profile; replay from a menu.
- **Fail-safe:** if the character dies or respawns mid-scene, or the player leaves the area, abort and restore the camera; cap total length.
- **Mobile:** text and Skip button inside the safe area; no tiny subtitles.
**Tests:** plays once, skip works, camera always returns, no errors on respawn, works on phone.
""", "animation", "inferred", src("cam_ref", "cam_return", "moon2cut"), kind="mechanic", tags=("cinematic", "blueprint"),
     links=[("cin-camera-basics", "uses"), ("game-design-2026-12:gd-onboarding", "related"),
            ("creator-tips-2026-12:tip-first-5-minutes", "related"), ("roblox-dev-2026-12:rd-mobile-ui-safe-areas", "related")])

page("vfx-cin-checklist", "VFX & cinematics checklist",
     "Right object for the effect, additive glow done right, flipbook sizes sane, emits scaled by quality, highlights grouped, cutscenes short/skippable/client-side.",
     """
- [ ] Particles for volume, beams for connections, trails for motion, highlights for focus.
- [ ] Glows use LightEmission 1 + LightInfluence 0; textures have alpha or are grayscale.
- [ ] Flipbooks: 4×4 at 1024 for big effects; art kept off frame edges.
- [ ] Every `:Emit()` goes through the VFX module that scales by graphics quality; effects pooled and cleaned up.
- [ ] Effects play on clients; the server only says what happened.
- [ ] Highlights grouped on models; toggled with Enabled, not created per frame.
- [ ] Post effects: global mood in Lighting, personal effects on the Camera.
- [ ] Cutscenes: after the first reward, ≤ 5 s intro, skippable, once per player, camera always restored.
- [ ] Tested at graphics quality 1 on a phone preset.
""", "vfx", "inferred", src("particles", "perf_emit", "hl_255", "post", "cam_ref"), tags=("checklist",),
     links=[(k, "summarizes") for k in ("vfx-particles", "vfx-flipbooks", "vfx-performance", "vfx-highlights", "cin-cutscene-blueprint")])

pack = {"id": PACK, "version": 1, "title": "Roblox VFX & cinematics (Dec 2026)", "researched": "2026-12-02",
        "requires": ["roblox-dev-2026-12", "game-design-2026-12", "creator-tips-2026-12", "blender-roblox-2026-12"],
        "books": [{"key": PACK, "title": "Roblox VFX & cinematics (Dec 2026)", "meta": {"pack": PACK, "shelf": "handbook"}}],
        "entries": E, "links": LINKS}
OUT.write_text(json.dumps(pack, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(E)} entries, {len(LINKS)} links -> {OUT}")
