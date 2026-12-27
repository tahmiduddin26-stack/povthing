--!strict
-- The golden monster: one a run, somewhere in the middle of it. It runs from whoever is close, gets out of breath, and is gone after
-- a while. Beating it is a jackpot for the whole crew. An ordinary monster of the Horde with a `mind`. Numbers: GameConfig.Golden.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local GameConfig = require(Shared.GameConfig)
local Monsters = require(Shared.Monsters)
local Protocol = require(Shared.Protocol)
local Horde = require(script.Parent.Horde)

type Enemy = Horde.Enemy
export type World = {
	horde: Horde.Horde,
	host: Horde.Host,
	origin: Vector3,
	regulars: { string },
	length: number, -- seconds until the final monster
	crew: () -> number,
	pay: (coins: number) -> (), -- everybody gets them
	gone: (e: Enemy) -> (), -- it left without being beaten
}

local G = GameConfig.Golden
local BAD = { flyer = true, leaper = true, shooter = true, exploder = true, splitter = true } :: { [string]: boolean }

local Golden = {}
Golden.__index = Golden

function Golden.new(world: World)
	return setmetatable({
		world = world,
		part = G.When[1] + math.random() * (G.When[2] - G.When[1]),
		done = false,
		enemy = nil :: Enemy?,
		ends = 0,
		fresh = false, -- its players do not know about it yet
	}, Golden)
end
export type Golden = typeof(Golden.new(nil :: any))

local function send(self: Golden, state: string, e: Enemy, coins: number)
	local at = self.world.origin + Vector3.new(e.x, e.y, e.z)
	self.world.host.send("Golden", { state = state, id = e.id, at = at, coins = coins })
end

local function nearest(self: Golden, x: number, z: number): (Horde.Target?, number)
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

local function walker(self: Golden): string
	local fit = {}
	for _, model in self.world.regulars do
		if not BAD[Monsters.byName[model].role] then
			table.insert(fit, model)
		end
	end
	return fit[math.random(1, math.max(#fit, 1))] or self.world.regulars[1]
end

-- on open floor around a player, inside the arena
local function spot(self: Golden, t: Horde.Target): (number, number)
	local mark = self.world.host.layout.landmark
	local x, z = t.x, t.z
	for _ = 1, 12 do
		local a = math.random() * math.pi * 2
		x, z = t.x + math.cos(a) * G.At, t.z + math.sin(a) * G.At
		local blocked = mark and math.abs(x - mark.x) < 24 and math.abs(z - mark.z) < 24
		if
			not blocked
			and not Arena.inRock(self.world.host.layout, x, z, 4)
			and math.abs(x) < self.world.host.layout.play * 0.85
			and math.abs(z) < self.world.host.layout.play * 0.85
		then
			return x, z
		end
	end
	return math.clamp(x, -self.world.host.layout.play * 0.85, self.world.host.layout.play * 0.85),
		math.clamp(z, -self.world.host.layout.play * 0.85, self.world.host.layout.play * 0.85)
end

local function flee(self: Golden, born: number): (Enemy, number) -> ()
	local horde, host = self.world.horde, self.world.host
	return function(e, dt)
		local clock = host.clock
		local from, far = nearest(self, e.x, e.z)
		local wx, wz, speed = math.cos(clock * 0.9), math.sin(clock * 0.9), G.Speed * G.Tired
		if from and far < G.Sees then
			local d = math.max(far, 0.1)
			local sway = math.sin(clock * 1.7) * 0.7 -- hooks left and right
			local dx, dz = (e.x - from.x) / d, (e.z - from.z) / d
			wx, wz = dx - dz * sway, dz + dx * sway
			if (clock - born) % (G.Run + G.Rest) < G.Run then
				speed = G.Speed
			end
		end
		-- turns away from the edge of the planet
		local edge = self.world.host.layout.play * 0.72
		if math.abs(e.x) > edge then
			wx -= math.sign(e.x) * (math.abs(e.x) - edge) / (self.world.host.layout.play - edge) * 3
		end
		if math.abs(e.z) > edge then
			wz -= math.sign(e.z) * (math.abs(e.z) - edge) / (self.world.host.layout.play - edge) * 3
		end
		local d = math.max(math.sqrt(wx * wx + wz * wz), 0.01)
		wx, wz = wx / d, wz / d
		speed *= if clock < e.slowUntil then 1 - e.slow else 1
		local ease = math.min(6 * dt, 1)
		e.mx += (wx * speed - e.mx) * ease
		e.mz += (wz * speed - e.mz) * ease
		e.x = math.clamp(e.x + e.mx * dt, -self.world.host.layout.play, self.world.host.layout.play)
		e.z = math.clamp(e.z + e.mz * dt, -self.world.host.layout.play, self.world.host.layout.play)
		e.state = Protocol.STATE.Walk
		horde.climb:avoid(e, wx, wz, speed * 0.7 * dt)
		horde.climb:stand(e)
	end
end

local function appear(self: Golden)
	local t = nearest(self, 0, 0)
	if not t then
		return -- everybody is down, it waits
	end
	self.done = true
	local host = self.world.host
	local model = walker(self)
	local chaser = Monsters.roles.chaser.hp / Monsters.roles[Monsters.byName[model].role].hp -- a tank is not tougher than a runner
	local crew = 1 + (self.world.crew() - 1) * G.HpPerExtraPlayer
	local hp = G.Hp * chaser * crew * (1 + host.plan / 60 * GameConfig.Run.HpPerMinute)
	local x, z = spot(self, t)
	local e = self.world.horde:spawn(model, x, z, { hpScale = hp, scale = G.Scale })
	e.golden = true
	e.climbs = false -- no pile may call it
	e.weight = 0.3
	e.gem = 3
	e.mind = flee(self, host.clock)
	self.enemy, self.ends, self.fresh = e, host.clock + G.Time, true
end

-- once per tick. `boss`: the final monster is here, nothing new comes
function Golden.step(self: Golden, boss: boolean)
	local clock = self.world.host.clock
	local e = self.enemy
	if not self.done and not boss and self.world.host.plan >= self.part * self.world.length then
		appear(self)
	elseif e and clock >= self.ends and not e.action then
		self.enemy = nil
		send(self, "dead", e, 0)
		self.world.gone(e)
	end
end

-- after the packet with the new monsters, so the clients know who is meant
function Golden.announce(self: Golden)
	local e = self.enemy
	if self.fresh and e then
		self.fresh = false
		send(self, "spawn", e, 0)
	end
end

-- another arena. If it was running around, it turns up there again
function Golden.reset(self: Golden)
	local e = self.enemy
	if e then
		if not self.fresh then
			send(self, "dead", e, 0)
		end
		self.enemy, self.fresh, self.done = nil, false, false
	end
end

-- a monster was beaten, whoever did it
function Golden.killed(self: Golden, e: Enemy)
	if e ~= self.enemy then
		return
	end
	self.enemy = nil
	self.fresh = false
	self.world.pay(G.Coins)
	send(self, "dead", e, G.Coins)
end

return Golden
