--!strict
-- CurrencyCounter.new({ icon, value?, position? }) -> counter
-- counter:Set(n) updates it (abbreviated 1.2K / 3.4M, with a little bump when it goes up).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local Style = require(ReplicatedStorage.Shared.config.Style)
local Util = require(script.Parent.Util)

export type Props = {
	icon: string?,
	value: number?,
	position: UDim2?,
	anchor: Vector2?,
	parent: Instance?,
}

export type Counter = {
	Frame: Frame,
	Value: number,
	Set: (self: Counter, n: number) -> (),
}

local CurrencyCounter = {}

function CurrencyCounter.new(props: Props): Counter
	local f = Instance.new("Frame")
	f.Name = "CurrencyCounter"
	f.Size = UDim2.fromScale(0.2, 0.1)
	f.Position = props.position or UDim2.fromScale(0.02, 0.15)
	f.AnchorPoint = props.anchor or Vector2.zero
	f.BackgroundColor3 = Style.Colors.Dark
	f.BackgroundTransparency = 0.2
	Util.round(f, UDim.new(0.5, 0))
	Util.aspect(f, 3.2)

	local icon = Instance.new("ImageLabel")
	icon.Name = "Icon"
	icon.BackgroundTransparency = 1
	icon.Image = props.icon or ""
	icon.Size = UDim2.fromScale(0.28, 0.8)
	icon.Position = UDim2.fromScale(0.04, 0.1)
	icon.ScaleType = Enum.ScaleType.Fit
	icon.Parent = f

	local label = Instance.new("TextLabel")
	label.Name = "Amount"
	label.Size = UDim2.fromScale(0.62, 0.75)
	label.Position = UDim2.fromScale(0.34, 0.125)
	Util.text(label, "0", Style.Fonts.Title, Style.Colors.Accent)
	label.TextXAlignment = Enum.TextXAlignment.Left
	label.Parent = f

	local scale = Instance.new("UIScale")
	scale.Parent = f

	local counter = { Frame = f, Value = 0 } :: any
	function counter:Set(n: number)
		local went_up = n > self.Value
		self.Value = n
		label.Text = Util.abbreviate(n)
		if went_up then
			scale.Scale = 1.12
			TweenService:Create(scale, TweenInfo.new(0.2), { Scale = 1 }):Play()
		end
	end
	counter:Set(props.value or 0)
	f.Parent = props.parent
	return counter :: Counter
end

return CurrencyCounter
