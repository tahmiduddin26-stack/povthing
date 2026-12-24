--!strict
-- What the client knows about other people's games (server/Joins): who plays which planet right now (the RunPlanet and
-- RunId attributes), whether there is room for me, and the short words at the bottom when somebody comes, waits or goes.
-- The server decides about joining; this only shows it.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Planets = require(ReplicatedStorage.Shared.Planets)
local Power = require(ReplicatedStorage.Shared.Power)
local Remotes = require(ReplicatedStorage.Shared.Remotes)

-- a game on a planet that would take me. `name`: whom I would help
export type Game = { name: string, players: number, friend: boolean }

local player = Players.LocalPlayer
local friendship: { [number]: boolean } = {}

local Joining = {}

local function ask(other: Player)
	if other == player or friendship[other.UserId] ~= nil then
		return
	end
	friendship[other.UserId] = false
	task.spawn(function()
		local ok, yes = pcall(function()
			return (player :: any):IsFriendsWithAsync(other.UserId)
		end)
		friendship[other.UserId] = ok and yes == true
	end)
end

local function isFriend(other: Player): boolean
	return friendship[other.UserId] == true or player.PartyId ~= "" and player.PartyId == other.PartyId
end

-- how many are playing that planet right now, and whether one of them is a friend
function Joining.playing(planet: number): (number, boolean)
	local n, friend = 0, false
	for _, other in Players:GetPlayers() do
		if other ~= player and other:GetAttribute("RunPlanet") == planet then
			n += 1
			friend = friend or isFriend(other)
		end
	end
	return n, friend
end

-- the game on that planet JOIN would take me to: a friend's first, else the fullest with room. Nil = only SOLO
function Joining.pick(planet: number): Game?
	local profile = State.profile
	if not GameConfig.Join.Open or not profile then
		return nil
	end
	local save = profile.saves and profile.saves[tostring(planet)]
	local alone = planet <= Planets.open(profile) and (Power.allowed(Power.ofProfile(profile), planet) or save ~= nil and save.sector > 1)
	alone = alone or player:GetAttribute("TestPower") == true and planet <= Planets.open(profile)

	local games: { [number]: { Player } } = {}
	local held: { [number]: number } = {}
	for _, other in Players:GetPlayers() do
		local id, coming = other:GetAttribute("RunId"), other:GetAttribute("JoinRun")
		if other ~= player and other:GetAttribute("RunPlanet") == planet and typeof(id) == "number" then
			games[id] = games[id] or {}
			table.insert(games[id], other)
		elseif other ~= player and typeof(coming) == "number" then
			held[coming] = (held[coming] or 0) + 1
		end
	end
	local best: Game? = nil
	local most = 0
	for id, members in games do
		local friend: Player? = nil
		for _, mate in members do
			if isFriend(mate) then
				friend = mate
				break
			end
		end
		local score = #members + (if friend then 100 else 0)
		if #members + (held[id] or 0) < GameConfig.MaxParty and (friend or alone) and score > most then
			best, most = { name = (friend or members[1]).DisplayName, players = #members, friend = friend ~= nil }, score
		end
	end
	return best
end

local WORDS: { [string]: (data: any) -> () } = {
	Incoming = function(d)
		local who = Players:GetPlayerByUserId(d.userId)
		local kind = if who and isFriend(who) then "FRIEND" else "HELPER"
		UI.toast(`INCOMING {kind}! {string.upper(d.name)}`, "good")
		UI.sound("Sparkle")
	end,
	Left = function(d)
		if d.userId ~= player.UserId then
			UI.toast(`{string.upper(d.name)} LEFT`, "info")
			UI.sound("Slide")
		end
	end,
	Waiting = function(d)
		local more = if d.more > 0 then ` AND {d.more} MORE` else ""
		UI.toast(`WAITING FOR {string.upper(d.name)}{more}`, "info")
		UI.sound("Note")
	end,
}

function Joining.init()
	for _, other in Players:GetPlayers() do
		ask(other)
	end
	Players.PlayerAdded:Connect(function(other)
		ask(other)
		task.spawn(function()
			local ok, yes = pcall(function()
				return (player :: any):IsFriendsWithAsync(other.UserId)
			end)
			if ok and yes and other.Parent then
				friendship[other.UserId] = true
				UI.toast(`{string.upper(other.DisplayName)} IS HERE!`, "good")
				UI.sound("Sparkle")
			end
		end)
	end)
	Remotes.event("RunEvent").OnClientEvent:Connect(function(name: string, data: any)
		local words = WORDS[name]
		if words then
			words(data)
		end
	end)
end

return Joining
