--!strict
-- What HOOK and GADGET do to the monsters of one run. The client moves its own hero, this module checks range, cooldown and unlocks,
-- and tells everybody what to show: HookUsed, GadgetUsed, GadgetBang, GadgetOver. Everything runs on the run clock, so it waits during cards.
-- Monsters are only ever held through e.action or e.frozenUntil, and always end up falling (climb:tumble), never hanging in the air.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Protocol = require(Shared.Protocol)
local Rules = require(Shared.Skills)
local Horde = require(script.Parent.Horde)

type Enemy = Horde.Enemy
-- the part of a RunService fighter that matters here
export type Hero = { player: any, target: Horde.Target, safeUntil: number, down: boolean, out: boolean }
export type World = {
	horde: Horde.Horde,
	host: Horde.Host,
	damage: (e: Enemy, seconds: number, hero: Hero) -> (), -- in seconds of shooting with the hero's gun. Ignores who is gone already
	wake: (e: Enemy) -> (), -- a sleeper was touched: its whole group gets up
}
type Slot = { hook: boolean, gadget: string?, hookAt: number, gadgetAt: number, hit: { e: Enemy, at: number }? }
type Live = {
	id: number,
	def: Rules.Gadget,
	hero: Hero,
	x: number,
	y: number,
	z: number,
	born: number, -- clock when it lands
	ends: number,
	landed: boolean,
	nextAt: number,
	bangs: number,
	bait: Horde.Target, -- what monsters run to instead of a player
}

type Bump = { e: Enemy, seconds: number, hero: Hero } -- hurt by a yank, paid out after the monsters moved

local STATE = Protocol.STATE
local H = Rules.Hook
local EARLY = 0.3 -- the clocks of client and server are never quite the same

local Skills = {}
Skills.__index = Skills

function Skills.new(world: World)
	return setmetatable({ world = world, slots = {} :: { [Hero]: Slot }, live = {} :: { Live }, bumps = {} :: { Bump }, count = 0 }, Skills)
end
export type Skills = typeof(Skills.new(nil :: any))

-- what this player brings along. The answer goes to the client, which shows the buttons by it
function Skills.join(self: Skills, hero: Hero, profile: any): { hook: boolean, gadget: string? }
	local unlocked = if profile then profile.unlocked else 1
	local gadget = nil
	if unlocked >= Rules.GADGET_PLANET then
		gadget = if Rules.owns(profile, profile.gadget) then profile.gadget else Rules.FIRST
	end
	local slot: Slot = { hook = unlocked >= Rules.HOOK_PLANET, gadget = gadget, hookAt = 0, gadgetAt = 0, hit = nil }
	self.slots[hero] = slot
	return { hook = slot.hook, gadget = gadget }
end

local function number(v: any): number?
	return if type(v) == "number" and v == v and math.abs(v) < 1e4 then v else nil
end

-- the flat direction a client sends along
local function direction(data: any): (number, number)
	local x, z = number(data.dx) or 0, number(data.dz) or 0
	local length = math.sqrt(x * x + z * z)
	if length < 0.01 then
		return 0, -1
	end
	return x / length, z / length
end

local function unit(x: number, z: number): (number, number)
	local d = math.sqrt(x * x + z * z) + 0.01
	return x / d, z / d
end

-- a jump or a leap in the middle of its flight: it falls down instead
local function drop(self: Skills, e: Enemy)
	local climb = self.world.horde.climb
	if e.action and e.state ~= STATE.Tumble and e.monster.role ~= "flyer" and e.y > climb:supportAt(e.x, e.z, e.y + 0.5) + 0.5 then
		climb:tumble(e, 0, 0, 0)
	end
end

-- HOOK --------------------------------------------------------------------------------------------------------------------

-- pulls a small one to the hero. It bowls over whoever is in the way
local function yank(self: Skills, hero: Hero, e: Enemy)
	local world = self.world
	local host, horde = world.host, world.horde
	if e.state == STATE.Sleep then
		world.wake(e)
	end
	horde.climb:forget(e)
	local t = hero.target
	local fx, fy, fz = e.x, e.y, e.z
	local starts = host.clock + H.Out
	local bumped = { [e] = true }
	e.state = STATE.Tumble
	e.action = function(_, _)
		local k = math.clamp((host.clock - starts) / H.Time, 0, 1)
		local ux, uz = unit(fx - t.x, fz - t.z)
		e.x = fx + (t.x + ux * 5 - fx) * k
		e.z = fz + (t.z + uz * 5 - fz) * k
		e.y = fy + (t.y - fy) * k + math.sin(k * math.pi) * 3
		for _, o in table.clone(horde.list) do
			local reach = H.BonkRadius + o.radius
			if not bumped[o] and math.abs(o.y - e.y) < 6 and (o.x - e.x) ^ 2 + (o.z - e.z) ^ 2 < reach * reach then
				bumped[o] = true
				if o.weight > 0 and not o.action and o.state ~= STATE.Sleep then
					local dx, dz = unit(o.x - e.x, o.z - e.z)
					o.kx += dx * 45 * o.weight
					o.kz += dz * 45 * o.weight
				end
				table.insert(self.bumps, { e = o, seconds = H.Bonk, hero = hero })
			end
		end
		if k < 1 then
			return false
		end
		horde.climb:tumble(e, 0, 0, 0)
		table.insert(self.bumps, { e = e, seconds = H.Yank, hero = hero })
		return true
	end
end

function Skills.hook(self: Skills, hero: Hero, data: any)
	local slot = self.slots[hero]
	local host = self.world.host
	local clock = host.clock
	if not slot or not slot.hook or hero.down or hero.out or type(data) ~= "table" or clock + EARLY < slot.hookAt then
		return
	end
	local t = hero.target
	local dx, dz = direction(data)
	local x, y, z = t.x + dx * H.Range * 0.7, t.y + 3, t.z + dz * H.Range * 0.7
	local kind, id = "miss", if number(data.id) then data.id else 0
	local reach = (H.Range + H.Slack) ^ 2
	local p = host.layout.platforms[id]
	local e = self.world.horde.byId[id]
	if data.kind == "edge" and p then
		local px, py, pz = Rules.landing(p, clock, host.dropOf(id), t.x, t.z)
		if (px - t.x) ^ 2 + (py - t.y) ^ 2 + (pz - t.z) ^ 2 < reach then
			kind, x, y, z = "edge", px, py, pz
		end
	elseif (data.kind == "big" or data.kind == "small") and e and (e.x - t.x) ^ 2 + (e.y - t.y) ^ 2 + (e.z - t.z) ^ 2 < reach then
		x, y, z = e.x, e.y, e.z
		if e.monster.tier == "regular" then
			kind = "small"
			yank(self, hero, e)
		else
			kind = "big"
			slot.hit = { e = e, at = clock + H.Out + H.Time }
		end
	end
	local wait = if kind == "miss" then H.Miss else H.Cooldown
	slot.hookAt = clock + wait
	if kind ~= "miss" then
		hero.safeUntil = math.max(hero.safeUntil, clock + H.Safe)
	end
	host.send("HookUsed", { userId = hero.player.UserId, kind = kind, id = id, x = x, y = y, z = z, wait = wait })
end

local function landHit(self: Skills, hero: Hero, slot: Slot)
	local hit = slot.hit
	local clock = self.world.host.clock
	if not hit or clock < hit.at then
		return
	end
	slot.hit = nil
	local e = hit.e
	if hero.down or self.world.horde.byId[e.id] ~= e then
		return
	end
	if e.weight > 0 and e.state ~= STATE.Tumble then
		drop(self, e)
		e.frozenUntil = math.max(e.frozenUntil, clock + H.Stun)
	end
	self.world.damage(e, H.Damage, hero)
end

-- GADGETS --------------------------------------------------------------------------------------------------------------------

function Skills.gadget(self: Skills, hero: Hero, data: any)
	local slot = self.slots[hero]
	local host, horde = self.world.host, self.world.horde
	local clock = host.clock
	local def = slot and slot.gadget and Rules.byId[slot.gadget]
	if not slot or not def or hero.down or hero.out or type(data) ~= "table" or clock + EARLY < slot.gadgetAt then
		return
	end
	local t = hero.target
	local x, y, z = Rules.thickest(horde.list, t.x, t.z, Rules.RANGE, def.radius)
	if not x then -- nobody there: just ahead
		local dx, dz = direction(data)
		x, y, z = t.x + dx * 14, t.y, t.z + dz * 14
	end
	local limit = Arena.PLAY_HALF
	local gx, gz = math.clamp(x :: number, -limit, limit), math.clamp(z, -limit, limit)
	local gy = horde.climb:supportAt(gx, gz, y + 2)
	self.count += 1
	local born = clock + Rules.FLIGHT
	slot.gadgetAt = clock + def.cooldown
	table.insert(self.live, {
		id = self.count,
		def = def,
		hero = hero,
		x = gx,
		y = gy,
		z = gz,
		born = born,
		ends = born + def.time,
		landed = false,
		nextAt = born,
		bangs = 0,
		bait = { x = gx, y = gy, z = gz, alive = true, key = nil },
	})
	host.send("GadgetUsed", {
		userId = hero.player.UserId,
		id = self.count,
		gadget = def.id,
		x = gx,
		y = gy,
		z = gz,
		born = born,
		wait = def.cooldown,
	})
end

-- everybody close to it, safe against monsters that die meanwhile
local function each(self: Skills, g: Live, radius: number, fn: (e: Enemy, hold: number) -> ())
	for _, e in table.clone(self.world.horde.list) do
		local reach = radius + math.min(e.radius, 3)
		if self.world.horde.byId[e.id] == e and math.abs(e.y - g.y) < Rules.LEAN and (e.x - g.x) ^ 2 + (e.z - g.z) ^ 2 < reach * reach then
			if e.state == STATE.Sleep then
				self.world.wake(e)
			end
			fn(e, Rules.HOLD[e.monster.tier])
		end
	end
end

local function burst(self: Skills, g: Live, force: number)
	each(self, g, g.def.radius, function(e)
		if force > 0 and e.weight > 0 and not e.action then
			local dx, dz = unit(e.x - g.x, e.z - g.z)
			e.kx += dx * force * e.weight
			e.kz += dz * force * e.weight
		end
		self.world.damage(e, g.def.damage, g.hero)
	end)
end

local function lift(self: Skills, g: Live, e: Enemy, seconds: number, rise: number)
	local host, climb = self.world.host, self.world.horde.climb
	climb:forget(e)
	local starts, from = host.clock, e.y
	local ends = starts + seconds
	local angle = math.atan2(e.z - g.z, e.x - g.x)
	local out = math.min(math.sqrt((e.x - g.x) ^ 2 + (e.z - g.z) ^ 2), g.def.radius) * 0.7
	rise *= 0.75 + math.random() * 0.45
	e.state = STATE.Tumble
	e.action = function(_, dt)
		local t = host.clock - starts
		local k = math.min(t / Rules.Bubble.Up, 1)
		k *= 2 - k
		local a = angle + t * 0.8
		e.x += (g.x + math.cos(a) * out - e.x) * math.min(dt * 4, 1)
		e.z += (g.z + math.sin(a) * out - e.z) * math.min(dt * 4, 1)
		e.y = from + (rise + math.sin(t * 2.4 + e.id) * 0.6) * k
		if host.clock < ends then
			return false
		end
		climb:tumble(e, math.cos(a), math.sin(a), 0)
		return true
	end
end

type Effect = { land: ((Skills, Live) -> ())?, step: ((Skills, Live, number) -> ())?, over: (Skills, Live) -> () }
local EFFECTS: { [string]: Effect } = {
	GadgetGooBomb = {
		land = function(self, g)
			each(self, g, Rules.Goo.Pull, function(e)
				drop(self, e)
			end)
			self.world.horde:addHole(g.x, g.z, Rules.Goo.Pull, g.def.time)
		end,
		over = function(self, g)
			burst(self, g, 55)
		end,
	},
	GadgetDecoy = {
		land = function(self, g)
			each(self, g, Rules.Decoy.Lure * 0.6, function(e)
				if e.siege and e.y > 1 then
					self.world.horde.climb:tumble(e, 0, 0, 0) -- lets go of its wall to have a look
				end
			end)
		end,
		step = function(self, g)
			local clock = self.world.host.clock
			for _, e in self.world.horde.list do
				local seconds = g.def.time * Rules.HOLD[e.monster.tier]
				if e.state ~= STATE.Sleep and clock < g.born + seconds and (e.x - g.x) ^ 2 + (e.z - g.z) ^ 2 < Rules.Decoy.Lure ^ 2 then
					e.target, e.retarget = g.bait, 0.3
				end
			end
		end,
		over = function(self, g)
			burst(self, g, 70)
		end,
	},
	GadgetBubbleTrap = {
		land = function(self, g)
			local held = 0
			each(self, g, g.def.radius, function(e, hold)
				if e.weight == 0 then
					e.slow, e.slowUntil = 0.4, self.world.host.clock + g.def.time * hold
				elseif held < Rules.Bubble.Most then
					held += 1
					lift(self, g, e, g.def.time * hold, Rules.Bubble.Rise * hold)
				end
			end)
		end,
		over = function(self, g)
			burst(self, g, 0)
		end,
	},
	GadgetSpringBox = {
		step = function(self, g)
			local clock, S = self.world.host.clock, Rules.Spring
			if clock < g.nextAt then
				return
			end
			local climb, hits = self.world.horde.climb, 0
			each(self, g, if g.bangs == 0 then S.First else S.Radius, function(e)
				if e.state == STATE.Tumble then
					return
				end
				hits += 1
				local dx, dz = unit(e.x - g.x, e.z - g.z)
				if e.monster.tier == "regular" then
					climb:tumble(e, 0, 0, 0)
					e.vx, e.vy, e.vz = dx * S.Out, S.Up * (0.85 + math.random() * 0.3), dz * S.Out
				elseif not e.action then
					e.kx += dx * 200 * e.weight
					e.kz += dz * 200 * e.weight
				end
				self.world.damage(e, g.def.damage, g.hero)
			end)
			if hits > 0 or g.bangs == 0 then
				g.bangs += 1
				g.nextAt = clock + S.Every
				self.world.host.send("GadgetBang", { id = g.id })
			end
		end,
		over = function() end,
	},
	GadgetPartyBall = {
		land = function(self, g)
			local clock = self.world.host.clock
			each(self, g, g.def.radius, function(e, hold)
				local ends = clock + g.def.time * hold
				if e.weight == 0 then
					e.slow, e.slowUntil = 0.4, ends
				else
					drop(self, e)
					e.frozenUntil = math.max(e.frozenUntil, ends)
				end
			end)
		end,
		over = function(self, g)
			burst(self, g, 45)
		end,
	},
}

-- once per tick, after the monsters moved
function Skills.step(self: Skills, dt: number)
	for hero, slot in self.slots do
		landHit(self, hero, slot)
	end
	for _, bump in self.bumps do
		self.world.damage(bump.e, bump.seconds, bump.hero)
	end
	table.clear(self.bumps)
	local clock = self.world.host.clock
	for i = #self.live, 1, -1 do
		local g = self.live[i]
		local effect = EFFECTS[g.def.id]
		if clock >= g.born then
			if not g.landed then
				g.landed = true
				if effect.land then
					effect.land(self, g)
				end
			end
			if clock >= g.ends then
				table.remove(self.live, i)
				g.bait.alive = false
				effect.over(self, g)
			elseif effect.step then
				effect.step(self, g, dt)
			end
		end
	end
end

-- a player went home: what it threw goes with it
function Skills.leave(self: Skills, hero: Hero)
	self.slots[hero] = nil
	for i = #self.live, 1, -1 do
		local g = self.live[i]
		if g.hero == hero then
			table.remove(self.live, i)
			g.bait.alive = false
			self.world.host.send("GadgetOver", { id = g.id })
		end
	end
end

-- the last monster fell, or everybody lost
function Skills.clear(self: Skills)
	for _, g in self.live do
		g.bait.alive = false
		self.world.host.send("GadgetOver", { id = g.id })
	end
	table.clear(self.live)
	table.clear(self.bumps)
	for _, slot in self.slots do
		slot.hit = nil
	end
end

return Skills
