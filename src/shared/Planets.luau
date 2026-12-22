--!strict
-- Which planets a player may choose. The first two are open from the start, every other one opens when the one before it was finished.
-- `profile` needs the fields unlocked and levels. A guest may still ride along to any planet of their leader.

local Worlds = require(script.Parent.Worlds)

local OPEN_AT_START = 2

local Planets = {}

-- the newest planet they may fly to on their own
function Planets.open(profile: any): number
	return math.clamp(profile.unlocked, math.min(OPEN_AT_START, Worlds.COUNT), Worlds.COUNT)
end

-- where PLAY goes: the first planet they have not finished, or the newest one
function Planets.next(profile: any): number
	local open = Planets.open(profile)
	for i = 1, open do
		if not profile.levels[tostring(i)] then
			return i
		end
	end
	return open
end

-- what a locked planet asks for
function Planets.need(index: number): string
	return `FINISH {Worlds.level(index - 1).title} FIRST`
end

return Planets
