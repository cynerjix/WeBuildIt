--!strict
-- Small shared bits for the kit parts (corner + stroke + text limits). Not a part itself.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Style = require(ReplicatedStorage.Shared.config.Style)

local Util = {}

function Util.round(obj: GuiObject, radius: UDim?)
	local c = Instance.new("UICorner")
	c.CornerRadius = radius or Style.Corner
	c.Parent = obj
end

function Util.stroke(obj: GuiObject, color: Color3?)
	local s = Instance.new("UIStroke")
	s.Thickness = Style.StrokeThickness
	s.Color = color or Style.Colors.Dark
	s.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	s.Parent = obj
end

function Util.aspect(obj: GuiObject, ratio: number)
	local a = Instance.new("UIAspectRatioConstraint")
	a.AspectRatio = ratio
	a.Parent = obj
end

-- TextScaled is fine on phones only with a size limit (the quality check flags it otherwise)
function Util.text(label: TextLabel | TextButton, text: string, font: Enum.Font?, color: Color3?)
	label.Text = text
	label.Font = font or Style.Fonts.Body
	label.TextColor3 = color or Style.Colors.Text
	label.TextScaled = true
	label.BackgroundTransparency = 1
	local limit = Instance.new("UITextSizeConstraint")
	limit.MinTextSize = Style.MinTextSize
	limit.MaxTextSize = Style.MaxTextSize
	limit.Parent = label
end

function Util.abbreviate(n: number): string
	local units = { "", "K", "M", "B", "T" }
	local i = 1
	while math.abs(n) >= 1000 and i < #units do
		n /= 1000
		i += 1
	end
	if i == 1 then
		return tostring(math.floor(n))
	end
	local out = string.format("%.1f%s", n, units[i]):gsub("%.0(%a)", "%1") -- 1.0K -> 1K
	return out
end

return Util
