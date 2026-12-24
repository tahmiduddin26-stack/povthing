--!strict
-- The happy moment after the last monster of a sector: the hero throws the gun up, looks after it, catches it over the head and jumps for joy.
-- Only the look, on top of client/Animator. Nobody has to stand still for it: who runs on does it with the arms only.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Outfit = require(script.Parent.Outfit)
local Sound = require(script.Parent.Sound)
local Vfx = require(script.Parent.Vfx)
local Gate = require(ReplicatedStorage.Shared.GameConfig).Gate

type Show = { player: Player, worn: Outfit.Worn, time: number, gun: BasePart?, from: Vector3, calm: number, caught: boolean }
type Guest = { player: Player, wait: number, patience: number }

local Cheer = {}

-- seconds: the arms go down, the gun flies, it is caught, two jumps, and the hands go back to normal
local THROW, CATCH = 0.3, 1.15
Cheer.CATCH = CATCH
local HOP1, HOP2, CALM, DONE = 1.68, 2.0, 1.95, 2.2
local HIGH = 6.5 -- studs the gun flies over the straight line between the hands
local SPINS = 3
local UP = math.rad(142) -- the gun points to the sky
local LOW = math.rad(12)
local AIM = math.rad(52) -- where client/Outfit holds it
local STAGGER = 0.12 -- team mates start one after the other
local PATIENCE = 0.8 -- somebody in the middle of a jump lands first
local GOLD = Color3.fromHex("FFD23C")

local guests: { Guest } = {}
local shows: { Show } = {}

local function span(t: number, from: number, to: number): number
	return math.clamp((t - from) / (to - from), 0, 1)
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

local function hop(t: number, from: number, to: number): number
	local k = span(t, from, to)
	return 4 * k * (1 - k)
end

local function arm(side: number, raise: number, out: number): CFrame
	return CFrame.Angles(0, 0, -side * out) * CFrame.Angles(raise, 0, 0)
end

local function pose(s: Show, worn: Outfit.Worn)
	local rig = worn.rig
	if not rig then
		return
	end
	local t, joints = s.time, worn.joints
	local weight = smooth(span(t, 0, 0.12)) * (1 - smooth(span(t, CALM, DONE)))
	local down, up = smooth(span(t, 0, 0.18)), smooth(span(t, 0.18, 0.38))
	local pump = math.sin(math.max(t - CATCH, 0) * 17) * 0.16 * span(t, CATCH, CATCH + 0.1)
	local raise = AIM + (LOW - AIM) * down + (UP - LOW) * up + pump
	-- the catch pushes the hand down for a moment
	raise -= hop(t, CATCH, CATCH + 0.16) * 0.35
	local flying = up * (1 - span(t, CATCH, CATCH + 0.1))
	Outfit.blend(joints.RightUpperArm, arm(1, raise, 0.12 * up), weight)
	Outfit.blend(joints.RightLowerArm, CFrame.identity, weight)
	Outfit.blend(joints.RightHand, CFrame.identity, weight)
	Outfit.blend(joints.LeftUpperArm, arm(-1, raise, 0.35 * up), weight)
	Outfit.blend(joints.LeftLowerArm, CFrame.Angles(0.35 * up, 0, 0), weight)
	Outfit.blend(joints.Head, CFrame.Angles(0.55 * flying, 0, 0), weight)

	-- the legs only join in when they are not needed
	local still = s.calm
	local first, second = hop(t, CATCH + 0.05, HOP1), hop(t, HOP1, HOP2)
	local high = (first * 2.1 + second * 0.9) * still
	local turn = 2 * math.pi * smooth(span(t, CATCH + 0.05, HOP1))
	local root = joints.LowerTorso :: any
	if root and high > 0.001 then
		root.Transform = CFrame.new(0, high * rig.scale, 0) * CFrame.Angles(0, if still > 0.5 then turn else 0, 0) * root.Transform
		local legs = math.max(first, second) * still
		Outfit.blend(joints.LeftUpperLeg, CFrame.Angles(0.15, 0, -0.45), legs)
		Outfit.blend(joints.RightUpperLeg, CFrame.Angles(0.15, 0, 0.45), legs)
	end
end

local function finish(s: Show)
	local held = s.worn.gun
	if held then
		held.LocalTransparencyModifier = 0
	end
	if s.gun then
		s.gun:Destroy()
		s.gun = nil
	end
	Outfit.overlays[s.player] = nil
end

local function start(player: Player): boolean
	local worn = Outfit.wornBy(player)
	if not worn or not worn.rig or not worn.gun then
		return false
	end
	local s: Show = { player = player, worn = worn, time = 0, gun = nil, from = Vector3.zero, calm = 1, caught = false }
	table.insert(shows, s)
	Outfit.overlays[player] = function(now)
		pose(s, now)
	end
	return true
end

-- the gun in the hand is hidden while its double flies
local function throw(s: Show, held: BasePart)
	local double = held:Clone()
	for _, weld in double:GetChildren() do
		if weld:IsA("JointInstance") or weld:IsA("WeldConstraint") then
			weld:Destroy()
		end
	end
	double.Anchored = true
	double.CastShadow = true
	double.CFrame = held.CFrame
	double.Parent = workspace
	held.LocalTransparencyModifier = 1
	s.gun, s.from = double, held.Position
	Sound.play("GadgetThrow", held.Position)
end

local function stepShow(s: Show, dt: number): boolean
	local held, rig = s.worn.gun, s.worn.rig
	if s.time >= DONE or not held or not held.Parent or not rig or Outfit.wornBy(s.player) ~= s.worn or s.player:GetAttribute("Down") == true then
		return false
	end
	local v = rig.root.AssemblyLinearVelocity
	local still = rig.grounded and not rig.action and Vector2.new(v.X, v.Z).Magnitude < 4
	s.calm += ((if still then 1 else 0) - s.calm) * (1 - math.exp(-14 * dt))
	s.time += dt
	if s.time >= THROW and not s.gun and not s.caught then
		throw(s, held)
	end
	local flying = s.gun
	if flying then
		local k = span(s.time, THROW, CATCH)
		if k < 1 then
			local at = s.from:Lerp(held.Position, k) + Vector3.new(0, 4 * HIGH * k * (1 - k), 0)
			flying.CFrame = CFrame.new(at) * held.CFrame.Rotation * CFrame.Angles(2 * math.pi * SPINS * k, 0, 0)
		else
			flying:Destroy()
			s.gun, s.caught = nil, true
			held.LocalTransparencyModifier = 0
			Vfx.ring(held.Position, 4.5, GOLD, 0.35)
			Sound.play("Milestone", held.Position)
		end
	end
	return true
end

-- `players`: who is happy, the first one starts at once
function Cheer.start(players: { Player })
	Cheer.stop()
	for i, player in players do
		table.insert(guests, { player = player, wait = (i - 1) * STAGGER, patience = PATIENCE })
	end
end

-- seconds the camera stays close
function Cheer.length(): number
	return math.min(DONE + 0.2, Gate.Opens)
end

function Cheer.step(dt: number)
	for i = #guests, 1, -1 do
		local g = guests[i]
		g.wait -= dt
		if g.wait > 0 then
			continue
		end
		g.patience -= dt
		local worn = Outfit.wornBy(g.player)
		local rig = worn and worn.rig
		if not rig or g.patience <= 0 or (rig.grounded and not rig.action) then
			table.remove(guests, i)
			start(g.player)
		end
	end
	for i = #shows, 1, -1 do
		local s = shows[i]
		if not stepShow(s, dt) then
			table.remove(shows, i)
			finish(s)
		end
	end
end

function Cheer.stop()
	table.clear(guests)
	for _, s in shows do
		finish(s)
	end
	table.clear(shows)
end

return Cheer
