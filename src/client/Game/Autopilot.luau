--!strict
-- Planets of GameConfig.Flow have a stick and JUMP, nothing else. This presses the other buttons: it takes a swing
-- when the hero runs or jumps under it and lets go on the way up, throws the GADGET into the thickest crowd
-- and pulls a hero who fell short up with the HOOK. The ULT stays the player's own button.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local A = require(ReplicatedStorage.Shared.GameConfig).Flow.Auto
local Bus = require(script.Parent.Parent.Bus)
local State = require(script.Parent.Parent.State)
local ArenaView = require(script.Parent.ArenaView)
local MonsterView = require(script.Parent.MonsterView)
local Movement = require(script.Parent.Movement)
local Parkour = require(script.Parent.Parkour)
local Swinger = require(script.Parent.Swinger)

local Autopilot = {}

local thinkAt = 0
local swingFor = 0
local last: any = nil -- the swing that was used: it takes the hero again only after they were away from it

function Autopilot.start()
	thinkAt, swingFor, last = 0, 0, nil
	Swinger.auto = if ArenaView.flow then false else nil
end

local function speed(): Vector3
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	return if root then root.AssemblyLinearVelocity else Vector3.zero
end

-- how many are within `reach`, and the way to where most of them stand
local function crowd(reach: number): (number, Vector3?)
	local at = Movement.position - ArenaView.origin
	local count, sum = 0, Vector3.zero
	for _, e in MonsterView.list do
		if not e.deadAt then
			local way = Vector3.new(e.x - at.X, 0, e.z - at.Z)
			local d = way.Magnitude
			if d < reach then
				count += 1
				if d > 0.5 then
					sum += way.Unit
				end
			end
		end
	end
	return count, if sum.Magnitude > 0.5 then sum.Unit else nil
end

-- runs or jumps under a swing: it takes the hero, and lets go on the way up. `origin` = where the anchors are measured from,
-- `under` = studs to the side that still count on the ground. Runs, and the hub (client/HubSwing)
function Autopilot.swing(dt: number, origin: Vector3, under: number)
	local v = speed()
	if Parkour.locked == "Swing" then
		swingFor += dt
		if swingFor > A.SwingLeast and v.Y > A.SwingRise or swingFor > A.SwingMost then
			Swinger.auto = false
		end
		return
	end
	swingFor = 0
	local target = Swinger.target
	if Swinger.busy() then
		return
	end
	local at = Movement.position - origin
	local reach = if Movement.flying() then A.SwingAir else under
	if last and (last.x - at.X) ^ 2 + (last.z - at.Z) ^ 2 > (A.SwingAir + 3) ^ 2 then
		last = nil
	end
	if target and target ~= last and Movement.steering() and not Parkour.locked and (target.x - at.X) ^ 2 + (target.z - at.Z) ^ 2 < reach ^ 2 then
		Swinger.auto = true
		last = target
		Swinger.press()
	end
end

-- every frame of a run
function Autopilot.step(run: State.Run, dt: number)
	if not ArenaView.flow or dt <= 0 or run.down or run.paused or run.gate then
		return
	end
	local steering = Movement.steering()
	Autopilot.swing(dt, ArenaView.origin, A.SwingUnder)
	thinkAt -= dt
	if thinkAt > 0 then
		return
	end
	thinkAt = A.Think

	local gadget, hook = run.skills.gadget, run.skills.hook
	if gadget and gadget.left <= 0 then
		local near, way = crowd(A.GadgetReach)
		if way and (near >= A.GadgetMany or run.boss ~= nil) then
			Bus.fire("GadgetPressed", way)
		end
	end
	if hook and hook.left <= 0 and run.hookReach and steering and not Parkour.locked and Movement.flying() then
		local high = Movement.position.Y - ArenaView.origin.Y
		if speed().Y < A.HookFall and high > 2 and high < A.HookHigh and crowd(A.GadgetReach) >= A.HookFew then
			Bus.fire("HookPressed")
		end
	end
end

return Autopilot
