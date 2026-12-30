---
name: ui-layered-components
description: Use for shop cards, buttons, inventory slots, menus that should look polished instead of flat. Layered images, 9-slice, one motion table, input states for mouse/touch/gamepad. Technique from YorusDevs.
---
# Layered UI components (YorusDevs workflow)

## Build each component from layers
A card or button is a transparent ImageButton holding stacked **white** images tinted with ImageColor3:
Glow (behind, a ring with an empty middle) → Base / glass → Edge (border) → item glow → Icon → labels → accent line.
White layers = one image set reused in every color.

## Stretching
Anything that changes size uses **9-slice** (`ScaleType = Slice`, `SliceCenter` = the stretchy middle).
Check SliceCenter stays inside the image size, or it stretches the corners.

## One motion table
Put every animation number in one place (`src/client/ui/Motion.luau`) and use it everywhere:
hoverScale 1.04, pressScale 0.98, hoverTime 0.12, pressTime 0.08, openTime 0.3, stagger 0.05,
disabled transparency 0.5, glow "breathe" while focused. Same numbers = UI feels like one product.

## States
- Default / Focused (hover or gamepad select) / Pressed / Disabled.
- Touch never hovers: reset focus after a tap. Gamepad: selection + A, and let your glow replace
  the default selection box. `Disabled` attribute turns off Interactable/Selectable and dims it.
- Roblox's GuiState values are Idle, Hover, **Press**, NonInteractable (there is no "Pressed").
- Menus open with components popping in one after another (stagger). Offer reduced motion.

## Check after import (he always finds these)
- A dark strip / edge at the border of an image (bad PNG edge or wrong slice).
- Text a size smaller than in the mockup (Roblox measures line height). Use TextScaled carefully,
  UITextSizeConstraint for minimums.
- Test in Device Emulator: desktop 1920x1080 and a landscape phone. Every button ≥ 44 px tall on phone.
- Screenshot both.
