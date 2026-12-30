--!strict
-- The style guide (vault/design/style-guide.md) as code. The Asset Artist keeps these in sync with the guide;
-- every UI kit part reads colors/fonts from here, so a restyle is one file.
-- Placeholder values until the guide's status is "approved".

local Style = {}

Style.Colors = {
	Primary = Color3.fromHex("#3b82f6"), -- main buttons, highlights
	Secondary = Color3.fromHex("#64748b"), -- panels, secondary buttons
	Accent = Color3.fromHex("#facc15"), -- rewards, currency, "new!"
	Danger = Color3.fromHex("#ef4444"), -- close, warnings
	Dark = Color3.fromHex("#1e293b"), -- text, outlines
	Light = Color3.fromHex("#f8fafc"), -- panel backgrounds
	Text = Color3.fromHex("#ffffff"),
}

Style.Fonts = {
	Title = Enum.Font.FredokaOne,
	Body = Enum.Font.GothamBold,
}

Style.Corner = UDim.new(0.2, 0) -- UICorner radius (scale so it looks the same on every size)
Style.StrokeThickness = 3
Style.PressScale = 0.92 -- buttons shrink to this when pressed
Style.OpenTime = 0.15 -- panels pop open this fast
Style.MinTextSize = 14 -- never smaller on a phone
Style.MaxTextSize = 36

return Style
