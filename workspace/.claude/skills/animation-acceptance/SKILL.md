---
name: animation-acceptance
description: Use when adding or checking character animations (attacks, walks, emotes), especially with held items or both R15 and R6 rigs. The checks YorusDevs runs so animations don't look broken.
---
# Animation acceptance checks (YorusDevs workflow)

Check every clip, every frame, from the same camera each time:
- **Feet on the floor**: grounded clips never float or sink.
- **No sliding**: planted feet move at the speed the game actually moves the character (match WalkSpeed).
- **Root stays put** for in-place clips.
- **Hands on the grip**: a sword/tool stays in the hand all clip long, fingers around the handle,
  the prop never flies out.
- **No clipping**: the blade/prop never passes through the body (except the holding hand).
- **Loops close** (last frame matches the first) and **markers** (Hit, Footstep) sit on the action frame.
- **R15 and R6**: if the game allows both, make an R6 version too and check it the same way
  (Right Arm/Right Leg instead of hands/feet). Same length and marker timing as R15.

In Studio:
- After FBX import re-add any markers the import dropped, set Priority (Action for attacks) and Looped.
- Load each published id with AnimationClipProvider to confirm it loads.
- Playtest on tall, short and blocky avatars. Screenshot the hit frame from a fixed camera.
- Hook markers to sound + VFX (`GetMarkerReachedSignal("Hit")`) so they land on the same frame.
