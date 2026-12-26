--!strict
-- Keeps players moving. Whoever stays on the same high spot gets "heat": the crowd climbs faster, climbers get tougher
-- and at full heat packs of monsters leap up. Moving on to another spot cools it down. Numbers: GameConfig.Camp.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)

export type Spot = {
	x: number,
	z: number,
	y: number,
	calm: number, -- seconds at the same height
	time: number, -- seconds on this spot
	heat: number, -- 0..1
	told: number, -- the heat its player knows about
	pounceAt: number,
}
type Target = { x: number, y: number, z: number, alive: boolean, key: any }

local C = GameConfig.Camp
local Camp = {}
Camp.__index = Camp

function Camp.new()
	return setmetatable({ spots = {} :: { [Target]: Spot }, hottest = 0 }, Camp)
end
export type Camp = typeof(Camp.new())

function Camp.heat(self: Camp, t: Target): number
	local spot = self.spots[t]
	return if spot then spot.heat else 0
end

-- tell(target, heat) when it changed enough to matter. carried(target) = how far the platform under it went: riding along is staying too
function Camp.step(self: Camp, targets: { Target }, dt: number, tell: (Target, number) -> (), carried: (Target) -> (number, number))
	self.hottest = 0
	for _, t in targets do
		local spot = self.spots[t]
		if not spot then
			spot = { x = t.x, z = t.z, y = t.y, calm = 0, time = 0, heat = 0, told = 0, pounceAt = 0 }
			self.spots[t] = spot
		end
		local dx, dz = carried(t)
		spot.x += dx
		spot.z += dz
		if math.abs(t.y - spot.y) < 0.5 then
			spot.calm += dt
		else
			spot.y, spot.calm = t.y, 0
		end
		if not t.alive then
			spot.time = 0
		elseif (t.x - spot.x) ^ 2 + (t.z - spot.z) ^ 2 > C.Radius ^ 2 then
			spot.x, spot.z = t.x, t.z
			spot.time *= C.Keep -- hopping between two towers does not reset it
		elseif t.y >= C.Height then
			spot.time = math.min(spot.time + dt, C.Full)
		else
			spot.time = math.max(spot.time - dt * C.Cool, 0)
		end
		spot.heat = math.clamp((spot.time - C.Grace) / (C.Full - C.Grace), 0, 1)
		self.hottest = math.max(self.hottest, spot.heat)
		local rounded = math.ceil(spot.heat * 5) / 5
		if rounded ~= spot.told then
			spot.told = rounded
			tell(t, rounded)
		end
	end
end

-- stands on something, it does not fly or fall
function Camp.stands(self: Camp, t: Target): boolean
	local spot = self.spots[t]
	return spot ~= nil and spot.calm > 0.3
end

-- how many monsters leap at this target right now
function Camp.pounce(self: Camp, t: Target, clock: number): number
	local spot = self.spots[t]
	if not spot or spot.heat < C.PounceHeat or clock < spot.pounceAt then
		return 0
	end
	spot.pounceAt = clock + C.PounceEvery
	return math.floor(C.PouncePack[1] + (C.PouncePack[2] - C.PouncePack[1]) * spot.heat + 0.5)
end

return Camp
