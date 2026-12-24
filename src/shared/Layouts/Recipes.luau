--!strict
-- One arena recipe per planet, in the order of Worlds.list. A planet keeps its shape in every run,
-- the seed only moves the details. `accent` = the colour of everything you can use, it must stand out from the ground.

local Builder = require(script.Parent.Builder)
local Round = require(script.Parent.Round)
local Rows = require(script.Parent.Rows)
local Shows = require(script.Parent.Shows)
local Wild = require(script.Parent.Wild)
type Builder = Builder.Builder
export type Recipe = { id: string, shape: string, accent: string, draw: (b: Builder) -> () }

local Recipes: { Recipe } = {
	{
		id = "Gardens",
		shape = "flower beds",
		accent = "FFB52E",
		draw = function(b)
			b:landmark(0, -12)
			local stones = Round.flower(b, { z = -12, petals = 6, radius = 76, petal = 22, beds = 6 })
			b:ramp(b:slab(0, 88, 6, 11, 6), 0, 1)
			b:zip(stones[3], stones[2])
			b:zip(stones[4], stones[1])
			b:spread({ nets = 1 })
		end,
	},
	{
		id = "Sands",
		shape = "temple avenue with stone stairs",
		accent = "2FD6E8",
		draw = function(b)
			b:landmark(0, -84)
			Rows.avenue(b, {
				obelisks = { -44, -8, 44, 80 },
				stairs = { { x = 57, half = 8, top = 7 }, { x = 81, half = 8, top = 12 }, { x = 105, half = 8, top = 17 } },
				rows = { -92, -46, 0, 46, 92 },
				deep = 17,
			})
			b:cannon(0, 106, 0, 0)
			b:bouncer(0, 62)
			b:spread({ zips = 4, ramps = 2, nets = 2, bars = 2 })
		end,
	},
	{
		id = "Shroom",
		shape = "field of bouncing caps",
		accent = "FFE14A",
		draw = function(b)
			b:landmark(-50, -56)
			b.gap = 5
			for _, at in { { 60, 70 }, { -64, 62 }, { 62, -6 }, { 0, 92 } } do
				b:step(at[1], at[2], 10, 10)
			end
			Wild.scatter(b, {
				sorts = {
					{ count = 6, half = { 9, 11 }, top = { 9, 12 } },
					{ count = 12, half = { 5, 6.5 }, top = { 6, 9 } },
					{ count = 14, half = { 3.4, 4 }, top = { 14, 19 } },
				},
				bouncers = 16,
			})
			b:spread({ fans = 3, zips = 3, rings = 2 })
		end,
	},
	{
		id = "Docks",
		shape = "piers like a comb, ferries between them",
		accent = "FF8A1F",
		draw = function(b)
			b:landmark(0, -72)
			Rows.piers(b, { west = { -104, -56, -8, 40, 88 }, east = { -80, -32, 16, 64, 108 }, ferries = { 58, 82, 106, -36 } })
			b:spread({ nets = 2, ramps = 2, rails = 4, zips = 3, bars = 2 })
		end,
	},
	{
		id = "Candy",
		shape = "lollipop swirl",
		accent = "3FE0FF",
		draw = function(b)
			b:landmark(0, -14)
			b.gap, b.crumble = 3, 0.12
			Round.spiral(b, { z = -14, from = 44, start = 128, turns = 1.85, grow = 30, gap = 17.6, low = 5.5, high = 17, half = 4.6 })
			for _, x in { -98, 98 } do
				b:cannon(x, 92, 0, -14, true)
				b:slab(x * 0.92, -92, 8, 12, 12, true)
			end
			b:spread({ rings = 4, zips = 4, rails = 2 })
		end,
	},
	{
		id = "Neon",
		shape = "rooftop canyon",
		accent = "FFF04A",
		draw = function(b)
			b:landmark(0, -70)
			Rows.blocks(b, { columns = { 38, 71, 104 }, rows = { -101, -62, -23, 16, 55, 94 }, half = { 10, 12 }, tops = { 10, 14, 18, 8, 16 } })
			b:wall(0, 52, 0, 72, 15)
			b:wall(0, 84, 0, 104, 15)
			b:bouncer(12, 62)
			b:bouncer(-12, 94)
			b:spread({ zips = 7, nets = 5, rails = 3, fans = 2 })
		end,
	},
	{
		id = "Honey",
		shape = "honeycomb",
		accent = "4A6BFF",
		draw = function(b)
			b.gap = 1
			b:landmark(0, -56)
			b.crumble = 0.15
			Wild.hive(b, {
				z = 10,
				size = 38,
				cells = { { 0, 0 }, { 0, 1 }, { 0, -1 }, { 1, 0 }, { 1, -1 }, { -1, 0 }, { -1, -1 } },
				half = 4.4,
				tops = { 11, 7 },
			})
			b.gap = 4
			b:fan(57, 43, 24)
			b:fan(-57, 43, 24)
			b:bouncer(57, -23)
			b:bouncer(-57, -23)
			b:bouncer(0, 76)
			for _, x in { -100, 100 } do
				b:slab(x, 94, 13, 10, 10)
				b:slab(x, -76, 13, 10, 10)
			end
			b:spread({ rails = 4, zips = 4, bars = 3, nets = 2 })
		end,
	},
	{
		id = "Hollow",
		shape = "spider web",
		accent = "FF9A2E",
		draw = function(b)
			b:landmark(0, -16)
			Round.web(b, { z = -16, spokes = 8, rings = { { radius = 47, top = 14 }, { radius = 74, top = 11 }, { radius = 103, top = 9 } }, threads = 2 })
			for _, x in { -104, 104 } do
				b:tower(x, 90, 15)
				b:tower(x, -106, 15)
				b:step(x * 0.76, 63, 9, 4.4)
				b:step(x * 0.76, -95, 9, 4.4)
			end
			for i, x in { -58, 0, 58 } do
				b:wall(x - 10, 100 - i % 2 * 4, x + 10, 100 - i % 2 * 4, 14, true)
			end
			b:spread({ nets = 4, zips = 4 })
		end,
	},
	{
		id = "Lagoon",
		shape = "atoll of lily pads",
		accent = "FF5FA8",
		draw = function(b)
			b:landmark(0, -22)
			b:lift(-32, 58, 3, 14)
			b:lift(32, 58, 3, 14)
			Round.atoll(b, { z = -4, near = 60, far = 106, opening = 38, count = 40 })
			b:bouncer(0, 96)
			b:mover(0, 72, 6, 12, true)
			b:spread({ rings = 5, fans = 2, zips = 3, ramps = 2 })
		end,
	},
	{
		id = "Diner",
		shape = "counters and conveyor belts",
		accent = "3FE07A",
		draw = function(b)
			b:landmark(-88, 14)
			Rows.lanes(b, {
				counters = { { z = -106, top = 10 }, { z = -54, top = 9 }, { z = 58, top = 8 }, { z = 108, top = 12 } },
				belts = { { z = -80, top = 7 }, { z = -29, top = 6 }, { z = 83, top = 7 } },
				half = 16,
			})
			b:tower(44, 4, 14)
			b:step(24, -5, 8, 4.5)
			b:step(38, 38, 8, 4.5)
			b:tower(72, 30, 17)
			b:tower(104, 6, 14)
			b:bouncer(74, 4)
			b:spread({ rails = 6, zips = 4, bars = 3, nets = 2 })
		end,
	},
	{
		id = "Bone",
		shape = "backbone and ribs",
		accent = "FF4F9A",
		draw = function(b)
			b:landmark(-90, -18)
			Rows.ribs(b, { z = -18, from = -52, every = 18, count = 9, north = { -45, -75, -105 }, south = { 9, 39, 69 }, tops = { 11, 8, 6 }, lean = 1.2 })
			for _, x in { -100, -64 } do
				b:tower(x, -96, 16)
				b:tower(x, 46, 16)
			end
			for x = -94, 98, 32 do
				b:step(x, 104, 7 + b:random(-1, 3), 5)
			end
			b:spread({ bars = 7, zips = 5, rails = 3, nets = 2 })
		end,
	},
	{
		id = "Glacier",
		shape = "a few huge ice floes",
		accent = "FF7A2E",
		draw = function(b)
			b:landmark(58, -64)
			b.gap = 11
			for _, at in { { -72, -52 }, { -66, 58 }, { 64, 60 }, { 0, 84 } } do
				b:slab(at[1], at[2], b:random(6, 9), b:random(16, 21), b:random(14, 18))
			end
			b:slab(-72, 3, b:random(9, 12), 14, 22)
			b:slab(76, 2, b:random(9, 12), 14, 22)
			b:slab(-10, -66, b:random(9, 12), 22, 15)
			b.gap = 4
			b:step(-31, 74, 11, 4.4, true)
			b:step(31, 74, 11, 4.4, true)
			b.gap = 11
			Wild.scatter(b, { sorts = { { count = 5, half = { 14, 20 }, top = { 6, 12 }, long = 0.6 } }, bouncers = 0 })
			b.gap = 4
			Wild.scatter(b, { sorts = { { count = 9, half = { 4, 4.5 }, top = { 9, 15 } } }, bouncers = 3 })
			b:spread({ ramps = 5, zips = 4, walls = 4, rails = 3, nets = 2 })
		end,
	},
	{
		id = "Molten",
		shape = "two fortresses",
		accent = "3FE8FF",
		draw = function(b)
			b:landmark(0, -78)
			local west = Wild.fort(b, -80, -8, 28, 1)
			local east = Wild.fort(b, 80, -8, 28, -1)
			b:rail(west[1], east[1])
			b:rail(west[2], east[2])
			b:cannon(-60, -8, 80, -8, true)
			b:cannon(60, -8, -80, -8, true)
			for _, x in { -26, 0, 26 } do
				b:step(x, -36, 10, 5)
				b:step(x, 2, 8, 5)
			end
			for i, x in { -108, -84, -60, -36, -12, 12, 36, 60, 84, 108 } do
				b:step(x, if i % 2 == 0 then 46 else 66, if i % 2 == 0 then 7 else 11, 5)
				if i % 3 ~= 0 then
					b:slab(x, 90, 6, 9, 5, true)
				end
			end
			for _, x in { -104, -72, -40, 40, 72, 104 } do
				b:step(x, -66, 9, 5, true)
				b:step(x + 8, -92, 13, 5, true)
			end
			b:spread({ zips = 4, nets = 4, ramps = 2, bars = 3 })
		end,
	},
	{
		id = "Cocoa",
		shape = "winding river canyon",
		accent = "4FF0C8",
		draw = function(b)
			b.jitter = 1
			b:landmark(0, -62)
			Rows.river(b, { swing = 40, bend = 32, bank = { 30, 54, 78, 102 }, tops = { 6, 11, 16, 20 }, rows = 9, half = 7.5 })
			b:mover(39.5, 81, 5.5, 7, true)
			b:mover(22, 108, 5.5, 7, true)
			b:spread({ zips = 6, rings = 3, bars = 4, nets = 3, fans = 2 })
		end,
	},
	{
		id = "Arcade",
		shape = "pinball table",
		accent = "FF4FB0",
		draw = function(b)
			b:landmark(0, -44)
			Wild.pinball(b, { z = -6, arc = 104, posts = 10 })
			b:spread({ rings = 4, zips = 3, bars = 2 })
		end,
	},
	{
		id = "Reef",
		shape = "waves rolling out of a corner",
		accent = "FF6B5A",
		draw = function(b)
			b:landmark(-88, -88)
			Round.waves(b, { arcs = { 102, 132, 162, 236, 266 }, gap = 19, low = 6, high = 15 })
			b:lift(54, -44, 3, 17)
			b:lift(-44, 54, 3, 17)
			for _, at in { { 50, -70 }, { 72, -66 }, { -70, 50 }, { -66, 72 } } do -- the way across the trench
				b:step(at[1], at[2], 8, 4.4)
			end
			b:spread({ rings = 5, fans = 4, bars = 4, zips = 4, rails = 4 })
		end,
	},
	{
		id = "Picnic",
		shape = "chequered blanket",
		accent = "FFD93D",
		draw = function(b)
			b:landmark(53, -53)
			Rows.squares(b, { cell = 22, half = 7.2, tops = { 6, 9 } })
			for _, at in { { -66, 22 * 2 }, { -66, -44 }, { 22, 88 }, { 88, 22 }, { -22, -66 }, { 0, 66 } } do
				b:bouncer(at[1], at[2], true)
			end
			b:spread({ zips = 4, rails = 4, rings = 3 })
		end,
	},
	{
		id = "Swamp",
		shape = "figure of eight of stepping stones",
		accent = "FF8AE0",
		draw = function(b)
			b:landmark(-56, -24)
			b.gap, b.crumble = 3, 0.25
			Round.eight(b, { z = -24, wide = 104, deep = 70, gap = 13, half = 3.5, low = 5.5, high = 9 })
			b.gap = 4
			b:tower(58, -24, 20, 7)
			b:lift(58, -46, 3, 18, 4.5)
			b:lift(58, -2, 3, 18, 4.5)
			for i = 0, 11 do
				b:step(-105 + i * 19, 88 + 14 * math.sin(i * 1.05), if i % 3 == 0 then 11 else 7, 4.2)
			end
			b:spread({ bars = 9, zips = 4, nets = 1, fans = 2, rails = 3 })
		end,
	},
	{
		id = "Wreck",
		shape = "three stranded ships",
		accent = "2EE6D0",
		draw = function(b)
			b:landmark(0, -40)
			local north = Wild.ship(b, 0, -94, true, 1)
			local west, westDecks = Wild.ship(b, -86, 26, false, -1)
			local east, eastDecks = Wild.ship(b, 86, 26, false, 1)
			b:zip(north, westDecks[6])
			b:zip(north, eastDecks[1])
			b:rail(west, east)
			for _, x in { -40, 0, 40 } do
				b:mover(x, 104, 6, 9, true, nil, 7, 5)
			end
			for _, x in { -1, 1 } do
				b:step(x * 82, -46, 8, 5)
				b:step(x * 72, -68, 7, 5)
				b:step(x * 68, 96, 7, 5)
			end
			b.gap = 7 -- monsters run along the hulls
			Wild.scatter(b, { sorts = { { count = 16, half = { 3.6, 5 }, top = { 5.5, 9 } } }, bouncers = 2 })
			b.gap = 4
			b:cannon(-104, -96, 0, -20, true)
			b:cannon(104, -96, 0, -20, true)
			b:spread({ nets = 7, zips = 3, bars = 3, rails = 3, ramps = 2 })
		end,
	},
	{
		id = "Sundae",
		shape = "three scoops",
		accent = "5A6BFF",
		draw = function(b)
			b:landmark(0, -62)
			local low = { radius = 38, count = 10, top = 7, half = 5 }
			local high = { radius = 20.5, count = 5, top = 14, half = 4.6 }
			for _, x in { -74, 74 } do
				Round.hill(b, x, 56, { high, low }, 21)
				b:lift(x, -4, 3, 18, 6)
				b:slab(x, -34, 10, 9, 9)
				b:slab(x * 1.2, -70, 6, 10, 10)
			end
			Round.hill(b, 0, -62, { { radius = 43, count = 10, top = 9, half = 5 } })
			b:bouncer(0, 64)
			b:spread({ zips = 6, rings = 4, rails = 4, fans = 2, bars = 3 })
		end,
	},
	{
		id = "Forge",
		shape = "clockwork: orbiting platforms on a dial",
		accent = "4FE8FF",
		draw = function(b)
			b:landmark(0, -18)
			Round.clock(b, { z = -18, rim = 95, hands = { { radius = 71, count = 9, top = 9 } }, gear = 18 })
			for _, at in { { -46, -18 }, { 46, -18 }, { -34, -52 }, { 34, -52 }, { 0, -66 }, { -36, 16 }, { 36, 16 } } do
				b:step(at[1], at[2], 13, 4.6)
			end
			for _, x in { -104, 104 } do
				b:lift(x, -104, 3, 18)
			end
			for _, x in { -40, 0, 40 } do
				b:slab(x, 108, 7, 12, 5)
			end
			b:spread({ zips = 5, rails = 6, bars = 1, nets = 3, walls = 2 })
		end,
	},
	{
		id = "Sunken",
		shape = "square labyrinth of ruined walls",
		accent = "FFB03A",
		draw = function(b)
			b:landmark(0, -14)
			Wild.maze(b, { z = -12, inner = 60, outer = 96, height = 15 })
			for _, at in { { -45, -36 }, { 45, -36 }, { -45, -4 }, { 45, -4 }, { -44, 26 }, { 44, 26 } } do
				b:step(at[1], at[2], 8, 4.8)
			end
			for x = -100, 100, 25 do
				b:step(x, 102, if x % 50 == 0 then 12 else 6, 5)
			end
			b:spread({ nets = 3, zips = 4, fans = 2, rings = 3 })
		end,
	},
	{
		id = "Jungle",
		shape = "treetop village",
		accent = "FF5AC8",
		draw = function(b)
			b:landmark(0, -44)
			local trunks: { Builder.Platform? } = {}
			for _, x in { -1, 1 } do
				for i, tree in { { 92, -88, 19 }, { 48, -90, 23 }, { 52, -34, 18 }, { 96, -8, 22 }, { 52, 48, 24 }, { 97, 90, 18 } } do
					table.insert(trunks, Wild.tree(b, x * tree[1], tree[2], tree[3], i))
				end
			end
			b:step(-52, 7, 7, 4.4)
			b:step(52, 7, 7, 4.4)
			table.insert(trunks, Wild.tree(b, 0, 84, 20, 2))
			b:zip(trunks[5], trunks[13])
			b:zip(trunks[11], trunks[13])
			b:spread({ bars = 4, zips = 8, rails = 3, fans = 3, nets = 2 })
		end,
	},
	{
		id = "Station",
		shape = "station cross inside a loop of rails",
		accent = "FF9A1F",
		draw = function(b)
			b:landmark(0, -16)
			Rows.cross(b, { z = -16, arm = { 36, 62, 91 }, loop = 70, panel = 44 })
			b:slab(0, 50, 9, 6, 9)
			for _, x in { -1, 1 } do
				b:lift(x * 98, -86, 3, 19)
				b:lift(x * 98, 58, 3, 19)
				b:slab(x * 98, 96, 12, 13, 13)
				b:slab(x * 52, 100, 8, 13, 9)
				b:slab(x * 46, -108, 8, 13, 8)
				b:orbit(x * 104, 22, 9, 1, 14, 4)
				b:wall(x * 66, 6, x * 82, 6, 16)
				b:wall(x * 66, -38, x * 82, -38, 16)
			end
			b:spread({ zips = 5, rings = 4, fans = 3, nets = 3, bars = 2 })
		end,
	},
	{
		id = "Cosmos",
		shape = "a star with moons round its tips",
		accent = "FFD23F",
		draw = function(b)
			b:landmark(0, -12)
			local corners, tips = Round.star(b, { z = -12, tips = 5, inner = 46, outer = 100, low = 7, high = 19 })
			for i = 1, 5 do
				b:ring(corners[i], tips[i])
				b:rail(tips[i], tips[i % 5 + 1])
			end
			for _, x in { -1, 1 } do
				b:orbit(x * 58, 76, 16, 3, 10, 4.4, x < 0)
				b:orbit(x * 82, -38, 15, 3, 10, 4.4, x > 0)
				b:cannon(x * 102, 106, 0, -12)
				b:slab(x * 100, -100, 12, 13, 13)
				b:lift(x * 106, 58, 3, 18)
			end
			b:orbit(0, -98, 15, 3, 10, 4.4)
			b:spread({ zips = 5, nets = 4, bars = 3, fans = 3, walls = 2 })
		end,
	},
	{
		id = "Carnival",
		shape = "fairground inside a roller coaster",
		accent = "27D3C3",
		draw = function(b)
			b:landmark(0, -62)
			Shows.coaster(b, { side = 111, tops = { 10, 17, 9, 15, 11, 18 }, half = 5.6 })
			for _, x in { -1, 1 } do
				b:wheel(x * 62, 0, 14, 6, 6, true)
				b:tower(x * 66, 62, 12, 5.6)
				b:orbit(x * 66, 62, 18, 4, 8, 4.6, x < 0)
				b:bouncer(x * 33, 0)
				b:slab(x * 26, 56, 7, 6, 11)
				b:step(x * 92, 30, 8, 5)
				b:step(x * 93, -26, 8, 5)
				b:step(x * 38, -28, 9, 5)
				b:step(x * 38, 92, 8, 5)
				b:step(x * 90, -92, 10, 5)
				b:step(x * 34, -92, 9, 5)
				b:slab(x * 62, -76, 9, 15, 6)
				b:slab(x * 62, -48, 6, 15, 6)
			end
			b:cannon(0, 84, 0, -20)
			b:spread({ zips = 3, rings = 4, bars = 2, nets = 2 })
		end,
	},
	{
		id = "Teapot",
		shape = "a table laid for giants",
		accent = "FF6040",
		draw = function(b)
			b:landmark(0, -20)
			local cups = {}
			for i, at in { { -80, -80 }, { 0, -88 }, { 80, -80 }, { 88, 4 }, { 74, 82 }, { -74, 82 }, { -88, 4 } } do
				cups[i] = Shows.setting(b, at[1], at[2], if i % 2 == 0 then 18 else 14, 6)
			end
			for _, x in { -1, 1 } do
				b:slab(x * 44, 50, 6, 13, 6) -- the cutlery
				b:slab(x * 48, -22, 8, 6, 14)
				b:step(x * 40, -58, 8, 5)
				b:step(x * 66, 44, 9, 5)
				b:step(x * 38, 82, 8, 5)
				b:step(x * 84, -40, 9, 5)
			end
			b:slab(0, 78, 6, 18, 6)
			for i = 1, 3 do
				b:rail(cups[i], cups[i % 7 + 1])
			end
			b:spread({ geysers = 9, zips = 3, ramps = 3, fans = 2, nets = 1 })
		end,
	},
	{
		id = "Lab",
		shape = "benches under a net of glass tubes",
		accent = "FF3F96",
		draw = function(b)
			b:landmark(0, -14)
			Shows.benches(b, { rows = { -104, -72, -40, 58, 84, 108 }, every = 46, half = 13, deep = 6, tops = { 7, 12, 9, 15 } })
			for _, x in { -1, 1 } do
				b:slab(x * 64, -6, 11, 6, 16)
				b:slab(x * 98, -4, 16, 6, 16)
				b:lift(x * 81, 26, 3, 18, 5)
				b:mover(x * 48, 30, 7, 10, false, nil, 5.5, 5)
			end
			b:spread({ tubes = 9, walls = 2, nets = 3, bars = 3, ramps = 2 })
		end,
	},
	{
		id = "Topsy",
		shape = "rooms that lead into each other",
		accent = "35E6C0",
		draw = function(b)
			b:landmark(0, -20)
			for _, x in { -1, 1 } do
				for n, z in { -84, -14, 78 } do
					Shows.pinwheel(b, x * 80, z, if n == 2 then 9 else 6, if n == 2 then 20 else 15, (n % 2 == 0) == (x > 0))
				end
				b:tower(x * 38, -66, 13, 6)
				b:step(x * 44, 26, 7, 5.6)
				b:step(x * 44, 50, 9, 5.6)
				b:step(x * 46, -36, 9, 5.6)
			end
			b:slab(0, -92, 9, 14, 7)
			b:slab(0, 72, 7, 14, 7)
			b:slab(0, 104, 12, 14, 6)
			b:spread({ portals = 6, rings = 3, bars = 3, walls = 2, fans = 2, zips = 2 })
		end,
	},
	{
		id = "Music",
		shape = "keyboards, records and metronomes",
		accent = "FF8A1F",
		draw = function(b)
			b:landmark(0, -10)
			Shows.keys(b, { z = 80, behind = 24, count = 12, every = 18, low = 5, up = 0.7, black = 11 })
			Shows.keys(b, { z = -80, behind = -24, count = 12, every = 18, low = 13, up = -0.7, black = 19 })
			for _, x in { -1, 1 } do
				b:tower(x * 84, 2, 13, 6)
				b:orbit(x * 84, 2, 21, 5, 8, 4.8, x < 0)
				b:metronome(x * 40, 46, 17, 11, true)
				b:metronome(x * 41, -8, 19, 11, false)
			end
			b:metronome(0, 50, 15, 10, true)
			Shows.equaliser(b, { x = 0, z = -48, count = 8, every = 14, low = 4, highs = { 12, 17, 21, 15 } })
			b:spread({ zips = 4, rings = 3, bars = 3, fans = 2, nets = 1 })
		end,
	},
}

return Recipes
