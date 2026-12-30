--!strict
-- The colour of every planet's floor and the tones of it that lie on the ground (client/Game/GroundTones).

local Worlds = require(script.Parent.Worlds)

-- every shape on the ground has a middle in a shade of its own: deep > deeper, light > lighter, second > third
export type Tones = { deep: Color3, deeper: Color3, light: Color3, lighter: Color3, second: Color3, third: Color3 }

local GroundColors = {}

-- mean colour of the floor tile seen from above, printed by assets/blender/floor_tints.py
local TINTS: { [string]: Color3 } = {
	Arcade = Color3.fromHex("38366D"),
	Bone = Color3.fromHex("8D5842"),
	Candy = Color3.fromHex("E894A7"),
	Carnival = Color3.fromHex("9C364D"),
	Cocoa = Color3.fromHex("784125"),
	Cosmos = Color3.fromHex("746A8F"),
	Diner = Color3.fromHex("8F9B86"),
	Docks = Color3.fromHex("69A4B1"),
	Forge = Color3.fromHex("654146"),
	Gardens = Color3.fromHex("77746F"),
	Glacier = Color3.fromHex("5A94C5"),
	Hollow = Color3.fromHex("5C598F"),
	Honey = Color3.fromHex("CB7A17"),
	Jungle = Color3.fromHex("237159"),
	Lab = Color3.fromHex("9093A9"),
	Lagoon = Color3.fromHex("EBBA6A"),
	Molten = Color3.fromHex("4E4851"),
	Music = Color3.fromHex("3454CD"),
	Neon = Color3.fromHex("524C9B"),
	Picnic = Color3.fromHex("55A14E"),
	Reef = Color3.fromHex("247788"),
	Sands = Color3.fromHex("C98345"),
	Shroom = Color3.fromHex("6E4A99"),
	Station = Color3.fromHex("484D6D"),
	Sundae = Color3.fromHex("D993B7"),
	Sunken = Color3.fromHex("336999"),
	Swamp = Color3.fromHex("3F5F45"),
	Teapot = Color3.fromHex("76CAA8"),
	Topsy = Color3.fromHex("DE5C4D"),
	Wreck = Color3.fromHex("9C8A6F"),
}
GroundColors.tints = TINTS

local SAND = 0.12
local COOL, WARM = 0.66, 0.13 -- shade leans to blue, sunlight to yellow
local NIGHT = Color3.fromHex("221A44")
local WHITE = Color3.new(1, 1, 1)
local SUNNY, DUSK = Color3.fromHex("FFB765"), Color3.fromHex("4A3C8C") -- on a grey floor: where the sun lies, and the shade
local FIRST_NIGHT = 31 -- planets from here on are the night ones

-- the short way round the colour wheel
local function lean(hue: number, to: number, most: number): number
	local way = (to - hue + 0.5) % 1 - 0.5
	return (hue + math.clamp(way, -most, most)) % 1
end

-- a colour in another shade: hue moved round the wheel, saturation and brightness multiplied
local function shift(color: Color3, turn: number, rich: number, bright: number): Color3
	local h, s, v = color:ToHSV()
	local hue = h + turn
	if h < SAND and hue > SAND then
		hue = SAND
	end
	return Color3.fromHSV(hue % 1, math.min(s * rich, 1), math.min(v * bright, 1))
end

-- platforms of one planet stand in these shades of its colour: hue, saturation, brightness, how much of it the painted ones take
local SHADES = {
	{ 0, 1, 1, 0 },
	{ -0.018, 1.25, 0.84, 0.75 },
	{ 0.02, 0.75, 1.1, 0.5 },
	{ 0.032, 1.3, 0.93, 0.7 },
	{ -0.032, 1.0, 1.02, 0.65 },
}

local function shadeOf(id: number): { number }
	return SHADES[(id * 7 + id // 5) % #SHADES + 1]
end

-- `color` in the shade of platform `id`
function GroundColors.shade(color: Color3, id: number): Color3
	local s = shadeOf(id)
	return shift(color, s[1], s[2], s[3])
end

-- what to tint the painted texture of platform `id` with, nil = leave it as it is. `deck` = the pale colour of the planet's slabs
function GroundColors.tint(deck: Color3, id: number): Color3?
	local s = shadeOf(id)
	return if s[4] > 0 then WHITE:Lerp(GroundColors.shade(deck, id), s[4]) else nil
end

function GroundColors.tones(worldIndex: number): Tones
	local world = Worlds.list[worldIndex]
	local floor = TINTS[world.kit] or world.sky.ground
	local h, s, v = floor:ToHSV()
	local least = if s < 0.2 then 0.1 else 0.35 -- a grey floor stays grey
	local deep = Color3.fromHSV(lean(h, COOL, 0.06), math.clamp(s * 1.15, least, 1), v * 0.6)
	local deeper = Color3.fromHSV(lean(h, COOL, 0.12), math.clamp(s * 1.25, least, 1), v * 0.42)
	local light = Color3.fromHSV(lean(h, WARM, 0.07), math.min(s * 1.08, 1), math.min(v * 1.3 + 0.08, 1))
	local lighter = Color3.fromHSV(lean(h, WARM, 0.12), s * 0.8, math.min(v * 1.55 + 0.14, 1))
	-- a neighbour of the floor's own colour on the side of the planet's colour, never another colour
	local theme = world.color:ToHSV()
	local way = if (theme - h + 0.5) % 1 - 0.5 < 0 then -1 else 1
	local near = (h + way * 0.07) % 1
	if h < SAND and near > SAND then
		near = SAND -- sand turns golden, not lime
	end
	local second = Color3.fromHSV(near, math.min(s * 1.2, 1), math.min(v * 1.04, 1))
	local third = shift(second, way * 0.06, 1.1, 1.18)
	if s < 0.2 then -- a grey floor gets its colour from the planet, and warm light
		second, third = floor:Lerp(world.color, 0.36), floor:Lerp(world.color, 0.52)
		light, lighter = light:Lerp(SUNNY, 0.6), lighter:Lerp(SUNNY, 0.7)
		deep, deeper = deep:Lerp(DUSK, 0.45), deeper:Lerp(DUSK, 0.6)
	end
	if worldIndex >= FIRST_NIGHT then
		deep, light, second = deep:Lerp(NIGHT, 0.45), light:Lerp(NIGHT, 0.2), second:Lerp(NIGHT, 0.25)
		deeper, lighter, third = deeper:Lerp(NIGHT, 0.45), lighter:Lerp(NIGHT, 0.2), third:Lerp(NIGHT, 0.25)
	end
	return { deep = deep, deeper = deeper, light = light, lighter = lighter, second = second, third = third }
end

return GroundColors
