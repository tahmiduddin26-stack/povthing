--!strict
-- Big sections for the planets of GameConfig.Flow: a few huge rocks instead of many small platforms, and each of them has a job.
--   CLIMB   a tall one in terraces, with a chest on top
--   ESCAPE  cables from high spot to high spot, over the horde
--   BLOCK   long ridges the horde has to walk round
--   FIGHT   open ground to run circles on
-- Every planet has its own first sector round its centrepiece (Homes). Sectors 2 to 4 come out of a pool, sector 5 is one of the boss arenas.
-- The seed moves things a little and mirrors half of the runs, see Builder.

local Builder = require(script.Parent.Builder)
local Homes = require(script.Parent.Homes)
type Builder = Builder.Builder
type Rock = Builder.Platform?

local WOBBLE = 3

-- a rock somewhere near this spot
local function rock(b: Builder, x: number, z: number, top: number, half: number, halfZ: number): Rock
	x += b:random(-WOBBLE, WOBBLE)
	z += b:random(-WOBBLE, WOBBLE)
	for less = 0, 3 do -- a little smaller when a neighbour came too close
		local p = b:rock(x, z, top, half - less * 1.5, halfZ - less * 1.5, less < 3)
		if p then
			return p
		end
	end
	return nil
end

-- a slope on its side: 1, 0 = the right one before mirroring. Another side when there is no room, or none: rocks can be climbed anyway
local function ramp(b: Builder, p: Rock, dx: number, dz: number, half: number)
	dx *= b.flip
	for _, way in { { dx, dz }, { dz, dx }, { -dz, -dx }, { -dx, -dz } } do
		if b:ramp(p, way[1], way[2], half, true) then
			return
		end
	end
end

-- terraces on top of each other, pushed towards the wall so that the side to the middle is the stairs. The highest gets a chest
local function pile(b: Builder, x: number, z: number, half: number, halfZ: number, tops: { number }): (Rock, Rock)
	local first = rock(b, x, z, tops[1], half, halfZ)
	local top = first
	if first then -- may have become a little smaller
		half, halfZ = first.half, first.halfZ
	end
	for i = 2, #tops do
		if not top then
			break
		end
		local hx, hz = math.min(half * 0.64, half - 6.5), math.min(halfZ * 0.64, halfZ - 6.5)
		local slackX, slackZ = (half - hx - 5) * 0.8, (halfZ - hz - 5) * 0.8
		local out = b:upon(top, math.sign(x) * slackX, math.sign(z) * slackZ, tops[i], hx, hz)
		top, half, halfZ = out, hx, hz
	end
	b:chest(top)
	return first, top
end

local homes = Homes({ rock = rock, pile = pile, ramp = ramp })

local Big = {}

type Draw = (b: Builder) -> ()

-- planet 1: cliffs all round the centrepiece
local function garden(b: Builder)
	b:landmark(0, -14)
	-- climb: the great cliff in the corner, three terraces
	local cliff = rock(b, -80, -80, 10, 34, 32)
	local shelf = b:upon(cliff, -6, -6, 18, 21, 19)
	local crown = b:upon(shelf, -5, -4, 25, 11, 10)
	b:chest(crown)
	-- block: ridges on both sides, each with a way through
	local west = rock(b, -84, 26, 9, 10, 30)
	local east = rock(b, 82, 6, 11, 11, 36)
	-- escape: the tower in the other corner and the bridgehead between them
	local tower = rock(b, 84, -88, 14, 23, 20)
	local spire = b:upon(tower, 6, -4, 22, 12, 11)
	local north = rock(b, 4, -92, 12, 17, 13)
	b:zip(crown, north)
	b:zip(spire, north)
	-- a second, easier climb close to the start
	local hill = rock(b, 68, 84, 8, 26, 20)
	local top = b:upon(hill, 6, 4, 15, 13, 11)
	b:chest(top)
	b:zip(top, east)
	ramp(b, hill, -1, 0, 8)
	ramp(b, cliff, 1, 0, 9)
	rock(b, -66, 98, 7, 20, 11)
	ramp(b, west, 0, 1, 7)
	b:bouncer(-34, 62)
	b:bouncer(44, -52)
end

-- sectors 2 to 4
local pool: { Draw } = {
	-- a canyon from side to side, the horde comes through its three openings
	function(b)
		local left = rock(b, -78, -28, 13, 34, 13)
		local middle = rock(b, 4, -36, 13, 22, 12)
		local right = rock(b, 80, -24, 13, 32, 13)
		local watch = b:upon(left, -14, 0, 21, 13, 8.5)
		b:chest(watch)
		ramp(b, left, 0, 1, 9)
		ramp(b, right, 0, -1, 9)
		-- the far bank
		local mesa = rock(b, 58, -92, 10, 32, 19)
		local peak = b:upon(mesa, 10, -3, 19, 15, 11)
		b:chest(peak)
		local far = rock(b, -52, -94, 9, 28, 15)
		b:zip(peak, middle)
		b:zip(watch, far)
		-- the near bank stays open, with a place to go up on each side
		local hillA = rock(b, -84, 74, 9, 20, 24)
		local high = b:upon(hillA, -4, 4, 17, 11, 13)
		local hillB = rock(b, 84, 72, 12, 18, 26)
		b:zip(high, left)
		b:zip(hillB, right)
		ramp(b, hillA, 1, 0, 9)
		rock(b, 10, 98, 7, 22, 10)
		b:bouncer(40, 14)
		b:bouncer(-34, 60)
	end,
	-- one mountain in the north, foothills round the open ground
	function(b)
		local foot = rock(b, 0, -72, 8, 56, 34)
		local waist = b:upon(foot, 4, -4, 16, 38, 22)
		local peak = b:upon(waist, 6, -4, 25, 18, 12)
		b:chest(peak)
		ramp(b, foot, 0, 1, 12)
		local west = rock(b, -94, -14, 14, 15, 26)
		local east = rock(b, 94, -18, 14, 15, 24)
		b:zip(peak, west)
		b:zip(peak, east)
		local low = rock(b, -78, 74, 9, 26, 16)
		local top = b:upon(low, -6, 1, 17, 13, 10)
		b:chest(top)
		ramp(b, low, 1, 0, 9)
		local ridge = rock(b, 62, 62, 10, 12, 34)
		ramp(b, ridge, 0, -1, 8)
		b:zip(top, west)
		rock(b, 0, 100, 7, 20, 9)
		b:bouncer(-44, 20)
		b:bouncer(100, 44)
	end,
	-- a ring of tables, cables lead all the way round
	function(b)
		local n = rock(b, 0, -88, 15, 24, 17)
		local ne = rock(b, 80, -66, 11, 22, 22)
		local se = rock(b, 84, 34, 16, 18, 24)
		local sw = rock(b, -84, 40, 12, 20, 26)
		local nw = rock(b, -80, -62, 17, 22, 20)
		local crown = b:upon(n, 0, -2.5, 24, 13, 10)
		b:chest(crown)
		local shelf = b:upon(ne, 5, -5, 19, 12, 12)
		b:zip(crown, ne)
		b:zip(shelf, se)
		b:zip(crown, nw)
		b:zip(nw, sw)
		ramp(b, ne, -1, 0, 9)
		ramp(b, sw, 0, 1, 9)
		-- a low wall in the middle to run round
		rock(b, 0, -28, 8, 26, 9)
		local s = rock(b, 14, 94, 9, 32, 13)
		b:chest(s)
		b:bouncer(-46, 88)
		b:bouncer(46, -10)
	end,
	-- a long wall down the middle, doors at both ends
	function(b)
		local wall = rock(b, 0, -46, 12, 11, 46)
		local westFoot, west = pile(b, -76, -70, 34, 36, { 9, 18, 26 })
		local east = rock(b, 76, -76, 15, 32, 28)
		local a = rock(b, -84, 16, 11, 24, 18)
		local eastFoot, c = pile(b, 80, 14, 28, 30, { 9, 17 })
		local d = rock(b, -56, 88, 14, 38, 18)
		rock(b, 48, 92, 8, 34, 13)
		b:chest(d)
		b:zip(west, wall)
		b:zip(wall, east)
		b:zip(west, a)
		b:zip(c, east)
		ramp(b, westFoot, 1, 0, 8)
		ramp(b, eastFoot, 0, 1, 8)
		ramp(b, d, 1, 0, 8)
		b:bouncer(-34, 44)
		b:bouncer(36, -22)
	end,
	-- four plateaus and a crossroads
	function(b)
		local nwFoot, nw = pile(b, -68, -70, 42, 40, { 8, 16, 24 })
		local ne = rock(b, 70, -72, 13, 38, 34)
		local sw = rock(b, -72, 72, 13, 38, 32)
		local seFoot, se = pile(b, 70, 72, 42, 38, { 9, 17, 25 })
		local tower = b:upon(ne, 14, -8, 21, 14, 13)
		b:chest(tower)
		b:zip(nw, ne)
		b:zip(nw, sw)
		b:zip(se, ne)
		b:zip(sw, se)
		ramp(b, nwFoot, 0, 1, 9)
		ramp(b, seFoot, 0, -1, 9)
		ramp(b, ne, 0, 1, 9)
		b:bouncer(0, -40)
		b:bouncer(-60, 6)
		b:bouncer(0, 76)
	end,
	-- a spiral: every block a little higher than the one before
	function(b)
		local a = rock(b, 46, 64, 7, 24, 14)
		local c = rock(b, 92, 28, 10, 18, 26)
		local d = rock(b, 82, -36, 13, 24, 24)
		rock(b, 26, -80, 16, 24, 20)
		local f = rock(b, -38, -88, 19, 26, 18)
		local g, crown = pile(b, -86, -22, 26, 32, { 13, 24 })
		local h = rock(b, -78, 52, 10, 28, 20)
		rock(b, -20, 98, 8, 34, 11)
		b:chest(f)
		b:zip(crown, f)
		b:zip(crown, h)
		b:zip(f, d)
		b:zip(d, c)
		ramp(b, a, -1, 0, 8)
		ramp(b, g, 1, 0, 8)
		b:bouncer(0, -26)
		b:bouncer(-34, 40)
		b:bouncer(94, 86)
	end,
	-- two long ridges, a run between them
	function(b)
		local westFoot = rock(b, -58, -34, 9, 20, 72)
		local west = b:upon(westFoot, -3, -34, 18, 12, 26)
		local eastFoot = rock(b, 62, -20, 9, 20, 72)
		local east = b:upon(eastFoot, 3, 34, 18, 12, 26)
		b:chest(west)
		b:chest(east)
		local far = rock(b, -102, -70, 14, 11, 34)
		local side = rock(b, 104, -60, 13, 11, 36)
		local low = rock(b, -78, 82, 12, 34, 18)
		rock(b, 24, 96, 8, 30, 11)
		b:zip(west, eastFoot)
		b:zip(east, westFoot)
		b:zip(west, far)
		b:zip(east, side)
		ramp(b, low, 1, 0, 8)
		ramp(b, westFoot, 1, 0, 8)
		ramp(b, eastFoot, -1, 0, 8)
		b:bouncer(0, -88)
		b:bouncer(0, 64)
	end,
	-- a crater: a broken ring with one great peak in it
	function(b)
		local foot, peak = pile(b, 0, -58, 34, 30, { 9, 18, 26 })
		local nw = rock(b, -84, -86, 13, 28, 20)
		local ne = rock(b, 84, -86, 13, 28, 20)
		local w = rock(b, -98, -14, 11, 15, 32)
		local e = rock(b, 98, -14, 15, 15, 32)
		local sw = rock(b, -80, 72, 14, 28, 24)
		local seFoot, se = pile(b, 76, 74, 34, 28, { 8, 16 })
		b:chest(e)
		b:zip(peak, nw)
		b:zip(peak, ne)
		b:zip(sw, w)
		b:zip(se, e)
		ramp(b, foot, -1, 0, 8)
		ramp(b, sw, 1, 0, 8)
		ramp(b, seFoot, -1, 0, 8)
		rock(b, 0, 92, 7, 20, 10)
		b:bouncer(-52, 16)
		b:bouncer(56, 18)
	end,
	-- stepping stones for giants
	function(b)
		local tops = {}
		for i, at in
			{
				{ -90, -90, 10 },
				{ -30, -86, 15 },
				{ 32, -90, 9 },
				{ 92, -86, 17 },
				{ -62, -42, 17 },
				{ 0, -40, 9 },
				{ 62, -42, 13 },
				{ -94, 4, 9 },
				{ 94, 4, 9 },
			}
		do
			tops[i] = rock(b, at[1], at[2], at[3], 18, 14)
		end
		local westFoot, west = pile(b, -70, 70, 36, 34, { 8, 16, 24 })
		local east = rock(b, 72, 66, 14, 34, 24)
		b:chest(tops[4])
		b:chest(east)
		b:zip(west, tops[8])
		b:zip(tops[5], tops[2])
		b:zip(tops[7], tops[4])
		b:zip(east, tops[9])
		b:zip(tops[5], tops[1])
		ramp(b, westFoot, 1, 0, 8)
		ramp(b, east, 0, 1, 8)
		b:bouncer(40, 2)
		b:bouncer(-44, 4)
		b:bouncer(6, 84)
	end,
	-- an amphitheatre: a half circle of terraces, open to the south
	function(b)
		local foot = rock(b, 0, -86, 9, 60, 26)
		local tier = b:upon(foot, 0, -4, 17, 46, 16)
		local throne = b:upon(tier, 0, -2, 25, 18, 9)
		b:chest(throne)
		local westFoot, west = pile(b, -92, -20, 22, 34, { 9, 17 })
		local eastFoot, east = pile(b, 92, -20, 22, 34, { 9, 17 })
		local sw, se = rock(b, -80, 72, 13, 24, 26), rock(b, 80, 72, 13, 24, 26)
		b:zip(throne, west)
		b:zip(throne, east)
		b:zip(west, sw)
		b:zip(east, se)
		ramp(b, foot, 0, 1, 12)
		ramp(b, westFoot, 1, 0, 9)
		ramp(b, eastFoot, -1, 0, 9)
		rock(b, 0, 88, 8, 24, 11)
		b:bouncer(-40, 56)
		b:bouncer(40, 56)
	end,
	-- three fingers from the north, three from the south
	function(b)
		local a, c, d = rock(b, -76, -70, 14, 17, 42), rock(b, 0, -76, 11, 17, 38), rock(b, 76, -70, 16, 17, 42)
		local eFoot, e = pile(b, -84, 58, 24, 46, { 9, 18 })
		local f = rock(b, 0, 92, 8, 26, 15)
		local gFoot, g = pile(b, 84, 58, 24, 46, { 9, 18 })
		b:chest(d)
		b:zip(a, c)
		b:zip(c, d)
		b:zip(e, a)
		b:zip(g, d)
		ramp(b, a, 1, 0, 8)
		ramp(b, eFoot, 1, 0, 9)
		ramp(b, gFoot, -1, 0, 9)
		b:zip(e, f)
		b:bouncer(-42, 6)
		b:bouncer(42, 6)
		b:bouncer(0, -16)
	end,
	-- a high road from corner to corner
	function(b)
		local start = rock(b, -84, 78, 8, 28, 24)
		local a = rock(b, -72, 14, 12, 22, 20)
		local cFoot, c = pile(b, -42, -44, 28, 26, { 12, 20 })
		local d = rock(b, 26, -80, 16, 24, 20)
		local goal, crown = pile(b, 86, -80, 26, 30, { 13, 23 })
		local side = rock(b, 82, 4, 11, 26, 26)
		local low = rock(b, 58, 84, 13, 36, 20)
		local corner = rock(b, -92, -92, 9, 19, 16)
		b:chest(low)
		b:zip(crown, d)
		b:zip(crown, side)
		b:zip(d, c)
		b:zip(c, a)
		b:zip(low, side)
		b:zip(c, corner)
		ramp(b, start, 1, 0, 9)
		ramp(b, low, -1, 0, 8)
		ramp(b, goal, 0, 1, 7)
		ramp(b, cFoot, 1, 0, 8)
		b:bouncer(32, -14)
		b:bouncer(-28, 66)
	end,
}

-- the boss: flat and open, only the edge gives shelter
local bosses: { Draw } = {
	-- a rock in every corner
	function(b)
		b:landmark(0, -97)
		local nw = rock(b, -90, -86, 9, 22, 22)
		local ne = rock(b, 90, -86, 9, 22, 22)
		local sw = rock(b, -94, 86, 8, 18, 22)
		local se = rock(b, 94, 86, 8, 18, 22)
		b:upon(nw, -4, -4, 16, 12, 12)
		b:upon(ne, 4, -4, 16, 12, 12)
		ramp(b, sw, 1, 0, 9)
		ramp(b, se, -1, 0, 9)
	end,
	-- long banks on both sides
	function(b)
		b:landmark(0, -97)
		local w, e = rock(b, -98, -20, 9, 16, 48), rock(b, 98, -20, 9, 16, 48)
		b:upon(w, -2, -24, 16, 9, 18)
		b:upon(e, 2, 24, 16, 9, 18)
		ramp(b, w, 0, 1, 9)
		ramp(b, e, 0, 1, 9)
	end,
	-- shelter in the two far corners, low steps behind the start
	function(b)
		b:landmark(0, -97)
		pile(b, -86, -82, 28, 28, { 8, 16 })
		pile(b, 86, -82, 28, 28, { 8, 16 })
		local s = rock(b, 0, 102, 7, 44, 11)
		ramp(b, s, 1, 0, 8)
		ramp(b, s, -1, 0, 8)
	end,
	-- crosswise: one high corner here, one there
	function(b)
		b:landmark(0, -97)
		local a = pile(b, -84, 78, 30, 28, { 8, 16 })
		local c = pile(b, 84, -80, 30, 28, { 8, 16 })
		rock(b, 96, 84, 8, 16, 20)
		rock(b, -96, -80, 8, 16, 20)
		ramp(b, a, 1, 0, 9)
		ramp(b, c, 0, 1, 9)
	end,
}

-- what stands in sector `area` (1 to 5) of a planet. `id` = of its recipe, a night planet has the one of its day
function Big.pick(planet: number, area: number, id: string): Draw
	if area == 1 then
		return homes[id] or garden
	elseif area == 5 then
		return bosses[(planet - 1) % #bosses + 1]
	end
	return pool[((planet - 1) * 5 + area - 2) % #pool + 1]
end

return Big
