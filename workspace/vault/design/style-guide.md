---
status: template   # the Asset Artist changes this to "approved" once the Critic and you sign off
---
# Style guide (every helper reads this before making anything players see)

> TEMPLATE: not filled in yet. The Asset Artist writes this in round 1. Until then, builders use simple
> placeholders and nobody adds final colors, fonts or effects.

## Mood in one line
(e.g. "bright, toy-like, chunky, friendly. Like a Saturday morning cartoon.")

## Reference games / images
- (2-4 Roblox games or uploaded images this should feel like, and WHAT to take from each)

## Colors (hex). Use only these, plus white/black
| role | hex | used for |
|---|---|---|
| primary | | main buttons, important highlights |
| secondary | | panels, secondary buttons |
| accent | | rewards, currency, "new!" |
| danger | | close, warnings, damage |
| dark | | text, outlines |
| light | | panel backgrounds |
| world 1-4 | | ground, paths, buildings, nature |

## Materials
- Allowed: (e.g. SmoothPlastic, Plastic, Wood, Grass). Avoid: (e.g. Neon except glowing pickups, Glass)

## Fonts
- Titles: (one font, e.g. FredokaOne)  · Body/buttons: (one font, e.g. GothamBold). Max 2 fonts in the whole game.

## UI kit
- Corner radius: (e.g. UICorner 0.2 scale) · Outline: (UIStroke 3px dark) · Shadow: (yes/no, how)
- Buttons: min 44x44 px on a phone, label + icon, pressed = shrink to 0.92 + click sound
- Panels: one open at a time, close button top-right, opens with a 0.15s pop
- Numbers: currency always with its icon, abbreviate 1.2K / 3.4M

## Characters / models
- Proportions, outline/no outline, detail level, triangle limits (see perf-budget.md)

## VFX
- Intensity (subtle / punchy), max particles per effect, color rules (rewards = accent color)

## Sound mood
- (e.g. light marimba music, soft clicks, big satisfying coin "ding")

## Never
- (things that would break the look, e.g. realistic textures, thin fonts, pure red text on green)
