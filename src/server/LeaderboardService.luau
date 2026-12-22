--!strict
-- Global top lists (total kills, newest planet, kills this week) and the numbers in Roblox's own player list.
-- The lists wait as JSON in the attributes of ReplicatedStorage.Leaderboards: Kills, Level, Weekly = [{ userId, name, value }].

local DataStoreService = game:GetService("DataStoreService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserService = game:GetService("UserService")

local Economy = require(ReplicatedStorage.Shared.Economy)
local DataService = require(script.Parent.DataService)

export type Entry = { userId: number, name: string, value: number }
type Profile = DataService.Profile
type Board = { store: string, score: (Profile) -> number, weekly: boolean? }

local ROWS = 20
local REFRESH = 120
-- the weekly board keeps week * WEEK + kills, so one store is enough and old weeks fall out by themselves
local WEEK = 1e9

local BOARDS = {
	Kills = {
		store = "FloorKills_v1",
		score = function(profile)
			return profile.stats.kills
		end,
	},
	Level = {
		store = "FloorPlanet_v1",
		score = function(profile)
			return profile.unlocked
		end,
	},
	Weekly = {
		store = "FloorWeekly_v1",
		weekly = true,
		score = function(profile)
			return if profile.week.id == Economy.week(os.time()) then math.min(profile.week.kills, WEEK - 1) else 0
		end,
	},
} :: { [string]: Board }

local LeaderboardService = {}

local stores: { [string]: OrderedDataStore } = {}
local cache: { [string]: { Entry } } = {}
local global: { [string]: boolean } = {} -- boards that were read from the store at least once
local names: { [number]: string } = {}
local sent: { [Player]: { [string]: number } } = {} -- last score written per board

-- WRITING ---------------------------------------------------------------------------------------------------------

local function submit(player: Player)
	local profile = DataService.get(player)
	if not profile or not DataService.canSave(player) then
		return -- a save that did not load would show wrong numbers
	end
	local last = sent[player] or {}
	sent[player] = last
	for name, board in BOARDS do
		local store = stores[name]
		local score = math.floor(board.score(profile))
		if board.weekly then
			score += Economy.week(os.time()) * WEEK
		end
		if store and last[name] ~= score then
			last[name] = score
			task.spawn(function()
				local ok, message = pcall(store.SetAsync, store, tostring(player.UserId), score)
				if not ok then
					last[name] = nil
					warn(`[Boards] {name}: {message}`)
				end
			end)
		end
	end
end

-- READING ---------------------------------------------------------------------------------------------------------

local function findNames(entries: { Entry })
	local missing = {}
	for _, entry in entries do
		if not names[entry.userId] and entry.userId > 0 then
			table.insert(missing, entry.userId)
		end
	end
	if #missing > 0 then
		local ok, infos = pcall(UserService.GetUserInfosByUserIdsAsync, UserService, missing)
		if ok then
			for _, info in infos :: { any } do
				names[info.Id] = info.DisplayName
			end
		end
	end
	for _, entry in entries do
		entry.name = names[entry.userId] or "PLAYER"
	end
end

local function read(name: string): { Entry }?
	local store = stores[name]
	if not store then
		return nil
	end
	local base = if BOARDS[name].weekly then Economy.week(os.time()) * WEEK else 0
	local ok, pages = pcall(store.GetSortedAsync, store, false, ROWS, base + 1)
	if not ok then
		return nil
	end
	local entries: { Entry } = {}
	for _, row in (pages :: DataStorePages):GetCurrentPage() :: { any } do
		local userId = tonumber(row.key)
		if userId then
			table.insert(entries, { userId = userId, name = "", value = row.value - base })
		end
	end
	findNames(entries)
	return entries
end

-- without data stores the board shows the players on this server
local function readLocal(name: string): { Entry }
	local entries: { Entry } = {}
	for _, player in Players:GetPlayers() do
		local profile = DataService.get(player)
		local score = if profile then BOARDS[name].score(profile) else 0
		if score > 0 then
			table.insert(entries, { userId = player.UserId, name = player.DisplayName, value = score })
		end
	end
	table.sort(entries, function(a, b)
		return a.value > b.value
	end)
	return entries
end

local function refresh(folder: Folder)
	for name in BOARDS do
		local entries = read(name)
		if entries then
			cache[name] = entries
			global[name] = true
		elseif not global[name] then
			cache[name] = readLocal(name)
		end
		folder:SetAttribute(name, HttpService:JSONEncode(cache[name]))
	end
end

-- the last known list, best first. `name` is Kills, Level or Weekly
function LeaderboardService.top(name: string): { Entry }
	return cache[name] or {}
end

-- PLAYER LIST -----------------------------------------------------------------------------------------------------

local function stat(parent: Instance, name: string): IntValue
	local value = Instance.new("IntValue")
	value.Name = name
	value.Parent = parent
	return value
end

local function showStats(player: Player, profile: Profile)
	local folder = player:FindFirstChild("leaderstats")
	if not folder then
		local new = Instance.new("Folder")
		new.Name = "leaderstats"
		stat(new, "LEVEL")
		stat(new, "KILLS")
		new.Parent = player
		folder = new
	end
	((folder :: any).LEVEL :: IntValue).Value = profile.account.level;
	((folder :: any).KILLS :: IntValue).Value = profile.stats.kills
	player:SetAttribute("Rank", Economy.rankTitle(profile.account.level))
end

function LeaderboardService.init()
	local folder = Instance.new("Folder")
	folder.Name = "Leaderboards"
	for name, board in BOARDS do
		folder:SetAttribute(name, "[]")
		local ok, store = pcall(DataStoreService.GetOrderedDataStore, DataStoreService, board.store)
		if ok then
			stores[name] = store
		end
	end
	folder.Parent = ReplicatedStorage

	DataService.onLoaded(showStats)
	DataService.onChanged(showStats)
	Players.PlayerRemoving:Connect(function(player)
		submit(player)
		sent[player] = nil
	end)
	task.spawn(function()
		while true do
			for _, player in Players:GetPlayers() do
				submit(player)
			end
			refresh(folder)
			task.wait(REFRESH)
		end
	end)
end

return LeaderboardService
