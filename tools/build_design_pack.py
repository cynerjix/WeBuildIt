"""Builds library/knowledge-seed/claude-design-models-2026-12.json: how one Roblox creator makes models with Claude
Design and hands them to Claude Desktop (connected to Studio) to put in the game.

Sources: a TikTok screen recording by @boltzstudios0 ("How I make my models on Claude", ~3 min), shared by the user on
2026-12-02. Read from its subtitles and screen (prompts partly in Portuguese). One creator's workflow, so every page is
"inferred". Numbers like 406/600 parts are what his viewer showed, not Roblox rules.
Plus @oddblockstudios' "Design Spec Method" video (~1 min, shared 2026-12-02): reference images -> numeric spec ->
one-shot build. His spec prompt is quoted as shown on screen.

    python tools/build_design_pack.py
"""
import json
from pathlib import Path

PACK = "claude-design-models-2026-12"
OUT = Path(__file__).resolve().parent.parent / "library" / "knowledge-seed" / f"{PACK}.json"
LEO = [{"title": "TikTok @boltzstudios0: 'How I make my models on Claude' (screen recording shared by the user)",
        "url": "https://www.tiktok.com/@boltzstudios0", "accessed": "2026-12-02"}]
ODD = [{"title": "TikTok @oddblockstudios: 'Design Spec Method: how we one-shot our Roblox game's 3D models' (video shared by the user)",
        "url": "https://www.tiktok.com/@oddblockstudios", "accessed": "2026-12-02"}]
NOTE = "\n\n_From one creator's video (@boltzstudios0). A workflow that works for him, not a Roblox rule._"
E, LINKS = [], []


def page(key, title, summary, body, category, links=(), tags=(), kind="guide", src=None):
    note = NOTE if src is None else "\n\n_From one creator's video (@oddblockstudios). A workflow that works for him, not a Roblox rule._"
    E.append({"key": key, "book": PACK, "title": title, "summary": summary, "body": body.strip() + note,
              "category": category, "status": "inferred", "kind": kind, "scope": "global", "sources": src or LEO,
              "tags": [PACK, "claude-design", *tags]})
    LINKS.extend([key, o, k] for o, k in links)


page("cd-pipeline", "Claude Design model pipeline (design → handoff → Studio)",
     "Design creatures in Claude Design's 3D object mode inside Roblox's limits, iterate with feedback, export a handoff zip, and let a Studio-connected Claude build it in the game.",
     """
1. **Teach the limits first:** give Claude Design a context file about what Roblox Studio supports (part/polygon limits, joints, effects) before any model prompt.
2. **Prompt with a reference image + a structured prompt** (written by Claude or another AI). Rules first, then the model in two passes (baby, then adult).
3. **Keep memory files:** every message starts "Read CONTEXT.md and REPORT.md and continue"; Claude updates both at the end of each round.
4. **One prototype viewer per biome/batch** (e.g. Volcano, Swamp): every creature in baby and adult form, idle/walk states, effects toggle, in-game scale, and **live budget counters** (parts, joints, emitters, particle rate).
5. **Feedback rounds** in plain language until each model is right.
6. **Handoff:** "package everything" → zip with rig spec, examples, README of mandatory rules, screenshots of every model and action shots.
7. **Build in Studio:** Claude Desktop connected to Studio reads the handoff and builds the models and animations, staying faithful to the designs.
**In the village:** ☰ More → 🧩 Import design handoff unzips it into handoffs/ and the Planner turns it into a plan you approve.
""", "world", [("roblox-dev-2026-12:rd-performance-budget", "related"), ("blender-roblox-2026-12:bl-checklist", "related")],
     tags=("pipeline",), kind="report")

page("cd-context-file", "Give the design AI Roblox's limits before you prompt",
     "Claude Design doesn't know Roblox's part/polygon limits; without a context file it may build models that are too big or won't export. Get the file from a Studio-connected Claude.",
     """
- Out of the box, the design tool has no idea how Roblox limits polygons and parts, so a model can come out too heavy for the game or impossible to export.
- Fix: ask a Claude that is connected to Roblox Studio for a **context file** explaining the boundaries (polygons, parts, joints, what Studio supports) and give it to Claude Design first.
- With that, it designs "with a sense much greater than the limitations" instead of guessing.
**Village version:** the Modeler can write this file from the Roblox development and Blender handbooks (part budget, 20K-triangle meshes, mobile budget) for any outside design tool.
""", "performance", [("cd-pipeline", "part-of"), ("roblox-dev-2026-12:rd-performance-budget", "uses"),
                     ("blender-roblox-2026-12:bl-mesh-specs", "related")], tags=("context",))

page("cd-two-pass-prompt", "Prompt template: creature in two passes (baby, then adult)",
     "Rules first (no overlapping geometry, no floating voxels, armor with depth), then pass 1 baby and pass 2 adult that keeps the same structure.",
     """
His Cerberus prompt, shortened:
```
Feedback on the last batch (rules from now on):
- Avoid overcomplicating: no overlapping geometry (it clips and looks messy).
- No floating voxels: every detail attached to the main body (unless it's VFX like embers).
- Chest plates: depth and layers, not a flat box.

Create the <creature> from the reference image, in two passes.
Style: voxel, upright posture, legs attached to the sides, distinct toes, no floating voxels.

PASS 1 - BABY: body & posture / chest / heads (one line each: expression, eye glow) / details / pose (idle, all fours)
PASS 2 - ADULT: "massive, imposing, but keep the same voxel structure as the baby"
  body / heads / mane / chest & armor / glowing cracks / VFX (ground circle, embers) / pose (no T-pose)
```
Why it works: earlier feedback becomes standing rules; one section per body part leaves nothing to guess; the adult reuses the baby so the pair reads as one creature.
""", "world", [("cd-pipeline", "part-of")], tags=("prompt",))

page("cd-memory-files", "Keep a CONTEXT and a REPORT file for long model projects",
     "Start every message with 'read CONTEXT.md and REPORT.md and continue' and have the AI update both at the end; long projects don't lose track.",
     """
- CONTEXT.md: what the project is, style rules, budgets, decisions.
- REPORT.md: what was made, what changed, what's next.
- Each round: "Read CONTEXT.md and REPORT.md and continue" → work → "update CONTEXT and REPORT".
**Village version:** the same idea as our vault notes and the Library; a handoff's context/report files get listed in the plan.
""", "preferences", [("cd-pipeline", "part-of")], tags=("memory",))

page("cd-prototype-viewer", "A prototype viewer with budget counters",
     "One page per batch shows every model (baby/adult), idle/walk, effects, scale, and counts parts, joints, emitters and particle rate against a budget.",
     """
What his viewer showed (Volcano batch, adult Cerberus): parts **406 / 600**, joints **18 / 24**, emitters **3 / 3**, particle rate vs a cap; options for idle/walk, walk mode, speed, particles/trails/light, bloom, in-game scale 5× or 2.5×, rotating camera; export OBJ+MTL or GLB; a note that particles and bloom are approximate and the final look is in Roblox.
**Take-aways (inferred):** give every model a part and joint budget and show the count next to it; check models at in-game scale; baby and adult side by side; a rig file (`<batch>_rig.json`) per batch so joints are named the same everywhere.
""", "performance", [("cd-pipeline", "part-of"), ("vfx-cinematic-2026-12:vfx-performance", "related")], tags=("budget",))

page("cd-feedback-rounds", "Feedback rounds: write corrections as rules",
     "Give feedback as concrete rules the AI keeps for later models (e.g. jumps stop on landing, loose pieces follow the body, puddles vanish 1 s after the last move).",
     """
Animation feedback from his swamp batch (translated):
- The frog's jump: when it lands it must **stop**, not keep sliding; it only moves forward during the jump. Make this the rule for any creature that moves by jumping.
- Slime king and baby: wood pieces stuck to them must **follow the body** when they jump, not stay on the ground.
- Slime pieces left on the ground act as a trail and **disappear 1 s** after the last animation.
- Then: "after these changes, prepare the export for Claude Desktop".
Pattern: say what's wrong, what it should do instead, and whether it applies to future models too.
""", "animation", [("cd-pipeline", "part-of"), ("game-design-2026-12:gd-game-feel", "related")], tags=("feedback",))

page("cd-handoff", "The handoff package Claude Desktop builds from",
     "A zip with the rig spec, an example, a README of mandatory rules, copies of the models and screenshots of every model plus action shots.",
     """
His swamp handoff contained: rig spec (PetRig v2), an example, a README, copies of the prototype and references, screenshots of all 16 models plus action shots, and the updated CONTEXT/REPORT.
- The README says which mechanics are **mandatory** (e.g. hop-only movement for any pet that jumps) and explains them for future pets too.
- Claude Desktop (connected to Studio) gets the zip and builds everything in the game, "without losing loyalty to" what was designed.
**Village version:** ☰ More → 🧩 Import design handoff. The Planner makes one task per model for the Modeler, animation tasks for VFX & Animation with the README rules in "done when", and a playtest; nothing builds until you approve.
""", "world", [("cd-pipeline", "part-of"), ("cd-feedback-rounds", "related")], tags=("handoff",))

page("cd-checklist", "Claude Design models checklist",
     "Limits file first, rules + two-pass prompt, memory files, budget counters, feedback as rules, handoff with README and screenshots, faithful build.",
     """
- [ ] Context file with Roblox limits given to the design tool before prompting.
- [ ] Reference image + structured prompt; rules first; baby then adult with the same structure.
- [ ] No overlapping geometry, no floating bits, armor with depth, legs attached.
- [ ] Every model shows parts/joints against its budget; checked at in-game scale.
- [ ] CONTEXT and REPORT files updated each round.
- [ ] Feedback written as rules (and whether they apply to future models).
- [ ] Handoff: rig file, README of mandatory rules, screenshots of every model + action shots.
- [ ] Build in Studio matches each screenshot; README rules in every task's "done when".
""", "world", [(k, "summarizes") for k in ("cd-context-file", "cd-two-pass-prompt", "cd-prototype-viewer", "cd-handoff")],
     tags=("checklist",))

page("spec-method", "Design Spec Method: references → numeric spec → one-shot build",
     "Generate a hero image, a turnaround and an exploded diagram; have a strong vision model turn them into a spec of numbers; give the builder the spec. Context is key.",
     """
1. **Reference images:** a hero image (3/4 money shot), a turnaround (front/side/back/top, same scale) and an **exploded diagram** (every part pulled apart and labelled).
2. **Pictures → spec:** a strong vision model reads the images and writes the build spec (he uses Gemini because he finds Claude Code weaker at vision; any strong vision model works).
3. **Build:** give Claude the spec plus the images; it one-shots the model. His turkey "Gobble Rail" gun took about 20 minutes start to finish.
Why it works: the builder never has to guess. "If it's not a number, the agent guesses. Guesses are where models break."
**In the village:** Create → 🧱 3D models runs this with a gate: the Asset Artist draws the three references, **you approve them** (or ask for changes / use your own picture), then the spec is written and the Modeler builds and renders it from the same angles for comparison.
""", "world", [("cd-pipeline", "related"), ("spec-prompt", "uses")], tags=("spec-method",), kind="report", src=ODD)

page("spec-prompt", "The spec prompt (7 sections) and an example spec",
     "Overview, proportions as % of length, parts back-to-front with exact counts, hex colours, glow, moving parts, and 'trust the hero' when images disagree.",
     """
His prompt, as shown on screen:
```
Here are reference images of ONE [thing] for my [game] (hero, turnaround, exploded diagram).
Write a build spec a 3D modeller can follow, in markdown:
1. Overview: one paragraph
2. Proportions: length : height : width, and each part as a % of the total length
3. Parts list: back to front, with shape, size, how it attaches and exact counts
4. Colours: a hex code for every material and every glow
5. Glow parts: what lights up and how bright
6. Moving parts: what pivots, slides or animates
7. Conflicts: where the images disagree, trust the hero
Plain, precise, no fluff.
```
Example lines from his spec ("Gobble Rail"): feather fan stock with exactly 13 primary feathers, each 4 stepped colour segments; corn rails 40% of the gun (from 42% to 82%), 10-12 rows of square kernels; cranberry mag a cylinder with 8 ribbed rings angled ~15° rearward; feather tips #FFD54F emissive; trigger rotates back ~15° on fire.
**Our Roblox additions:** size in studs vs a 5-stud R15 avatar; Part/MeshPart and material per part (Neon for glow); pivot/grip; part budget.
""", "world", [("spec-method", "part-of"), ("cd-two-pass-prompt", "related")], tags=("spec-method", "prompt"), src=ODD)

pack = {"id": PACK, "version": 1, "title": "Claude Design models (Dec 2026)", "researched": "2026-12-02",
        "requires": ["roblox-dev-2026-12", "blender-roblox-2026-12", "game-design-2026-12", "vfx-cinematic-2026-12"],
        "books": [{"key": PACK, "title": "Claude Design models (Dec 2026)", "meta": {"pack": PACK, "shelf": "handbook"}}],
        "entries": E, "links": LINKS}
OUT.write_text(json.dumps(pack, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(E)} entries, {len(LINKS)} links -> {OUT}")
