---
name: game-economy
description: Use for currency, prices, rewards, upgrade costs, and progression pacing. Keeps the game from being too grindy or too easy.
---
# Game economy

All numbers live in `src/shared/config/` (Economy.luau, Items.luau, Products.luau). Never hardcode.

## Model it first
Write `vault/economy.md` with a table: minute of play → expected coins → what the player can buy.
Target pacing (adjust per genre):
- First upgrade within 30-60 seconds.
- A new unlock every 2-5 minutes in the first 20 minutes.
- Then sessions goals: something big each 15-30 min session.
- Rebirth/prestige when upgrades start costing > ~10 min of earning.

## Formulas
- Upgrade cost: `base * growth^level`, growth 1.15-1.5. Income per upgrade grows slower than cost.
- Rewards should feel big: show the number popping, round to nice values.
- Use a simple sim (a Lua/py script or a spreadsheet) to check time-to-unlock for each item.

## Rules
- Robux purchases speed things up; they never make free players unable to progress.
- 2x Coins pass = exactly 2x income. Don't let boosts stack into absurd numbers by accident.
- Watch inflation: every currency faucet (earning) needs a sink (spending).
- Changing prices after launch: tell the Director, old players' data must still make sense.
