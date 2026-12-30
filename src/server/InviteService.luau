--!strict
-- INVITE FRIENDS: a free hero for bringing new players (GameConfig.Invite). A friend counts when the invite brought them here for the
-- first time ever and they have played long enough, over as many visits as they like. Every friend counts once.
-- The new player remembers who invited them (profile.friends.by) and collects the time. Then their id goes into the inviter's list, a
-- data store of its own: the inviter may be offline or on another server. They read it when they join, now and then, and with the page.

local DataStoreService = game:GetService("DataStoreService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local DataService = require(script.Parent.DataService)
local HubActions = require(script.Parent.HubActions)
local Progress = require(script.Parent.Progress)
local Trial = require(script.Parent.Trial)

type Profile = DataService.Profile
type List = { friends: { [string]: boolean } }

local I = GameConfig.Invite
local STEP = 5 -- seconds between two looks at the clock
local READ_EVERY = 120
local READ_LEAST = 10 -- the page asks for a fresh number, not more often than this
local RETRY = 60 -- after a store that did not answer
local JOIN_DATA_WAIT = 10 -- Roblox may tell a moment late who sent the invite

local InviteService = {}

local store: DataStore? = nil
local memory: { [string]: List } = {} -- instead of the store in Studio, so a test never touches real players
local readAt: { [Player]: number } = {}
local reportAt: { [Player]: number } = {} -- not before

local function count(list: List?): number
	local n = 0
	for _ in if list then list.friends else {} do
		n += 1
	end
	return n
end

-- how many friends the list has now, nil when the store did not answer
local function read(userId: number): number?
	local key = tostring(userId)
	if RunService:IsStudio() then
		return count(memory[key])
	elseif not store then
		return nil
	end
	local ok, list = pcall((store :: any).GetAsync, store, key)
	if not ok then
		warn(`[Invites] reading failed: {list}`)
		return nil
	end
	return count(list)
end

-- writing the same friend twice changes nothing
local function add(inviter: number, friend: number): number?
	local key = tostring(inviter)
	local function with(old: List?): List
		local list = old or { friends = {} }
		list.friends[tostring(friend)] = true
		return list
	end
	if RunService:IsStudio() then
		memory[key] = with(memory[key])
		return count(memory[key])
	elseif not store then
		return nil
	end
	local ok, list = pcall(function()
		return (store :: DataStore):UpdateAsync(key, function(old: any)
			return with(old), { inviter }
		end)
	end)
	if not ok then
		warn(`[Invites] writing failed: {list}`)
		return nil
	end
	return count(list :: any)
end

-- THE ONE WHO INVITES -----------------------------------------------------------------------------------------------

local function show(player: Player, n: number)
	local profile = DataService.get(player)
	if not profile or n <= profile.friends.count then
		return
	end
	profile.friends.count = n
	DataService.changed(player)
	if not profile.friends.claimed then
		DataService.toast(player, if n >= I.Friends then "YOUR FREE HERO IS READY!" else `A FRIEND PLAYED {I.Minutes} MINUTES! {n} / {I.Friends}`, "good")
	end
end

local function look(player: Player)
	local profile = DataService.get(player)
	if not profile or profile.friends.claimed or profile.friends.count >= I.Friends or Trial.is(player) then
		return
	end
	readAt[player] = os.clock()
	local n = read(player.UserId)
	if n then
		show(player, n)
	end
end

local function claim(player: Player): (boolean, string, any?)
	local profile = DataService.get(player) :: Profile
	if profile.friends.claimed then
		return false, "ALREADY YOURS"
	elseif profile.friends.count < I.Friends then
		return false, `{I.Friends - profile.friends.count} MORE FRIENDS TO GO`
	end
	profile.friends.claimed = true
	-- who bought the hero already gets what it costs
	local reward = if profile.heroes[I.Hero] then { coins = Weapons.heroById[I.Hero].coins } else { hero = I.Hero }
	local got = Progress.grant(player, reward, "Invites")
	return true, Progress.describe(got), got
end

-- THE ONE WHO CAME --------------------------------------------------------------------------------------------------

local function welcome(player: Player, profile: Profile)
	readAt[player] = os.clock()
	task.spawn(look, player)
	local new = profile.friends.by == 0 and profile.stats.runs == 0 and profile.tutorial == 0
	-- a save that did not load looks new too
	if not new or Trial.is(player) or not (DataService.canSave(player) or RunService:IsStudio()) then
		return
	end
	local started = os.clock()
	while player.Parent == Players and os.clock() - started < JOIN_DATA_WAIT do
		local by: any = player:GetJoinData().ReferredByPlayerId
		if RunService:IsStudio() then
			by = ServerStorage:GetAttribute("InvitedBy") -- for tests
		end
		if typeof(by) == "number" and by > 0 then
			if by ~= player.UserId then
				profile.friends.by = by
				DataService.changed(player)
			end
			return
		end
		task.wait(1)
	end
end

local function report(player: Player, profile: Profile)
	reportAt[player] = os.clock() + RETRY
	local inviter = profile.friends.by
	local n = add(inviter, player.UserId)
	if not n then
		return
	end
	profile.friends.done = true
	DataService.changed(player)
	local there = Players:GetPlayerByUserId(inviter)
	if there then
		show(there, n)
	end
end

local function step(player: Player, seconds: number)
	local profile = DataService.get(player)
	if not profile or Trial.is(player) then
		return
	end
	local friends = profile.friends
	if friends.by > 0 and not friends.done then
		friends.time += seconds
		if friends.time >= I.Minutes * 60 and os.clock() >= (reportAt[player] or 0) then
			task.spawn(report, player, profile)
		end
	end
	if os.clock() - (readAt[player] or 0) > READ_EVERY then
		task.spawn(look, player)
	end
end

function InviteService.init()
	if not RunService:IsStudio() then
		local ok, result = pcall(function()
			return DataStoreService:GetDataStore(`{GameConfig.DataStoreName}_invites`)
		end)
		if ok then
			store = result
		else
			warn(`[Invites] no data store: {result}`)
		end
	end
	if RunService:IsStudio() then -- for tests: this many friends have played long enough
		ServerStorage:GetAttributeChangedSignal("PretendFriends"):Connect(function()
			for _, player in Players:GetPlayers() do
				for friend = 1, tonumber(ServerStorage:GetAttribute("PretendFriends")) or 0 do
					show(player, add(player.UserId, friend) or 0)
				end
			end
		end)
	end
	HubActions.handle("ClaimInvite", claim)
	HubActions.handle("InviteLook", function(player: Player): (boolean, any)
		if os.clock() - (readAt[player] or 0) > READ_LEAST then
			look(player)
		end
		return true, ""
	end)
	DataService.onLoaded(welcome)
	Players.PlayerRemoving:Connect(function(player)
		readAt[player], reportAt[player] = nil, nil
	end)
	task.spawn(function()
		while true do
			local seconds = task.wait(STEP)
			for _, player in Players:GetPlayers() do
				step(player, seconds)
			end
		end
	end)
end

return InviteService
