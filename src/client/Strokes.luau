--!strict
-- Shapes that several big effects share, drawn with client/Pieces: rings, cracks, stars, flying goo, rolling dust.
-- Positions are seen from the middle of the set. Counts are exact, the caller has already thought of the quality.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Pieces = require(script.Parent.Pieces)

local Strokes = {}

local T = GameConfig.Assets
local OY = GameConfig.Arena.OriginY
local WHITE = Color3.new(1, 1, 1)
local V = Vector3.new
local rng = Random.new()

type Set = Pieces.Set

-- how many of `count` pieces a device draws
function Strokes.share(count: number, quality: number): number
	return math.max(1, math.round(count * GameConfig.Effects.Share[quality]))
end

-- the floor below somebody's feet. Big shapes lie there, not on the platform. A little up, so tiles never cover them.
function Strokes.floorOf(feet: Vector3): Vector3
	local above = feet.Y - OY
	return V(feet.X, (if above > -3 and above < 120 then OY else feet.Y) + 0.28, feet.Z)
end

-- `out` studs from the middle, its front (-Z) pointing away from it
function Strokes.polar(angle: number, out: number, height: number?): CFrame
	return CFrame.Angles(0, angle, 0) * CFrame.new(0, height or 0, -out)
end
local polar = Strokes.polar

function Strokes.pick(name: string, fallback: string): string
	local id = (T :: { [string]: string })[name]
	return if id and id ~= "" then id else fallback
end

-- The floor turns dark around the middle while an effect gathers. It lifts again after the hit.
function Strokes.shade(set: Set, radius: number, grow: number, lifts: number)
	local size, start = V(radius * 2, 0.05, radius * 2), V(4, 0.05, 4)
	local color = Color3.fromHex("171430")
	local soft = T.SoftDark
	local shade = if soft ~= ""
		then Pieces.take(set, "Flat", color, CFrame.identity, start * 1.25, { clear = 0.3, texture = soft })
		else Pieces.take(set, "Disc", color, CFrame.identity, start, { clear = 0.5, dull = true })
	Pieces.go(shade, grow, nil, if soft ~= "" then size * 1.25 else size, "both")
	Pieces.go(shade, 0.3, nil, nil, "in", 1, lifts)
end

-- a ring on the floor from radius r0 to r1 that fades late
function Strokes.ring(set: Set, color: Color3, r0: number, r1: number, time: number, wait: number?, texture: string?, height: number?)
	local plate = Pieces.take(
		set,
		"Flat",
		color,
		CFrame.Angles(0, rng:NextNumber(0, 6), 0) + V(0, height or 0.14, 0),
		V(0.05, 0.05, 0.05),
		{ texture = texture or T.Shockwave }
	)
	Pieces.go(plate, 0.001, nil, V(r0 * 2, 0.05, r0 * 2), "line", 0, wait)
	Pieces.go(plate, time, nil, V(r1 * 2, 0.05, r1 * 2), "out", 1, (wait or 0) + 0.002)
end

-- A mesh (or any piece) that springs up after `wait`, stands there for `stay` and is gone again. It grows out of the point it stands on.
export type Spring = { wait: number?, grow: number?, stay: number?, gone: number?, ease: Pieces.Ease?, look: Pieces.Look? }
function Strokes.spring(set: Set, kind: Pieces.Kind, color: Color3, at: CFrame, size: Vector3, how: Spring?): Pieces.Piece?
	local h = how or {} :: Spring
	local wait, grow = h.wait or 0, h.grow or 0.1
	local piece = Pieces.take(set, kind, color, at, V(0.05, 0.05, 0.05), h.look)
	Pieces.go(piece, grow, nil, size, h.ease or "out", nil, wait)
	Pieces.go(piece, h.gone or 0.2, nil, V(0.05, 0.05, 0.05), "in", nil, wait + grow + (h.stay or 0.3))
	return piece
end

-- a wave with a real, thick lip that rolls from radius r0 to r1 and sinks into the floor
function Strokes.wall(set: Set, color: Color3, r0: number, r1: number, tall: number, time: number, wait: number?, spot: Vector3?)
	local wave = Pieces.take(set, "Shock", color, CFrame.Angles(0, rng:NextNumber(0, 6), 0) + (spot or Vector3.zero), V(0.05, 0.05, 0.05))
	local at = wait or 0
	Pieces.go(wave, 0.001, nil, V(r0 * 2, tall * 0.6, r0 * 2), "line", nil, at)
	Pieces.go(wave, time * 0.6, nil, V(r0 + (r1 - r0) * 0.85, tall / 2, r0 + (r1 - r0) * 0.85) * 2, "out", nil, at + 0.002)
	Pieces.go(wave, time * 0.4, nil, V(r1 * 2, 0.05, r1 * 2), "line", 0.35, at + time * 0.6)
	Pieces.go(wave, 0.03, nil, V(0.05, 0.05, 0.05), "line", nil, at + time)
end

-- the floor breaks: a dark gap, and light in it unless `light` is nil
function Strokes.broken(set: Set, dark: Color3, light: Color3?, wide: number, grow: number, stay: number, wait: number?, at: CFrame?)
	local seat = (at or CFrame.identity) * CFrame.Angles(0, rng:NextNumber(0, 6), 0)
	local how: Spring = { wait = wait, grow = grow, stay = stay, gone = 0.35, look = { bare = true, dull = true } }
	Strokes.spring(set, "Crack", dark, seat, V(wide, 0.16, wide * 0.95), how)
	if light then
		local inner: Spring = { wait = wait, grow = grow, stay = stay * 0.6, gone = 0.3, look = { bare = true } }
		Strokes.spring(set, "Crack", light, seat + V(0, 0.12, 0), V(wide * 0.9, 0.16, wide * 0.86), inner)
	end
end

-- a flat animated picture on the floor. It is not there at all until it has been loaded
function Strokes.sheet(set: Set, color: Color3, texture: string, wide: number, time: number, height: number, wait: number?)
	local seat = CFrame.Angles(0, rng:NextNumber(0, 6), 0) + V(0, height, 0)
	Pieces.take(set, "Sheet", color, seat, V(wide, 0.05, wide), { texture = texture, plays = time, wait = wait })
end

-- the bright frame of a hit: a flat white blob that is big at once and gone at once
function Strokes.core(set: Set, color: Color3, radius: number, height: number)
	local core = Pieces.take(set, "Blob", color, CFrame.new(0, height, 0), V(radius * 0.5, 2, radius * 0.5), { clear = 0.08 })
	Pieces.go(core, 0.06, nil, V(radius * 2, 3, radius * 2), "out")
	Pieces.go(core, 0.13, nil, V(radius * 1.2, 0.05, radius * 1.2), "in", 1, 0.07)
end

-- Crooked lines running outwards. They grow piece by piece and thin out where they are.
function Strokes.cracks(set: Set, color: Color3, reach: number, arms: number, steps: number, width: number, grow: number, stay: number, wait: number?)
	local start = rng:NextNumber(0, 6)
	arms = math.max(arms, 4) -- fewer look like a line
	for i = 1, arms do
		local angle = start + (i + rng:NextNumber(-0.3, 0.3)) / arms * math.pi * 2
		local long = reach * (if i % 3 == 1 then 1 else rng:NextNumber(0.55, 0.8)) / steps
		local from = V(0, 0.1 + i * 0.006, 0)
		for step = 1, steps do
			angle += rng:NextNumber(-0.5, 0.5)
			local to = from + V(math.sin(angle), 0, math.cos(angle)) * long
			local wide = math.max(width * (1 - (step - 1) / steps), width * 0.25)
			local seat = CFrame.lookAt((from + to) / 2, to)
			local line = Pieces.take(set, "Block", color, seat, V(0.05, 0.05, 0.05))
			local at = (wait or 0) + grow * (step - 1) / steps
			Pieces.go(line, 0.05, nil, V(wide, 0.1, long + wide * 0.6), "out", nil, at)
			Pieces.go(line, 0.35, nil, V(0.05, 0.1, long), "in", nil, at + stay + 0.05 * (steps - step))
			from = to
		end
	end
end

-- Long flat needles all round, a few long and many short. Every third one is dark: that gives a burst its depth.
function Strokes.star(set: Set, colors: { Color3 }, count: number, length: number, width: number, height: number, stay: number, turn: number?)
	for i = 1, count do
		local angle = (turn or 0) + i / count * math.pi * 2
		local long = length * (if i % 4 == 1 then 1 elseif i % 2 == 1 then rng:NextNumber(0.6, 0.72) else rng:NextNumber(0.34, 0.5))
		local wide = width * (0.6 + 0.4 * long / length)
		local needle = Pieces.take(set, "Blob", colors[(i - 1) % #colors + 1], polar(angle, 1, height), V(wide, 0.5, 2))
		Pieces.go(needle, 0.08, polar(angle, long / 2, height), V(wide, 0.5, long), "out")
		Pieces.go(needle, 0.24, polar(angle, long * 0.62, height), V(0.05, 0.4, long * 0.9), "in", nil, stay * rng:NextNumber(0.6, 1.1))
	end
end

-- Goo thrown out from the middle that lands flat and dries up, one drop after the other.
function Strokes.splash(set: Set, color: Color3, count: number, from: number, reach: number, size: number, height: number, stay: number)
	for i = 1, count do
		local angle = i / count * math.pi * 2 + rng:NextNumber(-0.15, 0.15)
		local out = reach * (if i % 3 == 0 then rng:NextNumber(0.9, 1) else rng:NextNumber(0.5, 0.8))
		local big = size * rng:NextNumber(0.6, 1.15)
		local shade = if i % 4 == 0 then color:Lerp(WHITE, 0.6) elseif i % 4 == 2 then color:Lerp(Color3.new(), 0.3) else color
		local drop = Pieces.take(set, "Blob", shade, polar(angle, from, height), V(big * 0.7, big * 0.6, big * 1.3), { dull = true })
		Pieces.go(drop, 0.16, polar(angle, out * 0.7, height + 2.5), V(big * 0.6, big * 0.6, big * 1.9), "out")
		Pieces.go(drop, 0.12, polar(angle, out, 0.25), V(big * 1.3, 0.5, big * 1.3), "in", nil, 0.16)
		Pieces.go(drop, 0.25, nil, V(0.05, 0.3, 0.05), "in", nil, 0.3 + stay * (0.3 + 0.7 * i / count))
	end
end

-- a ring of soft balls that rolls outwards and sinks into the floor
function Strokes.dust(set: Set, color: Color3, count: number, from: number, reach: number, size: number, time: number, wait: number?)
	for i = 1, count do
		local angle = i / count * math.pi * 2
		local big = size * rng:NextNumber(0.7, 1.2)
		local puff =
			Pieces.take(set, "Blob", color:Lerp(WHITE, rng:NextNumber(0, 0.4)), polar(angle, from, 0.4), V(0.05, 0.05, 0.05), { dull = true, clear = 0.15 })
		Pieces.go(puff, time * 0.55, polar(angle, from + (reach - from) * 0.8, big * 0.2), V(big * 1.2, big * 0.7, big), "out", nil, wait)
		Pieces.go(puff, time * 0.45, polar(angle, reach, 0), V(0.05, 0.05, 0.05), "in", nil, (wait or 0) + time * 0.55)
	end
end

-- drops that fly in from all sides and arrive after `time`
function Strokes.pull(set: Set, color: Color3, count: number, from: number, time: number, size: number, high: boolean?)
	for i = 1, count do
		local angle = i * 2.4
		local late = time * 0.45 * (i % 4) / 4
		local shade = if i % 3 == 0 then color:Lerp(WHITE, 0.7) else color
		local start = polar(angle, from * rng:NextNumber(0.75, 1), 1.5)
		local drop = Pieces.take(set, "Blob", shade, start, V(0.05, 0.05, 0.05), { high = high })
		Pieces.go(drop, (time - late) * 0.3, nil, V(size, size * 0.7, size * 1.6), "out", nil, late)
		Pieces.go(drop, (time - late) * 0.7, polar(angle, 1, 2), V(size * 0.5, size * 0.5, size * 3.4), "in", nil, late + (time - late) * 0.3)
		Pieces.go(drop, 0.02, nil, V(0.05, 0.05, 0.05), "line", nil, time)
	end
end

return Strokes
