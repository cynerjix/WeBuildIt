"""Builds library/knowledge-seed/frontpage-2026-11.json: what's on the Roblox front page (Nov 2026) and why.

Research done on 2026-11-30 from public trackers that read Roblox's API, Roblox's own discovery docs, developer
interviews and game guides. Everything is paraphrased. Facts carry their sources and the status "observed";
explanations of *why* are "inferred" (our reading of the evidence), so helpers can tell them apart.
Edit this file and run it again to refresh the pack; the app updates existing pages instead of duplicating them.

    python tools/build_frontpage_pack.py
"""
import json
from pathlib import Path

AS_OF = "late November 2026"
S = {  # sources
    "rostats": ("RoStats: Top Roblox games, November 2026", "https://rostats.io/charts/2026-11"),
    "trendoday": ("Trendoday: Roblox Most Played, 26 Nov 2026", "https://trendoday.com/roblox/playing-now/2026/11/26"),
    "rblxweek": ("RblxStat weekly report, 16-22 Nov 2026", "https://rblxstat.com/blog/roblox-weekly-report-2026-11-22"),
    "rblxlist": ("RblxStat: most played right now", "https://rblxstat.com/lists/most-played-roblox-games"),
    "endgame": ("Endgame Tools: most played, 18 Nov 2026", "https://endgametools.com/en/roblox/charts"),
    "bloxoct": ("Bloxodes: Roblox in October 2026", "https://bloxodes.com/stats/reports/roblox-october-2026"),
    "disc_news": ("Roblox newsroom: Optimizing Discovery (June 2026)", "https://about.roblox.com/newsroom/2026/06/optimizing-discovery-great-games-reach-millions-players-roblox"),
    "disc_docs": ("Roblox Creator Docs: Discovery", "https://create.roblox.com/docs/discovery"),
    "disc_forum": ("DevForum: Recommended For You values long-term retention", "https://devforum.roblox.com/t/recommended-for-you-algorithm-improvements-that-better-value-long-term-retention/4684575"),
    "top100": ("RoWatcher: What every top-100 game gets right", "https://rowatcher.com/news/what-every-top-100-roblox-game-gets-right-a-design-analysis"),
    "lifespan": ("RoWatcher: why most top-100 games fade within a year", "https://rowatcher.com/news/the-lifespan-of-a-hit-why-90-of-roblox-s-top-100-games-fade-within-a-year"),
    "earners": ("RoWatcher: highest-earning Roblox games 2026", "https://rowatcher.com/news/the-10-highest-earning-roblox-games-in-2026-and-what-they-mean-for-the-platform"),
    "paid": ("Bloxrant: new & trending, top paid-access games", "https://bloxrant.com/roblox-trending-games"),
    "sae_p1": ("Player.One: Steal An Egg beating the biggest games", "https://www.player.one/robloxs-steal-egg-beating-some-platforms-biggest-games-164086"),
    "sae_gg": ("GAMES.GG: Steal An Egg overview", "https://games.gg/steal-an-egg/"),
    "sae_secrets": ("Allthings.how: Steal An Egg hidden mechanics", "https://allthings.how/steal-an-egg-every-hidden-secret-worth-knowing-roblox/"),
    "sae_traps": ("Allthings.how: bat and bear traps in Steal An Egg", "https://allthings.how/how-to-use-the-bat-and-bear-traps-in-steal-an-egg-roblox/"),
    "sae_tw": ("TechWiser: Steal an Egg beginner guide", "https://techwiser.com/steal-an-egg-beginner-guide/"),
    "sae_hop": ("Allthings.how: server hopping in Steal An Egg", "https://allthings.how/?p=160272"),
    "tffa_bx": ("Bloxodes: Throw Food for Animals beginner guide", "https://bloxodes.com/articles/throw-food-for-animals-beginners-guide"),
    "tffa_pgg": ("Pro Game Guides: Throw Food for Animals", "https://progameguides.com/roblox/complete-throw-food-for-animals-beginners-guide-roblox/"),
    "tffa_ax": ("AxeeTech: Throw Food For Animals guide (Nov 2026)", "https://axeetech.com/?p=120541"),
    "sab_wiki": ("Wikipedia: Steal a Brainrot", "https://en.wikipedia.org/wiki/Steal_a_Brainrot"),
    "sab_rw": ("RoWatcher: how Roblox became TikTok's gaming mirror", "https://rowatcher.com/news/from-brainrot-to-skibidi-how-roblox-became-tiktok-s-gaming-mirror"),
    "sab_kotaku": ("Kotaku: Steal a Brainrot", "https://kotaku.com/steal-a-brainrot-roblox-empire-review-popular-memes-1851787027"),
    "n99_pcg": ("PC Gamer: 99 Nights in the Forest and its developers", "https://www.pcgamer.com/games/survival-crafting/with-a-peak-player-count-of-14-2-million-99-nights-in-the-forest-has-an-audience-other-multiplayer-games-would-kill-for-to-find-these-behemoth-playerbases-you-need-to-be-on-a-platform-like-roblox/"),
    "n99_gg": ("GAMES.GG: 99 Nights in the Forest overview", "https://games.gg/zh-Hant/99-nights-in-the-forest/"),
    "n99_df": ("DevForum Creator Spotlight: 99 Nights in the Forest", "https://devforum.roblox.com/t/creator-spotlight-the-story-behind-99-nights-in-the-forest/4036940"),
    "bh_gg": ("GAMES.GG: Brookhaven RP overview", "https://games.gg/brookhaven-rp"),
    "bh_voldex": ("Variety via AOL: Voldex acquires Brookhaven", "https://www.aol.com/top-roblox-game-brookhaven-acquired-152500208.html"),
    "bh_sk": ("Sportskeeda: why Brookhaven RP is popular", "https://sportskeeda.com/roblox-news/what-popular-roblox-game-2024"),
    "riv_rw": ("RoWatcher: RIVALS", "https://rowatcher.com/games/6035872082"),
    "riv_case": ("RoLearn case study: RIVALS", "https://rolearn.dev/case-studies/fps-rivals-competitive-shooter-growth"),
    "riv_page": ("RIVALS game page", "https://roblox.com/games/17625359962"),
    "dandy_df": ("DevForum Creator Spotlight: Dandy's World", "https://devforum.roblox.com/t/creator-spotlight-how-qwelver-dreamed-up-dandy’s-world/3639226"),
    "dandy_ant": ("Ant Games: why Dandy's World got popular", "https://ant-games-pages.pages.dev/blog/news/why-did-dandys-world-get-popular"),
    "gag_sk": ("Sportskeeda: Grow a Garden Admin Abuse timing", "https://www.sportskeeda.com/roblox-news/when-admin-abuse-start-grow-garden"),
    "gag_ginx": ("GINX: weather events in Grow a Garden", "https://www.ginx.tv/en/weather-events-grow-a-garden"),
    "gag_beebom": ("Beebom: Admin Abuse helps short term, hurts long term", "https://beebom.com/admin-abuse-might-save-dying-roblox-games-but-hurts-them-in-the-long-run/amp/"),
    "bf_tl": ("RoWatcher: Blox Fruits timeline", "https://rowatcher.com/news/the-blox-fruits-timeline-from-2019-launch-to-60-billion-visits-in-2026"),
    "mm2": ("Niche Gamer: why MM2 still pulls in millions", "https://nichegamer.com/mm2-on-roblox-and-why-it-still-pulls-in-millions"),
    "wiki_list": ("Wikipedia: List of Roblox games", "https://en.wikipedia.org/wiki/List_of_Roblox_games"),
}


def src(*keys):
    return [{"title": S[k][0], "url": S[k][1], "accessed": "2026-11-30"} for k in keys]


BOOKS = [{"key": "frontpage-2026-11", "title": "Roblox front page: why the top games win (Nov 2026)", "meta": {"pack": "frontpage-2026-11"}}]
GAMES = {  # key -> (title)
    "steal-an-egg": "Steal An Egg", "throw-food": "Throw Food For Animals", "brookhaven": "Brookhaven RP",
    "blox-fruits": "Blox Fruits", "adopt-me": "Adopt Me!", "99-nights": "99 Nights in the Forest", "rivals": "RIVALS",
    "dandys-world": "Dandy's World", "mm2": "Murder Mystery 2", "steal-a-brainrot": "Steal a Brainrot", "grow-a-garden": "Grow a Garden",
}
for k, t in GAMES.items():
    BOOKS.append({"key": f"fp-{k}", "title": f"{t} (front-page study)", "meta": {"pack": "frontpage-2026-11"}})

E = []


def entry(key, book, title, summary, body, category, status, sources, kind="report", tags=()):
    E.append({"key": key, "book": book, "title": title, "summary": summary, "body": body.strip(), "category": category,
              "status": status, "kind": kind, "scope": "global", "sources": sources, "tags": ["frontpage-2026-11", *tags]})


def mechanic(key, title, summary, category, seen_in, sources, **sec):
    order = [("problem", "Problem it solves"), ("applicability", "When to use it"), ("logic", "Logic / pseudocode"),
             ("parameters", "Configuration"), ("failure_modes", "Failure modes / edge cases"), ("security", "Security"),
             ("tests", "Tests"), ("adaptation", "Adapting to other genres"), ("limitations", "Limitations")]
    body = f"Seen in: {', '.join(GAMES[g] for g in seen_in)} (front page, {AS_OF}).\n\n" + \
        "\n\n".join(f"### {t}\n{sec[k].strip()}" for k, t in order if sec.get(k))
    entry(key, f"cat-{category}", title, summary, body, category, "inferred", sources, kind="mechanic", tags=("mechanic",))
    for g in seen_in:
        LINKS.append([f"{g}-facts", key, "uses"])


LINKS = []

# ---------------------------------------------------------------- the big picture
entry("top-chart", "frontpage-2026-11", "Who is on top of Roblox (late Nov 2026)",
      "Steal An Egg leads by far; Brookhaven, Blox Fruits, Throw Food For Animals and Adopt Me! follow.",
      f"""
Snapshot from trackers that read Roblox's public API ({AS_OF}). Numbers move daily; treat them as an order of magnitude.

| # | Game | Typical players online | Likes | Genre |
|---|---|---|---|---|
| 1 | Steal An Egg | ~0.8M average in Nov, peaks in the millions | ~91% | Simulation / tycoon |
| 2 | Brookhaven RP | ~360K average | ~86% | Roleplay |
| 3 | Blox Fruits | ~300K | ~92% | RPG |
| 4 | Throw Food For Animals | ~220K average (was ~13K in Oct) | ~94% | Simulation / tycoon |
| 5 | Adopt Me! | ~200K | ~86% | Roleplay / pets |
| 6 | 99 Nights in the Forest | ~150-250K | ~91% | Survival |
| 7 | RIVALS | ~150-180K | ~94% | Shooter |
| 8 | Dandy's World [1.0] | ~140K (new record ~800K at its 1.0 launch) | ~89% | Survival / horror |
| 9 | Murder Mystery 2 | ~100-200K | ~91% | Social deduction |
| 10 | Anime Adventures | ~80-90K | ~92% | Strategy / tower defense |

Also near the top: Hyper Realistic Ragdoll, Jujutsu Shenanigans, Break and Steal an Egg, Steal a Brainrot.
Fast risers that week: Kit PVP FFA, Shoot Arrows For Animals!, Warnetopia: Internet Cafe, Break and Steal.
The top 10 spans six genres: no single genre owns the front page.
""", "research", "observed", src("rostats", "trendoday", "rblxweek", "rblxlist", "endgame"), tags=("charts",))

entry("discovery-algorithm", "frontpage-2026-11", "How Roblox decides what goes on the home page",
      "Recommended For You ranks games by long-term retention (D1, D2-7, D8-28), play-through, session quality and spend of players it sent.",
      """
**What Roblox says (official, 2026):**
- The home page's *Recommended For You* works in two stages: it first picks candidate games for each player, then ranks them.
- In June 2026 it moved from a 7-day view to a **28-day view** of retention: Day 1, Day 2-7 and Day 8-28.
- The old "qualified play-through rate" was split into **play-through behavior**, **session quality** and **spend**.
- Roblox said the 7-day view let eye-catching thumbnails beat games with lasting value; the change was made to reward games players keep coming back to.
- It measures players **per user**, not in total, so a small game with very engaged players isn't disadvantaged.
- Only players who arrived *from Recommended For You* count in the ranking stage. Ads, search, friends, sponsored slots and social media can get you *considered*, but they don't count toward the ranking itself.
- Your distribution can drop even if your numbers hold steady, if other games engage players better (it's relative).
- Seasonality (summer, back to school, holidays) moves everyone's numbers.

**What it means for us (inferred):**
- A flashy thumbnail gets a first look; only retention keeps you on the page. Spend the effort on D1 and week-2 reasons to return.
- Measure retention of home-page players separately in Creator Analytics (Acquisition → Home recommendations).
- The first session decides D1: make the first minute rewarding (see "First reward within 60 seconds").
""", "retention", "observed", src("disc_news", "disc_docs", "disc_forum"), kind="guide", tags=("discovery", "algorithm"))

entry("shared-patterns", "frontpage-2026-11", "Nine things top games all do",
      "Fast first reward, busy servers, reasons to bring friends, visible next goal, fair monetization, updates as events, seasonal events, creators, 2+ kinds of progress per session.",
      """
From a design analysis of the top-100 games (examples are theirs, wording ours):
1. **A reward inside 60 seconds.** Pet Simulator 99 hatches an egg in under 30 s; Blox Fruits spawns a guaranteed fruit near the start. Openings with dialogue or long loading screens lose players early.
2. **Land in a busy world.** Adopt Me! gives a free starter pet and drops you into a full server, which removes the "empty start".
3. **Make bringing friends the smart move.** Blox Fruits gives 20-50% party XP; Pet Simulator 99's best co-op rewards need group bosses; Brookhaven has no progression at all, so friends *are* the game.
4. **Always show the next goal.** Exact XP numbers, visible locked units, pity counters on screen, unlock costs on every skill-tree node, rewards visible levels ahead.
5. **Sell desire, not friction.** Arsenal and RIVALS sell cosmetics; Blox Fruits can be finished without paying; luck boosts of a few percent don't lock free players out.
6. **Updates are scheduled events.** Blox Fruits' big updates act like holidays (players spike several times over on the day); Adopt Me! ships nearly weekly with a public roadmap. A gap of 4-6 weeks without a meaningful update tends to start a decline, so teams ship small things in between.
7. **Seasonal events bring lapsed players back.** MM2's Halloween and Christmas updates are yearly traditions.
8. **Creators amplify updates.** Dozens of YouTube/TikTok videos within a day of a release.
9. **At least two kinds of progress in a 20-30 minute session** (level, drop, co-op clear, PvP win). One kind feels thin.
""", "retention", "observed", src("top100"), kind="guide", tags=("design",))

entry("traffic-patterns", "frontpage-2026-11", "When players show up: weekends, holidays and updates",
      "Weekends ~50% busier than weekdays; Halloween lifted survival games; an update helps only if it's good.",
      """
- October 2026: weekend days averaged about 14.5M players on Roblox vs about 9.7M on weekdays; the busiest day was a Saturday (Oct 25).
- Survival games jumped in mid-October with Halloween events; sports & racing climbed steadily since late August.
- Updates are not automatic wins: in one November week Adopt Me! (+47%) and Dandy's World (+41%) grew after updates, while Blox Fruits (-15%) and MM2 (-61%) fell despite updating. Blox Fruits more than doubled after its Oct 31 update, though.
- A high like ratio doesn't guarantee a top spot (+1 Speed Keyboard Escape fell from #4 to #20 in a month).
- Average minutes per visit across the top 100 was about 14.6 in October.

**Use it (inferred):** release on Friday/Saturday, run limited events on weekends, prepare a seasonal event 2-3 weeks ahead of Halloween/Christmas, and judge an update by the week after it, not the day.
""", "retention", "observed", src("bloxoct", "rblxweek"), tags=("liveops",))

entry("hit-lifespan", "frontpage-2026-11", "Most hits fade within weeks; a few last a decade",
      "New top-100 entrants usually last weeks. Blox Fruits, Adopt Me!, MM2 and Bee Swarm survived through trading economies, events and steady updates.",
      """
- The median stay of a new game in the top 100 is measured in weeks.
- Long-lived exceptions (Blox Fruits, Adopt Me!, Murder Mystery 2, Bee Swarm Simulator) share: a player economy (trading), recurring events that create scarcity, broad appeal, and a reliable update rhythm.
- October 2026 genre shares of the top 100: Simulation ~37%, Survival ~15%, Roleplay ~11%, Action ~7%, Obby ~4%, RPG ~4% (Blox Fruits alone is ~41% of RPG players).
- Steal An Egg was still #1 in October but lost ~500K average players that month and another ~40% in November: even the biggest hit bleeds without depth.

**Use it (inferred):** a viral loop gets you in; trading, events and a content pipeline keep you there. Plan the second month before launch.
""", "retention", "observed", src("lifespan", "bloxoct", "rostats"), tags=("liveops",))

entry("clone-waves", "frontpage-2026-11", "Trend: 'Steal a ___' and 'Throw ___ for Animals' waves",
      "One simple viral loop spawns a wave of variations; the first few with a twist win, late copies rarely do.",
      """
**Observed:** Steal a Brainrot (2025) → Steal An Egg (July 2026, #1 by September) → Break and Steal an Egg (debuted #12 in Oct) → Break and Steal (fast riser in Nov). Throw Food For Animals (Sept 2026, +1,689% in November) → Shoot Arrows For Animals! (top riser the next week), with Jump for Animals and Lasso Animals around it.

**Inferred:**
- Each wave keeps the same skeleton (collect creatures → they earn passive money → a simple stat to train → spend → bigger creatures) and changes the *verb* (steal, throw, jump, lasso, shoot).
- The verb is the hook for short videos: it's instantly understood in a 5-second clip.
- Winners added a real twist (stealing from other players, a physical skill like throw distance). Pure reskins appear and vanish.
- Being early matters more than polish in a wave; being *different* matters more than being early once a wave is crowded.
- Developer forums debate where "inspired by" ends and copying begins. Copy the mechanic's idea, never the names, art or characters.
""", "mechanics", "inferred", src("rblxweek", "bloxoct", "rostats", "sae_p1", "tffa_ax"), tags=("trends",))

entry("monetization-2026", "frontpage-2026-11", "How the top games make money (2026)",
      "Cosmetics lead the top earners; simulators sell luck/speed boosts and server-wide boosts; a few new games charge paid access.",
      """
- Top earners lean on cosmetics: RIVALS (weapon skins, battle passes), Dress to Impress (outfits), Brookhaven (houses, vehicles, music pass).
- Blox Fruits earns through gamepasses and update-driven spending cycles (seasonal rotations).
- Simulators sell speed/luck boosts and "server luck" that boosts everyone in the server (it turns one buyer into a party for the whole server).
- Some new games charge Robux for access (e.g. Survive Your Ideas, Ragdoll Physics were top paid-access games in Nov 2026).
- Critics call steal/gacha loops pay-to-win when the best items are mainly bought; RIVALS deliberately sells nothing that affects combat.

**Inferred:** pick one model that fits the genre. Competitive → cosmetics only. Collection/tycoon → boosts and convenience that free players can also earn slowly. Never let paid items decide PvP fights.
""", "monetization", "observed", src("earners", "riv_case", "paid", "sab_wiki", "tffa_ax", "bh_sk"), tags=("monetization",))

entry("our-checklist", "frontpage-2026-11", "Front-page checklist for our games",
      "What to build in, based on the front-page study: a 60-second reward, a verb you can show in 5 seconds, a reason to return tomorrow and next week, friends, events, fair spend.",
      """
Use this when planning a new game or an update (all inferred from the pages in this book):
- [ ] A visible reward in the first 60 seconds, no long tutorial.
- [ ] One clear *verb* (steal, throw, survive, duel) that reads in a 5-second clip and a thumbnail.
- [ ] Passive or overnight progress so there's a reason to come back tomorrow (D1).
- [ ] A week-2 reason: collection index, rare variants, events, trading, ranks (D2-7, D8-28).
- [ ] Friends make you stronger or are required for the best rewards.
- [ ] Busy servers: match new players into populated servers.
- [ ] The next goal always on screen (costs, progress bars, pity counters).
- [ ] Two kinds of progress per 20-minute session.
- [ ] Monetization that free players don't resent; nothing paid decides PvP.
- [ ] A content calendar: something new every 1-3 weeks, a bigger update monthly, seasonal events booked ahead.
- [ ] Weekend events and Friday/Saturday releases.
- [ ] Track Day-1 / Day-7 retention of home-page players (📈 Player stats) and judge updates a week later.
""", "first-minute", "inferred", src("disc_news", "top100", "bloxoct", "lifespan"), kind="guide", tags=("checklist",))

# ---------------------------------------------------------------- games: facts (observed) + why (inferred)
def game(key, facts, why, fsrc, cat="core-loops"):
    t = GAMES[key]
    entry(f"{key}-facts", f"fp-{key}", f"{t}: how it plays", facts.split("\n")[1][:300] if facts.startswith("\n") else facts[:300],
          facts, cat, "observed", src(*fsrc), tags=("game-study",))
    entry(f"{key}-why", f"fp-{key}", f"{t}: why it's on top", why.strip().split("\n")[0][:300], why, "research", "inferred",
          src(*fsrc), tags=("game-study",))
    LINKS.append([f"{key}-why", f"{key}-facts", "explains"])
    LINKS.append(["top-chart", f"{key}-facts", "related"])


game("steal-an-egg", """
Released July 2026; #1 on Roblox from September to November 2026 (about 1.3M players at its September peak, ~0.8M average in November; record ~12M).
- Loop: run out into biomes, grab an egg from a guarded nest, carry it home, hatch it into a pet that earns money over time, upgrade your base and speed, go again. Other players can steal eggs from you.
- Carrying is risky: lose the egg on the way back and the run earns nothing.
- Speed is the main stat (a treadmill you unlock in your garden, plus trails); each biome has a speed check.
- Pets come in rarities, sizes and mutations; three identical pets fuse into a higher rarity; a pet index pays out for collecting.
- Eggs in your pen grow on a timer that runs much faster at night (about 30x).
- Counter-play items: a bat and bear traps make carriers drop their egg (a trap holds a player for about 5 s).
- Eggs respawn on resets; players server-hop into near-empty servers to grab the biggest eggs.
""", """
A one-sentence loop anyone understands in five seconds, plus real tension from other players.
- Stealing turns an idle tycoon into a chase: every run can be lost, every egg can be taken, which is exciting to play and to watch.
- Passive income + night growth = reasons to stay and to come back.
- Fusion, sizes and mutations give a long collection tail on a tiny mechanic set.
- It rode the "Steal a ___" wave with a cleaner theme (pets instead of memes), so it reached a broader audience.
- Risk: the depth is thin; it lost roughly 40% of its players from October to November. Hits like this need a content pipeline fast.
""", ["sae_p1", "sae_gg", "sae_secrets", "sae_traps", "sae_tw", "sae_hop", "rostats", "bloxoct"])

game("throw-food", """
Released 18 Sept 2026 by Goofy Chupacabra; ~13K average players in October → ~220K in November (one of the biggest monthly gains); ~94% likes.
- Loop: throw food down a lane, the animal that comes to eat it is yours, place it on your plot to earn money (also offline), buy better food, train throw distance, repeat.
- Throw Power is trained on pull-up bars (each level adds distance); distance decides which of the ~15-17 biomes you reach, and later biomes hold rarer, richer animals.
- Food is a price ladder from a free carrot up to absurd late-game prices.
- Animals have an index, mutations and levels; you can sell animals you don't want.
- A purchasable Server Luck boost applies to everyone in the server.
""", """
A physical, visible skill-number ("how far can you throw?") on top of a proven collect-and-earn loop.
- Distance is a perfect progress bar: you literally see yourself getting stronger.
- Offline income gives a clean Day-1 reason to come back.
- Server Luck makes one player's purchase a gift to the room, which feels social instead of pay-to-win.
- The verb "throw food for animals" is wholesome and clip-friendly, so it spread with younger players and families.
- Watch-out: the same skeleton is already being copied (Shoot Arrows For Animals!), so depth and updates will decide how long it stays.
""", ["tffa_bx", "tffa_pgg", "tffa_ax", "rostats", "rblxweek"])

game("brookhaven", """
Released April 2020; bought by Voldex in Feb 2025; usually #1-2 by players (~360K average in Nov 2026) with ~90B visits, the most visited game on Roblox.
- An open town roleplay sandbox: houses, cars, jobs and places (school, hospital, police, stores), no levels or leaderboards.
- Players invent the story: families, police chases, school days, skits filmed for TikTok.
- Customization of outfits, cars and houses; premium houses, vehicles and a music pass are the main purchases.
""", """
It's a stage, not a game: players and their friends bring the content, so it never runs out.
- No progression means nothing to finish and nothing to fall behind on; you can join friends instantly.
- It doubles as a filming set for short videos, which keeps advertising it for free.
- Spending is about expression (dream house, cool car), which suits a social space.
- Lesson: social sandboxes win by tools and places for stories, not by systems.
""", ["bh_gg", "bh_voldex", "bh_sk", "rostats", "lifespan"], cat="world")

game("blox-fruits", """
Released Jan 2019 by Gamer Robot Inc.; ~300K players, ~60B+ visits; one of the top earners in 2026.
- An anime-inspired action RPG: eat a fruit, gain its powers, level up across seas of islands, fight bosses.
- Trading of fruits (added in Update 15, 2022) became central; Race awakenings (2023) added a long progression tail.
- Big numbered updates are teased weeks ahead; players spike several times over on update day. Its Oct 31 2026 update more than doubled its average.
- Completable without paying; gamepasses and seasonal rotations drive spending.
""", """
A huge, readable power fantasy with a trading economy and updates treated like holidays.
- The fruit is both a power and a currency, so collecting, trading and fighting reinforce each other.
- Anticipation is designed: teasers and community votes turn updates into events.
- Being finishable for free keeps the community big; spending speeds you up rather than gating you.
- Risk shown in Nov 2026: a slow update pace drains players to faster-moving rivals.
""", ["bf_tl", "top100", "bloxoct", "earners", "rblxweek"], cat="progression")

game("adopt-me", """
Released 2017 (now Uplift Games, a 60+ person studio); ~200K average in Nov 2026; once peaked near 1.9M during a 2020 egg event.
- Hatch and raise pets, decorate a home, roleplay family life.
- Trading is structural: you can't complete a collection alone.
- Limited-time themed pets and events create scarcity; near-weekly content with a public roadmap and Discord.
- Neon / Mega Neon upgrades let long-time players combine pets for a new tier.
- A free starter pet and populated servers on the first join.
""", """
A collection you can only finish with other people, refreshed by scarcity every few weeks.
- Trading makes every player valuable to every other player.
- Limited pets turn events into "now or never", which pulls lapsed players back.
- Broad, gentle theme reaches young players and families; a free pet in the first minute hooks them.
""", ["lifespan", "top100", "rblxweek", "rostats"], cat="economy")

game("99-nights", """
Released 2025 by Grandma's Favourite Games (a lean team); peaked at 14.2M concurrent; ~150-250K in Nov 2026.
- Co-op survival horror for up to about 25 players: survive 99 days and nights in a hostile forest.
- Days last only minutes (gather wood, explore, rescue lost children); nights are survival fights. The campfire is your safe zone and keeps the Deer monster away.
- Threats escalate night by night (cultists, the Deer); teams split roles: gather, build defenses, scout, rescue.
- The team kept a strict weekly update cadence early on; lighting and sound carry the horror.
""", """
A clear goal (99 nights), short day/night rhythm and a scary signature monster, built for groups.
- Every night is a mini climax; the countdown gives a long arc and natural stopping points.
- 25-player co-op with natural roles makes friends the best tool.
- An iconic monster is great for thumbnails, memes and videos.
- It proved a quality survival game can beat simulators when the atmosphere is strong.
""", ["n99_pcg", "n99_gg", "n99_df", "wiki_list", "rblxweek"], cat="core-loops")

game("rivals", """
Released June 2024 by Nosniy Games; ~150-300K players; among the highest earners (est. $1.7M+/month, more in other estimates).
- 1v1 up to 5v5 arena duels: step on a duel pad, first to 5 rounds wins.
- Earn keys by playing to unlock weapons and skins; contracts and a battle pass give extra goals.
- Nothing sold affects combat; monetization is cosmetics only.
""", """
Skill-based, fast and fair: a classic FPS that trusts players, with cosmetic spending only.
- Duel pads mean zero queue friction: you're fighting within seconds of joining.
- First-to-5 rounds are short and replayable.
- Cosmetic-only spending keeps matches fair, which keeps competitive players (and their spending) around.
- Lesson: competitive games should never sell power.
""", ["riv_rw", "riv_case", "riv_page", "earners", "rblxweek"], cat="combat")

game("dandys-world", """
Released 2024 by BlushCrunch Studio (created by Qwelver); 1.0 launched 20 Nov 2026 and set a new record (~800K); ~140K typical.
- Mascot horror: you play as one of many "Toons" (not your avatar), each with its own abilities, while escaping floors of a building by powering machines and avoiding corrupted Twisteds.
- Task-based tension instead of jump scares; deep lore that fans theorize about.
- Big events (Easter, Halloween, the 1.0 launch) drive peaks; earlier peak was ~875K during its first Easter event.
""", """
Lovable characters + lore + co-op tasks, with launches treated as big events.
- Characters with personality are what people draw, meme and theorize about: free marketing that lasts.
- Picking a Toon is a collection and a playstyle choice at once.
- Task pressure (machines, timers) is replayable horror that doesn't rely on one scare.
- A clear "1.0" milestone gave lapsed players a reason to return all at once.
""", ["dandy_df", "dandy_ant", "rblxweek", "endgame"], cat="core-loops")

game("mm2", """
Released 2014 by Nikilis; still ~100-200K players; ~32B visits.
- Short rounds with hidden roles: one murderer, one sheriff, everyone else innocent.
- Knife and gun cosmetics with a trading scene; yearly Halloween and Christmas updates.
""", """
Hidden roles make every round a new social story, and short rounds make "one more" easy.
- Simple to read, deep in mind games; skill doesn't expire between updates.
- Cosmetic collecting and trading add long-term goals on top of round play.
- Seasonal traditions reliably bring old players back.
- Even veterans swing: in one Nov 2026 week it fell 61% after an update, then events usually pull it back.
""", ["mm2", "top100", "lifespan", "rblxlist", "rblxweek"], cat="core-loops")

game("steal-a-brainrot", """
Released May 2025 by SpyderSammy / BRAZILIAN SPYDER; peaked above 20M concurrent in a 2025 rivalry weekend with Grow a Garden; still among the most played in late 2026 (~74B visits).
- Buy meme characters ("brainrots") off a conveyor or steal them from other players' bases (like capture the flag); they earn passive income at your base.
- A base lock button defends against theft for a short time; troll gear and cosmetics are sold.
- Rare variants (golden and others) give status and more income; the roster follows what's trending on TikTok.
- Criticized as pay-to-win because the best characters are mostly bought.
""", """
It turned idle income into a social heist and fed it with whatever meme is trending.
- Stealing creates rivalry, revenge and stories, which is far more shareable than idling.
- A constantly refreshed roster tied to TikTok trends makes it feel current every week.
- Its skeleton spawned the whole "Steal a ___" genre (see Steal An Egg).
- Watch-out: aggressive monetization drew criticism; copy the tension, not the pay-to-win.
""", ["sab_wiki", "sab_rw", "sab_kotaku", "rblxlist"], cat="core-loops")

game("grow-a-garden", """
2025's record breaker (about 22M concurrent in Aug 2025); a sequel, Grow a Garden 2, exists in 2026.
- Plant seeds, grow and harvest crops, sell for money, buy rarer seeds; crops can gain mutations that multiply value.
- Weather events (some server-wide) boost growth or apply mutations; limited-time event weather adds rare ones.
- Weekly Saturday updates, usually preceded by "Admin Abuse": the developers trigger special weather, restock rare items and spawn unusual things live.
""", """
A calm farming loop made into a weekly live show.
- Shop restocks and weather turn waiting into a reason to check in often.
- Admin Abuse makes the update itself an event: everyone floods in at the same time, which also pushes the game up the charts on update day.
- Mutations multiply value, so a common plant can become a jackpot: easy hope for every player.
- Warning from commentators: if live events become the only time worth playing, regular play feels empty between them.
""", ["gag_sk", "gag_ginx", "gag_beebom", "wiki_list"], cat="retention")

# ---------------------------------------------------------------- reusable mechanics (theme-free, for our games)
mechanic("m-steal-defend", "Steal-and-defend base loop",
         "Players earn from things stored at their base; others can raid and carry them away; owners can defend for a short time.",
         "core-loops", ["steal-a-brainrot", "steal-an-egg"], src("sab_wiki", "sae_p1", "sae_traps"),
         problem="Idle/tycoon loops get boring alone. Theft adds rivalry, risk and stories between players.",
         applicability="Collect-and-earn games with persistent bases; best with 8-20 players per server.",
         logic="""Server owns all items. Item at base -> income tick. Thief interacts (proximity prompt, server-validated distance) -> item attaches to thief, thief slowed.
Thief reaches own base -> ownership transfers. Thief hit/tripped -> item drops at position for N s, then returns home.
Owner presses Lock -> base barrier for L s, cooldown C.""",
         parameters="carry slow 20-40%; lock 30-60 s with longer cooldown; drop timeout ~10 s; protect very new players (first X minutes).",
         failure_modes="Griefing of new players; teaming against one player; players leaving mid-carry (return item); base camping.",
         security="All ownership changes on the server; never trust client 'I reached base'; rate-limit steal prompts; validate distance every step.",
         tests="Steal and deliver; steal and get hit (drop + return); lock blocks entry; leaving mid-carry returns the item; new-player protection.",
         adaptation="Treasure raiding (pirates), lab sabotage, farm raids; the verb can change, the risk structure stays.",
         limitations="Can feel punishing; offer protection windows and a comeback catch-up for robbed players.")
mechanic("m-carry-risk", "Risky carry-back run",
         "The reward only counts once you bring it home; you can lose it on the way.",
         "core-loops", ["steal-an-egg"], src("sae_tw", "sae_traps"),
         problem="Turns a click into a tense trip with a decision: go now or grab one more?",
         logic="Pick up -> item welded to player, speed penalty scales with item size/value. Delivered at base -> banked. Damaged/trapped -> dropped.",
         parameters="Penalty by item weight; bigger = slower = riskier = more income.",
         failure_modes="Too punishing early; tune so the first runs nearly always succeed.",
         security="Server tracks carrier and position; delivery checked server-side.",
         tests="Delivery banks once; drop on hit; no double delivery via lag.")
mechanic("m-passive-income", "Collected creatures earn while you're away",
         "Every collected creature/item produces money per second at your base, including offline (capped).",
         "economy", ["steal-an-egg", "throw-food", "steal-a-brainrot"], src("tffa_pgg", "sae_gg", "sab_wiki"),
         problem="Gives a Day-1 reason to return and a sense of growth even when you're not playing.",
         logic="income/s = sum(item.rate * mutation_mult * level_mult). On rejoin: offline = min(elapsed, cap) * rate * offline_factor; show a 'while you were away' popup.",
         parameters="offline cap 4-12 h; offline factor 25-50%; bigger cap as a gamepass is common.",
         failure_modes="Inflation runs away: prices must scale faster than income; big numbers need suffix formatting.",
         security="Compute offline earnings from server timestamps saved in DataStore, never client time.",
         tests="Offline cap respected; clock change on device has no effect; popup shows the right amount.")
mechanic("m-stat-gates-zones", "Train a stat to reach the next zone",
         "One visible stat (speed, throw distance) decides which zone/biome you can reach; later zones hold better rewards.",
         "progression", ["throw-food", "steal-an-egg"], src("tffa_bx", "tffa_ax", "sae_tw"),
         problem="Makes progress physical and visible: you literally go further.",
         logic="Train action (treadmill, pull-up bar) -> stat += per_level. Zone k requires stat >= threshold[k]. Reward tables per zone.",
         parameters="15-17 zones in Throw Food For Animals; thresholds roughly geometric; let players see the next threshold.",
         failure_modes="Grind walls between zones; add boosts/events so walls feel climbable.",
         security="Server owns the stat; training rate limited server-side.",
         tests="Can't reach zone k below threshold; training increments correctly; threshold UI matches.")
mechanic("m-fuse", "Fuse three identical items into a higher rarity",
         "Three of the same creature/item combine into one of the next rarity tier.",
         "loot", ["steal-an-egg", "adopt-me"], src("sae_tw", "lifespan"),
         problem="Turns duplicates into progress, so bad luck still moves you forward.",
         logic="Machine checks 3 items with same id+tier (server inventory) -> remove 3 -> add 1 of tier+1 (optional luck roll for a bonus).",
         parameters="3:1 is common; Adopt Me! style needs 4 for Neon; optional fail chance hurts trust, avoid it.",
         failure_modes="Duping exploits; partial removal on errors. Make it one atomic server operation.",
         security="Single server transaction; save immediately after.",
         tests="Exactly 3 removed, 1 added; can't fuse mixed tiers; error mid-fuse changes nothing.")
mechanic("m-night-boost", "Timed server-wide boost (night multiplier)",
         "During a recurring window (e.g. night), growth or drop rates jump for everyone in the server.",
         "retention", ["steal-an-egg", "grow-a-garden"], src("sae_secrets", "gag_ginx"),
         problem="Gives players a reason to stay or to come back at a specific time.",
         logic="Server clock cycle; during window multiply growth/drop rate; show a countdown to the next window.",
         parameters="Steal An Egg grows eggs much faster at night (~30x); windows of a few minutes keep it special.",
         failure_modes="Players AFK only during windows; keep base progress meaningful.",
         tests="Multiplier applies only in window; countdown accurate after server restarts.")
mechanic("m-server-luck", "Buy a boost for the whole server",
         "One player buys a luck/speed boost that applies to everyone in the server for a while.",
         "monetization", ["throw-food"], src("tffa_ax"),
         problem="Makes spending social and visible instead of pay-to-win; others thank the buyer.",
         logic="Purchase (developer product) -> server flag luck_mult for D minutes -> banner 'Name boosted the server!' -> stacks extend time, not power.",
         parameters="2x luck for 15-30 min; extend duration on repeat buys; cap stacking.",
         failure_modes="Players server-hop to boosted servers (fine, it fills them) or wait for others to pay.",
         security="Grant only from ProcessReceipt; idempotent receipts.",
         tests="Boost applies to all, expires on time, receipt processed once.")
mechanic("m-day-night-survival", "Short days, dangerous nights, safe light",
         "Gather during short days; survive escalating nights near a light source that keeps the monster away.",
         "core-loops", ["99-nights"], src("n99_gg", "n99_pcg"),
         problem="A rhythm of calm then pressure gives every few minutes a climax and a natural goal (survive N nights).",
         logic="Cycle: day (gather/explore) -> night (threat AI hunts outside the safe radius) -> difficulty(night) rises. Fuel keeps the safe radius alive.",
         parameters="Days of a few minutes; safe radius depends on fuel; threats scale with night number and player count.",
         failure_modes="One player can doom a team (protect with roles); late nights too hard for small groups (scale by players).",
         tests="Monster never enters a lit radius; difficulty curve per night; fuel burn rate.")
mechanic("m-duel-pads", "Step-on duel pads, first to five",
         "Players start a match instantly by standing on a pad; short first-to-5 rounds.",
         "combat", ["rivals"], src("riv_page", "riv_rw"),
         problem="Removes queue friction: fighting within seconds of joining.",
         logic="Pads A/B; when both occupied -> countdown -> arena instance -> rounds until a side reaches 5 -> return to lobby with keys earned.",
         parameters="1v1 to 5v5 pads; 3-5 s countdown; keys per match win/loss.",
         security="Hit validation on the server (raycast checks, rate limits); anti-teleport.",
         tests="Both pads occupied starts once; leaver handling; score to 5 ends match.")
mechanic("m-cosmetic-only", "Sell looks, never power (competitive games)",
         "Monetize with skins, crates and passes that don't change stats; earn keys by playing.",
         "monetization", ["rivals", "mm2"], src("riv_case", "earners", "mm2"),
         problem="Keeps matches fair, which keeps competitive players (and spenders) long-term.",
         logic="Weapon stats fixed per weapon; skins only change visuals/effects; keys earned by play open crates; battle pass for goals.",
         failure_modes="Odds must be disclosed; no gameplay advantage from visual effects (hit boxes stay identical).",
         tests="Skins don't change damage/hitbox; crate odds sum to 100% and are shown.")
mechanic("m-admin-live-event", "Live developer event before each update",
         "Before a weekly update, developers trigger rare weather, restocks and spawns live for everyone.",
         "retention", ["grow-a-garden"], src("gag_sk", "gag_beebom"),
         problem="Concentrates players at one time (good for the charts and for the update launch).",
         logic="Admin panel (developer-only, server-checked) to start event weather/restock/spawn; announce time in-game and on Discord; then ship the update.",
         parameters="30-60 minutes; same weekday/time each week.",
         failure_modes="If regular play feels worthless outside events, retention suffers between them.",
         security="Admin commands only for listed developer user ids, checked on the server; log every use.",
         tests="Non-admins can't trigger; effects end on time.")
mechanic("m-weather-mutations", "Server-wide weather that mutates items",
         "Random or scheduled weather affects all players and can add value-multiplying mutations.",
         "rng", ["grow-a-garden"], src("gag_ginx"),
         problem="Adds surprise and jackpots to a calm loop; gives a reason to be online when it happens.",
         logic="Weather scheduler -> active weather -> per tick chance to apply mutation to exposed items (mult value, visual tag).",
         parameters="Several standard weathers + rare event ones; mutation multipliers 2x-50x.",
         tests="Probabilities over many ticks; mutation stacking rules; weather persists across server restart rules.")
mechanic("m-hidden-roles", "Hidden roles in short rounds",
         "Each round secretly assigns one hunter, one protector and everyone else; short rounds.",
         "core-loops", ["mm2"], src("mm2"),
         problem="Creates a new social story every few minutes with tiny content needs.",
         logic="Round start -> secret role assignment (server) -> roles' tools -> win conditions -> lobby. Role chances can be boosted by passes (careful).",
         failure_modes="Teamers sharing roles via voice/Discord; leavers; spawn camping.",
         security="Roles never sent to other clients; validate kills server-side.",
         tests="Exactly one of each special role; win conditions; role secrecy.")
mechanic("m-trading", "Trading as part of progression",
         "Players can trade items safely; some collections can only be completed through trade.",
         "economy", ["adopt-me", "blox-fruits", "mm2"], src("lifespan", "bf_tl", "top100"),
         problem="Makes every player valuable to others and creates a long-lived player economy.",
         logic="Trade window: both add items -> both confirm -> 5 s countdown -> server re-verifies ownership -> atomic swap -> save both.",
         parameters="Account-age or level minimum to trade; trade cooldowns; value hints.",
         failure_modes="Scams (last-second swaps), duping on crashes, real-money trading.",
         security="Atomic server swap with ownership re-check; lock items during trade; full trade log.",
         tests="Swap is atomic; cancel mid-way returns everything; can't trade items you no longer own.")
mechanic("m-collection-index", "Collection index with payouts and variants",
         "A book of everything you can collect, with rewards for completing entries and rare variants (sizes, mutations, golden).",
         "loot", ["steal-an-egg", "throw-food", "steal-a-brainrot"], src("sae_secrets", "tffa_ax", "sab_rw"),
         problem="Gives a long-term goal and a reason to keep the common stuff.",
         logic="Index[species][variant] = discovered; first discovery pays out; full page bonus; show silhouettes of undiscovered entries.",
         tests="First discovery pays once; silhouettes hide names until found.")
mechanic("m-counter-tools", "Counter-play items that make carriers drop loot",
         "Cheap tools (bats, traps) let defenders force a thief to drop what they carry.",
         "combat", ["steal-an-egg"], src("sae_traps"),
         problem="Gives defenders agency, so stealing is a contest, not a free win.",
         logic="Bat hit or trap contact -> carrier stunned S s, carried item dropped at position.",
         parameters="Trap hold ~5 s; trap limits per player; cooldowns.",
         security="Hit checks on the server; trap ownership and limits server-side.",
         tests="Drop on hit; trap limit; can't trap your own team.")
mechanic("m-character-roster", "Play as unlockable characters with abilities",
         "Instead of the avatar, players pick a character with its own stats/abilities; unlocking more is a goal.",
         "mechanics", ["dandys-world"], src("dandy_df", "dandy_ant"),
         problem="Each character is a playstyle and a collectible; distinct characters drive fan art and theories.",
         logic="Character select -> apply rig/abilities -> per-character stats; unlock by currency/achievements.",
         tests="Abilities apply/remove on swap; locked characters can't be picked.")
mechanic("m-update-holiday", "Updates as holidays (teasers, countdown, launch event)",
         "Announce big updates weeks ahead with teasers and a countdown; ship on a weekend with a live event.",
         "retention", ["blox-fruits", "grow-a-garden", "adopt-me", "dandys-world"], src("top100", "bf_tl", "gag_sk"),
         problem="Pulls lapsed players back all at once and spikes the charts on launch day.",
         logic="In-game countdown board + Discord/Trello teasers -> pre-update event (2x luck / admin event) -> update -> new codes.",
         parameters="Small update every 1-3 weeks, big one every 4-6; avoid gaps over 6 weeks.",
         failure_modes="An update that disappoints can drop players (MM2 -61% in one week of Nov 2026).",
         tests="Countdown matches release; codes expire correctly.")
mechanic("m-first-minute", "A reward within 60 seconds",
         "The first minute must give the player something they own (pet, fruit, unit), with no long tutorial.",
         "first-minute", ["adopt-me", "blox-fruits", "steal-an-egg"], src("top100", "disc_news"),
         problem="Day-1 retention is the first signal Roblox's home page uses; a slow start loses players before they see the fun.",
         logic="Spawn -> one short prompt -> guaranteed reward -> show the next goal. Tutorial is learning by doing.",
         tests="Timestamp from join to first reward under 60 s on a mobile device.")
mechanic("m-party-bonus", "Friends make you stronger",
         "Party XP or co-op-only rewards so playing with friends is the rational choice.",
         "retention", ["blox-fruits", "99-nights", "brookhaven"], src("top100"),
         problem="Co-play raises retention and brings new players in; the home-page algorithm values engaged, returning players.",
         logic="Party members within range share kills/XP + bonus 20-50%; some bosses/rewards need 2+ players; invite button with reward.",
         failure_modes="Solo players feel punished: keep a solo path, just slower.",
         tests="Bonus applies only within range; no XP farming with idle alts (activity checks).")

pack = {"id": "frontpage-2026-11", "version": 1, "title": "Roblox front page study (Nov 2026)",
        "researched": "2026-11-30", "books": BOOKS, "entries": E, "links": LINKS}
out = Path(__file__).resolve().parent.parent / "library" / "knowledge-seed" / "frontpage-2026-11.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(pack, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(E)} entries, {len(BOOKS)} books, {len(LINKS)} links -> {out}")
