--!strict
-- The colour of every planet's floor and the tones of it that lie on the ground (client/Game/GroundTones).

local Worlds = require(script.Parent.Worlds)

export type Tones = { deep: Color3, light: Color3, second: Color3 }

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
	Gardens = Color3.fromHex("49994B"),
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
local FIRST_NIGHT = 31 -- planets from here on are the night ones

-- the short way round the colour wheel
local function lean(hue: number, to: number, most: number): number
	local way = (to - hue + 0.5) % 1 - 0.5
	return (hue + math.clamp(way, -most, most)) % 1
end

function GroundColors.tones(worldIndex: number): Tones
	local world = Worlds.list[worldIndex]
	local floor = TINTS[world.kit] or world.sky.ground
	local h, s, v = floor:ToHSV()
	local deep = Color3.fromHSV(lean(h, COOL, 0.06), math.clamp(s * 1.15, 0.32, 1), v * 0.62)
	local light = Color3.fromHSV(lean(h, WARM, 0.07), math.min(s * 1.08, 1), math.min(v * 1.3 + 0.08, 1))
	-- a neighbour of the floor's own colour on the side of the planet's colour, never another colour
	local theme = world.color:ToHSV()
	local way = if (theme - h + 0.5) % 1 - 0.5 < 0 then -1 else 1
	local near = (h + way * 0.07) % 1
	if h < SAND and near > SAND then
		near = SAND -- sand turns golden, not lime
	end
	local second = Color3.fromHSV(near, math.min(s * 1.2, 1), math.min(v * 1.04, 1))
	if worldIndex >= FIRST_NIGHT then
		deep, light, second = deep:Lerp(NIGHT, 0.45), light:Lerp(NIGHT, 0.2), second:Lerp(NIGHT, 0.25)
	end
	return { deep = deep, light = light, second = second }
end

return GroundColors
