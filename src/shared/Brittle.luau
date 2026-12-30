--!strict
-- Some rocks of every map break: they wear out under heroes who stay on them and under everything monsters throw at them.
-- Which ones is decided with the map, so server and client agree. The numbers are in GameConfig.Brittle.
-- Never one that something depends on: another rock, a cable, a ramp, a net, a door or a chest. The way over the map always stays whole.
-- Few rocks stand alone like that, so some more are added on open ground.

local Builder = require(script.Parent.Layouts.Builder)
local GameConfig = require(script.Parent.GameConfig)

type Platform = Builder.Platform

local B = GameConfig.Brittle
local Brittle = {}

local function near(p: Platform, at: Vector3): boolean
	return math.abs(at.X - p.x) < p.half + 3 and math.abs(at.Z - p.z) < p.halfZ + 3 and at.Y < p.top + 14 and at.Y > (p.bottom or 0) - 3
end

-- nothing stands on it, hangs on it or leads up to it
local function loose(p: Platform, platforms: { Platform }, features: { Builder.Feature }, chests: { Vector3 }): boolean
	if p.kind ~= "Rock" or p.hold > 0 then
		return false
	end
	for _, q in platforms do
		if q ~= p and (q.bottom or 0) >= p.top - 0.5 and math.abs(q.x - p.x) < p.half + q.half and math.abs(q.z - p.z) < p.halfZ + q.halfZ then
			return false
		end
	end
	for _, f in features do
		if near(p, f.a) or near(p, f.b) or near(p, (f.a + f.b) / 2) then
			return false
		end
	end
	for _, c in chests do
		if near(p, c) then
			return false
		end
	end
	return true
end

-- a rock of its own out on the open ground, never in the middle, where the gates open, and never under a cable
local function grow(b: Builder.Builder, rng: Random): Platform?
	local x, z = rng:NextNumber(-B.Far, B.Far), rng:NextNumber(-B.Far, B.Far)
	if x * x + z * z < B.Middle ^ 2 then
		return nil
	end
	local half, halfZ, top = rng:NextNumber(B.Half[1], B.Half[2]), rng:NextNumber(B.Half[1], B.Half[2]), rng:NextNumber(B.Top[1], B.Top[2])
	local spot: any = { x = math.round(x * b.flip), z = math.round(z), half = half, halfZ = halfZ, top = top }
	for _, f in b.features do
		for i = 0, 8 do
			if near(spot, f.a + (f.b - f.a) * (i / 8)) then
				return nil
			end
		end
	end
	return b:rock(math.round(x), math.round(z), top, half, halfZ, true)
end

-- marks the ones that break and adds some when there are too few. Runs before Builder.fit, with a Random of its own:
-- the rest of the map stays exactly as it was
function Brittle.pick(seed: number, b: Builder.Builder, boss: boolean)
	local rng = Random.new(seed + 4241)
	local list = {}
	for _, p in b.platforms do
		if loose(p, b.platforms, b.features, b.chests) then
			table.insert(list, p)
		end
	end
	local count = 0
	while count < B.Most and #list > 0 do
		table.remove(list, rng:NextInteger(1, #list)).brittle = true
		count += 1
	end
	if boss then
		return -- its ground stays open
	end
	local gap = b.gap
	b.gap = B.Gap
	for _ = 1, B.Tries do
		if count >= B.Least then
			break
		end
		local p = grow(b, rng)
		if p then
			p.brittle = true
			count += 1
		end
	end
	b.gap = gap
end

-- 0 = whole, B.Stages = about to break
function Brittle.stage(wear: number): number
	return math.min(math.floor(wear * (B.Stages + 1)), B.Stages)
end

return Brittle
