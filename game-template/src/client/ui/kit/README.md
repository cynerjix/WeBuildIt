# UI kit

Ready UI parts for the UI Builder (and anyone making screens). Use these first; only build a new part when
none of them fits, and then add it here so the next screen can reuse it.

Every part:
- reads colors, fonts, corner radius and press/open timings from `src/shared/config/Style.luau`
  (the code copy of `vault/design/style-guide.md`; the Asset Artist keeps them in sync)
- sizes with Scale + `UIAspectRatioConstraint`, so it fits a 667x375 phone and doesn't blow up on PC
- uses `TextScaled` with a `UITextSizeConstraint` (min 14 px), buttons are big thumb targets
- is `--!strict`

| part | make it | notes |
|---|---|---|
| Button | `Button.new({text, onClick, size?, position?, color?, ratio?})` | shrinks when pressed |
| Panel | `local win, content = Panel.new({title, onClose?})` · `Panel.open(win)` | close button top-right, pop open |
| ShopCard | `ShopCard.new({name, price, icon?, onBuy})` · `ShopCard.grid(content)` | grid has AutomaticCanvasSize = Y |
| CurrencyCounter | `local c = CurrencyCounter.new({icon})` · `c:Set(1234)` | shows 1.2K, bumps when it goes up |
| Toast | `Toast.show(screenGui, "Bought!", "good")` | one at a time, below the top bar |
| TabBar | `TabBar.new({tabs = {"Items","Pets"}, onSelect})` | selected tab = Primary color |

Example shop (in a controller under `src/client/controllers/`):

```lua
local kit = script.Parent.Parent.ui.kit
local Panel = require(kit.Panel)
local ShopCard = require(kit.ShopCard)
local Items = require(game.ReplicatedStorage.Shared.config.Items)

local gui = Instance.new("ScreenGui")
gui.Name = "Shop"
gui.ResetOnSpawn = false
gui.Parent = game.Players.LocalPlayer:WaitForChild("PlayerGui")
local win, content = Panel.new({ title = "Shop", parent = gui })
local grid = ShopCard.grid(content)
for id, item in Items do
	ShopCard.new({ name = item.name, price = item.price, parent = grid, onBuy = function()
		-- fire the buy remote from Remotes.luau here
	end })
end
Panel.open(win)
```

Script-built UI like this only exists in play mode, so check it with the `phone_ui_check` team tool during a
playtest (it looks inside the ScrollingFrame and flags cards that can't be scrolled to).
