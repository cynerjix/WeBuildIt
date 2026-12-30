---
name: figma-ui
description: Use for any UI/UX work when Figma is connected (a "[Figma]" line at the start of your job). Design screens in the game's Figma file, get the user's OK, build them in Roblox from the Figma frames, then compare Studio against Figma. Covers how Figma layout maps to Roblox UI objects.
---
# Figma → Roblox UI

Figma is the place where screens are designed and approved; Roblox is where they're built. One Figma file per game
(its link is in the "[Figma]" line). Only the UI Builder and Asset Artist change Figma; others only look.

## 1. Find or make the file
- If there's a link, use it. Otherwise `create_new_file` (Figma Design), name it "<Game> UI", then save the link with
  `set_figma_file` (Codex: `@figmafile <link>`). Never make a second file for the same game.
- One page per area: `Shop`, `HUD`, `Inventory`, `Menus`, `Components`.

## 2. Design (write to the canvas)
- Use Figma's own write workflow (`use_figma`; its `/figma-use` skill rules). Build from components and variables,
  never loose rectangles. Put buttons, cards, icons and panels on the `Components` page first, then build screens
  from instances.
- **Frames per screen, three sizes**: Phone 844×390 (landscape), Tablet 1194×834, Desktop 1920×1080. Design phone
  first: most Roblox players are on phones.
- Keep the **top-left 60×60 and the top bar** clear (Roblox menu, chat, leaderboard). Keep a 24 px safe margin on
  phones. Thumb buttons at least 48×48 (bottom corners).
- **Auto layout everywhere** (it becomes UIListLayout/UIPadding). Name layers the way they'll be named in Roblox
  (`BuyButton`, `PriceLabel`): the names carry over.
- Colors and text sizes from the game's style guide as Figma variables (`style-guide` skill).
- Show the states: normal / hover / pressed / disabled / locked, and the empty and loading states.
- Text that changes (prices, names, counts) uses real-looking long values so you see overflow early.

## 3. Get the user's OK (cheap, before any Roblox work)
- `get_screenshot` of the phone frame + link to the frame. Ask with `ask_user` (buttons): "Build it" / "Change
  something". Don't build an unapproved screen unless the plan already approved this exact design.

## 4. Build it in Roblox from the frame
- `get_design_context` on the approved frame (and `get_variable_defs` for colors/sizes). Don't eyeball screenshots
  when the context has exact values.
- Mapping:

| Figma | Roblox |
|---|---|
| Frame with auto layout (vertical/horizontal) | Frame + UIListLayout (FillDirection, Padding = gap, alignment) |
| Auto layout padding | UIPadding |
| Wrap / grid | UIGridLayout (CellSize from the child size) |
| Corner radius | UICorner (CornerRadius = UDim.new(0, r)) |
| Stroke | UIStroke (ApplyStrokeMode Border for frames) |
| Linear gradient | UIGradient (Color/Transparency sequence, Rotation) |
| Fill / hug sizing | Size in **Scale** for screen-level containers, Offset inside cards + UIScale for the whole UI |
| Constraints (pin to corners) | AnchorPoint + Position in Scale |
| Text | TextLabel/TextButton, FontFace from the style guide, TextScaled **off** + UITextSizeConstraint; RichText for mixed styles |
| Images/icons | export from Figma, upload through the asset flow (`asset-requests`), then ImageLabel; 9-slice with SliceCenter for panels |
| Drop shadow / glow | a separate image layer behind (`ui-layered-components`), not a blur |
| Component variants | one ModuleScript component with a state table (normal/hover/pressed/disabled) |

- One ScreenGui per area, `ResetOnSpawn = false`, `IgnoreGuiInset` only when you planned for the top bar.
- Use one UIScale driven by the screen size so the phone design scales up instead of designing every size twice.
- Never trust the client for prices or purchases: the UI only asks the server (`roblox-networking`).

## 5. Check against Figma
- In Studio, screenshot the built screen on a phone-sized viewport and compare it with `get_screenshot` of the same
  frame: spacing, sizes, colors, text overflow, touch targets. Fix differences before saying DONE.
- The Critic does the same comparison as its review (it can look at Figma but not change it).

## Cost and limits
- Reading Figma is rate-limited by Figma; writing to the canvas is free during Figma's beta and may become paid. Fetch a
  frame's context once and reuse it; don't re-read the whole file every step.
- Writing outside your drafts needs a Full seat on the user's Figma plan. If `use_figma` is refused, say so (ask_user)
  instead of retrying.
- Never paste secrets or private player data into Figma.
