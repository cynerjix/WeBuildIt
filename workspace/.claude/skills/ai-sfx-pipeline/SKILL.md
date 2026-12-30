---
name: ai-sfx-pipeline
description: Use when the game needs sound effects. Plan prompts with a shared style line, price it first, check takes for silence/late hits/loudness, upload, then play random takes at random pitch. Based on how YorusDevs made all his SFX with AI.
---
# AI sound effects (YorusDevs workflow)

## 1. Plan (no generating yet)
- Make a moment table in `vault/sounds.md`: name, when it plays (event or animation marker like
  Chop:Hit), max length, how many takes (2-4 for repeated sounds), linked VFX.
- Every prompt = what it is + one **shared style line** (e.g. "punchy, dry, arcade fantasy, no music,
  no reverb tail") so all sounds feel like one game.
- **Price it first**: count takes × seconds × the tool's price and show the user before anything is
  generated (fal/replicate style APIs charge per second or per call).
- Request each with `request_asset` kind `sound`.

## 2. Check every take
- Empty / silent takes. **Silence before the sound** (>30 ms makes hits feel laggy).
- **Late hits** on markers: build-up before the impact makes it land after the animation.
- Too long, clipping, loudness way off from the others. Trim silence, match loudness.

## 3. Upload
User uploads with their account; audio goes through **moderation**. Only use ids that passed.
Put approved ids in `src/shared/config/Sounds.luau`.

## 4. Play it well
- Random approved take + random pitch (e.g. 0.95-1.05) so repeats don't sound robotic.
- Quieter if the same sound repeats too fast (min interval). 3D sounds on parts, UI sounds 2D.
- Fire sound + VFX on the same animation marker so they land together.
