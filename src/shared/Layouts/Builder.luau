--!strict
-- The tool every arena layout is drawn with. It keeps a list of what already stands where and refuses anything that
-- would overlap, leave the walls or block the spot where players land, so a layout is valid for every seed.
-- Positions are relative to the arena centre, floor y = 0, north = -Z = up on the screen.
-- Client and server must agree exactly: all numbers are rounded, all chance comes from one Random.

local GameConfig = require(script.Parent.Parent.GameConfig)
local P = GameConfig.Platform

export type Kind = "Pillar" | "Tower" | "Crumble" | "Mover" | "Bouncer" | "Cannon" | "Slab" | "Lift" | "Orbit" | "Solid"
export type Platform = {
	id: number,
	kind: Kind,
	x: number,
	z: number,
	top: number, -- height you stand on
	half: number, -- half width of the standing area on X
	halfZ: number,
	hold: number, -- seconds until it sinks, 0 = never
	travel: number, -- movers: studs to each side. Lift: studs up from top. Orbit: radius of the circle round x, z
	alongX: boolean, -- movers: moves on X. Orbit: which way round
	phase: number,
	angle: number, -- cannons: launch direction, degrees
	bottom: number?, -- Solid: where its box begins, nil = the floor
}
export type Scenery = { x: number, z: number, bottom: number, top: number, half: number, halfZ: number } -- solid, nobody stands on it
export type FeatureKind = "Zip" | "Rail" | "Bar" | "Wall" | "Net" | "Fan" | "Ring" | "Ramp"
-- Zip: a and b are the cable ends, 7.5 and 7 above the platforms they belong to. Rail: top of the rail.
-- Bar: 9 above the higher neighbour. Wall, Net: a and b on the floor. Ramp: a = foot, b = upper edge.
export type Feature = { id: number, kind: FeatureKind, a: Vector3, b: Vector3, half: number, height: number, bare: boolean? }
-- bare: part of the centrepiece, needs no model

-- something that stands in the way: a turned rectangle from the floor (or y0) up to y1
type Block = { x: number, z: number, hx: number, hz: number, c: number, s: number, y0: number, y1: number, owner: number }
type Sweep = { x: number, z: number, near: number, far: number, top: number }

local LIMIT = GameConfig.Arena.Tiles * GameConfig.Arena.TileSize / 2 - 8 -- the same as Arena.PLAY_HALF
local MARK = 22 -- half of a landmark
local GAP = 4 -- a player always fits between two platforms
local START, LANDMARK = -1, -2 -- owners of the two blocks that are no platform

local Builder = {}
Builder.__index = Builder
Builder.LIMIT = LIMIT
Builder.report = nil :: ((what: string) -> ())? -- the checker listens to what did not fit

local function round(v: number): number
	return math.round(v * 8) / 8
end

local function box(x: number, z: number, hx: number, hz: number, y1: number, owner: number): Block
	return { x = x, z = z, hx = hx, hz = hz, c = 1, s = 0, y0 = 0, y1 = y1, owner = owner }
end

-- a long thin one from one point to another
local function strip(x1: number, z1: number, x2: number, z2: number, half: number, y1: number): Block
	local dx, dz = x2 - x1, z2 - z1
	local length = math.max(math.sqrt(dx * dx + dz * dz), 0.01)
	return { x = (x1 + x2) / 2, z = (z1 + z2) / 2, hx = length / 2, hz = half, c = dx / length, s = dz / length, y0 = 0, y1 = y1, owner = 0 }
end

-- how far two blocks are apart along the four directions of their sides
local function apart(a: Block, b: Block): number
	local dx, dz = b.x - a.x, b.z - a.z
	local best = -math.huge
	for i = 1, 4 do
		local ax, az
		if i == 1 then
			ax, az = a.c, a.s
		elseif i == 2 then
			ax, az = -a.s, a.c
		elseif i == 3 then
			ax, az = b.c, b.s
		else
			ax, az = -b.s, b.c
		end
		local ra = a.hx * math.abs(a.c * ax + a.s * az) + a.hz * math.abs(-a.s * ax + a.c * az)
		local rb = b.hx * math.abs(b.c * ax + b.s * az) + b.hz * math.abs(-b.s * ax + b.c * az)
		best = math.max(best, math.abs(dx * ax + dz * az) - ra - rb)
	end
	return best
end
Builder.apart = apart

-- nearest and farthest distance of a block from a point
local function reach(b: Block, x: number, z: number): (number, number)
	local dx, dz = x - b.x, z - b.z
	local u, v = math.abs(dx * b.c + dz * b.s), math.abs(-dx * b.s + dz * b.c)
	local nx, nz = math.max(u - b.hx, 0), math.max(v - b.hz, 0)
	local fx, fz = u + b.hx, v + b.hz
	return math.sqrt(nx * nx + nz * nz), math.sqrt(fx * fx + fz * fz)
end

-- a centrepiece at turn 0, from shared/Landmarks
export type Centrepiece = {
	steps: { { x: number, z: number, top: number, half: number, halfZ: number, bottom: number? } },
	blocks: { Scenery }?,
	ramps: { { a: Vector3, b: Vector3, half: number } }?,
}

function Builder.new(rng: Random, piece: Centrepiece?)
	local self = setmetatable({
		rng = rng,
		piece = piece,
		scenery = {} :: { Scenery },
		peak = 0,
		flip = if rng:NextNumber() < 0.5 then -1 else 1, -- half of all runs are mirrored
		platforms = {} :: { Platform },
		features = {} :: { Feature },
		blocks = {} :: { Block },
		sweeps = {} :: { Sweep },
		mark = nil :: { x: number, z: number, turn: number }?,
		gap = GAP,
		crumble = 0, -- how many steps are of the crumbling sort
		jitter = 0, -- studs a step may stand off its spot
	}, Builder)
	table.insert(self.blocks, box(0, 26, 20, 12, 14, START)) -- where players land
	return self
end
export type Builder = typeof(Builder.new(nil :: any))

local function refuse(what: string, x: number, z: number)
	if Builder.report then
		Builder.report(`{what} {math.round(x)},{math.round(z)}`)
	end
end

function Builder.random(self: Builder, low: number, high: number): number
	return round(self.rng:NextNumber(low, high))
end

local function inside(b: Block): boolean
	local ex = b.hx * math.abs(b.c) + b.hz * math.abs(b.s)
	local ez = b.hx * math.abs(b.s) + b.hz * math.abs(b.c)
	return math.abs(b.x) + ex <= LIMIT and math.abs(b.z) + ez <= LIMIT
end

-- may this stand here? `skip` = the platform it belongs to
local function free(self: Builder, b: Block, gap: number, skip: number?): boolean
	if not inside(b) then
		return false
	end
	for _, other in self.blocks do
		if other.owner ~= skip and other.y1 > b.y0 and apart(other, b) < (if other.owner == START then 0 else gap) then
			return false
		end
	end
	for _, s in self.sweeps do
		local near, far = reach(b, s.x, s.z)
		if near < s.far + 3 and far > s.near - 3 then
			return false
		end
	end
	return true
end

-- PLATFORMS -----------------------------------------------------------------------------------------------------------

local HOLD: { [Kind]: number } = {
	Pillar = P.HoldTime,
	Tower = P.TowerHoldTime,
	Crumble = P.CrumbleHoldTime,
	Mover = P.HoldTime,
	Bouncer = 0,
	Cannon = 0,
	Slab = P.SlabHoldTime,
	Lift = P.SlabHoldTime,
	Orbit = P.HoldTime,
	Solid = 0,
}

local function place(self: Builder, kind: Kind, x: number, z: number, top: number, half: number, halfZ: number): Platform
	local p: Platform = {
		id = #self.platforms + 1,
		kind = kind,
		x = x,
		z = z,
		top = round(top),
		half = half,
		halfZ = halfZ,
		hold = HOLD[kind],
		travel = 0,
		alongX = true,
		phase = 0,
		angle = 0,
	}
	table.insert(self.platforms, p)
	return p
end

-- LANDMARK ------------------------------------------------------------------------------------------------------------

-- the centrepiece: 44 x 44 studs with its steps, or four towers and a bouncer when it has not been built yet. Call it first
function Builder.landmark(self: Builder, x: number, z: number, turn: number?)
	x *= self.flip
	local mark = { x = x, z = z, turn = turn or 180 } -- models look north, players come from the south
	self.mark = mark
	table.insert(self.blocks, box(x, z, MARK, MARK, 26, LANDMARK))
	local piece = self.piece
	if piece then
		local quarter = math.round(mark.turn / 90) % 4
		local function turned(px: number, pz: number, hx: number, hz: number): (number, number, number, number)
			for _ = 1, quarter do -- the same way CFrame.Angles(0, 90 degrees, 0) turns
				px, pz, hx, hz = pz, -px, hz, hx
			end
			return x + px, z + pz, hx, hz
		end
		for _, s in piece.steps do
			local px, pz, hx, hz = turned(s.x, s.z, s.half, s.halfZ)
			place(self, "Solid", px, pz, s.top, hx, hz).bottom = s.bottom
			self.peak = math.max(self.peak, s.top)
		end
		for _, s in piece.blocks or {} do
			local px, pz, hx, hz = turned(s.x, s.z, s.half, s.halfZ)
			table.insert(self.scenery, { x = px, z = pz, bottom = s.bottom or 0, top = s.top, half = hx, halfZ = hz })
		end
		for _, r in piece.ramps or {} do
			local ax, az = turned(r.a.X, r.a.Z, 0, 0)
			local bx, bz = turned(r.b.X, r.b.Z, 0, 0)
			local a, b = Vector3.new(ax, r.a.Y, az), Vector3.new(bx, r.b.Y, bz)
			table.insert(self.features, { id = #self.features + 1, kind = "Ramp", a = a, b = b, half = r.half, height = r.b.Y - r.a.Y, bare = true })
		end
	else
		place(self, "Bouncer", x, z, 2.6, 3.6, 3.6)
		for i = 0, 3 do
			local sx, sz = if i % 2 == 0 then -1 else 1, if i < 2 then -1 else 1
			place(self, "Tower", x + sx * 14, z + sz * 14, 11 + i * 3, 6.4, 6.4)
		end
	end
end

-- STEPS ------------------------------------------------------------------------------------------------------------

-- `quiet` = nobody minds when it does not fit
function Builder.add(self: Builder, kind: Kind, x: number, z: number, top: number, half: number, halfZ: number?, quiet: boolean?): Platform?
	x, z, half = round(x * self.flip), round(z), round(half)
	local deep = round(halfZ or half)
	if not free(self, box(x, z, half, deep, top, 0), self.gap) then
		if not quiet then
			refuse(kind, x, z)
		end
		return nil
	end
	local p = place(self, kind, x, z, top, half, deep)
	table.insert(self.blocks, box(x, z, half, deep, math.max(p.top, 5), p.id))
	return p
end

-- the everyday platform. Some of them crumble, as many as the layout says
function Builder.step(self: Builder, x: number, z: number, top: number, half: number?, quiet: boolean?): Platform?
	local j = self.jitter
	x += self:random(-j, j)
	z += self:random(-j, j)
	local weak = self.rng:NextNumber() < self.crumble
	return self:add(if weak then "Crumble" else "Pillar", x, z, top, half or 5.8, nil, quiet)
end

-- can you jump here from something that already stands?
function Builder.near(self: Builder, x: number, z: number, top: number, half: number, far: number): boolean
	x *= self.flip
	for _, p in self.platforms do
		local gx, gz = math.max(math.abs(p.x - x) - p.half - half, 0), math.max(math.abs(p.z - z) - p.halfZ - half, 0)
		if p.kind ~= "Bouncer" and gx * gx + gz * gz < far * far and math.abs(p.top - top) < 11 then
			return true
		end
	end
	return false
end

function Builder.slab(self: Builder, x: number, z: number, top: number, half: number, halfZ: number, quiet: boolean?): Platform?
	return self:add("Slab", x, z, top, half, halfZ, quiet)
end

function Builder.tower(self: Builder, x: number, z: number, top: number, half: number?, quiet: boolean?): Platform?
	return self:add("Tower", x, z, top, half or 6.4, nil, quiet)
end

function Builder.bouncer(self: Builder, x: number, z: number, quiet: boolean?): Platform?
	return self:add("Bouncer", x, z, 2.6, 3.6, 3.6, quiet)
end

-- shoots towards a point
function Builder.cannon(self: Builder, x: number, z: number, toX: number, toZ: number, quiet: boolean?): Platform?
	local p = self:add("Cannon", x, z, 0, 4, 4, quiet)
	if p then
		p.angle = math.round(math.deg(math.atan2((toX - x) * self.flip, toZ - z)))
	end
	return p
end

function Builder.lift(self: Builder, x: number, z: number, low: number, high: number, half: number?): Platform?
	local p = self:add("Lift", x, z, high, half or 5.5)
	if p then
		p.top, p.travel, p.phase = low, high - low, self.rng:NextNumber()
	end
	return p
end

function Builder.mover(
	self: Builder,
	x: number,
	z: number,
	top: number,
	travel: number,
	alongX: boolean,
	phase: number?,
	half: number?,
	halfZ: number?
): Platform?
	local hx, hz = half or 5.8, halfZ or 3.8
	if not alongX then
		hx, hz = hz, hx
	end
	x, z = round(x * self.flip), round(z)
	local sweep = box(x, z, hx + (if alongX then travel else 0), hz + (if alongX then 0 else travel), top, 0)
	if not free(self, sweep, 3) then
		refuse("Mover", x, z)
		return nil
	end
	local p = place(self, "Mover", x, z, top, hx, hz)
	p.travel, p.alongX, p.phase = travel, alongX, phase or self.rng:NextNumber()
	sweep.owner = p.id
	table.insert(self.blocks, sweep)
	return p
end

-- `count` platforms circling a point
function Builder.orbit(self: Builder, x: number, z: number, radius: number, count: number, top: number, half: number?, clockwise: boolean?)
	local h = half or 5
	x = round(x * self.flip)
	local sweep = { x = x, z = z, near = radius - h * 1.42, far = radius + h * 1.42, top = top }
	local clash = math.max(math.abs(x), math.abs(z)) + sweep.far > LIMIT
	for _, b in self.blocks do
		local near, far = reach(b, x, z)
		clash = clash or (near < sweep.far + 3 and far > sweep.near - 3)
	end
	for _, s in self.sweeps do
		local d = math.sqrt((s.x - x) ^ 2 + (s.z - z) ^ 2)
		clash = clash or (d < s.far + sweep.far + 3 and d + math.min(s.far, sweep.far) + 3 > math.max(s.near, sweep.near))
	end
	if clash then
		refuse("Orbit", x, z)
		return
	end
	table.insert(self.sweeps, sweep)
	local phase = self.rng:NextNumber()
	for i = 1, count do
		local p = place(self, "Orbit", x, z, top, h, h)
		p.travel, p.phase, p.alongX = radius, phase + i / count, clockwise ~= false
	end
end

-- FEATURES ------------------------------------------------------------------------------------------------------------

local function feature(self: Builder, kind: FeatureKind, a: Vector3, b: Vector3, half: number, height: number): Feature
	local f: Feature = { id = #self.features + 1, kind = kind, a = a, b = b, half = half, height = height }
	table.insert(self.features, f)
	return f
end

local function vec(x: number, y: number, z: number): Vector3
	return Vector3.new(round(x), round(y), round(z))
end

-- is the air along a line free? `below` = room needed under it, `side` = to both sides
local function clear(self: Builder, a: Vector3, b: Vector3, below: number, side: number, skipA: number?, skipB: number?): boolean
	if math.max(math.abs(a.X), math.abs(a.Z), math.abs(b.X), math.abs(b.Z)) > LIMIT then
		return false
	end
	local dx, dy, dz = b.X - a.X, b.Y - a.Y, b.Z - a.Z
	local flat = math.max(dx * dx + dz * dz, 0.01)
	local steps = math.max(math.ceil(math.sqrt(flat) / 2), 1)
	local low = math.min(a.Y, b.Y) - below
	for _, o in self.blocks do
		if o.y1 <= low or o.owner == skipA or o.owner == skipB then
			continue
		end
		local along = math.clamp(((o.x - a.X) * dx + (o.z - a.Z) * dz) / flat, 0, 1)
		local offX, offZ = a.X + dx * along - o.x, a.Z + dz * along - o.z
		if offX * offX + offZ * offZ > (o.hx + o.hz + side) ^ 2 then
			continue -- the line does not even come near
		end
		for i = 0, steps do
			local k = i / steps
			if o.y1 > a.Y + dy * k - below and (reach(o, a.X + dx * k, a.Z + dz * k)) < side then
				return false
			end
		end
	end
	for _, s in self.sweeps do
		for i = 0, steps do
			local k = i / steps
			local d = math.sqrt((s.x - a.X - dx * k) ^ 2 + (s.z - a.Z - dz * k) ^ 2)
			if s.top > a.Y + dy * k - below and d > s.near - side and d < s.far + side then
				return false
			end
		end
	end
	return true
end

-- from the middle of a platform to its edge in a direction
local function edge(p: Platform, dx: number, dz: number): number
	return math.min(p.half / math.max(math.abs(dx), 0.001), p.halfZ / math.max(math.abs(dz), 0.001))
end

local function between(p: Platform, q: Platform): (number, number, number)
	local dx, dz = q.x - p.x, q.z - p.z
	local d = math.max(math.sqrt(dx * dx + dz * dz), 0.01)
	return dx / d, dz / d, d
end

-- whose block may a line cross that starts here?
local function owner(p: Platform): number
	return if p.kind == "Solid" then LANDMARK else p.id
end

-- cable from the higher platform down to the lower one. Its posts stand behind both of them
function Builder.zip(self: Builder, p: Platform?, q: Platform?): Feature?
	if not p or not q then
		return nil
	end
	if p.top < q.top then
		p, q = q, p
	end
	local dx, dz = between(p :: Platform, q :: Platform)
	local back, front = edge(p :: Platform, dx, dz) + 1.2, edge(q :: Platform, dx, dz) + 1.2
	local a = vec((p :: Platform).x - dx * back, (p :: Platform).top + 7.5, (p :: Platform).z - dz * back)
	local b = vec((q :: Platform).x + dx * front, (q :: Platform).top + 7, (q :: Platform).z + dz * front)
	if a.Y - b.Y < 1.5 or not clear(self, a, b, 6.5, 2, owner(p :: Platform), owner(q :: Platform)) then
		return nil
	end
	return feature(self, "Zip", a, b, 0, 0)
end

-- grind rail from edge to edge
function Builder.rail(self: Builder, p: Platform?, q: Platform?): Feature?
	if not p or not q then
		return nil
	end
	local dx, dz = between(p, q)
	local from, to = edge(p, dx, dz) + 0.4, edge(q, dx, dz) + 0.4
	local a = vec(p.x + dx * from, p.top + 0.75, p.z + dz * from)
	local b = vec(q.x - dx * to, q.top + 0.75, q.z - dz * to)
	if not clear(self, a, b, 1.5, 1.6, owner(p), owner(q)) then
		return nil
	end
	return feature(self, "Rail", a, b, 0, 0)
end

-- a bar to swing on in the middle of the gap between two platforms
function Builder.bar(self: Builder, p: Platform?, q: Platform?): Feature?
	if not p or not q then
		return nil
	end
	local dx, dz, d = between(p, q)
	local from, to = edge(p, dx, dz), edge(q, dx, dz)
	local middle = from + (d - from - to) / 2
	local x, z, y = p.x + dx * middle, p.z + dz * middle, math.max(p.top, q.top) + 9
	local a, b = vec(x - dz * 5, y, z + dx * 5), vec(x + dz * 5, y, z - dx * 5)
	if not clear(self, a, b, 9, 1.5) then
		return nil
	end
	return feature(self, "Bar", a, b, 0, 0)
end

-- a hoop in front of platform p that throws you onto platform q
function Builder.ring(self: Builder, p: Platform?, q: Platform?): Feature?
	if not p or not q then
		return nil
	end
	local dx, dz = between(p, q)
	local out = edge(p, dx, dz) + 6
	local a = vec(p.x + dx * out, p.top + 7, p.z + dz * out)
	local b = vec(q.x, q.top, q.z)
	if not clear(self, a, b, 1, 3, owner(p), owner(q)) then
		return nil
	end
	return feature(self, "Ring", a, b, 4, 0)
end

-- an upright slab between two points of the floor. A wall unless `net`
function Builder.wall(self: Builder, x1: number, z1: number, x2: number, z2: number, height: number, net: boolean?, quiet: boolean?): Feature?
	local a, b = vec(x1 * self.flip, 0, z1), vec(x2 * self.flip, 0, z2)
	local block = strip(a.X, a.Z, b.X, b.Z, 1, height)
	if not free(self, block, GAP) then
		if not quiet then
			refuse("Wall", block.x, block.z)
		end
		return nil
	end
	table.insert(self.blocks, block)
	return feature(self, if net then "Net" else "Wall", a, b, 1, height)
end

-- a net on the side of a platform, from the floor to its top. dx, dz = which side
function Builder.net(self: Builder, p: Platform?, dx: number, dz: number): Feature?
	if not p then
		return nil
	end
	local wide = math.min(if dx ~= 0 then p.halfZ else p.half, 8) - 0.5
	local x, z = p.x + dx * (p.half + 0.7), p.z + dz * (p.halfZ + 0.7)
	local a, b = vec(x - dz * wide, 0, z - dx * wide), vec(x + dz * wide, 0, z + dx * wide)
	local front = strip(a.X + dx * 3, a.Z + dz * 3, b.X + dx * 3, b.Z + dz * 3, 3.6, p.top) -- room to walk up to it
	if not free(self, front, 1, p.id) then
		return nil
	end
	table.insert(self.blocks, strip(a.X, a.Z, b.X, b.Z, 1, p.top))
	return feature(self, "Net", a, b, 1, p.top)
end

-- a slope from the floor to a platform. dx, dz = the side it lies on
function Builder.ramp(self: Builder, p: Platform?, dx: number, dz: number, half: number?): Feature?
	if not p then
		return nil
	end
	local wide = half or math.min(if dx ~= 0 then p.halfZ else p.half, 6)
	local length = p.top * 1.8
	local x, z = p.x + dx * (p.half + 0.1), p.z + dz * (p.halfZ + 0.1)
	local a, b = vec(x + dx * length, 0, z + dz * length), vec(x, p.top, z)
	local block = strip(a.X, a.Z, b.X, b.Z, wide, p.top)
	if not free(self, block, GAP, p.id) then
		return nil
	end
	table.insert(self.blocks, block)
	return feature(self, "Ramp", a, b, wide, p.top)
end

function Builder.fan(self: Builder, x: number, z: number, height: number, quiet: boolean?): Feature?
	x = round(x * self.flip)
	if not free(self, box(x, z, 4.5, 4.5, 1, 0), 3) then
		if not quiet then
			refuse("Fan", x, z)
		end
		return nil
	end
	table.insert(self.blocks, box(x, z, 4.5, 4.5, 1, 0))
	local a = vec(x, 0, z)
	return feature(self, "Fan", a, a, 4.5, height)
end

-- FEATURES THAT FIND THEIR OWN PLACE -----------------------------------------------------------------------------------

export type Wishes = {
	zips: number?,
	rails: number?,
	bars: number?,
	rings: number?,
	nets: number?,
	ramps: number?,
	fans: number?,
	walls: number?,
}

local function still(self: Builder, p: Platform): boolean
	return (p.kind ~= "Solid" or p.top >= self.peak - 4)
		and p.kind ~= "Mover"
		and p.kind ~= "Orbit"
		and p.kind ~= "Lift"
		and p.kind ~= "Bouncer"
		and p.kind ~= "Cannon"
end

-- tries pairs of platforms in a random order until `count` of them took the feature
local function pairUp(
	self: Builder,
	count: number,
	near: number,
	far: number,
	try: (p: Platform, q: Platform) -> Feature?,
	fits: (p: Platform, q: Platform) -> boolean
)
	local list: { { p: Platform, q: Platform } } = {}
	for i, p in self.platforms do
		if not still(self, p) then
			continue
		end
		for j = i + 1, #self.platforms do
			local q = self.platforms[j]
			if still(self, q) then
				local dx, dz, d = between(p, q)
				local space = d - edge(p, dx, dz) - edge(q, dx, dz)
				if space > near and space < far and fits(p, q) then
					table.insert(list, { p = p, q = q })
				end
			end
		end
	end
	local used: { [number]: boolean } = {}
	while count > 0 and #list > 0 do
		local i = self.rng:NextInteger(1, #list)
		local pick = list[i]
		list[i] = list[#list]
		list[#list] = nil
		if not used[pick.p.id] and not used[pick.q.id] and try(pick.p, pick.q) then
			used[pick.p.id], used[pick.q.id] = true, true
			count -= 1
		end
	end
	if count > 0 then
		refuse(`{count} too few`, near, far)
	end
end

local SIDES = { { 1, 0 }, { 0, 1 }, { -1, 0 }, { 0, -1 } }

local function onSides(self: Builder, count: number, name: string, fits: (p: Platform) -> boolean, try: (p: Platform, dx: number, dz: number) -> Feature?)
	local list: { Platform } = {}
	for _, p in self.platforms do
		if still(self, p) and p.kind ~= "Solid" and fits(p) then
			table.insert(list, p)
		end
	end
	while count > 0 and #list > 0 do
		local i = self.rng:NextInteger(1, #list)
		local p = list[i]
		list[i] = list[#list]
		list[#list] = nil
		local first = self.rng:NextInteger(0, 3)
		for k = 0, 3 do
			local side = SIDES[(first + k) % 4 + 1]
			if try(p, side[1], side[2]) then
				count -= 1
				break
			end
		end
	end
	if count > 0 then
		refuse(`{count} {name} too few`, 0, 0)
	end
end

function Builder.spread(self: Builder, wish: Wishes)
	onSides(self, wish.ramps or 0, "ramps", function(p)
		return p.top <= 12 and p.half >= 5
	end, function(p, dx, dz)
		return self:ramp(p, dx, dz)
	end)
	onSides(self, wish.nets or 0, "nets", function(p)
		return p.top >= 9 and math.min(p.half, p.halfZ) >= 4
	end, function(p, dx, dz)
		return self:net(p, dx, dz)
	end)
	local fans, walls = wish.fans or 0, wish.walls or 0
	for _ = 1, 400 do
		if fans + walls == 0 then
			break
		end
		local x, z = self:random(-LIMIT + 8, LIMIT - 8), self:random(-LIMIT + 8, LIMIT - 8)
		if fans > 0 then
			if self:fan(x, z, 24, true) then
				fans -= 1
			end
		else
			local alongX = self.rng:NextNumber() < 0.5
			local dx, dz = if alongX then 9 else 0, if alongX then 0 else 9
			if self:wall(x - dx, z - dz, x + dx, z + dz, 14, false, true) then
				walls -= 1
			end
		end
	end
	if fans + walls > 0 then
		refuse(`{fans} fans, {walls} walls too few`, 0, 0)
	end
	pairUp(self, wish.zips or 0, 24, 95, function(p, q)
		return self:zip(p, q)
	end, function(p, q)
		return math.abs(p.top - q.top) >= 2.5
	end)
	pairUp(self, wish.rails or 0, 16, 60, function(p, q)
		return self:rail(p, q)
	end, function(p, q)
		return math.abs(p.top - q.top) <= 5
	end)
	pairUp(self, wish.bars or 0, 11, 24, function(p, q)
		return self:bar(p, q)
	end, function(p, q)
		return math.abs(p.top - q.top) <= 5
	end)
	pairUp(self, wish.rings or 0, 28, 60, function(p, q)
		if p.top > q.top then
			p, q = q, p
		end
		return self:ring(p, q)
	end, function(p, q)
		return math.max(p.top, q.top) >= 9
	end)
end

return Builder
