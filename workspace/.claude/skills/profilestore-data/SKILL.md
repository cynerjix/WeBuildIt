---
name: profilestore-data
description: Use for anything touching saved player data (coins, inventory, levels). Uses ProfileStore with session locking so data doesn't duplicate or get lost between servers.
---
# Player data with ProfileStore

ProfileStore (by MadStudio) session-locks each player's data, so if a player hops servers fast,
server A finishes saving before server B loads. Raw DataStore code gets this wrong (duped items, wipes).
It's already in the project at `src/server/lib/ProfileStore.luau` (github.com/MadStudioRoblox/ProfileStore, v1.0.3).
Docs: https://madstudioroblox.github.io/ProfileStore/api

## Schema.luau
```lua
return {
	Coins = 0,
	Inventory = {},
	Upgrades = {},
	Stats = { Playtime = 0 },
}
```

## Profile.luau (pattern)
```lua
local Players = game:GetService("Players")
local ProfileStore = require(script.Parent.Parent.lib.ProfileStore)
local Schema = require(script.Parent.Schema)

local store = ProfileStore.New("PlayerData_v1", Schema)
local profiles = {}

local function onJoin(player)
	local profile = store:StartSessionAsync(`Player_{player.UserId}`, {
		Cancel = function() return player.Parent ~= Players end,
	})
	if not profile then player:Kick("Data failed to load, rejoin") return end
	profile:AddUserId(player.UserId) -- GDPR
	profile:Reconcile()              -- fills in new Schema fields for old players
	profile.OnSessionEnd:Connect(function()
		profiles[player] = nil
		player:Kick("Data session ended, rejoin")
	end)
	if player.Parent == Players then profiles[player] = profile else profile:EndSession() end
end

Players.PlayerAdded:Connect(onJoin)
for _, p in Players:GetPlayers() do task.spawn(onJoin, p) end
Players.PlayerRemoving:Connect(function(p)
	if profiles[p] then profiles[p]:EndSession() end
end)

return { Get = function(player) return profiles[player] and profiles[player].Data end }
```

## Rules
- Only change data on the server, through `Profile.Get(player)`.
- Adding a field = add it to Schema. Reconcile handles old players. Never wipe.
- Renaming the store key (`PlayerData_v1`) wipes everyone. Don't do it without the user saying so.
- Studio: turn on "Enable Studio Access to API Services" or loading fails in playtests.
