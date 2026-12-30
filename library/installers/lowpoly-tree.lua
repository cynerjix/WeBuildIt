-- low-poly tree: trunk + 3 stacked leaf blocks
local folder = workspace:FindFirstChild("Library") or Instance.new("Folder")
folder.Name = "Library"
folder.Parent = workspace

local model = Instance.new("Model")
model.Name = "LowPolyTree"

local function part(name, size, cf, color, material)
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.CFrame = cf
	p.Color = color
	p.Material = material
	p.Anchored = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = model
	return p
end

local base = CFrame.new(0, 0, 0)
local trunk =
	part("Trunk", Vector3.new(1.6, 8, 1.6), base * CFrame.new(0, 4, 0), Color3.fromRGB(110, 74, 46), Enum.Material.Wood)
part(
	"Leaves1",
	Vector3.new(8, 3, 8),
	base * CFrame.new(0, 8.5, 0) * CFrame.Angles(0, math.rad(15), 0),
	Color3.fromRGB(76, 153, 72),
	Enum.Material.SmoothPlastic
)
part(
	"Leaves2",
	Vector3.new(6, 3, 6),
	base * CFrame.new(0, 11, 0) * CFrame.Angles(0, math.rad(40), 0),
	Color3.fromRGB(92, 172, 84),
	Enum.Material.SmoothPlastic
)
part(
	"Leaves3",
	Vector3.new(3.5, 2.5, 3.5),
	base * CFrame.new(0, 13.2, 0) * CFrame.Angles(0, math.rad(5), 0),
	Color3.fromRGB(110, 190, 98),
	Enum.Material.SmoothPlastic
)

model.PrimaryPart = trunk
model.Parent = folder
game:GetService("Selection"):Set({ model })
return "Added LowPolyTree to Workspace.Library"
