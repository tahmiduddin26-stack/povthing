--!strict
-- What everything pays and costs outside a run: run rewards, daily rewards, gifts, quests, pass, codes, passes and products.
-- Pure numbers and functions. The server pays with it, the menus show the same numbers.
-- `coins` in a reward are level 1 coins: always run a reward through Economy.scaled() before showing or paying it.

export type Reward = { coins: number?, gun: string?, hero: string?, style: string? }
export type Quest = { id: string, event: string, text: string, goal: number, coins: number, from: number? }
export type Pass = { id: number, price: number, title: string, blurb: string, order: number }
export type Product = { id: number, price: number, title: string, blurb: string, order: number, reward: Reward?, ribbon: string?, maxGun: string? }
export type Code = { reward: Reward, ends: number? }

local Extras = require(script.Parent.Extras)

local Economy = {}

-- TIME ------------------------------------------------------------------------------------------------------------

function Economy.day(now: number): number
	return now // 86400
end

-- weeks start on Monday, UTC
function Economy.week(now: number): number
	return (now // 86400 - 4) // 7
end

-- SCALE -----------------------------------------------------------------------------------------------------------

-- how much more a planet pays than the first one: 1x to 7.9x over the 50 planets. Tuned with tools/balance.py:
-- an average player buys the last thing for sale after about 35 hours
function Economy.levelScale(level: number): number
	return 1 + 0.14 * (level - 1)
end

local function round(coins: number): number
	return if coins < 1000 then math.floor(coins / 5 + 0.5) * 5 else math.floor(coins / 50 + 0.5) * 50
end

-- an amount of level 1 coins as it is paid on this planet
function Economy.scaledCoins(coins: number, planet: number): number
	return round(coins * Economy.levelScale(planet))
end

-- the reward a player really gets: coins grow with the newest planet they have open
function Economy.scaled(reward: Reward, unlocked: number): Reward
	return {
		coins = if reward.coins then Economy.scaledCoins(reward.coins, unlocked) else nil,
		gun = reward.gun,
		hero = reward.hero,
		style = reward.style,
	}
end

-- RUNS ------------------------------------------------------------------------------------------------------------

Economy.RUN = {
	WinCoins = 75,
	LoseCoins = 35,
	FullPayTime = 90, -- a lost run pays in full after this many seconds
	PickupSoftCap = 80, -- coins picked up above this count for a quarter
	FirstRunCoins = 120, -- the very first run pays at least this, win or lose
	CountTime = 45, -- a lost run shorter than this is not counted as a run
	ClearCoins = 20, -- the first time a planet is beaten. These three are level 1 coins, no multipliers on top
	BossClearCoins = 100, -- the same on the ten planets with a big boss
	StarCoins = 20, -- the first time a planet is beaten with 3 stars
}

-- coins of one run before multipliers. `pickups` = coins collected on the floor
function Economy.runCoins(level: number, win: boolean, time: number, pickups: number): number
	local r = Economy.RUN
	local base = if win then r.WinCoins else r.LoseCoins * math.clamp(time / r.FullPayTime, 0, 1)
	local kept = math.min(pickups, r.PickupSoftCap) + math.max(pickups - r.PickupSoftCap, 0) * 0.25
	return (base + kept) * Economy.levelScale(level)
end

-- experience of one run, for the account level and the season pass
function Economy.runXp(level: number, win: boolean, time: number, kills: number, stars: number): number
	local base = 30 * math.clamp(time / Economy.RUN.FullPayTime, 0, 1) + math.min(kills, 600) * 0.1
	if win then
		base += 30 + stars * 5
	end
	return math.floor(base * (1 + (level - 1) * 0.036))
end

Economy.MULTIPLIERS = { VIP = 1.25, DOUBLE_COINS = 2, Boost = 2 }

-- ACCOUNT LEVEL ---------------------------------------------------------------------------------------------------

Economy.ACCOUNT_MAX = 100

-- experience from this level to the next
function Economy.accountNeed(level: number): number
	return math.floor(80 + 26 * (level - 1) ^ 1.1)
end

-- level 1 coins for reaching this account level
function Economy.accountCoins(level: number): number
	return if level % 10 == 0 then 150 elseif level % 5 == 0 then 50 else 10
end

-- adds experience: new level, experience left over, levels gained, level 1 coins for them
function Economy.addAccountXp(level: number, xp: number, gain: number): (number, number, number, number)
	local ups, coins = 0, 0
	xp += gain
	while level < Economy.ACCOUNT_MAX and xp >= Economy.accountNeed(level) do
		xp -= Economy.accountNeed(level)
		level += 1
		ups += 1
		coins += Economy.accountCoins(level)
	end
	if level >= Economy.ACCOUNT_MAX then
		xp = 0
	end
	return level, xp, ups, coins
end

Economy.RANKS = {
	{ level = 1, title = "NEWBIE" },
	{ level = 5, title = "STOMPER" },
	{ level = 10, title = "MONSTER MASHER" },
	{ level = 15, title = "SURGE SURFER" },
	{ level = 20, title = "HORDE BREAKER" },
	{ level = 30, title = "BOSS BONKER" },
	{ level = 40, title = "FLOOR FIGHTER" },
	{ level = 50, title = "CHAMPION" },
	{ level = 65, title = "LEGEND" },
	{ level = 80, title = "MONSTER MASTER" },
	{ level = 100, title = "KING OF THE FLOOR" },
}

function Economy.rankTitle(level: number): string
	local title = Economy.RANKS[1].title
	for _, rank in Economy.RANKS do
		if level >= rank.level then
			title = rank.title
		end
	end
	return title
end

-- PERKS AND DUPLICATES --------------------------------------------------------------------------------------------

-- price of the next perk level; `level` is the one owned now, 0 = none
function Economy.perkCost(perk: { cost: number, growth: number }, level: number): number
	return math.floor(perk.cost * perk.growth ^ level / 5) * 5
end

-- instead of a gun or hero the player already has
Economy.DUPLICATE = 1500 -- level 1 coins
function Economy.duplicateCoins(unlocked: number): number
	return Economy.scaledCoins(Economy.DUPLICATE, unlocked)
end

-- MONSTER INDEX ---------------------------------------------------------------------------------------------------

-- by tier of the monster: a run has hundreds of regular ones, two or three elites and at most one boss
Economy.INDEX = {
	regular = { { kills = 10, coins = 10 }, { kills = 50, coins = 20 }, { kills = 250, coins = 60 } },
	elite = { { kills = 3, coins = 10 }, { kills = 15, coins = 20 }, { kills = 60, coins = 60 } },
	boss = { { kills = 1, coins = 10 }, { kills = 5, coins = 20 }, { kills = 20, coins = 60 } },
} :: { [string]: { { kills: number, coins: number } } }

-- DAILY REWARDS ---------------------------------------------------------------------------------------------------

Economy.DAILY = {
	{ coins = 80 },
	{ coins = 120 },
	{ coins = 150 },
	{ coins = 200 },
	{ coins = 300 },
	{ coins = 500 },
	{ coins = 1800 },
} :: { Reward }

-- days that give a gun instead of the coins above. Trails and kill effects come on top of them: `prize` in shared/Extras
Economy.DAILY_GUNS = { [2] = "GunBuzz" } :: { [number]: string }

Economy.VIP_DAILY_COINS = 100 -- level 1 coins, like every reward

-- the day after claiming today, or nil when today is already claimed. `streak` counts the days played:
-- a missed day costs nothing, the next reward waits
function Economy.nextStreak(streak: number, last: number, today: number): number?
	if last >= today then
		return nil
	end
	return streak + 1
end

-- the day that waits tomorrow. Today's reward counts as taken: who forgets it gets it with the next visit
function Economy.tomorrow(streak: number, last: number, today: number): number
	return (Economy.nextStreak(streak, last, today) or streak) + 1
end

-- which of the 7 rewards of a week belongs to a day
function Economy.dailyIndex(streak: number): number
	return (streak - 1) % #Economy.DAILY + 1
end

-- what a day pays: coins, a gun (DAILY_GUNS) or coins and a style that is never for sale (Extras.prizes).
-- `guns` = the ones they have: instead of one of those it shows and pays coins
function Economy.dailyReward(streak: number, guns: { [string]: number }?): Reward
	local gun = Economy.DAILY_GUNS[streak]
	if gun then
		return if guns and guns[gun] then { coins = Economy.DUPLICATE } else { gun = gun }
	end
	local reward = table.clone(Economy.DAILY[Economy.dailyIndex(streak)])
	local prize = Extras.prizes[streak]
	reward.style = if prize then prize.id else nil
	return reward
end

-- PLAYTIME GIFTS, reset every day ---------------------------------------------------------------------------------

Economy.GIFTS = {
	{ minutes = 2, reward = { coins = 60 } },
	{ minutes = 5, reward = { coins = 80 } },
	{ minutes = 10, reward = { coins = 150 } },
	{ minutes = 15, reward = { coins = 180 } },
	{ minutes = 25, reward = { coins = 350 } },
	{ minutes = 40, reward = { coins = 400 } },
} :: { { minutes: number, reward: Reward } }

-- QUESTS, three a day ---------------------------------------------------------------------------------------------

Economy.QUEST_COUNT = 3
Economy.QUEST_PASS_XP = 75
-- `from` = the lowest unlocked planet it is offered at
Economy.QUESTS = {
	{ id = "kills1", event = "kills", text = "DEFEAT 250 MONSTERS", goal = 250, coins = 120 },
	{ id = "kills2", event = "kills", text = "DEFEAT 800 MONSTERS", goal = 800, coins = 260 },
	{ id = "runs1", event = "runs", text = "PLAY 2 RUNS", goal = 2, coins = 100 },
	{ id = "runs2", event = "runs", text = "PLAY 5 RUNS", goal = 5, coins = 240 },
	{ id = "wins1", event = "wins", text = "WIN A RUN", goal = 1, coins = 120 },
	{ id = "wins2", event = "wins", text = "WIN 3 RUNS", goal = 3, coins = 260 },
	{ id = "elites", event = "elites", text = "DEFEAT 4 ELITES", goal = 4, coins = 160 },
	{ id = "bosses", event = "bosses", text = "DEFEAT A BOSS", goal = 1, coins = 220, from = 2 },
	{ id = "stars", event = "stars", text = "EARN 5 STARS", goal = 5, coins = 220 },
	{ id = "time", event = "seconds", text = "SURVIVE 8 MINUTES", goal = 480, coins = 140 },
	{ id = "upgrades", event = "upgrades", text = "BUY 2 UPGRADES", goal = 2, coins = 120 },
} :: { Quest }

-- SEASON PASS -----------------------------------------------------------------------------------------------------

Economy.PASS_SEASON = 1 -- one higher starts a new season and empties everyone's pass
Economy.PASS_XP = 500 -- per tier
Economy.PASS_TIERS = 30

Economy.PASS_FREE = {} :: { Reward }
Economy.PASS_PREMIUM = {} :: { Reward }
for i = 1, Economy.PASS_TIERS do
	Economy.PASS_FREE[i] = { coins = if i % 5 == 0 then 150 + i * 10 else 60 + i * 10 }
	Economy.PASS_PREMIUM[i] = { coins = if i % 5 == 0 then 600 elseif i % 2 == 0 then 150 + i * 10 else 200 + i * 20 }
end
Economy.PASS_PREMIUM[1] = { coins = 800 }
Economy.PASS_PREMIUM[15] = { hero = "HeroShade" }
Economy.PASS_PREMIUM[30] = { hero = "HeroFang", coins = 1200 }
Economy.PASS_FREE[30] = { gun = "GunZapcoil" }

function Economy.passTier(xp: number): number
	return math.min(xp // Economy.PASS_XP, Economy.PASS_TIERS)
end

-- CODES (`ends` = os.time() after which it stops working) ---------------------------------------------------------

Economy.CODES = {
	MONSTERS = { reward = { coins = 400 } },
	FLOORISLAVA = { reward = { coins = 250 } },
	GLOOP = { reward = { coins = 500 } },
} :: { [string]: Code }

-- ROBUX. Id 0 = not created yet: free in Studio, closed in the real game --------------------------------------------

Economy.PASSES = {
	VIP = { id = 2132927869, price = 299, title = "VIP", blurb = "+25% COINS, DAILY COINS, VIP TAG", order = 1 },
	DOUBLE_COINS = { id = 2133345198, price = 249, title = "2X COINS", blurb = "DOUBLE COINS FROM EVERY RUN", order = 2 },
	FOURTH_CARD = { id = 2133476884, price = 199, title = "4TH CARD", blurb = "CHOOSE FROM 4 CARDS", order = 3 },
	EXTRA_REVIVE = { id = 2133051590, price = 149, title = "EXTRA REVIVE", blurb = "ONE MORE REVIVE EVERY RUN", order = 4 },
	HERO_NOVA = { id = 2133293294, price = 399, title = "NOVA", blurb = "+18% DAMAGE AND A SUPERNOVA", order = 5 },
	GUN_STAR = { id = 2133097551, price = 130, title = "STAR CANNON", blurb = "SHOOTING STARS THAT BURST", order = 6 },
	PREMIUM_PASS = { id = 2133373190, price = 299, title = "PREMIUM PASS", blurb = "30 MORE REWARDS EVERY SEASON", order = 7 },
	-- a shortcut past the coins, sold at the weapons stall only
	GUN_SCATTER = { id = 2132883791, price = 5, title = "SCATTER", blurb = "YOURS FOREVER", order = 8 },
	GUN_BUZZ = { id = 2133435294, price = 15, title = "BUZZ", blurb = "YOURS FOREVER", order = 9 },
	GUN_RANGER = { id = 2132993440, price = 30, title = "RANGER", blurb = "YOURS FOREVER", order = 10 },
	GUN_FROSTRAY = { id = 2132869720, price = 50, title = "FROST RAY", blurb = "YOURS FOREVER", order = 11 },
	GUN_BOOMTUBE = { id = 2132913940, price = 75, title = "BOOMTUBE", blurb = "YOURS FOREVER", order = 12 },
	GUN_ZAPCOIL = { id = 2133101262, price = 100, title = "ZAPCOIL", blurb = "YOURS FOREVER", order = 13 },
	-- heroes sold for Robux only, at the heroes stall
	HERO_SHADE = { id = 2132857814, price = 30, title = "SHADE", blurb = "+12% CRITICAL HITS", order = 14 },
	HERO_DISCO = { id = 2133419187, price = 30, title = "DJ DISCO", blurb = "+12% MOVE SPEED", order = 15 },
	HERO_FANG = { id = 2132846230, price = 199, title = "FANG", blurb = "+35% MAX HEALTH", order = 16 },
} :: { [string]: Pass }

-- the pass that sells each gun for Robux
Economy.GUN_PASSES = {
	GunScatter = "GUN_SCATTER",
	GunBuzz = "GUN_BUZZ",
	GunRanger = "GUN_RANGER",
	GunFrostray = "GUN_FROSTRAY",
	GunBoomtube = "GUN_BOOMTUBE",
	GunZapcoil = "GUN_ZAPCOIL",
	GunStarcannon = "GUN_STAR",
} :: { [string]: string }

-- the pass that sells each Robux hero
Economy.HERO_PASSES = {
	HeroShade = "HERO_SHADE",
	HeroDisco = "HERO_DISCO",
	HeroFang = "HERO_FANG",
	HeroNova = "HERO_NOVA",
} :: { [string]: string }

Economy.PASS_ITEMS = {} :: { [string]: Reward }
for hero, pass in Economy.HERO_PASSES do
	Economy.PASS_ITEMS[pass] = { hero = hero }
end
for gun, pass in Economy.GUN_PASSES do
	Economy.PASS_ITEMS[pass] = { gun = gun }
end

Economy.PRODUCTS = {
	COINS_1 = { id = 3752093451, price = 49, title = "COIN BAG", blurb = "A QUICK BOOST", order = 1, reward = { coins = 1200 } },
	COINS_2 = { id = 3752094219, price = 129, title = "COIN CHEST", blurb = "GOOD VALUE", order = 2, reward = { coins = 4000 }, ribbon = "GOOD VALUE" },
	COINS_3 = { id = 3752094238, price = 299, title = "COIN VAULT", blurb = "BEST VALUE", order = 3, reward = { coins = 12000 }, ribbon = "BEST VALUE" },
	STARTER_PACK = {
		id = 3752094282,
		price = 49,
		title = "STARTER PACK",
		blurb = "SCATTER GUN AND COINS",
		order = 8,
		reward = { gun = "GunScatter", coins = 3000 },
		ribbon = "ONE TIME",
	},
	REVIVE = { id = 3752094302, price = 15, title = "REVIVE", blurb = "BACK IN THE FIGHT, FULL HEALTH", order = 9 },
	SERVER_BOOST = { id = 3752094322, price = 59, title = "SERVER BOOST", blurb = "2X COINS FOR EVERYONE, 15 MINUTES", order = 10 },
} :: { [string]: Product }

-- every gun at its highest level, the gun itself included. Always dearer than the pass that sells the gun at level 1
Economy.GUN_MAX = {} :: { [string]: string }
for i, offer in
	{
		{ gun = "GunPopper", key = "MAX_POPPER", id = 3752098478, price = 10, title = "POPPER MAX" },
		{ gun = "GunScatter", key = "MAX_SCATTER", id = 3752098506, price = 20, title = "SCATTER MAX" },
		{ gun = "GunBuzz", key = "MAX_BUZZ", id = 3752098533, price = 35, title = "BUZZ MAX" },
		{ gun = "GunRanger", key = "MAX_RANGER", id = 3752098561, price = 60, title = "RANGER MAX" },
		{ gun = "GunFrostray", key = "MAX_FROSTRAY", id = 3752098587, price = 90, title = "FROST RAY MAX" },
		{ gun = "GunBoomtube", key = "MAX_BOOMTUBE", id = 3752098614, price = 120, title = "BOOMTUBE MAX" },
		{ gun = "GunZapcoil", key = "MAX_ZAPCOIL", id = 3752098635, price = 160, title = "ZAPCOIL MAX" },
		{ gun = "GunStarcannon", key = "MAX_STAR", id = 3752098667, price = 200, title = "STAR CANNON MAX" },
	}
do
	Economy.GUN_MAX[offer.gun] = offer.key
	Economy.PRODUCTS[offer.key] =
		{ id = offer.id, price = offer.price, title = offer.title, blurb = "THE GUN AT MAX LEVEL", order = 20 + i, maxGun = offer.gun }
end
-- a second receipt for a gun that is at max already: level 1 coins for each Robux, as good as the COIN VAULT
Economy.COINS_PER_ROBUX = 40

Economy.BOOST_SECONDS = 15 * 60
Economy.UNUSED_REVIVE_COINS = 300 -- when the run is over before a bought revive arrives, level 1 coins

-- only for saves from before there was one currency: what each gem becomes when such a save is loaded
Economy.COINS_PER_OLD_GEM = 15

return Economy
