---
name: devforum-research
description: Use when you hit a Roblox engine bug, an API you're unsure about, or need to know how other devs solved something. Searches the Roblox DevForum and official docs before guessing.
---
# DevForum research

Sources, in order of trust:
1. **create.roblox.com/docs** - official API reference.
2. **devforum.roblox.com** sections:
   - *Updates > Announcements / Release Notes* - new or changed APIs, deprecations.
   - *Help and Feedback > Scripting Support* - "how do I X" threads with solved answers.
   - *Bug Reports* - check here before assuming a bug is in our code (engine bugs happen).
   - *Feature Requests* - tells you if something just isn't possible yet.
   - *Resources > Community Resources* - open-source modules (ProfileStore etc).
   - *Collaboration > Talent Hub* - where devs get hired / post commissions.
3. GitHub repos linked from those threads.

## How
- Search: `site:devforum.roblox.com <specific error or API>`. Use the exact error text.
- Prefer threads with a marked Solution and recent dates. Anything pre-2022 may use old APIs
  (wait, spawn, delay, BodyVelocity) - translate to current ones.
- Write what you found to `vault/research/<topic>.md`: the answer, link, date checked.
- Never paste big chunks of someone's post; summarize and link.
