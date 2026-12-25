--!strict
-- Parkour on the server: hands the number of a move on to the team mates, and keeps each player's FLOW for the small damage bonus.
-- Nothing a client says here can move it or hurt anything: a made-up move is a pose, and the bonus ends at Moves.Flow.Max steps.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local HubLayout = require(Shared.HubLayout)
local Moves = require(Shared.Moves)
local Remotes = require(Shared.Remotes)

type Mover = { flow: Moves.Flow, tokens: number, at: number }

local MoveRelay = {}
local movers: { [Player]: Mover } = {}

local function moverOf(player: Player): Mover
	local mover = movers[player]
	if not mover then
		mover = { flow = Moves.newFlow(), tokens = Moves.Net.Burst, at = os.clock() }
		movers[player] = mover
	end
	return mover
end

local function onMove(player: Player, id: any, heading: any)
	local run = player:GetAttribute("RunId")
	-- no run = in the hub, where everybody sees everybody
	if type(id) ~= "number" or type(heading) ~= "number" then
		return
	end
	-- whole numbers only. NaN and infinity fail these comparisons too
	if not (id >= 0 and id <= #Moves.clips and id % 1 == 0 and heading >= 0 and heading <= 255 and heading % 1 == 0) then
		return
	end
	local mover, now = moverOf(player), os.clock()
	mover.tokens = math.min(mover.tokens + (now - mover.at) * Moves.Net.Rate, Moves.Net.Burst)
	mover.at = now
	if mover.tokens < 1 then
		return
	end
	mover.tokens -= 1
	if id > 0 then
		Moves.feed(mover.flow, Moves.clips[id], now)
	end
	for _, mate in Players:GetPlayers() do
		if mate ~= player and mate:GetAttribute("RunId") == run then
			Remotes.event("Move"):FireClient(mate, player, id, heading)
		end
	end
end

-- the rope of a hub anchor, only for the eyes of the others. Letting go counts at any time
local swings: { [Player]: { id: number, at: number } } = {}
local function onSwing(player: Player, id: any)
	if type(id) ~= "number" or id ~= 0 and (player:GetAttribute("RunId") ~= nil or not HubLayout.swings[id]) then
		return
	end
	local last, now = swings[player], os.clock()
	if (last and last.id or 0) == id or id ~= 0 and last and now - last.at < 0.15 then
		return
	end
	swings[player] = { id = id, at = now }
	for _, other in Players:GetPlayers() do
		if other ~= player and other:GetAttribute("RunId") == nil then
			Remotes.event("HubSwing"):FireClient(other, player, id)
		end
	end
end

-- damage multiplier. height = feet above the monsters' floor, as the server sees it
function MoveRelay.bonus(player: Player, height: number): number
	local mover = movers[player]
	if not mover then
		return 1
	end
	local before
	repeat -- it may have faded several steps since the last hit
		before = mover.flow.level
		Moves.settle(mover.flow, os.clock(), height < Moves.Flow.Floor)
	until mover.flow.level == before
	return 1 + mover.flow.level * Moves.Flow.Damage
end

function MoveRelay.init()
	Remotes.event("Move").OnServerEvent:Connect(onMove)
	Remotes.event("HubSwing").OnServerEvent:Connect(onSwing)
	Players.PlayerRemoving:Connect(function(player)
		swings[player] = nil
		movers[player] = nil
	end)
end

return MoveRelay
