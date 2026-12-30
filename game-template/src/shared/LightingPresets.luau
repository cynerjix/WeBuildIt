local Lighting = game:GetService("Lighting")
local presets = {
	Daylight = { ClockTime = 13, Brightness = 2.5, Ambient = Color3.fromRGB(119, 130, 149) },
	Sunset = { ClockTime = 17.6, Brightness = 2, Ambient = Color3.fromRGB(154, 113, 105) },
	Moonlight = { ClockTime = 1.2, Brightness = 1.2, Ambient = Color3.fromRGB(72, 84, 115) },
}
local LightingPresets = {}
function LightingPresets.apply(name)
	local preset = assert(presets[name], "Unknown lighting preset")
	for property, value in preset do
		Lighting[property] = value
	end
end
return LightingPresets
