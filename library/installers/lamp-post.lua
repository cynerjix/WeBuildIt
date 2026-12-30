-- street lamp with a warm PointLight
local folder = workspace:FindFirstChild("Library") or Instance.new("Folder")
folder.Name = "Library"
folder.Parent = workspace

local model = Instance.new("Model")
model.Name = "LampPost"

local function part(name, size, pos, color, material)
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.Position = pos
	p.Color = color
	p.Material = material
	p.Anchored = true
	p.Parent = model
	return p
end

local base =
	part("Base", Vector3.new(2, 0.6, 2), Vector3.new(0, 0.3, 0), Color3.fromRGB(45, 45, 50), Enum.Material.Metal)
part("Pole", Vector3.new(0.6, 10, 0.6), Vector3.new(0, 5.6, 0), Color3.fromRGB(45, 45, 50), Enum.Material.Metal)
part("Cap", Vector3.new(2.2, 0.5, 2.2), Vector3.new(0, 11.4, 0), Color3.fromRGB(45, 45, 50), Enum.Material.Metal)
local bulb =
	part("Bulb", Vector3.new(1.6, 1.4, 1.6), Vector3.new(0, 10.5, 0), Color3.fromRGB(255, 220, 150), Enum.Material.Neon)

local light = Instance.new("PointLight")
light.Color = Color3.fromRGB(255, 210, 140)
light.Range = 18
light.Brightness = 2
light.Parent = bulb

model.PrimaryPart = base
model.Parent = folder
game:GetService("Selection"):Set({ model })
return "Added LampPost to Workspace.Library"
