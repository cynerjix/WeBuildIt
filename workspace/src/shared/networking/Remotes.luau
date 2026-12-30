-- every remote in the game is declared here
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local EVENTS = { "CoinsChanged", "RequestPurchase" }
local FUNCTIONS = {}

local folder
if RunService:IsServer() then
	folder = ReplicatedStorage:FindFirstChild("Remotes") or Instance.new("Folder")
	folder.Name = "Remotes"
	folder.Parent = ReplicatedStorage
	for _, n in EVENTS do
		if not folder:FindFirstChild(n) then
			Instance.new("RemoteEvent", folder).Name = n
		end
	end
	for _, n in FUNCTIONS do
		if not folder:FindFirstChild(n) then
			Instance.new("RemoteFunction", folder).Name = n
		end
	end
else
	folder = ReplicatedStorage:WaitForChild("Remotes")
end

local out = {}
for _, n in EVENTS do
	out[n] = folder:WaitForChild(n)
end
for _, n in FUNCTIONS do
	out[n] = folder:WaitForChild(n)
end
return out
