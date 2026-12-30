-- boots every service in services/ (each one has a Start function)
require(script.playerdata.Profile)
for _, mod in script.services:GetChildren() do
	if mod:IsA("ModuleScript") then
		local ok, err = pcall(function()
			require(mod).Start()
		end)
		if not ok then
			warn("service failed:", mod.Name, err)
		end
	end
end
print("[server] booted")
