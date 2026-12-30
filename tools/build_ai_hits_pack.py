"""Builds library/knowledge-seed/ai-hits-2026-12.json: Roblox games made (almost) entirely with AI that reached
10k+ players online, why they took off, and the core loops and systems behind them, as blueprints for our games.

Research done on 2026-12-02 from Roblox's own Q3 2026 shareholder letter and earnings call, Roblox's newsroom,
public trackers that read Roblox's API (Rolimons, RoTrends, RoWatcher), news coverage and fan guides.
Everything is paraphrased. Facts carry their sources and the status "observed"; explanations of *why* and design
advice are "inferred" (our reading of the evidence) so helpers can tell them apart. "AI-made" claims that only come
from a tool vendor are labeled as claims.
Links into the front-page study use "frontpage-2026-11:<key>", so that pack loads first ("requires").

    python tools/build_ai_hits_pack.py
"""
import json
from pathlib import Path

PACK = "ai-hits-2026-12"
AS_OF = "2 December 2026"
S = {  # sources
    "letter": ("Roblox Q3 2026 shareholder letter (SEC 8-K, Exhibit 99.1)", "https://www.sec.gov/Archives/edgar/data/0001315098/000162828026068235/ex991-q32026earningsshar.htm"),
    "call": ("Investing.com: Roblox Q3 2026 earnings call transcript", "https://www.investing.com/news/transcripts/earnings-call-transcript-roblox-beats-q3-2026-estimates-but-shares-sink-93CH-4985340"),
    "gamesbeat": ("GamesBeat: Roblox Q3 2026 results and AI comments", "https://gamesbeat.com/roblox-grows-revenues-in-q3-by-16-but-stock-falls-in-after-hours-trading/"),
    "newsroom": ("Roblox newsroom: Building the next era of creation (13 Nov 2026)", "https://about.roblox.com/newsroom/2026/11/building-the-next-era-of-creation-on-roblox"),
    "maccus": ("MACCUS: Roblox says Huss Valley was built almost entirely with AI", "https://maccus.fr/en/roblox-ai-built-games/"),
    "axios": ("Axios: the massive AI experiment playing out in video games", "https://www.axios.com/2026/11/21/ai-backlash-roblox-video-games-creation"),
    "pcg_build": ("PC Gamer: AI game development 'leading to an explosion of content'", "https://www.pcgamer.com/software/ai/ai-powered-game-development-is-leading-to-an-explosion-of-content-roblox-says-as-it-brags-about-70-000-games-published-on-its-platform-in-the-last-5-months-alone/"),
    "xeno": ("XenoSpectrum: what the 80% and 70,000 figures count", "https://xenospectrum.com/en/roblox-ai-build-game-quality/"),
    "bse_rol": ("Rolimons: Break and Steal an Egg", "https://www.rolimons.com/game/114326934417838"),
    "bse_rot": ("RoTrends: Break and Steal an Egg", "https://www.rotrends.com/game/10765288803/Break-and-Steal-an-Egg"),
    "bse_wiki": ("Break and Steal an Egg wiki (zones, pickaxes, trails)", "https://break-and-steal-an-egg.github.io/"),
    "bse_bloxron": ("Bloxron: Break and Steal an Egg play loop", "https://bloxron.com/break-and-steal-an-egg"),
    "bse_oof": ("OofWiki: Break and Steal an Egg guide & FAQ", "https://oofwiki.com/break-and-steal-an-egg/guide"),
    "bse_sk": ("Sportskeeda: Break and Steal an Egg beginner's guide", "https://www.sportskeeda.com/roblox-news/break-and-steal-an-egg-a-beginner-guide"),
    "ropilot": ("Ropilot website (vendor claims and testimonials)", "https://ropilot.ai/"),
    "sae_rot": ("RoTrends: Steal An Egg", "https://www.rotrends.com/game/10563114921/Steal-An-Egg"),
    "sae_p1": ("Player.One: Steal An Egg beating the biggest games", "https://www.player.one/robloxs-steal-egg-beating-some-platforms-biggest-games-164086"),
    "sae_pulled": ("eGamers: Steal an Egg pulled hours after reaching the top", "https://egamers.io/?p=104183"),
    "sae_like": ("Aprasi: games like Steal An Egg (treadmill feed)", "https://aprasi.com/blogs/trending-topics/top-5-games-like-steal-an-egg-on-roblox"),
    "hv_rol": ("Rolimons: Huss Valley", "https://www.rolimons.com/game/107535308163741"),
    "hv_obby": ("ObbyDesk: Huss Valley timeline, Halloween event and codes", "https://www.obbydesk.com/blog/huss-valley-roblox-guide"),
    "hv_app": ("Huss Valley unofficial wiki (hussvalley.app)", "https://hussvalley.app/"),
    "hv_fandom": ("Huss Valley Roblox Wiki (Fandom)", "https://huss-valley-roblox-game.fandom.com/wiki/Huss_Valley_Roblox_Wiki"),
    "hv_faq": ("Huss Valley FAQ (hussvalleygame.wiki)", "https://hussvalleygame.wiki/faq/huss-valley-faq/"),
    "hv_names": ("Huss Valley name family (hussvalley.pro)", "https://hussvalley.pro/"),
    "hv_folk": ("Folk Valley and Huss Valley (hussvalleygame.wiki)", "https://hussvalleygame.wiki/games/folk-valley-and-huss-valley/"),
    "kym_hv": ("Know Your Meme: Huss Valley", "https://knowyourmeme.com/memes/huss-valley"),
    "kym_huss": ("Know Your Meme: what 'huss' means", "https://knowyourmeme.com/editorials/what-does-huss-mean-the-viral-slang-term-and-in-this-town-everybody-goes-out-partying-memes-explained"),
    "kym_hhh": ("Oakgen: Huss Valley vs the 'Huss Huss Huss' meme", "https://oakgen.ai/blog/huss-valley-vs-huss-huss-huss-meme"),
    "ptH_rot": ("RoTrends: [UPD] Paint To Hide!", "https://rotrends.com/game/10188394289"),
    "ptH_rw": ("RoWatcher: [UPD] Paint To Hide!", "https://rowatcher.com/games/10188394289/upd-paint-to-hide"),
    "meccha_gg": ("GAMES.GG: Roblox clones of Meccha Chameleon out-play the original", "https://games.gg/news/roblox-clones-meccha-chameleon-more-players/"),
    "meccha_gosu": ("GosuGamers: Meccha Chameleon clones soaring on Roblox", "https://www.gosugamers.net/entertainment/news/78805-roblox-clones-of-meccha-chameleon-and-other-steam-hits-are-soaring-in-popularity"),
    "meccha_how": ("Allthings.how: how Meccha Chameleon's paint-to-hide works", "https://allthings.how/meccha-chameleon-how-the-paint-to-hide-game-works-pc/"),
    "agent_med": ("Medium: I built a Roblox game using only AI agents", "https://medium.com/@andy.a.g/i-built-a-roblox-game-using-only-ai-agents-heres-what-happened-ed57b553facc"),
}


def src(*keys):
    return [{"title": S[k][0], "url": S[k][1], "accessed": "2026-12-02"} for k in keys]


BOOKS = [{"key": PACK, "title": "AI-made Roblox hits: why they won and how they work (Dec 2026)", "meta": {"pack": PACK}}]
GAMES = {"break-and-steal-an-egg": "Break and Steal an Egg", "huss-valley": "Huss Valley", "paint-to-hide": "Paint To Hide!"}
for k, t in GAMES.items():
    BOOKS.append({"key": f"ai-{k}", "title": f"{t} (AI-made hit study)", "meta": {"pack": PACK}})

E, LINKS = [], []


def entry(key, book, title, summary, body, category, status, sources, kind="report", tags=()):
    E.append({"key": key, "book": book, "title": title, "summary": summary, "body": body.strip(), "category": category,
              "status": status, "kind": kind, "scope": "global", "sources": sources, "tags": [PACK, "ai-made", *tags]})


def mechanic(key, title, summary, category, seen_in, sources, **sec):
    order = [("problem", "Problem it solves"), ("applicability", "When to use it"), ("logic", "Logic / pseudocode"),
             ("parameters", "Configuration (numbers seen in the real game)"), ("monetization", "How it earns"),
             ("failure_modes", "Failure modes / edge cases"), ("security", "Security"), ("tests", "Tests"),
             ("adaptation", "Adapting to other genres"), ("limitations", "Limitations")]
    body = f"Seen in: {', '.join(GAMES[g] for g in seen_in)} (AI-made hit, {AS_OF}).\n\n" + \
        "\n\n".join(f"### {t}\n{sec[k].strip()}" for k, t in order if sec.get(k))
    entry(key, PACK, title, summary, body, category, "inferred", sources, kind="mechanic", tags=("mechanic", "blueprint"))
    for g in seen_in:
        LINKS.append([f"ai-{g}-facts", key, "uses"])


# ---------------------------------------------------------------- the big picture
entry("ai-what-counts", PACK, "Which Roblox hits were made with AI (and how sure we are)",
      "Roblox itself names two games 'created almost entirely with AI' that reached its top 20: Break and Steal an Egg and Huss Valley.",
      """
**Confirmed by Roblox (strongest evidence):**
- Roblox's Q3 2026 shareholder letter (filed 29 Oct 2026) says **Break and Steal an Egg** and **Huss Valley** were both created almost entirely with AI and both reached the Roblox top 20 by concurrent players in Q3.
- The same letter says several games built almost entirely through Roblox's **Studio MCP connector** (outside AI models driving Studio) reached the top 20. It doesn't name the others.
- On the earnings call CEO David Baszucki said that a year earlier nobody would have expected two of the top 20 to be primarily AI-generated.
- Roblox's newsroom (13 Nov 2026) adds that in September a game built almost entirely with AI broke into the **top 10** by concurrent players (not named; Break and Steal an Egg is the likely one, it was at about 1.3M players in October).
- Roblox has not said which tools, how big the teams were or how long the games took. No independent account of how either game was built exists yet.

**Claimed by a tool vendor (weaker):**
- Ropilot (a Claude-based Roblox coding agent) lists Break and Steal an Egg's 1.33M peak on its site as made with Ropilot, and shows a creator testimonial saying Ropilot scripted **Paint To Hide** ("10K CCU"). These are marketing claims we could not verify.

**Platform context (Roblox's own numbers):**
- More than 80% of the top 100 games (by hours) used AI tools in the past month; daily asset uploads tripled month over month; daily MCP users grew almost 5x; games made with AI rose more than 50% in a quarter.
- Build (Roblox's prompt-to-game tool, alpha in four countries) had 500K+ users and 70K+ published games; US release planned for December 2026.

**What this means for us (inferred):** AI-made isn't a genre. The two confirmed hits are a collector/tycoon and a tag game: what they share is *speed to a trend* and *simple, well-known systems*, which is exactly what an agent team is good at.
""", "research", "observed", src("letter", "call", "gamesbeat", "newsroom", "maccus", "ropilot", "axios", "pcg_build", "xeno"),
      tags=("overview",))

entry("ai-hits-table", PACK, "The AI-made hits at a glance (numbers)",
      "Break and Steal an Egg peaked at 1.31M players, Huss Valley at 174K, Paint To Hide at about 51K; only the first two are still big.",
      f"""
Snapshot from trackers that read Roblox's public API ({AS_OF}). Players online move hourly; treat them as an order of magnitude.
| Game | Released | All-time peak | Online on 2 Dec | Visits | Likes | Avg session | Server size | AI evidence |
|---|---|---|---|---|---|---|---|---|
| Break and Steal an Egg (ILGames x Eggs) | 5 Sep 2026 | 1,312,221 (18 Oct) | ~18K (7-day peak ~296K) | ~512M | ~96.7% | ~15-22 min | 7 | Roblox letter |
| Huss Valley (Huss Valley Official) | 31 Aug 2026 | 174,453 (10 Oct) | ~17K (7-day peak ~36K) | ~334M | ~86.6% | ~9 min | 30 | Roblox letter |
| [UPD] Paint To Hide! (Chabungus X Cache Flow) | 19 May 2026 | ~51K (July) | ~25-40 | ~85M | ~73% | ~7.5 min | ? | vendor testimonial only |
Chart placements: Break and Steal an Egg was #1 Up-and-Coming, #3 Top Trending and #1 Trending in Simulation in early October; Huss Valley was #1 on Trending and Up-and-Coming on 10 Oct with ~93K players, six weeks after launch.
Both confirmed hits went from launch to the top 20 in **4-6 weeks**.
""", "research", "observed", src("bse_rol", "bse_rot", "hv_rol", "hv_obby", "ptH_rot", "ptH_rw"), tags=("charts",))


# ---------------------------------------------------------------- games: facts (observed) + why (inferred)
def game(key, facts, why, fsrc, wsrc=None, cat="core-loops"):
    t = GAMES[key]
    summary = facts.strip().split("\n")[0][:300]
    entry(f"ai-{key}-facts", f"ai-{key}", f"{t}: how it plays", summary, facts, cat, "observed", src(*fsrc), tags=("game-study",))
    entry(f"ai-{key}-why", f"ai-{key}", f"{t}: why it took off", why.strip().split("\n")[0][:300], why, "research", "inferred",
          src(*(wsrc or fsrc)), tags=("game-study",))
    LINKS.append([f"ai-{key}-why", f"ai-{key}-facts", "explains"])
    LINKS.append(["ai-hits-table", f"ai-{key}-facts", "related"])


game("break-and-steal-an-egg", """
A collector/tycoon by ILGames x Eggs (created 5 Sep 2026) that its own description calls "inspired by steal an egg"; Roblox names it as made almost entirely with AI.
**Core loop:** train Speed → reach a zone → break an egg with your pickaxe → see what hatched (rarity, size, income) → steal the animal and run past guards → place it in your pen for cash → buy upgrades → reach the next zone.
**Systems:**
- **Speed** is the gate. You train it on a treadmill in front of your base (level 1 = +1 Speed per step; upgrades raise it) and multiply it with **trails** (11 of them). Zones need Speed: Forest 5 (Common), Desert 1K, Snowy 50K, Candy 750K, Swamp 12M, Ocean 150M, Hell 1B, Blossom 5B, Galaxy 25B (Secret), later Planet X at 100B.
- **Pickaxes** (~18, by cost and Power) decide how fast you break eggs; big "Titanic" shells need more Power. An **Auto Swing** toggle breaks eggs for you in dense fields.
- **The hatch reveal** shows rarity, size and income before you take it, so you can skip weak animals.
- **The run home:** guards chase you once you steal; you have about **30 seconds** to reach your pen or the animal despawns. Other players can hit you with a **bat** to make you drop it, but can't take animals still hatching or already placed in your pen.
- **Pen:** starts at 8 animals; more capacity costs cash; "Equip Best" fills slots with your top earners. Bigger satchels let you carry more per run.
- **Merging:** three matching animals make a heavier one.
- **Index:** each new animal pays Speed and cash (e.g. first Chicken = 60 Speed + $100); 86 free Index pets listed.
- **Servers hold 7 players**, so players compete for the same eggs; free private servers let you farm alone.
- **Live events:** a one-day NEW BIOME event (11-12 Oct), Admin Abuse events with temporary luck/speed/hatch boosts and extra mutations (18 Oct together with an update, 29 Oct, and a "massive update" 1-2 Nov). The all-time peak (1.31M) landed on **18 Oct, the Admin Abuse + update day**.
- **Money:** no game passes at all; **~94 developer products** (one-off purchases). Group join + like unlocks a free reward (Sabertooth Egg).
""", """
It took the #1 game's loop (Steal An Egg, #1 on Roblox Aug-Oct 2026) and added one new verb: *break*.
- **Proven demand:** Steal An Egg was the most-played game on Roblox when this launched; players searching for it found a close, fresh alternative. The description says "inspired by steal an egg" openly.
- **The twist adds a skill-and-gamble moment:** breaking an egg with a pickaxe and seeing size and income before choosing is a small slot-machine moment every few seconds, and it gives pickaxe upgrades a reason to exist.
- **The risky run home is the drama:** guards, a 30-second timer and other players with bats turn every carry into a chase that's fun to clip.
- **Small 7-player servers** keep fights frequent and personal, and make "my egg got stolen" the common story.
- **Huge numbers everywhere** (Speed in billions) make every upgrade feel like a big jump.
- **Events timed to updates** produced the peak (18 Oct). Admin Abuse brings everyone back at the same hour.
- **Speed of shipping (inferred):** it launched about six weeks after Steal An Egg and while that game was still #1. That's the clearest benefit of building with AI: being early in a wave.
- **Risk:** it fell from ~1.3M to tens of thousands within six weeks; even with events, a copied loop bleeds players once the wave passes. Its 0 game passes also means income depends on one-off consumables.
""", ["bse_rol", "bse_rot", "bse_wiki", "bse_bloxron", "bse_oof", "bse_sk", "letter"],
     ["bse_rol", "bse_rot", "bse_oof", "sae_rot", "sae_p1", "letter"])

game("huss-valley", """
A round-based infection-tag game by Huss Valley Official (created 31 Aug 2026); Roblox names it as made almost entirely with AI.
**Core loop:** join a 30-player server → one random player is the Chaser, everyone else is a Runner → Runners must cross the arena from start line to finish line (three times) → anyone the Chaser hits with a knife becomes a Chaser too → the round ends when Runners make it or everyone is caught → earn currency and XP → spend on knives and abilities → next round.
**Systems:**
- **Teams flip mid-round:** caught players join the hunt, so every round ends as a swarm chasing the last few Runners.
- **Teammates can heal** each other (shown in a guide video).
- **Currencies:** Coins, Gems, seasonal Candy Corn, Wheel Spins. The description mentions carrying cash across the finish line to bank it.
- **Knives** are the Chaser's tool and the main cosmetic; crates open from the lobby. **Abilities** came with the Halloween update.
- **Maps:** The Valley, The Dunes, The Carnival, The Barn, plus Halloween Woods.
- **Live events, nearly weekly:** a football event (10-12 Oct), a teaser listing (13 Oct), Halloween in parts (17 Oct start; Part 2 20 Oct; Part 3 "New Map + New Knives" 24 Oct; finale 31 Oct-3 Nov), then **Ranked Mode** (7-14 Nov).
- **Codes** give currency and spins (e.g. Gems, Candy Corn, Wheel Spins).
- **Game passes:** "Spoon Dagger" (99 Robux) and "Premium Pass" (799 Robux).
- R6 avatars, no voice chat; average session ~9 minutes; ~87% likes.
- The name comes from a **TikTok meme**: from early July 2026, "Huss Valley" clips imagined a place full of things that chase you, and "hussing" became slang for sprinting away. The game launched about two months later. Several other Roblox games share the name.
""", """
It turned a meme people were already searching for into a game that plays exactly like the meme: run.
- **Name = search traffic:** "Huss Valley" was a TikTok meme and slang word since July 2026. Kids searching Roblox for it found a game that matched the joke. The game's pitch is one word ("RUN").
- **The premise is the meme:** the meme is about being chased; the game is being chased. No explanation needed, and every round makes a clip.
- **Easy to learn, fun to replay:** one rule, short rounds (~9 minute sessions), and 30-player servers that turn into chaos when the infected swarm grows. A Reddit player said it brings a new mechanic and is easy to pick up and replay (one opinion).
- **Infection keeps everyone playing:** getting caught doesn't end your round; you switch sides and keep chasing, so nobody sits waiting.
- **Weekly event drops** (football, Halloween parts, ranked) kept it charting after the first spike.
- **Cosmetic money:** knives and passes don't change who wins much, so the game stays fair-feeling for free players.
- **Risk:** name collisions. At least three other "Huss Valley" games exist, and later memes ("Huss Huss Huss", Nov 2026) send searchers who may not be looking for this game. A meme name brings a spike, not loyalty; ranked mode and abilities are its attempt at depth.
""", ["hv_rol", "hv_obby", "hv_app", "hv_fandom", "hv_faq", "hv_names", "kym_hv", "kym_huss", "letter"],
     ["hv_rol", "hv_obby", "hv_faq", "hv_folk", "kym_hv", "kym_huss", "kym_hhh", "hv_names"])

game("paint-to-hide", """
A paint-camouflage hide-and-seek game (released 19 May 2026); AI-made only by a vendor testimonial, so treat it as a cautionary example, not a confirmed AI hit.
**Core loop:** Hiders paint themselves to match walls, floors and props and hide in plain sight → Seekers hunt them → caught Hiders join the Seekers (in many versions) → round ends → coins for powers and cosmetics.
- It's one of a wave of Roblox copies of **Meccha Chameleon**, a Steam hit (record ~340K players on Steam). Three weeks after that game launched, Roblox copies together were pulling 150-200K+ daily players, more than the paid original; the biggest copies peaked around 50-93K players.
- Paint To Hide peaked at about **51K players in July 2026**, stopped updating on 1 Aug, and had **~25-40 players** online in December; likes ~73%, sessions ~7.5 minutes.
- Ropilot's site shows a creator saying they used Ropilot to script Paint To Hide ("Congrats on 10K CCU!"). Many games share this name; we can't confirm which one or how much was AI-made.
""", """
It rode a trend from outside Roblox fast, then died when the trend ended and updates stopped.
- **Borrowed demand:** a viral Steam game that costs money; Roblox players wanted the free version, and the first copies to show up won.
- **The mechanic is clip-friendly** (a hider who looks like a wall) and needs no explanation.
- **Why it faded (inferred):** dozens of near-identical copies split the audience, the like ratio (~73%) was weak, and there were no updates after 1 Aug. With nothing new and many alternatives, players left within weeks.
- **Lesson:** AI speed gets you into a wave early; only quality plus a steady update rhythm keeps you there.
""", ["ptH_rot", "ptH_rw", "meccha_gg", "meccha_gosu", "meccha_how", "ropilot"])


# ---------------------------------------------------------------- what they have in common + lessons
entry("ai-common-recipe", PACK, "What the AI-made hits have in common (the recipe)",
      "Copy a proven or viral premise, add one twist, ship within weeks while the trend is hot, keep systems simple, then run weekly events.",
      """
Read across the three games (all inferred from the game pages in this book):
1. **Start from demand that already exists.** Break and Steal an Egg: the #1 game on Roblox. Huss Valley: a TikTok meme people searched for. Paint To Hide: a Steam hit with no free version.
2. **Add exactly one new verb or rule.** *Break* the egg (Break and Steal an Egg); caught runners *join the hunt* (Huss Valley); *paint yourself* (Paint To Hide). One twist is enough to be "the new one" and to read in a 5-second clip.
3. **Ship while the wave is rising.** Both confirmed hits launched within about 6-8 weeks of their trend and reached the top 20 in 4-6 weeks. Building with AI is what made that timing possible.
4. **Use standard, well-known systems.** Treadmill stat training, zone gates, pen income, an index, round-based teams, cosmetic knives: patterns that AI agents write well because they're everywhere in Roblox games.
5. **Make the drama come from other players.** Stealing with bats, an infected swarm, seekers hunting painted hiders. Players create the story; the code stays small.
6. **Small or chaotic servers on purpose.** 7 players (constant contact over eggs) or 30 players (a swarm). Both make conflict frequent.
7. **Run events weekly from the first month.** New biome, Admin Abuse, Halloween in parts, ranked mode. The peak days line up with event days.
8. **The one that stopped updating died.** Paint To Hide had no updates after 1 Aug and fell from ~51K to a few dozen players.
""", "core-loops", "inferred", src("bse_rol", "bse_oof", "hv_obby", "hv_rol", "ptH_rot", "sae_rot", "kym_hv", "meccha_gg", "agent_med"),
      kind="guide", tags=("design",))
for g in GAMES:
    LINKS.append(["ai-common-recipe", f"ai-{g}-why", "summarizes"])

entry("ai-trend-speed", PACK, "Playbook: catch a trend with an AI team",
      "Find a rising trend, ship a playable version in days, launch on a weekend, add an event every week for the first month.",
      """
Steps for our village (inferred from the hits, adapted to how our helpers work):
1. **Find the trend (Scout):** a rising game on Roblox's Up-and-Coming/Trending charts, a TikTok meme with a place or action in it, or a Steam hit with no free Roblox version. Check how many copies already exist: if the top copies already have tens of thousands of players, you need a real twist, not a reskin.
2. **Pick the one twist (Planner + Director):** write it as one sentence a kid could repeat ("break the egg, then steal it"). If it needs two sentences, it's too much for launch.
3. **Build the smallest version (builders):** only the core loop, one map, 3-5 zones or rounds, a shop with one currency. Target days, not weeks. Use known systems from the Library (stat gates, pen income, round manager).
4. **First minute:** a reward within 60 seconds; the twist must happen in the first minute too.
5. **Launch on a Friday or Saturday** with a clear thumbnail showing the verb.
6. **Week 1-4: an event every week** (new zone, Admin Abuse-style boost hour, holiday part, ranked). Announce it in the game title and description.
7. **Watch day-1 and day-7 retention**, not just players online. If retention is weak, fix the loop before adding content.
8. **Plan month two before launch:** trading, an index, ranked or seasons. Every AI hit lost most of its players within 6-8 weeks of its peak.
Never copy names, art, characters or the exact title of the game you're inspired by; copy the idea of a mechanic and make it yours.
""", "retention", "inferred", src("bse_rol", "hv_obby", "ptH_rot", "letter", "newsroom"), kind="guide", tags=("playbook", "liveops"))

entry("ai-risks", PACK, "Risks we saw around these hits",
      "Fast decline after the peak, name collisions, low ratings on rushed copies, and Roblox pulling games for policy problems.",
      """
- **Steep decline:** Break and Steal an Egg went from 1.31M (18 Oct) to ~18K online on a weekday in early December; Huss Valley from 174K to ~17K. (observed)
- **Name collisions:** at least four "Huss Valley" games exist; paint-and-hide games share names too, so search traffic is split and players land in the wrong game. (observed)
- **Rushed copies rate badly:** Paint To Hide sat at ~73% likes vs ~96.7% for Break and Steal an Egg. Ratings feed discovery. (observed numbers, inferred effect)
- **Policy risk:** Steal An Egg, the game Break and Steal an Egg is based on, was taken down for a while right after reaching #1; reports tied the controversy to a treadmill that showed a short-video feed while players trained. Copying a mechanic copies its policy risk too. (observed; the exact reason wasn't confirmed)
- **Vendor claims:** tool sites claim credit for hits; only Roblox's own statement is solid evidence. (observed)
**For us (inferred):** keep a polish pass (Critic + Bug Tester) even when speed matters, pick a distinct name, avoid anything that looks like ads for kids or pay-to-win PvP, and keep the update rhythm going.
""", "research", "observed", src("bse_rol", "hv_rol", "hv_names", "ptH_rot", "sae_pulled", "sae_like", "ropilot", "maccus"),
      tags=("risks",))


# ---------------------------------------------------------------- blueprints (inferred, built for our helpers)
mechanic("ai-m-break-steal-loop", "Blueprint: break → reveal → steal → run home → pen income",
         "The full Break and Steal an Egg loop: break a guarded egg, decide after seeing the hatch, carry it home under a timer while guards and players chase you, then it earns cash in your pen.",
         "core-loops", ["break-and-steal-an-egg"], src("bse_wiki", "bse_bloxron", "bse_oof", "bse_rot"),
         problem="Turns an idle tycoon into a short, risky action loop every 30-60 seconds; each run can be won or lost.",
         applicability="Collector/tycoon games where items should feel *earned*. Swap eggs/animals for any theme (crates/robots, seeds/plants, chests/gems).",
         logic="""
Server owns everything. Per player: Speed, Power, cash, pen slots, carried item, timers.
1. Egg spawner per zone fills N egg spots; each egg has rarity (by zone), size roll, HP = base * size.
2. Player hits egg with pickaxe (server validates distance + swing cooldown): HP -= Power. At 0 → hatch.
3. Hatch reveal: show rarity, size, income/sec to that player only; player chooses Take (E) or Skip.
4. Take → player is "carrying" (attach model, slow walk-speed a bit), start 30 s carry timer, guards in that zone target them.
5. Hit by guard or another player's bat → drop item at position (others can grab it for the rest of the timer).
6. Enter own base trigger with time left → place in pen slot (if free) → income ticks every second; first-ever of that animal → Index reward.
7. Timer runs out → item despawns.
""",
         parameters="Carry timer ~30 s; pen starts 8 slots, buy more with cash; 7 players per server; zones gated by Speed with ~x10-x20 steps (5 → 1K → 50K → 750K → 12M ...); merge 3 identical → heavier version.",
         monetization="Developer products (one-off): money and speed packs, server-wide boosts, guard freeze, bigger satchel. The real game has 0 game passes and ~94 developer products.",
         failure_modes="Spawn camping eggs (rotate spawns, short respawn timers); griefing new players with bats (no bats in the first zone, or bat unlocks via Index); pen full = frustration (Equip Best button).",
         security="Never trust the client for hits, Speed or placement; check distance from egg and base on the server; rate-limit swings; placed items can't be stolen.",
         tests="Hit far from egg is rejected; timer expiry despawns; bat hit drops item; can't place in someone else's base; income persists after rejoin (DataStore/ProfileStore).",
         adaptation="Horror: steal relics past a monster. Racing: grab a part and drive it home. Farming: pick a crop at night past a guard dog.")
LINKS += [["ai-m-break-steal-loop", "frontpage-2026-11:m-carry-risk", "extends"],
          ["ai-m-break-steal-loop", "frontpage-2026-11:m-steal-defend", "related"],
          ["ai-m-break-steal-loop", "frontpage-2026-11:m-passive-income", "uses"],
          ["ai-m-break-steal-loop", "frontpage-2026-11:m-counter-tools", "uses"]]

mechanic("ai-m-speed-gates", "Blueprint: train one stat on a treadmill to unlock zones",
         "One trainable stat (Speed) opens zones in big jumps; trails multiply it; zones hold rarer, richer items.",
         "progression", ["break-and-steal-an-egg"], src("bse_wiki", "bse_bloxron"),
         problem="Gives a simple always-visible goal (the next gate number) and a reason to spend cash.",
         logic="Treadmill step → Speed += rate * trail multiplier; zone barrier checks Speed on the server; UI always shows 'next zone: X Speed'. Index rewards also grant Speed.",
         parameters="Treadmill level 1 = +1 per step; 11 trails as multipliers; 9-10 zones from 5 to 100B Speed.",
         failure_modes="Big walls of pure grinding: put Index rewards and events in between so the number keeps jumping.",
         security="Rate-limit treadmill steps; Speed only changes on the server.",
         tests="Gate blocks below the number; trail multiplier only when equipped.")
LINKS.append(["ai-m-speed-gates", "frontpage-2026-11:m-stat-gates-zones", "extends"])

mechanic("ai-m-hatch-reveal", "Blueprint: break-to-reveal with a skip choice",
         "Breaking an object reveals rarity, size and income before you commit; the player keeps or skips.",
         "rng", ["break-and-steal-an-egg"], src("bse_bloxron", "bse_sk"),
         problem="Adds a small gamble moment and a decision to every grab, and gives the tool upgrade (pickaxe Power) a clear purpose.",
         logic="Roll rarity + size on the server when the egg spawns (so it can't be rerolled); reveal on break; Take/Skip prompt; skipped animals despawn or stay for others.",
         parameters="Size affects income and weight; bigger 'Titanic' shells need more Power; ~18 pickaxe tiers.",
         failure_modes="If the best result is always obvious, the choice is fake: give size and rarity a real trade-off with carry speed or pen space.",
         tests="Roll fixed at spawn; reveal only to the breaker; Take after the timer fails.")

mechanic("ai-m-infection-tag", "Blueprint: one chaser, caught runners join the hunt",
         "Round-based tag in 30-player servers: Runners cross the arena three times; anyone caught switches to Chaser.",
         "core-loops", ["huss-valley"], src("hv_app", "hv_fandom", "hv_obby", "hv_rol"),
         problem="Nobody waits out a round (caught players keep playing), and rounds end in a crowd chase that's great to clip.",
         applicability="Party/minigame games, horror, events inside other games (a weekly 'chase hour').",
         logic="""
RoundManager on the server:
1. Lobby countdown → teleport to map → pick 1 random Chaser (exclude the last round's Chaser).
2. Runners must touch the finish line, then the start, then the finish (3 crossings); track per Runner.
3. Chaser knife hit (server hit check) → Runner.Team = Chasers, short stun, effect.
4. Optional: Runners can heal or rescue a teammate.
5. Round ends: all Runners caught (Chasers win) or timer/crossings done (survivors win).
6. Pay out coins/XP for crossings, catches and survival; back to lobby.
""",
         parameters="30 players per server; 3 crossings; R6 avatars; several small maps; ~9-minute average sessions.",
         monetization="Cosmetic knives (crates in the lobby), a cheap item pass (99 Robux), a premium pass (799 Robux), wheel spins; seasonal currency during events.",
         failure_modes="One player as Chaser for a long time is boring: cap round time and pick a new Chaser; laggy hit detection feels unfair (generous server hitboxes with lag compensation).",
         security="Hits and crossings checked on the server; speed limits to catch speed exploits.",
         tests="Caught runner switches team; can't count a crossing twice; round ends when last runner is caught.",
         adaptation="Zombie infection, 'monster tag' horror maps, holiday event modes.")

mechanic("ai-m-paint-hide", "Blueprint: paint yourself to hide (camouflage hide-and-seek)",
         "Hiders color their character to match the map; Seekers search; caught Hiders often become Seekers.",
         "mechanics", ["paint-to-hide"], src("meccha_how", "meccha_gg", "ptH_rot"),
         problem="A hiding game where skill is *observation and color matching*, not just finding a corner.",
         logic="Paint tool samples a color (or material) from a surface → apply to character parts; Seekers tag Hiders; round timer; coins for powers.",
         failure_modes="Exploits that make characters invisible (validate colors and transparency on the server); weak retention when there's no progression or updates.",
         security="Server sets the final colors; block transparency changes; report and kick paint abusers.",
         tests="Painted colors replicate to all players; no transparency; round reset clears paint.")

mechanic("ai-m-event-cadence", "Blueprint: weekly events from week one",
         "Both confirmed AI hits ran an event nearly every week in their first two months; their peaks fell on event days.",
         "retention", ["break-and-steal-an-egg", "huss-valley"], src("bse_rol", "bse_oof", "hv_obby"),
         problem="A viral spike fades in weeks; scheduled events bring everyone back at the same hour and push the game up the charts again.",
         logic="Event calendar in a ModuleScript: start/end times (UTC), title tag (e.g. '[🎃 Pt. 3]'), boosts (luck x2, speed x2, hatch speed), new content flags. Show a countdown board in the lobby; update the game title when an event is live.",
         parameters="Real examples: 1-day new biome (Break and Steal an Egg, 11-12 Oct); Admin Abuse with an update (18 Oct = all-time peak); Halloween in 4 parts over ~2 weeks plus a finale (Huss Valley); a 1-week ranked mode.",
         failure_modes="Events with nothing new teach players to ignore them; keep at least one new item or area per event.",
         tests="Event starts and ends on time in UTC; boosts turn off afterwards; title/description updates.")
LINKS += [["ai-m-event-cadence", "frontpage-2026-11:m-admin-live-event", "extends"],
          ["ai-m-event-cadence", "frontpage-2026-11:m-update-holiday", "related"]]

entry("ai-checklist", PACK, "Checklist: an AI-speed game for our village",
      "Trend + one twist + known systems + first-minute reward + weekly events + a distinct name, built in days and polished before launch.",
      """
Use this when planning a game meant to catch a trend (inferred from this book):
- [ ] Demand already exists (rising Roblox game, meme with an action in it, or a paid hit with no free version). Scout writes down the source and its player numbers.
- [ ] One twist, said in one sentence.
- [ ] The twist happens in the first 60 seconds.
- [ ] Drama comes from other players (steal, tag, hunt), not from big content.
- [ ] Systems from the Library: stat gates, pen income, round manager, index, event calendar.
- [ ] Server size chosen on purpose (small for constant contact, ~30 for chaos).
- [ ] A distinct name and our own art; nothing copied from the original.
- [ ] Monetization: one-off boosts or cosmetics; nothing that decides PvP.
- [ ] Event plan for weeks 1-4 written before launch.
- [ ] Month-two depth planned (trading, ranked, seasons, index).
- [ ] Critic + Bug Tester pass even on a rush build (quality checks and "done when" checks on).
- [ ] Launch Friday/Saturday; watch day-1/day-7 retention in Player stats.
""", "first-minute", "inferred", src("bse_rol", "hv_obby", "ptH_rot", "letter"), kind="guide", tags=("checklist",))
LINKS += [["ai-checklist", "ai-trend-speed", "related"], ["ai-checklist", "frontpage-2026-11:our-checklist", "related"],
          ["ai-break-and-steal-an-egg-facts", "frontpage-2026-11:steal-an-egg-facts", "inspired-by"],
          ["ai-common-recipe", "frontpage-2026-11:clone-waves", "related"],
          ["ai-what-counts", "ai-hits-table", "related"], ["ai-risks", "ai-common-recipe", "related"]]

pack = {"id": PACK, "version": 1, "title": "AI-made Roblox hits (Dec 2026)", "researched": "2026-12-02",
        "requires": ["frontpage-2026-11"], "books": BOOKS, "entries": E, "links": LINKS}
out = Path(__file__).resolve().parent.parent / "library" / "knowledge-seed" / f"{PACK}.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(pack, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(E)} entries, {len(BOOKS)} books, {len(LINKS)} links -> {out}")
