--!strict
-- Toast.show(screenGui, "Bought Speed Boots!", kind?) : a short message at the top-middle that fades away.
-- kind: "info" (default) | "good" | "bad". One at a time: a new toast replaces the old one.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local Style = require(ReplicatedStorage.Shared.config.Style)
local Util = require(script.Parent.Util)

local Toast = {}

local current: Frame? = nil

function Toast.show(gui: Instance, text: string, kind: string?, seconds: number?)
	if current then
		current:Destroy()
	end
	local colors: { [string]: Color3 } =
		{ info = Style.Colors.Secondary, good = Style.Colors.Primary, bad = Style.Colors.Danger }
	local f = Instance.new("Frame")
	f.Name = "Toast"
	f.Size = UDim2.fromScale(0.45, 0.1)
	-- below Roblox's top bar on phones
	f.Position = UDim2.fromScale(0.5, 0.18)
	f.AnchorPoint = Vector2.new(0.5, 0)
	f.BackgroundColor3 = colors[kind or "info"] or Style.Colors.Secondary
	Util.round(f, UDim.new(0.5, 0))
	Util.stroke(f)
	Util.aspect(f, 6)
	local label = Instance.new("TextLabel")
	label.Size = UDim2.fromScale(0.9, 0.8)
	label.Position = UDim2.fromScale(0.05, 0.1)
	Util.text(label, text)
	label.Parent = f
	f.Parent = gui
	current = f

	task.delay(seconds or 2.5, function()
		if f.Parent == nil then
			return
		end
		local info = TweenInfo.new(0.3)
		TweenService:Create(f, info, { BackgroundTransparency = 1 }):Play()
		TweenService:Create(label, info, { TextTransparency = 1 }):Play()
		task.wait(0.3)
		f:Destroy()
		if current == f then
			current = nil
		end
	end)
end

return Toast
