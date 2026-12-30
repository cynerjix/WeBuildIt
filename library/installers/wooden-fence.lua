-- 4-post wooden fence section, 16 studs long
local folder = workspace:FindFirstChild("Library") or Instance.new("Folder")
folder.Name = "Library"
folder.Parent = workspace

local model = Instance.new("Model")
model.Name = "WoodenFence"
local wood = Color3.fromRGB(150, 105, 64)

local first
for i = 0, 3 do
	local post = Instance.new("Part")
	post.Name = "Post" .. i
	post.Size = Vector3.new(0.8, 4, 0.8)
	post.Position = Vector3.new(i * 5 - 7.5, 2, 0)
	post.Color = wood
	post.Material = Enum.Material.Wood
	post.Anchored = true
	post.Parent = model
	first = first or post
end
for _, y in { 1.4, 3 } do
	local rail = Instance.new("Part")
	rail.Name = "Rail"
	rail.Size = Vector3.new(16, 0.5, 0.4)
	rail.Position = Vector3.new(0, y, 0)
	rail.Color = wood
	rail.Material = Enum.Material.Wood
	rail.Anchored = true
	rail.Parent = model
end

model.PrimaryPart = first
model.Parent = folder
game:GetService("Selection"):Set({ model })
return "Added WoodenFence to Workspace.Library"
