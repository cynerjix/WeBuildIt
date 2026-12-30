"""Build quality checks that cost no AI: a read-only Luau script audits the open place in Studio, before and after a
building job, and only the problems that job introduced go back to the helper who built it.

Blocking (must fix): loose parts that will fall, exact duplicate parts (flicker), UI that ends up off-screen on a phone,
and in script sources: a remote handler with no validation, DataStore calls without pcall, a busy loop with no wait,
backdoor patterns (require(<number>), loadstring).
Advice (told, not blocking): colors/materials outside vault/style.json, buttons too small to tap, UI under Roblox's
top bar, TextScaled without a size limit, models that hover, overlap, have loose pieces or an odd size next to a player, light that is
too dark/bright, too many parts/lights, heavy particles, DataStore without BindToClose,
per-player connections never disconnected, deprecated wait/spawn/delay.

Script checks are text heuristics (comments stripped), not a parser: good enough to catch the usual mistakes.
Every rule is counted in full (out.counts) and only the first few of each are listed, so a cap can't hide new ones.

Limits: script() sees the place as it is in Studio's edit mode. UI that scripts build at runtime only exists in play
mode: script(play=True) audits the player's PlayerGui instead (run it in the playtest's Client datamodel;
app.run_play_audit does that). Inside a ScrollingFrame things may sit past the phone edge as long as they're on the
scroll canvas; anything past the canvas can never be scrolled to and is blocking (outside_scroll_canvas).
layout_findings() is the same layout math in Python, so the rules can be tested without Studio. Opt out for parts that are meant to move: give them the attribute
AllowLoose = true (or put them in a model with a Humanoid or VehicleSeat).
"""
import json
import re

BLOCKING = {"loose_part", "duplicate_part", "offscreen_on_phone", "outside_scroll_canvas",
            "remote_no_validation", "datastore_no_pcall", "busy_loop", "backdoor"}
PHONE_W, PHONE_H = 667, 375   # same small landscape phone as tools/quality_audit.luau

LUAU = r'''
local HttpService = game:GetService("HttpService")
local StarterGui = game:GetService("StarterGui")
local cfg = HttpService:JSONDecode([==[__CFG__]==])
local out = {errors = {}, warnings = {}, stats = {}, counts = {}}
local listed = {}
local function add(list, rule, inst, detail)
	out.counts[rule] = (out.counts[rule] or 0) + 1
	listed[rule] = (listed[rule] or 0) + 1
	if listed[rule] > 15 then return end
	table.insert(list, {rule = rule, path = inst and inst:GetFullName() or "", detail = detail})
end
local palette = {}
for _, h in ipairs(cfg.colors or {}) do
	local ok, c = pcall(Color3.fromHex, h)
	if ok then table.insert(palette, c) end
end
local mats = {}
for _, m in ipairs(cfg.materials or {}) do mats[m] = true end
local function near(c)
	for _, p in ipairs(palette) do
		if (c.R - p.R) ^ 2 + (c.G - p.G) ^ 2 + (c.B - p.B) ^ 2 < (cfg.color_tolerance or 0.012) then return true end
	end
	return false
end
local function hex(c)
	return string.format("#%02x%02x%02x", math.floor(c.R * 255 + 0.5), math.floor(c.G * 255 + 0.5), math.floor(c.B * 255 + 0.5))
end
local function movable(d)
	if d:GetAttribute("AllowLoose") then return true end
	local m = d:FindFirstAncestorOfClass("Model")
	while m do
		if m:FindFirstChildOfClass("Humanoid") or m:FindFirstChildWhichIsA("VehicleSeat", true) or m:GetAttribute("AllowLoose") then return true end
		m = m:FindFirstAncestorOfClass("Model")
	end
	return false
end
local parts, lights, emitters, offColor, offMat = 0, 0, 0, 0, 0
local seen = {}
for _, d in ipairs(cfg.play and {} or workspace:GetDescendants()) do   -- play mode: UI only
	if d:IsA("BasePart") and not d:IsA("Terrain") then
		parts += 1
		if not d.Anchored and not movable(d) then
			local ok, grounded = pcall(function() return d:IsGrounded() end)
			if ok and not grounded then
				add(out.errors, "loose_part", d, "not anchored or welded to anything anchored: it falls when the game starts (set AllowLoose if it should move)")
			end
		end
		local c = d.CFrame
		local k = string.format("%s|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f|%.2f", d.ClassName, c.X, c.Y, c.Z,
			d.Size.X, d.Size.Y, d.Size.Z, c.LookVector.X, c.LookVector.Y, c.UpVector.Y)
		if seen[k] then
			add(out.errors, "duplicate_part", d, "an exact copy sits in the same spot as " .. seen[k] .. " (it will flicker)")
		else
			seen[k] = d:GetFullName()
		end
		if #palette > 0 and d.Transparency < 1 and not near(d.Color) then
			offColor += 1
			if offColor <= 12 then add(out.warnings, "off_palette_color", d, "color " .. hex(d.Color) .. " isn't in the style guide") end
		end
		if next(mats) and not mats[d.Material.Name] then
			offMat += 1
			if offMat <= 12 then add(out.warnings, "off_style_material", d, "material " .. d.Material.Name .. " isn't in the style guide") end
		end
	elseif d:IsA("Light") then
		lights += 1
	elseif d:IsA("ParticleEmitter") then
		emitters += 1
		if d.Rate > (cfg.max_particle_rate or 200) then add(out.warnings, "heavy_particles", d, "Rate " .. d.Rate .. " is heavy for phones") end
	end
end

-- ---------- 3D: does it look placed by a person? (advice only: a floating rock can be on purpose) ----------
local SIZES = {   -- name -> {min, max} height in studs. An avatar is about 5 studs tall
	door = {6, 18}, chair = {2, 8}, stool = {1, 5}, bench = {1.5, 7}, table = {2, 7}, desk = {2, 7}, bed = {1.5, 9}, crate = {1, 9}, barrel = {2, 8},
	lamp = {2, 30}, streetlight = {8, 35}, fence = {2, 14}, tree = {6, 90}, house = {10, 120}, shop = {8, 80}, car = {3, 12}, sword = {2, 10}, sign = {2, 40},
}
local function sizeRule(name)
	local best
	for word in name:gsub("(%l)(%u)", "%1 %2"):lower():gmatch("%a+") do best = SIZES[word] and word or best end
	return best
end
local models, seenModels = {}, 0
for _, d in ipairs(cfg.play and {} or workspace:GetDescendants()) do
	if d:IsA("Model") and not d:IsA("WorldRoot") and not d:FindFirstChildOfClass("Humanoid") and not movable(d) then
		seenModels += 1
		if #models < 250 then table.insert(models, d) end
	end
end
local boxes = {}
for _, m in ipairs(models) do
	local pieces = {}
	for _, d in ipairs(m:GetDescendants()) do
		if d:IsA("BasePart") then table.insert(pieces, d) end
	end
	local okB, cf, size = pcall(function() return m:GetBoundingBox() end)
	if okB and #pieces > 0 then
		local word = sizeRule(m.Name)
		if word and #pieces > 1 and (size.Y < SIZES[word][1] or size.Y > SIZES[word][2]) then
			add(out.warnings, "odd_size", m, string.format("%.1f studs tall; next to a 5-stud player a %s is usually %d to %d", size.Y, word, SIZES[word][1], SIZES[word][2]))
		end
		if #pieces > (cfg.max_model_parts or 400) then
			add(out.warnings, "heavy_model", m, #pieces .. " parts in one model: union it, make it a mesh, or split it")
		end
		if not m:FindFirstAncestorOfClass("Model") then
			-- a small gap under a whole model is a mistake; a big one (cloud, sky island) is a choice
			local ray = RaycastParams.new()
			ray.FilterType = Enum.RaycastFilterType.Exclude
			ray.FilterDescendantsInstances = { m }
			local bottom = cf.Position.Y - size.Y / 2
			local okR, hit = pcall(function() return workspace:Raycast(Vector3.new(cf.Position.X, bottom + 0.05, cf.Position.Z), Vector3.new(0, -8, 0), ray) end)
			if okR and hit and hit.Distance > 0.35 then
				add(out.warnings, "floating_model", m, string.format("hovers %.1f studs above %s", hit.Distance - 0.05, hit.Instance.Name))
			end
			table.insert(boxes, { m = m, c = cf.Position, s = size, n = #pieces })
		end
		if #pieces > 1 and #pieces <= 150 then
			for _, p in ipairs(pieces) do
				local over = OverlapParams.new()
				over.FilterType = Enum.RaycastFilterType.Exclude
				over.FilterDescendantsInstances = { p }
				over.MaxParts = 1
				local okO, near2 = pcall(function() return workspace:GetPartBoundsInBox(p.CFrame, p.Size + Vector3.new(0.3, 0.3, 0.3), over) end)
				if okO and #near2 == 0 and p.Transparency < 1 then
					add(out.warnings, "detached_piece", p, "touches nothing: a piece of " .. m.Name .. " that floats on its own")
				end
			end
		end
	end
end
for i = 1, #boxes do
	for j = i + 1, #boxes do
		local a, b = boxes[i], boxes[j]
		local vol = 1
		for _, k in ipairs({ "X", "Y", "Z" }) do
			vol *= math.max(0, math.min(a.c[k] + a.s[k] / 2, b.c[k] + b.s[k] / 2) - math.max(a.c[k] - a.s[k] / 2, b.c[k] - b.s[k] / 2))
		end
		local small = math.min(a.s.X * a.s.Y * a.s.Z, b.s.X * b.s.Y * b.s.Z)
		local big = math.max(a.s.X * a.s.Y * a.s.Z, b.s.X * b.s.Y * b.s.Z)
		-- a chair inside a house is fine: only models of a similar size standing in each other count
		if small > 0 and vol > small * 0.5 and big < small * 4 then
			add(out.warnings, "models_overlap", a.m, "stands inside " .. b.m:GetFullName())
		end
	end
end
if not cfg.play then
	local L = game:GetService("Lighting")
	local night = L.ClockTime < 6 or L.ClockTime > 18.3
	local amb = math.max(L.Ambient.R, L.Ambient.G, L.Ambient.B, L.OutdoorAmbient.R, L.OutdoorAmbient.G, L.OutdoorAmbient.B)
	if (L.Brightness < 0.5 or night) and amb < 0.2 and lights < 4 then add(out.warnings, "too_dark", L, "players will barely see: raise Ambient/OutdoorAmbient or add lamps") end
	if L.ExposureCompensation > 1.5 then add(out.warnings, "too_bright", L, "ExposureCompensation " .. L.ExposureCompensation .. " washes colors out") end
	if L.FogEnd < 80 then add(out.warnings, "thick_fog", L, "FogEnd " .. L.FogEnd .. ": players can't see where to go") end
end

if parts > (cfg.max_parts or 15000) then add(out.warnings, "too_many_parts", workspace, parts .. " parts (phones struggle above about " .. (cfg.max_parts or 15000) .. ")") end
if lights > (cfg.max_lights or 40) then add(out.warnings, "too_many_lights", workspace, lights .. " lights (keep it under " .. (cfg.max_lights or 40) .. " for phones)") end

-- ---------- script sources ----------
local function strip(src)
	src = src:gsub("%-%-%[(=*)%[.-%]%1%]", "")
	return (src:gsub("%-%-[^\n]*", ""))
end
local function has(src, ...)
	for _, p in ipairs({ ... }) do
		if src:find(p) then return true end
	end
	return false
end
local scripts = 0
local roots = cfg.play and {} or { "Workspace", "ServerScriptService", "ServerStorage", "ReplicatedStorage", "ReplicatedFirst", "StarterPlayer", "StarterGui", "StarterPack" }
for _, name in ipairs(roots) do
	local okS, svc = pcall(game.GetService, game, name)
	if okS and svc then
		for _, d in ipairs(svc:GetDescendants()) do
			if d:IsA("LuaSourceContainer") then
				local okR, raw = pcall(function() return d.Source end)
				if okR and type(raw) == "string" and #raw > 0 then
					scripts += 1
					local src = strip(raw)
					local lib = d:GetFullName():lower():find("profilestore") ~= nil
					if has(src, "require%s*%(%s*%d+%s*%)", "loadstring%s*%(") then
						add(out.errors, "backdoor", d, "require(<asset id>) or loadstring: classic backdoor, remove it")
					end
					if has(src, "OnServerEvent%s*:%s*Connect", "OnServerInvoke%s*=")
						and not has(src, "typeof%s*%(", "type%s*%(", "Packets", "assert%s*%(", "[Vv]alidat", "tonumber%s*%(") then
						add(out.errors, "remote_no_validation", d, "handles a remote but never checks the arguments (typeof/ranges/Packets)")
					end
					if not lib and has(src, ":%s*GetAsync%s*%(", ":%s*SetAsync%s*%(", ":%s*UpdateAsync%s*%(", ":%s*RemoveAsync%s*%(", ":%s*IncrementAsync%s*%(")
						and not src:find("pcall") then
						add(out.errors, "datastore_no_pcall", d, "DataStore calls without pcall: one Roblox hiccup errors the script")
					end
					if has(src, "while%s+true%s+do", "repeat%s") and not has(src, "task%.wait", "[^%w_%.]wait%s*%(", ":%s*Wait%s*%(", "RunService", "coroutine%.yield") then
						add(out.errors, "busy_loop", d, "a loop that never waits freezes the game")
					end
					if not lib and has(src, "GetDataStore%s*%(") and not src:find("BindToClose") then
						add(out.warnings, "no_bindtoclose", d, "uses DataStores but never saves in game:BindToClose (data lost on shutdown)")
					end
					if src:find("PlayerAdded") and select(2, src:gsub(":%s*Connect%s*%(", "")) >= 2
						and not has(src, "Disconnect", "PlayerRemoving", "Destroying", "Maid", "Trove", "Janitor") then
						add(out.warnings, "connect_leak", d, "connects per player but never disconnects (leaks after players leave)")
					end
					if not lib and has(src, "^wait%s*%(", "[^%w_%.:]wait%s*%(", "[^%w_%.:]spawn%s*%(", "^spawn%s*%(", "[^%w_%.:]delay%s*%(") then
						add(out.warnings, "deprecated_wait", d, "wait/spawn/delay are deprecated: use task.wait/task.spawn/task.delay")
					end
				end
			end
		end
	end
end

local PHONE = Vector2.new(cfg.phone_w or __PHONE_W__, cfg.phone_h or __PHONE_H__)
local INSET = cfg.top_inset or 58
local function canvasOf(c, size)
	-- the area a ScrollingFrame can scroll over -> (size children lay out against, scrollable extent).
	-- Play mode knows AbsoluteCanvasSize; edit mode works it out from CanvasSize
	local cw = c.CanvasSize.X.Scale * size.X + c.CanvasSize.X.Offset
	local ch = c.CanvasSize.Y.Scale * size.Y + c.CanvasSize.Y.Offset
	local okA, abs = pcall(function() return c.AbsoluteCanvasSize end)
	if cfg.play and okA and abs and abs.X > 0 and abs.Y > 0 then cw, ch = abs.X, abs.Y end
	cw, ch = math.max(cw, size.X), math.max(ch, size.Y)
	local auto = c.AutomaticCanvasSize.Name   -- X / Y / XY: that axis grows to fit, so nothing is cut off there
	return Vector2.new(cw, ch), Vector2.new(auto:find("X") and 1e7 or cw, auto:find("Y") and 1e7 or ch)
end
local function walk(obj, ppos, psize, gui, scaled, clip)
	local grid = obj:FindFirstChildOfClass("UIGridLayout")
	for _, c in ipairs(obj:GetChildren()) do
		if c:IsA("GuiObject") and c.Visible then
			local want = grid and grid.CellSize or c.Size   -- a grid decides the size of what's in it
			local size = Vector2.new(want.X.Scale * psize.X + want.X.Offset, want.Y.Scale * psize.Y + want.Y.Offset)
			local keep = c:FindFirstChildOfClass("UIAspectRatioConstraint")
			if keep and keep.AspectRatio > 0 and size.X > 0 and size.Y > 0 then
				size = Vector2.new(math.min(size.X, size.Y * keep.AspectRatio), math.min(size.Y, size.X / keep.AspectRatio))
			end
			local pos = ppos + Vector2.new(c.Position.X.Scale * psize.X + c.Position.X.Offset - c.AnchorPoint.X * size.X,
				c.Position.Y.Scale * psize.Y + c.Position.Y.Offset - c.AnchorPoint.Y * size.Y)
			if clip then
				-- inside a ScrollingFrame: fine anywhere on the canvas (players scroll to it), cut off if past it
				local off = pos.X < clip[1] - 2 or pos.Y < clip[2] - 2 or pos.X + size.X > clip[3] + 2 or pos.Y + size.Y > clip[4] + 2
				if off and size.X > 0 and size.Y > 0 then
					add(out.errors, "outside_scroll_canvas", c, string.format("sits at %d,%d size %dx%d but the scroll area only goes to %dx%d: players can never scroll to it",
						math.floor(pos.X - clip[1]), math.floor(pos.Y - clip[2]), math.floor(size.X), math.floor(size.Y),
						math.min(math.floor(clip[3] - clip[1]), 99999), math.min(math.floor(clip[4] - clip[2]), 99999)))
				end
			else
				local off = pos.X < -2 or pos.Y < -2 or pos.X + size.X > PHONE.X + 2 or pos.Y + size.Y > PHONE.Y + 2
				if off and size.X > 0 and size.Y > 0 then
					add(scaled and out.warnings or out.errors, "offscreen_on_phone", c,
						string.format("ends up at %d,%d size %dx%d on an %dx%d phone screen", math.floor(pos.X), math.floor(pos.Y),
						math.floor(size.X), math.floor(size.Y), PHONE.X, PHONE.Y))
				end
			end
			if (c:IsA("TextButton") or c:IsA("ImageButton")) and (size.X < 40 or size.Y < 40) and size.X > 0 then
				add(out.warnings, "small_tap_target", c, string.format("%dx%d px on a phone (aim for 44+)", math.floor(size.X), math.floor(size.Y)))
			end
			if not clip and pos.Y < INSET and pos.X < 260 and gui.IgnoreGuiInset and size.X > 0 then
				add(out.warnings, "under_topbar", c, "covers Roblox's top bar (menu/chat buttons) on phones")
			end
			if (c:IsA("TextLabel") or c:IsA("TextButton") or c:IsA("TextBox")) and c.TextScaled
				and not c:FindFirstChildOfClass("UITextSizeConstraint") then
				add(out.warnings, "textscaled_no_limit", c, "TextScaled without a UITextSizeConstraint (giant text on big screens)")
			end
			if c:IsA("ScrollingFrame") then
				local layout, reach = canvasOf(c, size)
				-- children are laid out on the canvas (Scale is of the canvas), unscrolled
				walk(c, pos, layout, gui, scaled, {pos.X, pos.Y, pos.X + reach.X, pos.Y + reach.Y})
			else
				walk(c, pos, size, gui, scaled, clip)
			end
		end
	end
end
local guis = 0
local guiRoot = StarterGui
if cfg.play then
	-- play mode: what the player really has, including UI that scripts build at runtime (shops, popups)
	local lp = game:GetService("Players").LocalPlayer
	guiRoot = lp and lp:FindFirstChildOfClass("PlayerGui")
	if not guiRoot then
		print("VILLAGE_AUDIT " .. HttpService:JSONEncode({errors = {}, warnings = {}, stats = {}, counts = {}, skipped = "not in play mode (no LocalPlayer.PlayerGui)"}))
		return
	end
end
for _, g in ipairs(guiRoot:GetChildren()) do
	if g:IsA("ScreenGui") and g.Enabled then
		guis += 1
		local top = g.IgnoreGuiInset and 0 or INSET
		walk(g, Vector2.new(0, top), Vector2.new(PHONE.X, PHONE.Y - top), g, g:FindFirstChildWhichIsA("UIScale", true) ~= nil, nil)
	end
end
out.stats = {parts = parts, lights = lights, emitters = emitters, screen_guis = guis, off_palette = offColor, off_material = offMat, scripts = scripts, models = seenModels}
print("VILLAGE_AUDIT " .. HttpService:JSONEncode(out))
'''


def script(style=None, play=False):
    """the Luau to run in Studio. style = vault/style.json contents (palette, materials, limits).
    play=True: run it in the playtest's CLIENT (datamodel "Client") to audit PlayerGui, i.e. UI that scripts build
    at runtime (shops, popups), at the same 667x375 phone size. World/script checks are skipped there."""
    cfg = {"play": True} if play else {}
    cfg.update({k: v for k, v in (style or {}).items() if k in ("colors", "materials", "color_tolerance", "max_parts",
                                                             "max_lights", "max_model_parts", "max_particle_rate", "phone_w", "phone_h", "top_inset")})
    return (LUAU.replace("__CFG__", json.dumps(cfg))
            .replace("__PHONE_W__", str(PHONE_W)).replace("__PHONE_H__", str(PHONE_H)))


def _printed(text):
    """every string inside a JSON answer like {"ok": true, "output": ["VILLAGE_AUDIT {...}"]}"""
    start = min((i for i in ((text or "").find("{"), (text or "").find("[")) if i >= 0), default=-1)
    if start < 0:
        return []
    try:
        v, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError:
        return []
    out, todo = [], [v]
    while todo:
        x = todo.pop()
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, (dict, list)):
            todo += x.values() if isinstance(x, dict) else x
    return out


def parse(text):
    """the tool's output -> {errors, warnings, stats} or None if the script didn't report"""
    d = None
    for t in [text or "", *_printed(text)]:   # some Studio tools wrap what was printed in their own JSON
        m = re.search(r"VILLAGE_AUDIT\s+(?=\{)", t)
        if not m:
            continue
        try:
            d, _ = json.JSONDecoder().raw_decode(t[m.end():])
            break
        except json.JSONDecodeError:
            continue
    if not isinstance(d, dict):
        return None
    for k in ("errors", "warnings"):
        d[k] = [x for x in (d.get(k) or []) if isinstance(x, dict)] if isinstance(d.get(k), list) else []
    d["stats"] = d.get("stats") if isinstance(d.get("stats"), dict) else {}
    c = d.get("counts") if isinstance(d.get("counts"), dict) else {}
    if not c:   # older script / hand-made result: count what was listed
        for f in d["errors"] + d["warnings"]:
            c[f.get("rule")] = c.get(f.get("rule"), 0) + 1
    d["counts"] = {str(k): int(v) for k, v in c.items() if isinstance(v, (int, float))}
    return d


def counts(audit):
    if not audit:
        return {}
    if isinstance(audit.get("counts"), dict) and audit["counts"]:
        return audit["counts"]
    c = {}
    for f in audit.get("errors", []) + audit.get("warnings", []):
        c[f.get("rule")] = c.get(f.get("rule"), 0) + 1
    return c


def key(f):
    return f"{f.get('rule')}|{f.get('path')}"


def new_findings(before, after, already_reported=()):
    """what appeared during the job and isn't someone else's already"""
    old = {key(f) for f in (before or {}).get("errors", []) + (before or {}).get("warnings", [])} | set(already_reported)
    errs = [f for f in (after or {}).get("errors", []) if key(f) not in old and f.get("rule") in BLOCKING]
    warns = [f for f in (after or {}).get("errors", []) + (after or {}).get("warnings", [])
             if key(f) not in old and f not in errs]
    # the list only shows the first few per rule: if a blocking rule's COUNT went up but nothing new got listed,
    # it still blocks
    cb, ca = counts(before), counts(after)
    before_keys = {key(f) for f in (before or {}).get("errors", [])}
    for rule in sorted(BLOCKING):
        rose = ca.get(rule, 0) - cb.get(rule, 0)
        listed_new = sum(1 for f in (after or {}).get("errors", []) if f.get("rule") == rule and key(f) not in before_keys)
        if rose > listed_new and not any(f.get("rule") == rule for f in errs):
            errs.append({"rule": rule, "path": "", "detail": f"{cb.get(rule, 0)} -> {ca.get(rule, 0)} (more than the list shows)"})
    return errs, warns


def rules_of(errs, warns):
    """rule name -> how many times, for the run log (improve.find_issues makes one issue per rule)"""
    out = {}
    for f in list(errs) + list(warns):
        out[f.get("rule")] = out.get(f.get("rule"), 0) + 1
    return out


def describe(errs, warns, limit=8):
    lines = []
    if errs:
        lines.append("Must fix (found by the automatic Studio check):")
        lines += [f"- {f['rule']}: {f['path']}: {f['detail']}" for f in errs[:limit]]
        if len(errs) > limit:
            lines.append(f"- …and {len(errs) - limit} more of the same kinds")
    if warns:
        lines.append("Worth fixing:")
        lines += [f"- {f['rule']}: {f['path']}: {f['detail']}" for f in warns[:limit]]
    if lines:
        lines.append("Only fix what you made; if something isn't yours, say which.")
    return "\n".join(lines)


# ---------- the same UI layout rules in Python (for tests and saved GUI dumps) ----------
def _udim2(v):
    """{"xs","xo","ys","yo"} or [xs, xo, ys, yo] -> tuple"""
    if isinstance(v, dict):
        return (v.get("xs", 0), v.get("xo", 0), v.get("ys", 0), v.get("yo", 0))
    return tuple(v) if v else (0, 0, 0, 0)


def layout_findings(screen_guis, phone=(PHONE_W, PHONE_H), inset=58, play=True):
    """screen_guis: [{"name", "ignore_inset", "children": [node]}], node = {"name", "class", "size": udim2,
    "pos": udim2, "anchor": [x, y], "visible", "canvas": udim2 (ScrollingFrame), "abs_canvas": [w, h],
    "auto_canvas": "None|X|Y|XY", "children": [...]}. Returns (errors, warnings) like the Luau audit."""
    errs, warns = [], []
    pw, ph = phone

    def walk(node, path, ppos, psize, clip):
        for c in node.get("children", []):
            if c.get("visible", True) is False:
                continue
            p = path + "." + c.get("name", "?")
            xs, xo, ys, yo = _udim2(c.get("size"))
            sx, sy = xs * psize[0] + xo, ys * psize[1] + yo
            pxs, pxo, pys, pyo = _udim2(c.get("pos"))
            ax, ay = c.get("anchor", (0, 0))
            x = ppos[0] + pxs * psize[0] + pxo - ax * sx
            y = ppos[1] + pys * psize[1] + pyo - ay * sy
            if sx > 0 and sy > 0:
                if clip:
                    if x < clip[0] - 2 or y < clip[1] - 2 or x + sx > clip[2] + 2 or y + sy > clip[3] + 2:
                        errs.append({"rule": "outside_scroll_canvas", "path": p, "detail": "past the scroll canvas"})
                elif x < -2 or y < -2 or x + sx > pw + 2 or y + sy > ph + 2:
                    errs.append({"rule": "offscreen_on_phone", "path": p, "detail": f"at {int(x)},{int(y)} size {int(sx)}x{int(sy)}"})
            if c.get("class") in ("TextButton", "ImageButton") and sx > 0 and (sx < 40 or sy < 40):
                warns.append({"rule": "small_tap_target", "path": p, "detail": f"{int(sx)}x{int(sy)}"})
            if c.get("class") == "ScrollingFrame":
                cxs, cxo, cys, cyo = _udim2(c.get("canvas"))
                cw, ch = cxs * sx + cxo, cys * sy + cyo
                if play and c.get("abs_canvas") and min(c["abs_canvas"]) > 0:
                    cw, ch = c["abs_canvas"]
                cw, ch = max(cw, sx), max(ch, sy)
                auto = c.get("auto_canvas") or "None"
                rw = 1e7 if "X" in auto else cw
                rh = 1e7 if "Y" in auto else ch
                walk(c, p, (x, y), (cw, ch), (x, y, x + rw, y + rh))
            else:
                walk(c, p, (x, y), (sx, sy), clip)

    for g in screen_guis:
        top = 0 if g.get("ignore_inset") else inset
        walk(g, g.get("name", "ScreenGui"), (0, top), (pw, ph - top), None)
    return errs, warns
