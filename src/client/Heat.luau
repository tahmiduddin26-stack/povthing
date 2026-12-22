--!strict
-- How hot the kill streak is: the RAMPAGE tier (0 to 5) and OVERDRIVE. Written by client/Frenzy, read by everything that gets wilder with it:
-- pops, shots, damage numbers, sounds, the meter. It needs no other module, so anybody may ask.

export type Tier = { name: string, color: Color3, deep: Color3 }

local hex = Color3.fromHex
local WHITE = Color3.new(1, 1, 1)

local Heat = {}

-- none of them is the red of a warning
Heat.TIERS = {
	{ name = "HOT", color = hex("FFC828"), deep = hex("8A4A00") },
	{ name = "WILD", color = hex("FF8A1F"), deep = hex("8A2A00") },
	{ name = "RAMPAGE", color = hex("FF5CC8"), deep = hex("7A0A5E") },
	{ name = "UNSTOPPABLE", color = hex("A65CFF"), deep = hex("35107A") },
	{ name = "MONSTROUS", color = hex("7CFF3A"), deep = hex("145A1E") },
} :: { Tier }
Heat.OVERDRIVE = { name = "OVERDRIVE", color = hex("2EEBFF"), deep = hex("0A2F8A") } :: Tier
Heat.ACCENT = hex("FF4FD8") -- the late second colour of OVERDRIVE

Heat.tier = 0
Heat.fill = 0 -- 0..1: the way to the next tier. In OVERDRIVE the time that is left
Heat.over = false

-- 0 = cold, 1 to 5 = tiers, 6 = OVERDRIVE
function Heat.power(): number
	return if Heat.over then 6 else Heat.tier
end

function Heat.look(): Tier?
	return if Heat.over then Heat.OVERDRIVE else Heat.TIERS[Heat.tier]
end

-- `color` pulled towards the colour of the heat, more with every tier
function Heat.warm(color: Color3, share: number): Color3
	local look = Heat.look()
	return if look then color:Lerp(look.color, share * Heat.power() / 6) else color
end

function Heat.bright(): Color3
	local look = Heat.look()
	return if look then look.color:Lerp(WHITE, 0.45) else WHITE
end

return Heat
