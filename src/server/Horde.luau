--!strict
--!native
-- The monsters of one run: plain tables moved 20 times a second. No Humanoids, no parts.
-- Horde decides where monsters go and when they attack, Climb how they get up and down. RunService decides what a hit does.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Bosses = require(Shared.Bosses)
local GameConfig = require(Shared.GameConfig)
local Monsters = require(Shared.Monsters)
local Protocol = require(Shared.Protocol)
local Rigs = require(Shared.Rigs)
local BossMoves = require(script.Parent.BossMoves)
local Camp = require(script.Parent.Camp)
local Climb = require(script.Parent.Climb)

export type Enemy = Climb.Enemy
export type Target = Climb.Target
export type Host = Climb.Host

local STATE = Protocol.STATE
local CELL = 6
local STEER = 8
local GRIP = GameConfig.Climb.Grip
local CAMP = GameConfig.Camp
local CROWD = GameConfig.Crowd
local PLAYER = GameConfig.Player

local Horde = {}
Horde.__index = Horde

function Horde.new(host: Host)
	local self = setmetatable({
		host = host,
		list = {} :: { Enemy },
		byId = {} :: { [number]: Enemy },
		nextId = 0,
		bolts = {} :: { any },
		spawned = {} :: { Protocol.Spawned },
		holes = {} :: { any },
		hazards = {} :: { any }, -- what a boss has set going (BossMoves)
		climb = Climb.new(host),
		camp = Camp.new(),
		chasers = {} :: { [Target]: number }, -- regular monsters after each player
		hunts = {} :: { [Target]: number }, -- how often a big one went after them
		standing = 0, -- players monsters can go for
	}, Horde)
	host.heat = function(t)
		return self.camp:heat(t)
	end
	return self
end
export type Horde = typeof(Horde.new(nil :: any))

-- another arena: nothing of the old one is left, not even in the packets
function Horde.reset(self: Horde)
	for _, list in { self.list, self.byId, self.bolts, self.spawned, self.holes, self.hazards } :: { { [any]: any } } do
		table.clear(list)
	end
	self.climb = Climb.new(self.host)
	self.camp = Camp.new()
end

type Options = { small: boolean?, final: boolean?, hpScale: number?, most: number?, scale: number?, copy: boolean? } -- most: never more health than this

function Horde.spawn(self: Horde, model: string, x: number, z: number, opts: Options?): Enemy
	local m = Monsters.byName[model]
	if opts and opts.copy then
		m = Monsters.copyOf(m)
	end
	local rig = Rigs.models[model]
	local s = Monsters.stats(m, self.host.power)
	local o = opts or {}
	local scale = if o.scale then o.scale elseif o.small then 0.62 else 1
	if o.final and not o.scale then
		scale = Bosses.Size * (if m.tier == "elite" then Bosses.Guardian else 1)
	end
	local hp = s.hp * (o.hpScale or 1) * (if o.small then 0.4 else 1) * (if o.final and m.tier == "elite" then 2.6 else 1)
	hp = math.min(hp, o.most or math.huge)
	repeat
		self.nextId = self.nextId % 65000 + 1
	until not self.byId[self.nextId]
	local limit = self.host.layout.play + 4
	local e: Enemy = {
		id = self.nextId,
		kind = m.kind,
		monster = m,
		x = math.clamp(x, -limit, limit),
		y = 0,
		z = math.clamp(z, -limit, limit),
		hp = hp,
		maxHp = hp,
		speed = s.speed * (0.9 + math.random() * 0.2),
		damage = s.damage,
		gem = if o.small then 1 else s.gem,
		scale = scale,
		radius = math.min(rig.radius * 0.72, 8) * scale,
		height = rig.height * scale,
		state = STATE.Walk,
		kx = 0,
		kz = 0,
		slow = 0,
		slowUntil = 0,
		frozenUntil = 0,
		target = nil,
		retarget = 0,
		cooldown = 1 + math.random() * 2,
		action = nil,
		small = o.small == true,
		final = o.final == true,
		weight = if m.tier == "boss" then 0 elseif m.tier == "elite" then 0.15 elseif m.role == "tank" then 0.5 else 1,
		climbs = m.tier ~= "boss" and m.role ~= "flyer" and m.role ~= "leaper" and m.role ~= "shooter",
		at = 0,
		siege = nil,
		column = nil,
		settled = false,
		below = 0,
		thick = if m.tier == "elite" then 2 else 1,
		spill = false,
		vault = 0,
		round = 1,
		roundSince = 0,
		roundUntil = -1,
		since = 0,
		rest = 0,
		mind = nil,
		aiming = nil,
		mx = 0,
		mz = 0,
		vx = 0,
		vy = 0,
		vz = 0,
		fallAt = 0,
		fallFrom = 0,
		landed = 0,
		soft = false,
	}
	if m.role == "flyer" then
		e.y = 5
	end
	table.insert(self.list, e)
	self.byId[e.id] = e
	table.insert(self.spawned, { id = e.id, kind = e.kind, hp = e.maxHp, x = e.x, z = e.z, scale = scale })
	return e
end

-- comes back somewhere else on the floor
function Horde.move(self: Horde, e: Enemy, x: number, z: number)
	self.climb:forget(e)
	e.x, e.y, e.z = x, if e.monster.role == "flyer" then e.y else 0, z
	e.state = STATE.Walk
end

function Horde.remove(self: Horde, e: Enemy)
	self.climb:forget(e)
	e.rest = math.huge -- a pile may still have it on its list
	local i = table.find(self.list, e)
	if i then
		self.list[i] = self.list[#self.list]
		self.list[#self.list] = nil
	end
	self.byId[e.id] = nil
end

local function nearest(self: Horde, e: Enemy): Target?
	local best, bestD = nil, math.huge
	for _, t in self.host.targets do
		if t.alive then
			local d = (t.x - e.x) ^ 2 + (t.z - e.z) ^ 2
			if d < bestD then
				best, bestD = t, d
			end
		end
	end
	return best
end

-- how many run after whom, counted afresh every step
local function countChasers(self: Horde)
	table.clear(self.chasers)
	self.standing = 0
	for _, t in self.host.targets do
		if t.alive then
			self.standing += 1
			self.chasers[t] = 0
		end
	end
	for _, e in self.list do
		local t = e.target
		if t and self.chasers[t] and e.monster.tier == "regular" then
			self.chasers[t] += 1
		end
	end
end

-- elites and bosses take turns: everybody of the crew gets their attention
local function hunt(self: Horde, e: Enemy): Target?
	local now, prey = self.host.clock, e.prey
	if prey and not e.preyMet and (prey.x - e.x) ^ 2 + (prey.z - e.z) ^ 2 < CROWD.Met ^ 2 then
		e.preyMet, e.preyUntil = true, now + CROWD.Turn -- the walk over does not count, or it would pace up and down between two far apart
	end
	if prey and prey.alive and now < (e.preyUntil or 0) then
		return prey
	end
	local best, least, bestD = nil, math.huge, math.huge
	for _, t in self.host.targets do
		if t.alive and (t ~= prey or self.standing == 1) then
			local n, d = self.hunts[t] or 0, (t.x - e.x) ^ 2 + (t.z - e.z) ^ 2
			if n < least or n == least and d < bestD then
				best, least, bestD = t, n, d
			end
		end
	end
	if best then
		self.hunts[best] = (self.hunts[best] or 0) + 1
		e.prey, e.preyUntil, e.preyMet = best, now + CROWD.Walk, false
	end
	return best
end

-- the closest player, but a horde shares itself out: who has a crowd behind them already seems further away
local function choose(self: Horde, e: Enemy): Target?
	if self.standing <= 1 then
		return nearest(self, e)
	elseif e.monster.tier ~= "regular" then
		return hunt(self, e)
	end
	local fair = math.max(#self.list / self.standing, 1)
	local best, bestScore = nil, math.huge
	for _, t in self.host.targets do
		if t.alive then
			local d = math.sqrt((t.x - e.x) ^ 2 + (t.z - e.z) ^ 2)
			local score = d
			if d > CROWD.Close then
				score *= 1 - CROWD.Pull + CROWD.Pull * math.min((self.chasers[t] or 0) / fair, CROWD.Most)
				if t == e.target then
					score *= CROWD.Stay
				end
			else
				score *= 0.5
			end
			if score < bestScore then
				best, bestScore = t, score
			end
		end
	end
	if best and best ~= e.target then -- counts at once, so a whole group does not jump over together
		local before = e.target
		if before and self.chasers[before] then
			self.chasers[before] -= 1
		end
		self.chasers[best] = (self.chasers[best] or 0) + 1
	end
	return best
end

-- whom the next group is meant for: who has the least to do, out of these
function Horde.idlest(self: Horde, targets: { Target }): Target?
	local best, least = nil, math.huge
	for _, t in targets do
		local n = (self.chasers[t] or 0) + math.random() * 6 -- not always the same one
		if n < least then
			best, least = t, n
		end
	end
	return best
end

-- everyone inside a circle gets hurt, unless they are above `reach` or below `floor`
function Horde.blast(self: Horde, x: number, z: number, radius: number, reach: number, damage: number, floor: number?, boss: boolean?)
	if self.host.jolt then
		self.host.jolt(x, z, radius, floor or 0, reach, boss == true)
	end
	for _, t in self.host.targets do
		if t.alive and t.y < reach and t.y >= (floor or 0) and (t.x - x) ^ 2 + (t.z - z) ^ 2 < (radius + 1) ^ 2 then
			self.host.hurt(t, damage, boss)
		end
	end
end

function Horde.bolt(self: Horde, e: Enemy, dx: number, dy: number, dz: number, speed: number, y: number?, at: Target?)
	local b = {
		at = at, -- who it was meant for
		x = e.x + dx * e.radius,
		y = y or e.y + e.height * 0.6,
		z = e.z + dz * e.radius,
		dx = dx * speed,
		dy = dy * speed,
		dz = dz * speed,
		life = 4.5,
		damage = e.damage,
		boss = e.monster.tier == "boss",
		big = e.monster.tier ~= "regular",
		size = if e.monster.tier == "regular" then 1.6 else 2.6,
	}
	table.insert(self.bolts, b)
	self.host.send("Bolt", { x = b.x, y = b.y, z = b.z, dx = b.dx, dy = b.dy, dz = b.dz, life = b.life, size = b.size, kind = e.kind })
end

local function aim(e: Enemy, t: Target): (number, number, number, number)
	local dx, dy, dz = t.x - e.x, t.y + 2.5 - (e.y + e.height * 0.6), t.z - e.z
	local d = math.max(math.sqrt(dx * dx + dy * dy + dz * dz), 0.1)
	return dx / d, dy / d, dz / d, d
end

-- ATTACKS: each returns a function that runs every step until it says it is done ---------------------------------

local function windup(self: Horde, e: Enemy, seconds: number, after: () -> ())
	local ends = self.host.clock + seconds
	e.state = STATE.Attack
	e.action = function(_, _)
		if self.host.clock >= ends then
			e.state = STATE.Walk
			after()
			return true
		end
		return false
	end
end

local function slam(self: Horde, e: Enemy, x: number, z: number, radius: number, delay: number)
	local y = e.y
	self.host.send("Circle", { x = x, y = y, z = z, radius = radius, time = delay })
	windup(self, e, delay, function()
		self:blast(x, z, radius, y + 5, e.damage, y - 3, e.monster.tier == "boss")
		self.host.send("Boom", { x = x, y = y, z = z, radius = radius, kind = e.kind })
	end)
end

local function charge(self: Horde, e: Enemy, t: Target, delay: number, speed: number, seconds: number)
	local dx, dz = t.x - e.x, t.z - e.z
	local d = math.max(math.sqrt(dx * dx + dz * dz), 0.1)
	dx, dz = dx / d, dz / d
	local reach = speed * seconds
	self.host.send("Line", { x = e.x, y = e.y, z = e.z, x2 = e.x + dx * reach, z2 = e.z + dz * reach, width = e.radius * 2, time = delay })
	windup(self, e, delay, function()
		local ends = self.host.clock + seconds
		e.state = STATE.Charge
		e.action = function(_, dt)
			local limit = self.host.layout.play + 4
			e.x = math.clamp(e.x + dx * speed * dt, -limit, limit)
			e.z = math.clamp(e.z + dz * speed * dt, -limit, limit)
			if self.host.clock >= ends then
				e.state = STATE.Walk
				return true
			end
			return false
		end
	end)
end

local function leap(self: Horde, e: Enemy, t: Target)
	local started, seconds = self.host.clock, 0.85
	local fromX, fromY, fromZ = e.x, e.y, e.z
	local toX, y, toZ = self.climb:ahead(t, seconds)
	local toY = math.max(y - 0.2, 0)
	e.state = STATE.Charge
	self.host.send("Circle", { x = toX, z = toZ, radius = 4, time = seconds, y = toY })
	e.action = function(_, _)
		local k = math.min((self.host.clock - started) / seconds, 1)
		e.x = fromX + (toX - fromX) * k
		e.z = fromZ + (toZ - fromZ) * k
		e.y = fromY + (toY - fromY) * k + math.sin(k * math.pi) * 9
		if k >= 1 then
			e.y = toY
			e.state = STATE.Walk
			e.cooldown = 2.5 + math.random() * 1.5
			return true
		end
		return false
	end
end

-- somebody stayed up there too long: a pack jumps up from the crowd below and stays there to fight
local function pounceOne(self: Horde, e: Enemy, t: Target)
	local a = math.random() * math.pi * 2
	local off = math.random() * 4
	local fromX, fromY, fromZ = e.x, e.y, e.z
	local started, seconds = self.host.clock, CAMP.PounceTime * (0.9 + math.random() * 0.35)
	local x, y, z = self.climb:ahead(t, seconds) -- a moving platform is somewhere else by then
	local wayX, wayZ = math.cos(a) * off, math.sin(a) * off
	local toY = self.climb:supportAt(t.x + wayX, t.z + wayZ, t.y + 1)
	if toY < t.y - 2 then -- beside the edge
		wayX, wayZ = 0, 0
		toY = self.climb:supportAt(t.x, t.z, t.y + 1)
		if toY < t.y - 2 and self.camp:stands(t) then
			toY = t.y -- on something nobody can stay on but a hero: they leap at it all the same and fall off
		end
	end
	local toX, toZ = x + wayX, z + wayZ
	toY += y - t.y
	e.state = STATE.Leap
	self.host.send("Circle", { x = toX, y = toY, z = toZ, radius = CAMP.PounceRadius, time = seconds })
	e.action = function(_, _)
		local k = math.min((self.host.clock - started) / seconds, 1)
		e.x = fromX + (toX - fromX) * k
		e.z = fromZ + (toZ - fromZ) * k
		e.y = fromY + (toY - fromY) * k + math.sin(k * math.pi) * 10
		if k < 1 then
			return false
		end
		self:blast(toX, toZ, CAMP.PounceRadius, toY + 5, e.damage, math.max(toY - 3, 0))
		local h, surface = self.climb:supportAt(toX, toZ, toY + 1)
		if h < toY - 1 then -- it sank or moved away meanwhile
			self.climb:stepOff(e, 0, 0)
			return false
		end
		e.y, e.at, e.state = h, surface, STATE.Walk
		return true
	end
end

local function pounce(self: Horde)
	local camp = self.camp
	for _, t in self.host.targets do
		local count = if t.alive then camp:pounce(t, self.host.clock) else 0
		if count > 0 then
			local room, spare = self.climb:pack(t)
			count = math.min(count, room)
			for _, e in self.list do
				if count == 0 or spare == 0 then
					break
				end
				local near = (e.x - t.x) ^ 2 + (e.z - t.z) ^ 2 < CAMP.PounceRange ^ 2
				if near and e.climbs and e.monster.tier == "regular" and not e.action and not e.siege and e.at == 0 and e.state == STATE.Walk then
					pounceOne(self, e, t)
					count -= 1
					spare -= 1
				end
			end
			-- all shot already, or busy with the pile? Then they come out of the ground at its foot
			for _ = 1, count do
				local a = math.random() * math.pi * 2
				local d = CAMP.AmbushRing[1] + math.random() * (CAMP.AmbushRing[2] - CAMP.AmbushRing[1])
				local e = self.host.ambush and self.host.ambush(t.x + math.cos(a) * d, t.z + math.sin(a) * d)
				if e then
					pounceOne(self, e, t)
				end
			end
		end
	end
end

local function explode(self: Horde, e: Enemy)
	local radius = 8
	self.host.send("Circle", { x = e.x, y = e.y, z = e.z, radius = radius, time = 0.75 })
	windup(self, e, 0.75, function()
		self:blast(e.x, e.z, radius, e.y + 9, e.damage, e.y - 6)
		self.host.send("Boom", { x = e.x, y = e.y, z = e.z, radius = radius, kind = e.kind })
		e.hp = 0 -- gone without a gem
		e.gem = 0
	end)
end

BossMoves.setup({ windup = windup, slam = slam, charge = charge })

-- shots in the air for this player, and those about to be fired
local function shotsAt(self: Horde, t: Target): number
	local n = 0
	for _, b in self.bolts do
		n += if b.at == t then 1 else 0
	end
	for _, e in self.list do
		n += if e.aiming == t and e.action then 1 else 0
	end
	return n
end

local function decide(self: Horde, e: Enemy, t: Target, flat: number)
	local role = e.monster.role
	local above = t.y - e.y
	if role == "boss" or e.final then
		BossMoves.next(self, e, t)
	elseif role == "shooter" then
		if flat < 46 and shotsAt(self, t) >= (self.host.shots or GameConfig.Run.MaxShots) then
			e.cooldown = 0.5 + math.random() * 0.5 -- holds fire until some are gone
		elseif flat < 46 then
			local dx, dy, dz = aim(e, t)
			e.aiming = t
			windup(self, e, 0.45, function()
				e.aiming = nil
				if e.monster.tier == "elite" then
					for i = -2, 2 do
						local a = math.rad(i * 14)
						self:bolt(e, dx * math.cos(a) - dz * math.sin(a), dy, dx * math.sin(a) + dz * math.cos(a), 27, nil, t)
					end
				else
					self:bolt(e, dx, dy, dz, 27, nil, t)
				end
			end)
			e.cooldown = 2.4 + math.random()
		end
	elseif role == "charger" then
		if flat < 30 and above < 6 and above > -4 then
			charge(self, e, t, 0.75, 58, if e.monster.tier == "elite" then 0.8 else 0.55)
			e.cooldown = 3 + math.random()
		end
	elseif role == "leaper" then
		if flat < 27 then
			leap(self, e, t)
		end
	elseif role == "exploder" then
		if flat < 6.5 and above < 11 and above > -6 then
			explode(self, e)
		end
	elseif role == "slammer" then
		if flat < 13 and above < 6 and above > -4 then
			slam(self, e, e.x, e.z, 11 + e.radius * 0.5, 0.95)
			e.cooldown = 2.6
		end
	end
end

-- STEP ------------------------------------------------------------------------------------------------------------

local grid: { [number]: { Enemy } } = {} -- shared by all runs, every step fills it anew
local filled: { { Enemy } } = {} -- the cells with somebody in them

local function key(x: number, z: number): number
	return math.floor(x / CELL) * 4096 + math.floor(z / CELL)
end

local function fillGrid(list: { Enemy })
	for _, cell in filled do
		table.clear(cell)
	end
	table.clear(filled)
	for _, e in list do
		local k = key(e.x, e.z)
		local cell = grid[k]
		if not cell then
			cell = {}
			grid[k] = cell
		end
		if #cell == 0 then
			table.insert(filled, cell)
		end
		table.insert(cell, e)
	end
end

-- pushes monsters apart so a crowd looks like a crowd, not like one monster
local function separate(e: Enemy): (number, number)
	local px, pz, seen = 0, 0, 0
	local x, y, z, radius = e.x, e.y, e.z, e.radius
	local cx, cz = math.floor(x / CELL), math.floor(z / CELL)
	for ix = cx - 1, cx + 1 do
		for iz = cz - 1, cz + 1 do
			local cell = grid[ix * 4096 + iz]
			if cell then
				for _, o in cell do
					if o ~= e and math.abs(o.y - y) < 4 then
						local dx, dz = x - o.x, z - o.z
						local want = (radius + o.radius) * 0.85
						local d2 = dx * dx + dz * dz
						if d2 < want * want then
							local d = math.sqrt(d2) + 0.05
							local push = (want - d) / want
							px += dx / d * push
							pz += dz / d * push
							seen += 1
							if seen >= 6 then
								return px, pz
							end
						end
					end
				end
			end
		end
	end
	return px, pz
end

local function moveEnemy(self: Horde, e: Enemy, dt: number)
	local host, climb = self.host, self.climb
	local calm = dt * (host.calm or 1) -- slower while somebody picks up a team mate. What has begun already goes on as it was announced
	if e.kx ~= 0 or e.kz ~= 0 then
		if not e.siege then
			e.x += e.kx * dt
			e.z += e.kz * dt
		elseif math.abs(e.kx) + math.abs(e.kz) > GRIP then
			climb:tumble(e, math.clamp(e.kx / 30, -2, 2), math.clamp(e.kz / 30, -2, 2), 0)
		end
		local decay = math.max(1 - 9 * dt, 0)
		e.kx *= decay
		e.kz *= decay
		if math.abs(e.kx) + math.abs(e.kz) < 0.5 then
			e.kx, e.kz = 0, 0
		end
	end
	-- somebody in the middle of a jump lands first, nobody freezes in the air
	if host.clock < e.frozenUntil and e.state ~= STATE.Tumble and e.state ~= STATE.Leap and e.state ~= STATE.Charge then
		e.state = STATE.Frozen
		return
	elseif e.state == STATE.Frozen then
		e.state = STATE.Walk
	end
	if e.action then
		e.mx, e.mz = 0, 0
		local current = e.action
		if current(e, dt) and e.action == current then
			e.action = nil
		end
		if e.action ~= climb.falling then
			climb:stand(e)
		end
		return
	elseif e.siege then
		climb:move(e, calm, e.speed * (if host.clock < e.slowUntil then 1 - e.slow else 1))
		return
	end

	if e.mind then
		e.mind(e, calm)
		return
	end

	dt = calm
	e.retarget -= dt
	if e.retarget <= 0 or not e.target or not e.target.alive then
		e.target = choose(self, e)
		e.retarget = 0.6
	end
	local t = e.target
	if not t then
		return
	end
	local dx, dz = t.x - e.x, t.z - e.z
	local flat = math.max(math.sqrt(dx * dx + dz * dz), 0.01)
	e.cooldown -= dt
	if e.cooldown <= 0 then
		decide(self, e, t, flat)
		if e.action then
			return
		end
	end

	local role = e.monster.role
	local speed = e.speed * (if host.clock < e.slowUntil then 1 - e.slow else 1)
	local gx, gz = climb:goal(e, t)
	if gx and gz then
		dx, dz = gx - e.x, gz - e.z
		flat = math.max(math.sqrt(dx * dx + dz * dz), 0.01)
	end
	local wx, wz = dx / flat, dz / flat
	if role == "shooter" and flat < 24 then
		wx, wz = -wx, -wz -- too close, back off
		speed *= 0.7
	elseif role == "shooter" and flat < 34 then
		wx, wz = -wz * 0.6, wx * 0.6 -- circle around
	elseif flat < e.radius + 1 and (gx or t.y - e.y > 5) and role ~= "flyer" then
		-- the target is standing above: swarm around the foot of the platform
		local side = if e.id % 2 == 0 then 1 else -1
		wx, wz = -wz * side, wx * side
	end
	local px, pz = separate(e)
	-- turns into its new direction instead of snapping to it: a tight crowd flows and does not shiver
	local ease = math.min(STEER * dt, 1)
	e.mx += ((wx + px * 1.6) * speed - e.mx) * ease
	e.mz += ((wz + pz * 1.6) * speed - e.mz) * ease
	e.x += e.mx * dt
	e.z += e.mz * dt

	if role ~= "flyer" then
		climb:avoid(e, wx, wz, speed * 0.7 * dt)
	end
	local limit = self.host.layout.play + 4
	e.x = math.clamp(e.x, -limit, limit)
	e.z = math.clamp(e.z, -limit, limit)

	-- height
	if role == "flyer" then
		local want = math.clamp(if flat < 30 then t.y + 1 else 5, 3, 24)
		e.y += math.clamp(want - e.y, -14 * dt, 14 * dt)
	elseif role ~= "leaper" then
		climb:stand(e)
	elseif e.y > 0 and e.cooldown < 1.4 then
		e.y = math.max(e.y - 40 * dt, 0) -- drops off its platform again
	end
end

local function touch(self: Horde, e: Enemy)
	if e.state == STATE.Frozen or e.state == STATE.Tumble or e.state == STATE.Sleep then
		return
	end
	-- a climber only hurts who is level with it, so the edge is safe until it gets there
	local up = if e.state == STATE.Climb then 1 else e.height * 0.75
	for _, t in self.host.targets do
		if t.alive then
			local dx, dz = t.x - e.x, t.z - e.z
			local reach = e.radius + 1.3
			if dx * dx + dz * dz < reach * reach and t.y < e.y + up and t.y + 5 > e.y then
				self.host.hurt(t, e.damage * (if e.state == STATE.Charge then 1.4 else 1), e.monster.tier == "boss")
			end
		end
	end
end

local function stepBolts(self: Horde, dt: number)
	for i = #self.bolts, 1, -1 do
		local b = self.bolts[i]
		b.x += b.dx * dt
		b.y += b.dy * dt
		b.z += b.dz * dt
		b.life -= dt
		local gone = b.life <= 0
		if not gone then
			for _, t in self.host.targets do
				if t.alive and (t.x - b.x) ^ 2 + (t.y + 2.5 - b.y) ^ 2 + (t.z - b.z) ^ 2 < (b.size + 1.4) ^ 2 then
					self.host.hurt(t, b.damage, b.boss)
					if self.host.shot then
						self.host.shot(t.x, t.y, t.z, b.big) -- what they stand on gets its share
					end
					gone = true
					break
				end
			end
		end
		if not gone and self.host.shot then
			gone = self.host.shot(b.x, b.y, b.z, b.big)
		end
		if gone then
			table.remove(self.bolts, i)
		end
	end
end

-- a black hole drags monsters to its middle
function Horde.addHole(self: Horde, x: number, z: number, radius: number, seconds: number)
	table.insert(self.holes, { x = x, z = z, radius = radius, ends = self.host.clock + seconds })
end

local function stepHoles(self: Horde, dt: number)
	for i = #self.holes, 1, -1 do
		local h = self.holes[i]
		if self.host.clock > h.ends then
			table.remove(self.holes, i)
		else
			for _, e in self.list do
				local dx, dz = h.x - e.x, h.z - e.z
				local d = math.sqrt(dx * dx + dz * dz)
				if d < h.radius and d > 1.5 and e.weight > 0 then
					if e.siege and e.y > 1 then
						self.climb:tumble(e, 0, 0, 0)
					end
					local pull = 26 * dt * math.min(e.weight * 1.5, 1)
					e.x += dx / d * pull
					e.z += dz / d * pull
				end
			end
		end
	end
end

-- nobody gets near a hero who is down: a bubble grows round them and takes everybody along who stands in its way
local function shelter(self: Horde, dt: number)
	local limit = self.host.layout.play + 4
	for _, t in self.host.targets do
		local room = t.shelter
		if not room then
			continue
		end
		room = math.min(room + PLAYER.ShelterSpeed * dt, PLAYER.ReviveRange)
		t.shelter = room
		for _, e in self.list do
			local dx, dz = e.x - t.x, e.z - t.z
			local want = room + e.radius
			local d = math.sqrt(dx * dx + dz * dz)
			if d < want and e.y < t.y + 9 and e.y + e.height > t.y - 1 then
				if d < 0.1 then -- right on top: any way out will do
					dx, dz, d = math.cos(e.id), math.sin(e.id), 1
				end
				dx, dz = dx / d, dz / d
				if e.siege then
					self.climb:tumble(e, dx * 2, dz * 2, 0)
				end
				local x, z = t.x + dx * want, t.z + dz * want
				-- at the fence it goes along it
				if math.abs(x) > limit then
					x = math.sign(x) * limit
					local along = math.sqrt(math.max(want * want - (x - t.x) ^ 2, 0))
					z = t.z + (if dz < 0 then -along else along)
				end
				if math.abs(z) > limit then
					z = math.sign(z) * limit
					local along = math.sqrt(math.max(want * want - (z - t.z) ^ 2, 0))
					x = t.x + (if dx < 0 then -along else along)
					if math.abs(x) > limit then
						x = t.x + (if dx < 0 then along else -along)
					end
				end
				e.x, e.z = x, z
			end
		end
	end
end

function Horde.step(self: Horde, dt: number)
	fillGrid(self.list)
	countChasers(self)
	stepHoles(self, dt)
	BossMoves.step(self)
	self.camp:step(self.host.targets, dt, function(t, heat)
		if self.host.camped then
			self.host.camped(t, heat)
		end
	end, function(t)
		return self.climb:carried(t)
	end)
	self.climb:step()
	pounce(self)
	for _, e in self.list do
		moveEnemy(self, e, dt)
		touch(self, e)
	end
	shelter(self, dt)
	stepBolts(self, dt)
end

return Horde
