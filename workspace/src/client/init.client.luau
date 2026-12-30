for _, mod in script.controllers:GetChildren() do
	if mod:IsA("ModuleScript") then
		local ok, err = pcall(function()
			require(mod).Start()
		end)
		if not ok then
			warn("controller failed:", mod.Name, err)
		end
	end
end
print("[client] booted")
