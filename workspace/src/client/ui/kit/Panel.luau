--!strict
-- Panel.new({ title, size?, onClose? }) -> (Frame, content Frame)
-- Centered window with a title and a close button top-right. Put your stuff in the returned content frame.
-- Panel.open(frame) / Panel.close(frame) do the short pop from the style guide.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local Style = require(ReplicatedStorage.Shared.config.Style)
local Util = require(script.Parent.Util)
local Button = require(script.Parent.Button)

export type Props = {
	title: string,
	size: UDim2?,
	ratio: number?, -- width / height, default 1.6 (fits a landscape phone)
	onClose: (() -> ())?,
	parent: Instance?,
}

local Panel = {}

function Panel.new(props: Props): (Frame, Frame)
	local f = Instance.new("Frame")
	f.Name = "Panel"
	f.Size = props.size or UDim2.fromScale(0.7, 0.75)
	f.Position = UDim2.fromScale(0.5, 0.5)
	f.AnchorPoint = Vector2.new(0.5, 0.5)
	f.BackgroundColor3 = Style.Colors.Light
	Util.round(f, UDim.new(0.06, 0))
	Util.stroke(f)
	Util.aspect(f, props.ratio or 1.6)

	local title = Instance.new("TextLabel")
	title.Name = "Title"
	title.Size = UDim2.fromScale(0.7, 0.14)
	title.Position = UDim2.fromScale(0.05, 0.03)
	Util.text(title, props.title, Style.Fonts.Title, Style.Colors.Dark)
	title.TextXAlignment = Enum.TextXAlignment.Left
	title.Parent = f

	Button.new({
		text = "X",
		size = UDim2.fromScale(0.16, 0.2), -- 47px on a 667x375 phone (44+ is a safe tap)
		position = UDim2.fromScale(0.97, 0.03),
		anchor = Vector2.new(1, 0),
		color = Style.Colors.Danger,
		ratio = 1,
		onClick = function()
			Panel.close(f)
			if props.onClose then
				props.onClose()
			end
		end,
		parent = f,
	})

	local content = Instance.new("Frame")
	content.Name = "Content"
	content.BackgroundTransparency = 1
	content.Size = UDim2.fromScale(0.9, 0.7)
	content.Position = UDim2.fromScale(0.05, 0.26)
	content.Parent = f

	local scale = Instance.new("UIScale")
	scale.Parent = f
	f.Parent = props.parent
	return f, content
end

function Panel.open(f: Frame)
	local scale = f:FindFirstChildOfClass("UIScale")
	f.Visible = true
	if scale then
		scale.Scale = 0.8
		TweenService:Create(scale, TweenInfo.new(Style.OpenTime, Enum.EasingStyle.Back), { Scale = 1 }):Play()
	end
end

function Panel.close(f: Frame)
	f.Visible = false
end

return Panel
