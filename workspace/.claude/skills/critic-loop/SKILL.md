---
name: critic-loop
description: Use for anything judged by how it looks or feels (animations, VFX, UI, models, cutscenes). Builder makes it, the Critic reviews frame by frame, builder fixes, repeat until it passes (max 3 rounds). The Animation Critic Method.
---
# Critic loop

## Builders (VFX & Animation, UI Builder, Modeler, Asset Artist, Cinematic)
1. Make the thing. Capture evidence: for motion, 6-12 screenshots across the clip (or a preview page + frame list),
   from a fixed camera; for static things, 4 angles.
2. `assign_task("critic", "Review <what>. Files: <paths>. Goal: <what it should feel like>. Round N/3")`.
3. Apply every MUST-FIX from the review (animations: fix keyframes and easing curves, not just timing),
   capture again, send round N+1. Stop when the Critic says PASS or after round 3 (then report what's left).

## Critic review format (the Critic agent writes this)
```
VERDICT: PASS | FIX
SCORE: 1-10 (feel, readability, polish)
MUST-FIX:
- [frame 4-6] arm snaps from 90° to 10° in 2 frames: stiff. Ease out over 4 frames.
- [frame 9] foot slides 0.5 studs while planted.
NICE-TO-HAVE:
- anticipation pose before the slash (2-3 frames wind-up)
```
What to look for: stiff movement (linear easing everywhere), awkward poses (broken silhouette, limbs through body),
bad timing (no anticipation, no hold on impact, too floaty), unnatural transitions (pops between clips, root jumps),
VFX not matching the motion, unreadable at phone size. Be specific: frame, body part, what to change.
