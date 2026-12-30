--!strict
-- Button.new({ text, size?, position?, color?, onClick? }) -> TextButton
-- Scale sizing + aspect ratio, so it's a big thumb target on phones (44px+ at 667x375) and not huge on PC.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local Style = require(ReplicatedStorage.Shared.config.Style)
local Util = require(script.Parent.Util)

export type Props = {
	text: string,
	size: UDim2?,
	position: UDim2?,
	anchor: Vector2?,
	color: Color3?,
	ratio: number?, -- width / height, default 3
	onClick: (() -> ())?,
	parent: Instance?,
}

local Button = {}

function Button.new(props: Props): TextButton
	local b = Instance.new("TextButton")
	b.Name = "Button"
	b.AutoButtonColor = false
	b.Size = props.size or UDim2.fromScale(0.22, 0.14)
	b.Position = props.position or UDim2.fromScale(0, 0)
	b.AnchorPoint = props.anchor or Vector2.zero
	b.BackgroundColor3 = props.color or Style.Colors.Primary
	b.Text = ""
	Util.round(b)
	Util.stroke(b)
	Util.aspect(b, props.ratio or 3)

	local label = Instance.new("TextLabel")
	label.Name = "Label"
	label.Size = UDim2.fromScale(0.85, 0.7)
	label.Position = UDim2.fromScale(0.5, 0.5)
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	Util.text(label, props.text)
	label.Parent = b

	-- pressed = shrink (style guide), done with a UIScale so layouts don't jump
	local scale = Instance.new("UIScale")
	scale.Parent = b
	local info = TweenInfo.new(0.08)
	b.MouseButton1Down:Connect(function()
		TweenService:Create(scale, info, { Scale = Style.PressScale }):Play()
	end)
	b.MouseButton1Up:Connect(function()
		TweenService:Create(scale, info, { Scale = 1 }):Play()
	end)
	b.MouseLeave:Connect(function()
		TweenService:Create(scale, info, { Scale = 1 }):Play()
	end)
	if props.onClick then
		b.Activated:Connect(props.onClick)
	end
	b.Parent = props.parent
	return b
end

return Button
