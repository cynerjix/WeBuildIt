-- gold coin that spins and gives 1 Coins on touch (leaderstats.Coins if it exists)
local folder = workspace:FindFirstChild("Library") or Instance.new("Folder")
folder.Name = "Library"
folder.Parent = workspace

local coin = Instance.new("Part")
coin.Name = "Coin"
coin.Shape = Enum.PartType.Cylinder
coin.Size = Vector3.new(0.4, 3, 3)
coin.CFrame = CFrame.new(0, 3, 0) * CFrame.Angles(0, 0, math.rad(90))
coin.Color = Color3.fromRGB(255, 200, 40)
coin.Material = Enum.Material.Neon
coin.Anchored = true
coin.CanCollide = false

local script = Instance.new("Script")
script.Name = "CoinLogic"
script.Source = [[
local coin = script.Parent
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local start = coin.CFrame
local taken = false

RunService.Heartbeat:Connect(function()
	coin.CFrame = start * CFrame.Angles(os.clock() * 2, 0, 0)
end)

coin.Touched:Connect(function(hit)
	if taken then
		return
	end
	local player = Players:GetPlayerFromCharacter(hit.Parent)
	if not player then
		return
	end
	taken = true
	local stats = player:FindFirstChild("leaderstats")
	local coins = stats and stats:FindFirstChild("Coins")
	if coins then
		coins.Value += 1
	end
	coin.Transparency = 1
	task.wait(5)
	coin.Transparency = 0
	taken = false
end)
]]
script.Parent = coin

coin.Parent = folder
game:GetService("Selection"):Set({ coin })
return "Added Coin (spins, +1 Coins on touch) to Workspace.Library"
