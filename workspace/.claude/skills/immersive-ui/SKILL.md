---
name: immersive-ui
description: Use for shop, daily, pet index, merchant or settings menus that should float and tilt in 3D in front of the camera with the world blurred behind (approved pictures U17-U21). Ready-made module, MIT, by momentumcash.
---
# 3D floating menus

Look at approved/U17 to U21 first (find_references "3d shop"). One 3D menu style per game: all main menus or none.
Call `add_3d_menu` once. It puts `ImmersiveUI.luau` in `src/client/ui/`. Don't rewrite or shorten the module.

```lua
local ImmersiveUI = require(script.Parent.Parent.ui.ImmersiveUI)     -- from src/client/controllers
local panel = ImmersiveUI.new({ Name = "Shop", DesignSize = Vector2.new(1100, 720), ScreenHeight = 0.72, HideOtherGuis = false, HideGuis = { sideButtons } })
shopFrame.Size = UDim2.fromScale(1, 1)
shopFrame.Parent = panel.Content                 -- built from src/client/ui/kit as usual, sized in DesignSize pixels
closeButton.Parent = panel:AddLayer(0.35)        -- title, close and main button on a front layer: the parallax sells the 3D
openButton.Activated:Connect(function() panel:Toggle() end)
```

- One panel is open at a time. Switch pages with `panel:SetContent(frame)`. Gate game input with `panel:OnModalChanged(fn)`.
- Remove open/close tweens on the menu's own Position and Size: the panel animates.
- Our UI kit scales with the screen. Inside the panel sizes are DesignSize pixels, so no UIScale from the viewport there.
- Sliders and drags: `panel:ScreenToCanvas(input.Position, false, track)`, not raw screen pixels.

## Numbers
Tilt (6, 4.5) degrees, calm game (4, 3), reduced motion `Vector2.zero`. Blur 18; 10 to 12 if the world must stay readable.
Phones: ScreenHeight 0.85 to 0.9. Buttons still under 44 px, or an old phone lags: `Flat = true` (same menu, no 3D).

## Check
- Normal ScreenGuis always draw over a 3D panel. Hide the ones that overlap with `HideGuis`.
- Studio's `screen_capture` doesn't draw these panels: an empty picture is not a bug. Check `panel.IsOpen`, the console and
  `phone_ui_check`, and ask the user for one look.
- Mouse stuck in the middle: the camera script wins. Raise `RenderPriority` or skip it while the attribute `ImmersiveUIOpen` is true.
- Test closing: X, click outside, respawn, and opening a second menu.
