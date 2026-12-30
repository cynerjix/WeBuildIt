-- validators for remote args. return true if the args are ok
local Packets = {}

function Packets.RequestPurchase(itemId)
	return typeof(itemId) == "string" and #itemId < 50
end

return Packets
