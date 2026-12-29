--!strict
-- Where everything on the rooftop hub stands. The server builds from it, the client hangs signs, people and monsters on it.
-- Yaw is in degrees: 0 looks at the camera (+Z), positive turns towards +X. Heights are studs above the floor.

export type Item = { model: string, x: number, z: number, yaw: number, y: number?, scale: number?, length: number? }
export type Sign = { at: Vector3, size: Vector2, tilt: number }
export type Shop = { menu: string, model: string, x: number, z: number, yaw: number, sign: Sign }
export type Npc = { model: string, title: string, shop: string?, talk: string?, x: number?, z: number?, yaw: number?, wave: string, lift: Vector3 }
export type Box = { size: Vector3, at: Vector3, round: boolean? }

local HubGround = require(script.Parent.HubGround)

local HubLayout = {}

local v3, v2 = Vector3.new, Vector2.new

HubLayout.FLOOR = 100 -- world height you walk on
HubLayout.TILE = 32
HubLayout.TILES = v2(5, 4)
HubLayout.HALF = v2(80, 64)
HubLayout.WALL_HEIGHT = 70
HubLayout.RAIL_DEPTH = 3.1

HubLayout.spawn = { x = 0, z = 40, width = 12 } -- everybody looks at the portal (-Z)

-- THE way to play: the yellow portal straight ahead of the spawn, the first thing on every screen
HubLayout.portal = {
	x = 0,
	z = 15,
	mouth = { at = v3(0, 3.1, -0.4), size = v2(9.8, 5) }, -- where the swirl hangs, seen from the portal
	inside = v2(5.6, 5), -- you are in it this far to the side and in front of the mouth
	leave = 1, -- and out of it this much further away
	sign = { at = v3(0, 9.1, 0.68), size = v2(13.4, 3.1), tilt = 24 } :: Sign,
	globe = v3(0, 11.9, 0.8), -- the planet you fly to floats here
	globeScale = 0.04,
}
HubLayout.arrows = { v2(0, 34.5), v2(0, 30), v2(0, 25.5) } -- chevrons on the floor that lead to it: x and z

-- playing with friends: the two pink pads to the left. They only start with two players or more
HubLayout.pads = {
	{ x = -31, z = 28 },
	{ x = -53, z = 24 },
}
HubLayout.PAD_RADIUS = 7.6
HubLayout.padSign = { at = v3(0, 6.7, 6.42), size = v2(12.2, 4.3), tilt = 20 } :: Sign
HubLayout.padPlaces = { v2(2.75, -2.75), v2(-2.75, -2.75), v2(2.75, 2.75), v2(-2.75, 2.75) } -- the painted feet, front ones first

-- blank panels are measured in assets/blender/hubshops.py (SIGNS)
HubLayout.shops = {
	{ menu = "Rewards", model = "ShopRewards", x = 34, z = 23, yaw = -12, sign = { at = v3(0, 10.1, 0.8), size = v2(6.4, 1.6), tilt = 20 } },
	{ menu = "Store", model = "ShopStore", x = 59, z = 17, yaw = -28, sign = { at = v3(0, 7.65, -2.05), size = v2(6.6, 1.6), tilt = 20 } },
	{ menu = "Heroes", model = "ShopHeroes", x = -49, z = -14, yaw = 20, sign = { at = v3(0, 7.75, -1.95), size = v2(6.6, 1.7), tilt = 20 } },
	{ menu = "Weapons", model = "ShopWeapons", x = -24, z = -20, yaw = 8, sign = { at = v3(0, 7.85, -1.95), size = v2(7.4, 1.7), tilt = 20 } },
	{ menu = "Perks", model = "ShopPerks", x = 24, z = -20, yaw = -8, sign = { at = v3(0, 7.75, -1.98), size = v2(6.6, 1.7), tilt = 20 } },
	{ menu = "Pass", model = "ShopPass", x = 49, z = -14, yaw = -20, sign = { at = v3(0, 7.85, -2), size = v2(5.6, 1.6), tilt = 20 } },
	{ menu = "Index", model = "ShopIndex", x = -67, z = 1, yaw = 48, sign = { at = v3(0, 7.7, -2.2), size = v2(6.2, 1.5), tilt = 20 } },
} :: { Shop }
HubLayout.STAND = v3(0, 0, -8.5) -- where customers stand, seen from the shop
HubLayout.STAND_RADIUS = 8
HubLayout.STAND_LEAVE = 10.5
HubLayout.TALK_RADIUS = 6 -- the painted circle round somebody without a shop: step in and their menu opens. Beside the path, not on it
HubLayout.KEEPER = v3(0, 0.4, -1.6) -- where the shopkeeper stands

-- `wave` is the free arm, `lift` the angles that raise it
HubLayout.npcs = {
	{ model = "NpcSarge", title = "SARGE", shop = "Weapons", wave = "ArmL", lift = v3(150, 0, -20) },
	{ model = "NpcMadame", title = "MADAME", shop = "Heroes", wave = "ArmL", lift = v3(140, 0, -20) },
	{ model = "NpcFizz", title = "FIZZ", shop = "Perks", wave = "ArmL", lift = v3(0, 0, -65) },
	{ model = "NpcVex", title = "VEX", shop = "Store", wave = "ArmR", lift = v3(0, 0, 55) },
	{ model = "NpcTally", title = "TALLY", shop = "Index", wave = "ArmR", lift = v3(35, 0, 0) },
	{ model = "NpcPip", title = "PIP", talk = "Quests", x = -17, z = 50.5, yaw = 25, wave = "ArmR", lift = v3(100, 0, 0) },
} :: { Npc }

-- the playground on the right, behind the shops
HubLayout.trampolines = { { x = 67, z = -21 }, { x = 57, z = -34 }, { x = 70, z = -38 } }
HubLayout.TRAMPOLINE_RADIUS = 4.8

-- hook anchors to play with, free for everybody: from the spawn along the right side to the playground and round the back.
-- y over the floor, rope = the longest that touches no shop, lamp or wall (measured with HubLayout.colliders)
HubLayout.swings = {
	{ id = 1, kind = "Swing", x = 22, y = 19, z = 42, rope = 12 },
	{ id = 2, kind = "Swing", x = 48, y = 19, z = 43, rope = 13 },
	{ id = 3, kind = "Launch", x = 66, y = 17, z = 3, rope = 7.5 },
	{ id = 4, kind = "Swing", x = 63, y = 19, z = -30, rope = 12 },
	{ id = 5, kind = "Swing", x = 45, y = 19, z = -45, rope = 12 },
	{ id = 6, kind = "Launch", x = 0, y = 17, z = -33, rope = 8 },
	{ id = 7, kind = "Swing", x = -42, y = 20, z = -48, rope = 10 },
} :: { { id: number, kind: "Swing" | "Launch", x: number, y: number, z: number, rope: number } }
HubLayout.SWING_RANGE = 34

-- the grind rail on top of the railing, all round the roof: a rectangle with round corners. South is low (the camera looks over it), the back has hills
local TRACK = { x = 78.6, z = 62.6, corner = 13, low = 5.4, hills = 6, south = 1.4, north = 10 }
local STRAIGHT_X, STRAIGHT_Z = (TRACK.x - TRACK.corner) * 2, (TRACK.z - TRACK.corner) * 2
local BEND = math.pi / 2 * TRACK.corner
HubLayout.TRACK_LENGTH = (STRAIGHT_X + STRAIGHT_Z + BEND * 2) * 2

-- the top of the rail `s` studs along it, over the floor. Starts at the south-west corner and goes east first
function HubLayout.track(s: number): Vector3
	s %= HubLayout.TRACK_LENGTH
	local share = s / HubLayout.TRACK_LENGTH
	local x, z = 0, 0
	local cx, cz = TRACK.x - TRACK.corner, TRACK.z - TRACK.corner
	-- four sides, each a straight and the bend after it: where it starts, which way it goes, which way is out
	for _, side in
		{
			{ x = -cx, z = TRACK.z, wx = 1, wz = 0, ox = 0, oz = 1, long = STRAIGHT_X },
			{ x = TRACK.x, z = cz, wx = 0, wz = -1, ox = 1, oz = 0, long = STRAIGHT_Z },
			{ x = cx, z = -TRACK.z, wx = -1, wz = 0, ox = 0, oz = -1, long = STRAIGHT_X },
			{ x = -TRACK.x, z = -cz, wx = 0, wz = 1, ox = -1, oz = 0, long = STRAIGHT_Z },
		}
	do
		if s <= side.long then
			x, z = side.x + side.wx * s, side.z + side.wz * s
			break
		elseif s <= side.long + BEND then
			local a = (s - side.long) / TRACK.corner
			local out, on = math.cos(a) * TRACK.corner, math.sin(a) * TRACK.corner
			x = side.x + side.wx * (side.long + on) + side.ox * (out - TRACK.corner)
			z = side.z + side.wz * (side.long + on) + side.oz * (out - TRACK.corner)
			break
		end
		s -= side.long + BEND
	end
	local back = 0.5 - z / TRACK.z / 2 -- 0 in front, 1 at the back
	local height = TRACK.south + (TRACK.north - TRACK.south) * back
	return Vector3.new(x, TRACK.low + height * (0.5 - 0.5 * math.cos(share * TRACK.hills * math.pi * 2)), z)
end

HubLayout.dummies = {
	{ model = "HubDummy", x = -70, z = -26, yaw = 30 },
	{ model = "HubDummy", x = -61, z = -35, yaw = 15 },
	{ model = "HubDummy", x = -49, z = -39, yaw = 0 },
} :: { Item }

-- `key` is the attribute of ReplicatedStorage.Leaderboards the board shows
HubLayout.boards = {
	{ model = "HubBoard", x = -11, z = -44, yaw = 6, key = "Weekly", title = "TOP THIS WEEK" },
	{ model = "HubBoard", x = 11, z = -44, yaw = -6, key = "Kills", title = "MOST KILLS" },
}
HubLayout.boardSign = { at = v3(0, 5.1, -0.5), size = v2(9.7, 6.2), tilt = 0 } :: Sign

HubLayout.props = {
	{ model = "HubFountain", x = 0, z = -16, yaw = 0 },
	{ model = "HubAntenna", x = -70, z = -54, yaw = 20 },
	{ model = "HubLamp", x = -40, z = 4, yaw = 0 },
	{ model = "HubLamp", x = 40, z = 2, yaw = 0 },
	{ model = "HubLamp", x = -30, z = -40, yaw = 0 },
	{ model = "HubLamp", x = 30, z = -40, yaw = 0 },
	{ model = "HubLamp", x = -72, z = 42, yaw = 0 },
	{ model = "HubLamp", x = 72, z = 42, yaw = 0 },
	{ model = "HubBench", x = -36, z = -56, yaw = 180 }, -- a seat with a view of the monsters
	{ model = "HubBench", x = 36, z = -56, yaw = 180 },
	{ model = "HubBench", x = -26, z = 57, yaw = 180 },
	{ model = "HubBench", x = 26, z = 57, yaw = 180 },
	{ model = "HubBench", x = 72, z = 30, yaw = -90 },
	{ model = "HubPlanter", x = -20, z = -57, yaw = 0 },
	{ model = "HubPlanter", x = 20, z = -57, yaw = 0 },
	{ model = "HubPlanter", x = 71, z = -55, yaw = 0 },
	{ model = "HubPlanter", x = -71, z = 56, yaw = 0 },
	{ model = "HubPlanter", x = 71, z = 56, yaw = 0 },
	{ model = "HubPlanter", x = 73, z = 0, yaw = 0 },
} :: { Item }

-- invisible boxes, because the meshes themselves never collide (round = standing cylinder)
local shopBox = { { size = v3(16, 13, 9.5), at = v3(0, 6.5, 0) } }
HubLayout.colliders = {
	HubDropPad = {
		{ size = v3(15.8, 0.8, 15.8), at = v3(0, 0.4, 0), round = true },
		{ size = v3(14, 1.5, 14), at = v3(0, 0.75, 0), round = true },
		{ size = v3(13, 9, 1.4), at = v3(0, 4.5, 7.4) },
	},
	HubPortal = {
		{ size = v3(20, 0.58, 10.4), at = v3(0, 0.29, 0) },
		{ size = v3(3, 12, 3), at = v3(-6.1, 6, 0) },
		{ size = v3(3, 12, 3), at = v3(6.1, 6, 0) },
		{ size = v3(12, 12, 1), at = v3(0, 6, 1.2) }, -- the back wall stops you, or you would run straight through
	},
	HubFountain = { { size = v3(13.4, 2.6, 13.4), at = v3(0, 1.3, 0), round = true }, { size = v3(6, 11, 6), at = v3(0, 5.5, 0), round = true } },
	HubLamp = { { size = v3(1.8, 9, 1.8), at = v3(0, 4.5, 0) } },
	HubBench = { { size = v3(8.6, 2, 4), at = v3(0, 1, 0) } },
	HubPlanter = { { size = v3(6.6, 3, 5.6), at = v3(0, 1.5, 0) } },
	HubDummy = { { size = v3(4, 7, 3), at = v3(0, 3.5, 0) } },
	HubBoard = { { size = v3(14, 11, 3.2), at = v3(0, 5.5, 0) } },
	HubAntenna = { { size = v3(6, 16, 6), at = v3(0, 8, 0) } },
	Npc = { { size = v3(2.4, 5, 2.2), at = v3(0, 2.5, 0) } },
	ShopWeapons = shopBox,
	ShopHeroes = shopBox,
	ShopPerks = shopBox,
	ShopStore = shopBox,
	ShopIndex = shopBox,
	ShopRewards = shopBox,
	ShopPass = shopBox,
} :: { [string]: { Box } }

-- the monsters below, only ever seen over the north rail and the sides
HubLayout.sea = { y = 48, count = 40, height = 17 }
HubLayout.blimp = { radius = v2(135, 112), y = 78, time = 75 } -- seconds per lap
HubLayout.blimpSign = { at = v3(0.32, 2.2, -0.6), size = v2(14, 3.3), tilt = 0 } :: Sign

function HubLayout.cframe(x: number, z: number, yaw: number, y: number?): CFrame
	return CFrame.new(x, HubLayout.FLOOR + (y or 0), z) * CFrame.Angles(0, math.rad(180 + yaw), 0)
end

-- the floor is one big picture (assets/blender/hubfloor.py) on low hills, cut into tiles: HubLand<column><row>, 11 = back left
function HubLayout.tiles(): { Item }
	local list: { Item } = {}
	local size, count = HubLayout.TILE, HubLayout.TILES
	for i = 1, count.X do
		for j = 1, count.Y do
			local x, z = (i - 0.5 - count.X / 2) * size, (j - 0.5 - count.Y / 2) * size
			table.insert(list, { model = `HubLand{i}{j}`, x = x, z = z, yaw = 180, y = -2 })
		end
	end
	return list
end

-- the balls whose tops are the hills, to walk on: where the middle is and how big across
function HubLayout.hills(): { { at: Vector3, across: number } }
	local list = {}
	for _, hill in HubGround.hills do
		local radius = (hill.r * hill.r + hill.h * hill.h) / (2 * hill.h)
		table.insert(list, { at = v3(hill.x, HubLayout.FLOOR + hill.h - radius, hill.z), across = radius * 2 })
	end
	return list
end

function HubLayout.shop(menu: string): Shop
	for _, shop in HubLayout.shops do
		if shop.menu == menu then
			return shop
		end
	end
	error(`no shop called {menu}`)
end

function HubLayout.npcCFrame(npc: Npc): CFrame
	if npc.shop then
		local shop = HubLayout.shop(npc.shop)
		return HubLayout.cframe(shop.x, shop.z, shop.yaw) * CFrame.new(HubLayout.KEEPER)
	end
	return HubLayout.cframe(npc.x or 0, npc.z or 0, npc.yaw or 0)
end

-- a panel's face: its LookVector points at the reader
function HubLayout.signCFrame(owner: CFrame, sign: Sign): CFrame
	return owner * CFrame.new(sign.at) * CFrame.Angles(math.rad(sign.tilt), 0, 0) * CFrame.new(0, 0, -0.06)
end

-- railings along all four sides, 16 studs each, the side ones a little shorter so the corners meet
function HubLayout.rails(): { Item }
	local list: { Item } = {}
	local half, depth = HubLayout.HALF, HubLayout.RAIL_DEPTH
	local across = half.X * 2 / 16
	for i = 1, across do
		local x = -half.X + (i - 0.5) * 16
		table.insert(list, { model = "HubEdge", x = x, z = half.Y - depth / 2, yaw = 0 })
		table.insert(list, { model = "HubEdge", x = x, z = -half.Y + depth / 2, yaw = 180 })
	end
	local count = half.Y * 2 / 16
	local length = (half.Y - depth) * 2 / count
	for i = 1, count do
		local z = -half.Y + depth + (i - 0.5) * length
		table.insert(list, { model = "HubEdge", x = half.X - depth / 2, z = z, yaw = 90, length = length })
		table.insert(list, { model = "HubEdge", x = -half.X + depth / 2, z = z, yaw = -90, length = length })
	end
	return list
end

return HubLayout
