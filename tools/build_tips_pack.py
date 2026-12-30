"""Builds library/knowledge-seed/creator-tips-2026-12.json: practical tips from Roblox creators that the user saved.

First batch: TikTok carousels by @whozJack (says he averages ~2,000 concurrent players and peaked at ~6,000), shared
as screenshots on 2026-12-02. These are one creator's advice, not measured facts, so every page is "inferred" and
says where it agrees or disagrees with Roblox's own docs (linked pages in the other packs).

    python tools/build_tips_pack.py
"""
import json
from pathlib import Path

PACK = "creator-tips-2026-12"
OUT = Path(__file__).resolve().parent.parent / "library" / "knowledge-seed" / f"{PACK}.json"
JACK = [{"title": "TikTok @whozJack: 'Tips for a successful Roblox game' carousels (screenshots shared by the user)",
         "url": "https://www.tiktok.com/@whozjack", "accessed": "2026-12-02"}]
E, LINKS = [], []


def tip(key, title, summary, body, category, links=(), tags=()):
    E.append({"key": key, "book": PACK, "title": title, "summary": summary, "body": body.strip(), "category": category,
              "status": "inferred", "kind": "guide", "scope": "global", "sources": JACK, "tags": [PACK, "creator-tips", *tags]})
    for other, kind in links:
        LINKS.append([key, other, kind])


NOTE = "\n\n_Creator advice from @whozJack (~2K average players online). Not measured by us; check it against your own Player stats._"

tip("tip-first-5-minutes", "The first 5 minutes decide your game",
    "Most players quit in the first few minutes, and Roblox ranks games by how long players stay; a weak start sinks a good late game.",
    """
- Most players who leave do it in the first few minutes.
- Roblox pushes games based on how long players stay; if they leave at minute 2, the game looks bad to the algorithm no matter how good the late game is.
**Agrees with Roblox's docs:** onboarding is measured by Day-1 retention and treated as a funnel; the home page values retention.
**Do:** make the first 5 minutes the most polished part of the game; put the fun up front.""" + NOTE,
    "first-minute", [("game-design-2026-12:gd-onboarding", "agrees"), ("frontpage-2026-11:discovery-algorithm", "related")])

tip("tip-pace-progression", "Pace progression: an upgrade every 20-30 seconds at first",
    "Early upgrades every 20-30 s, then stretch the gaps gradually; a sudden wall in the first 10 minutes is where most players quit.",
    """
- Don't slow progress down all at once.
- **Early upgrades should come every 20-30 seconds**, then the gaps grow gradually.
- A sudden wall (an upgrade that suddenly takes far longer) in the first 10 minutes is where most players quit.
- Test your first 10 minutes yourself and write down every moment you'd get bored.
**How we use it:** when setting prices, check the time-to-afford for each of the first ~20 upgrades at the starting income; no step should jump more than ~1.5-2x the previous wait early on (our inference). The Playtester's first-10-minutes run notes every boring moment.""" + NOTE,
    "progression", [("game-design-2026-12:gd-onboarding", "related"), ("game-design-2026-12:gd-economy", "related")], ("pacing",))

tip("tip-tutorial-show-dont-tell", "Tutorials: show, don't tell",
    "Players skip walls of text: guide with a beam of light to the spot and an arrow over the thing to use.",
    """
- Make the tutorial as self-explanatory as possible; players don't read walls of text.
- Make it interactive instead: e.g. "run here and open this egg" = a **beam of light** guiding them there and an **arrow above the egg**.
**Agrees with Roblox's docs:** visual cues in the player's line of sight beat text (onboarding techniques).
**Roblox build:** a Beam between the player's HumanoidRootPart attachment and the target, a BillboardGui arrow above the target, removed when the step is done.""" + NOTE,
    "first-minute", [("game-design-2026-12:gd-onboarding", "agrees"), ("frontpage-2026-11:m-first-minute", "related")], ("tutorial",))

tip("tip-limited-events", "Weekend and limited-time events",
    "A weekend event or limited reward brings lapsed players back and gives you something to promote; announce it in-game and on socials a day ahead.",
    """
- A weekend event or limited-time reward gives lapsed players a reason to come back, and gives you something new to promote.
- Events can spike players online **without a full update**.
- Announce them **in-game and on socials at least a day ahead**.
**Agrees with:** the AI-made hits' weekly events (their peaks fell on event days) and Roblox's live-ops guide (limited-time events as cadence content).""" + NOTE,
    "retention", [("ai-hits-2026-12:ai-m-event-cadence", "agrees"), ("game-design-2026-12:gd-liveops", "agrees")], ("liveops",))

tip("tip-watch-drop-off", "Watch where players quit and fix one spot at a time",
    "Use Roblox analytics to find where people leave in the first session and fix that exact spot; one confusing screen or slow upgrade can cost half your players.",
    """
- Check Roblox analytics for **where** people leave in their first session, and fix that exact spot.
- One confusing screen or one slow upgrade can cost you half your players.
- Fix **one drop-off at a time** (so you know which fix worked).
**How we use it:** track funnel steps as custom events (e.g. joined → first egg → first upgrade → first rebirth) and compare before/after each fix; our update-result pages and the agent exam help measure it.""" + NOTE,
    "retention", [("game-design-2026-12:gd-kpis", "related"), ("game-design-2026-12:gd-onboarding", "related")], ("analytics",))

tip("tip-dev-products", "Developer products: spin packs and a cheap starter pack",
    "Dev products may out-earn game passes: sell wheel spins in packs of 10/50/100 and a cheap starter pack.",
    """
- You need game passes in the shop, but developer products are arguably bigger earners.
- Sell things like **wheel spins in packs of 10, 50 and 100**.
- Sell a **starter pack** cheaply (the creator suggests around 49 Robux).
- The creator also suggests showing a crossed-out "true value" like 999 Robux next to the real price.
**Caution (ours):** only show a crossed-out price if the items really were sold for that price; made-up "was" prices are misleading, and many players are kids. Show what's inside the pack instead. Every dev product needs a correct ProcessReceipt (see the Roblox handbook).""" + NOTE,
    "monetization", [("roblox-dev-2026-12:rd-process-receipt", "uses"), ("game-design-2026-12:gd-monetization-roblox", "related")], ("monetization",))

tip("tip-contextual-offers", "Small offers at the right moment",
    "Cheap microtransactions add up and raise spend per player; offer to skip the rest when a player is ~75% of the way to a new area or rebirth.",
    """
- Selling things for ~5 Robux looks like nothing, but thousands of buyers add an income source and raise average spend per player (which the creator says helps Roblox push the game).
- Make offers pop up at convenient moments: e.g. when a player is **75% of the way** to affording a new area or a rebirth, offer to skip the rest for a small amount.
**Note:** Roblox's own guide says pay-to-skip *timers* are unpopular on Roblox; this is different (an optional shortcut the player is close to earning anyway). Keep it rare, dismissible, and never block play behind it.""" + NOTE,
    "monetization", [("game-design-2026-12:gd-monetization-roblox", "related")], ("monetization",))

tip("tip-thumbnails", "Thumbnails decide whether anyone clicks",
    "A great core loop gets no players with a bad thumbnail; get core loop, monetization and thumbnails right before publishing.",
    """
- The core loop matters most, but without a good thumbnail the click-through rate (CTR) stays low, and the best game in the world still gets no players.
- Before publishing, prioritize: **a good core loop, good monetization and good thumbnails**.
**Agrees with:** the front-page study (a thumbnail gets the first look; retention keeps you there). Show the game's one verb in the thumbnail.""" + NOTE,
    "research", [("frontpage-2026-11:discovery-algorithm", "related"), ("frontpage-2026-11:our-checklist", "related")], ("thumbnails",))

tip("tip-favorite-prompt", "Ask for a favorite right after a cool moment",
    "Prompt players to favorite the game after a high point (e.g. hatching a rare pet); favorites show on friends' profiles and bring more players.",
    """
- Show a favorite prompt in-game after cool moments, e.g. hatching a rare pet.
- More favorites → more people see your game on their friends' profiles → they join and favorite too (a multiplier effect).
**Roblox build:** use Roblox's built-in favorite prompt (the Scripter checks the current API in the Creator Docs before using it); show it at most once per session and never in the first minute.""" + NOTE,
    "mechanics", [], ("social", "growth"))

tip("tip-friends-boost", "Friends boost: +10% per friend, up to 5",
    "Give +10% currency per friend in the server (max 5) and an invite button, so players bring friends and those friends bring theirs.",
    """
- Add a friends boost: **+10% currency per friend playing with you, up to 5 friends (+50%)**, plus an invite button.
- People invite their friends, and those friends invite theirs (multiplier effect part 2).
**Agrees with:** the front-page study (friends make you stronger: party XP bonuses). Use `SocialService:PromptGameInvite` for the invite; count friends with `Player:IsFriendsWith` on the server.""" + NOTE,
    "retention", [("frontpage-2026-11:m-party-bonus", "agrees")], ("social", "growth"))

tip("tip-welcome-badge", "A welcome badge everyone gets on join",
    "Award a welcome badge on first join: it appears on players' profiles, their friends see the game and join, and get the badge too.",
    """
- Add badges, especially a **welcome badge everyone gets on joining**.
- It shows up on profiles, friends see the game and join, and they get the badge too (multiplier effect part 3).
**Roblox build:** `BadgeService:AwardBadge(userId, badgeId)` on the server after the player loads, wrapped in pcall, checking `UserHasBadgeAsync` first.""" + NOTE,
    "mechanics", [], ("social", "growth"))

tip("tip-d1-d7", "Daily rewards for day 1 and day 7",
    "Focus on getting players back the next day and within 7 days; strong rewards on day 2 and day 7, because Roblox pushes games with higher D1/D7 retention.",
    """
- Focus on the core loop and on getting players to **rejoin the next day and within the next 7 days**.
- Strong daily rewards for the **next day and day 7** are key.
- Roblox pushes games much more with higher day-1 and day-7 retention.
**Agrees with Roblox's docs:** the home page ranks on D1, D2-7 and D8-28 retention (28-day view since June 2026).""" + NOTE,
    "retention", [("frontpage-2026-11:discovery-algorithm", "agrees"), ("game-design-2026-12:gd-kpis", "agrees")], ("retention",))

tip("tip-checklist", "Creator tips checklist (whozJack)",
    "Polish the first 5 minutes, upgrades every 20-30 s early, show-don't-tell tutorial, weekend events, fix drop-offs one at a time, dev product packs, contextual offers, thumbnails, favorite prompt, friends boost, welcome badge, D1/D7 rewards.",
    """
- [ ] First 5 minutes are the most polished part.
- [ ] Early upgrades every 20-30 s; no wall in the first 10 minutes.
- [ ] Tutorial uses a light beam + arrow, not text.
- [ ] Weekend/limited event planned and announced a day ahead.
- [ ] First-session funnel tracked; fix one drop-off at a time.
- [ ] Spin packs (10/50/100) and a cheap starter pack, with honest pricing.
- [ ] One contextual offer near 75% to a goal (dismissible).
- [ ] Thumbnail shows the core verb; tested before publishing.
- [ ] Favorite prompt after a high point; welcome badge on join.
- [ ] Friends boost +10% per friend (max 5) with an invite button.
- [ ] Day-2 and day-7 rewards.""" + NOTE,
    "first-minute", [(k, "summarizes") for k in ("tip-first-5-minutes", "tip-pace-progression", "tip-tutorial-show-dont-tell",
                                                  "tip-limited-events", "tip-dev-products", "tip-friends-boost", "tip-d1-d7")], ("checklist",))

pack = {"id": PACK, "version": 1, "title": "Creator tips (Dec 2026)", "researched": "2026-12-02",
        "requires": ["frontpage-2026-11", "ai-hits-2026-12", "roblox-dev-2026-12", "game-design-2026-12"],
        "books": [{"key": PACK, "title": "Creator tips: growing a Roblox game (whozJack)", "meta": {"pack": PACK, "shelf": "handbook"}}],
        "entries": E, "links": LINKS}
OUT.write_text(json.dumps(pack, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(E)} entries, {len(LINKS)} links -> {OUT}")
