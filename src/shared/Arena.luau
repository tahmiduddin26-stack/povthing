--!strict
-- Where the platforms of an arena stand and how they sink. Client and server build the same arena from the same seed.
-- All positions are relative to the arena centre, y = 0 is the floor the monsters walk on.

local GameConfig = require(script.Parent.GameConfig)
local Anchors = require(script.Parent.Layouts.Anchors)
local Big = require(script.Parent.Layouts.Big)
local Brittle = require(script.Parent.Brittle)
local Builder = require(script.Parent.Layouts.Builder)
local Recipes = require(script.Parent.Layouts.Recipes)
local P = GameConfig.Platform

export type Kind = Builder.Kind
export type Platform = Builder.Platform
export type FeatureKind = Builder.FeatureKind
export type Feature = Builder.Feature -- see PARKOUR.md and Layouts/Builder
export type Scenery = Builder.Scenery -- solid parts of the centrepiece, y from bottom to top
export type Prop = { index: number, x: number, z: number, turn: number }
export type Landmark = { model: string, x: number, z: number, turn: number } -- turn in degrees, always a multiple of 90
export type Anchor = Anchors.Anchor -- what the hook swings on, see shared/Swings
export type Layout = {
	platforms: { Platform },
	features: { Feature },
	anchors: { Anchor },
	landmark: Landmark?,
	scenery: { Scenery },
	chests: { Vector3 }, -- on top of the rocks
	perches: { Platform }, -- tops of walls and of the centrepiece: monsters pile up against them too
	props: { Prop },
	half: number,
	play: number, -- half a width that can be walked on
	scale: number, -- how much smaller than drawn it is, on x and z
}

local Arena = {}

local HALF = GameConfig.Arena.Tiles * GameConfig.Arena.TileSize / 2
Arena.HALF = HALF
Arena.PLAY_HALF = HALF - 8 -- nobody gets closer to the wall than this. In a boss arena it is less: `half` and `play` of the layout count

local EDGE = 8
local BOSS_AREA = 5
local BOSS_HALF = GameConfig.Arena.Tiles * GameConfig.Arena.BossTileSize / 2

-- the shape of a planet's centrepiece, nil while it has not been built
local function centrepiece(id: string): Builder.Centrepiece?
	local folder = script.Parent:FindFirstChild("Landmarks")
	local module = folder and folder:FindFirstChild(id)
	return if module then (require :: any)(module) else nil
end

-- decoration outside the walls
local function scatterProps(rng: Random, half: number): { Prop }
	local props: { Prop } = {}
	for i = 1, 34 do
		local along = rng:NextNumber(-half - 20, half + 20)
		local out = half + rng:NextNumber(12, 40)
		local side = i % 4
		local x = if side == 0 then along elseif side == 1 then along elseif side == 2 then out else -out
		local z = if side == 0 then out elseif side == 1 then -out else along
		table.insert(props, { index = rng:NextInteger(1, 5), x = x, z = z, turn = rng:NextNumber(0, 360) })
	end
	return props
end

local PERCH_LOW = 4 -- studs: lower than this a monster reaches you from the floor

-- Everything high a player can stand on that is no platform. Their ids go on after the platforms.
function Arena.perches(platforms: { Platform }, features: { Feature }, scenery: { Scenery }): { Platform }
	local list: { Platform } = {}
	local function add(x: number, z: number, half: number, halfZ: number, top: number, bottom: number)
		if top < PERCH_LOW then
			return
		end
		for _, p in platforms do
			-- a platform lies on it or hangs over its middle
			if p.travel == 0 and p.top > top - 1 and math.abs(x - p.x) < p.half and math.abs(z - p.z) < p.halfZ then
				return
			end
		end
		table.insert(list, {
			id = #platforms + #list + 1,
			kind = "Perch",
			x = x,
			z = z,
			top = top,
			half = half,
			halfZ = halfZ,
			hold = 0,
			travel = 0,
			alongX = false,
			phase = 0,
			angle = 0,
			bottom = bottom,
		})
	end
	for _, b in scenery do
		add(b.x, b.z, b.half, b.halfZ, b.top, b.bottom)
	end
	for _, f in features do
		if f.kind == "Wall" then
			local dx, dz = math.abs(f.b.X - f.a.X) / 2, math.abs(f.b.Z - f.a.Z) / 2
			if math.min(dx, dz) < 0.5 then -- the few that stand askew are left to the leaping packs
				add((f.a.X + f.b.X) / 2, (f.a.Z + f.b.Z) / 2, math.max(dx, 1), math.max(dz, 1), f.a.Y + f.height, f.a.Y)
			end
		end
	end
	return list
end

local DAY = 25 -- a night planet (31 to 50) has the shape of the planet this many places before it

local function recipeOf(planet: number): Recipes.Recipe
	return Recipes[planet] or Recipes[(planet - 1) % DAY + 1]
end

-- sectors 2, 3 and 4 play in other parts of the planet: laid out like planets this many places further on, without their centrepiece
local AWAY = { [2] = 7, [3] = 13, [4] = 18 }

-- `planet` = index in Worlds.list: it decides the shape, the seed only the details. `area` = 1 to 5, the sector.
-- The first and the last area are around the planet's own centrepiece
function Arena.make(seed: number, planet: number?, area: number?): Layout
	local rng = Random.new(seed)
	local home = planet or 1
	local away = AWAY[area or 1]
	local recipe = if away then Recipes[(home - 1 + away) % #Recipes + 1] else recipeOf(home)
	local piece = if away then nil else centrepiece(recipe.id)
	local half = if area == BOSS_AREA then BOSS_HALF else HALF
	local scale = (half - EDGE) / Arena.PLAY_HALF
	local builder = Builder.new(rng, piece, scale)
	if GameConfig.Flow.Planets[home] then
		Big.pick(home, area or 1, recipe.id)(builder)
	else
		recipe.draw(builder)
	end
	Brittle.pick(seed, builder, area == BOSS_AREA)
	builder:fit()
	local mark = builder.mark
	return {
		platforms = builder.platforms,
		features = builder.features,
		anchors = Anchors.place(seed, builder.platforms, builder.features, builder.scenery, half - EDGE),
		landmark = if mark and piece then { model = `Landmark{recipe.id}`, x = mark.x, z = mark.z, turn = mark.turn } else nil,
		scenery = builder.scenery,
		chests = builder.chests,
		perches = Arena.perches(builder.platforms, builder.features, builder.scenery),
		props = scatterProps(rng, half),
		half = half,
		play = half - EDGE,
		scale = scale,
	}
end

-- inside a rock, or closer to one than `room`
function Arena.inRock(layout: Layout, x: number, z: number, room: number): boolean
	for _, p in layout.platforms do
		if p.kind == "Rock" and math.abs(x - p.x) < p.half + room and math.abs(z - p.z) < p.halfZ + room then
			return true
		end
	end
	return false
end

-- the closest spot next to the rocks, for something that has to stand on the floor
function Arena.beside(layout: Layout, x: number, z: number, room: number): (number, number)
	for _ = 1, 3 do
		for _, p in layout.platforms do
			local dx, dz = x - p.x, z - p.z
			local inX, inZ = p.half + room - math.abs(dx), p.halfZ + room - math.abs(dz)
			if p.kind == "Rock" and inX > 0 and inZ > 0 then
				if inX < inZ and math.abs(p.x) + p.half + room < layout.play then
					x += if dx > 0 then inX else -inX
				else
					z += if dz > 0 then inZ else -inZ
				end
			end
		end
	end
	return x, z
end

-- a wide open place for something everybody has to see: as near to the centre as it goes, `wide` studs free to both sides, `behind`
-- to the north, `front` to the south, where the camera stands. Every map has one within 14 studs, in Studio try all planets again
-- after changing layouts
local OVERHEAD = { Zip = true, Bar = true, Rail = true, Ring = true } :: { [string]: boolean }

function Arena.open(layout: Layout, wide: number, behind: number, front: number): (number, number)
	local boxes: { { number } } = {}
	for _, p in layout.platforms do
		local reach = if p.kind == "Lift" then 0 else p.travel
		table.insert(boxes, { p.x, p.z, p.half + reach, p.halfZ + reach })
	end
	for _, s in layout.scenery do
		table.insert(boxes, { s.x, s.z, s.half, s.halfZ })
	end
	for _, f in layout.features do
		local a, b = f.a, f.b or f.a
		if f.kind == "Portal" or f.kind == "Geyser" then -- two ends with nothing between them
			table.insert(boxes, { a.X, a.Z, 4, 4 })
			table.insert(boxes, { b.X, b.Z, 4, 4 })
		elseif not OVERHEAD[f.kind] then
			table.insert(boxes, { (a.X + b.X) / 2, (a.Z + b.Z) / 2, math.abs(a.X - b.X) / 2 + 2, math.abs(a.Z - b.Z) / 2 + 2 })
		end
	end
	-- the space it takes from what stands there
	local function blocked(x: number, z: number): number
		local sum = 0
		for _, b in boxes do
			local w = math.min(x + wide, b[1] + b[3]) - math.max(x - wide, b[1] - b[3])
			local d = math.min(z + front, b[2] + b[4]) - math.max(z - behind, b[2] - b[4])
			if w > 0 and d > 0 then
				sum += w * d
			end
		end
		return sum
	end
	local bestX, bestZ, best = 0, 0, math.huge
	for x = -30, 30, 2 do
		for z = -30, 30, 2 do
			local cost = math.sqrt(x * x + z * z) + blocked(x, z) * 100
			if cost < best then
				bestX, bestZ, best = x, z, cost
			end
		end
	end
	return bestX, bestZ
end

-- the colour of everything a player can use on this planet
function Arena.accent(planet: number): Color3
	return Color3.fromHex(recipeOf(planet).accent)
end

-- where on its wheel a cabin is, radians, 0 = out to the side
function Arena.turn(p: Platform, clock: number): number
	return p.phase * math.pi * 2 + clock * P.WheelSpeed / p.travel
end

-- how far the arm of a metronome leans over, radians
function Arena.lean(p: Platform, clock: number): number
	return math.asin(p.travel / p.top) * math.sin((clock / P.BeatTime + p.phase) * math.pi * 2)
end

-- how far a moving platform is from its x, z right now. An Orbit circles x, z at `travel` studs (alongX = clockwise from above).
function Arena.offset(p: Platform, clock: number): (number, number)
	if p.travel == 0 or p.kind == "Lift" then
		return 0, 0
	elseif p.kind == "Orbit" then
		local a = p.phase * math.pi * 2 + clock * P.OrbitSpeed / p.travel * (if p.alongX then 1 else -1)
		return math.cos(a) * p.travel, math.sin(a) * p.travel
	end
	local d
	if p.kind == "Wheel" then
		d = math.cos(Arena.turn(p, clock)) * p.travel
	elseif p.kind == "Metronome" then
		d = math.sin(Arena.lean(p, clock)) * p.top
	else
		d = math.sin((clock / P.MoverTime + p.phase) * math.pi * 2) * p.travel
	end
	if p.alongX then
		return d, 0
	end
	return 0, d
end

-- the middle of a platform right now: x, extra height (a Lift goes from top to top + travel, a Wheel to top + 2 travel, a Metronome dips below its top), z
function Arena.place(p: Platform, clock: number): (number, number, number)
	if p.kind == "Lift" then
		return p.x, (0.5 - 0.5 * math.cos((clock / P.LiftTime + p.phase) * math.pi * 2)) * p.travel, p.z
	end
	local x, z = Arena.offset(p, clock)
	local y = 0
	if p.kind == "Wheel" then
		y = (1 + math.sin(Arena.turn(p, clock))) * p.travel
	elseif p.kind == "Metronome" then
		y = (math.cos(Arena.lean(p, clock)) - 1) * p.top
	end
	return p.x + x, y, p.z + z
end

-- how far a platform has sunk. `touched` = run clock of the first touch, `hold` = seconds it holds.
-- Returns the drop in studs and whether the whole trip is over.
function Arena.drop(p: Platform, touched: number, hold: number, clock: number): (number, boolean)
	local t = clock - touched - hold
	if p.brittle and t >= P.SinkTime then -- it is gone
		return p.top + 1.5, false
	end
	local depth = p.top + 1.5 + (if p.kind == "Lift" then p.travel elseif p.kind == "Wheel" then p.travel * 2 else 0)
	if t < 0 then
		return 0, false
	elseif t < P.SinkTime then
		local k = t / P.SinkTime
		return depth * k * k, false
	elseif t < P.SinkTime + P.DownTime then
		return depth, false
	elseif t < P.SinkTime + P.DownTime + P.RiseTime then
		local k = (t - P.SinkTime - P.DownTime) / P.RiseTime
		return depth * (1 - k) * (1 - k), false
	end
	return 0, true
end

return Arena
