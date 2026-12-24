--!strict
-- The only place that pays or takes currency, and that turns a finished run into progress.
-- Also reports the economy and the first steps of new players to Roblox analytics.

local AnalyticsService = game:GetService("AnalyticsService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Planets = require(ReplicatedStorage.Shared.Planets)
local Sectors = require(ReplicatedStorage.Shared.Sectors)
local Stats = require(ReplicatedStorage.Shared.Stats)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local Worlds = require(ReplicatedStorage.Shared.Worlds)
local DataService = require(script.Parent.DataService)

export type RunResult = {
	level: number,
	win: boolean,
	time: number,
	kills: number,
	bosses: number,
	byMonster: { [string]: number },
	coins: number, -- picked up in the run, GREED already in it
	jackpot: number, -- coins of the golden monster, never cut by the pickup limit
	gems: number,
	stars: number,
}
export type RunRewards = {
	coins: number,
	gems: number,
	accountXp: number,
	levelUps: number,
	stars: number,
	firstClear: boolean,
	unlocked: number?,
	newMonsters: { string },
}
type Profile = DataService.Profile

local Progress = {}

local trackers: { (Player, Profile, string, number) -> () } = {}

-- ANALYTICS -------------------------------------------------------------------------------------------------------

-- first word of `why` -> transaction type in the economy dashboard
local TRANSACTIONS = {
	Run = Enum.AnalyticsEconomyTransactionType.Gameplay,
	Index = Enum.AnalyticsEconomyTransactionType.Gameplay,
	Quest = Enum.AnalyticsEconomyTransactionType.Gameplay,
	Pass = Enum.AnalyticsEconomyTransactionType.Gameplay,
	Daily = Enum.AnalyticsEconomyTransactionType.TimedReward,
	Gift = Enum.AnalyticsEconomyTransactionType.TimedReward,
	Vip = Enum.AnalyticsEconomyTransactionType.TimedReward,
	Robux = Enum.AnalyticsEconomyTransactionType.IAP,
	Shop = Enum.AnalyticsEconomyTransactionType.Shop,
} :: { [string]: Enum.AnalyticsEconomyTransactionType }

local function logEconomy(player: Player, flow: Enum.AnalyticsEconomyFlowType, currency: string, amount: number, balance: number, why: string)
	local kind = TRANSACTIONS[string.split(why, ":")[1]]
	pcall(function()
		AnalyticsService:LogEconomyEvent(player, flow, currency, amount, balance, if kind then kind.Name else "Other", why)
	end)
end

-- the first steps of a new player, in the order they happen. Only ever add to the end
local FUNNEL = { "Joined", "First Run", "First Upgrade", "First Win", "First Gun Or Hero", "Planet 4" }

function Progress.step(player: Player, name: string)
	local profile = DataService.get(player)
	local step = table.find(FUNNEL, name)
	if profile and step and not profile.funnel[name] then
		profile.funnel[name] = true
		pcall(function()
			AnalyticsService:LogOnboardingFunnelStepEvent(player, step, name)
		end)
	end
end

-- CURRENCY --------------------------------------------------------------------------------------------------------

local function add(player: Player, profile: Profile, currency: "coins" | "gems", amount: number, why: string)
	amount = math.floor(amount)
	if amount > 0 then
		profile[currency] += amount
		logEconomy(player, Enum.AnalyticsEconomyFlowType.Source, currency, amount, profile[currency], why)
	end
end

-- pays exactly what it is told (scale rewards with Economy.scaled first).
-- `why` is "Daily", "Quest:kills1"... Returns what the player got, a gun or hero they already had becomes gems
function Progress.grant(player: Player, reward: Economy.Reward, why: string): Economy.Reward
	local profile = DataService.get(player)
	if not profile then
		return {}
	end
	local got: Economy.Reward = { coins = reward.coins, gems = reward.gems }
	if reward.gun then
		if profile.guns[reward.gun] then
			got.gems = (got.gems or 0) + Economy.DUPLICATE_GEMS
		else
			profile.guns[reward.gun] = 1
			got.gun = reward.gun
		end
	end
	if reward.hero then
		if profile.heroes[reward.hero] then
			got.gems = (got.gems or 0) + Economy.DUPLICATE_GEMS
		else
			profile.heroes[reward.hero] = true
			got.hero = reward.hero
		end
	end
	add(player, profile, "coins", got.coins or 0, why)
	add(player, profile, "gems", got.gems or 0, why)
	DataService.changed(player)
	return got
end

-- takes the price, or returns false and why not
function Progress.spend(player: Player, currency: "coins" | "gems", price: number, why: string): (boolean, string)
	local profile = DataService.get(player)
	if not profile then
		return false, "LOADING"
	elseif profile[currency] < price then
		return false, `NEED {price - profile[currency]} MORE {string.upper(currency)}`
	end
	if price > 0 then
		profile[currency] -= price
		logEconomy(player, Enum.AnalyticsEconomyFlowType.Sink, currency, price, profile[currency], why)
	end
	DataService.changed(player)
	return true, ""
end

function Progress.hasBoost(player: Player, id: string): boolean
	local profile = DataService.get(player)
	return profile ~= nil and (profile.boosts[id] or 0) > 0
end

-- takes one boost out of the pocket. False when there is none
function Progress.useBoost(player: Player, id: string): boolean
	local profile = DataService.get(player)
	local have = profile and profile.boosts[id] or 0
	if not profile or have < 1 then
		return false
	end
	profile.boosts[id] = have - 1
	DataService.changed(player)
	return true
end

-- a reward in words: "+150 COINS, +20 GEMS"
function Progress.describe(reward: Economy.Reward): string
	local words = {}
	if reward.gun then
		table.insert(words, Weapons.gunById[reward.gun].title)
	end
	if reward.hero then
		table.insert(words, Weapons.heroById[reward.hero].title)
	end
	if (reward.coins or 0) > 0 then
		table.insert(words, `+{reward.coins} COINS`)
	end
	if (reward.gems or 0) > 0 then
		table.insert(words, `+{reward.gems} GEMS`)
	end
	return table.concat(words, ", ")
end

-- EVENTS FOR QUESTS -----------------------------------------------------------------------------------------------

-- fn(player, profile, event, amount) for every event in Economy.QUESTS
function Progress.onTrack(fn: (Player, Profile, string, number) -> ())
	table.insert(trackers, fn)
end

function Progress.track(player: Player, event: string, amount: number)
	local profile = DataService.get(player)
	if profile and amount > 0 then
		for _, fn in trackers do
			fn(player, profile, event, amount)
		end
	end
end

-- RUNS ------------------------------------------------------------------------------------------------------------

-- `runs` lets the run code give brand new players a shorter first run
function Progress.loadout(player: Player): Stats.Loadout & { runs: number }
	local profile = DataService.get(player)
	if not profile then
		return { gun = "GunPopper", gunLevel = 1, hero = "HeroRookie", perks = {}, runs = 0 }
	end
	return {
		gun = profile.gun,
		gunLevel = profile.guns[profile.gun] or 1,
		hero = profile.hero,
		perks = table.clone(profile.perks),
		runs = profile.stats.runs,
	}
end

local function knownCard(id: string): boolean
	local base = string.gsub(id, "!$", "")
	return id == Weapons.GUN_EVOLVED or (Weapons.abilityById[base] or Weapons.passiveById[id] or Weapons.gunCardById[id]) ~= nil
end

-- a sector was beaten: from now on this planet goes on with `sector`, whatever happens
function Progress.saveSector(player: Player, planet: number, sector: number, level: number, xp: number, cards: { [string]: number })
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local kept = {}
	for id, count in cards do
		if knownCard(id) then -- not the hidden ones
			kept[id] = count
		end
	end
	profile.saves[tostring(planet)] = { sector = sector, level = level, xp = math.floor(xp), cards = kept }
	DataService.changed(player)
	task.spawn(DataService.save, player)
end

-- where this player goes on with a planet, nil = from the start
function Progress.saved(player: Player, planet: number): DataService.Save?
	local profile = DataService.get(player)
	local save: any = profile and profile.saves[tostring(planet)]
	if type(save) ~= "table" or type(save.sector) ~= "number" or type(save.cards) ~= "table" then
		return nil
	end
	local cards = {}
	for id, count in save.cards do
		if knownCard(id) and type(count) == "number" then
			cards[id] = math.clamp(math.floor(count), 1, GameConfig.Run.MaxCardLevel)
		end
	end
	return {
		sector = math.clamp(math.floor(save.sector), 1, Sectors.COUNT),
		level = math.max(math.floor(tonumber(save.level) or 1), 1),
		xp = math.max(tonumber(save.xp) or 0, 0),
		cards = cards,
	}
end

function Progress.forget(player: Player, planet: number)
	local profile = DataService.get(player)
	if profile and profile.saves[tostring(planet)] then
		profile.saves[tostring(planet)] = nil
		DataService.changed(player)
	end
end

-- leaving right away is not a run, so it can not be farmed
local function counts(result: RunResult): boolean
	return result.win or result.time >= Economy.RUN.CountTime
end

-- coins of this run with every multiplier. A server boost counts when it was on at any time of the run
local function runCoins(player: Player, profile: Profile, result: RunResult): number
	local greed = Stats.compute(Progress.loadout(player), {}).coins
	local coins = Economy.runCoins(result.level, result.win, result.time, result.coins / greed)
	coins += result.jackpot * Economy.levelScale(result.level)
	if profile.stats.runs == 0 and counts(result) then
		coins = math.max(coins, Economy.RUN.FirstRunCoins)
	end
	coins *= greed
	local boostUntil = workspace:GetAttribute("BoostUntil")
	if typeof(boostUntil) == "number" and boostUntil > os.time() - result.time then
		coins *= Economy.MULTIPLIERS.Boost
	end
	for _, key in { "VIP", "DOUBLE_COINS" } do
		if profile.passes[key] then
			coins *= Economy.MULTIPLIERS[key]
		end
	end
	return math.floor(coins)
end

-- Stars of a win. Returns the gems for it, whether it was the first clear, and whether it was a friend's planet they
-- have not reached: that one gets no stars, but counts as finishing their own (shared/Planets.advance).
local function clearLevel(profile: Profile, level: number, stars: number): (number, boolean, boolean)
	local open = Planets.open(profile)
	local guest = level > open
	if guest then
		return 0, false, true
	elseif level < open then -- already open further on
		profile.unlocked = math.max(profile.unlocked, level + 1)
	end
	local key = tostring(level)
	local before = profile.levels[key] or 0
	profile.levels[key] = math.max(before, stars)
	local gems = 0
	if before == 0 then
		gems += if Worlds.level(level).finalIsBoss then Economy.RUN.BossClearGems else Economy.RUN.ClearGems
	end
	if stars == 3 and before < 3 then
		gems += Economy.RUN.StarGems
	end
	return gems, before == 0, false
end

-- counts kills in the index. Returns monsters met for the first time and how many elites there were
local function countMonsters(profile: Profile, byMonster: { [string]: number }): ({ string }, number)
	local new, elites = {}, 0
	for model, kills in byMonster do
		local monster = Monsters.byName[model]
		if monster and kills > 0 then
			if not profile.index[model] then
				table.insert(new, model)
			end
			profile.index[model] = (profile.index[model] or 0) + kills
			if monster.tier == "elite" then
				elites += kills
			end
		end
	end
	return new, elites
end

-- experience for the account level and the season pass. Returns levels gained and gems for them
local function addXp(profile: Profile, xp: number): (number, number)
	local account = profile.account
	local level, left, ups, gems = Economy.addAccountXp(account.level, account.xp, xp)
	account.level, account.xp = level, left
	profile.pass.xp += xp
	return ups, gems
end

local function countStats(profile: Profile, result: RunResult)
	local stats = profile.stats
	stats.kills += result.kills
	stats.runs += if counts(result) then 1 else 0
	stats.bosses += result.bosses
	stats.best = math.max(stats.best, result.time)
	if result.win then
		stats.wins += 1
	end
	local week = Economy.week(os.time())
	if profile.week.id ~= week then
		profile.week = { id = week, kills = 0 }
	end
	profile.week.kills += result.kills
end

function Progress.finishRun(player: Player, result: RunResult): RunRewards
	local profile = DataService.get(player)
	local stars = if result.win then math.clamp(result.stars, 1, 3) else 0
	local rewards: RunRewards = { coins = 0, gems = 0, accountXp = 0, levelUps = 0, stars = stars, firstClear = false, newMonsters = {} }
	if not profile then
		return rewards
	end
	rewards.coins = runCoins(player, profile, result) -- before the run is counted: the first one pays more
	if counts(result) and rewards.coins > 0 and Progress.useBoost(player, "Coins") then
		rewards.coins *= Extras.COIN_TIMES
		DataService.toast(player, `COIN DOUBLER USED: {Extras.COIN_TIMES}X COINS!`, "good")
	end
	rewards.accountXp = Economy.runXp(result.level, result.win, result.time, result.kills, stars)
	countStats(profile, result)
	local new, elites = countMonsters(profile, result.byMonster)
	rewards.newMonsters = new
	local carried = false
	if result.win then
		rewards.gems, rewards.firstClear, carried = clearLevel(profile, result.level, stars)
		profile.saves[tostring(result.level)] = nil
	end
	if counts(result) then
		Planets.refuel(profile, result.time)
	end
	rewards.unlocked = Planets.advance(profile, carried)
	local nextPlanet = Planets.open(profile) + 1
	if not rewards.unlocked and counts(result) and nextPlanet <= Worlds.COUNT then
		local title = Worlds.level(nextPlanet).title
		DataService.toast(player, `ROCKET FUEL {Planets.fuelShare(profile)}% FOR {title}`, "info")
	end
	local ups, levelGems = addXp(profile, rewards.accountXp)
	rewards.levelUps = ups
	rewards.gems += levelGems + result.gems
	Progress.grant(player, { coins = rewards.coins, gems = rewards.gems }, `Run:{result.level}`)

	Progress.track(player, "runs", if counts(result) then 1 else 0)
	Progress.track(player, "wins", if result.win then 1 else 0)
	Progress.track(player, "kills", result.kills)
	Progress.track(player, "bosses", result.bosses)
	Progress.track(player, "elites", elites)
	Progress.track(player, "stars", stars)
	Progress.track(player, "seconds", result.time)
	Progress.step(player, "First Run")
	if result.win then
		Progress.step(player, "First Win")
	end
	if profile.unlocked >= 4 then
		Progress.step(player, "Planet 4")
	end
	task.spawn(DataService.save, player)
	return rewards
end

function Progress.init()
	DataService.onLoaded(function(player)
		Progress.step(player, "Joined")
	end)
end

return Progress
