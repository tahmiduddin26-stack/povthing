--!strict
-- The hook anchors on the rooftop hub: free for everybody, no HOOK skill needed. The server only tells the others whose rope hangs where (server/MoveRelay).
-- Hangs them up once, switches Swinger over to them whenever the player is in the hub. Nothing to press: run under one and it takes you (client/Game/Autopilot).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local HubLayout = require(Shared.HubLayout)
local Models = require(Shared.Models)
local Remotes = require(Shared.Remotes)
local Swings = require(Shared.Swings)
local Anchors = require(script.Parent.Game.Anchors)
local Autopilot = require(script.Parent.Game.Autopilot)
local Bus = require(script.Parent.Bus)
local Movement = require(script.Parent.Game.Movement)
local Ropes = require(script.Parent.Game.Ropes)
local State = require(script.Parent.State)
local Swinger = require(script.Parent.Game.Swinger)

local HubSwing = {}

local player = Players.LocalPlayer
local AWAY = 3 -- seconds the anchors stay in sight after take-off, like the rest of the roof
local UNDER = 5 -- studs beside one that still count as under it: less than in a run, up here people also just walk

local site: Swinger.Site? = nil
local folder: Folder? = nil
local reading = false -- a menu is open
local chain, last, before = 0, 0, 0
local used = 0 -- when the last anchor was let go
local clock = 0

-- the same count as in a run, just for fun: no coins up here
local function count(id: number)
	Remotes.event("HubSwing"):FireServer(id)
	if id ~= last and id ~= before then
		before, last = last, id
		chain += 1
		Swinger.chain(chain, 0)
	end
end

local function build()
	local home = Instance.new("Folder")
	home.Name = "HubSwings"
	folder = home
	local origin = Vector3.new(0, HubLayout.FLOOR, 0)
	local half = HubLayout.HALF
	site = {
		anchors = HubLayout.swings,
		origin = origin,
		limit = half - Vector2.new(10, 10),
		solid = workspace:WaitForChild("Hub"),
		view = Anchors.build(HubLayout.swings, origin, home),
		range = HubLayout.SWING_RANGE,
		zoom = Swings.HubCamera,
		early = true,
		grabbed = count,
		released = function()
			used = clock
			Remotes.event("HubSwing"):FireServer(0)
		end,
	}
end

local function here(): boolean
	return player:GetAttribute("RunId") == nil and State.run == nil
end

-- somebody else throws a rope, or lets go
local function other(who: Player, id: number)
	local a = HubLayout.swings[id]
	if not here() then
		return
	elseif not a then
		Ropes.free(who)
		return
	end
	local at = Vector3.new(a.x, HubLayout.FLOOR + a.y, a.z)
	Ropes.throw(who, function()
		return at
	end, Swings.Swing.Time + 1) -- lets go by itself, should the word get lost
end

local function step(dt: number)
	local s, home = site, folder
	if not s or not home or not here() then
		return
	end
	if not Swinger.isAt(s) then
		home.Parent = workspace
		Swinger.open(s)
		Autopilot.start()
		Swinger.auto = false
	end
	clock += dt
	dt = math.max(dt, 0.001)
	Movement.stroll(dt, HubLayout.FLOOR)
	Swinger.step(dt, not reading)
	if not reading then
		Autopilot.swing(dt, s.origin, UNDER)
	end
	Ropes.step(dt)
	if chain > 0 and not Swinger.busy() and ((not Movement.flying() and clock - used > 0.3) or clock - used > Swings.Chain.Keep) then
		chain, last, before = 0, 0, 0
		Swinger.chain(0, 0)
	end
end

local function leave()
	if here() then
		return
	end
	local s = site
	Remotes.event("HubSwing"):FireServer(0)
	if s and Swinger.isAt(s) then
		Swinger.close()
		Ropes.clear()
	end
	task.delay(AWAY, function()
		if folder and not here() then
			folder.Parent = nil
		end
	end)
end

function HubSwing.init()
	Remotes.event("HubSwing").OnClientEvent:Connect(other)
	Bus.on("MenuShown", function(open)
		reading = open == true
	end)
	player:GetAttributeChangedSignal("RunId"):Connect(leave)
	task.spawn(function()
		Models.waitReady()
		build()
	end)
	RunService.PreRender:Connect(step)
end

return HubSwing
