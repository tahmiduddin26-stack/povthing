--!strict
-- Owns every player's save: loading with a session lock, autosave, saving on leave and shutdown, and sending it to the client.
-- A save that could not be loaded is never written back. Without data store access (Studio) players get a save that lives in memory.
--
-- Stored under the user id: { data = Profile, lock = { id, at }? }. Only the session that holds the lock may write.

local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Skills = require(ReplicatedStorage.Shared.Skills)
local Worlds = require(ReplicatedStorage.Shared.Worlds)
local Trial = require(script.Parent.Trial)

export type QuestState = { id: string, text: string, goal: number, have: number, reward: Economy.Reward, claimed: boolean }
export type Profile = {
	coins: number,
	account: { level: number, xp: number },
	gun: string,
	guns: { [string]: number },
	hero: string,
	heroes: { [string]: boolean },
	perks: { [string]: number },
	gadget: string,
	gadgets: { [string]: boolean }, -- bought early, the others come with their planet
	styles: { [string]: boolean }, -- trails and kill effects, see shared/Extras
	trail: string, -- worn, "" = none
	burst: string,
	boosts: { [string]: number },
	levels: { [string]: number },
	saves: { [string]: Save }, -- planet -> where to go on
	unlocked: number,
	fuel: number, -- seconds of runs saved up for the next planet, see shared/Planets
	index: { [string]: number },
	indexClaimed: { [string]: number },
	stats: { kills: number, runs: number, wins: number, best: number, bosses: number },
	week: { id: number, kills: number },
	daily: { streak: number, last: number },
	tomorrow: number, -- day the COME BACK TOMORROW page was last shown
	vipDay: number,
	gifts: { day: number, claimed: { boolean }, played: number },
	quests: { day: number, list: { QuestState } },
	pass: { season: number, xp: number, free: { boolean }, premium: { boolean }, owned: boolean },
	codes: { [string]: boolean },
	passes: { [string]: boolean },
	receipts: { string },
	starterPack: boolean,
	-- invites (server/InviteService): who brought them (0 = nobody), seconds played since, already counted for that player;
	-- count = friends they brought themself, claimed = the hero for it
	friends: { by: number, time: number, done: boolean, count: number, claimed: boolean },
	dryChests: number, -- boss chests since the last jackpot
	settings: { [string]: any }, -- music and sfx: 0 to 1 (old saves: true or false), screen a word, the others on or off
	tutorial: number,
	funnel: { [string]: boolean },
}
-- a planet that was left halfway: the sector to go on with, and what the hero had by then
export type Save = { sector: number, level: number, xp: number, cards: { [string]: number } }
type Session = { id: string, profile: Profile, blocked: string?, nextSave: number, closing: boolean, real: Profile? }
type Listener = (Player, Profile) -> ()

local LOCK_EXPIRES = 300 -- a lock this old belongs to a server that died
local LOCK_WAIT = 45 -- seconds to wait for another server to let go before taking over
local SHUTDOWN_WAIT = 26

local DataService = {}

local store: DataStore? = nil
local sessions: { [Player]: Session } = {}
local dirty: { [Player]: boolean } = {}
local loadedListeners: { Listener } = {}
local changedListeners: { Listener } = {}
local working = 0 -- store calls that must finish before the server closes

-- always full lists of true and false: a list with gaps would not survive the data store or a remote
local function flags(count: number): { boolean }
	return table.create(count, false)
end

local function newProfile(): Profile
	return {
		coins = 0,
		account = { level = 1, xp = 0 },
		gun = "GunPopper",
		guns = { GunPopper = 1 },
		hero = "HeroRookie",
		heroes = { HeroRookie = true },
		perks = {},
		gadget = Skills.FIRST,
		gadgets = {},
		styles = {},
		trail = "",
		burst = "",
		boosts = {},
		levels = {},
		saves = {},
		unlocked = 1,
		fuel = 0,
		index = {},
		indexClaimed = {},
		stats = { kills = 0, runs = 0, wins = 0, best = 0, bosses = 0 },
		week = { id = 0, kills = 0 },
		daily = { streak = 0, last = 0 },
		tomorrow = 0,
		vipDay = 0,
		gifts = { day = 0, claimed = flags(#Economy.GIFTS), played = 0 },
		quests = { day = 0, list = {} },
		pass = {
			season = Economy.PASS_SEASON,
			xp = 0,
			free = flags(Economy.PASS_TIERS),
			premium = flags(Economy.PASS_TIERS),
			owned = false,
		},
		codes = {},
		passes = {},
		receipts = {},
		starterPack = false,
		friends = { by = 0, time = 0, done = false, count = 0, claimed = false },
		dryChests = 0,
		settings = { music = 1, sfx = 1, shake = true, flash = true, screen = "" }, -- flash = false: LESS FLASHING. screen: "portrait", "landscape", "" = not asked yet
		tutorial = 0,
		funnel = {},
	}
end

-- music and sounds were on or off once, now they are 0 to 1
local function volumes(data: any)
	local settings = type(data) == "table" and data.settings
	for _, key in { "music", "sfx" } do
		if type(settings) == "table" and type(settings[key]) == "boolean" then
			settings[key] = if settings[key] then 1 else 0
		end
	end
	return data
end

-- fills in whatever an older save does not have yet
local function reconcile(data: any, default: any): any
	for key, value in default do
		if typeof(data[key]) ~= typeof(value) then
			data[key] = value
		elseif typeof(value) == "table" then
			reconcile(data[key], value)
		end
	end
	return data
end

-- A save from the time of two currencies: its gems become coins. The gem fields are removed in the same step, so the
-- save that is written holds either the old gems or the new coins, never both: it can not count twice, and a session
-- that fails to save leaves the old data to be converted again.
local function convertGems(data: any)
	local function worth(gems: any): number
		local real = type(gems) == "number" and gems > 0 and gems < math.huge
		return if real then math.floor(gems * Economy.COINS_PER_OLD_GEM) else 0
	end
	local function convert(holder: any)
		if type(holder) == "table" and holder.gems ~= nil then
			holder.coins = (if type(holder.coins) == "number" then holder.coins else 0) + worth(holder.gems)
			holder.gems = nil
		end
	end
	convert(data) -- the wallet
	if type(data.quests) == "table" and type(data.quests.list) == "table" then
		for _, quest in data.quests.list do
			convert(type(quest) == "table" and quest.reward) -- rewards are stored with the quest
		end
	end
end

-- a save from the time of 30 levels must not point past the last planet
local function clampPlanets(profile: Profile)
	profile.unlocked = math.clamp(math.floor(profile.unlocked), 1, Worlds.COUNT)
	for key in table.clone(profile.levels) do
		local index = tonumber(key)
		if not index or index < 1 or index > Worlds.COUNT then
			profile.levels[key] = nil
		end
	end
end

-- only gadgets that exist, and only one that is theirs in the hand
local function checkGadgets(profile: Profile)
	for id, bought in table.clone(profile.gadgets) do
		if not Skills.byId[id] or bought ~= true then
			profile.gadgets[id] = nil
		end
	end
	if not Skills.owns(profile, profile.gadget) then
		profile.gadget = Skills.FIRST
	end
end

-- only styles that exist and are worn in the right place, only whole numbers of boosts that exist
local function checkExtras(profile: Profile)
	for id, bought in table.clone(profile.styles) do
		if not Extras.styleById[id] or bought ~= true then
			profile.styles[id] = nil
		end
	end
	for _, kind in { "trail", "burst" } :: { "trail" | "burst" } do
		local id = profile[kind]
		if not profile.styles[id] or Extras.styleById[id].kind ~= kind then
			profile[kind] = ""
		end
	end
	for id, count in table.clone(profile.boosts) do
		local boost = Extras.boostById[id]
		local whole = typeof(count) == "number" and count == count
		profile.boosts[id] = if boost and whole then math.clamp(math.floor(count), 0, boost.max) else nil
	end
end

local function noStudioAccess(message: any): boolean
	local text = string.lower(tostring(message))
	return string.find(text, "studioaccesstoapisnotallowed", 1, true) ~= nil or string.find(text, "studio access to api", 1, true) ~= nil
end

function DataService.toast(player: Player, text: string, kind: string)
	Remotes.event("Toast"):FireClient(player, text, kind)
end

-- LOADING ---------------------------------------------------------------------------------------------------------

-- the saved data (nil for a new player) and why it may not be saved later, if so
local function claim(player: Player, id: string): (any, string?)
	if Trial.is(player) then
		return nil, "trial" -- the real save stays closed
	end
	if not store then
		return nil, if RunService:IsStudio() then "studio" else "failed"
	end
	local saves = store :: DataStore
	local key = tostring(player.UserId)
	local started = os.clock()
	local failures = 0
	while player.Parent do
		local locked = false
		local force = os.clock() - started > LOCK_WAIT
		local ok, result = pcall(function()
			return saves:UpdateAsync(key, function(old: any)
				old = old or {}
				local lock = old.lock
				locked = lock ~= nil and lock.id ~= id and os.time() - lock.at < LOCK_EXPIRES and not force
				if locked then
					return nil
				end
				return { data = old.data, lock = { id = id, at = os.time() } }, { player.UserId }
			end)
		end)
		if ok and not locked and result then
			return (result :: any).data, nil
		elseif ok and locked then
			task.wait(3)
		else
			warn(`[Data] loading {player.Name} failed: {result}`)
			failures += 1
			if noStudioAccess(result) then
				return nil, "studio"
			elseif failures >= 5 then
				return nil, "failed"
			end
			task.wait(failures)
		end
	end
	return nil, "left"
end

-- SAVING ----------------------------------------------------------------------------------------------------------

-- writes the save. Returns false when it did not reach the store
local function write(player: Player, session: Session, release: boolean): boolean
	if not store or session.blocked then
		return false
	end
	local saves = store :: DataStore
	working += 1
	local saved = false
	for attempt = 1, if release then 5 else 3 do
		local lost = false
		local ok, message = pcall(function()
			saves:UpdateAsync(tostring(player.UserId), function(old: any)
				lost = not old or not old.lock or old.lock.id ~= session.id
				if lost then
					return nil
				end
				return { data = session.real or session.profile, lock = if release then nil else { id = session.id, at = os.time() } }, { player.UserId }
			end)
		end)
		if ok and lost then
			-- another server took over, or a release from an earlier attempt did arrive after all
			session.blocked = "lost"
			if player.Parent then
				player:Kick("YOUR SAVE WAS OPENED ON ANOTHER SERVER. PLEASE JOIN AGAIN.")
			end
			break
		elseif ok then
			saved = true
			break
		end
		warn(`[Data] saving {player.Name} attempt {attempt}: {message}`)
		task.wait(attempt)
	end
	working -= 1
	return saved
end

-- can this session reach the store? (false after a failed load and in Studio without access)
function DataService.canSave(player: Player): boolean
	local session = sessions[player]
	return session ~= nil and store ~= nil and session.blocked == nil and session.real == nil
end

-- saves now and waits for it
function DataService.save(player: Player): boolean
	local session = sessions[player]
	if not session or session.closing then
		return false
	end
	session.nextSave = os.clock() + math.random(60, 120)
	return write(player, session, false)
end

local function close(player: Player)
	local session = sessions[player]
	if not session or session.closing then
		return
	end
	session.closing = true
	write(player, session, true)
	sessions[player] = nil
	dirty[player] = nil
end

-- PROFILES --------------------------------------------------------------------------------------------------------

function DataService.get(player: Player): Profile?
	local session = sessions[player]
	return if session then session.profile else nil
end

-- PLAY AS NEW in Studio, where nobody can go to another server: an empty save in the hand, the real one is put aside.
-- Whatever is written meanwhile is the real one, untouched. false = back to it
function DataService.pretend(player: Player, fresh: boolean)
	local session = sessions[player]
	if not session or not RunService:IsStudio() then
		return
	end
	local real = session.real or session.profile
	if fresh then
		session.real, session.profile = real, newProfile()
		session.profile.settings.screen = real.settings.screen -- they have chosen, and Studio is no phone
	else
		session.real, session.profile = nil, real
	end
	DataService.changed(player)
end

-- call after every change. The client gets one message per frame at most
function DataService.changed(player: Player)
	if sessions[player] then
		dirty[player] = true
	end
end

-- runs once per player when the save is there, also for players who are already in
function DataService.onLoaded(fn: Listener)
	table.insert(loadedListeners, fn)
	for player, session in sessions do
		task.spawn(fn, player, session.profile)
	end
end

-- runs together with every Profile message
function DataService.onChanged(fn: Listener)
	table.insert(changedListeners, fn)
end

local function send(player: Player, profile: Profile)
	for _, fn in changedListeners do
		task.spawn(fn, player, profile)
	end
	local copy = table.clone(profile) :: any
	copy.receipts = nil
	copy.funnel = nil
	Remotes.event("Profile"):FireClient(player, copy)
end

local function open(player: Player)
	local id = HttpService:GenerateGUID(false)
	working += 1
	local data, blocked = claim(player, id)
	working -= 1
	if blocked == "left" then
		return
	end
	local saved: any = if typeof(data) == "table" then data else {}
	convertGems(saved)
	local profile = reconcile(volumes(saved), newProfile()) :: Profile
	clampPlanets(profile)
	checkGadgets(profile)
	checkExtras(profile)
	local session: Session = { id = id, profile = profile, blocked = blocked, nextSave = os.clock() + math.random(60, 120), closing = false }
	if not player.Parent then
		write(player, session, true) -- left while loading: only gives the lock back
		return
	end
	sessions[player] = session
	for _, fn in loadedListeners do
		task.spawn(fn, player, profile)
	end
	DataService.changed(player)
	if blocked and blocked ~= "trial" then
		task.wait(4)
		if player.Parent then
			DataService.toast(player, if blocked == "studio" then "SAVING IS OFF IN STUDIO" else "YOUR SAVE DID NOT LOAD. PLEASE JOIN AGAIN!", "bad")
		end
	end
end

function DataService.init()
	local ok, result = pcall(function()
		return DataStoreService:GetDataStore(GameConfig.DataStoreName)
	end)
	if RunService:IsStudio() and ServerStorage:GetAttribute("NoSave") == true then
		warn("[Data] NoSave is on: everybody is a new player and nothing is saved") -- for tests, so they never touch a real save
	elseif ok then
		store = result
	else
		warn(`[Data] no data store, saves live in memory: {result}`)
	end

	Players.PlayerAdded:Connect(open)
	for _, player in Players:GetPlayers() do
		task.spawn(open, player)
	end
	-- deferred, so a run that ends because the player left can still pay out first
	Players.PlayerRemoving:Connect(function(player)
		task.defer(close, player)
	end)
	game:BindToClose(function()
		task.wait() -- lets those payouts happen here too
		for player in table.clone(sessions) do
			task.spawn(close, player)
		end
		local started = os.clock()
		while (working > 0 or next(sessions)) and os.clock() - started < SHUTDOWN_WAIT do
			task.wait(0.1)
		end
	end)

	RunService.Heartbeat:Connect(function()
		for player in dirty do
			dirty[player] = nil
			local session = sessions[player]
			if session and player.Parent then
				send(player, session.profile)
			end
		end
	end)
	task.spawn(function()
		while true do
			task.wait(1)
			for player, session in table.clone(sessions) do
				if os.clock() >= session.nextSave then
					task.spawn(DataService.save, player)
				end
			end
		end
	end)
end

return DataService
