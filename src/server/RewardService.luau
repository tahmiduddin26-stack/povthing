--!strict
-- Reasons to come back: daily reward, playtime gifts, daily quests, season pass, monster index and codes.
-- Days change at midnight UTC, also for players who are in the game at that moment.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local DataService = require(script.Parent.DataService)
local HubActions = require(script.Parent.HubActions)
local MonetizationService = require(script.Parent.MonetizationService)
local Progress = require(script.Parent.Progress)

type Profile = DataService.Profile

local RewardService = {}

local rng = Random.new()
local CLOCK_SLACK = 3 -- seconds: the client's clock runs a little ahead of the one here

-- grows the reward to the player's progress, pays it and answers the client
local function pay(player: Player, profile: Profile, reward: Economy.Reward, why: string): (boolean, string, Economy.Reward)
	local got = Progress.grant(player, Economy.scaled(reward, profile.unlocked), why)
	return true, Progress.describe(got), got
end

-- NEW DAY ---------------------------------------------------------------------------------------------------------

local function newQuests(profile: Profile): { DataService.QuestState }
	local pool = {}
	for _, quest in Economy.QUESTS do
		if profile.unlocked >= (quest.from or 1) then
			table.insert(pool, quest)
		end
	end
	local list, events = {}, {}
	while #list < Economy.QUEST_COUNT and #pool > 0 do
		local quest = table.remove(pool, rng:NextInteger(1, #pool)) :: Economy.Quest
		-- never two quests that count the same thing
		if not events[quest.event] then
			events[quest.event] = true
			local reward = Economy.scaled({ coins = quest.coins }, profile.unlocked)
			table.insert(list, { id = quest.id, text = quest.text, goal = quest.goal, have = 0, reward = reward, claimed = false })
		end
	end
	return list
end

local function payQuest(player: Player, profile: Profile, quest: DataService.QuestState): Economy.Reward
	quest.claimed = true
	profile.pass.xp += Economy.QUEST_PASS_XP
	return Progress.grant(player, quest.reward, `Quest:{quest.id}`)
end

local function vipCoins(player: Player, profile: Profile, today: number)
	if profile.vipDay < today and MonetizationService.has(player, "VIP") then
		profile.vipDay = today
		local got = Progress.grant(player, Economy.scaled({ coins = Economy.VIP_DAILY_COINS }, profile.unlocked), "Vip")
		DataService.toast(player, `VIP: {Progress.describe(got)}`, "good")
	end
end

local function payDaily(player: Player, profile: Profile, streak: number, day: number): (boolean, string, Economy.Reward)
	profile.daily = { streak = streak, last = day }
	return pay(player, profile, Economy.dailyReward(streak, profile.guns), "Daily")
end

-- the reward of the last day they played, when they left without taking it. Every day played counts
local function payForgotten(player: Player, profile: Profile, day: number)
	local streak = if day > 0 then Economy.nextStreak(profile.daily.streak, profile.daily.last, day) else nil
	if streak then
		local _, words = payDaily(player, profile, streak, day)
		DataService.toast(player, `DAY {streak} REWARD: {words}`, "good")
	end
end

-- brings gifts, quests, pass and VIP coins up to today. Cheap when nothing changed
function RewardService.refresh(player: Player)
	local profile = DataService.get(player)
	if not profile then
		return
	end
	local today = Economy.day(os.time())
	if profile.gifts.day ~= today then
		payForgotten(player, profile, profile.gifts.day)
		profile.gifts = { day = today, claimed = table.create(#Economy.GIFTS, false), played = 0 }
		DataService.changed(player)
	end
	if profile.quests.day ~= today then
		for _, quest in profile.quests.list do
			if quest.have >= quest.goal and not quest.claimed then
				payQuest(player, profile, quest) -- finished yesterday, never lost
			end
		end
		profile.quests = { day = today, list = newQuests(profile) }
		DataService.changed(player)
	end
	local pass = profile.pass
	if pass.season ~= Economy.PASS_SEASON then
		pass.season = Economy.PASS_SEASON
		pass.xp = 0
		pass.free = table.create(Economy.PASS_TIERS, false)
		pass.premium = table.create(Economy.PASS_TIERS, false)
		DataService.changed(player)
	end
	vipCoins(player, profile, today)
end

-- counts playtime and tells the client when a gift is ready
local function addPlaytime(player: Player, profile: Profile, seconds: number)
	local gifts = profile.gifts
	local before = gifts.played
	gifts.played += seconds
	for i, gift in Economy.GIFTS do
		local ready = gift.minutes * 60
		if before < ready and gifts.played >= ready then
			Remotes.event("HubEvent"):FireClient(player, "GiftReady", { i = i })
			DataService.changed(player)
		end
	end
end

local function onEvent(player: Player, profile: Profile, event: string, amount: number)
	for _, quest in profile.quests.list do
		local info: Economy.Quest? = nil
		for _, entry in Economy.QUESTS do
			if entry.id == quest.id then
				info = entry
			end
		end
		if info and info.event == event and quest.have < quest.goal then
			quest.have = math.min(quest.have + amount, quest.goal)
			if quest.have >= quest.goal then
				DataService.toast(player, `QUEST DONE: {quest.text}`, "good")
			end
			DataService.changed(player)
		end
	end
end

-- CLAIMING --------------------------------------------------------------------------------------------------------

local function claimDaily(player: Player): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	local today = Economy.day(os.time())
	local streak = Economy.nextStreak(profile.daily.streak, profile.daily.last, today)
	if not streak then
		return false, "COME BACK TOMORROW"
	end
	return payDaily(player, profile, streak, today)
end

local function claimGift(player: Player, data: any): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	local i = HubActions.int(data.i, 1, #Economy.GIFTS)
	if not i then
		return false, "NOT POSSIBLE"
	elseif profile.gifts.claimed[i] then
		return false, "ALREADY CLAIMED"
	elseif profile.gifts.played + CLOCK_SLACK < Economy.GIFTS[i].minutes * 60 then
		return false, "KEEP PLAYING"
	end
	profile.gifts.claimed[i] = true
	return pay(player, profile, Economy.GIFTS[i].reward, `Gift:{i}`)
end

local function claimQuest(player: Player, data: any): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	local i = HubActions.int(data.i, 1, #profile.quests.list)
	local quest = i and profile.quests.list[i]
	if not quest then
		return false, "NOT POSSIBLE"
	elseif quest.claimed then
		return false, "ALREADY CLAIMED"
	elseif quest.have < quest.goal then
		return false, "NOT DONE YET"
	end
	local got = payQuest(player, profile, quest)
	return true, Progress.describe(got), got
end

local function payPass(player: Player, profile: Profile, i: number, premium: boolean): (boolean, string, Economy.Reward)
	local claimed = if premium then profile.pass.premium else profile.pass.free
	claimed[i] = true
	local reward = if premium then Economy.PASS_PREMIUM[i] else Economy.PASS_FREE[i]
	return pay(player, profile, reward, `Pass:{if premium then "Premium" else "Free"}{i}`)
end

local function claimPass(player: Player, data: any): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	local pass = profile.pass
	local i = HubActions.int(data.i, 1, Economy.PASS_TIERS)
	local premium = data.premium == true
	if not i then
		return false, "NOT POSSIBLE"
	elseif premium and not pass.owned then
		return false, "PREMIUM PASS NEEDED"
	elseif Economy.passTier(pass.xp) < i then
		return false, "NOT REACHED YET"
	end
	if (if premium then pass.premium else pass.free)[i] then
		return false, "ALREADY CLAIMED"
	end
	return payPass(player, profile, i, premium)
end

-- everything that waits on the pass at once. The answer sums it up
local function claimAllPass(player: Player): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	local pass = profile.pass
	local words: { string } = {}
	local sum = { coins = 0 }
	for i = 1, Economy.passTier(pass.xp) do
		for _, premium in { false, true } do
			if (if premium then pass.premium else pass.free)[i] or premium and not pass.owned then
				continue
			end
			local _, _, got = payPass(player, profile, i, premium)
			sum.coins += got.coins or 0
			if got.gun or got.hero then
				table.insert(words, Progress.describe({ gun = got.gun, hero = got.hero }))
			end
		end
	end
	local money = Progress.describe(sum)
	if money ~= "" then
		table.insert(words, money)
	end
	if #words == 0 then
		return false, "NOTHING TO CLAIM"
	end
	return true, table.concat(words, ", "), sum
end

local function claimIndex(player: Player, data: any): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	local monster = if typeof(data.monster) == "string" then Monsters.byName[data.monster] else nil
	local kills = monster and profile.index[monster.model]
	if not monster or not kills then
		return false, "NOT MET YET"
	end
	local tier = (profile.indexClaimed[monster.model] or 0) + 1
	local goal = Economy.INDEX[monster.tier][tier]
	if not goal then
		return false, "ALREADY CLAIMED"
	elseif kills < goal.kills then
		return false, `DEFEAT {goal.kills - kills} MORE`
	end
	profile.indexClaimed[monster.model] = tier
	return pay(player, profile, { coins = goal.coins }, `Index:{tier}`)
end

-- every step of every monster that waits, at once
local function claimAllIndex(player: Player): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	local coins = 0
	for model, kills in profile.index do
		local monster = Monsters.byName[model]
		local steps = if monster then Economy.INDEX[monster.tier] else {}
		local tier = (profile.indexClaimed[model] or 0) + 1
		while steps[tier] and kills >= steps[tier].kills do
			coins += steps[tier].coins
			profile.indexClaimed[model] = tier
			tier += 1
		end
	end
	if coins == 0 then
		return false, "NOTHING TO CLAIM"
	end
	return pay(player, profile, { coins = coins }, "Index:All")
end

local function redeemCode(player: Player, data: any): (boolean, string, Economy.Reward?)
	local profile = DataService.get(player) :: Profile
	if typeof(data.code) ~= "string" or #data.code > 40 then
		return false, "UNKNOWN CODE"
	end
	local name = string.upper((string.gsub(data.code, "%s", "")))
	local code = Economy.CODES[name]
	if not code then
		return false, "UNKNOWN CODE"
	elseif profile.codes[name] then
		return false, "ALREADY USED"
	elseif code.ends and os.time() > code.ends then
		return false, "THIS CODE HAS ENDED"
	end
	profile.codes[name] = true
	return pay(player, profile, code.reward, `Code:{name}`)
end

function RewardService.init()
	HubActions.handle("TomorrowSeen", function(player)
		(DataService.get(player) :: Profile).tomorrow = Economy.day(os.time())
		DataService.changed(player)
		return true, ""
	end)
	HubActions.handle("ClaimDaily", claimDaily)
	HubActions.handle("ClaimGift", claimGift)
	HubActions.handle("ClaimQuest", claimQuest)
	HubActions.handle("ClaimPass", claimPass)
	HubActions.handle("ClaimAllPass", claimAllPass)
	HubActions.handle("ClaimIndex", claimIndex)
	HubActions.handle("ClaimAllIndex", claimAllIndex)
	HubActions.handle("RedeemCode", redeemCode)
	DataService.onLoaded(RewardService.refresh)
	MonetizationService.onPass(RewardService.refresh)
	Progress.onTrack(onEvent)

	task.spawn(function()
		while true do
			local seconds = task.wait(1)
			for _, player in Players:GetPlayers() do
				local profile = DataService.get(player)
				if profile then
					RewardService.refresh(player)
					addPlaytime(player, profile, seconds)
				end
			end
		end
	end)
end

return RewardService
