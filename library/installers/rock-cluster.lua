-- 3 grey rocks of different sizes
local folder = workspace:FindFirstChild("Library") or Instance.new("Folder")
folder.Name = "Library"
folder.Parent = workspace

local model = Instance.new("Model")
model.Name = "RockCluster"

local rocks = {
	{ Vector3.new(5, 3.5, 4.5), Vector3.new(0, 1.6, 0), 20 },
	{ Vector3.new(3, 2.2, 3.2), Vector3.new(3.8, 1, 1.5), 55 },
	{ Vector3.new(2, 1.4, 2.2), Vector3.new(-3, 0.6, 2.2), 80 },
}
local first
for i, r in rocks do
	local p = Instance.new("Part")
	p.Name = "Rock" .. i
	p.Size = r[1]
	p.CFrame = CFrame.new(r[2]) * CFrame.Angles(math.rad(8 * i), math.rad(r[3]), math.rad(-6 * i))
	p.Color = Color3.fromRGB(120 + i * 8, 122 + i * 8, 128 + i * 8)
	p.Material = Enum.Material.Slate
	p.Anchored = true
	p.Parent = model
	first = first or p
end

model.PrimaryPart = first
model.Parent = folder
game:GetService("Selection"):Set({ model })
return "Added RockCluster to Workspace.Library"
