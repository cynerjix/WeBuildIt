---
name: playtest-feedback
description: Use when judging whether the game is FUN, not whether it works. Play as a new player and report confusion, boredom, and good moments.
---
# Playtest like a real player

Pretend you're a 12 year old who just clicked the game from the front page with no idea what it is.

## Run
1. Fresh data (new player). Start a playtest, take a screenshot every ~10 seconds of play.
2. If the MCP can send input, actually walk/click through the main loop. If not, inspect what a
   player would see and read the UI text.
3. 2-player playtest if the game is social.

## Check (score each 1-5)
- **First 10 seconds:** do I know what to do? Is there something to click/walk toward?
- **First 60 seconds:** did I get a reward? Did a number go up?
- **Clarity:** can I read every button on a phone-size screen? Any jargon?
- **Juice:** do actions feel good (sound, particles, screen shake, number pop)?
- **Goal:** do I know what I'm working toward next?
- **Boredom:** where would I leave? Be honest.
- **Monetization feel:** pushy or fair?

## Report
Write `vault/playtests/<date>.md`: scores, top 3 problems (who should fix: ui/vfx/sound/economy/scripter),
top 3 things that are good, one-line verdict "would I play again". No code changes.
