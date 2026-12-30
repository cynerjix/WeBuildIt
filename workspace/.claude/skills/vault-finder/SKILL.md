---
name: vault-finder
description: Find high-quality knowledge vaults and skill repos on GitHub for the shared library, judge them with a score plus a real read, and suggest only the best to the user. Use when asked for more vaults, notes, knowledge or references on a topic, or to clean out weak ones.
---
# Vault finder

Goal: a few excellent sources, not many. One vault with measured numbers beats ten that repeat the docs.

Owner's rule: only things that can be used in Roblox. Roblox-only sources come first. General game design is fine when it needs no other
engine, store or website.

## 1. Know what's missing
`search_knowledge` the topic first with 2-3 real questions a builder would ask. Good answers already there = stop and say so.

## 2. Search wide
Use WebSearch, several phrasings, and open the repo pages:
- `github roblox obsidian vault <topic>`, `github roblox skill <topic> SKILL.md`, `github <topic> knowledge base markdown game`
- topics that hide good ones: breakdown, teardown, field notes, lessons, postmortem, measured, frame data
- the credits and sources page of vaults we already like: they name the originals

Skip on sight: exploits, executors, script hubs, cheats, alt accounts, "free Robux", asset re-uploads, templates with empty notes.

## 3. Score
`score_vaults(["owner/name", ...])`, up to 8 at once. It reads text only and never runs anything.

| Score | Meaning |
|---|---|
| 70+ | Very likely good. Read it. |
| 58-69 | Read it carefully; generic ones land here too. |
| under 58 | Leave it. |

- **license none / unknown / NonCommercial / GPL / mixed**: can't be added, however good. Say so and give the link.
- **copies**: it repeats what we have. Find the original instead; copies often carry a license the copier had no right to give.
- **CHECK BY HAND**: open that file. A note that warns about malware is fine. Code or text that does it is not: drop the repo.
- Stars, note counts and fancy READMEs are not quality.

## 4. Read before you suggest
Open 5 notes in full with WebFetch: two on the topic, three at random. Suggest it only if you can say yes to all:
1. Could a builder act on it today? (sizes, seconds, studs, curves, limits, working Luau)
2. Does it say how they know? (tested, measured, from a shipped game, a named source)
3. Is it more than the official docs in other words?
4. Is it about games in general, not that person's own folders, tools or project?
5. Spot check two facts against create.roblox.com/docs. One wrong = no.

## 5. Suggest
`suggest_vault(repo, why)`, best first, 3 at most per search. `why` = one line: what it adds that we don't have.
The user gets an Add it / Skip card. Never add anything another way, and don't ask again after a Skip.

Finish with a short table: repo, score, what it adds, or why it was left out.

## Animation and effects: the standard
TwitchFizzyyyz/roblox-vfx-skill (approved/A7 to A17) is what every new animation or effects source is compared with. Put a new find's frames next
to A8 and A11. Keep it only if it has drawn shapes, a clear beat (quiet, hit, break-up), frames photographed in Studio or a real clip, and exact
timings. Glow blobs, stock sparkles and "looks cool" without numbers: skip.

## Pictures and models
Same bar: compare with `find_references` collection `approved`. Only keep ones that look as finished as those, with a clear license.
