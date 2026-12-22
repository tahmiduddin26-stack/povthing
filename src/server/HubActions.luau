--!strict
-- The one door for everything a client asks for outside a run: HubAction(name, data) -> (ok, message, reward?).
-- Services register a handler per name. Handlers check what is inside `data`, this module checks the rest.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Remotes = require(ReplicatedStorage.Shared.Remotes)
local DataService = require(script.Parent.DataService)

export type Handler = (player: Player, data: { [any]: any }) -> (boolean, any, any?)

local RATE = 6 -- calls per second
local BURST = 12

local HubActions = {}

local handlers: { [string]: Handler } = {}
local buckets: { [Player]: { tokens: number, at: number } } = {}

function HubActions.handle(name: string, fn: Handler)
	assert(not handlers[name], `HubAction {name} has two handlers`)
	handlers[name] = fn
end

-- a whole number between two limits, or nil
function HubActions.int(value: any, min: number, max: number): number?
	if typeof(value) == "number" and value % 1 == 0 and value >= min and value <= max then
		return value
	end
	return nil
end

local function allowed(player: Player): boolean
	local now = os.clock()
	local bucket = buckets[player] or { tokens = BURST, at = now }
	bucket.tokens = math.min(bucket.tokens + (now - bucket.at) * RATE, BURST)
	bucket.at = now
	buckets[player] = bucket
	if bucket.tokens < 1 then
		return false
	end
	bucket.tokens -= 1
	return true
end

local function invoke(player: Player, name: any, data: any): (boolean, any, any?)
	if not allowed(player) then
		return false, "SLOW DOWN"
	end
	local handler = if typeof(name) == "string" then handlers[name] else nil
	if not handler or (data ~= nil and typeof(data) ~= "table") then
		return false, "NOT POSSIBLE"
	elseif not DataService.get(player) then
		return false, "LOADING"
	end
	local fine, ok, message, extra = pcall(handler, player, data or {})
	if not fine then
		warn(`[Hub] {name}: {ok}`)
		return false, "SOMETHING WENT WRONG"
	end
	return ok, message, extra
end

function HubActions.init()
	Remotes.func("HubAction").OnServerInvoke = invoke
	Players.PlayerRemoving:Connect(function(player)
		buckets[player] = nil
	end)
end

return HubActions
