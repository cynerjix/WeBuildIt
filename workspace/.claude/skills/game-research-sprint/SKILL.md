---
name: game-research-sprint
description: Use when asked to research how to make the game better, or before a big plan. Study top GitHub repos and the best videos/articles on Roblox dev, retention, loops, UI, monetization and fun, then turn it into techniques mapped to OUR game.
---
# Game research sprint (the "make Claude learn game design" method)

Goal: not a summary of the internet. A short list of techniques we will actually apply.

## Topics, in this order
1. Roblox development (architecture, tools, what top devs do)  2. Player retention (D1/D7, sessions, return hooks)
3. Gameplay loops (core / meta loop, progression)  4. UI design (current Roblox UI trends, mobile first)
5. Monetization  6. What makes it fun (feel, juice, social, surprise)

## Sources
- GitHub: search for Roblox templates/frameworks/skills with recent commits and real stars; read READMEs.
- Videos: aim for the top ~20 per topic by views and recency (YouTube search pages, channel lists, DevForum links
  to talks, RDC talks). You often can't read a transcript: use title, description, chapters, pinned comments,
  and articles that summarize them. Mark each technique with HOW you know it (watched transcript / description / article).
- If the user attached videos (vault/uploads/*_frames), study the frames: they are the best source.
- DevForum (devforum-research skill), Roblox Creator docs, postmortems from successful devs.

## Output
1. `vault/research/sources-<topic>.md`: source, date, one-line takeaway. Links, not copies.
2. `vault/research/techniques.md`: the library. Each technique:
   `### Name` · what it is · why it works (player psychology) · evidence (which sources) · effort (S/M/L).
3. `vault/research/apply-to-our-game.md`: the top 10 techniques ranked for THIS game (read vault/project.md),
   each with the concrete change and which agent would build it. The Planner reads this before planning.
Keep it honest: if a claim is just one creator's opinion, say so.
