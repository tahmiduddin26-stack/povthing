--!strict
-- What the big rocks of a planet are made of (shared/Layouts/Big, drawn by client/Game/ArenaGear) and their colours.
-- kind: Rock = stone (set rocks), Cake, Ice and Built = plates and lamps (set rocks2).
-- stone = the sides, low and high = the tops: the higher a rock, the more it goes from one to the other. They must stand out from the ground.

export type Block = { kind: string, stone: Color3, low: Color3, high: Color3 }

local NIGHT, FIRST_NIGHT, DARKER = Color3.fromHex("221A44"), 31, 0.26

local function block(kind: string, stone: string, low: string, high: string): Block
	return { kind = kind, stone = Color3.fromHex(stone), low = Color3.fromHex(low), high = Color3.fromHex(high) }
end

local LIST: { [string]: Block } = {
	Gardens = block("Rock", "9C958C", "5AA2F2", "B07CFF"),
	Sands = block("Rock", "B5613A", "F0C86E", "FFE9A8"),
	Shroom = block("Rock", "C39AE4", "FF86C2", "FFD94A"),
	Docks = block("Built", "D9693C", "C4DCEC", "FFBE46"),
	Candy = block("Cake", "C07C48", "7FDCE8", "FFDC6A"),
	Neon = block("Built", "7A5CFF", "35CDE0", "FF5FD0"),
	Honey = block("Cake", "8A4A1A", "FFD35A", "FFF0B4"),
	Hollow = block("Rock", "8E84C8", "98C85A", "FF9A3C"),
	Lagoon = block("Rock", "B07C5C", "55C254", "C4EC6A"),
	Diner = block("Built", "D8483C", "F2DDB0", "FFC23A"),
	Bone = block("Rock", "EADCB8", "D4BE88", "FFF0CC"),
	Glacier = block("Ice", "8FD8FF", "DCEFFA", "B8A8FF"),
	Molten = block("Rock", "8A5648", "F47A34", "FFD044"),
	Cocoa = block("Cake", "C88850", "EFD2AC", "FF92B0"),
	Arcade = block("Built", "5A62D8", "44D4B4", "FFD02E"),
	Reef = block("Rock", "EC7F6E", "F8B888", "FFEA84"),
	Picnic = block("Cake", "DCA662", "FF7F70", "F8E4BC"),
	Swamp = block("Rock", "94805E", "98BE40", "DEE464"),
	Wreck = block("Built", "A0602F", "DDB074", "5CD6C6"),
	Sundae = block("Cake", "B06E3E", "F2E2CC", "88DECE"),
	Forge = block("Built", "8C8498", "B4AABA", "FFA62E"),
	Sunken = block("Rock", "AEBCA8", "6ACCA4", "F0DE86"),
	Jungle = block("Rock", "B07A4A", "90D63E", "FF8ED2"),
	Station = block("Built", "8C96C8", "C2CAF0", "FFA936"),
	Cosmos = block("Ice", "9A7CFF", "B4F06C", "FFD95E"),
	Carnival = block("Built", "3A9FC0", "F2D6A4", "FFCB2E"),
	Teapot = block("Cake", "E58E62", "F2E4CC", "FFB4CA"),
	Lab = block("Built", "5272C0", "CAD6EE", "8CE84A"),
	Topsy = block("Built", "6E5AA8", "F4C886", "7CDECC"),
	Music = block("Built", "8A5CE8", "CDD0F2", "FF62B0"),
}

local Blocks = {}

-- `id` of a world, `planet` = its index: from 31 on it is night
function Blocks.of(id: string, planet: number): Block
	local b = LIST[id] or LIST.Gardens
	if planet < FIRST_NIGHT then
		return b
	end
	return { kind = b.kind, stone = b.stone:Lerp(NIGHT, DARKER), low = b.low:Lerp(NIGHT, DARKER), high = b.high:Lerp(NIGHT, DARKER) }
end

return Blocks
