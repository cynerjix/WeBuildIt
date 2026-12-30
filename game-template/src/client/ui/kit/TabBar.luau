--!strict
-- TabBar.new({ tabs = {"Items", "Pets"}, onSelect = function(name) end }) -> bar
-- A row of buttons; the picked one uses the Primary color, the rest Secondary. bar:Select("Pets").
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Style = require(ReplicatedStorage.Shared.config.Style)
local Button = require(script.Parent.Button)

export type Props = {
	tabs: { string },
	onSelect: (name: string) -> (),
	size: UDim2?,
	position: UDim2?,
	parent: Instance?,
}

export type Bar = {
	Frame: Frame,
	Selected: string,
	Select: (self: Bar, name: string) -> (),
}

local TabBar = {}

function TabBar.new(props: Props): Bar
	local f = Instance.new("Frame")
	f.Name = "TabBar"
	f.BackgroundTransparency = 1
	f.Size = props.size or UDim2.fromScale(1, 0.28) -- in a default Panel that is 46px on a phone
	f.Position = props.position or UDim2.fromScale(0, 0)
	local layout = Instance.new("UIListLayout")
	layout.FillDirection = Enum.FillDirection.Horizontal
	layout.Padding = UDim.new(0.02, 0)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = f

	local buttons: { [string]: TextButton } = {}
	local bar = { Frame = f, Selected = "" } :: any
	function bar:Select(name: string)
		self.Selected = name
		for n, b in buttons do
			b.BackgroundColor3 = if n == name then Style.Colors.Primary else Style.Colors.Secondary
		end
		props.onSelect(name)
	end

	local w = 1 / math.max(#props.tabs, 1) - 0.02
	for i, name in props.tabs do
		local b = Button.new({
			text = name,
			size = UDim2.fromScale(w, 1),
			ratio = 2.5,
			onClick = function()
				bar:Select(name)
			end,
			parent = f,
		})
		b.Name = "Tab_" .. name
		b.LayoutOrder = i
		buttons[name] = b
	end
	f.Parent = props.parent
	if props.tabs[1] then
		bar:Select(props.tabs[1])
	end
	return bar :: Bar
end

return TabBar
