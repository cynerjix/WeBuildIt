--!strict
-- ShopCard.new({ name, price, icon?, onBuy }) -> Frame
-- One item in a shop grid. Put cards in a ScrollingFrame with a UIGridLayout and
-- AutomaticCanvasSize = Y, so every card can be scrolled to (the phone UI check flags cards past the canvas).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Style = require(ReplicatedStorage.Shared.config.Style)
local Util = require(script.Parent.Util)
local Button = require(script.Parent.Button)

export type Props = {
	name: string,
	price: number,
	icon: string?, -- rbxassetid://...
	currencyIcon: string?,
	onBuy: () -> (),
	parent: Instance?,
}

local ShopCard = {}

function ShopCard.new(props: Props): Frame
	local card = Instance.new("Frame")
	card.Name = "ShopCard_" .. props.name
	card.Size = UDim2.fromScale(1, 1) -- the grid layout decides the real size
	card.BackgroundColor3 = Style.Colors.Secondary
	Util.round(card, UDim.new(0.1, 0))
	Util.stroke(card)
	Util.aspect(card, 0.8)

	local img = Instance.new("ImageLabel")
	img.Name = "Icon"
	img.BackgroundTransparency = 1
	img.Image = props.icon or ""
	img.Size = UDim2.fromScale(0.7, 0.37)
	img.Position = UDim2.fromScale(0.5, 0.05)
	img.AnchorPoint = Vector2.new(0.5, 0)
	img.ScaleType = Enum.ScaleType.Fit
	img.Parent = card

	local name = Instance.new("TextLabel")
	name.Name = "ItemName"
	name.Size = UDim2.fromScale(0.9, 0.15)
	name.Position = UDim2.fromScale(0.05, 0.43)
	Util.text(name, props.name)
	name.Parent = card

	local buy = Button.new({
		text = Util.abbreviate(props.price),
		size = UDim2.fromScale(0.92, 0.37), -- 47px tall on a 667x375 phone
		position = UDim2.fromScale(0.5, 0.97),
		anchor = Vector2.new(0.5, 1),
		color = Style.Colors.Accent,
		ratio = 2,
		onClick = props.onBuy,
		parent = card,
	})
	buy.Name = "Buy"

	card.Parent = props.parent
	return card
end

-- a ready ScrollingFrame + grid for cards (canvas grows with the cards)
function ShopCard.grid(parent: Instance): ScrollingFrame
	local list = Instance.new("ScrollingFrame")
	list.Name = "ShopGrid"
	list.Size = UDim2.fromScale(1, 1)
	list.BackgroundTransparency = 1
	list.CanvasSize = UDim2.fromScale(0, 0)
	list.AutomaticCanvasSize = Enum.AutomaticSize.Y
	list.ScrollingDirection = Enum.ScrollingDirection.Y
	list.ScrollBarThickness = 6
	local grid = Instance.new("UIGridLayout")
	grid.SortOrder = Enum.SortOrder.LayoutOrder
	-- three cards per row, sized in pixels from the list's width. A Scale height would depend on the canvas,
	-- and the canvas grows with the cards
	local function fit()
		local w = math.max(1, math.floor(list.AbsoluteSize.X * 0.3))
		local gap = math.floor(w * 0.1)
		grid.CellSize = UDim2.fromOffset(w, math.floor(w / 0.8))
		grid.CellPadding = UDim2.fromOffset(gap, gap)
	end
	list:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	fit()
	grid.Parent = list
	list.Parent = parent
	return list
end

return ShopCard
