--!strict
-- Which planets a player may choose. The first two are open from the start. The next one opens when the newest was
-- finished AND the rocket is full of fuel: every run fills it, won or lost, so how long the game takes does not hang
-- on skill (tools/balance.py). `profile` needs the fields unlocked, levels and fuel. A guest may still ride along to any planet of their leader.

local Worlds = require(script.Parent.Worlds)

local OPEN_AT_START = 2
local FUEL_PER_RUN = 330 -- seconds, the most one run adds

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

-- seconds of runs the rocket needs for this planet. Planet 3 is held back past the first half hour (27 minutes),
-- after it the wait starts at 13 minutes and grows to 50 for the last one
function Planets.fuelNeed(index: number): number
	if index <= OPEN_AT_START then
		return 0
	end
	return (if index == 3 then 27 else math.floor(12 + (index - 3) * 0.8 + 0.5)) * 60
end

-- how full the rocket is for the next planet, 0 to 100
function Planets.fuelShare(profile: any): number
	local need = Planets.fuelNeed(Planets.open(profile) + 1)
	return if need > 0 then math.clamp(math.floor(profile.fuel / need * 100), 0, 100) else 100
end

local function finished(profile: any, index: number): boolean
	return profile.levels[tostring(index)] ~= nil
end

-- a finished run of `seconds`, won or lost, goes into the tank. A tank holds one planet's worth
function Planets.refuel(profile: any, seconds: number)
	local open = Planets.open(profile)
	if open < Worlds.COUNT then
		profile.fuel = math.min(profile.fuel + math.min(seconds, FUEL_PER_RUN), Planets.fuelNeed(open + 1))
	end
end

-- opens the next planet when it is earned and returns it. `carried` = a friend's planet was beaten, which counts
-- as finishing their own
function Planets.advance(profile: any, carried: boolean): number?
	local open = Planets.open(profile)
	if open >= Worlds.COUNT or not (carried or finished(profile, open)) then
		return nil
	end
	local need = Planets.fuelNeed(open + 1)
	if profile.fuel < need then
		return nil
	end
	profile.fuel -= need
	profile.unlocked = open + 1
	return open + 1
end

-- what a locked planet asks for
function Planets.need(index: number, profile: any): string
	if profile and index == Planets.open(profile) + 1 and finished(profile, index - 1) then
		return `ROCKET FUEL {Planets.fuelShare(profile)}%`
	end
	return `FINISH {Worlds.level(index - 1).title} FIRST`
end

return Planets
