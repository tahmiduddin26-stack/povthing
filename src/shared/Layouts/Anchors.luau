--!strict
--!native
-- Hangs the hook anchors into a finished arena. Whatever stands there is known, so every rope is just as long as it can be
-- without the hero ever touching a building, the floor or the wall, whichever way it swings.
-- Uses a Random of its own: the rest of the arena stays exactly as it was. Only plain sums and roots, so client and server agree.

local Builder = require(script.Parent.Builder)
local Curve = require(script.Parent.Curve)

export type Kind = "Swing" | "Launch"
-- rope = longest that is safe. Positions like everything in a layout: from the middle, floor y = 0
export type Anchor = { id: number, kind: Kind, x: number, y: number, z: number, rope: number }
-- something solid: a turned rectangle from the floor up to `top`, or a ring (near to far) that platforms circle in
type Solid = { x: number, z: number, hx: number, hz: number, c: number, s: number, top: number, near: number?, far: number, pad: number }
type Spot = { x: number, z: number, y: number, rope: number, value: number, kind: Kind }

local Anchors = {}

Anchors.Body = 1.6 -- half a hero
Anchors.Feet = 3 -- from the middle of the body down to the soles
Anchors.Over = 0.6 -- between the soles and a roof
Anchors.Floor = 2 -- between the soles and the monsters' floor
Anchors.Longest = 22
Anchors.Shortest = 12.5 -- a swing with less rope is no fun
Anchors.LaunchRoom = 9
Anchors.Count = 10
Anchors.Launches = 3
Anchors.Apart = 29 -- from anchor to anchor
Anchors.Hop = 50 -- and never farther than this from the next one
Anchors.WALL = 2 -- behind the last place for a platform the invisible walls begin

local START = { x = 0, z = 26 } -- where players land
local HEIGHTS = { 19, 21, 23, 26, 29, 32 } -- low ones stay on the screen of somebody on the floor
local LAUNCH_HEIGHTS = { 15, 18, 21, 24, 27 }
local GRID = 11

local function box(x: number, z: number, hx: number, hz: number, top: number, pad: number): Solid
	return { x = x, z = z, hx = hx, hz = hz, c = 1, s = 0, top = top, near = nil, far = 0, pad = pad }
end

-- everything solid of a layout. The meshes of the centrepiece stick out of their boxes a little, so those get more room
function Anchors.solids(platforms: { Builder.Platform }, features: { Builder.Feature }, scenery: { Builder.Scenery }): { Solid }
	local list: { Solid } = {}
	for _, p in platforms do
		if p.kind == "Orbit" then
			local corner = p.half * 1.42
			table.insert(
				list,
				{ x = p.x, z = p.z, hx = 0, hz = 0, c = 1, s = 0, top = p.top, near = math.max(p.travel - corner, 0), far = p.travel + corner, pad = 0 }
			)
		else
			local slides = p.kind == "Mover" or p.kind == "Wheel" or p.kind == "Metronome"
			local slideX = if slides and p.alongX then p.travel else 0
			local slideZ = if slides and not p.alongX then p.travel else 0
			local top = if p.kind == "Lift" then p.top + p.travel elseif p.kind == "Wheel" then p.top + p.travel * 2 elseif p.kind == "Cannon" then 5 else p.top
			local solid = p.kind == "Solid" or p.kind == "Rock"
			table.insert(list, box(p.x, p.z, p.half + slideX, p.halfZ + slideZ, if solid then top + 1 else top, if solid then 1 else 0))
		end
	end
	for _, b in scenery do
		table.insert(list, box(b.x, b.z, b.half, b.halfZ, b.top + 1, 1))
	end
	for _, f in features do
		if f.kind == "Wall" or f.kind == "Net" or f.kind == "Ramp" then
			local dx, dz = f.b.X - f.a.X, f.b.Z - f.a.Z
			local long = math.max(math.sqrt(dx * dx + dz * dz), 0.01)
			table.insert(list, {
				x = (f.a.X + f.b.X) / 2,
				z = (f.a.Z + f.b.Z) / 2,
				hx = long / 2,
				hz = f.half,
				c = dx / long,
				s = dz / long,
				top = f.a.Y + f.height,
				near = nil,
				far = 0,
				pad = 0,
			})
		end
	end
	return list
end

-- flat distance from a point to a solid, 0 = over it
local function distance(o: Solid, x: number, z: number): number
	local dx, dz = x - o.x, z - o.z
	if o.near then
		local d = math.sqrt(dx * dx + dz * dz)
		return math.max(d - o.far, o.near - d, 0)
	end
	local u = math.max(math.abs(dx * o.c + dz * o.s) - o.hx, 0)
	local v = math.max(math.abs(-dx * o.s + dz * o.c) - o.hz, 0)
	return math.max(math.sqrt(u * u + v * v) - o.pad, 0)
end
Anchors.distance = distance

-- the longest rope at a point that keeps the whole ball around it free, 0 or less = none. gaps = how far away each solid is
function Anchors.rope(solids: { Solid }, gaps: { number }, x: number, y: number, z: number, play: number): number
	local rope = math.min(Anchors.Longest, y - Anchors.Feet - Anchors.Floor, play + Anchors.WALL - Anchors.Body - math.max(math.abs(x), math.abs(z)))
	for i, o in solids do
		local d = math.max(gaps[i] - Anchors.Body, 0)
		if d < rope then
			local over = y - Anchors.Feet - Anchors.Over - o.top
			rope = math.min(rope, if over > 0 then math.sqrt(d * d + over * over) else d)
		end
	end
	return rope
end

-- points along all glass tubes. Worked out once: every spot asks for them
local function beads(features: { Builder.Feature }): { Vector3 }
	local list: { Vector3 } = {}
	for _, f in features do
		if f.kind == "Tube" then
			for i = 0, 10 do
				table.insert(list, Curve.at(f, i / 10))
			end
		end
	end
	return list
end

-- cables, hoops and bars are no walls, but an anchor inside one looks wrong
local function tangled(features: { Builder.Feature }, tubes: { Vector3 }, x: number, y: number, z: number): boolean
	for _, at in tubes do
		if (at.X - x) ^ 2 + (at.Y - y) ^ 2 + (at.Z - z) ^ 2 < 64 then
			return true
		end
	end
	for _, f in features do
		if f.kind == "Portal" then
			for _, at in { f.a, f.b } do
				if (at.X - x) ^ 2 + (at.Z - z) ^ 2 < 64 and y < at.Y + 18 then
					return true
				end
			end
		end
		if f.kind == "Zip" or f.kind == "Ring" or f.kind == "Bar" or f.kind == "Rail" then
			local b = if f.kind == "Ring" then f.a else f.b
			local dx, dy, dz = b.X - f.a.X, b.Y - f.a.Y, b.Z - f.a.Z
			local square = math.max(dx * dx + dy * dy + dz * dz, 0.01)
			local t = math.clamp(((x - f.a.X) * dx + (y - f.a.Y) * dy + (z - f.a.Z) * dz) / square, 0, 1)
			local ex, ey, ez = x - f.a.X - dx * t, y - f.a.Y - dy * t, z - f.a.Z - dz * t
			if ex * ex + ey * ey + ez * ez < 49 then
				return true
			end
		end
	end
	return false
end

-- how much is going on around a point: tall things close by, best on both sides of it
local function charm(near: { Solid }, gaps: { number }, x: number, z: number): number
	local tall, between = 0, 0
	local sx, sz = 0, 0
	for i, o in near do
		if o.top >= 9 and gaps[i] > 5 and gaps[i] < 30 then
			local dx, dz = o.x - x, o.z - z
			local d = math.max(math.sqrt(dx * dx + dz * dz), 0.01)
			tall += 1
			if tall > 1 and (dx * sx + dz * sz) / d < -0.5 then
				between = 7
			end
			if tall == 1 then
				sx, sz = dx / d, dz / d
			end
		end
	end
	return math.min(tall, 4) * 2.5 + between
end

-- every spot of the arena where an anchor could hang
local function spots(rng: Random, solids: { Solid }, features: { Builder.Feature }, play: number): { Spot }
	local list: { Spot } = {}
	local near: { Solid }, gaps: { number } = {}, {}
	local tubes = beads(features)
	for i = -9, 9 do
		for k = -9, 9 do
			local x = math.round(i * GRID + rng:NextNumber(-3, 3))
			local z = math.round(k * GRID + rng:NextNumber(-3, 3))
			local luck = rng:NextNumber(0, 4)
			table.clear(near)
			table.clear(gaps)
			for _, o in solids do
				local gap = distance(o, x, z)
				if gap < 30 then
					table.insert(near, o)
					table.insert(gaps, gap)
				end
			end
			local extra = charm(near, gaps, x, z) + luck
			local best, launch = nil :: Spot?, nil :: Spot?
			for _, y in HEIGHTS do
				local rope = math.floor(Anchors.rope(near, gaps, x, y, z, play) * 8) / 8
				-- a long rope is the fun part, hanging low makes it easier to see and to reach
				local value = rope * 1.2 - (y - 19) * 0.7 + extra
				if rope >= Anchors.Shortest and (not best or value > best.value) and not tangled(features, tubes, x, y, z) then
					best = { x = x, z = z, y = y, rope = rope, value = value, kind = "Swing" }
				end
			end
			for _, y in LAUNCH_HEIGHTS do
				local rope = math.floor(Anchors.rope(near, gaps, x, y, z, play) * 8) / 8
				if rope >= Anchors.LaunchRoom and not tangled(features, tubes, x, y, z) then
					launch = { x = x, z = z, y = y, rope = rope, value = extra + 8 - (y - 15) * 0.5, kind = "Launch" }
					break
				end
			end
			if best then
				table.insert(list, best)
			end
			if launch then
				table.insert(list, launch)
			end
		end
	end
	return list
end

function Anchors.place(seed: number, platforms: { Builder.Platform }, features: { Builder.Feature }, scenery: { Builder.Scenery }, play: number): { Anchor }
	local rng = Random.new(seed + 4177)
	local solids = Anchors.solids(platforms, features, scenery)
	local list = spots(rng, solids, features, play)
	local chosen: { Anchor } = {}
	local launches = 0
	while #chosen < Anchors.Count do
		local wantsLaunch = #chosen % 3 == 2 and launches < Anchors.Launches
		local pick, pickValue = nil :: Spot?, -math.huge
		for _, s in list do
			if (s.kind == "Launch") ~= wantsLaunch then
				continue
			end
			local value = s.value
			if #chosen == 0 then -- the first one is seen from where everybody lands
				local d = math.sqrt((s.x - START.x) ^ 2 + (s.z - START.z) ^ 2)
				if d < 14 or d > 42 then
					continue
				end
				value -= math.abs(d - 24) * 0.3
			else
				local nearest, links = math.huge, 0
				for _, a in chosen do
					local d = math.sqrt((s.x - a.x) ^ 2 + (s.z - a.z) ^ 2)
					nearest = math.min(nearest, d)
					if d < Anchors.Hop then
						links += 1
					end
				end
				if nearest < Anchors.Apart or links == 0 then
					continue
				end
				value += math.min(links - 1, 2) * 4 -- ways round instead of one line
			end
			if value > pickValue then
				pick, pickValue = s, value
			end
		end
		if pick then
			table.insert(chosen, { id = #chosen + 1, kind = pick.kind, x = pick.x, y = pick.y, z = pick.z, rope = pick.rope })
			launches += if pick.kind == "Launch" then 1 else 0
		elseif wantsLaunch then
			launches = Anchors.Launches -- no room for one: swings take its place
		else
			break
		end
	end
	return chosen
end

return Anchors
