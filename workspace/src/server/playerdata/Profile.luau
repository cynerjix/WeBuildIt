-- see the profilestore-data skill. ProfileStore (MadStudioRoblox, Apache-2.0) is in src/server/lib
local Players = game:GetService("Players")
local Schema = require(script.Parent.Schema)
local Ledger = require(script.Parent.Ledger)
local libOk, ProfileStore = pcall(require, script.Parent.Parent.lib.ProfileStore)

local Profile = {}
local profiles = {}

if not libOk then
	warn("[Profile] ProfileStore module missing, using temp in-memory data (nothing saves!)")
	Players.PlayerAdded:Connect(function(p)
		profiles[p] = { Data = Ledger.new(Schema) }
	end)
	Players.PlayerRemoving:Connect(function(p)
		profiles[p] = nil
	end)
else
	local store = ProfileStore.New("PlayerData_v1", Schema)
	local function onJoin(player)
		local profile = store:StartSessionAsync(`Player_{player.UserId}`, {
			Cancel = function()
				return player.Parent ~= Players
			end,
		})
		if not profile then
			player:Kick("Data failed to load, rejoin")
			return
		end
		profile:AddUserId(player.UserId)
		profile:Reconcile()
		profile.OnSessionEnd:Connect(function()
			profiles[player] = nil
			player:Kick("Data session ended, rejoin")
		end)
		if player.Parent == Players then
			profiles[player] = profile
		else
			profile:EndSession()
		end
	end
	Players.PlayerAdded:Connect(onJoin)
	for _, p in Players:GetPlayers() do
		task.spawn(onJoin, p)
	end
	Players.PlayerRemoving:Connect(function(p)
		if profiles[p] then
			profiles[p]:EndSession()
		end
	end)
end

function Profile.Get(player)
	return profiles[player] and profiles[player].Data
end

return Profile
