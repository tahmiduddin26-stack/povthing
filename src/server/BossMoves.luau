--!strict
-- The fight of a final monster: which move comes next, what it does and who it hits. Numbers and sets are in shared/Bosses.
-- Whatever goes on after the move itself (rings, circles that fill up) is a hazard. Everything runs on the run clock, so card breaks stop it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Bosses = require(Shared.Bosses)
local Protocol = require(Shared.Protocol)
local Climb = require(script.Parent.Climb)

type Enemy = Climb.Enemy
type Target = Climb.Target
type Brain = { phase: number, last: string?, smashAt: number, known: { string } }
type Hazard = (now: number) -> boolean -- true when it is over
-- the attacks Horde shares with everybody else
export type Kit = {
	windup: (self: any, e: Enemy, seconds: number, after: () -> ()) -> (),
	slam: (self: any, e: Enemy, x: number, z: number, radius: number, delay: number) -> (),
	charge: (self: any, e: Enemy, t: Target, delay: number, speed: number, seconds: number) -> (),
}

local STATE = Protocol.STATE
local LANDMARK = 20

local BossMoves = {}
local brains: { [Enemy]: Brain } = setmetatable({}, { __mode = "k" }) :: any
local kit: Kit

function BossMoves.setup(given: Kit)
	kit = given
end

local function hazard(self: any, run: Hazard)
	table.insert(self.hazards, run)
end

-- a circle that fills up and bursts, wherever its owner is by then
local function circle(self: any, e: Enemy, x: number, z: number, radius: number, begins: number, tell: number, damage: number)
	local shown = false
	hazard(self, function(now)
		if e.hp <= 0 then
			return true
		end
		if not shown and now >= begins then
			shown = true
			self.host.send("Circle", { x = x, z = z, radius = radius, time = tell })
		end
		if now < begins + tell then
			return false
		end
		self:blast(x, z, radius, 5, damage, nil, true)
		self.host.send("Boom", { x = x, z = z, radius = radius, kind = e.kind })
		return true
	end)
end

-- a ring that runs outwards over the floor
local function ring(self: any, e: Enemy, x: number, z: number, begins: number)
	local W = Bosses.Wave
	local hit: { [Target]: boolean } = {}
	self.host.send("Wave", { x = x, z = z, at = begins })
	hazard(self, function(now)
		local r = (now - begins) * W.Speed
		if e.hp <= 0 or r > W.Range then
			return true
		elseif r > 0 then
			for _, t in self.host.targets do
				local d = math.sqrt((t.x - x) ^ 2 + (t.z - z) ^ 2)
				if t.alive and not hit[t] and t.y < W.Height and math.abs(d - r) < W.Width / 2 + 0.6 then
					hit[t] = true
					self.host.hurt(t, e.damage * W.Damage, true)
				end
			end
		end
		return false
	end)
end

local MOVES: { [string]: (self: any, e: Enemy, t: Target, phase: number) -> () } = {}

function MOVES.slam(self, e, _, _)
	for _, other in self.host.targets do
		if other.alive then
			circle(self, e, other.x, other.z, 12, self.host.clock, 1, e.damage)
		end
	end
	kit.slam(self, e, e.x, e.z, 19, 1)
end

function MOVES.charge(self, e, t, _)
	kit.charge(self, e, t, 0.9, 62, 1)
end

function MOVES.burst(self, e, _, phase)
	kit.windup(self, e, 0.6, function()
		local count = Bosses.Burst.Count[phase]
		for i = 1, count do
			local a = i / count * math.pi * 2
			self:bolt(e, math.sin(a), 0, math.cos(a), Bosses.Burst.Speed, 2.5)
		end
	end)
end

-- arms of shots that turn like a sprinkler
function MOVES.spiral(self, e, _, phase)
	local S = Bosses.Spiral
	kit.windup(self, e, 0.7, function()
		local shot, nextAt = 0, self.host.clock
		local turn = if math.random() < 0.5 then 1 else -1
		local start = math.random() * math.pi * 2
		e.state = STATE.Attack
		e.action = function(_, _)
			if self.host.clock >= nextAt then
				nextAt += S.Gap
				for arm = 1, S.Arms + (if phase == 3 then 1 else 0) do
					local a = start + math.rad(S.Turn) * shot * turn + arm / (S.Arms + (if phase == 3 then 1 else 0)) * math.pi * 2
					self:bolt(e, math.sin(a), 0, math.cos(a), S.Speed, 2.5)
				end
				shot += 1
			end
			if shot >= S.Shots then
				e.state = STATE.Walk
				return true
			end
			return false
		end
	end)
end

function MOVES.summon(self, e, _, phase)
	kit.windup(self, e, 0.7, function()
		self.host.summon(5 + phase * 2, e.x, e.z)
	end)
end

-- "you can't hide up there": breaks the platforms around its target
function MOVES.smash(self, e, t, _)
	local x, z = t.x, t.z
	self.host.send("Circle", { x = x, z = z, radius = 15, time = 1.1 })
	kit.windup(self, e, 1.1, function()
		self.host.smash(x, z, 15)
		self:blast(x, z, 15, 40, e.damage * 0.8, nil, true)
		self.host.send("Boom", { x = x, z = z, radius = 15, kind = e.kind })
	end)
end

function MOVES.wave(self, e, _, phase)
	local W = Bosses.Wave
	local x, z = e.x, e.z
	self.host.send("Circle", { x = x, z = z, radius = e.radius + 3, time = W.Tell })
	kit.windup(self, e, W.Tell, function()
		self:blast(x, z, e.radius + 3, 5, e.damage, nil, true)
		self.host.send("Boom", { x = x, z = z, radius = e.radius + 3, kind = e.kind })
		for i = 1, W.Count[phase] do
			ring(self, e, x, z, self.host.clock + (i - 1) * W.Gap)
		end
	end)
end

-- a low beam that sweeps round. It starts beside its target and turns towards it
function MOVES.beam(self, e, t, phase)
	local B = Bosses.Beam
	local turn = if math.random() < 0.5 then 1 else -1
	local start = math.atan2(t.x - e.x, t.z - e.z) - turn * math.rad(65)
	local count = B.Count[phase]
	local begins = self.host.clock + B.Tell
	local x, z = e.x, e.z
	local hit: { [Target]: boolean } = {}
	self.host.send("Beam", { id = e.id, x = x, z = z, at = begins, start = start, turn = turn, count = count })
	e.state = STATE.Attack
	e.action = function(_, _)
		local t0 = self.host.clock - begins
		if t0 < 0 then
			return false
		elseif t0 >= B.Sweep then
			e.state = STATE.Walk
			return true
		end
		for i = 1, count do
			local a = start + turn * Bosses.beamTurn(t0) + (i - 1) / count * math.pi * 2
			local dx, dz = math.sin(a), math.cos(a)
			for _, other in self.host.targets do
				local ox, oz = other.x - x, other.z - z
				local along, off = ox * dx + oz * dz, math.abs(ox * dz - oz * dx)
				if other.alive and not hit[other] and other.y < B.Height and along > 0 and along < B.Range and off < B.Width / 2 + 0.6 then
					hit[other] = true
					self.host.hurt(other, e.damage * B.Damage, true)
				end
			end
		end
		return false
	end
end

local function jump(self: any, e: Enemy, t: Target, left: number)
	local L = Bosses.Leap
	self.climb:forget(e)
	local limit = self.host.layout.play - 4
	local fromX, fromY, fromZ = e.x, e.y, e.z
	local toX, toZ = math.clamp(t.x, -limit, limit), math.clamp(t.z, -limit, limit)
	local mark = self.host.layout.landmark -- never into the centrepiece
	if mark then
		local dx, dz = toX - mark.x, toZ - mark.z
		local d = math.sqrt(dx * dx + dz * dz)
		if d < LANDMARK then
			dx, dz = if d > 0.5 then dx / d else 1, if d > 0.5 then dz / d else 0
			toX, toZ = mark.x + dx * LANDMARK, mark.z + dz * LANDMARK
		end
	end
	toX, toZ = Arena.beside(self.host.layout, toX, toZ, 6)
	local started = self.host.clock
	e.state = STATE.Leap
	self.host.send("Circle", { x = toX, z = toZ, radius = L.Radius, time = L.Hang })
	e.action = function(_, _)
		local k = math.min((self.host.clock - started) / L.Hang, 1)
		local glide = math.min(k * 1.25, 1) -- above you a moment before it comes down
		e.x, e.z = fromX + (toX - fromX) * glide, fromZ + (toZ - fromZ) * glide
		e.y = fromY * (1 - k) + math.sin(k * math.pi) * L.High
		if k < 1 then
			return false
		end
		e.y, e.state = 0, STATE.Walk
		self:blast(toX, toZ, L.Radius, 5, e.damage, nil, true)
		self.host.send("Boom", { x = toX, z = toZ, radius = L.Radius, kind = e.kind })
		ring(self, e, toX, toZ, self.host.clock)
		if left > 1 and t.alive then
			kit.windup(self, e, 0.7, function()
				jump(self, e, t, left - 1)
			end)
			return false -- the new action goes on
		end
		return true
	end
end

function MOVES.leap(self, e, t, phase)
	kit.windup(self, e, 0.45, function()
		jump(self, e, t, Bosses.Leap.Again[phase])
	end)
end

function MOVES.clones(self, e, _, phase)
	local C = Bosses.Clones
	kit.windup(self, e, 0.8, function()
		local count = C.Count[phase]
		for i = 1, count do
			local a = i / count * math.pi * 2
			local x, z = e.x + math.sin(a) * C.Around, e.z + math.cos(a) * C.Around
			self:spawn(e.monster.model, x, z, { copy = true, scale = e.scale * C.Size, hpScale = C.Hp })
		end
		self.host.send("BossMove", { move = "clones", x = e.x, z = e.z })
	end)
end

-- circles all over the place, one after the other. The first ones are under the players
function MOVES.rain(self, e, _, phase)
	local N = Bosses.Rain
	kit.windup(self, e, 0.6, function()
		local targets = {} -- nobody who left or lies on the floor
		for _, t in self.host.targets do
			if t.alive then
				table.insert(targets, t)
			end
		end
		if #targets == 0 then
			return
		end
		local count = N.Count[phase]
		for i = 1, count do
			local t = targets[(i - 1) % #targets + 1]
			local a, d = math.random() * math.pi * 2, if i <= #targets then 0 else 7 + math.random() * N.Spread
			local begins = self.host.clock + (i - 1) / count * N.Over
			local limit = self.host.layout.play
			local x, z = math.clamp(t.x + math.sin(a) * d, -limit, limit), math.clamp(t.z + math.cos(a) * d, -limit, limit)
			circle(self, e, x, z, N.Radius, begins, N.Tell, e.damage * N.Damage)
		end
	end)
end

local function learn(brain: Brain, e: Enemy)
	table.clear(brain.known)
	local set = Bosses.setOf(e.monster.model, e.monster.role)
	for phase = 1, brain.phase do
		for _, move in set[phase] do
			table.insert(brain.known, move)
		end
	end
end

function BossMoves.next(self: any, e: Enemy, t: Target)
	local brain = brains[e]
	if not brain then
		brain = { phase = 1, last = nil, smashAt = 0, known = {} }
		brains[e] = brain
		learn(brain, e)
	end
	local phase = Bosses.phaseOf(e.hp / e.maxHp)
	if phase > brain.phase then
		brain.phase = phase
		learn(brain, e)
		self.host.send("BossPhase", { phase = phase, x = e.x, z = e.z })
		-- shows its new trick right after the roar
		kit.windup(self, e, Bosses.Roar, function()
			local new = Bosses.setOf(e.monster.model, e.monster.role)[phase][1]
			brain.last = new
			MOVES[new](self, e, t, phase)
		end)
		e.cooldown = Bosses.Rest[phase]
		return
	end
	local move: string
	if t.y > Bosses.High and self.host.clock > brain.smashAt then
		brain.smashAt = self.host.clock + Bosses.SmashAgain
		move = "smash"
	else
		local open = {}
		for _, known in brain.known do
			if known ~= brain.last then
				table.insert(open, known)
			end
		end
		move = open[math.random(1, #open)]
		brain.last = move
	end
	MOVES[move](self, e, t, brain.phase)
	e.cooldown = Bosses.Rest[brain.phase]
end

function BossMoves.step(self: any)
	local now = self.host.clock
	local list: { Hazard } = self.hazards
	for i = #list, 1, -1 do
		if list[i](now) then
			table.remove(list, i)
		end
	end
end

-- for tests: plays one move right now
function BossMoves.play(self: any, e: Enemy, t: Target, move: string, phase: number): boolean
	if not MOVES[move] or e.action then
		return false
	end
	MOVES[move](self, e, t, phase)
	return true
end

return BossMoves
