---
name: roblox-boilerplate
description: Use when starting a game or adding a new system. The project layout every agent follows (src/server, src/client, src/shared, networking, playerdata) so code lands in consistent places.
---
# Project layout

```
src/
  server/
    init.server.luau        -- boots every service in server/services
    services/               -- one ModuleScript per system (ShopService, CoinService...)
    playerdata/
      Schema.luau           -- the data template (default values for a new player)
      Profile.luau          -- loads/saves with ProfileStore, gives other services the data
  client/
    init.client.luau        -- boots every controller in client/controllers
    controllers/            -- one ModuleScript per UI/feature (ShopController...)
  shared/
    networking/
      Remotes.luau          -- creates + returns every RemoteEvent/RemoteFunction by name
      Packets.luau          -- arg validators for each remote (types, ranges)
    config/                 -- item tables, prices, tuning numbers (Items.luau)
```

## Rules
- Services: `local X = {}  function X.Start() ... end  return X`. init calls `Start` on each.
- Every remote is declared in Remotes.luau. Never `Instance.new("RemoteEvent")` anywhere else.
- Every OnServerEvent checks its args with the matching Packets validator first. Reject bad input silently.
- Prices, drop rates, etc live in `shared/config`, never hardcoded in services.
- Player data is only touched through `Profile.Get(player)`. See the profilestore-data skill.
- New system = new service file + new controller file + remotes. Don't grow one giant script.
