"""Create studio: turn a short brief into a helper job and collect what comes back.

Kinds: assets (Modeler), vfx (VFX & Animation), thumbnails (Asset Artist), promos (Cinematic Builder).
Results are the screenshots the helper takes during the job plus any files it writes to vault/create/<id>/.

3D models use the Design Spec Method (stages): the Asset Artist draws reference sheets (hero, turnaround, exploded)
-> the USER approves them (or asks for changes / swaps in their own image) -> the Artist turns them into a numeric
spec -> the Modeler builds from the spec and renders it from the same angles for review.
"""
import re
import time
from pathlib import Path
from uuid import uuid4

KINDS = {
    "assets": {"label": "Asset", "helper": "modeler"},
    "vfx": {"label": "VFX", "helper": "vfx"},
    "thumbnails": {"label": "Thumbnail", "helper": "artist"},
    "promos": {"label": "Promo", "helper": "cinematic"},
}
PROMO_STYLES = {
    "hype": ("Hype rush", "one hype line over a rush through the game's best-looking places, every cut on the beat"),
    "flythrough": ("Fly-through", "one unbroken camera flight across the whole map, no cuts, a small release line on top"),
    "rarity": ("Rarity ladder", "hook with the rarities, climbing on the beat, 3-5 things to do in the game, ending on a question"),
    "howto": ("How to get it", "'How to get X in my game': numbered steps, a suspense beat, the reveal"),
    "explainer": ("Game explainer", "a narrator sells the game in 15-40 s: a one-line hook, what you do in it, the twist, the name and a call"),
    "story": ("Story", "a narrated story in the game's world: a hero who needs something, a twist, then the game's name"),
}
FORMATS = {"vertical": "9:16 vertical (TikTok, Shorts, Reels)", "wide": "16:9 wide (YouTube)"}
FILE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".md", ".txt", ".lua", ".luau", ".json", ".mp4", ".webm"}


def clean_refs(files, limit=8):
    """attachments from /upload: keep only well-formed entries that point into vault/uploads/"""
    out = []
    for x in (files or [])[:limit]:
        if not isinstance(x, dict):
            continue
        path = str(x.get("path", ""))
        if not path.startswith("vault/uploads/") or ".." in path or "\\" in path:
            continue
        frames = [str(f) for f in (x.get("frames") or [])[:20]
                  if str(f).startswith("vault/uploads/") and ".." not in str(f)]
        out.append({"kind": "video" if x.get("kind") == "video" else "image", "path": path,
                    "url": str(x.get("url", ""))[:300], "frames": frames})
    return out


def attach_lines(refs):
    """how the helper is told about attachments: local paths it can open with Read"""
    if not refs:
        return ""
    lines = []
    for x in refs:
        if x["kind"] == "video":
            fr = x.get("frames") or []
            lines.append(f"- video {x['path']}" + (f" -> frames (contact sheet first): {', '.join(fr)}" if fr else " (no frames: ffmpeg missing)"))
        else:
            lines.append(f"- image {x['path']}")
    return "\n[References from the user. Open each one with Read and look at it before you start]\n" + "\n".join(lines)


SPEC_VIEWS = ("hero", "turnaround", "exploded")
VIEW_NAMES = {"hero": "Hero shot", "turnaround": "Turnaround", "exploded": "Exploded diagram"}
REF_EXT = (".svg", ".png", ".jpg", ".jpeg", ".webp")
STAGE_HELPER = {"refs": "artist", "spec": "artist", "model": "modeler"}
STAGE_TITLE = {"refs": "Model references", "spec": "Model spec", "model": "Build model"}
SPEC_PROMPT = """Here are reference images of ONE {thing} for my game (hero, turnaround, exploded diagram). Write a build spec a 3D modeller can follow, in markdown:
1. Overview: one paragraph
2. Proportions: length : height : width, and each part as a % of the total length
3. Parts list: back to front, with shape, size, how it attaches and exact counts
4. Colours: a hex code for every material and every glow
5. Glow parts: what lights up and how bright
6. Moving parts: what pivots, slides or animates
7. Conflicts: where the images disagree, trust the hero
Plain, precise, no fluff."""


def ref_files(folder: Path):
    """the newest file for each reference view in <create folder>/refs/"""
    out = {}
    d = folder / "refs"
    for v in SPEC_VIEWS:
        found = [f for f in d.glob(v + ".*") if f.suffix.lower() in REF_EXT] if d.is_dir() else []
        if found:
            out[v] = max(found, key=lambda f: f.stat().st_mtime)
    return out


def stage_brief(c, stage, change="", change_refs=None, images=False):
    """what each helper gets in the Design Spec Method"""
    out, p = f"vault/create/{c['id']}/", c["prompt"]
    ref = attach_lines(c.get("refs") or [])
    if stage == "refs":
        redo = (f"\nThe user asked for changes to the references: {change}{attach_lines(change_refs or [])}\n"
                f"Redraw only what they asked; keep the rest." if change else "")
        if images:
            return (f"[Create {c['id']} · Design Spec Method, step 1: references] Make the reference sheets for ONE 3D model: {p}.{ref}{redo}\n"
                    f"Make three PNG images with generate_image (ChatGPT), Roblox-friendly chunky shapes, plain light grey "
                    f"background, studio lighting, NO effects/particles/text except labels asked for:\n"
                    f"- {out}refs/hero.png (size wide): the money shot, 3/4 view, the whole model. Pass the user's references in refs.\n"
                    f"- {out}refs/turnaround.png (size wide): front, side, back and top views in a 2x2 grid, same scale, "
                    f"orthographic, with a faint stud grid and a grey R15 avatar silhouette (5 studs tall) for size. Pass hero.png in refs.\n"
                    f"- {out}refs/exploded.png (size wide): every part pulled apart and numbered 1..N, same colours. Pass hero.png in refs.\n"
                    f"Start with the hero; when it's right, make the other two FROM it so all three show the SAME design (same "
                    f"parts, counts, colours). Open each with Read and count: if it has 13 feathers, the image must show 13. Wrong? "
                    f"Generate again with the previous try in refs and say exactly what to change (max 3 tries per view).\n"
                    f"Then write {out}refs/legend.md: the numbered parts from the exploded view (name, count, colour hex) and "
                    f"{out}refs/prompts.md: the exact prompts you used.\n"
                    f"If generate_image is unavailable, draw the same three views as SVG files (hero.svg, turnaround.svg, exploded.svg) instead.\n"
                    f"Don't write the spec and don't build anything yet: the user approves these first. "
                    f"Follow vault/design/style-guide.md. Finish with DONE: and one line.")
        return (f"[Create {c['id']} · Design Spec Method, step 1: references] Make the reference sheets for ONE 3D model: {p}.{ref}{redo}\n"
                f"Draw three SVG files (clean vector, Roblox-friendly chunky shapes, plain light background, NO effects/particles):\n"
                f"- {out}refs/hero.svg: the money shot, 3/4 view, the whole model.\n"
                f"- {out}refs/turnaround.svg: front, side, back and top views, same scale, orthographic, with a stud grid and an "
                f"R15 avatar silhouette (5 studs tall) for size.\n"
                f"- {out}refs/exploded.svg: every part pulled apart, numbered, with a legend (part name, count, colour hex).\n"
                f"All three must show the SAME design (same parts, counts and colours). Exact counts matter: if it has 13 "
                f"feathers, draw 13. Also write {out}refs/prompts.md: one ready-to-paste image-generator prompt per view with "
                f"a shared style line, so the user can make painted versions if they want.\n"
                f"Don't write the spec and don't build anything yet: the user approves these first. "
                f"Follow vault/design/style-guide.md. Finish with DONE: and one line.")
    if stage == "spec":
        views = "\n".join(f"- {VIEW_NAMES[v]}: {path}" for v, path in (c.get("ref_paths") or {}).items())
        return (f"[Create {c['id']} · Design Spec Method, step 2: spec] The user APPROVED these reference images for: {p}\n{views}\n"
                f"Open every image with Read and look closely (count parts, measure proportions; for .svg files read the "
                f"numbers in the source too; refs/legend.md has the part list if it exists). Then answer this prompt and save the result as {out}spec.md:\n\n"
                + SPEC_PROMPT.format(thing="model") +
                "\n\nAdd for Roblox: 8. Size in studs (L x H x W) and how it compares to a 5-stud R15 avatar. "
                "9. Build notes: Part/MeshPart per part, Roblox material per part (SmoothPlastic, Neon for glow, Glass, "
                "Metal...), pivot/grip point, part budget (keep it inside vault/design/perf-budget.md).\n"
                "Every value must be a number, a count or a hex code: if it's not a number, the modeller guesses, and guesses "
                "are where models break. Don't build anything. Finish with DONE: and one line.")
    views = "\n".join(f"- {VIEW_NAMES[v]}: {path}" for v, path in (c.get("ref_paths") or {}).items())
    return (f"[Create {c['id']} · Design Spec Method, step 3: model + render] Build this model from its spec: "
            f"{out}spec.md (read it fully first; its numbers and counts are the law). Approved references (look, don't measure):\n{views}\n"
            f"Where the spec and the pictures disagree, trust the spec; where the pictures disagree, trust the hero.\n"
            f"Build in Studio (or Blender if connected) inside a Workspace folder named Create_{c['id']}, away from the map, "
            f"as a Model with PrimaryPart, glow parts as Neon, moving parts as separate named parts with the pivot set.\n"
            f"Render it: plain backdrop, an R15 avatar next to it, then screenshot the hero 3/4 angle and front, side, back and "
            f"top (the same views as the turnaround). Compare each screenshot with the references and the spec, list every "
            f"difference in {out}check.md (part counts, proportions, colours), fix them, and take the final screenshots last. "
            f"Finish with DONE: and one line with the part count.")


def new_creation(kind, prompt, ref="", opts=None, who="", refs=None):
    if kind not in KINDS:
        raise ValueError("Pick Assets, VFX, Thumbnails or Promos")
    prompt = re.sub(r"\s+", " ", str(prompt)).strip()[:1200]
    if not prompt:
        raise ValueError("Describe what you want first")
    opts = {k: str(v)[:80] for k, v in (opts or {}).items() if k in ("style", "format", "length", "words", "target")}
    if kind == "promos":
        opts.setdefault("style", "hype")
        if opts["style"] not in PROMO_STYLES:
            opts["style"] = "hype"
        opts.setdefault("format", "vertical")
        if opts["format"] not in FORMATS:
            opts["format"] = "vertical"
        opts.setdefault("length", "30")
    return {"id": "C" + uuid4().hex[:10], "kind": kind, "prompt": prompt, "ref": str(ref or "")[:300], "refs": clean_refs(refs), "opts": opts,
            "status": "making", "helper": KINDS[kind]["helper"], "task_id": "", "outputs": [], "version": 1,
            "notes": [], "by": who, "t": time.time(),
            **({"flow": "spec", "stage": "refs", "helper": STAGE_HELPER["refs"], "ref_imgs": {}, "ref_paths": {}, "ref_round": 1}
               if kind == "assets" else {})}


def short_title(c):
    if c.get("flow") == "spec":
        return f"{STAGE_TITLE.get(c.get('stage'), 'Model')}: {c['prompt'][:70]}"
    return f"Create {KINDS[c['kind']]['label']}: {c['prompt'][:70]}"


def brief(c, folder, change="", change_refs=None, images=False):
    """the instruction the helper gets"""
    out = f"vault/create/{c['id']}/"
    ref = attach_lines(c.get("refs") or [])
    if not ref and c.get("ref"):
        ref = f"\nReference picture from the user: {c['ref']} (look at it first)."
    common = (f"\nSave anything you make for this request in {out} (notes, scripts, extra pictures). "
              f"Every screenshot you take during this job is shown to the user as a result, so take clear ones. "
              f"Follow vault/design/style-guide.md. Finish with DONE: and one line on what you made.")
    if change:
        head = (f"[Create {c['id']} · version {c['version']}] The user sent your {KINDS[c['kind']]['label'].lower()} back for "
                f"changes: {change}{attach_lines(change_refs or [])}\nOriginal brief: {c['prompt']}{ref}\n"
                f"Change only what they asked, then screenshot it again."
                + (f" Keep matching {out}spec.md (update it too if the change alters numbers)." if c.get("flow") == "spec" else ""))
        return head + common
    k, p = c["kind"], c["prompt"]
    if k == "assets":
        body = (f"Make this 3D asset for the game: {p}.{ref}\nBuild it in Studio (or in Blender if it's connected) inside a "
                f"Workspace folder named Create_{c['id']}, away from the map. Keep it inside vault/design/perf-budget.md. "
                f"Screenshot it from 2-3 angles.")
    elif k == "vfx":
        body = (f"Make this effect: {p}.{ref}\nBuild it with ParticleEmitters, Beams, Trails and lights on a preview part in "
                f"a Workspace folder named Create_{c['id']}, away from the map. Keep the total particle rate inside "
                f"perf-budget.md, prefer :Emit() bursts. Screenshot the effect at its peak, then write how to trigger it "
                f"(module + function) in {out}notes.md.")
    elif k == "thumbnails" and images:
        words = c["opts"].get("words", "")
        body = (f"Make a game thumbnail: {p}.{ref}\n{'Words on it: ' + words + '. ' if words else ''}"
                f"1. Stage the scene in Studio in a Workspace folder named Create_{c['id']} (pose characters and props, bright "
                f"lighting, one strong focal point) and screenshot it 16:9; save the camera CFrame in {out}notes.md.\n"
                f"2. Make two polished versions with generate_image (ChatGPT, size thumbnail), passing your screenshot and the "
                f"user's references in refs: {out}thumb-1.png and {out}thumb-2.png (a different angle or colour story). "
                f"Bright saturated Roblox look, big readable words if any, the game's real characters/props, readable at 150 px. "
                f"Open both with Read and redo one if it's muddy or the words are misspelled.\n"
                f"Roblox thumbnails are 1920x1080: say so in notes.md so the user exports/crops correctly.")
    elif k == "thumbnails":
        words = c["opts"].get("words", "")
        body = (f"Make a game thumbnail: {p}.{ref}\n{'Words on it: ' + words + '. ' if words else ''}"
                f"Stage the scene in Studio in a Workspace folder named Create_{c['id']}: pose characters and props, bright "
                f"lighting, a strong focal point, readable at small size. Add the words with a ScreenGui if any. Set the "
                f"camera for a 16:9 shot and screenshot it, then try one more angle. Note the camera CFrame in {out}notes.md.")
    else:
        style, desc = PROMO_STYLES[c["opts"]["style"]]
        fmt, length = FORMATS[c["opts"]["format"]], c["opts"].get("length", "30")
        body = (f"Plan a {length}-second promo video, style '{style}' ({desc}), format {fmt}. Idea: {p}.{ref}\n"
                f"1. Write {out}script.md: the hook (first 2 seconds), a shot list with timings, the voiceover or on-screen "
                f"text, a caption under 150 characters and 5 hashtags.\n"
                f"2. Build the camera path in Studio (a module that tweens the camera through the shots) and say how to "
                f"run it.\n3. Screenshot the key frame of every shot as a storyboard.\n"
                f"The user records the final clip on their PC (OBS or Studio's video capture) while your camera path plays, "
                f"so make the path smooth and the shots readable on a phone.")
    return body + common


def scan_files(folder: Path, base_url):
    if not folder.is_dir():
        return []
    out = []
    for f in sorted(folder.rglob("*")):
        if f.is_file() and f.suffix.lower() in FILE_EXT:
            out.append({"url": base_url + f.relative_to(folder).as_posix(), "name": f.name,
                        "kind": "image" if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"} else
                        "video" if f.suffix.lower() in {".mp4", ".webm"} else "file"})
    return out


def add_text(c, note=""):
    where = f" Put it here: {note.strip()[:300]}." if note.strip() else ""
    k = c["kind"]
    if k == "assets":
        return (f"The user approved Create {c['id']} ({c['prompt'][:80]}). Move it from Workspace.Create_{c['id']} into the "
                f"real map where the plan needs it.{where} Anchor, playtest, screenshot, report.")
    if k == "vfx":
        return (f"The user approved the effect Create {c['id']} ({c['prompt'][:80]}). Turn it into a reusable effect module "
                f"and hook it to the right moment in the game.{where} Clean up the preview folder, playtest, report.")
    if k == "thumbnails":
        return (f"The user picked the thumbnail Create {c['id']}. Uploading a thumbnail needs their account: call "
                f"request_asset (kind image, name Thumbnail_{c['id']}) with the best screenshot path so they can upload it "
                f"on the game's page. Then clean up Workspace.Create_{c['id']}.")
    return (f"The user approved the promo plan Create {c['id']}. Make the camera path easy to run before recording "
            f"(one command or a plugin button), double-check every shot in a playtest, and remind them how to record it.")
