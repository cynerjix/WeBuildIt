# Video notes, round 3 (6 TikToks)

## V1 · "Day 2: letting AI agents build my Roblox game while I sleep" (@trevsagents)
What he shows
- An agent team panel: Lead, Architect, Librarian, Builder, Playtest, **Kid Tester**, **Balance**, Splash.
  Each row: status (idle/working), last job, time since. Header counts: working · queued · **need you**.
- Agents keep working overnight; the lead re-queues work and posts **review cards** in the morning.
- The game they built, "Grab the Neighbor's Box" (prank/steal tycoon):
  - Onboarding hint line + **"NEXT:" objective banner** ("NEXT: prank more houses!", "NEXT: Win the last house first").
  - Big juicy popups on every action: KNOCK!, HIDE!, GRAB! Awesome!, ESCAPED!, "RUN HOME! Tap DELIVER on the pad".
  - Shop with tabs: Boxes · Boosts · Crew and Plot · Cash · Passes · Fun. "GOLDEN BOX: Epic or better in 10 boxes",
    "BEST VALUE" tag, 3 price points (bundle, x3 + luck, single).
  - Rarity ladder Common → Uncommon → Rare → Epic → Legendary → Mythic → Secret (with odds).
  - Collectibles that pay **+$/s**, placed on your plot (Place / Sell): "RARE Toy Train +$0.66/s".
  - Training upgrade loop (Treadmill, "Training LV 3 +$/s, +1 speed in 69s").
  - Named areas (Maple Lane), bright toy-like colors, chunky outlined UI.
What we change
- Add **Night shift**: agents keep working the board while you sleep, inside a budget, then a **morning report**.
- Add a **"Needs you"** counter (plans to approve, assets to upload, blocked tasks, previews to review).
- Add **Critic** (review agent) and keep Kid-style **Playtester** + **Economy** (his Balance).
- New skill **sticky-game-patterns** (NEXT banner, action popups, shop tabs, rarity ladder, $/s collectibles).

## V2 · "Make Claude learn game design (10/10 method)" (@momentumcash)
Transcript: research GitHub for the best repos and study YouTube: the top 20 videos on Roblox development and
game design, then player retention, gameplay loops, the new UI design, monetization, and what makes the game fun.
Then identify the best techniques and figure out how to apply them to your Roblox game.
What we change
- New skill **game-research-sprint** for the Scout: topic-by-topic research → techniques library →
  "apply to OUR game" list the Planner must read before planning.

## V3 · "Steal this 3D model AI workflow" (@momentumcash)
Transcript: build a blueprint before making any 3D models. Give it three reference images: a hero shot, an exploded
view and a 360 turnaround. Document exact dimensions, part counts, colours, materials and moving parts. Build the
models from that blueprint, not by guessing from the images. (On screen: "PLASMA POPPER" spec card with size in studs,
hex colours, exact counts, glows + moves.)
What we change
- New skill **model-blueprints** + template `vault/blueprints/_template.md`. Asset Artist requests the 3 reference
  views; Modeler/Artist build from numbers.

## V4 · "The Animation Critic Method" (@momentumcash)
Transcript: use Blender to create custom animations, then have a Fable 5.2 critic agent review them frame by frame:
stiff movements, awkward poses, bad timing, unnatural transitions. Claude fixes keyframes and animation curves from the
critic's feedback. Repeat until they pass, then import into Roblox Studio.
What we change
- New **🧐 Critic** agent (read-only, can run on a stronger model via `agent_models` in config.json).
- New skill **critic-loop**: builder → critic → fix → critic … max 3 rounds, pass/fail with specific frame notes.

## V5 · "Best Roblox monetization methods" (@momentumcash)
Transcript: study how Blox Fruits, Steal a Brainrot and Dress to Impress make Robux. Then have three AI agents debate
which monetization method would work best for your Roblox game and give you three specific features you could build.
Tier list shown: S Blox Fruits permanent unlocks · A Steal a Brainrot troll gear · B Dress to Impress VIP items ·
C 2x money & XP boosts · D donation buttons.
What we change
- New **🗣️ Debate** feature: pick a question + 3 agents → each argues → Director judges → 3 buildable features,
  saved to `vault/debates/` and one click to send to the Planner.
- New skill **monetization-debate** with the tier list as a starting point (to be checked against current data).

## V6 · "Roblox model generation with Claude" (@lihfolk)
His prompt: a Roblox-ready sword with VFX, 4 attack animations (1 basic slash, 2 advanced, 1 ultimate), heavy flashy
VFX, fluid agile player animations in the weapon's colour, "ensure all VFX settings are good to go through Roblox,
import 1:1".
Workflow on screen: Claude builds a **browser 3D preview** (sword with particle trails; a rig with buttons: Taunt,
Dash, Block, Dodge, Stun, Knock-up, Caught in ult, Death), iterates on it, then gives a **"Roblox setup .lua" /
installer** script that rebuilds it in Studio.
What we change
- New skill **preview-then-install**: agents make `vault/previews/<name>.html` (three.js, buttons per move) +
  `installers/<name>.lua`; you review previews in the app (👀 Previews in Assets) and approve before anything
  touches Studio.
