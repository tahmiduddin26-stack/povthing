--!strict
--!native
-- How monsters get up to players: living piles against platforms, nets, ramps, stepped landmarks, and falling down again.
-- Horde walks them around on the floor. As soon as somebody stands higher up, Climb plans the way (route), opens a siege
-- for every wall on it and gives monsters a slot in the pile. A slot only opens when the monsters under it are in place.
-- Shoot one out and everything above it tumbles. Numbers: GameConfig.Climb.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local GameConfig = require(Shared.GameConfig)
local Monsters = require(Shared.Monsters)
local Protocol = require(Shared.Protocol)

export type Target = {
	x: number,
	y: number,
	z: number,
	alive: boolean,
	key: any,
	shelter: number?, -- down: how wide the bubble round them is by now (Horde)
}
export type Host = {
	layout: Arena.Layout,
	planet: number, -- index in Worlds.list, piles grow faster on later planets
	power: number,
	clock: number,
	calm: number?, -- share of their speed monsters have while somebody picks up a team mate, nil = all of it
	plan: number, -- seconds of the plan so far, see RunService. How tough it is depends on this, not on the clock
	targets: { Target },
	shots: number?, -- so many in the air at once for one player, nil = Run.MaxShots
	send: (name: string, data: any) -> (),
	hurt: (target: Target, amount: number, boss: boolean?) -> (),
	dropOf: (id: number) -> number, -- how far a platform has sunk
	heat: ((target: Target) -> number)?, -- 0..1, how long it has been on that spot (Camp)
	ambush: ((x: number, z: number) -> Enemy?)?, -- one more monster, right there
	camped: ((target: Target, heat: number) -> ())?, -- it changed
	smash: (x: number, z: number, radius: number) -> (), -- the boss breaks platforms
	shot: ((x: number, y: number, z: number, big: boolean) -> boolean)?, -- a rock that breaks was in its way
	jolt: ((x: number, z: number, radius: number, low: number, high: number, boss: boolean) -> ())?, -- a slam or a landing, those rocks feel it
	summon: (count: number, x: number, z: number) -> (),
}
export type Enemy = {
	id: number,
	kind: number,
	monster: Monsters.Monster,
	x: number,
	y: number,
	z: number,
	hp: number,
	maxHp: number,
	speed: number,
	damage: number,
	gem: number,
	scale: number,
	radius: number,
	height: number,
	state: number,
	kx: number, -- knockback speed
	kz: number,
	slow: number,
	slowUntil: number,
	frozenUntil: number,
	target: Target?,
	retarget: number,
	prey: Target?, -- whom a big one is after for now (Horde)
	preyUntil: number?,
	preyMet: boolean?, -- it has reached them, the turn is running
	cooldown: number,
	action: ((e: Enemy, dt: number) -> boolean)?, -- a running attack or a fall, returns true when done
	small: boolean,
	final: boolean,
	weight: number,
	-- climbing
	climbs: boolean, -- flyers, leapers, shooters and bosses have their own ways
	at: number, -- the surface it stands on, 0 = the floor
	siege: Siege?,
	column: Column?,
	settled: boolean, -- part of the pile: others stand on it
	below: number, -- layers under it
	thick: number, -- layers it fills
	spill: boolean, -- on its way over the edge
	vault: number, -- 0 = no, then up to 1 while it pulls itself over the edge
	round: number, -- which way it walks round something solid, 1 or -1, since when and how long it remembers
	roundSince: number,
	roundUntil: number,
	since: number, -- clock it joined
	rest: number, -- does not climb again before this clock
	-- falling
	mind: ((e: Enemy, dt: number) -> ())?, -- moves it instead of the chase (server/Lairs)
	aiming: Target?, -- the player its next shot is for
	golden: boolean?, -- the jackpot of the run (server/Golden)
	mx: number, -- walking speed right now
	mz: number,
	vx: number,
	vy: number,
	vz: number,
	fallAt: number,
	fallFrom: number,
	landed: number,
	soft: boolean, -- just stepped off an edge
}
type Column = { ring: number, row: number, x: number, z: number, nx: number, nz: number, ok: boolean, stack: { Enemy }, height: number, coming: number }
type Route = { from: number, kind: "Pile" | "Ramp" | "Net" | "Step", feature: Arena.Feature?, cost: number }
type Siege = {
	to: number,
	route: Route,
	born: number,
	wanted: number, -- last clock somebody was up there
	heat: number, -- the longer they stay, the faster it goes
	opened: boolean,
	columns: { Column }, -- ROWS for every step around the wall
	rim: number, -- steps around the wall
	mounds: { number },
	crowd: { Enemy }, -- free monsters that want to go up here
	size: number,
	spillers: number,
	spare: number, -- how many of the crowd the pile can do without
	nextSpill: number,
	ceiling: number, -- layers the pile may reach right now
	limit: number, -- layers its shape allows
	side: number, -- slope along the wall and away from it, in layers
	slope: number,
	x: number,
	z: number, -- where the crowd waits
}
type Seen = { on: number, at: number, chain: { [number]: Siege } }

local C = GameConfig.Climb
local HOT = GameConfig.Camp.Climb
local STATE = Protocol.STATE
local ROWS = 5
local CELL = 16
local LAYER = C.Layer
-- slopes a pile can have, widest first: layers lost per step along the wall, and per step away from it.
-- The last ones are ladders of monsters: a few of them still get up a tall tower
local SHAPES = { { 1, 2 }, { 2, 2 }, { 2, 3 }, { 3, 3 }, { 4, 4 }, { 6, 6 }, { 9, 9 } }
local THIN = SHAPES[#SHAPES]

type Barrier = { x: number, z: number, hx: number, hz: number, c: number, s: number, top: number } -- turned by cos, sin

local Climb = {}
Climb.__index = Climb

local function key(x: number, z: number): number
	return math.floor(x / CELL) * 4096 + math.floor(z / CELL)
end

local function moves(p: Arena.Platform): boolean
	return p.travel > 0 or p.kind == "Mover" or p.kind == "Lift" or p.kind == "Orbit"
end

local function layersFor(rise: number): number
	return math.max(math.ceil((rise - C.Reach) / LAYER), 0)
end

-- how many monsters a pile of `top` layers takes
local function sizeOf(top: number, side: number, slope: number): number
	local n = 0
	for ring = -top, top do
		for row = 0, ROWS - 1 do
			n += math.max(top - math.abs(ring) * side - row * slope, 0)
		end
	end
	return n
end

function Climb.new(host: Host)
	local k = math.clamp(((host.planet or 1) - 1) / 24, 0, 1) ^ C.Curve
	local function at(pair: { number }): number
		return pair[1] + (pair[2] - pair[1]) * k
	end
	local platforms = table.clone(host.layout.platforms)
	for _, p in host.layout.perches do
		table.insert(platforms, p) -- their ids go on from there
	end
	local self = setmetatable({
		host = host,
		platforms = platforms, -- with the tops of walls and centrepieces
		perched = #host.layout.platforms, -- the surfaces after this one are those
		delay = at(C.StartDelay),
		rate = at(C.LayersPerSecond),
		speed = at(C.Speed),
		share = at(C.Share),
		most = at(C.MaxPile),
		gap = at(C.SpillGap),
		grid = {} :: { [number]: { number } },
		barriers = {} :: { [number]: { Barrier } }, -- by the same cells: walls and the solid parts of the centrepiece
		movers = {} :: { number },
		px = {} :: { number }, -- where every platform is right now
		py = {} :: { number }, -- height of its top
		pz = {} :: { number },
		dx = {} :: { [number]: number }, -- how far the moving ones went this step
		dz = {} :: { [number]: number },
		ramps = {} :: { [number]: Arena.Feature }, -- surfaces after the platforms and perches
		routes = {} :: { [number]: Route },
		sieges = {} :: { [number]: Siege },
		seen = {} :: { [Target]: Seen },
		standing = {} :: { [number]: number }, -- monsters on every surface
		counted = {} :: { [number]: number },
		refreshAt = 0,
		falling = nil :: any,
	}, Climb)
	self.falling = function(e: Enemy, dt: number): boolean
		return self:fallStep(e, dt)
	end
	self:survey()
	return self
end
export type Climb = typeof(Climb.new(nil :: any))

-- THE MAP (once) ----------------------------------------------------------------------------------------------------

-- is there something solid at this point, higher than the ground a pile would stand on?
local function solidAt(self: Climb, x: number, z: number, floor: number): boolean
	local cell = self.barriers[key(x, z)]
	if cell then
		for _, b in cell do
			local dx, dz = x - b.x, z - b.z
			if b.top > floor + 1 and math.abs(dx * b.c + dz * b.s) < b.hx and math.abs(dz * b.c - dx * b.s) < b.hz then
				return true
			end
		end
	end
	return false
end

local function columnsOf(self: Climb, to: number, from: number): ({ Column }, number)
	local p = self.platforms[to]
	local spots = {}
	local function side(ax: number, az: number, bx: number, bz: number, nx: number, nz: number)
		local n = math.max(math.floor(math.sqrt((bx - ax) ^ 2 + (bz - az) ^ 2) / C.Width), 1)
		for i = 1, n do
			local t = (i - 0.5) / n
			table.insert(spots, { ax + (bx - ax) * t, az + (bz - az) * t, nx, nz })
		end
		table.insert(spots, { bx, bz, (nx - nz) * 0.71, (nz + nx) * 0.71 }) -- the corner at the end
	end
	local hx, hz = p.half, p.halfZ
	side(hx, -hz, hx, hz, 1, 0)
	side(hx, hz, -hx, hz, 0, 1)
	side(-hx, hz, -hx, -hz, -1, 0)
	side(-hx, -hz, hx, -hz, 0, -1)
	local list: { Column } = {}
	local floor = if from == 0 then 0 else self.py[from]
	local perch = to > self.perched -- a platform is reckoned with as if there were no perches: it had its ways up before them
	for ring, s in spots do
		for row = 0, ROWS - 1 do
			local out = 1.2 + row * C.Depth
			local x, z = s[1] + s[3] * out, s[2] + s[4] * out
			local ok = moves(p)
			if not ok then
				local under = self:supportAt(p.x + x, p.z + z, p.top - 0.8, to, not perch)
				ok = math.abs(under - floor) < 0.6
					and not (perch and solidAt(self, p.x + x, p.z + z, floor))
					and math.max(math.abs(p.x + x), math.abs(p.z + z)) < self.host.layout.play + 4
			end
			local inner = list[#list]
			if row > 0 and not inner.ok then
				ok = false
			end
			table.insert(list, { ring = ring, row = row, x = x, z = z, nx = s[3], nz = s[4], ok = ok, stack = {}, height = 0, coming = 0 })
		end
	end
	return list, #spots
end

local function rampPoint(f: Arena.Feature, x: number, z: number): (number, number)
	local ax, az = f.b.X - f.a.X, f.b.Z - f.a.Z
	local long = math.max(math.sqrt(ax * ax + az * az), 0.1)
	ax, az = ax / long, az / long
	local along = (x - f.a.X) * ax + (z - f.a.Z) * az
	return along / long, math.abs((x - f.a.X) * az - (z - f.a.Z) * ax)
end

local function mapBarriers(self: Climb)
	local function insert(b: Barrier)
		local ex, ez = b.hx * math.abs(b.c) + b.hz * math.abs(b.s) + 5, b.hx * math.abs(b.s) + b.hz * math.abs(b.c) + 5
		for gx = math.floor((b.x - ex) / CELL), math.floor((b.x + ex) / CELL) do
			for gz = math.floor((b.z - ez) / CELL), math.floor((b.z + ez) / CELL) do
				local k = gx * 4096 + gz
				self.barriers[k] = self.barriers[k] or {}
				table.insert(self.barriers[k], b)
			end
		end
	end
	for _, b in self.host.layout.scenery do
		if b.bottom < 4 then -- they fit under everything higher
			insert({ x = b.x, z = b.z, hx = b.half, hz = b.halfZ, c = 1, s = 0, top = b.top })
		end
	end
	for _, f in self.host.layout.features do
		if f.kind == "Wall" then
			local dx, dz = f.b.X - f.a.X, f.b.Z - f.a.Z
			local long = math.max(math.sqrt(dx * dx + dz * dz), 0.1)
			insert({ x = (f.a.X + f.b.X) / 2, z = (f.a.Z + f.b.Z) / 2, hx = long / 2, hz = 1, c = dx / long, s = dz / long, top = f.height })
		end
	end
end

-- finds the cheapest way up to every platform: over lower steps, ramps and nets when there are any
function Climb.survey(self: Climb)
	mapBarriers(self)
	local platforms = self.platforms
	for i, p in platforms do
		self.px[i], self.py[i], self.pz[i] = p.x, p.top, p.z
		if moves(p) then
			table.insert(self.movers, i)
			self.dx[i], self.dz[i] = 0, 0
		elseif p.kind ~= "Cannon" and p.kind ~= "Bouncer" then
			for gx = math.floor((p.x - p.half - 5) / CELL), math.floor((p.x + p.half + 5) / CELL) do
				for gz = math.floor((p.z - p.halfZ - 5) / CELL), math.floor((p.z + p.halfZ + 5) / CELL) do
					local k = gx * 4096 + gz
					self.grid[k] = self.grid[k] or {}
					table.insert(self.grid[k], i)
				end
			end
		end
	end

	local routes = self.routes
	local changed = false
	local function try(to: number, from: number, kind: any, cost: number, feature: Arena.Feature?)
		local before = if from == 0 then 0 elseif routes[from] then routes[from].cost else math.huge
		if before + cost < (if routes[to] then routes[to].cost else math.huge) - 0.01 then
			routes[to] = { from = from, kind = kind, feature = feature, cost = before + cost }
			changed = true
		end
	end
	local function price(rise: number): number
		local n = layersFor(rise)
		return if n == 0 then 0.5 + rise * 0.1 else 1.5 + n * 0.6 + n * n * 0.25 -- two low steps beat a high one
	end

	local edges = {} :: { { any } }
	local steps = {}
	for i, p in platforms do
		if p.kind == "Solid" or p.kind == "Rock" or i > self.perched then
			table.insert(steps, i)
		end
	end
	for i, p in platforms do
		if p.kind == "Cannon" or p.kind == "Bouncer" then
			continue
		end
		local crowded = false -- a step close by can be in the way, or a way up
		for _, s in steps do
			local q = platforms[s]
			if
				s ~= i
				and (i > self.perched or s <= self.perched)
				and math.abs(q.x - p.x) < q.half + p.half + 3
				and math.abs(q.z - p.z) < q.halfZ + p.halfZ + 3
			then
				crowded = true
				if q.top < p.top - 0.5 and not moves(p) then
					for _, c in (columnsOf(self, i, s)) do
						if c.ok then
							table.insert(edges, { i, s, "Pile", price(p.top - q.top) })
							break
						end
					end
				end
			end
		end
		local open = 0
		if crowded and not moves(p) then
			for _, c in (columnsOf(self, i, 0)) do
				open += if c.ok and c.row < 2 then 1 else 0
			end
		end
		if not crowded or open >= 2 then
			table.insert(edges, { i, 0, "Pile", price(p.top) })
		end
	end
	for _, f in self.host.layout.features do
		if f.kind == "Ramp" then
			local id = #platforms + f.id
			self.ramps[id] = f
			local _, from = self:supportAt(f.a.X, f.a.Z, f.a.Y + 1, nil, true)
			local dx, dz = f.b.X - f.a.X, f.b.Z - f.a.Z
			local long = math.max(math.sqrt(dx * dx + dz * dz), 0.1)
			local h, to = self:supportAt(f.b.X + dx / long * 2.5, f.b.Z + dz / long * 2.5, f.b.Y + 1.6, nil, true)
			table.insert(edges, { id, from, "Ramp", 0.5 + long / 12, f })
			if to ~= 0 and math.abs(h - f.b.Y) < 2.5 then
				table.insert(edges, { to, id, "Step", 0.1, f })
			end
		elseif f.kind == "Net" then
			local dx, dz = f.b.X - f.a.X, f.b.Z - f.a.Z
			local long = math.max(math.sqrt(dx * dx + dz * dz), 0.1)
			local mx, mz = (f.a.X + f.b.X) / 2, (f.a.Z + f.b.Z) / 2
			for way = -1, 1, 2 do
				local nx, nz = -dz / long * way, dx / long * way
				local h, to = self:supportAt(mx + nx * 3, mz + nz * 3, f.a.Y + f.height + 1.5, nil, true)
				local _, from = self:supportAt(mx - nx * 2, mz - nz * 2, f.a.Y + 1.5, nil, true)
				if to ~= 0 and h > f.a.Y + 2 then
					table.insert(edges, { to, from, "Net", 1.5 + f.height / 7, f })
				end
			end
		end
	end
	repeat
		changed = false
		for _, d in edges do
			try(d[1], d[2], d[3], d[4], d[5])
		end
	until not changed
end

-- the highest surface under a point that is not above `y`. plain: platforms and ramps only
function Climb.supportAt(self: Climb, x: number, z: number, y: number, skip: number?, plain: boolean?): (number, number)
	local best, surface = 0, 0
	local function look(i: number)
		local top = self.py[i]
		if top > best and top <= y and i ~= skip and not (plain and i > self.perched) then
			local p = self.platforms[i]
			if math.abs(x - self.px[i]) <= p.half + 0.3 and math.abs(z - self.pz[i]) <= p.halfZ + 0.3 then
				best, surface = top, i
			end
		end
	end
	local cell = self.grid[key(x, z)]
	if cell then
		for _, i in cell do
			look(i)
		end
	end
	for _, i in self.movers do
		look(i)
	end
	for id, f in self.ramps do
		local u, off = rampPoint(f, x, z)
		if u >= 0 and u <= 1 and off < f.half then
			local h = f.a.Y + (f.b.Y - f.a.Y) * u
			if h > best and h <= y then
				best, surface = h, id
			end
		end
	end
	return best, surface
end

-- FALLING -------------------------------------------------------------------------------------------------------------

local function release(self: Climb, e: Enemy)
	local s, c = e.siege, e.column
	if s and c then
		if e.settled then
			local i = table.find(c.stack, e)
			if i then
				-- whoever stood on it falls, and so does the row behind that leaned on this one
				for j = #c.stack, i, -1 do
					local m = c.stack[j]
					c.stack[j] = nil
					c.height -= m.thick
					s.size -= 1
					m.siege, m.column, m.settled = nil, nil, false
					if j > i then
						s.ceiling = math.max(s.ceiling - C.Setback, 1) -- every fall buys time
						self:tumble(m, c.nx, c.nz, (j - i) * 0.07)
					end
				end
				local base = (c.ring - 1) * ROWS
				for row = c.row - 1, 0, -1 do
					local inner, outer = s.columns[base + row + 1], s.columns[base + row + 2]
					local top = inner.stack[#inner.stack]
					if not top or inner.height <= outer.height + s.slope + 1 then
						break
					end
					self:tumble(top, c.nx, c.nz, 0.1) -- comes back here for that column
				end
			end
		else
			c.coming -= if e.spill then 0 else e.thick
		end
	end
	if s and e.spill then
		s.spillers -= 1
	end
	e.siege, e.column, e.settled, e.spill, e.vault = nil, nil, false, false, 0
end

-- it is gone, or something else moves it from now on
function Climb.forget(self: Climb, e: Enemy)
	release(self, e)
	e.at = 0
end

-- loses its grip and falls, away from the wall
function Climb.tumble(self: Climb, e: Enemy, nx: number, nz: number, wait: number)
	release(self, e)
	local out = 5 + math.random() * 7
	e.vx = nx * out + math.random() * 6 - 3
	e.vz = nz * out + math.random() * 6 - 3
	e.vy = 5 + math.random() * 9
	e.fallAt = self.host.clock + wait * (0.6 + math.random() * 0.8)
	e.fallFrom = e.y
	e.landed = 0
	e.soft = false
	e.at = 0
	e.state = STATE.Tumble
	e.action = self.falling
end

-- walks off an edge
function Climb.stepOff(self: Climb, e: Enemy, vx: number, vz: number)
	release(self, e)
	e.vx, e.vy, e.vz = vx, 0, vz
	e.fallAt, e.landed, e.fallFrom = 0, 0, e.y
	e.soft = true
	e.at = 0
	e.action = self.falling
end

function Climb.fallStep(self: Climb, e: Enemy, dt: number): boolean
	local clock = self.host.clock
	if clock < e.fallAt then
		return false
	elseif e.landed > 0 then
		if e.at ~= 0 then
			e.y = self:heightOf(e)
		end
		if clock < e.landed then
			return false
		end
		e.state = STATE.Walk
		return true
	end
	local before = e.y
	e.vy -= 110 * dt
	e.x += e.vx * dt
	e.z += e.vz * dt
	e.y += e.vy * dt
	if e.vy > 0 then
		return false
	end
	local h, surface = self:supportAt(e.x, e.z, before + 0.1)
	if e.y > h then
		return false
	end
	e.y, e.at = h, surface
	if e.soft then
		e.state = STATE.Walk
		return true
	end
	if e.vy < -38 and e.monster.tier == "regular" then
		e.vy *= -0.3 -- one bounce
		return false
	end
	if e.monster.tier == "regular" then
		local hurt = e.maxHp * C.FallDamage * math.max(e.fallFrom - h, 0) / 10
		e.hp = math.max(e.hp - hurt, math.min(e.hp, e.maxHp * 0.1)) -- weakens, never kills: that is the players' job
	end
	e.landed = clock + C.Stun * (0.7 + math.random() * 0.6)
	e.rest = e.landed + 0.4
	return false
end

local function collapse(self: Climb, s: Siege)
	self.sieges[s.to] = nil
	for _, c in s.columns do
		for i = #c.stack, 1, -1 do
			self:tumble(c.stack[i], c.nx, c.nz, (s.ceiling - i) * 0.05)
		end
	end
	-- climbers on their way notice by themselves: their siege is no longer in the list
end

-- SIEGES --------------------------------------------------------------------------------------------------------------

local function newSiege(self: Climb, to: number, route: Route): Siege
	local columns, rim = {}, 0
	if route.kind == "Pile" then
		columns, rim = columnsOf(self, to, route.from)
	end
	local clock = self.host.clock
	return {
		to = to,
		route = route,
		born = clock,
		wanted = clock,
		heat = 0,
		opened = false,
		columns = columns,
		rim = rim,
		mounds = {},
		crowd = {},
		size = 0,
		spillers = 0,
		spare = 0,
		nextSpill = 0,
		ceiling = 1,
		limit = 1,
		side = 2,
		slope = 2,
		x = 0,
		z = 0,
	}
end

local function floorOf(self: Climb, s: Siege): number
	return if s.route.from == 0 then 0 else self.py[s.route.from] or 0
end

local function around(s: Siege, a: number, b: number): number
	local d = math.abs(a - b)
	return math.min(d, s.rim - d)
end

-- the pile starts where the crowd is, rather on the side the camera sees
local function place(self: Climb, s: Siege)
	local px, pz = self.px[s.to], self.pz[s.to]
	local dx, dz = 0, 0
	for _, e in s.crowd do
		local x, z = e.x - px, e.z - pz
		local d = math.sqrt(x * x + z * z) + 1
		dx += x / d
		dz += z / d
	end
	local n = math.max(#s.crowd, 1)
	dx, dz = dx / n, dz / n + 0.25
	local function best(away: number?): number
		local pick, most = 0, -math.huge
		for i = 1, s.rim do
			local c = s.columns[(i - 1) * ROWS + 1]
			local d = math.sqrt(c.x * c.x + c.z * c.z)
			local score = (c.x * dx + c.z * dz) / d + (if c.nx * c.nz == 0 then 0.15 else 0) + (if s.columns[(i - 1) * ROWS + 2].ok then 0.6 else 0)
			if away then
				score = around(s, i, away)
			end
			if c.ok and score > most then
				pick, most = i, score
			end
		end
		return pick
	end
	local first = best()
	if first == 0 then
		return
	end
	s.mounds = { first }
	local need = layersFor(self.py[s.to] - floorOf(self, s))
	if #s.crowd >= C.SecondMound and s.rim >= 12 and sizeOf(need, 2, 2) <= math.min(#s.crowd * self.share, self.most) / 2 then
		local second = best(first)
		if around(s, first, second) >= 6 then
			table.insert(s.mounds, second)
		end
	end
	s.opened = true
	local c = s.columns[(first - 1) * ROWS + 1]
	self.host.send("Siege", { x = px + c.x, y = floorOf(self, s), z = pz + c.z, id = s.to })
end

-- layers a column may hold right now: the shape of the pile, what the row in front of it carries, and the time
local function roomIn(s: Siege, c: Column): number
	local best = 0
	for _, m in s.mounds do
		best = math.max(best, s.limit - around(s, c.ring, m) * s.side - c.row * s.slope)
	end
	local outer = if c.row < ROWS - 1 then s.columns[(c.ring - 1) * ROWS + c.row + 2] else nil
	if outer and outer.ok then
		best = math.min(best, outer.height + s.slope)
	end
	return math.floor(math.min(best, s.ceiling) + 0.001)
end

local function join(self: Climb, s: Siege, c: Column, e: Enemy, spill: boolean)
	e.siege, e.column, e.settled, e.spill, e.vault = s, c, false, spill, 0
	e.since = self.host.clock
	if spill then
		s.spillers += 1
	else
		c.coming += e.thick
	end
end

-- the closest free monster for a place in the pile. Big ones belong at the bottom.
local function pick(self: Climb, s: Siege, c: Column): Enemy?
	local x, z = self.px[s.to] + c.x, self.pz[s.to] + c.z
	local best, bestD, at = nil, math.huge, 0
	for i, e in s.crowd do
		local d = math.sqrt((e.x - x) ^ 2 + (e.z - z) ^ 2)
		if e.weight < 1 then
			if c.height > 0 or c.coming > 0 then
				d += if e.thick > 1 then 1000 else 25
			else
				d -= 12
			end
		end
		if d < bestD then
			best, bestD, at = e, d, i
		end
	end
	if not best or bestD > 500 then
		return nil
	end
	s.crowd[at] = s.crowd[#s.crowd]
	s.crowd[#s.crowd] = nil
	return best
end

-- how many monsters fit on top
local function roomOn(p: Arena.Platform): number
	return math.max(math.floor(p.half * p.halfZ * 4 / C.TopSpace), C.TopLeast)
end

local open: { Column } = {}
local rank: { [Column]: number } = {}

local function refresh(self: Climb, s: Siege, dt: number)
	local clock = self.host.clock
	local crew = s.crowd
	for i = #crew, 1, -1 do
		local e = crew[i]
		if e.rest > clock or e.action or e.siege then -- shot or thrown since it signed up
			crew[i] = crew[#crew]
			crew[#crew] = nil
		end
	end
	local platform = self.platforms[s.to]
	if not s.opened then
		if clock - s.born >= self.delay and #s.crowd > 0 then
			place(self, s)
		end
		if not s.opened then
			return
		end
	end
	local need = layersFor(self.py[s.to] - floorOf(self, s))
	local total = s.size + #s.crowd
	s.spare = total - math.ceil(sizeOf(need, THIN[1], THIN[2]) / self.share) - 2

	-- the widest pile this crowd is enough for. A small crowd makes a small pile that does not get all the way up.
	local budget = math.min(total * math.min(self.share + s.heat * C.ShareHot, 0.95), self.most) / #s.mounds
	local top = need
	while top > 1 and sizeOf(top, THIN[1], THIN[2]) > budget do
		top -= 1
	end
	s.limit = top
	s.side, s.slope = THIN[1], THIN[2]
	for _, shape in SHAPES do
		if sizeOf(top, shape[1], shape[2]) <= budget then
			s.side, s.slope = shape[1], shape[2]
			break
		end
	end

	-- slow at first, then faster with every monster in the crowd. Never far ahead of what really stands there.
	local peak = 0
	for i = 1, #s.columns, ROWS do
		peak = math.max(peak, s.columns[i].height)
	end
	local warm = 0.7 + 0.3 * math.min((clock - s.born - self.delay) / 2.5, 1)
	local crowd = math.clamp(0.75 + total / 160, 0.75, 1.6)
	s.ceiling = math.clamp(s.ceiling + self.rate * warm * crowd * (1 + s.heat * HOT) * dt, 1, math.min(peak + 1.6, math.max(top, 1)))

	if need > 0 then
		table.clear(open)
		for _, c in s.columns do
			if c.ok and c.height + c.coming < roomIn(s, c) then
				local ring = math.huge
				for _, m in s.mounds do
					ring = math.min(ring, around(s, c.ring, m))
				end
				rank[c] = c.height + c.coming + (ring + c.row) * 0.35
				table.insert(open, c)
			end
		end
		table.sort(open, function(a, b)
			return rank[a] < rank[b]
		end)
		for i = 1, math.min(#open, 16) do
			local e = pick(self, s, open[i])
			if not e then
				break
			end
			join(self, s, open[i], e, false)
		end
		table.clear(rank)
	end

	-- over the edge
	local limit = roomOn(platform) + 2 -- leaping packs leave these two places to the climbers
	local free = math.min(limit - (self.standing[s.to] or 0), (4 + 4 * s.heat) * #s.mounds) - s.spillers
	for _, m in s.mounds do
		local c = s.columns[(m - 1) * ROWS + 1]
		if need == 0 or c.height >= need - 1 then
			local e = if free > 0 then table.remove(s.crowd) else nil
			if e then
				free -= 1
				if need == 0 then -- low enough to pull itself up anywhere
					local bestD = math.huge
					for i = 1, #s.columns, ROWS do
						local o = s.columns[i]
						local d = (self.px[s.to] + o.x - e.x) ^ 2 + (self.pz[s.to] + o.z - e.z) ^ 2
						if o.ok and d < bestD then
							c, bestD = o, d
						end
					end
				end
				join(self, s, c, e, true)
			elseif free > 0 and c.height >= need and s.spillers == 0 and clock > s.nextSpill + 1.5 and #c.stack > 0 then
				-- nobody left on the floor: the highest one goes over
				local last = c.stack[#c.stack]
				release(self, last)
				join(self, s, c, last, true)
			end
		end
	end
	local foot = s.columns[(s.mounds[1] - 1) * ROWS + 1]
	s.x = self.px[s.to] + foot.x + foot.nx * 9
	s.z = self.pz[s.to] + foot.z + foot.nz * 9
end

-- where a target stands. Jumping on the spot counts as standing.
local function locate(self: Climb, t: Target, seen: Seen)
	local clock = self.host.clock
	local h, surface = self:supportAt(t.x, t.z, t.y + 1)
	if surface ~= 0 and self.ramps[surface] == nil and self.host.dropOf(surface) > 0.6 then
		surface = 0
	end
	if t.y - h < 1.5 then
		seen.on, seen.at = surface, clock
	elseif surface == seen.on then
		seen.at = clock
	elseif clock - seen.at > C.Forget then
		seen.on = 0
	end
	if seen.on ~= 0 and self.ramps[seen.on] == nil and self.host.dropOf(seen.on) > 0.6 then
		seen.on = 0
	end
end

-- once per tick, before the monsters move
function Climb.step(self: Climb)
	local clock = self.host.clock
	local platforms = self.platforms
	for i, p in platforms do
		if (p.hold > 0 or p.brittle) and not self.dx[i] then
			self.py[i] = p.top - self.host.dropOf(i)
		end
	end
	for _, i in self.movers do
		local p = platforms[i]
		local x, y, z = Arena.place(p, clock)
		self.dx[i], self.dz[i] = x - self.px[i], z - self.pz[i]
		self.px[i], self.pz[i] = x, z
		self.py[i] = p.top + y - self.host.dropOf(i)
	end
	self.standing, self.counted = self.counted, self.standing
	table.clear(self.counted)

	for _, t in self.host.targets do
		local seen = self.seen[t]
		if not seen then
			seen = { on = 0, at = clock, chain = {} }
			self.seen[t] = seen
		end
		table.clear(seen.chain)
		if not t.alive then
			seen.on = 0
			continue
		end
		locate(self, t, seen)
		local to = seen.on
		local heat = if self.host.heat then self.host.heat(t) else 0
		for _ = 1, 16 do
			local route = self.routes[to]
			if to == 0 or not route then
				break
			end
			local s = self.sieges[to]
			if not s then
				s = newSiege(self, to, route)
				self.sieges[to] = s
			end
			s.heat = if s.wanted == clock then math.max(s.heat, heat) else heat
			s.wanted = clock
			seen.chain[route.from] = s
			to = route.from
		end
	end

	local due = clock >= self.refreshAt
	if due then
		self.refreshAt = clock + 0.15
	end
	for _, s in self.sieges do
		if clock - s.wanted > 0.05 then
			collapse(self, s)
		elseif due and s.route.kind == "Pile" then
			refresh(self, s, 0.15)
		end
		table.clear(s.crowd)
	end
end

-- WALKING ---------------------------------------------------------------------------------------------------------------

function Climb.heightOf(self: Climb, e: Enemy): number
	local ramp = self.ramps[e.at]
	if ramp then
		local u = rampPoint(ramp, e.x, e.z)
		return ramp.a.Y + (ramp.b.Y - ramp.a.Y) * math.clamp(u, 0, 1)
	end
	return math.max(self.py[e.at] or 0, 0)
end

-- the surface a player stands on, 0 = the floor or something nobody can climb
function Climb.under(self: Climb, t: Target): number
	local seen = self.seen[t]
	return if seen then seen.on else 0
end

-- For a pack that leaps at this target: how many fit up there, and how many of the crowd the pile can do without
function Climb.pack(self: Climb, t: Target): (number, number)
	local on = self:under(t)
	local p, s = self.platforms[on], self.sieges[on]
	return if p then math.max(roomOn(p) - (self.standing[on] or 0), 1) else math.huge, if s and s.route.kind == "Pile" then math.max(s.spare, 0) else math.huge
end

-- how far that surface went in the last step
function Climb.carried(self: Climb, t: Target): (number, number)
	local on = self:under(t)
	return self.dx[on] or 0, self.dz[on] or 0
end

-- Where a target will be after so many seconds when it stays where it is: a moving platform takes it along
function Climb.ahead(self: Climb, t: Target, seconds: number): (number, number, number)
	local on = self:under(t)
	if not self.dx[on] then
		return t.x, t.y, t.z
	end
	local p, clock = self.platforms[on], self.host.clock
	local x0, y0, z0 = Arena.place(p, clock)
	local x1, y1, z1 = Arena.place(p, clock + seconds)
	return t.x + x1 - x0, t.y + y1 - y0, t.z + z1 - z0
end

-- is it as high up as its target?
function Climb.level(self: Climb, e: Enemy, t: Target): boolean
	local seen = self.seen[t]
	return seen ~= nil and seen.on == e.at
end

-- where a monster should go to get up to its target. Nil = straight on.
function Climb.goal(self: Climb, e: Enemy, t: Target): (number?, number?)
	local seen = self.seen[t]
	local s = seen and seen.chain[e.at]
	if not s or not e.climbs then
		return nil, nil
	end
	local kind, f = s.route.kind, s.route.feature
	if kind == "Pile" then
		local px, pz = self.px[s.to], self.pz[s.to]
		if self.host.clock >= e.rest and (e.x - px) ^ 2 + (e.z - pz) ^ 2 < C.Range ^ 2 then
			table.insert(s.crowd, e)
		end
		if s.opened and #s.columns > 0 then
			return s.x, s.z
		end
		return px, pz
	end
	if not f then
		return nil, nil
	end
	if kind == "Ramp" then
		if (e.x - f.a.X) ^ 2 + (e.z - f.a.Z) ^ 2 < math.min(f.half, 5) ^ 2 then
			e.at = s.to
		end
		return f.a.X, f.a.Z
	elseif kind == "Step" then
		local dx, dz = f.b.X - f.a.X, f.b.Z - f.a.Z
		return f.b.X + dx * 0.3, f.b.Z + dz * 0.3
	end
	-- a net: straight up from where it reaches it, once the warning time is over
	local dx, dz = f.b.X - f.a.X, f.b.Z - f.a.Z
	local u = math.clamp(((e.x - f.a.X) * dx + (e.z - f.a.Z) * dz) / math.max(dx * dx + dz * dz, 0.1), 0.1, 0.9)
	local x, z = f.a.X + dx * u, f.a.Z + dz * u
	if (e.x - x) ^ 2 + (e.z - z) ^ 2 < 3 and self.host.clock - s.born > self.delay and s.spillers < 6 then
		s.spillers += 1
		e.siege, e.column, e.settled, e.spill, e.vault = s, nil, false, true, 0
		e.since = self.host.clock
	end
	return x, z
end

-- keeps it on what it stands on, takes it along with moving platforms, lets it fall off edges
function Climb.stand(self: Climb, e: Enemy)
	local at = e.at
	if at == 0 then
		return
	end
	self.counted[at] = (self.counted[at] or 0) + 1
	local seen = e.target and self.seen[e.target]
	local stay = seen ~= nil and (seen.on == at or seen.chain[at] ~= nil) -- its target is here or further up
	local ramp = self.ramps[at]
	if ramp then
		local u, off = rampPoint(ramp, e.x, e.z)
		if u > 1 or u < 0 or off > ramp.half then
			local h, surface = self:supportAt(e.x, e.z, e.y + 2)
			if math.abs(h - e.y) < 2.1 then
				e.y, e.at = h, surface
			else
				self:stepOff(e, 0, 0)
			end
			return
		end
	else
		local p = self.platforms[at]
		local px, pz = self.px[at], self.pz[at]
		if self.dx[at] then
			e.x += self.dx[at]
			e.z += self.dz[at]
		end
		local ox, oz = e.x - px, e.z - pz
		if math.abs(ox) > p.half or math.abs(oz) > p.halfZ then
			if math.abs(e.kx) + math.abs(e.kz) > C.Grip then
				self:tumble(e, math.sign(e.kx), math.sign(e.kz), 0) -- thrown off
				return
			elseif stay then
				e.x = px + math.clamp(ox, -p.half, p.half)
				e.z = pz + math.clamp(oz, -p.halfZ, p.halfZ)
			else
				local d = math.sqrt(ox * ox + oz * oz) + 0.1
				self:stepOff(e, ox / d * e.speed, oz / d * e.speed)
				return
			end
		end
	end
	e.y = self:heightOf(e)
	if e.y < 0.8 then
		e.at, e.y = 0, 0
	end
end

-- Out of something solid and round it: nx, nz = the side it is pushed out of. It keeps going the same way round
-- until it is free, and turns back when that takes too long. So nobody hangs in a corner.
local function goRound(self: Climb, e: Enemy, nx: number, nz: number, push: number, wx: number, wz: number, slide: number)
	local clock = self.host.clock
	local along = wz * nx - wx * nz
	if clock > e.roundUntil then
		e.round = if along > 0.2 then 1 elseif along < -0.2 then -1 elseif e.id % 2 == 0 then 1 else -1
		e.roundSince = clock
	elseif clock - e.roundSince > 9 + e.id % 4 then
		e.round = -e.round
		e.roundSince = clock
	end
	e.roundUntil = clock + 0.5
	local step = math.max(slide - along * e.round * slide, 0) * e.round
	e.x += nx * push - nz * step
	e.z += nz * push + nx * step
end

local function avoidBarriers(self: Climb, e: Enemy, wx: number, wz: number, slide: number)
	local cell = self.barriers[key(e.x, e.z)]
	if not cell then
		return
	end
	for _, b in cell do
		if b.top > e.y + 1.2 then
			local dx, dz = e.x - b.x, e.z - b.z
			local u, v = dx * b.c + dz * b.s, dz * b.c - dx * b.s
			local inU, inV = b.hx + e.radius * 0.6 - math.abs(u), b.hz + e.radius * 0.6 - math.abs(v)
			if inU > 0 and inV > 0 then
				if inU < inV then
					local side = if u > 0 then 1 else -1
					goRound(self, e, b.c * side, b.s * side, inU, wx, wz, slide)
				else
					local side = if v > 0 then 1 else -1
					goRound(self, e, -b.s * side, b.c * side, inV, wx, wz, slide)
				end
			end
		end
	end
end

-- Standing platforms, walls and scenery are solid. `wx, wz` = where it wants to go: it walks round them.
function Climb.avoid(self: Climb, e: Enemy, wx: number, wz: number, slide: number)
	local big = e.radius >= 4.5 -- they walk over everything but the rocks
	if not big then
		avoidBarriers(self, e, wx, wz, slide)
	end
	local cell = self.grid[key(e.x, e.z)]
	if not cell then
		return
	end
	for _, i in cell do
		local top = self.py[i]
		if top > e.y + 1.2 and i ~= e.at and i <= self.perched and (not big or self.platforms[i].kind == "Rock") then -- perches are among the barriers
			local p = self.platforms[i]
			if p.top - top < p.top - 2 then
				local ox, oz = e.x - p.x, e.z - p.z
				local inX, inZ = p.half + e.radius * 0.6 - math.abs(ox), p.halfZ + e.radius * 0.6 - math.abs(oz)
				if inX > 0 and inZ > 0 then
					if inX < inZ then
						goRound(self, e, if ox > 0 then 1 else -1, 0, inX, wx, wz, slide)
					else
						goRound(self, e, 0, if oz > 0 then 1 else -1, inZ, wx, wz, slide)
					end
				end
			end
		end
	end
end

-- UP THE PILE -------------------------------------------------------------------------------------------------------------

-- height of the pile under a point next to the wall, and how far away the wall is
local function pileAt(s: Siege, p: Arena.Platform, lx: number, lz: number): (number, number)
	local ox, oz = lx - math.clamp(lx, -p.half, p.half), lz - math.clamp(lz, -p.halfZ, p.halfZ)
	local far = math.sqrt(ox * ox + oz * oz)
	local row = math.max(math.floor((far - 1.2) / C.Depth + 0.5), 0)
	if row >= ROWS then
		return 0, far
	end
	local best, bestD = 0, math.huge
	for i = row + 1, #s.columns, ROWS do
		local c = s.columns[i]
		local d = (c.x - lx) ^ 2 + (c.z - lz) ^ 2
		if d < bestD then
			best, bestD = c.height, d
		end
	end
	return best * LAYER, far
end

local function pullOver(self: Climb, s: Siege, e: Enemy, dt: number)
	local p = self.platforms[s.to]
	local px, py, pz = self.px[s.to], self.py[s.to], self.pz[s.to]
	if e.vault == 0 then
		e.vy = e.y
	end
	e.vault = math.min(e.vault + dt / C.VaultTime, 1)
	-- first up, then in
	local k = e.vault
	e.y = e.vy + (py - e.vy) * math.sin(math.min(k * 1.5, 1) * math.pi / 2)
	local inset = math.min(1.4, p.half * 0.6, p.halfZ * 0.6)
	local pull = math.min(dt * (4 + 14 * k), 1)
	e.x += (px + math.clamp(e.x - px, -p.half + inset, p.half - inset) - e.x) * pull
	e.z += (pz + math.clamp(e.z - pz, -p.halfZ + inset, p.halfZ - inset) - e.z) * pull
	if k >= 1 then
		release(self, e)
		e.at = s.to
		e.y = py
		e.state = STATE.Walk
		e.cooldown = math.max(e.cooldown, 0.8)
	end
end

local function scaleNet(self: Climb, s: Siege, e: Enemy, dt: number)
	e.state = STATE.Climb
	if e.vault > 0 or e.y >= self.py[s.to] - 1.5 then
		pullOver(self, s, e, dt)
	else
		e.y += self.speed * 0.8 * (if e.weight < 0.2 then 0.5 else 1) * dt
	end
end

-- gives up: a fall when it is high enough for one
local function letGo(self: Climb, s: Siege, e: Enemy)
	local floor, c = floorOf(self, s), e.column
	if e.y > floor + 1.5 then
		self:tumble(e, if c then c.nx else 0, if c then c.nz else 0, 0)
	else
		release(self, e)
		e.y = floor
		e.state = STATE.Walk
	end
end

-- one step of a monster that belongs to a siege
function Climb.move(self: Climb, e: Enemy, dt: number, speed: number)
	local s = e.siege :: Siege
	local c = e.column
	if self.sieges[s.to] ~= s then
		letGo(self, s, e)
		return
	end
	if not c then
		scaleNet(self, s, e, dt)
		return
	end
	local p = self.platforms[s.to]
	local px, pz = self.px[s.to], self.pz[s.to]
	local floor = floorOf(self, s)
	local gx, gz = px + c.x, pz + c.z
	if e.settled then
		-- part of the pile. Everybody sits a little off, so it looks like a heap and not like a wall
		local a = e.id * 2.4
		local k = math.min(dt * 7, 1)
		e.x += (gx + math.cos(a) * 0.55 - e.x) * k
		e.z += (gz + math.sin(a) * 0.55 - e.z) * k
		e.y += (floor + e.below * LAYER + (if e.below > 0 then math.sin(a * 3) * 0.3 else 0) - e.y) * k
		e.state = STATE.Climb
		return
	elseif e.vault > 0 then
		pullOver(self, s, e, dt)
		return
	elseif self.host.clock - e.since > 9 then
		letGo(self, s, e) -- got stuck on the way
		return
	end

	local lx, lz = e.x - px, e.z - pz
	local under, far = pileAt(s, p, lx, lz)
	local want = floor + under
	local dx, dz = gx - e.x, gz - e.z
	local flat = math.sqrt(dx * dx + dz * dz) + 0.001
	local slow = if e.weight < 0.2 then 0.45 elseif e.weight < 1 then 0.7 else 1
	local climb = self.speed * (1 + s.heat * HOT) * slow * (if self.host.clock < e.slowUntil then 1 - e.slow else 1)

	-- the short way round the platform first, then up
	local wx, wz = dx / flat, dz / flat
	local onSide = (c.nx ~= 0 and lx * math.sign(c.nx) > p.half) or (c.nz ~= 0 and lz * math.sign(c.nz) > p.halfZ)
	if not onSide and far < 9 then
		-- an oval as long as the platform is, so nobody pushes into the side of a long wall
		local rx, rz = p.half + 2.2, p.halfZ + 2.2
		local ox, oz = -lz / rz * rx, lx / rx * rz
		local d = math.sqrt(ox * ox + oz * oz) + 0.01
		local way = if lx * c.z - lz * c.x > 0 then 1 else -1
		wx, wz = ox / d * way + wx * 0.25, oz / d * way + wz * 0.25
	end
	local pace = speed
	if want - e.y > 0.5 then
		pace = climb * 0.45
		e.y += climb * dt
	else
		e.y = math.max(e.y - 25 * dt, want)
		if e.y > floor + 1 then
			pace = math.max(climb, speed * 0.6)
		end
	end
	local go = math.min(pace * dt, flat)
	e.x += wx * go
	e.z += wz * go
	e.state = if e.y > floor + 0.5 or far < 2.5 then STATE.Climb else STATE.Walk

	-- not through the wall
	lx, lz = e.x - px, e.z - pz
	local inX, inZ = p.half + 0.9 - math.abs(lx), p.halfZ + 0.9 - math.abs(lz)
	if inX > 0 and inZ > 0 then
		if inX < inZ then
			e.x += if lx > 0 then inX else -inX
		else
			e.z += if lz > 0 then inZ else -inZ
		end
	end

	if flat < 1 and want - e.y < 0.6 then
		if e.spill then
			local clock = self.host.clock
			if self.py[s.to] - e.y <= C.Reach + 0.6 and clock >= s.nextSpill then
				s.nextSpill = clock + self.gap / (1 + s.heat * HOT)
				pullOver(self, s, e, dt)
			end
		elseif c.height < roomIn(s, c) then
			c.coming -= e.thick
			table.insert(c.stack, e)
			e.settled = true
			e.below = c.height
			c.height += e.thick
			s.size += 1
		end
	end
end

return Climb
