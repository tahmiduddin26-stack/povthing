--!strict
-- The only place that pays or takes currency, and that turns a finished run into progress.
-- Also reports the economy and the first steps of new players to Roblox analytics.

local AnalyticsService = game:GetService("AnalyticsService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Planets = require(ReplicatedStorage.Shared.Planets)
local Doors = require(ReplicatedStorage.Shared.Doors)
local Sectors = require(ReplicatedStorage.Shared.Sectors)
local Stats = require(ReplicatedStorage.Shared.Stats)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local Worlds = require(ReplicatedStorage.Shared.Worlds)
local DataService = require(script.Parent.DataService)
local Trial = require(script.Parent.Trial)

export type RunResult = {
	level: number,
	win: boolean,
	time: number,
	kills: number,
	bosses: number,
	byMonster: { [string]: number },
	coins: number, -- picked up in the run, GREED already in it
	jackpot: number, -- coins of the golden monster, never cut by the pickup limit
	stars: number,
	share: number?, -- of the planet, only for who joined it late (server/Joins)
}
export type RunRewards = {
	coins: number,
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
	if Trial.is(player) then
		return
	end
	local kind = TRANSACTIONS[string.split(why, ":")[1]]
	pcall(function()
		AnalyticsService:LogEconomyEvent(player, flow, currency, amount, balance, if kind then kind.Name else "Other", why)
	end)
end

-- the first steps of a new player, in the order they happen. Only ever add to the end
local FUNNEL = { "Joined", "First Run", "First Upgrade", "First Win", "First Gun Or Hero", "Planet 4" }

function Progress.step(player: Player, name: string)
	if Trial.is(player) then
		return
	end
	local profile = DataService.get(player)
	local step = table.find(FUNNEL, name)
	if profile and step and not profile.funnel[name] then
		profile.funnel[name] = true
		pcall(function()
			AnalyticsService:LogOnboardingFunnelStepEvent(player, step, name)
		end)
	end
end

-- where players leave the training. A funnel of its own: the onboarding funnel may only grow at its end
function Progress.tutorial(player: Player, session: string, step: number)
	if Trial.is(player) then
		return
	end
	pcall(function()
		AnalyticsService:LogFunnelStepEvent(player, "Tutorial", session, step, GameConfig.School.Steps[step])
	end)
end

-- up to three things the dashboard can be split by
local function fields(one: string, two: string?, three: string?): { [string]: string }
	local K = Enum.AnalyticsCustomFieldKeys
	local all: { [string]: string } = { [K.CustomField01.Name] = one }
	if two then
		all[K.CustomField02.Name] = two
	end
	if three then
		all[K.CustomField03.Name] = three
	end
	return all
end

-- how far players get: planets they opened, once each. Only ever add to the end
local MILES = { 2, 3, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50 }

local function reached(player: Player, profile: Profile)
	if Trial.is(player) then
		return
	end
	for step, planet in MILES do
		local name = `Reached Planet {planet}`
		if profile.unlocked >= planet and not profile.funnel[name] then
			profile.funnel[name] = true
			pcall(function()
				AnalyticsService:LogFunnelStepEvent(player, "Planets", tostring(player.UserId), step, name)
			end)
		end
	end
end

-- where runs end, and how: "Won", "Died" or "Left". The value is how long it lasted
function Progress.runEnded(player: Player, planet: number, sector: number, how: string, seconds: number)
	if Trial.is(player) then
		return
	end
	pcall(function()
		AnalyticsService:LogCustomEvent(
			player,
			"RunEnded",
			math.max(math.floor(seconds), 0),
			fields(string.format("Planet %02d", planet), `Sector {sector}`, how)
		)
	end)
end

-- Robux: Roblox's window came up (1), and they paid (2). `session` = this one offer
function Progress.offer(player: Player, session: string, step: number, key: string, kind: string)
	if Trial.is(player) then
		return
	end
	pcall(function()
		local place = if player:GetAttribute("RunId") then "In a run" else "In the hub"
		AnalyticsService:LogFunnelStepEvent(player, "Robux", session, step, if step == 1 then "Offer Opened" else "Bought", fields(key, kind, place))
	end)
end

-- CURRENCY --------------------------------------------------------------------------------------------------------

local function add(player: Player, profile: Profile, amount: number, why: string)
	amount = math.floor(amount)
	if amount > 0 then
		profile.coins += amount
		logEconomy(player, Enum.AnalyticsEconomyFlowType.Source, "coins", amount, profile.coins, why)
	end
end

-- pays exactly what it is told (scale rewards with Economy.scaled first).
-- `why` is "Daily", "Quest:kills1"... Returns what the player got, a gun or hero they already had becomes coins
function Progress.grant(player: Player, reward: Economy.Reward, why: string): Economy.Reward
	local profile = DataService.get(player)
	if not profile then
		return {}
	end
	local got: Economy.Reward = { coins = reward.coins }
	if reward.gun then
		if profile.guns[reward.gun] then
			got.coins = (got.coins or 0) + Economy.duplicateCoins(profile.unlocked)
		else
			profile.guns[reward.gun] = 1
			got.gun = reward.gun
		end
	end
	if reward.hero then
		if profile.heroes[reward.hero] then
			got.coins = (got.coins or 0) + Economy.duplicateCoins(profile.unlocked)
		else
			profile.heroes[reward.hero] = true
			got.hero = reward.hero
		end
	end
	local style = if reward.style then Extras.styleById[reward.style] else nil
	if style then
		if profile.styles[style.id] then
			got.coins = (got.coins or 0) + Economy.duplicateCoins(profile.unlocked)
		else
			profile.styles[style.id] = true
			got.style = style.id
			if style.kind == "trail" then -- worn right away, like a bought one
				profile.trail = style.id
			else
				profile.burst = style.id
			end
		end
	end
	add(player, profile, got.coins or 0, why)
	DataService.changed(player)
	return got
end

-- takes the price, or returns false and why not
function Progress.spend(player: Player, price: number, why: string): (boolean, string)
	local profile = DataService.get(player)
	if not profile then
		return false, "LOADING"
	elseif profile.coins < price then
		return false, `NEED {price - profile.coins} MORE COINS`
	end
	if price > 0 then
		profile.coins -= price
		logEconomy(player, Enum.AnalyticsEconomyFlowType.Sink, "coins", price, profile.coins, why)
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

-- a reward in words: "SCATTER, +150 COINS"
function Progress.describe(reward: Economy.Reward): string
	local words = {}
	if reward.gun then
		table.insert(words, Weapons.gunById[reward.gun].title)
	end
	if reward.hero then
		table.insert(words, Weapons.heroById[reward.hero].title)
	end
	if reward.style then
		table.insert(words, Extras.styleById[reward.style].title)
	end
	if (reward.coins or 0) > 0 then
		table.insert(words, `+{reward.coins} COINS`)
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
function Progress.saveSector(player: Player, planet: number, sector: number, level: number, xp: number, cards: { [string]: number }, door: Doors.Door?)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local before = Progress.saved(player, planet)
	if before and before.sector > sector then
		return -- helping a friend who is further back never costs one's own place
	end
	local kept = {}
	for id, count in cards do
		if knownCard(id) then -- not the hidden ones
			kept[id] = count
		end
	end
	profile.saves[tostring(planet)] = { sector = sector, level = level, xp = math.floor(xp), cards = kept, door = door }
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
	local door = save.door
	if type(door) ~= "table" or not Sectors.byId[door.twist or ""] or not Doors.prizes[door.prize or ""] then
		door = nil
	end
	return {
		sector = Sectors.fit(planet, math.clamp(math.floor(save.sector), 1, Sectors.COUNT)),
		door = door,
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
-- a win is theirs when they were there for enough of it
local function won(result: RunResult): boolean
	return result.win and (result.share == nil or result.share >= GameConfig.Join.StarShare)
end

local function counts(result: RunResult): boolean
	return won(result) or result.time >= Economy.RUN.CountTime
end

-- coins of this run with every multiplier, and without the server boost and the passes (what the COIN DOUBLER adds).
-- A server boost counts when it was on at any time of the run
local function runCoins(player: Player, profile: Profile, result: RunResult): (number, number)
	local greed = Stats.compute(Progress.loadout(player), {}).coins
	local coins = Economy.runCoins(result.level, result.win, result.time, result.coins / greed)
	coins += result.jackpot * Economy.levelScale(result.level)
	if result.win and result.share then -- the pay for winning, by how much of it they were there for
		coins -= Economy.RUN.WinCoins * (1 - result.share) * Economy.levelScale(result.level)
	end
	if profile.stats.runs == 0 and counts(result) then
		coins = math.max(coins, Economy.RUN.FirstRunCoins)
	end
	coins *= greed
	local plain = math.floor(coins)
	local boostUntil = workspace:GetAttribute("BoostUntil")
	if typeof(boostUntil) == "number" and boostUntil > os.time() - result.time then
		coins *= Economy.MULTIPLIERS.Boost
	end
	for _, key in { "VIP", "DOUBLE_COINS" } do
		if profile.passes[key] then
			coins *= Economy.MULTIPLIERS[key]
		end
	end
	return math.floor(coins), plain
end

-- Stars of a win. Returns the level 1 coins for it, whether it was the first clear, and whether it was a friend's planet they
-- have not reached: that one gets no stars, but counts as finishing their own (shared/Planets.advance).
local function clearLevel(profile: Profile, level: number, stars: number): (number, boolean, boolean)
	local open = Planets.open(profile)
	local guest = level > open
	if guest then
		profile.levels[tostring(open)] = profile.levels[tostring(open)] or 0 -- also when the rocket still needs fuel
		return 0, false, true
	elseif level < open then -- already open further on
		profile.unlocked = math.max(profile.unlocked, level + 1)
	end
	local key = tostring(level)
	local before = profile.levels[key] or 0
	profile.levels[key] = math.max(before, stars)
	local coins = 0
	if before == 0 then
		coins += if Worlds.level(level).finalIsBoss then Economy.RUN.BossClearCoins else Economy.RUN.ClearCoins
	end
	if stars == 3 and before < 3 then
		coins += Economy.RUN.StarCoins
	end
	return coins, before == 0, false
end

-- what is in the chest the boss loses after a sector, in level 1 coins. Never empty, and never for sale.
-- For tests in Studio: the attribute ChestJackpot = true on ServerStorage
function Progress.openChest(player: Player, rng: Random): { coins: number, jackpot: boolean }
	local C = Sectors.Chest
	local profile = DataService.get(player)
	local dry = if profile then profile.dryChests else 0
	local jackpot = rng:NextNumber() < C.Chance or dry + 1 >= C.Sure
	if RunService:IsStudio() and ServerStorage:GetAttribute("ChestJackpot") == true then
		jackpot = true
	end
	if profile then
		profile.dryChests = if jackpot then 0 else dry + 1
	end
	return { coins = if jackpot then C.Jackpot else rng:NextInteger(C.Small[1], C.Small[2]), jackpot = jackpot }
end

-- what beating this planet pays at least, shown after every sector to play for: without the coins from the floor, the stars
-- and server boosts. `planet` = where a first win leads on to, when it is sure to be open then
function Progress.prize(player: Player, level: number): { coins: number, planet: number? }
	local profile = DataService.get(player)
	if not profile then
		return { coins = Economy.scaledCoins(Economy.RUN.WinCoins, level) }
	end
	local bare = { level = level, win = true, time = 0, kills = 0, bosses = 1, byMonster = {}, coins = 0, jackpot = 0, stars = 1 }
	local _, coins = runCoins(player, profile, bare)
	for _, key in { "VIP", "DOUBLE_COINS" } do
		if profile.passes[key] then
			coins *= Economy.MULTIPLIERS[key]
		end
	end
	local open, after = Planets.open(profile), level + 1
	local first = level <= open and profile.levels[tostring(level)] == nil
	if first then
		local extra = if Worlds.level(level).finalIsBoss then Economy.RUN.BossClearCoins else Economy.RUN.ClearCoins
		coins += Economy.scaledCoins(extra, level)
	end
	local sure = after <= open or profile.fuel >= Planets.fuelNeed(after)
	return { coins = math.floor(coins), planet = if first and after <= Worlds.COUNT and sure then after else nil }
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

-- experience for the account level and the season pass. Returns levels gained and level 1 coins for them
local function addXp(profile: Profile, xp: number): (number, number)
	local account = profile.account
	local level, left, ups, coins = Economy.addAccountXp(account.level, account.xp, xp)
	account.level, account.xp = level, left
	profile.pass.xp += xp
	return ups, coins
end

local function countStats(profile: Profile, result: RunResult)
	local stats = profile.stats
	stats.kills += result.kills
	stats.runs += if counts(result) then 1 else 0
	stats.bosses += result.bosses
	stats.best = math.max(stats.best, result.time)
	if won(result) then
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
	local stars = if won(result) then math.clamp(result.stars, 1, 3) else 0
	local rewards: RunRewards = { coins = 0, accountXp = 0, levelUps = 0, stars = stars, firstClear = false, newMonsters = {} }
	if not profile then
		return rewards
	end
	local coins, plain = runCoins(player, profile, result) -- before the run is counted: the first one pays more
	rewards.coins = coins
	if counts(result) and plain > 0 and Progress.useBoost(player, "Coins") then
		local extra = plain * (Extras.COIN_TIMES - 1)
		rewards.coins += extra
		DataService.toast(player, `COIN DOUBLER USED: +{extra} COINS!`, "good")
	end
	rewards.accountXp = Economy.runXp(result.level, won(result), result.time, result.kills, stars)
	countStats(profile, result)
	local new, elites = countMonsters(profile, result.byMonster)
	rewards.newMonsters = new
	local carried, clearCoins = false, 0
	if won(result) then
		clearCoins, rewards.firstClear, carried = clearLevel(profile, result.level, stars)
		profile.saves[tostring(result.level)] = nil
	end
	if counts(result) then
		Planets.refuel(profile, result.time)
	end
	rewards.unlocked = Planets.advance(profile, carried)
	local nextPlanet = Planets.open(profile) + 1
	if not rewards.unlocked and counts(result) and nextPlanet <= Worlds.COUNT and Planets.fuelNeed(nextPlanet) > 0 then
		local title = Worlds.level(nextPlanet).title
		DataService.toast(player, `ROCKET FUEL {Planets.fuelShare(profile)}% FOR {title}`, "info")
	end
	local ups, levelCoins = addXp(profile, rewards.accountXp)
	rewards.levelUps = ups
	rewards.coins += Economy.scaledCoins(clearCoins, result.level) + Economy.scaledCoins(levelCoins, profile.unlocked)
	Progress.grant(player, { coins = rewards.coins }, `Run:{result.level}`)

	Progress.track(player, "runs", if counts(result) then 1 else 0)
	Progress.track(player, "wins", if won(result) then 1 else 0)
	Progress.track(player, "kills", result.kills)
	Progress.track(player, "bosses", result.bosses)
	Progress.track(player, "elites", elites)
	Progress.track(player, "stars", stars)
	Progress.track(player, "seconds", result.time)
	Progress.step(player, "First Run")
	if won(result) then
		Progress.step(player, "First Win")
	end
	if profile.unlocked >= 4 then
		Progress.step(player, "Planet 4")
	end
	reached(player, profile)
	task.spawn(DataService.save, player)
	return rewards
end

function Progress.init()
	DataService.onLoaded(function(player, profile)
		Planets.advance(profile, false) -- the wait for a planet got shorter since they last played
		Progress.step(player, "Joined")
		reached(player, profile)
	end)
end

return Progress
