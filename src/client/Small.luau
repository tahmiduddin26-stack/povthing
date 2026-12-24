--!strict
-- What the effects of guns and abilities share. They are on screen all the time, so everything here is counted:
-- `may` allows only so many of a kind per second (fewer on weak devices, for team mates and with LESS FLASHING), `set` lends pieces for a moment,
-- `streak` puts a pooled trail on something that flies. Whoever is refused draws the cheap version, never nothing where something hits.

local Pieces = require(script.Parent.Pieces)
local Strokes = require(script.Parent.Strokes)
local Vfx = require(script.Parent.Vfx)

local Small = {}

export type Pot = "Muzzle" | "Impact" | "Boom" | "Touch" | "Show"

-- a second, at quality 1, 2 and 3. Touch = small moments of abilities, Show = the showpieces of the highest level
local RATES: { [string]: { number } } = {
	Muzzle = { 5, 10, 20 },
	Impact = { 5, 12, 22 },
	Boom = { 1.5, 4, 7 },
	Touch = { 2, 7, 14 },
	Show = { 0.5, 1.5, 3 },
}
local TEAM = 0.6 -- all team mates together, on top of being drawn one step simpler
local CALM: { [string]: number } = { Muzzle = 0.4, Impact = 0.4, Boom = 0.7, Touch = 0.5, Show = 0.7 }
local BURST = 0.15 -- so many seconds may be used up at once
local BRIGHT = { Flare = true, Glow = true, Rays = true, FxArc = true } -- kinds that LESS FLASHING leaves out

type Bucket = { left: number, at: number }
local buckets: { [string]: Bucket } = {}
for pot in RATES do
	buckets[pot], buckets[`{pot}Team`] = { left = 1, at = 0 }, { left = 1, at = 0 }
end

-- own: the local player's
function Small.may(pot: Pot, own: boolean): boolean
	local rate = RATES[pot][Vfx.quality(own)] * (if own then 1 else TEAM) * (if Vfx.calm() then CALM[pot] else 1)
	local bucket = buckets[if own then pot else `{pot}Team`]
	local now = os.clock()
	bucket.left = math.min(bucket.left + (now - bucket.at) * rate, math.max(rate * BURST, 1))
	bucket.at = now
	if bucket.left < 1 then
		return false
	end
	bucket.left -= 1
	return true
end

-- particles without the bright kinds while LESS FLASHING is on
function Small.emit(kind: string, at: Vector3, color: Color3, size: number, count: number)
	if not (BRIGHT[kind] and Vfx.calm()) then
		Vfx.emit(kind, at, color, size, count)
	end
end

function Small.some(count: number, own: boolean): number
	return Strokes.share(count, Vfx.quality(own))
end

-- pieces for `life` seconds. They lie low, warnings are drawn above them
function Small.set(floor: Vector3, life: number): Pieces.Set
	local at = floor + Vector3.new(0, 0.05, 0)
	return Pieces.open(at, at, true, life)
end

-- STREAKS ---------------------------------------------------------------------------------------------------------------

local THIN = NumberSequence.new(1, 0)
local ROAD = NumberSequence.new(1, 0.7)
local CLEAR = NumberSequence.new(0.15, 1)
local SOFT = NumberSequence.new(0.45, 1)

-- A trail behind a part that will be in its place in this frame. flat: a road on the floor as wide as the part's X axis, otherwise it faces the camera
function Small.streak(part: BasePart, width: number, color: Color3, tail: Color3?, life: number, flat: boolean?)
	local trail = part:FindFirstChild("Streak") :: Trail?
	if not trail then
		local a, b = Instance.new("Attachment"), Instance.new("Attachment")
		a.Name, b.Name = "StreakA", "StreakB"
		a.Parent, b.Parent = part, part
		local new = Instance.new("Trail")
		new.Name = "Streak"
		new.Attachment0, new.Attachment1 = a, b
		new.LightInfluence = 0
		new.LightEmission = 0.3
		new.MinLength = 0.4
		new.Enabled = false
		new.Parent = part
		trail = new
	end
	local t = trail :: Trail
	local half = if flat then Vector3.new(width / 2, 0, 0) else Vector3.new(0, width / 2, 0)
	local a, b = t.Attachment0 :: Attachment, t.Attachment1 :: Attachment
	a.Position, b.Position = half, -half
	t.FaceCamera = not flat
	t.WidthScale = if flat then ROAD else THIN
	t.Transparency = if flat then SOFT else CLEAR
	t.Color = ColorSequence.new(color, tail or color)
	t.Lifetime = life
	t:Clear()
	t.Enabled = true
end

function Small.unstreak(part: BasePart)
	local trail = part:FindFirstChild("Streak") :: Trail?
	if trail then
		trail.Enabled = false
	end
end

return Small
