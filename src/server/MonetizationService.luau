--!strict
-- Everything sold for Robux: who owns which pass, handing out products exactly once, and the server-wide coin boost.
-- Nothing random is sold. Items with id 0 are free in Studio and closed everywhere else.

local HttpService = game:GetService("HttpService")
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local DataService = require(script.Parent.DataService)
local HubActions = require(script.Parent.HubActions)
local Progress = require(script.Parent.Progress)
local Trial = require(script.Parent.Trial)

local RECEIPTS_KEPT = 200

local MonetizationService = {}

local passListeners: { (Player, string) -> () } = {}
local reviveListeners: { (Player) -> () } = {}
local boughtNow: { [Player]: { [string]: boolean } } = {} -- passes confirmed in this session

function MonetizationService.has(player: Player, key: string): boolean
	local profile = DataService.get(player)
	return profile ~= nil and profile.passes[key] == true
end

-- fn(player) puts a player who is down back into the run
function MonetizationService.onRevive(fn: (Player) -> ())
	table.insert(reviveListeners, fn)
end

-- fn(player, key) when a pass turns out to be owned for the first time
function MonetizationService.onPass(fn: (Player, string) -> ())
	table.insert(passListeners, fn)
end

-- STATISTICS ------------------------------------------------------------------------------------------------------

local offers: { [Player]: { [string]: string } } = {} -- the last offer of each thing, until it is bought

local function opened(player: Player, key: string)
	local mine = offers[player] or {}
	offers[player] = mine
	mine[key] = HttpService:GenerateGUID(false)
	Progress.offer(player, mine[key], 1, key, if Economy.PASSES[key] then "Pass" else "Product")
end

local function sold(player: Player, key: string)
	local mine = offers[player]
	if mine and mine[key] then
		Progress.offer(player, mine[key], 2, key, if Economy.PASSES[key] then "Pass" else "Product")
		mine[key] = nil
	end
end

-- PASSES ----------------------------------------------------------------------------------------------------------

-- makes the save and the player match the passes they own
function MonetizationService.applyPasses(player: Player)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	for key, item in Economy.PASS_ITEMS do
		if profile.passes[key] then
			if item.gun and not profile.guns[item.gun] then
				profile.guns[item.gun] = 1
			end
			if item.hero then
				profile.heroes[item.hero] = true
			end
		end
	end
	profile.pass.owned = profile.passes.PREMIUM_PASS == true
	player:SetAttribute("VIP", profile.passes.VIP == true)
	DataService.changed(player)
end

local function givePass(player: Player, key: string)
	local profile = DataService.get(player)
	if not profile or profile.passes[key] then
		return
	end
	profile.passes[key] = true
	MonetizationService.applyPasses(player)
	for _, fn in passListeners do
		task.spawn(fn, player, key)
	end
end

local function ownsPass(player: Player, id: number): boolean?
	for attempt = 1, 3 do
		local ok, owns = pcall(MarketplaceService.UserOwnsGamePassAsync, MarketplaceService, player.UserId, id)
		if ok then
			return owns
		end
		task.wait(attempt)
	end
	return nil -- unknown: keep what the save says
end

local function checkPass(player: Player, key: string, id: number)
	local owns: boolean? = RunService:IsStudio()
	if id ~= 0 then
		owns = ownsPass(player, id)
	end
	local profile = DataService.get(player)
	if not profile then
		return
	elseif id ~= 0 and owns then
		givePass(player, key)
	elseif owns == false and profile.passes[key] and not (boughtNow[player] and boughtNow[player][key]) then
		profile.passes[key] = nil
		MonetizationService.applyPasses(player)
	end
end

local function onPassPrompt(player: Player, id: number, purchased: boolean)
	if not purchased or id == 0 then
		return
	end
	for key, pass in Economy.PASSES do
		-- asked again, because this event alone is not proof
		if pass.id == id and ownsPass(player, id) ~= false and DataService.get(player) then
			boughtNow[player] = boughtNow[player] or {}
			boughtNow[player][key] = true
			sold(player, key)
			givePass(player, key)
			DataService.toast(player, `{pass.title} IS YOURS!`, "good")
			DataService.save(player)
		end
	end
end

-- PRODUCTS --------------------------------------------------------------------------------------------------------

local function boostServer(player: Player)
	local now = os.time()
	local current = workspace:GetAttribute("BoostUntil")
	local from = if typeof(current) == "number" then math.max(current, now) else now
	workspace:SetAttribute("BoostUntil", from + Economy.BOOST_SECONDS)
	workspace:SetAttribute("BoostBy", player.DisplayName)
	Remotes.event("HubEvent"):FireAllClients("Boost", { by = player.DisplayName, ends = from + Economy.BOOST_SECONDS })
	for _, other in Players:GetPlayers() do
		DataService.toast(other, `{player.DisplayName} GAVE EVERYONE 2X COINS!`, "good")
	end
end

-- a revive that arrives when nobody is down any more turns into coins
local function revive(player: Player)
	local wasDown = player:GetAttribute("Down") == true
	if wasDown then
		for _, fn in reviveListeners do
			local ok, message = pcall(fn, player)
			if not ok then
				warn(`[Store] revive: {message}`)
			end
		end
	end
	if not wasDown or player:GetAttribute("Down") == true then
		local profile = DataService.get(player)
		if profile then
			local reward = Economy.scaled({ coins = Economy.UNUSED_REVIVE_COINS }, profile.unlocked)
			local got = Progress.grant(player, reward, "Robux:REVIVE")
			DataService.toast(player, `TOO LATE TO REVIVE: {Progress.describe(got)}`, "info")
		end
	end
end

local function maxGun(player: Player, profile: DataService.Profile, key: string, id: string)
	if (profile.guns[id] or 0) >= Weapons.GUN_LEVELS then
		local reward = Economy.scaled({ coins = Economy.PRODUCTS[key].price * Economy.COINS_PER_ROBUX }, profile.unlocked)
		local got = Progress.grant(player, reward, `Robux:{key}`)
		DataService.toast(player, `ALREADY MAX: {Progress.describe(got)}`, "info")
		return
	end
	profile.guns[id] = Weapons.GUN_LEVELS
	profile.gun = id
	DataService.toast(player, `{Weapons.gunById[id].title} IS MAX LEVEL!`, "good")
end

-- must not yield: the receipt is noted right after it
local function giveProduct(player: Player, profile: DataService.Profile, key: string)
	if key == "REVIVE" then
		revive(player)
	elseif key == "SERVER_BOOST" then
		boostServer(player)
	elseif Economy.PRODUCTS[key].maxGun then
		maxGun(player, profile, key, Economy.PRODUCTS[key].maxGun)
	else
		if key == "STARTER_PACK" then
			profile.starterPack = true
		end
		local reward = Economy.PRODUCTS[key].reward :: Economy.Reward
		local got = Progress.grant(player, Economy.scaled(reward, profile.unlocked), `Robux:{key}`)
		DataService.toast(player, Progress.describe(got), "good")
	end
end

local function productById(id: number): string?
	for key, product in Economy.PRODUCTS do
		if id ~= 0 and product.id == id then
			return key
		end
	end
	return nil
end

-- Granted is only answered once the reward and its receipt are saved together, so a purchase can neither
-- get lost nor count twice. Roblox asks again by itself only on the next join or purchase: a failed save is retried here.
local function processReceipt(receipt: any): Enum.ProductPurchaseDecision
	local later = Enum.ProductPurchaseDecision.NotProcessedYet
	local player = Players:GetPlayerByUserId(receipt.PlayerId)
	local profile = player and DataService.get(player)
	if not player or not profile then
		return later
	end
	local canSave = DataService.canSave(player)
	if not canSave and not RunService:IsStudio() then
		return later -- this session is not saved, so it waits for the next one
	end
	local purchase = tostring(receipt.PurchaseId)
	if not table.find(profile.receipts, purchase) then
		local key = productById(receipt.ProductId)
		if not key then
			warn(`[Store] unknown product {receipt.ProductId}`)
			return later
		end
		table.insert(profile.receipts, purchase)
		if #profile.receipts > RECEIPTS_KEPT then
			table.remove(profile.receipts, 1)
		end
		giveProduct(player, profile, key)
		sold(player, key)
		DataService.changed(player)
	end
	while canSave and not DataService.save(player) do
		task.wait(5)
		if not player.Parent or not DataService.canSave(player) then
			return later
		end
	end
	return Enum.ProductPurchaseDecision.PurchaseGranted
end

-- BUYING ----------------------------------------------------------------------------------------------------------

local function buyWithRobux(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local key = data.key
	if typeof(key) ~= "string" then
		return false, "NOT POSSIBLE"
	end
	local pass, product = Economy.PASSES[key], Economy.PRODUCTS[key]
	local item: { id: number }? = pass or product
	if not item then
		return false, "NOT POSSIBLE"
	elseif profile.passes[key] or (key == "STARTER_PACK" and profile.starterPack) then
		return false, "ALREADY YOURS"
	elseif product and product.maxGun and (profile.guns[product.maxGun] or 0) >= Weapons.GUN_LEVELS then
		return false, "ALREADY MAX LEVEL"
	elseif key == "REVIVE" and player:GetAttribute("Down") ~= true then
		return false, "YOU ARE NOT DOWN"
	elseif key == "REVIVE" and (profile.boosts.Revive or 0) > 0 then
		return false, "USE YOUR EXTRA REVIVE FIRST"
	elseif Trial.is(player) then
		return false, "NOTHING CAN BE BOUGHT AS A TEST PLAYER"
	elseif not RunService:IsStudio() and not DataService.canSave(player) then
		return false, "YOUR SAVE DID NOT LOAD. PLEASE JOIN AGAIN!"
	end
	if item.id == 0 then
		if not RunService:IsStudio() then
			return false, "COMING SOON"
		elseif pass then
			givePass(player, key)
		else
			giveProduct(player, profile, key)
			DataService.changed(player)
		end
		return true, "FREE IN STUDIO"
	end
	opened(player, key)
	if pass then
		MarketplaceService:PromptGamePassPurchase(player, item.id)
	else
		MarketplaceService:PromptProductPurchase(player, item.id)
	end
	return true, ""
end

function MonetizationService.init()
	HubActions.handle("BuyWithRobux", buyWithRobux)
	MarketplaceService.ProcessReceipt = processReceipt
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(onPassPrompt)
	DataService.onLoaded(function(player)
		if Trial.is(player) then
			return -- a new player owns no passes
		end
		MonetizationService.applyPasses(player)
		for key, pass in Economy.PASSES do
			task.spawn(checkPass, player, key, pass.id)
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		boughtNow[player] = nil
		offers[player] = nil
	end)
end

return MonetizationService
