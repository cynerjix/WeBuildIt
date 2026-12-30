-- VILLAGE_QUALITY_AUDIT v1 (read-only: it only looks, never changes anything)
-- Testers may run this exact file through Studio's run-code tool. Edit the BUDGET table below
-- (and vault/design/perf-budget.md) if your game needs different limits.
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local StarterGui = game:GetService("StarterGui")

local BUDGET = {
	parts = 15000, -- BaseParts in Workspace (not counting characters)
	unanchored = 300, -- moving physics parts
	uniqueMeshes = 250,
	uniqueTextures = 150,
	lights = 40,
	shadowLights = 6, -- lights with Shadows on (expensive on phones)
	particleRate = 600, -- total emitter Rate across the map
	transparentParts = 800, -- 0 < Transparency < 1 (overdraw)
	minTouchPx = 44, -- smallest tappable button side on a small phone
	minTextPx = 14, -- smallest readable text on a small phone
}
local PHONE = Vector2.new(667, 375) -- small phone, landscape

local report = { budget = BUDGET, over = {}, ui = {}, style = {} }

-- ---------- world / performance ----------
local function isCharacterPart(p)
	local m = p:FindFirstAncestorOfClass("Model")
	while m do
		if m:FindFirstChildOfClass("Humanoid") and Players:GetPlayerFromCharacter(m) then
			return true
		end
		m = m:FindFirstAncestorOfClass("Model")
	end
	return false
end

local counts = { parts = 0, unanchored = 0, meshParts = 0, lights = 0, shadowLights = 0, particleRate = 0,
	emitters = 0, beamsTrails = 0, transparentParts = 0, loopedSounds = 0, decalsTextures = 0 }
local meshes, textures, colors, materials = {}, {}, {}, {}

local function hex(c)
	return string.format("#%02x%02x%02x", math.floor(c.R * 255 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5))
end

for _, d in workspace:GetDescendants() do
	if d:IsA("BasePart") and not d:IsA("Terrain") then
		if not isCharacterPart(d) then
			counts.parts += 1
			if not d.Anchored then
				counts.unanchored += 1
			end
			if d.Transparency > 0 and d.Transparency < 1 then
				counts.transparentParts += 1
			end
			if d.Transparency < 1 then
				local h = hex(d.Color)
				colors[h] = (colors[h] or 0) + 1
				local mat = d.Material.Name
				materials[mat] = (materials[mat] or 0) + 1
			end
			if d:IsA("MeshPart") then
				counts.meshParts += 1
				if d.MeshId ~= "" then
					meshes[d.MeshId] = true
				end
				if d.TextureID ~= "" then
					textures[d.TextureID] = true
				end
			end
		end
	elseif d:IsA("Light") then
		counts.lights += 1
		if d.Shadows and d.Enabled then
			counts.shadowLights += 1
		end
	elseif d:IsA("ParticleEmitter") then
		counts.emitters += 1
		if d.Enabled then
			counts.particleRate += d.Rate
		end
	elseif d:IsA("Beam") or d:IsA("Trail") then
		counts.beamsTrails += 1
	elseif d:IsA("Sound") then
		if d.Looped then
			counts.loopedSounds += 1
		end
	elseif d:IsA("Decal") or d:IsA("Texture") then
		counts.decalsTextures += 1
		textures[d.Texture] = true
	end
end

local function size(t)
	local n = 0
	for _ in t do
		n += 1
	end
	return n
end
counts.uniqueMeshes = size(meshes)
counts.uniqueTextures = size(textures)
report.counts = counts

for k, limit in BUDGET do
	if counts[k] and counts[k] > limit then
		table.insert(report.over, string.format("%s: %d (budget %d)", k, math.floor(counts[k]), limit))
	end
end

local post = {}
for _, e in Lighting:GetChildren() do
	if e:IsA("PostEffect") or e:IsA("Atmosphere") or e:IsA("Sky") or e:IsA("Clouds") then
		table.insert(post, e.ClassName .. (e:IsA("PostEffect") and (e.Enabled and "" or "(off)") or ""))
	end
end
report.lighting = {
	technology = Lighting.Technology.Name,
	globalShadows = Lighting.GlobalShadows,
	effects = post,
	streaming = workspace.StreamingEnabled,
}
if not workspace.StreamingEnabled then
	table.insert(report.over, "StreamingEnabled is off (big maps load slowly and use lots of memory on phones)")
end
for _, e in Lighting:GetChildren() do
	if e:IsA("DepthOfFieldEffect") and e.Enabled then
		table.insert(report.over, "DepthOfField is on (heavy on phones, use it only in cutscenes)")
	end
end

-- ---------- UI on a small phone ----------
local fonts = {}
local uiColors = {}
local problems = {}
local checked = 0

local function fontName(g)
	local ok, fam = pcall(function()
		return g.FontFace.Family
	end)
	if ok and fam then
		return (fam:match("([^/]+)%.json$") or fam)
	end
	return g.Font.Name
end

local function px(udim2, parentPx)
	return Vector2.new(udim2.X.Scale * parentPx.X + udim2.X.Offset, udim2.Y.Scale * parentPx.Y + udim2.Y.Offset)
end

local function path(g)
	return (g:GetFullName():gsub("^StarterGui%.", ""))
end

local function walk(inst, parentPx, scale, inLayout)
	for _, c in inst:GetChildren() do
		if c:IsA("GuiObject") then
			local s = px(c.Size, parentPx) * scale
			local myScale = scale
			local uiScale = c:FindFirstChildOfClass("UIScale")
			if uiScale then
				myScale *= uiScale.Scale
				s *= uiScale.Scale
			end
			if c.Visible then
				checked += 1
				if c:IsA("GuiButton") and (s.X < BUDGET.minTouchPx or s.Y < BUDGET.minTouchPx) and s.X > 0 and s.Y > 0 then
					table.insert(problems, string.format("tiny button %s: %dx%d px on a phone (min %d)", path(c), math.floor(s.X), math.floor(s.Y), BUDGET.minTouchPx))
				end
				if c:IsA("TextLabel") or c:IsA("TextButton") or c:IsA("TextBox") then
					local f = fontName(c)
					fonts[f] = (fonts[f] or 0) + 1
					if not c.TextScaled and c.TextSize * myScale < BUDGET.minTextPx and c.Text ~= "" then
						table.insert(problems, string.format("small text %s: %dpx (min %d)", path(c), math.floor(c.TextSize * myScale), BUDGET.minTextPx))
					end
				end
				if c.BackgroundTransparency < 1 then
					local h = hex(c.BackgroundColor3)
					uiColors[h] = (uiColors[h] or 0) + 1
				end
				if not inLayout then
					local pos = px(c.Position, parentPx) - s * c.AnchorPoint
					if pos.X + s.X > parentPx.X + 2 or pos.Y + s.Y > parentPx.Y + 2 or pos.X < -2 or pos.Y < -2 then
						if parentPx == PHONE then
							table.insert(problems, string.format("off screen on a phone %s", path(c)))
						end
					end
				end
			end
			local layout = c:FindFirstChildWhichIsA("UIGridStyleLayout") ~= nil
			walk(c, s, myScale, layout)
		elseif c:IsA("Folder") then
			walk(c, parentPx, scale, inLayout)
		end
	end
end

for _, sg in StarterGui:GetChildren() do
	if sg:IsA("ScreenGui") and sg.Enabled then
		walk(sg, PHONE, 1, sg:FindFirstChildWhichIsA("UIGridStyleLayout") ~= nil)
	end
end

local function top(t, n)
	local arr = {}
	for k, v in t do
		table.insert(arr, { k, v })
	end
	table.sort(arr, function(a, b)
		return a[2] > b[2]
	end)
	local out = {}
	for i = 1, math.min(n, #arr) do
		table.insert(out, arr[i][1] .. " x" .. arr[i][2])
	end
	return out
end

report.ui = { checked = checked, problems = { table.unpack(problems, 1, math.min(#problems, 40)) }, totalProblems = #problems,
	note = "sizes are estimated for a 667x375 phone; layouts and constraints make them approximate" }
report.style = { fonts = top(fonts, 8), uiColors = top(uiColors, 12), partColors = top(colors, 12), materials = top(materials, 8) }
report.verdict = (#report.over == 0 and #problems == 0) and "PASS" or "FIX"

local json = HttpService:JSONEncode(report)
print("VILLAGE_AUDIT " .. json)
return json
