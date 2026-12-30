-- A pretend Roblox for tests (tests_fake/roblox_sim.py puts the API table in front of this). Every property, method and
-- enum name is checked against Roblox's own API list, so a typo fails here like it would in Studio. No physics, no rendering.
local CLASSES, ENUMS = API.classes, API.enums
local function dt(name, new, meta)
	local M = meta or {}
	M.__type = name
	return M
end
local kindOf = setmetatable({}, { __mode = "k" })
local realTypeof = typeof
function typeof(v)
	return kindOf[v] or realTypeof(v)
end
local function mk(kind, fields, meta)
	local o = setmetatable(fields, meta)
	kindOf[o] = kind
	return o
end

-- ---------- math types ----------
Vector2, Vector3, UDim, UDim2, Color3, CFrame, TweenInfo, Enum, NumberRange, OverlapParams, RaycastParams = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
local V2, V3 = {}, {}
V2.__index = function(t, k)
	if k == "Magnitude" then return math.sqrt(t.X ^ 2 + t.Y ^ 2) end
end
V2.__add = function(a, b) return Vector2.new(a.X + b.X, a.Y + b.Y) end
V2.__sub = function(a, b) return Vector2.new(a.X - b.X, a.Y - b.Y) end
V2.__mul = function(a, b)
	if type(a) == "number" then a, b = b, a end
	if type(b) == "number" then return Vector2.new(a.X * b, a.Y * b) end
	return Vector2.new(a.X * b.X, a.Y * b.Y)
end
V2.__eq = function(a, b) return a.X == b.X and a.Y == b.Y end
function Vector2.new(x, y) return mk("Vector2", { X = x or 0, Y = y or 0 }, V2) end
Vector2.zero, Vector2.one = Vector2.new(0, 0), Vector2.new(1, 1)
V3.__index = function(t, k)
	if k == "Magnitude" then return math.sqrt(t.X ^ 2 + t.Y ^ 2 + t.Z ^ 2) end
end
V3.__add = function(a, b) return Vector3.new(a.X + b.X, a.Y + b.Y, a.Z + b.Z) end
V3.__sub = function(a, b) return Vector3.new(a.X - b.X, a.Y - b.Y, a.Z - b.Z) end
V3.__mul = function(a, b)
	if type(a) == "number" then a, b = b, a end
	if type(b) == "number" then return Vector3.new(a.X * b, a.Y * b, a.Z * b) end
	return Vector3.new(a.X * b.X, a.Y * b.Y, a.Z * b.Z)
end
V3.__div = function(a, b) return Vector3.new(a.X / b, a.Y / b, a.Z / b) end
function Vector3.new(x, y, z) return mk("Vector3", { X = x or 0, Y = y or 0, Z = z or 0 }, V3) end
Vector3.zero, Vector3.one, Vector3.yAxis = Vector3.new(), Vector3.new(1, 1, 1), Vector3.new(0, 1, 0)
local U = { __eq = function(a, b) return a.Scale == b.Scale and a.Offset == b.Offset end }
function UDim.new(s, o) return mk("UDim", { Scale = s or 0, Offset = o or 0 }, U) end
local U2 = {}
function UDim2.new(a, b, c, d)
	if typeof(a) == "UDim" then return mk("UDim2", { X = a, Y = b, Width = a, Height = b }, U2) end
	return UDim2.new(UDim.new(a, b), UDim.new(c, d))
end
function UDim2.fromScale(x, y) return UDim2.new(x, 0, y, 0) end
function UDim2.fromOffset(x, y) return UDim2.new(0, x, 0, y) end
local C3 = {}
C3.__index = { ToHex = function(c) return string.format("%02x%02x%02x", c.R * 255 + 0.5, c.G * 255 + 0.5, c.B * 255 + 0.5) end }
function Color3.new(r, g, b) return mk("Color3", { R = r or 0, G = g or 0, B = b or 0 }, C3) end
function Color3.fromRGB(r, g, b) return Color3.new(r / 255, g / 255, b / 255) end
function Color3.fromHex(h)
	local r, g, b = h:match("^#?(%x%x)(%x%x)(%x%x)$")
	assert(r, "Unable to convert characters to hex value")
	return Color3.fromRGB(tonumber(r, 16), tonumber(g, 16), tonumber(b, 16))
end
local CF = {}
CF.__index = function(t, k)
	if k == "Position" then return Vector3.new(t.X, t.Y, t.Z) end
end
CF.__mul = function(a, b) return CFrame.new(a.X + b.X, a.Y + b.Y, a.Z + b.Z) end
CF.__add = CF.__mul
function CFrame.new(x, y, z)
	if typeof(x) == "Vector3" then x, y, z = x.X, x.Y, x.Z end
	return mk("CFrame", { X = x or 0, Y = y or 0, Z = z or 0, LookVector = Vector3.new(0, 0, -1), UpVector = Vector3.new(0, 1, 0), RightVector = Vector3.new(1, 0, 0) }, CF)
end
function TweenInfo.new(t, style, dir) return mk("TweenInfo", { Time = t or 1, EasingStyle = style, EasingDirection = dir }, {}) end
function NumberRange.new(a, b) return mk("NumberRange", { Min = a, Max = b or a }, {}) end
function OverlapParams.new() return mk("OverlapParams", { FilterDescendantsInstances = {}, MaxParts = 0 }, {}) end
function RaycastParams.new() return mk("RaycastParams", { FilterDescendantsInstances = {}, IgnoreWater = false, RespectCanCollide = false }, {}) end
setmetatable(Enum, { __index = function(_, e)
	local items = ENUMS[e] or ({ RaycastFilterType = { "Exclude", "Include" } })[e]
	if not items then error(e .. " is not a valid member of \"Enum\"", 2) end
	local t = setmetatable({}, { __index = function(_, k) error(string.format("%s is not a valid member of \"Enum.%s\"", tostring(k), e), 2) end })
	for i, n in items do rawset(t, n, mk("EnumItem", { Name = n, Value = i - 1, EnumType = e }, { __tostring = function() return "Enum." .. e .. "." .. n end })) end
	rawset(Enum, e, t)
	return t
end })

-- ---------- time: task.delay / task.wait run when the test calls SIM.advance ----------
local clock, queue = 0, {}
SIM = { errors = {}, scripts = {} }
local function resume(co, ...)
	local ok, err = coroutine.resume(co, ...)
	if not ok then table.insert(SIM.errors, tostring(err)) end
end
task = {
	wait = function(t) table.insert(queue, { at = clock + (t or 0.03), co = coroutine.running() }) return coroutine.yield() end,
	delay = function(t, f, ...) local co = coroutine.create(f) table.insert(queue, { at = clock + t, co = co, args = { ... } }) return co end,
	spawn = function(f, ...) local co = coroutine.create(f) resume(co, ...) return co end,
	cancel = function(co) for i, q in queue do if q.co == co then table.remove(queue, i) return end end end,
}
task.defer = task.spawn
function SIM.advance(s)
	local stop = clock + s
	while true do
		table.sort(queue, function(a, b) return a.at < b.at end)
		local q = queue[1]
		if not q or q.at > stop then break end
		table.remove(queue, 1)
		clock = q.at
		resume(q.co, table.unpack(q.args or { q.at }))
	end
	clock = stop
end

-- ---------- instances ----------
local function member(class, part, name)
	while class ~= "" and CLASSES[class] do
		local m = CLASSES[class][part]
		if part == "p" and m[name] then return m[name] end
		if part ~= "p" and table.find(m, name) then return true end
		class = CLASSES[class].s
	end
	return nil
end
local function isA(class, want)
	while class ~= "" and CLASSES[class] do
		if class == want then return true end
		class = CLASSES[class].s
	end
	return false
end
local DEFAULT = { bool = false, int = 0, int64 = 0, float = 0, double = 0, string = "", ContentId = "", Content = "" }
local MADE = { Vector2 = function() return Vector2.new() end, Vector3 = function() return Vector3.new(4, 1, 2) end, UDim = function() return UDim.new() end,
	UDim2 = function() return UDim2.new(0, 0, 0, 0) end, Color3 = function() return Color3.new(0.64, 0.64, 0.65) end, CFrame = function() return CFrame.new() end }
local START = { Visible = true, Enabled = true, Archivable = true, CanCollide = true, CanQuery = true, Scale = 1, MaxTextSize = 100, MinTextSize = 1, AspectRatio = 1, Rate = 20,
	Brightness = 2, ClockTime = 14, FogEnd = 100000, StreamingEnabled = true, GlobalShadows = true, TextSize = 14, CanvasSize = UDim2.new(0, 0, 2, 0) }
local methods, data = {}, setmetatable({}, { __mode = "k" })
local I = {}
local function signal()
	local s = { list = {} }
	function s:Connect(f)
		assert(type(f) == "function", "Attempt to connect failed: Passed value is not a function")
		local c = { Connected = true }
		function c:Disconnect() c.Connected = false local i = table.find(s.list, f) if i then table.remove(s.list, i) end end
		table.insert(s.list, f)
		return c
	end
	s.Once = s.Connect
	function s:Fire(...) for _, f in table.clone(s.list) do task.spawn(f, ...) end end
	return s
end
local function full(o)
	local d, parts = data[o], {}
	while d and d.class ~= "DataModel" do table.insert(parts, 1, d.props.Name) d = d.parent and data[d.parent] end
	return table.concat(parts, ".")
end
I.__tostring = function(o) return data[o].props.Name end
I.__index = function(o, k)
	local d = data[o]
	if k == "Parent" then return d.parent elseif k == "ClassName" then return d.class end
	if d.props[k] ~= nil then return d.props[k] end
	if methods[k] and (k == "GetService" or member(d.class, "f", k)) then return methods[k] end
	if member(d.class, "e", k) then d.signals[k] = d.signals[k] or signal() return d.signals[k] end
	local t = member(d.class, "p", k)
	if t then
		t = t:gsub("!", "")
		if k == "Position" and d.props.CFrame then return d.props.CFrame.Position end
		if START[k] ~= nil then return START[k] end
		if DEFAULT[t] ~= nil then return DEFAULT[t] end
		if MADE[t] then local v = MADE[t]() d.props[k] = v return v end
		if ENUMS[t] then return Enum[t][ENUMS[t][1]] end
		return nil
	end
	for _, c in d.kids do if data[c].props.Name == k then return c end end
	error(string.format("%s is not a valid member of %s \"%s\"", tostring(k), d.class, full(o)), 2)
end
local NUM = { int = true, int64 = true, float = true, double = true }
I.__newindex = function(o, k, v)
	local d = data[o]
	assert(not d.dead or v == nil, "The Parent property of " .. d.props.Name .. " is locked")
	if k == "Parent" then
		if d.parent then local s = data[d.parent].kids table.remove(s, table.find(s, o)) end
		assert(v == nil or data[v], "Unable to assign property Parent. Instance expected")
		d.parent = v
		if v then table.insert(data[v].kids, o) end
		return
	end
	local t = member(d.class, "p", k)
	if not t then error(string.format("%s is not a valid member of %s \"%s\"", tostring(k), d.class, full(o)), 2) end
	if t:sub(-1) == "!" then error("Unable to assign property " .. k .. ". Property is read only", 2) end
	local got = typeof(v)
	local ok = (NUM[t] and got == "number") or (t == "bool" and got == "boolean") or ((t == "string" or t:sub(1, 7) == "Content") and (got == "string" or got == "number"))
		or got == t or (ENUMS[t] and got == "EnumItem" and v.EnumType == t) or (CLASSES[t] and (v == nil or got == "Instance")) or not (DEFAULT[t] ~= nil or MADE[t] or ENUMS[t])
	if not ok then error(string.format("Unable to assign property %s. %s expected, got %s", k, t, got), 2) end
	if k == "Position" and isA(d.class, "BasePart") then d.props.CFrame = CFrame.new(v) end
	d.props[k] = v
	if d.changed[k] then d.changed[k]:Fire() end
end
local function make(class)
	assert(CLASSES[class], "Unable to create an Instance of type \"" .. tostring(class) .. "\" (add it to roblox_api.json?)")
	local o = mk("Instance", {}, I)
	data[o] = { class = class, props = { Name = class }, kids = {}, signals = {}, attrs = {}, changed = {} }
	return o
end
Instance = { new = function(class, parent) local o = make(class) if parent then o.Parent = parent end return o end }
function methods.IsA(o, c) return isA(data[o].class, c) end
function methods.GetChildren(o) return table.clone(data[o].kids) end
function methods.GetDescendants(o)
	local out = {}
	local function go(x) for _, c in data[x].kids do table.insert(out, c) go(c) end end
	go(o)
	return out
end
function methods.GetFullName(o) return full(o) end
function methods.FindFirstChild(o, n, deep) for _, c in deep and methods.GetDescendants(o) or data[o].kids do if data[c].props.Name == n then return c end end return nil end
function methods.WaitForChild(o, n) return methods.FindFirstChild(o, n) or error("Infinite yield possible on '" .. full(o) .. ":WaitForChild(\"" .. n .. "\")'", 2) end
function methods.FindFirstChildOfClass(o, n) for _, c in data[o].kids do if data[c].class == n then return c end end return nil end
function methods.FindFirstChildWhichIsA(o, n, deep) for _, c in deep and methods.GetDescendants(o) or data[o].kids do if isA(data[c].class, n) then return c end end return nil end
local function above(o, ok) local p = data[o].parent while p do if ok(p) then return p end p = data[p].parent end return nil end
function methods.FindFirstAncestorOfClass(o, n) return above(o, function(p) return data[p].class == n end) end
function methods.FindFirstAncestorWhichIsA(o, n) return above(o, function(p) return isA(data[p].class, n) end) end
function methods.IsDescendantOf(o, a) return above(o, function(p) return p == a end) ~= nil end
function methods.GetAttribute(o, k) return data[o].attrs[k] end
function methods.SetAttribute(o, k, v) data[o].attrs[k] = v end
function methods.GetPropertyChangedSignal(o, k)
	assert(member(data[o].class, "p", k), k .. " is not a valid property name.")
	data[o].changed[k] = data[o].changed[k] or signal()
	return data[o].changed[k]
end
function methods.Destroy(o)
	for _, c in table.clone(data[o].kids) do methods.Destroy(c) end
	o.Parent = nil
	data[o].dead = true
end
function methods.IsGrounded(o) return o.Anchored end
function methods.GetService(o, n) for _, c in data[o].kids do if data[c].class == n then return c end end error("'" .. tostring(n) .. "' is not a valid Service name", 2) end
function methods.JSONDecode(_, s) return SIM.decode(s) end
function methods.JSONEncode(_, v) return SIM.encode(v) end
function methods.GetPlayerFromCharacter() return nil end
function methods.Create(_, o, info, goal)
	assert(typeof(info) == "TweenInfo", "TweenInfo expected")
	for k, v in goal do local was = o[k] assert(was ~= nil and typeof(was) == typeof(v), "TweenService:Create can't tween " .. k) end
	local t = make("Tween")
	data[t].goal = function() if not data[o].dead then for k, v in goal do o[k] = v end end end
	return t
end
function methods.Play(o) if data[o].goal then data[o].goal() end end
-- boxes only, axis aligned: enough to test the rules
local function box(p) local c, s = p.CFrame, p.Size return c.X - s.X / 2, c.Y - s.Y / 2, c.Z - s.Z / 2, c.X + s.X / 2, c.Y + s.Y / 2, c.Z + s.Z / 2 end
local function skipped(p, params)
	for _, f in params and params.FilterDescendantsInstances or {} do if p == f or methods.IsDescendantOf(p, f) then return true end end
	return false
end
function methods.GetPartBoundsInBox(o, cf, size, params)
	local out = {}
	for _, p in methods.GetDescendants(o) do
		if isA(data[p].class, "BasePart") and not skipped(p, params) then
			local a, b, c, x, y, z = box(p)
			if a < cf.X + size.X / 2 and x > cf.X - size.X / 2 and b < cf.Y + size.Y / 2 and y > cf.Y - size.Y / 2 and c < cf.Z + size.Z / 2 and z > cf.Z - size.Z / 2 then table.insert(out, p) end
		end
	end
	return out
end
function methods.Raycast(o, from, dir, params)
	assert(dir.X == 0 and dir.Z == 0 and dir.Y < 0, "the pretend Raycast only looks straight down")
	local best, hit
	for _, p in methods.GetDescendants(o) do
		if isA(data[p].class, "BasePart") and not skipped(p, params) then
			local a, _, c, x, y, z = box(p)
			if from.X >= a and from.X <= x and from.Z >= c and from.Z <= z and y <= from.Y and y >= from.Y + dir.Y and (not best or y > best) then best, hit = y, p end
		end
	end
	return hit and { Instance = hit, Distance = from.Y - best, Position = Vector3.new(from.X, best, from.Z) } or nil
end
function methods.GetBoundingBox(o)
	local lo, hi
	for _, p in methods.GetDescendants(o) do
		if isA(data[p].class, "BasePart") then
			local a, b, c, x, y, z = box(p)
			lo = lo and Vector3.new(math.min(lo.X, a), math.min(lo.Y, b), math.min(lo.Z, c)) or Vector3.new(a, b, c)
			hi = hi and Vector3.new(math.max(hi.X, x), math.max(hi.Y, y), math.max(hi.Z, z)) or Vector3.new(x, y, z)
		end
	end
	lo, hi = lo or Vector3.new(), hi or Vector3.new()
	return CFrame.new((lo + hi) * 0.5), hi - lo
end

-- ---------- json ----------
function SIM.encode(v)
	local t = type(v)
	if t == "table" then
		if #v > 0 or next(v) == nil then
			local out = {}
			for _, x in ipairs(v) do table.insert(out, SIM.encode(x)) end
			return "[" .. table.concat(out, ",") .. "]"
		end
		local out = {}
		for k, x in v do table.insert(out, SIM.encode(tostring(k)) .. ":" .. SIM.encode(x)) end
		return "{" .. table.concat(out, ",") .. "}"
	elseif t == "string" then
		return '"' .. v:gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"'
	end
	return tostring(v)
end
function SIM.decode(s)
	local i = 1
	local function ws() i = s:find("%S", i) or #s + 1 end
	local value
	local function str()
		local out = ""
		i += 1
		while s:sub(i, i) ~= '"' do
			local c = s:sub(i, i)
			if c == "\\" then
				i += 1
				c = s:sub(i, i)
				if c == "u" then c = utf8.char(tonumber(s:sub(i + 1, i + 4), 16)) i += 4 else c = ({ n = "\n", t = "\t", r = "\r" })[c] or c end
			end
			out ..= c
			i += 1
		end
		i += 1
		return out
	end
	function value()
		ws()
		local c = s:sub(i, i)
		if c == "{" or c == "[" then
			local close, out = c == "{" and "}" or "]", {}
			i += 1
			ws()
			while s:sub(i, i) ~= close do
				if c == "{" then ws() local k = str() ws() i += 1 out[k] = value() else table.insert(out, value()) end
				ws()
				if s:sub(i, i) == "," then i += 1 ws() end
			end
			i += 1
			return out
		elseif c == '"' then return str() end
		local w = s:match("^[%w%.%+%-]+", i)
		i += #w
		if w == "true" then return true elseif w == "false" then return false elseif w == "null" then return nil end
		return tonumber(w)
	end
	return value()
end

-- ---------- the place ----------
game = make("DataModel")
for _, s in { "Workspace", "Players", "Lighting", "ReplicatedFirst", "ReplicatedStorage", "ServerScriptService", "ServerStorage", "StarterGui", "StarterPack", "StarterPlayer", "HttpService", "TweenService", "RunService", "DataStoreService" } do
	make(s).Parent = game
end
workspace = game:GetService("Workspace")
Instance.new("Terrain", workspace)
local loaded = {}
function require(m)
	assert(typeof(m) == "Instance" and data[m].class == "ModuleScript", "Attempted to call require with invalid argument(s).")
	if loaded[m] == nil then
		local f, err = loadstring(SIM.scripts[m], "=" .. full(m))
		assert(f, err)
		local env = setmetatable({ script = m }, { __index = getfenv() })
		loaded[m] = setfenv(f, env)()
		assert(loaded[m] ~= nil, "Module code did not return exactly one value")
	end
	return loaded[m]
end
function SIM.module(parent, path, source)   -- "a/b/C.luau" under parent
	local at = parent
	for name in path:gmatch("[^/]+") do
		local mod = name:match("^(.*)%.luau$")
		local have = methods.FindFirstChild(at, mod or name)
		if not have then have = Instance.new(mod and "ModuleScript" or "Folder") have.Name = mod or name have.Parent = at end
		if mod then SIM.scripts[have] = source end
		at = have
	end
	return at
end
function SIM.set(o, k, v)   -- read-only properties the engine sets itself
	data[o].props[k] = v
	if data[o].changed[k] then data[o].changed[k]:Fire() end
end
function SIM.click(b) b.MouseButton1Down:Fire(0, 0) b.MouseButton1Up:Fire(0, 0) b.Activated:Fire() end
