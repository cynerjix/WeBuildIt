local Ledger = {}

function Ledger.new(schema)
	local data = {}
	for key, value in schema do
		data[key] = if type(value) == "table" then Ledger.new(value) else value
	end
	return data
end

local function validAmount(amount)
	return type(amount) == "number" and amount >= 0 and amount < math.huge and amount % 1 == 0
end

function Ledger.award(data, amount)
	if not validAmount(amount) then
		return false
	end
	data.Coins += amount
	return true
end

function Ledger.buy(data, itemId, catalog)
	local item = catalog[itemId]
	if not item or not validAmount(item.price) or data.Coins < item.price then
		return false
	end
	data.Coins -= item.price
	data.Inventory[itemId] = (data.Inventory[itemId] or 0) + 1
	return true
end

function Ledger.grantReceipt(data, receiptId, amount)
	if type(receiptId) ~= "string" or receiptId == "" or data.Purchases[receiptId] then
		return false
	end
	if not Ledger.award(data, amount) then
		return false
	end
	data.Purchases[receiptId] = true
	return true
end

return Ledger
