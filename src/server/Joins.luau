--!strict
-- JOINING A RUN THAT IS ALREADY GOING. HubAction "Join" { level } puts a player into a run on that planet that has room:
-- friends first, then the fullest. While the crew fights (or still loads) they fly there at once and drop in. While it
-- picks cards, stands at a gate or looks at its results they are held for a moment, never longer than HOLD, and then fly on
-- their own. "JoinCancel" stops that. The held player carries JoinRun (run id), JoinName and JoinWhen ("cards", "sector",
-- "planet" or "again"). RunService puts them in (`take`) and drops them in front of the crew through `land`.
-- RunEvent to the crew: "Incoming" { userId, name }, "Arrived" { userId, name, at, fall }, "Waiting" { name, more }.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Draft = require(Shared.Draft)
local GameConfig = require(Shared.GameConfig)
local Remotes = require(Shared.Remotes)
local Worlds = require(Shared.Worlds)
local DataService = require(script.Parent.DataService)
local HubActions = require(script.Parent.HubActions)

-- a run as this module sees it. `members` = who is in it right now
export type Room = {
	id: number,
	planet: number,
	sector: number,
	state: string, -- "loading", "playing", "cards", "gate" or "ending"
	won: boolean?, -- nil while it is still going
	next: number?, -- where a winning crew goes on
	members: { Player },
}
-- what this module asks of the run and the hub
export type Api = {
	rooms: () -> { Room },
	enter: (id: number) -> (), -- put everybody who waits for that run into it
	refusal: (player: Player, planet: number) -> string?, -- why they may not go there on their own account
	claim: (player: Player) -> (), -- off the pad, no countdown
	hold: (player: Player) -> (), -- the countdown waits until they press something
	alone: (player: Player, planet: number) -> (), -- a run of their own instead
}
type Wait = { run: number, at: number, friend: Player? }

local J = GameConfig.Join
local COOLDOWN = 1.5 -- between two tries of one player
local HOLD = 20 -- longest a joiner is held before they fly on their own
local PUSH = 95 -- speed the landing throws monsters away with

local Joins = {}
local waiting: { [Player]: Wait } = {}
local triedAt: { [Player]: number } = {}
local friendship: { [string]: boolean } = {}
local asked: { [Player]: number } = {} -- the planet they wanted
local api: Api

local function fire(player: Player, name: string, data: any)
	Remotes.event("RunEvent"):FireClient(player, name, data)
end

local function toast(player: Player, text: string, kind: string?)
	Remotes.event("Toast"):FireClient(player, text, kind or "info")
end

local function room(id: number): Room?
	for _, r in api.rooms() do
		if r.id == id then
			return r
		end
	end
	return nil
end

-- in the order they asked
local function queue(id: number): { Player }
	local list = {}
	for player, wait in waiting do
		if wait.run == id then
			table.insert(list, player)
		end
	end
	table.sort(list, function(a, b)
		return waiting[a].at < waiting[b].at
	end)
	return list
end

function Joins.count(id: number): number
	return #queue(id)
end

local function moment(r: Room): string
	if r.state == "cards" then
		return "cards"
	elseif r.state == "ending" then
		return if r.won then "planet" else "again"
	end
	return "sector"
end

local function mark(player: Player, r: Room)
	local wait = waiting[player]
	local name = wait and wait.friend or r.members[1]
	player:SetAttribute("JoinName", if name then name.DisplayName else "THE CREW")
	player:SetAttribute("JoinWhen", moment(r))
	player:SetAttribute("JoinRun", r.id)
end

local function unmark(player: Player)
	waiting[player] = nil
	player:SetAttribute("JoinRun", nil)
	player:SetAttribute("JoinName", nil)
	player:SetAttribute("JoinWhen", nil)
end

-- stops waiting
function Joins.cancel(player: Player)
	if waiting[player] then
		unmark(player)
	end
end

-- the player is in a run by now, however that happened
function Joins.forget(player: Player)
	if waiting[player] then
		unmark(player)
	end
end

-- the run moved on: the words of everybody who waits for it follow
function Joins.refresh(id: number)
	local r = room(id)
	if r then
		for _, player in queue(id) do
			mark(player, r)
		end
	end
end

-- everybody who waits for this run, taken off the list. The caller puts them in or lets them go with `drop`
function Joins.take(id: number): { Player }
	local list = {}
	for _, player in queue(id) do
		unmark(player)
		if player.Parent == Players and player:GetAttribute("RunId") == nil and DataService.get(player) then
			table.insert(list, player)
		end
	end
	return list
end

-- the game they wanted cannot take them after all: they hear it and fly there on their own
function Joins.drop(players: { Player }, text: string)
	for _, player in players do
		local planet = asked[player]
		if player.Parent == Players and planet then
			toast(player, text)
			api.alone(player, planet)
		end
	end
end

function Joins.closed(id: number)
	Joins.drop(Joins.take(id), "THAT GAME ENDED. FLYING ON YOUR OWN!")
end

-- THE REQUEST -------------------------------------------------------------------------------------------------------

-- yields the first time for a pair
local function friends(a: Player, b: Player): boolean
	if a.PartyId ~= "" and a.PartyId == b.PartyId then
		return true
	end
	local key = `{a.UserId}:{b.UserId}`
	if friendship[key] == nil then
		local ok, yes = pcall(function()
			return (a :: any):IsFriendsWithAsync(b.UserId)
		end)
		if not ok then
			return false
		end
		friendship[key] = yes == true
	end
	return friendship[key]
end

local function open(r: Room, planet: number): boolean
	local onward = r.won ~= true or r.next ~= nil
	return r.planet == planet and onward and #r.members > 0 and #r.members + Joins.count(r.id) < GameConfig.MaxParty
end

-- the run of a friend first, else the fullest one with room. `strangers`: may they join somebody who is no friend
local function choose(player: Player, planet: number, strangers: boolean): (Room?, Player?)
	local close: { [number]: Player } = {}
	for _, r in api.rooms() do
		if open(r, planet) then
			for _, mate in r.members do
				if friends(player, mate) then
					close[r.id] = mate
					break
				end
			end
		end
	end
	local best: Room? = nil
	local bestScore = 0
	for _, r in api.rooms() do -- read again: asking about friends takes a moment
		if open(r, planet) and (strangers or close[r.id]) then
			local score = #r.members + Joins.count(r.id) + (if close[r.id] then 100 else 0)
			if score > bestScore then
				best, bestScore = r, score
			end
		end
	end
	return best, best and close[best.id]
end

local function free(player: Player): boolean
	local hub = require(script.Parent:WaitForChild("HubService")) :: any
	return waiting[player] == nil and hub.isFree(player) and DataService.get(player) ~= nil
end

local function request(player: Player, data: any): (boolean, any)
	if not J.Open then
		return false, "USE THE FRIEND PADS TO PLAY TOGETHER"
	end
	local planet = type(data) == "table" and HubActions.int(data.level, 1, Worlds.COUNT)
	if not planet then
		return false, "UNKNOWN PLANET"
	end
	local now = os.clock()
	if now - (triedAt[player] or -COOLDOWN) < COOLDOWN then
		return false, "SLOW DOWN"
	end
	triedAt[player] = now
	if not free(player) then
		return false, if waiting[player] then "YOU ARE JOINING ALREADY" else "ALREADY PLAYING"
	end
	local refusal = api.refusal(player, planet) -- friends may take them along anyway
	local r, friend = choose(player, planet, refusal == nil)
	if not free(player) then
		return false, "ALREADY PLAYING"
	elseif not r then
		api.hold(player) -- nothing starts by itself now
		return false, refusal or "THAT GAME IS FULL OR OVER"
	end
	api.claim(player)
	local wait: Wait = { run = r.id, at = now, friend = friend }
	waiting[player], asked[player] = wait, planet
	mark(player, r)
	if r.state == "playing" or r.state == "loading" then
		api.enter(r.id)
	else
		task.delay(HOLD, function()
			if waiting[player] == wait then
				unmark(player)
				Joins.drop({ player }, "THEY ARE BUSY. FLYING ON YOUR OWN!")
			end
		end)
	end
	return true, ""
end

-- IN THE RUN --------------------------------------------------------------------------------------------------------

-- the cards a newcomer missed, picked for them
function Joins.catchUp(cards: { [string]: number }, picks: number, places: number, gun: string, rng: Random)
	for _ = 1, picks do
		local offer = Draft.offer(cards, places, rng, gun, nil)
		local card = offer[rng:NextInteger(1, #offer)]
		if card.kind == "heal" then
			return -- everything is full
		end
		cards[card.id] = card.level
	end
end

-- called while the run waits for slow devices: after a moment those who are ready hear who is missing
function Joins.note(run: any)
	local missing: { string } = {}
	local ready: { Player } = {}
	for _, f in run.fighters do
		if not f.out then
			if f.loaded then
				table.insert(ready, f.player)
			else
				table.insert(missing, f.player.DisplayName)
			end
		end
	end
	if #ready == 0 or #missing == 0 then
		return
	end
	run.waitSince = run.waitSince or os.clock()
	if not run.waitTold and os.clock() - run.waitSince > J.WaitingAfter then
		run.waitTold = true
		for _, player in ready do
			fire(player, "Waiting", { name = missing[1], more = #missing - 1 })
		end
	end
end

local function knock(run: any, x: number, z: number)
	if run.state ~= "playing" then
		return
	end
	for _, e in run.horde.list do
		local dx, dz = e.x - x, e.z - z
		local d = math.sqrt(dx * dx + dz * dz) + 0.1
		if d < J.Radius and e.weight > 0 then
			e.kx, e.kz = dx / d * PUSH, dz / d * PUSH
		end
	end
end

-- in front of the crew that stands, or where the newcomer is when nobody does
local function spot(run: any, who: any): (number, number, number)
	local limit = Arena.PLAY_HALF - 6
	local x, y, z, n = 0, 0, 0, 0
	for _, f in run.fighters do
		if f ~= who and not f.out and not f.down and not f.arriving then
			x, y, z, n = x + f.target.x, y + f.target.y, z + f.target.z, n + 1
		end
	end
	if n == 0 then -- everybody is down: right beside the first of them
		for _, f in run.fighters do
			if f ~= who and not f.out and not f.arriving then
				return math.clamp(f.target.x, -limit, limit), f.target.y, math.clamp(f.target.z - 4, -limit, limit)
			end
		end
		return who.target.x, who.target.y, who.target.z
	end
	return math.clamp(x / n, -limit, limit), y / n, math.clamp(z / n - J.Ahead, -limit, limit)
end

local function drop(run: any, f: any)
	f.arriving = nil
	f.target.alive = true
	f.safeUntil = run.clock + J.Safe
	local x, y, z = spot(run, f)
	f.target.x, f.target.y, f.target.z = x, y, z
	local at = run.origin + Vector3.new(x, y, z)
	local character = f.player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if character and root then
		root.AssemblyLinearVelocity = Vector3.zero
		character:PivotTo(CFrame.new(at + Vector3.new(0, 3.5 + J.Drop, 0)))
	end
	local fall = math.sqrt(2 * J.Drop / GameConfig.Player.Gravity)
	for _, other in run.fighters do
		if not other.out then
			fire(other.player, "Arrived", { userId = f.player.UserId, name = f.player.DisplayName, at = at, fall = fall })
		end
	end
	task.delay(fall, knock, run, x, z)
end

-- called while the run is being fought: whoever has built the arena falls in from the sky
function Joins.land(run: any)
	for _, f in run.fighters do
		if f.arriving and not f.out and (f.loaded or os.clock() > f.arriving) then
			drop(run, f)
		end
	end
end

function Joins.init(with: Api)
	api = with
	HubActions.handle("Join", request)
	HubActions.handle("JoinCancel", function(player: Player): (boolean, any)
		Joins.cancel(player)
		return true, ""
	end)
	Players.PlayerRemoving:Connect(function(player)
		Joins.cancel(player)
		triedAt[player], asked[player] = nil, nil
		for key in friendship do
			if string.split(key, ":")[1] == tostring(player.UserId) then
				friendship[key] = nil
			end
		end
	end)
end

return Joins
