--!strict
-- Guns, heroes, gadgets, perks, styles and boosts bought with coins, equipping them, and the settings.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local Skills = require(ReplicatedStorage.Shared.Skills)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local DataService = require(script.Parent.DataService)
local HubActions = require(script.Parent.HubActions)
local Journal = require(script.Parent.Journal)
local Progress = require(script.Parent.Progress)

local TUTORIAL_MAX = 100

local ShopService = {}

type Item = { id: string, title: string, coins: number, robux: boolean? }

-- the parts guns and heroes have in common
local function pay(player: Player, item: Item): (boolean, string)
	if item.robux then
		return false, "GET IT IN THE STORE"
	end
	return Progress.spend(player, item.coins, `Shop:{item.id}`)
end

local function buyGun(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local gun = Weapons.gunById[data.id]
	if not gun then
		return false, "NOT POSSIBLE"
	elseif profile.guns[gun.id] then
		return false, "ALREADY YOURS"
	end
	local ok, message = pay(player, gun)
	if not ok then
		return false, message
	end
	profile.guns[gun.id] = 1
	Journal.changed(player, "Gun", profile.gun, gun.id, "Bought")
	profile.gun = gun.id
	Progress.step(player, "First Gun Or Hero")
	return true, `{gun.title} IS YOURS!`
end

local function buyHero(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local hero = Weapons.heroById[data.id]
	if not hero then
		return false, "NOT POSSIBLE"
	elseif profile.heroes[hero.id] then
		return false, "ALREADY YOURS"
	end
	local ok, message = pay(player, hero)
	if not ok then
		return false, message
	end
	profile.heroes[hero.id] = true
	Journal.changed(player, "Hero", profile.hero, hero.id, "Bought")
	profile.hero = hero.id
	Progress.step(player, "First Gun Or Hero")
	return true, `{hero.title} IS YOURS!`
end

local function equipGun(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local gun = Weapons.gunById[data.id]
	if not gun or not profile.guns[gun.id] then
		return false, "NOT YOURS YET"
	end
	Journal.changed(player, "Gun", profile.gun, gun.id, "Equipped")
	profile.gun = gun.id
	DataService.changed(player)
	return true, `{gun.title} EQUIPPED`
end

local function equipHero(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local hero = Weapons.heroById[data.id]
	if not hero or not profile.heroes[hero.id] then
		return false, "NOT YOURS YET"
	end
	Journal.changed(player, "Hero", profile.hero, hero.id, "Equipped")
	profile.hero = hero.id
	DataService.changed(player)
	return true, `{hero.title} EQUIPPED`
end

local function buyGadget(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local gadget = Skills.byId[data.id]
	if not gadget then
		return false, "NOT POSSIBLE"
	elseif Skills.owns(profile, gadget.id) then
		return false, "ALREADY YOURS"
	end
	local ok, message = Progress.spend(player, gadget.coins, `Shop:{gadget.id}`)
	if not ok then
		return false, message
	end
	profile.gadgets[gadget.id] = true
	profile.gadget = gadget.id
	return true, `{gadget.title} IS YOURS!`
end

local function equipGadget(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local gadget = Skills.byId[data.id]
	if not gadget or not Skills.owns(profile, gadget.id) then
		return false, "NOT YOURS YET"
	end
	profile.gadget = gadget.id
	DataService.changed(player)
	return true, `{gadget.title} EQUIPPED`
end

local function upgradeGun(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local gun = Weapons.gunById[data.id]
	local level = gun and profile.guns[gun.id]
	if not level then
		return false, "NOT YOURS YET"
	elseif level >= Weapons.GUN_LEVELS then
		return false, "MAX LEVEL"
	end
	local ok, message = Progress.spend(player, Weapons.gunUpgradeCost(gun, level), `Shop:{gun.id}Upgrade`)
	if not ok then
		return false, message
	end
	profile.guns[gun.id] = level + 1
	Progress.track(player, "upgrades", 1)
	Progress.step(player, "First Upgrade")
	return true, `{gun.title} LEVEL {level + 1}`
end

local function buyPerk(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local perk = Weapons.perkById[data.id]
	if not perk then
		return false, "NOT POSSIBLE"
	end
	local level = profile.perks[perk.id] or 0
	if level >= perk.max then
		return false, "MAX LEVEL"
	end
	local ok, message = Progress.spend(player, Economy.perkCost(perk, level), `Shop:Perk{perk.id}`)
	if not ok then
		return false, message
	end
	profile.perks[perk.id] = level + 1
	Progress.track(player, "upgrades", 1)
	Progress.step(player, "First Upgrade")
	return true, `{perk.title} LEVEL {level + 1}`
end

-- puts a trail or a kill effect on, or takes it off
local function wear(profile: DataService.Profile, style: Extras.Style, on: boolean)
	local id = if on then style.id else ""
	if style.kind == "trail" then
		profile.trail = id
	else
		profile.burst = id
	end
end

local function buyStyle(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local style = Extras.styleById[data.id]
	if not style then
		return false, "NOT POSSIBLE"
	elseif profile.styles[style.id] then
		return false, "ALREADY YOURS"
	elseif style.prize then
		return false, "ONLY FROM DAY 7"
	end
	local ok, message = Progress.spend(player, style.coins, `Shop:{style.id}`)
	if not ok then
		return false, message
	end
	profile.styles[style.id] = true
	wear(profile, style, true)
	return true, `{style.title} IS YOURS!`
end

local function wearStyle(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local style = Extras.styleById[data.id]
	if not style or not profile.styles[style.id] then
		return false, "NOT YOURS YET"
	end
	local on = data.on == true
	if on or profile.trail == style.id or profile.burst == style.id then
		wear(profile, style, on)
	end
	DataService.changed(player)
	return true, `{style.title} {if on then "EQUIPPED" else "TAKEN OFF"}`
end

local function buyBoost(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local boost = Extras.boostById[data.id]
	if not boost then
		return false, "NOT POSSIBLE"
	end
	local have = profile.boosts[boost.id] or 0
	if have + boost.gives > boost.max then
		return false, "YOUR POCKET IS FULL"
	end
	local ok, message = Progress.spend(player, Economy.scaledCoins(boost.coins, profile.unlocked), `Shop:Boost{boost.id}`)
	if not ok then
		return false, message
	end
	profile.boosts[boost.id] = have + boost.gives
	return true, `{boost.title}: YOU HAVE {have + boost.gives}`
end

local function setSetting(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local value: any = data.value
	if typeof(data.key) ~= "string" or profile.settings[data.key] == nil then
		return false, "NOT POSSIBLE"
	elseif data.key == "music" or data.key == "sfx" then -- how loud, 0 to 1
		if typeof(value) ~= "number" or not (value >= 0 and value <= 1) then
			return false, "NOT POSSIBLE"
		end
	elseif data.key == "screen" then -- phones and tablets: which way round
		if value ~= "portrait" and value ~= "landscape" then
			return false, "NOT POSSIBLE"
		end
		Journal.screen(player, value)
	elseif typeof(value) ~= "boolean" then
		return false, "NOT POSSIBLE"
	end
	profile.settings[data.key] = value
	DataService.changed(player)
	return true, "SAVED"
end

local function setTutorial(player: Player, data: any): (boolean, string)
	local profile = DataService.get(player) :: DataService.Profile
	local step = HubActions.int(data.step, 0, TUTORIAL_MAX)
	if not step then
		return false, "NOT POSSIBLE"
	end
	profile.tutorial = math.max(profile.tutorial, step) -- never goes back
	DataService.changed(player)
	return true, "SAVED"
end

-- for the statistics: this one took coins
local function sells(handler: HubActions.Handler): HubActions.Handler
	return function(player, data)
		local ok, message = handler(player, data)
		if ok then
			Journal.bought(player)
		end
		return ok, message
	end
end

function ShopService.init()
	HubActions.handle("BuyGun", sells(buyGun))
	HubActions.handle("EquipGun", equipGun)
	HubActions.handle("UpgradeGun", sells(upgradeGun))
	HubActions.handle("BuyHero", sells(buyHero))
	HubActions.handle("EquipHero", equipHero)
	HubActions.handle("BuyGadget", sells(buyGadget))
	HubActions.handle("EquipGadget", equipGadget)
	HubActions.handle("BuyPerk", sells(buyPerk))
	HubActions.handle("BuyStyle", sells(buyStyle))
	HubActions.handle("WearStyle", wearStyle)
	HubActions.handle("BuyBoost", sells(buyBoost))
	HubActions.handle("SetSetting", setSetting)
	HubActions.handle("SetTutorial", setTutorial)
end

return ShopService
