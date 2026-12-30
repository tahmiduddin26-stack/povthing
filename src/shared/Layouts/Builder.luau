--!strict
-- The tool every arena layout is drawn with. It keeps a list of what already stands where and refuses anything that
-- would overlap, leave the walls or block the spot where players land, so a layout is valid for every seed.
-- Positions are relative to the arena centre, floor y = 0, north = -Z = up on the screen.
-- Client and server must agree exactly: all numbers are rounded, all chance comes from one Random.

local GameConfig = require(script.Parent.Parent.GameConfig)
local Curve = require(script.Parent.Curve)
local P = GameConfig.Platform

export type Kind =
	"Pillar"
	| "Tower"
	| "Crumble"
	| "Mover"
	| "Bouncer"
	| "Cannon"
	| "Slab"
	| "Lift"
	| "Orbit"
	| "Wheel"
	| "Metronome"
	| "Solid"
	| "Rock"
	| "Perch"
-- Rock: big, never sinks, heroes climb its sides by running into them. They stand on the floor or on each other, see Big
-- Perch: the top of a wall or of a part of the centrepiece, see Arena.perches
export type Platform = {
	id: number,
	kind: Kind,
	x: number,
	z: number,
	top: number, -- height you stand on
	half: number, -- half width of the standing area on X
	halfZ: number,
	hold: number, -- seconds until it sinks, 0 = never
	travel: number, -- movers: studs to each side. Lift: studs up from top. Orbit: radius of the circle round x, z.
	-- Wheel: radius of the upright circle, `top` is its lowest point. Metronome: studs to each side, its arm turns at the floor and is `top` long
	alongX: boolean, -- movers, wheels, metronomes: moves on X. Orbit: which way round
	phase: number,
	angle: number, -- cannons: launch direction, degrees
	bottom: number?, -- Solid, Rock: where its box begins, nil = the floor
	root: number?, -- Rock: the lowest one of its pile
	brittle: boolean?, -- Rock: wears out and breaks, see shared/Brittle
}
export type Scenery = { x: number, z: number, bottom: number, top: number, half: number, halfZ: number } -- solid. Its top can be a perch
export type FeatureKind = "Zip" | "Rail" | "Bar" | "Wall" | "Net" | "Fan" | "Ring" | "Ramp" | "Tube" | "Portal" | "Geyser" | "WheelFrame" | "Arm"
-- Zip: a and b are the cable ends, 7.5 and 7 above the platforms they belong to. Rail: top of the rail.
-- Bar: 9 above the higher neighbour. Wall, Net: a and b on the floor. Ramp: a = foot, b = upper edge.
-- Tube: a and b = the middles of its mouths, see Curve. Portal: a and b = the sills of two doors, half and height = the way they face, in degrees.
-- Geyser: vent at a, throws you onto b, height = its place in the beat (0 to 1).
-- WheelFrame, Arm: only something to look at, `platform` = the wheel or metronome it belongs to.
export type Feature = { id: number, kind: FeatureKind, a: Vector3, b: Vector3, half: number, height: number, bare: boolean?, platform: number? }
-- bare: part of the centrepiece, needs no model

-- something that stands in the way: a turned rectangle from the floor (or y0) up to y1
type Block = { x: number, z: number, hx: number, hz: number, c: number, s: number, y0: number, y1: number, owner: number }
type Sweep = { x: number, z: number, near: number, far: number, top: number }

local LIMIT = GameConfig.Arena.Tiles * GameConfig.Arena.TileSize / 2 - 8 -- the same as Arena.PLAY_HALF. Builder.fit makes it smaller for a boss
local MARK = 22 -- half of a landmark
local GAP = 4 -- a player always fits between two platforms
local CRACK = 3.5 -- closer together than this, two parts of a centrepiece are one
local LEDGE = 4.5 -- all round a rock on another one, a climber pulls up onto it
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

-- scale: how much smaller Builder.fit makes it all in the end, 1 = as drawn
function Builder.new(rng: Random, piece: Centrepiece?, scale: number?)
	local self = setmetatable({
		rng = rng,
		piece = piece,
		scale = scale or 1,
		scenery = {} :: { Scenery },
		peak = 0,
		flip = if rng:NextNumber() < 0.5 then -1 else 1, -- half of all runs are mirrored
		platforms = {} :: { Platform },
		features = {} :: { Feature },
		chests = {} :: { Vector3 },
		blocks = {} :: { Block },
		sweeps = {} :: { Sweep },
		mark = nil :: { x: number, z: number, turn: number }?,
		gap = GAP,
		crumble = 0, -- how many steps are of the crumbling sort
		jitter = 0, -- studs a step may stand off its spot
	}, Builder)
	table.insert(self.blocks, box(0, 26, 20, 12, 14, START)) -- where players land, in a smaller arena as well
	return self
end

local FIXED = { Bouncer = true, Cannon = true } :: { [Kind]: boolean } -- their models have one size

-- the last step: everything moves together and gets narrower, heights stay
function Builder.fit(self: Builder)
	local scale = self.scale
	if scale == 1 then
		return
	end
	local function flat(v: Vector3): Vector3
		return Vector3.new(v.X * scale, v.Y, v.Z * scale)
	end
	for _, p in self.platforms do
		p.x, p.z = p.x * scale, p.z * scale
		if not FIXED[p.kind] then
			p.half, p.halfZ = p.half * scale, p.halfZ * scale
		end
		if p.kind ~= "Lift" then
			p.travel *= scale
		end
	end
	for _, f in self.features do
		f.a, f.b = flat(f.a), flat(f.b)
		if f.kind == "WheelFrame" then
			local lower = Vector3.new(0, f.height * (1 - scale), 0) -- a smaller wheel has its axle lower
			f.a, f.b = f.a - lower, f.b - lower
			f.height *= scale
		end
		if f.kind == "Ramp" or f.kind == "WheelFrame" or f.kind == "Arm" then
			f.half *= scale
		end
	end
	for i, at in self.chests do
		self.chests[i] = flat(at)
	end
	for _, s in self.scenery do
		s.x, s.z, s.half, s.halfZ = s.x * scale, s.z * scale, s.half * scale, s.halfZ * scale
	end
	local mark = self.mark
	if mark then
		mark.x, mark.z = mark.x * scale, mark.z * scale
	end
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
	Wheel = P.TowerHoldTime,
	Metronome = P.SlabHoldTime,
	Solid = 0,
	Rock = 0,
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

-- cracks between the parts of a centrepiece that a hero falls into and gets stuck in are closed with more boxes, up to the lower of the two tops
local function fillCracks(self: Builder)
	local solids: { Scenery } = table.clone(self.scenery)
	for _, p in self.platforms do
		table.insert(solids, { x = p.x, z = p.z, bottom = p.bottom or 0, top = p.top, half = p.half, halfZ = p.halfZ })
	end
	for _, f in self.features do -- the upper end of a ramp is a part as well
		if f.kind == "Ramp" then
			local alongX = math.abs(f.b.X - f.a.X) > math.abs(f.b.Z - f.a.Z)
			local x = if alongX then f.b.X - math.sign(f.b.X - f.a.X) * 0.5 else f.b.X
			local z = if alongX then f.b.Z else f.b.Z - math.sign(f.b.Z - f.a.Z) * 0.5
			table.insert(solids, { x = x, z = z, bottom = f.a.Y, top = f.b.Y, half = if alongX then 0.5 else f.half, halfZ = if alongX then f.half else 0.5 })
		end
	end
	for i, a in solids do
		for k = i + 1, #solids do
			local b = solids[k]
			local bottom, top = math.max(a.bottom, b.bottom), math.min(a.top, b.top)
			-- the ground both have in common, seen along x and along z. Less than nothing = the crack between them
			local left, right = math.max(a.x - a.half, b.x - b.half), math.min(a.x + a.half, b.x + b.half)
			local north, south = math.max(a.z - a.halfZ, b.z - b.halfZ), math.min(a.z + a.halfZ, b.z + b.halfZ)
			local wide, deep = right - left, south - north
			if top - bottom > 1 and math.max(wide, deep) > 0.5 and math.min(wide, deep) < 0 and math.min(wide, deep) > -CRACK then
				table.insert(self.scenery, {
					x = (left + right) / 2,
					z = (north + south) / 2,
					bottom = bottom,
					top = top,
					half = math.abs(wide) / 2,
					halfZ = math.abs(deep) / 2,
				})
			end
		end
	end
end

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
		fillCracks(self)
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

function Builder.rock(self: Builder, x: number, z: number, top: number, half: number, halfZ: number, quiet: boolean?): Platform?
	return self:add("Rock", x, z, top, half, halfZ, quiet)
end

-- a smaller rock on top of another one. dx, dz = from its middle
function Builder.upon(self: Builder, under: Platform?, dx: number, dz: number, top: number, half: number, halfZ: number): Platform?
	if not under then
		return nil
	end
	dx *= self.flip
	if math.abs(dx) + half > under.half - LEDGE or math.abs(dz) + halfZ > under.halfZ - LEDGE or top <= under.top then
		refuse("Rock over the edge", under.x + dx, under.z + dz)
		return nil
	end
	local p = place(self, "Rock", under.x + dx, under.z + dz, top, half, halfZ)
	p.bottom, p.root = under.top, under.root or under.id
	local block = box(p.x, p.z, half, halfZ, p.top, p.root :: number)
	block.y0 = under.top
	table.insert(self.blocks, block)
	return p
end

-- something to find up there (server/Chests)
function Builder.chest(self: Builder, p: Platform?)
	if p then
		table.insert(self.chests, Vector3.new(p.x, p.top, p.z))
	end
end

function Builder.bouncer(self: Builder, x: number, z: number, quiet: boolean?): Platform?
	for far = 0, 14, 7 do -- as close to the spot as it fits
		for i = 0, if far == 0 then 0 else 7 do
			local angle = i * math.pi / 4
			local p = self:add("Bouncer", x + math.cos(angle) * far, z + math.sin(angle) * far, 2.6, 3.6, 3.6, true)
			if p then
				return p
			end
		end
	end
	if not quiet then
		refuse("Bouncer", x, z)
	end
	return nil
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
	return if p.kind == "Solid" then LANDMARK else p.root or p.id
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
	local off = if self.scale < 1 then 1 else 0.7
	local x, z = p.x + dx * (p.half + off), p.z + dz * (p.halfZ + off)
	local a, b = vec(x - dz * wide, 0, z - dx * wide), vec(x + dz * wide, 0, z + dx * wide)
	local front = strip(a.X + dx * 3, a.Z + dz * 3, b.X + dx * 3, b.Z + dz * 3, 3.6, p.top) -- room to walk up to it
	if not free(self, front, 1, p.id) then
		return nil
	end
	table.insert(self.blocks, strip(a.X, a.Z, b.X, b.Z, 1, p.top))
	return feature(self, "Net", a, b, 1, p.top)
end

-- a slope from the floor to a platform. dx, dz = the side it lies on
function Builder.ramp(self: Builder, p: Platform?, dx: number, dz: number, half: number?, quiet: boolean?): Feature?
	if not p then
		return nil
	end
	local wide = half or math.min(if dx ~= 0 then p.halfZ else p.half, 6)
	local length = p.top * 1.8
	local x, z = p.x + dx * (p.half + 0.1), p.z + dz * (p.halfZ + 0.1)
	local a, b = vec(x + dx * length, 0, z + dz * length), vec(x, p.top, z)
	local block = strip(a.X, a.Z, b.X, b.Z, wide, p.top)
	if not free(self, block, GAP, owner(p)) then
		if p.kind == "Rock" and not quiet then
			refuse("Ramp", x, z)
		end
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

-- a ferris wheel: `count` cabins on an upright circle, the lowest place is `low` high
function Builder.wheel(self: Builder, x: number, z: number, radius: number, count: number, low: number, alongX: boolean, half: number?): boolean
	local h = half or 4.6
	x, z = round(x * self.flip), round(z)
	local long, deep = radius + h, h + 3.8 -- the legs stand before and behind the cabins
	local sweep = box(x, z, if alongX then long else deep, if alongX then deep else long, low + radius * 2, 0)
	if not free(self, sweep, 3) then
		refuse("Wheel", x, z)
		return false
	end
	table.insert(self.blocks, sweep)
	local phase = self.rng:NextNumber()
	local first = 0
	for i = 1, count do
		local p = place(self, "Wheel", x, z, low, h, h)
		p.travel, p.phase, p.alongX = radius, phase + i / count, alongX
		first = if first == 0 then p.id else first
	end
	local axle = vec(x, low + radius - 1.5, z)
	feature(self, "WheelFrame", axle, axle, h, radius).platform = first
	return true
end

-- an arm that ticks from side to side with a platform on its tip
function Builder.metronome(self: Builder, x: number, z: number, top: number, travel: number, alongX: boolean, phase: number?, half: number?): Platform?
	local h = half or 5.2
	x, z = round(x * self.flip), round(z)
	local sweep = box(x, z, h + (if alongX then travel else 0), h + (if alongX then 0 else travel), top, 0)
	if not free(self, sweep, 3) then
		refuse("Metronome", x, z)
		return nil
	end
	local p = place(self, "Metronome", x, z, top, h, h)
	p.travel, p.alongX, p.phase = travel, alongX, phase or self.rng:NextNumber()
	sweep.owner = p.id
	table.insert(self.blocks, sweep)
	local foot = vec(x, 0, z)
	feature(self, "Arm", foot, foot, h, p.top).platform = p.id
	return p
end

-- a vent on the floor that throws everybody onto platform q each time it bursts
function Builder.geyser(self: Builder, x: number, z: number, q: Platform?, quiet: boolean?): Feature?
	if not q then
		return nil
	end
	x, z = round(x * self.flip), round(z)
	local spot = box(x, z, 4.5, 4.5, 2, 0)
	local a, b = vec(x, 0, z), vec(q.x, q.top, q.z)
	local up = Vector3.new(0, math.max(q.top, 12), 0)
	if not free(self, spot, 3) or not clear(self, a + up, b + Vector3.new(0, 3, 0), 1, 2, owner(q)) then
		if not quiet then
			refuse("Geyser", x, z)
		end
		return nil
	end
	table.insert(self.blocks, spot)
	return feature(self, "Geyser", a, b, 3.4, round(self.rng:NextNumber()))
end

-- a glass tube through the air from one platform to another, both ways
function Builder.tube(self: Builder, p: Platform?, q: Platform?): Feature?
	if not p or not q then
		return nil
	end
	local dx, dz, d = between(p, q)
	local from, to = edge(p, dx, dz) + 0.8, edge(q, dx, dz) + 0.8
	local line = {
		a = vec(p.x + dx * from, p.top + 3.4, p.z + dz * from),
		b = vec(q.x - dx * to, q.top + 3.4, q.z - dz * to),
		height = round(math.clamp((d - from - to) * 0.22, 6, 17)),
	}
	for i = 0, 9 do
		if not clear(self, Curve.at(line, i / 10), Curve.at(line, (i + 1) / 10), 3.4, 3.4, owner(p), owner(q)) then
			return nil
		end
	end
	return feature(self, "Tube", line.a, line.b, 3, line.height)
end

local DOORS = { { 0, -1 }, { 1, 0 }, { -1, 0 }, { 0, 1 } } -- north first: there the camera looks right through it

-- room for a door behind the edge of a platform: its sill, the way it faces and the ground it takes
local function doorway(self: Builder, p: Platform): (Vector3?, number, Block?)
	for _, side in DOORS do
		local dx, dz = side[1], side[2]
		local x, z = p.x + dx * (p.half + 1.5), p.z + dz * (p.halfZ + 1.5)
		local block = strip(x - dz * 5.2, z - dx * 5.2, x + dz * 5.2, z + dx * 5.2, 1.4, p.top + 12)
		if free(self, block, 2, p.id) then
			return vec(x, p.top, z), math.round(math.deg(math.atan2(dx, dz))), block
		end
	end
	return nil, 0, nil
end

-- two doors that are the same door: in here, out there
function Builder.portal(self: Builder, p: Platform?, q: Platform?): Feature?
	if not p or not q then
		return nil
	end
	local a, faceA, blockA = doorway(self, p)
	local b, faceB, blockB = doorway(self, q)
	if not a or not b then
		return nil
	end
	table.insert(self.blocks, blockA :: Block)
	table.insert(self.blocks, blockB :: Block)
	return feature(self, "Portal", a, b, faceA, faceB)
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
	tubes: number?,
	portals: number?,
	geysers: number?,
}

local function still(self: Builder, p: Platform): boolean
	return (p.kind ~= "Solid" or p.top >= self.peak - 4)
		and p.kind ~= "Mover"
		and p.kind ~= "Orbit"
		and p.kind ~= "Lift"
		and p.kind ~= "Wheel"
		and p.kind ~= "Metronome"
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

-- vents wherever there is room, each aimed at a high platform not far away
local function vents(self: Builder, count: number)
	for _ = 1, 300 do
		if count == 0 then
			return
		end
		local x, z = self:random(-LIMIT + 8, LIMIT - 8), self:random(-LIMIT + 8, LIMIT - 8)
		local best, bestTop = nil :: Platform?, 8
		for _, p in self.platforms do
			local d = math.sqrt((p.x - x * self.flip) ^ 2 + (p.z - z) ^ 2)
			if still(self, p) and p.top > bestTop and p.half >= 4.4 and d > 20 and d < 50 then
				best, bestTop = p, p.top
			end
		end
		if best and self:geyser(x, z, best, true) then
			count -= 1
		end
	end
	if count > 0 then
		refuse(`{count} geysers too few`, 0, 0)
	end
end

function Builder.spread(self: Builder, wish: Wishes)
	pairUp(self, wish.portals or 0, 60, 230, function(p, q)
		return self:portal(p, q)
	end, function(p, q)
		return p.kind ~= "Solid" and q.kind ~= "Solid" and math.min(p.half, p.halfZ, q.half, q.halfZ) >= 5
	end)
	pairUp(self, wish.tubes or 0, 30, 90, function(p, q)
		return self:tube(p, q)
	end, function(p, q)
		return math.min(p.half, p.halfZ, q.half, q.halfZ) >= 4.4
	end)
	vents(self, wish.geysers or 0)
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
