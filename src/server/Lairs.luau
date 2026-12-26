--!strict
-- Monsters that do not simply run at you. Dens: a horde asleep around a treasure chest, it wakes when somebody comes close
-- or hits it. Patrols: columns marching across the planet until they meet somebody. Thieves: run away with a sack of coins.
-- All of them are ordinary monsters of the Horde with a `mind` that moves them until they wake. Numbers: GameConfig.Lairs.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Monsters = require(Shared.Monsters)
local Protocol = require(Shared.Protocol)
local Horde = require(script.Parent.Horde)

type Enemy = Horde.Enemy
export type World = {
	horde: Horde.Horde,
	host: Horde.Host,
	regulars: { string },
	length: number, -- seconds until the final monster
	crew: () -> number, -- every player brings their own dens and patrols
	pay: (coins: number) -> (), -- everybody gets them
	gone: (e: Enemy) -> (), -- it left without being beaten
}
type Lair = {
	id: number,
	kind: "den" | "patrol" | "thief",
	x: number,
	z: number,
	wx: number, -- where a patrol is heading
	wz: number,
	members: { [Enemy]: boolean },
	left: number,
	awake: boolean,
	ends: number,
}

local L = GameConfig.Lairs
local STATE = Protocol.STATE

local Lairs = {}
Lairs.__index = Lairs

function Lairs.new(world: World)
	return setmetatable({
		world = world,
		list = {} :: { Lair },
		of = {} :: { [Enemy]: Lair },
		asleep = 0, -- monsters that do not chase anybody right now
		nextId = 0,
		denAt = L.FirstDen,
		patrolAt = L.FirstPatrol,
		thieves = 0,
	}, Lairs)
end
export type Lairs = typeof(Lairs.new(nil :: any))

-- another arena. What was not found in the old one stays behind
function Lairs.reset(self: Lairs)
	table.clear(self.list)
	table.clear(self.of)
	self.asleep = 0
end

local function nearest(self: Lairs, x: number, z: number): (Horde.Target?, number)
	local best, bestD = nil, math.huge
	for _, t in self.world.host.targets do
		if t.alive then
			local d = (t.x - x) ^ 2 + (t.z - z) ^ 2
			if d < bestD then
				best, bestD = t, d
			end
		end
	end
	return best, math.sqrt(bestD)
end

-- open floor, away from platforms, players and other dens
local function freeSpot(self: Lairs, room: number): (number?, number?)
	local layout = self.world.host.layout
	for _ = 1, 40 do
		local reach = self.world.host.layout.play - room - 4
		local x, z = (math.random() * 2 - 1) * reach, (math.random() * 2 - 1) * reach
		local _, away = nearest(self, x, z)
		local free = away > L.Away
		local mark = layout.landmark
		if mark and math.abs(x - mark.x) < 24 + room and math.abs(z - mark.z) < 24 + room then
			free = false
		end
		for _, other in self.list do
			if (other.x - x) ^ 2 + (other.z - z) ^ 2 < L.Apart ^ 2 then
				free = false
			end
		end
		if free then
			for _, p in layout.platforms do
				local wide = room * 0.75 + p.travel * (if p.kind == "Lift" then 0 else 1)
				if math.abs(p.x - x) < p.half + wide and math.abs(p.z - z) < p.halfZ + wide then
					free = false
					break
				end
			end
		end
		if free then
			return x, z
		end
	end
	return nil, nil
end

local function walker(self: Lairs): string
	local regulars = self.world.regulars
	local pick = regulars[1]
	for _ = 1, 8 do
		local model = regulars[math.random(1, #regulars)]
		local role = Monsters.byName[model].role
		if role ~= "flyer" and role ~= "leaper" and role ~= "shooter" and role ~= "exploder" then
			return model
		end
	end
	return pick
end

local function walk(self: Lairs, e: Enemy, dx: number, dz: number, speed: number, dt: number)
	local d = math.max(math.sqrt(dx * dx + dz * dz), 0.01)
	local wx, wz = dx / d, dz / d
	local ease = math.min(6 * dt, 1)
	e.mx += (wx * speed - e.mx) * ease
	e.mz += (wz * speed - e.mz) * ease
	e.x = math.clamp(e.x + e.mx * dt, -self.world.host.layout.play, self.world.host.layout.play)
	e.z = math.clamp(e.z + e.mz * dt, -self.world.host.layout.play, self.world.host.layout.play)
	self.world.horde.climb:avoid(e, wx, wz, speed * 0.7 * dt)
	self.world.horde.climb:stand(e)
end

local function open(self: Lairs, kind: "den" | "patrol" | "thief", x: number, z: number): Lair
	self.nextId += 1
	local lair: Lair = { id = self.nextId, kind = kind, x = x, z = z, wx = -x, wz = -z, members = {}, left = 0, awake = false, ends = math.huge }
	table.insert(self.list, lair)
	return lair
end

local function join(self: Lairs, lair: Lair, model: string, x: number, z: number, hp: number, mind: (Enemy, number) -> ()): Enemy
	local e = self.world.horde:spawn(model, x, z, { hpScale = hp * (1 + self.world.host.plan / 60 * GameConfig.Run.HpPerMinute) })
	e.mind = mind
	e.climbs = false -- no pile may call it
	lair.members[e] = true
	lair.left += 1
	self.of[e] = lair
	self.asleep += 1
	return e
end

local function den(self: Lairs)
	local x, z = freeSpot(self, L.DenRadius)
	if not x or not z then
		return
	end
	local lair = open(self, "den", x, z)
	local count = math.min(L.DenSize[1] + math.floor(self.world.host.planet * 0.4), L.DenSize[2])
	local model = walker(self)
	for i = 1, count do
		local a = i / count * math.pi * 2 + math.random() * 0.2
		local d = L.DenRadius * (if i % 2 == 0 then 0.55 else 0.85)
		join(self, lair, model, x + math.cos(a) * d, z + math.sin(a) * d, L.DenHp, function(e)
			e.state = STATE.Sleep
		end)
	end
	self.world.host.send("Lair", { what = "open", id = lair.id, kind = "den", x = x, z = z, radius = L.DenRadius })
end

local function patrol(self: Lairs)
	local a = math.random() * math.pi * 2
	local x, z = math.cos(a) * self.world.host.layout.play * 0.9, math.sin(a) * self.world.host.layout.play * 0.9
	local _, away = nearest(self, x, z)
	if away < L.Away then
		x, z = -x, -z
	end
	local lair = open(self, "patrol", x, z)
	local count = math.min(L.PatrolSize[1] + math.floor(self.world.host.planet * 0.3), L.PatrolSize[2])
	local model = walker(self)
	local d = math.sqrt(x * x + z * z)
	local fx, fz = -x / d, -z / d
	for i = 1, count do
		local back, side = math.floor((i - 1) / 2) * 4.2, if i % 2 == 0 then 2.4 else -2.4
		join(self, lair, model, x - fx * back - fz * side, z - fz * back + fx * side, 1, function(e, dt)
			-- everyone keeps its place in the column
			local tx, tz = lair.x - lair.wx * back - lair.wz * side, lair.z - lair.wz * back + lair.wx * side
			local gx, gz = tx - e.x, tz - e.z
			local far = math.sqrt(gx * gx + gz * gz)
			e.state = STATE.Walk
			walk(self, e, gx, gz, math.min(far * 2.5, L.PatrolSpeed * 1.6), dt)
		end)
	end
	lair.wx, lair.wz = fx, fz
end

local function thief(self: Lairs)
	local x, z = freeSpot(self, 5)
	local t = nearest(self, 0, 0)
	if not x or not z or not t then
		return
	end
	-- close enough to be seen
	local d = math.max(math.sqrt((x - t.x) ^ 2 + (z - t.z) ^ 2), 1)
	x, z = t.x + (x - t.x) / d * L.ThiefAt, t.z + (z - t.z) / d * L.ThiefAt
	local lair = open(self, "thief", x, z)
	lair.ends = self.world.host.clock + L.ThiefTime
	local runner = join(self, lair, walker(self), x, z, L.ThiefHp, function(e, dt)
		local from = nearest(self, e.x, e.z)
		if not from then
			return
		end
		local dx, dz = e.x - from.x, e.z - from.z
		local far = math.max(math.sqrt(dx * dx + dz * dz), 0.1)
		dx, dz = dx / far, dz / far
		-- hooks left and right, and turns away from the edge of the planet
		local sway = math.sin(self.world.host.clock * 1.7) * 0.7
		dx, dz = dx - dz * sway, dz + dx * sway
		local edge = self.world.host.layout.play * 0.72
		if math.abs(e.x) > edge then
			dx -= math.sign(e.x) * (math.abs(e.x) - edge) / (self.world.host.layout.play - edge) * 3
		end
		if math.abs(e.z) > edge then
			dz -= math.sign(e.z) * (math.abs(e.z) - edge) / (self.world.host.layout.play - edge) * 3
		end
		e.state = STATE.Walk
		walk(self, e, dx, dz, L.ThiefSpeed * (if self.world.host.clock < e.slowUntil then 1 - e.slow else 1), dt)
	end)
	runner.weight = 0.3
	self.world.host.send("Lair", { what = "open", id = lair.id, kind = "thief", enemy = runner.id })
end

local function free(self: Lairs, e: Enemy)
	if e.mind then
		e.mind = nil
		self.asleep -= 1
	end
end

-- the whole group notices. A thief keeps running, whatever hits it
function Lairs.wake(self: Lairs, e: Enemy)
	local lair = self.of[e]
	if not lair or lair.awake or lair.kind == "thief" then
		return
	end
	lair.awake = true
	local clock = self.world.host.clock
	for other in lair.members do
		free(self, other)
		local role = other.monster.role
		other.climbs = role ~= "flyer" and role ~= "leaper" and role ~= "shooter"
		other.speed *= L.AngrySpeed
		-- they get up one after the other, so there is time to run
		local ends = clock + L.WakeTime * (0.6 + math.random() * 0.8)
		other.state = STATE.Attack
		other.action = function(_, _)
			if self.world.host.clock < ends then
				return false
			end
			other.state = STATE.Walk
			return true
		end
	end
	self.world.host.send("Lair", { what = "wake", id = lair.id, kind = lair.kind, x = lair.x, z = lair.z })
end

local function close(self: Lairs, lair: Lair)
	local i = table.find(self.list, lair)
	if i then
		table.remove(self.list, i)
	end
	if lair.kind == "den" then
		self.denAt = self.world.host.clock + L.DenEvery / self.world.crew()
	elseif lair.kind == "patrol" then
		self.patrolAt = self.world.host.clock + L.PatrolEvery
	end
end

-- a monster was beaten: the last one of a group pays. Called before its gem is dropped
function Lairs.killed(self: Lairs, e: Enemy)
	local lair = self.of[e]
	if not lair then
		return
	end
	self:wake(e) -- one shot was enough, the others noticed all the same
	free(self, e)
	self.of[e] = nil
	lair.members[e] = nil
	lair.left -= 1
	if lair.left > 0 then
		return
	end
	close(self, lair)
	local coins = L.Coins[lair.kind]
	if lair.kind ~= "thief" then
		coins = math.ceil(coins / self.world.crew()) -- a crew finds more of them
	end
	e.gem = 3
	self.world.pay(coins)
	self.world.host.send("Lair", { what = "clear", id = lair.id, kind = lair.kind, coins = coins, x = e.x, z = e.z })
end

function Lairs.step(self: Lairs, dt: number, calm: boolean)
	local clock, planet, crew = self.world.host.clock, self.world.host.planet, self.world.crew()
	if calm then -- not while the final monster is here
		local dens, patrols = 0, 0
		for _, lair in self.list do
			dens += if lair.kind == "den" then 1 else 0
			patrols += if lair.kind == "patrol" then 1 else 0
		end
		if clock >= self.denAt and dens < (if planet <= 1 then 1 else L.Dens) * crew then
			self.denAt = clock + L.DenGap / crew
			den(self)
		end
		if planet >= L.PatrolFrom and clock >= self.patrolAt and patrols < crew then
			self.patrolAt = clock + (if patrols + 1 < crew then L.DenGap / crew else L.PatrolEvery)
			patrol(self)
		end
		local when = L.ThiefTimes[self.thieves + 1]
		if planet >= L.ThiefFrom and when and self.world.host.plan >= when * self.world.length then
			self.thieves += 1
			thief(self)
		end
	end
	for _, lair in table.clone(self.list) do
		if lair.awake then
			continue
		end
		if lair.kind == "patrol" then
			lair.x += lair.wx * L.PatrolSpeed * dt
			lair.z += lair.wz * L.PatrolSpeed * dt
			if math.abs(lair.x) > self.world.host.layout.play or math.abs(lair.z) > self.world.host.layout.play then -- at the edge: back through the middle
				local a = math.atan2(-lair.z, -lair.x) + (math.random() - 0.5) * 0.9
				lair.wx, lair.wz = math.cos(a), math.sin(a)
			end
		end
		if lair.kind == "thief" then
			local e = next(lair.members)
			if e and clock >= lair.ends and not e.action then
				free(self, e)
				self.of[e] = nil
				close(self, lair)
				self.world.host.send("Lair", { what = "gone", id = lair.id })
				self.world.gone(e)
			end
		else
			for e in lair.members do
				local reach = if lair.kind == "den" then L.WakeNear else L.PatrolSees
				local _, away = nearest(self, e.x, e.z)
				if away < reach then
					self:wake(e)
					break
				end
			end
		end
	end
end

return Lairs
