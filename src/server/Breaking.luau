--!strict
-- Wears out the rocks that break (shared/Brittle): heroes who stay on them, shots, landings and slams. The numbers are in GameConfig.Brittle.
-- A rock that is worn through shakes for a moment, breaks (Arena.drop) and is gone until the next sector.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Brittle = require(Shared.Brittle)
local GameConfig = require(Shared.GameConfig)

type Hero = { x: number, y: number, z: number, alive: boolean }

local B = GameConfig.Brittle
local Breaking = {}
Breaking.__index = Breaking

-- tell(rock, wear, x, y, z): it has cracked further, or something hit it there. broken(rock): it is worn through
function Breaking.new(layout: Arena.Layout, tough: number, tell: (Arena.Platform, number, number?, number?, number?) -> (), broken: (Arena.Platform) -> ())
	local rocks = {}
	for _, p in layout.platforms do
		if p.brittle then
			table.insert(rocks, p)
		end
	end
	return setmetatable(
		{ rocks = rocks, wear = {} :: { [number]: number }, rest = {} :: { [number]: number }, tough = tough, tell = tell, broken = broken },
		Breaking
	)
end
export type Breaking = typeof(Breaking.new(nil :: any, 0, nil :: any, nil :: any))

local function add(self: Breaking, p: Arena.Platform, amount: number, x: number?, y: number?, z: number?)
	local before = self.wear[p.id] or 0
	if before >= 1 then
		return
	end
	local wear = math.clamp(before + amount / self.tough, 0, 1)
	self.wear[p.id] = wear
	if x or Brittle.stage(wear) > Brittle.stage(before) then
		self.tell(p, wear, x, y, z)
	end
	if wear >= 1 then
		self.broken(p)
	end
end

-- a hit. Too soon after the last one it only looks like one
local function hit(self: Breaking, p: Arena.Platform, amount: number, x: number, y: number, z: number)
	local early = amount < B.Boss and (self.rest[p.id] or 0) > 0
	if not early then
		self.rest[p.id] = B.Rest
	end
	add(self, p, if early then 0 else amount, x, y, z)
end

function Breaking.step(self: Breaking, heroes: { Hero }, dt: number)
	for _, p in self.rocks do
		self.rest[p.id] = math.max((self.rest[p.id] or 0) - dt, 0)
		local used = false
		for _, t in heroes do
			if t.alive and math.abs(t.x - p.x) < p.half + 0.8 and math.abs(t.z - p.z) < p.halfZ + 0.8 and math.abs(t.y - p.top) < 1.2 then
				used = true
				break
			end
		end
		if used then
			add(self, p, dt / B.Stand)
		elseif (self.wear[p.id] or 0) > 0 and self.wear[p.id] < 1 then
			-- only as far as the cracks that show, those stay
			local shown = Brittle.stage(self.wear[p.id]) / (B.Stages + 1)
			self.wear[p.id] = math.max(self.wear[p.id] - B.Mend * dt, shown)
		end
	end
end

-- a shot: true when it ends in one of these rocks
function Breaking.shot(self: Breaking, x: number, y: number, z: number, big: boolean): boolean
	for _, p in self.rocks do
		if (self.wear[p.id] or 0) < 1 and y <= p.top + 0.3 and y >= (p.bottom or 0) and math.abs(x - p.x) < p.half and math.abs(z - p.z) < p.halfZ then
			hit(self, p, if big then B.Big else B.Bolt, x, y, z)
			return true
		end
	end
	return false
end

-- everything in a circle between two heights, see Horde.blast
function Breaking.blast(self: Breaking, x: number, z: number, radius: number, low: number, high: number, boss: boolean)
	for _, p in self.rocks do
		local atX, atZ = math.clamp(x, p.x - p.half, p.x + p.half), math.clamp(z, p.z - p.halfZ, p.z + p.halfZ)
		if (atX - x) ^ 2 + (atZ - z) ^ 2 < radius * radius and p.top >= low and (p.bottom or 0) <= high then
			hit(self, p, if boss then B.Boss else B.Blast, atX, math.min(p.top, high), atZ)
		end
	end
end

return Breaking
