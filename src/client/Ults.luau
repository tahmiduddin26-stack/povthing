--!strict
-- The ten ultimates. Each is a list of beats (VFX.md): tell, gather, hold, hit, echo, settle.
-- The hit is Weapons.ULT_IMPACT seconds after the press, the moment the server hurts the monsters.
-- Until then everything travels with the hero, afterwards it stays where it hit. Auras go on for as long as the boost.
-- Seen from about 70 studs above: big flat shapes count, tall thin ones do not.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Bus = require(script.Parent.Bus)
local Pieces = require(script.Parent.Pieces)
local State = require(script.Parent.State)
local Strokes = require(script.Parent.Strokes)
local Timeline = require(script.Parent.Timeline)
local Vfx = require(script.Parent.Vfx)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Ults = {}

local T = GameConfig.Assets
local HIT = Weapons.ULT_IMPACT
local GATHERED = HIT - 0.15 -- everything is in place, then it holds still
local rgb = Color3.fromHex
local WHITE = Color3.new(1, 1, 1)
local BLACK = rgb("0B0814")
local GOLD = rgb("FFD23F")
local TINY = Vector3.new(0.05, 0.05, 0.05)
local V, C, A = Vector3.new, CFrame.new, CFrame.Angles
local take, go, polar = Pieces.take, Pieces.go, Strokes.polar

type Show = {
	set: Pieces.Set,
	aura: Pieces.Set?, -- stays with the hero
	handle: Timeline.Handle,
	player: Player,
	color: Color3,
	core: Color3, -- near white
	dark: Color3,
	radius: number,
	seconds: number, -- how long a boost lasts
	quality: number,
	mine: boolean,
	calm: boolean,
	pulse: number, -- for auras
	bits: { Pieces.Piece }, -- what later beats need again
}
type Beat = { at: number, keep: boolean?, run: (Show) -> () }
type Ult = { beats: { Beat }, length: number, aura: boolean?, stays: boolean? }

local rng = Random.new()
local playing: { Show } = {}
local toldAt = -10

local function some(s: Show, count: number): number
	return Strokes.share(count, s.quality)
end

-- seconds left until beat time `t`, for clients that start late
local function left(s: Show, t: number): number
	return math.max(t - s.handle.clock, 0.03)
end

local function keep(s: Show, piece: Pieces.Piece?): Pieces.Piece?
	if piece then
		table.insert(s.bits, piece)
	end
	return piece
end

local function around(radius: number, inner: number?): Vector3
	local angle, out = rng:NextNumber(0, math.pi * 2), rng:NextNumber(inner or 4, radius)
	return V(math.cos(angle) * out, 0, math.sin(angle) * out)
end

---------------------------------------------------------------------------
-- what all of them share
---------------------------------------------------------------------------

-- the floor turns dark and drops of the hero's colour are drawn in
local function gather(s: Show, radius: number, drops: number)
	Strokes.shade(s.set, radius, left(s, GATHERED), left(s, HIT + 0.05))
	Strokes.pull(s.set, s.color, some(s, drops), radius * 0.8, left(s, GATHERED), 1.5)
	if s.mine then
		Vfx.dim(0.8, left(s, HIT))
	end
end

-- everything at once: the white frame, the light on the floor, the bump
local function strike(s: Show, power: number)
	local floor = s.set.floor
	Strokes.core(s.set, s.core, 8 + 12 * power, 2)
	Vfx.emit("Glow", floor + V(0, 3, 0), s.color, 20 + 30 * power, 1)
	if s.mine then
		Vfx.flash(s.color:Lerp(WHITE, 0.7), 0.25 + 0.3 * power, 0.16)
	end
	Vfx.shakeFrom(floor, 0.4 + 0.5 * power, 0.35 + 0.25 * power)
end

local function world(s: Show, offset: Vector3): Vector3
	return s.set.floor + offset
end

local function shrink(pieces: { Pieces.Piece }, time: number, spread: number)
	for i, piece in pieces do
		go(piece, time, nil, TINY, "in", nil, spread * (i - 1) / math.max(#pieces, 1))
	end
	table.clear(pieces)
end

local SHOWS: { [string]: Ult } = {}

---------------------------------------------------------------------------
-- ROOKIE, bubble blast: a soap bubble grows around the hero until it bursts
---------------------------------------------------------------------------

SHOWS.bubble = {
	length = 1.7,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 26, 10)
				local time = left(s, GATHERED)
				local skin = keep(s, take(s.set, "Blob", s.color, C(0, 3, 0), V(3, 3, 3), { clear = 0.55, high = true }))
				go(skin, time, nil, V(27, 22, 27), "both")
				local rim = keep(s, take(s.set, "Flat", WHITE, C(0, 3, 0), V(3, 0.05, 3), { texture = T.Ring, high = true }))
				go(rim, time, nil, V(30, 0.05, 30), "both")
				-- the window that every cartoon bubble mirrors
				local shine = keep(s, take(s.set, "Blob", WHITE, C(-1, 4, -1), TINY, { clear = 0.05, high = true }))
				go(shine, time, C(-6.5, 11.5, -4) * A(0, 0.9, 0.3), V(6.5, 1, 2.6), "both")
				local dot = keep(s, take(s.set, "Blob", WHITE, C(-1, 4, -1), TINY, { clear = 0.05, high = true }))
				go(dot, time, C(-9.5, 9, 1.5), V(1.8, 1, 1.8), "both")
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.5)
				local skin, rim, shine, dot = s.bits[1], s.bits[2], s.bits[3], s.bits[4]
				go(skin, 0.09, nil, V(s.radius * 2, 14, s.radius * 2), "out", 0.8)
				go(skin, 0.07, nil, nil, "line", 1, 0.09)
				go(rim, 0.1, C(0, 1, 0), V(s.radius * 2.2, 0.05, s.radius * 2.2), "out")
				go(rim, 0.3, nil, nil, "line", 1, 0.1)
				go(shine, 0.04, nil, TINY, "line")
				go(dot, 0.04, nil, TINY, "line")
				table.clear(s.bits)
				Strokes.splash(s.set, s.color, some(s, 22), 9, s.radius, 4, 3, 0.8)
				Vfx.emit("Burst", world(s, V(0, 5, 0)), s.core, 40, 1)
				Vfx.emit("Hearts", world(s, V(0, 5, 0)), WHITE, 6, some(s, 12))
			end,
		},
		{
			at = HIT + 0.1,
			run = function(s)
				Strokes.ring(s.set, WHITE, 10, s.radius + 6, 0.45, 0, Strokes.pick("GooRing", T.Shockwave))
				-- small bubbles swell up and pop one after the other, faster and faster
				local count = some(s, 9)
				for i = 1, count do
					local at = 0.5 * (1 - (1 - i / count) ^ 1.6)
					local big = rng:NextNumber(5, 9)
					local ball = take(s.set, "Blob", s.color:Lerp(WHITE, 0.45), C(around(s.radius - 5, 10) + V(0, 2.5, 0)), TINY, { clear = 0.4 })
					go(ball, 0.16, nil, V(big, big, big), "back", nil, at)
					go(ball, 0.07, nil, V(big, big, big) * 1.5, "out", 1, at + 0.2)
				end
			end,
		},
	},
}

---------------------------------------------------------------------------
-- SIR SLAMMER, king quake: his crown slams down and runs out over the floor, three times
---------------------------------------------------------------------------

local POINTS = 8

-- side `i` of a zigzag ring with 8 points
local function side(i: number, radius: number, height: number, wide: number, tall: number): (CFrame, Vector3)
	local function corner(k: number): Vector3
		local angle, out = k / (POINTS * 2) * math.pi * 2, if k % 2 == 0 then radius * 1.2 else radius * 0.86
		return V(math.cos(angle) * out, height, math.sin(angle) * out)
	end
	local a, b = corner(i), corner(i + 1)
	return CFrame.lookAt((a + b) / 2, b), V(wide, tall, (b - a).Magnitude + wide * 0.7)
end

local function crownWave(s: Show, color: Color3, reach: number, wide: number)
	for i = 1, POINTS * 2 do
		local cf0, size0 = side(i, 5, 0.6, wide, 1.6)
		local cf1, size1 = side(i, reach / 1.2, 0.4, wide * 0.55, 0.8)
		local wall = take(s.set, "Block", color, cf0, size0)
		go(wall, 0.3, cf1, size1, "out")
		go(wall, 0.2, nil, V(0.05, 0.3, size1.Z), "in", nil, 0.2)
	end
end

SHOWS.quake = {
	length = 1.8,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 24, 8)
				local time = left(s, GATHERED)
				for i = 1, POINTS * 2 do
					local cf0, size0 = side(i, 1, 4, 0.4, 0.6)
					local cf1, size1 = side(i, 6.4, 13, 1.5, 2.6)
					local wall = keep(s, take(s.set, "Block", if i % 2 == 0 then GOLD else rgb("FFE58A"), cf0, size0, { high = true }))
					go(wall, time, cf1, size1, "back")
				end
				for i = 1, POINTS do -- jewels on the points
					local spot = polar(i / POINTS * math.pi * 2 + math.pi / 2, 7.7, 14)
					local jewel = keep(s, take(s.set, "Blob", s.color, C(0, 5, 0), TINY, { high = true }))
					go(jewel, time, spot, V(2, 2, 2), "back")
				end
			end,
		},
		{
			at = HIT - 0.05,
			keep = true,
			run = function(s)
				for _, piece in s.bits do -- down it comes
					go(piece, 0.05, piece.cf - V(0, 12.5, 0), nil, "in")
					go(piece, 0.01, nil, TINY, "line", nil, 0.05)
				end
				table.clear(s.bits)
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.55)
				crownWave(s, GOLD, s.radius * 0.8, 3)
				Strokes.cracks(s.set, s.dark, s.radius * 0.95, some(s, 8), 4, 1.5, 0.16, 0.7)
				-- slabs of floor tilt up around him
				local count = some(s, 9)
				for i = 1, count do
					local angle, out = i / count * math.pi * 2, rng:NextNumber(11, 15)
					local slab = take(s.set, "Block", s.dark:Lerp(s.color, 0.35), polar(angle, out, -2), V(6, 1.2, 4), { dull = true })
					go(slab, 0.09, polar(angle, out + 1, 1.2) * A(0.55, 0, 0), nil, "out")
					go(slab, 0.35, polar(angle, out + 1, -2), TINY, "in", nil, 0.6 + 0.3 * i / count)
				end
				Vfx.chunks(world(s, V(0, 0, 0)), s.color, some(s, 10), 1.1, 30, true)
			end,
		},
		{
			at = HIT + 0.2,
			run = function(s)
				if s.quality > 1 then
					crownWave(s, s.color, s.radius, 3.4)
				end
				Vfx.shakeFrom(s.set.floor, 0.7, 0.35)
				Strokes.dust(s.set, s.color:Lerp(WHITE, 0.5), some(s, 10), 8, s.radius * 0.8, 5, 0.6)
			end,
		},
		{
			at = HIT + 0.35,
			run = function(s)
				crownWave(s, s.core, s.radius * 1.2, 4)
				Strokes.ring(s.set, GOLD, 12, s.radius * 1.3, 0.4)
				Vfx.shakeFrom(s.set.floor, 0.95, 0.5)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- PROF. VOLT, lightning storm: a ring of clouds closes above him and empties itself
---------------------------------------------------------------------------

local function bolts(s: Show, count: number)
	for i = 1, count do
		local spot = world(s, around(s.radius * 0.75, 12))
		Vfx.lightning(spot + V(rng:NextNumber(-7, 7), 15, -4), spot, s.color)
		Strokes.ring(s.set, s.color, 2, 7, 0.25, 0.02 * i, nil, 0.16)
	end
end

SHOWS.storm = {
	length = 1.8,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, s.radius * 0.8, 6)
				local time, count = left(s, GATHERED), some(s, 18)
				for i = 1, count do
					local angle = i / count * math.pi * 2
					local out = if i % 3 == 0 then 36 elseif i % 3 == 1 then 31 else 25
					local size = V(rng:NextNumber(15, 19), 6, rng:NextNumber(11, 14)) * (if s.quality == 3 then 1 else 1.35)
					local tone = if i % 3 == 0 then rgb("2E2A44") elseif i % 3 == 1 then rgb("4A4568") else rgb("6B658C")
					local cloud = keep(s, take(s.set, "Blob", tone, polar(angle - 0.9, 52, 13), size * 0.3, { dull = true, clear = 0.3 }))
					go(cloud, time, polar(angle, out, 13 + i % 3), size, "both")
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.6)
				for i, cloud in s.bits do -- lit from inside, for a moment
					go(cloud, 0.03, nil, nil, "line", nil, nil, if i % 2 == 0 then s.color else s.core)
					go(cloud, 0.22, nil, nil, "line", 0.55, 0.06, if i % 2 == 0 then rgb("4A4568") else rgb("2E2A44"))
				end
				Strokes.cracks(s.set, s.color, s.radius * 0.95, some(s, 8), 5, 1.6, 0.06, 0.12)
				if s.quality > 1 then
					Strokes.cracks(s.set, s.core, s.radius * 0.7, some(s, 5), 4, 0.9, 0.05, 0.1)
				end
				bolts(s, some(s, 4))
			end,
		},
		{
			at = HIT + 0.16,
			run = function(s)
				bolts(s, some(s, 3))
			end,
		},
		{
			at = HIT + 0.3,
			run = function(s)
				bolts(s, some(s, 4))
				Strokes.ring(s.set, rgb("8C7BFF"), 14, s.radius, 0.5)
				Vfx.shakeFrom(s.set.floor, 0.4, 0.25)
			end,
		},
		{
			at = HIT + 0.5,
			run = function(s)
				shrink(s.bits, 0.35, 0.4)
				Vfx.emit("Spark", world(s, V(0, 3, 0)), s.color, 6, some(s, 12))
			end,
		},
	},
}

---------------------------------------------------------------------------
-- CHEF CHOMP, dinner bell: the bell swings over a round table that is laid in one go
---------------------------------------------------------------------------

type BellPart = { kind: Pieces.Kind, color: Color3, at: Vector3, size: Vector3 }
local BELL: { BellPart } = {
	{ kind = "Blob", color = rgb("FFC52E"), at = V(0, -4, 0), size = V(11, 12, 11) },
	{ kind = "Disc", color = rgb("FFB01F"), at = V(0, -7, 0), size = V(12, 4, 12) },
	{ kind = "Disc", color = rgb("E88A12"), at = V(0, -9.4, 0), size = V(15.5, 1.5, 15.5) },
	{ kind = "Disc", color = rgb("FF6A4A"), at = V(0, -6, 0), size = V(12.5, 1.1, 12.5) },
	{ kind = "Blob", color = rgb("7A3C10"), at = V(0, -10.6, 0), size = V(4.2, 4.2, 4.2) },
	{ kind = "Blob", color = rgb("FFF3C4"), at = V(-3, -0.4, -2.2), size = V(3.4, 2, 2) },
	{ kind = "Blob", color = rgb("E88A12"), at = V(0, 2.6, 0), size = V(3.6, 2.6, 3.6) },
}

local function swing(s: Show, tilt: number, scale: number, time: number, ease: Pieces.Ease, wait: number?)
	for i, piece in s.bits do
		local part = BELL[i]
		go(piece, time, C(0, 20, 0) * A(0, 0, tilt) * C(part.at * scale), part.size * scale, ease, nil, wait)
	end
end

SHOWS.feast = {
	length = 2,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 24, 8)
				for _, part in BELL do
					local at = C(0, 20, 0) * C(part.at * 0.1)
					local piece = take(s.set, part.kind, part.color, at, part.size * 0.1, { high = true, dull = true })
					if not piece then
						break -- swing() counts on the order
					end
					keep(s, piece)
				end
				swing(s, 0.75, 1, left(s, GATHERED), "both")
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.4)
				swing(s, -0.7, 1.12, 0.09, "out")
				-- the table: a red cloth, a cream one over it, plates with food
				for i, cloth in { { rgb("FF6A4A"), 62, 0.04 }, { rgb("FFF4DE"), 55, 0.1 } } :: { any } do
					local round = take(s.set, "Disc", cloth[1], C(0, cloth[3], 0), V(4, 0.06, 4), { dull = true, clear = 0.2 })
					go(round, 0.1, nil, V(cloth[2], 0.06, cloth[2]), "out")
					go(round, 0.3, nil, V(0.05, 0.05, 0.05), "in", nil, 1.0 + 0.1 * (2 - i))
				end
				local count = some(s, 9)
				for i = 1, count do
					local angle, late = i / count * math.pi * 2, 0.03 * i
					local gone = 0.7 + 0.35 * i / count
					local plate = take(s.set, "Disc", WHITE, polar(angle, 19.5, 0.3), TINY, { dull = true })
					go(plate, 0.14, nil, V(9.5, 0.3, 9.5), "back", nil, late)
					go(plate, 0.18, nil, TINY, "in", nil, gone)
					local rim = take(s.set, "Disc", rgb("6FD6C0"), polar(angle, 19.5, 0.4), TINY, { dull = true })
					go(rim, 0.14, nil, V(6.8, 0.3, 6.8), "back", nil, late + 0.02)
					go(rim, 0.18, nil, TINY, "in", nil, gone)
					local food = take(s.set, "Blob", Vfx.PARTY[i % #Vfx.PARTY + 1], polar(angle, 19.5, 1.4), TINY, { dull = true })
					go(food, 0.16, nil, V(4.4, 3.2, 3.6), "back", nil, late + 0.05)
					go(food, 0.12, nil, TINY, "in", nil, gone - 0.1)
				end
				Strokes.ring(s.set, GOLD, 8, s.radius, 0.45)
				Vfx.emit("Hearts", world(s, V(0, 5, 0)), WHITE, 8, some(s, 16))
			end,
		},
		{
			at = HIT + 0.2,
			run = function(s)
				swing(s, 0.55, 1.05, 0.18, "both")
				Strokes.ring(s.set, rgb("8CFF9E"), 8, s.radius, 0.5, 0.05)
			end,
		},
		{
			at = HIT + 0.42,
			run = function(s)
				swing(s, -0.35, 1, 0.2, "both")
				Strokes.ring(s.set, GOLD, 8, s.radius * 1.1, 0.55, 0.05, T.Ring)
				Vfx.emit("Hearts", world(s, V(0, 5, 0)), WHITE, 7, some(s, 10))
			end,
		},
		{
			at = HIT + 0.9,
			run = function(s)
				swing(s, 0, 0.02, 0.28, "in")
				table.clear(s.bits)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- FROSTINE, deep freeze: a bud of ice that snaps open into a flower
---------------------------------------------------------------------------

type Layer = { count: number, long: number, wide: number, color: Color3, height: number }
local PETALS: { Layer } = {
	{ count = 7, long = 38, wide = 14, color = rgb("4FB4F2"), height = 0.4 },
	{ count = 7, long = 27, wide = 11, color = rgb("9BE4FF"), height = 0.9 },
	{ count = 6, long = 16, wide = 7.5, color = rgb("F2FCFF"), height = 1.5 },
}

SHOWS.freeze = {
	length = 1.9,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 34, 10)
				local time = left(s, GATHERED)
				for l, layer in PETALS do
					if s.quality == 1 and l == 2 then
						continue
					end
					for i = 1, layer.count do
						local angle = (i + l * 0.5) / layer.count * math.pi * 2
						local out = 2.5 + (3 - l) * 1.6
						-- standing up and leaning in: a closed bud
						local seat = polar(angle, out + 4, 1) * A(0.4, 0, 0)
						local petal = keep(s, take(s.set, "Blob", layer.color, seat, TINY, { high = true, clear = 0.08 }))
						go(petal, time, polar(angle, out, 6) * A(1.35, 0, 0), V(layer.wide * 0.55, 0.9, 13), "both")
					end
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.55)
				local n = 0
				for l, layer in PETALS do
					if s.quality == 1 and l == 2 then
						continue
					end
					for i = 1, layer.count do
						n += 1
						local angle = (i + l * 0.5) / layer.count * math.pi * 2
						local petal = s.bits[n]
						go(petal, 0.09, polar(angle, layer.long * 0.52, layer.height) * A(0.03, 0, 0), V(layer.wide, 0.8, layer.long), "out", 0.25)
						-- the outer leaves break first
						go(petal, 0.28, nil, V(0.05, 0.4, layer.long * 0.8), "in", nil, 0.5 + 0.18 * (l - 1) + 0.12 * i / layer.count)
					end
				end
				table.clear(s.bits)
				local sheet = take(s.set, "Disc", s.color, C(0, 0.02, 0), V(6, 0.05, 6), { clear = 0.55, dull = true })
				go(sheet, 0.14, nil, V(s.radius * 1.9, 0.05, s.radius * 1.9), "out")
				go(sheet, 0.7, nil, nil, "line", 1, 0.5)
				local frost = Strokes.pick("FrostStar", T.Rays)
				Strokes.ring(s.set, WHITE, 10, s.radius * 0.9, 0.7, 0, frost)
				-- crystals out where the cold ends
				local count = some(s, 16)
				for i = 1, count do
					local angle, tall = i / count * math.pi * 2 + rng:NextNumber(-0.1, 0.1), rng:NextNumber(4, 7)
					local out = s.radius * rng:NextNumber(0.6, 0.78)
					local lean = polar(angle, out, tall * 0.3) * A(-0.7, 0.4, 0)
					local ice = take(s.set, "Block", if i % 2 == 0 then s.core else s.color, polar(angle, out, -1), TINY, { clear = 0.1 })
					go(ice, 0.08, lean, V(1.8, tall, 1.8), "out", nil, 0.02)
					go(ice, 0.2, nil, TINY, "in", nil, 0.6 + 0.5 * i / count)
				end
				Vfx.emit("Spark", world(s, V(0, 2, 0)), WHITE, 9, some(s, 14))
			end,
		},
		{
			at = HIT + 0.1,
			run = function(s)
				Strokes.ring(s.set, s.color, 20, s.radius, 0.5)
				Strokes.star(s.set, { WHITE, s.core }, some(s, 12), 13, 1.6, 2.2, 0.7)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- KABOOM, boom shower: shadows on the floor first, then the round bombs that made them
---------------------------------------------------------------------------

-- a shadow that grows for `time` seconds, a bomb that falls into it, a boom
local function bomb(s: Show, spot: Vector3, size: number, time: number)
	local rim = take(s.set, "Disc", rgb("FF9A2E"), C(spot + V(0, 0.1, 0)), TINY)
	go(rim, time * 0.8, nil, V(size * 2 + 1.6, 0.05, size * 2 + 1.6), "both")
	go(rim, 0.12, nil, TINY, "in", nil, time)
	local shade = take(s.set, "Disc", BLACK, C(spot + V(0, 0.16, 0)), TINY, { dull = true })
	go(shade, time * 0.8, nil, V(size * 2, 0.05, size * 2), "both")
	go(shade, 0.4, nil, TINY, "in", nil, time + 0.35 + rng:NextNumber(0, 0.3)) -- stays as a scorch mark
	local high, fall = spot + V(12, 62, -10), math.min(0.26, time)
	local land = spot + V(0, size * 0.4, 0)
	local shell = V(size, size, size)
	local looks = { { rgb("231D33"), V(0, 0, 0), shell }, { GOLD, V(size * 0.35, size * 0.5, -size * 0.1), shell * 0.38 } } :: { any }
	if s.quality > 1 then
		table.insert(looks, { rgb("8A84A8"), V(-size * 0.2, size * 0.36, -size * 0.12), shell * 0.3 })
	end
	for i, look in looks do
		local ball = take(s.set, "Blob", look[1], C(high + look[2]), TINY, { dull = i ~= 2 })
		go(ball, 0.01, nil, look[3], "line", nil, time - fall)
		go(ball, fall - 0.01, C(land + look[2]), look[3], "in", nil, time - fall + 0.01)
		go(ball, 0.01, nil, TINY, "line", nil, time)
	end
end

local function boom(s: Show, spot: Vector3, size: number)
	Vfx.explosion(world(s, spot), size * 1.6, s.color)
end

SHOWS.meteor = {
	length = 2,
	stays = true,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, s.radius, 0)
				local first = math.max(some(s, 5), 3)
				local later = some(s, 7)
				local turn = rng:NextNumber(0, 6)
				for i = 1, first do
					local spot = polar(turn + i / first * math.pi * 2, 19).Position
					bomb(s, spot, 7.5, left(s, HIT))
					s.handle:add(task.delay(left(s, HIT), boom, s, spot, 7.5))
				end
				-- the rest comes in ever faster
				for i = 1, later do
					local spot = polar(turn + i * 2.4, s.radius * rng:NextNumber(0.6, 0.9)).Position
					local at = HIT + 0.1 + 0.55 * (1 - (1 - i / later) ^ 1.7)
					bomb(s, spot, 5, left(s, at))
					s.handle:add(task.delay(left(s, at), boom, s, spot, 5))
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.6)
				Strokes.ring(s.set, s.color, 14, s.radius, 0.45)
				Strokes.cracks(s.set, rgb("FF8A2A"), 26, some(s, 6), 4, 1.3, 0.12, 0.5)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- SHADE, shadow rush: a black pool with a burning rim, and copies that break out of it
---------------------------------------------------------------------------

-- a dark figure with a bright edge, seen from above
local function figure(s: Show, from: CFrame, to: CFrame, time: number, ease: Pieces.Ease, gone: number)
	local looks = {
		{ "Disc", s.color, V(0, 0.4, 0), V(5.2, 0.2, 5.2) },
		{ "Blob", BLACK, V(0, 2.6, 0), V(3.6, 4.6, 2.8) },
		{ "Blob", BLACK, V(0, 5.6, -0.3), V(2.6, 2.6, 2.6) },
	} :: { any }
	for i, look in looks do
		if s.quality == 1 and i == 3 then
			continue
		end
		local piece = take(s.set, look[1], look[2], from * C(look[3]), look[4], { dull = i > 1 })
		go(piece, time, to * C(look[3]), nil, ease)
		go(piece, 0.14, nil, TINY, "in", nil, gone)
	end
end

SHOWS.shadow = {
	length = 1.7,
	aura = true,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 22, 0)
				local time = left(s, GATHERED)
				local rim = keep(s, take(s.set, "Disc", s.color, C(0, 0.1, 0), TINY))
				go(rim, time, nil, V(15, 0.05, 15), "both")
				local pool = keep(s, take(s.set, "Disc", BLACK, C(0, 0.2, 0), TINY, { dull = true }))
				go(pool, time, nil, V(13.4, 0.05, 13.4), "both")
				local count = some(s, 6)
				for i = 1, count do -- they step into him
					local angle = i / count * math.pi * 2
					figure(s, polar(angle, 21), polar(angle, 1), time, "in", time)
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.35)
				local rim, pool = s.bits[1], s.bits[2]
				local wide = s.radius * 2
				go(rim, 0.09, nil, V(wide + 2.6, 0.05, wide + 2.6), "out")
				go(rim, 0.45, nil, TINY, "in", nil, 0.6)
				go(pool, 0.08, nil, V(wide, 0.05, wide), "out")
				go(pool, 0.4, nil, TINY, "in", nil, 0.62)
				table.clear(s.bits)
				local count = some(s, 26)
				for i = 1, count do -- the jagged edge
					local angle, long = i / count * math.pi * 2, if i % 3 == 0 then rng:NextNumber(12, 16) else rng:NextNumber(5, 9)
					local tooth = take(s.set, "Blob", if i % 2 == 0 then BLACK else s.color, polar(angle, 6, 0.4), V(3, 0.5, 3), { dull = i % 2 == 0 })
					go(tooth, 0.09, polar(angle, s.radius + long * 0.3, 0.4), V(3.2, 0.5, long), "out")
					go(tooth, 0.2, polar(angle, s.radius * 0.8, 0.3), V(0.05, 0.3, 2), "in", nil, 0.45 + 0.2 * (i % 4) / 4)
				end
				local clones = math.max(some(s, 6), 3)
				for i = 1, clones do
					local angle = (i + 0.5) / clones * math.pi * 2
					figure(s, polar(angle, 2, 0.4), polar(angle, 27, 0.4), 0.2, "out", 0.34 + 0.04 * i)
					local streak = take(s.set, "Blob", s.core, polar(angle, 3, 1), V(1.6, 0.6, 2))
					go(streak, 0.12, polar(angle, 14, 1), V(1.8, 0.6, 22), "out")
					go(streak, 0.16, polar(angle, 21, 1), V(0.05, 0.4, 10), "in", nil, 0.14)
				end
				if s.aura then
					local ring = take(s.aura, "Disc", s.color, C(0, 0.35, 0), TINY, { high = true })
					go(ring, 0.2, nil, V(9, 0.05, 9), "back", nil, 0.6)
					local hole = take(s.aura, "Disc", BLACK, C(0, 0.42, 0), TINY, { high = true, dull = true })
					go(hole, 0.2, nil, V(7.8, 0.05, 7.8), "back", nil, 0.6)
					for i = 1, 3 do
						local wisp =
							take(s.aura, "Blob", if i == 1 then s.color else BLACK, polar(i * 2.1, 4.6, 1.2), TINY, { high = true, dull = i > 1, orbit = 5 })
						go(wisp, 0.2, nil, V(1.1, 0.9, 3.4) * 1, "back", nil, 0.6)
						go(wisp, 0.01, polar(i * 2.1, 4.6, 1.2) * A(0, math.pi / 2, 0), nil, "line", nil, 0.82)
					end
				end
			end,
		},
		{
			at = HIT + 0.12,
			run = function(s)
				Strokes.ring(s.set, s.color, 12, s.radius * 1.35, 0.4)
				Vfx.emit("Smoke", world(s, V(0, 2, 0)), s.color, 8, some(s, 10))
				Vfx.afterimage(s.player, s.color)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- DJ DISCO, dance fever: the floor becomes a disco floor
---------------------------------------------------------------------------

local GRID: { { reach: number, step: number } } = {
	{ reach = 1, step = 20 },
	{ reach = 2, step = 14 },
	{ reach = 4, step = 9.6 },
}

local function tileColor(x: number, z: number, beat: number): Color3
	return Vfx.PARTY[(x * 2 + z * 3 + beat * 2) % #Vfx.PARTY + 1]
end

local function eachTile(s: Show, fn: (index: number, x: number, z: number, out: number) -> ())
	local grid, n = GRID[s.quality], 0
	for x = -grid.reach, grid.reach do
		for z = -grid.reach, grid.reach do
			local out = math.sqrt(x * x + z * z) / grid.reach
			if out < 1.19 or s.quality == 1 then
				n += 1
				fn(n, x, z, out)
			end
		end
	end
end

-- the pattern jumps on the beat, softly and at most three times a second
local function nextBeat(beat: number): (Show) -> ()
	return function(s)
		if s.calm then
			return
		end
		eachTile(s, function(i, x, z)
			go(s.bits[i], 0.1, nil, nil, "both", nil, nil, tileColor(x, z, beat))
		end)
		if beat % 2 == 1 then
			Vfx.emit("Stars", world(s, around(24) + V(0, 4, 0)), Vfx.PARTY[beat % #Vfx.PARTY + 1], 6, some(s, 6))
		end
	end
end

SHOWS.dance = {
	length = 2.4,
	stays = true,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				local time, step = left(s, GATHERED), GRID[s.quality].step
				eachTile(s, function(_, x, z, out)
					local late = time * 0.5 * (1 - math.min(out, 1)) -- from the edge to the middle
					local tile = take(s.set, "Block", rgb("2B1B45"), C(x * step, 0.05, z * step), TINY, { clear = 0.12 })
					keep(s, tile)
					go(tile, time * 0.5, nil, V(step * 0.92, 0.12, step * 0.92), "back", nil, late)
				end)
				if s.mine then
					Vfx.dim(1, left(s, HIT))
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.4)
				eachTile(s, function(i, x, z)
					go(s.bits[i], 0.05, nil, nil, "line", nil, nil, tileColor(x, z, 0))
				end)
				Strokes.ring(s.set, WHITE, 16, s.radius, 0.5)
				for i = 1, 2 do -- the light of the mirror ball turns over the floor
					local rays = take(s.set, "Flat", if i == 1 then WHITE else GOLD, C(0, 0.35 + i * 0.05, 0), V(10, 0.05, 10), {
						texture = T.Rays,
						clear = 0.35,
						spin = if i == 1 then 1.4 else -1,
					})
					go(rays, 0.1, nil, V(84, 0.05, 84), "out")
					go(rays, 0.5, nil, nil, "line", 1, 1.1)
				end
				local ball = take(s.set, "Blob", rgb("DDE6FF"), C(0, 26, 0), TINY, { high = true })
				go(ball, 0.1, C(0, 18, 0), V(7.5, 7.5, 7.5), "back")
				go(ball, 0.25, C(0, 30, 0), TINY, "in", nil, 1.2)
				for i = 1, some(s, 8) do
					local mirror =
						take(s.set, "Block", Vfx.PARTY[i % #Vfx.PARTY + 1], polar(i * 0.8, 3.2, 18 + (i % 3) * 1.2), TINY, { high = true, orbit = 2.5 })
					go(mirror, 0.1, nil, V(1.6, 1.6, 0.6), "back", nil, 0.04)
					go(mirror, 0.2, nil, TINY, "in", nil, 1.15)
				end
				Vfx.confetti(world(s, V(0, 1, 0)), some(s, 30), 34, true)
			end,
		},
		{ at = HIT + 0.38, run = nextBeat(1) },
		{ at = HIT + 0.76, run = nextBeat(2) },
		{ at = HIT + 1.14, run = nextBeat(3) },
		{
			at = HIT + 1.35,
			run = function(s)
				eachTile(s, function(i, _, _, out)
					go(s.bits[i], 0.2, nil, TINY, "in", nil, 0.28 * out)
				end)
				table.clear(s.bits)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- FANG, rampage: claws tear the floor open, then he burns until the boost is over
---------------------------------------------------------------------------

local function claws(s: Show, turn: number, reach: number, stay: number)
	for i = -1, 1 do
		local lane = A(0, turn, 0) * C(i * 10, 0, math.abs(i) * 4) * A(0, i * -0.12, 0)
		local long = reach * (if i == 0 then 1 else 0.82)
		local tones = { { BLACK, 8, 0.2, 1.08 }, { s.color, 5.4, 0.45, 1 }, { s.core, 2, 0.7, 0.86 } } :: { any }
		for t, tone in tones do
			local late = 0.02 * (i + 1)
			local mark = take(s.set, "Blob", tone[1], lane * C(0, tone[3], long / 2), TINY, { dull = t == 1 })
			go(mark, 0.08, lane * C(0, tone[3], 0), V(tone[2], 0.5, long * tone[4]), "out", nil, late)
			-- the light goes first, the black scratch last
			go(mark, 0.25, nil, V(0.05, 0.4, long * tone[4]), "in", nil, late + stay + 0.16 * (3 - t))
		end
	end
end

SHOWS.rampage = {
	length = 1.8,
	aura = true,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 24, 6)
				local time, count = left(s, GATHERED), some(s, 14)
				for i = 1, count do -- a mane of spikes closes in
					local angle = i / count * math.pi * 2
					local spike = keep(s, take(s.set, "Blob", if i % 2 == 0 then BLACK else s.color, polar(angle, 22, 1), V(1, 0.6, 1), { dull = i % 2 == 0 }))
					go(spike, time, polar(angle, 8.5, 1), V(3.2, 0.8, 8), "both")
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.5)
				for i, spike in s.bits do
					go(spike, 0.09, spike.cf * C(0, 0, -7), V(3.6, 0.8, 15), "out")
					go(spike, 0.2, nil, V(0.05, 0.4, 8), "in", nil, 0.12 + 0.02 * (i % 5))
				end
				table.clear(s.bits)
				claws(s, 0.5, 50, 0.22)
				Vfx.chunks(s.set.floor, s.color, some(s, 12), 1.1, 32, true)
				if s.aura then
					local rim = take(s.aura, "Disc", s.color, C(0, 0.3, 0), TINY, { high = true })
					go(rim, 0.2, nil, V(15, 0.05, 15), "back", nil, 0.3)
					local floor = take(s.aura, "Disc", rgb("2A1040"), C(0, 0.38, 0), TINY, { high = true, dull = true })
					go(floor, 0.2, nil, V(13.6, 0.05, 13.6), "back", nil, 0.3)
					local count = some(s, 14)
					for i = 1, count do
						local flame = take(
							s.aura,
							"Blob",
							if i % 3 == 0 then s.core elseif i % 3 == 1 then s.color else rgb("FF5CA8"),
							polar(i / count * math.pi * 2, 6.6, 1),
							TINY,
							{ high = true, orbit = 2.2 }
						)
						keep(s, flame)
					end
				end
			end,
		},
		{
			at = HIT + 0.34, -- the other paw
			run = function(s)
				claws(s, -0.6, 44, 0.3)
				Strokes.ring(s.set, s.color, 10, 32, 0.4)
				Vfx.shakeFrom(s.set.floor, 0.6, 0.3)
			end,
		},
	},
}

-- the flames lick outwards in turn. Called a few times a second while the rage lasts
local function burn(s: Show)
	for i, flame in s.bits do
		local angle = i / #s.bits * math.pi * 2
		local tall = (if (i + math.floor(s.pulse * 4)) % 2 == 0 then 1 else 0.55) * rng:NextNumber(0.85, 1.1)
		go(flame, 0.24, polar(angle, 6.4 + tall, 1.2) * A(0.5, 0, 0), V(2, 1.6, 5.5 * tall), "both")
	end
end

---------------------------------------------------------------------------
-- NOVA, supernova: a black hole swallows the light, shrinks to a point and turns white
---------------------------------------------------------------------------

SHOWS.nova = {
	length = 2.1,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, s.radius * 0.8, 0)
				local time = left(s, GATHERED - 0.03)
				for i = 1, 2 do -- the light it drinks
					local swirl = keep(
						s,
						take(s.set, "Flat", if i == 1 then s.color else rgb("FF8A3D"), C(0, 2 + i * 0.1, 0), V(70, 0.05, 70), {
							texture = T.Rays,
							clear = 0.15,
							spin = if i == 1 then 7 else 5,
						})
					)
					go(swirl, time, nil, V(26, 0.05, 26), "in")
				end
				local rim = keep(s, take(s.set, "Disc", s.core, C(0, 3, 0), TINY))
				go(rim, time * 0.8, nil, V(17.5, 0.05, 17.5), "both")
				local hole = keep(s, take(s.set, "Blob", BLACK, C(0, 5, 0), TINY, { dull = true }))
				go(hole, time * 0.8, nil, V(16, 9, 16), "both")
				local count = some(s, 26)
				for i = 1, count do
					local far, late = rng:NextNumber(26, 46), time * 0.4 * (i % 5) / 5
					local tone = if i % 3 == 0 then s.dark elseif i % 3 == 1 then s.color else s.core
					local bit = take(s.set, "Block", tone, polar(i * 2.4, far, 3), V(1.8, 1.2, 3.4), { orbit = 6, dull = i % 3 == 0 })
					go(bit, time - late, polar(i * 2.4 + 1, 3, 4), V(0.5, 0.5, 3), "in", nil, late)
					go(bit, 0.02, nil, TINY, "line", nil, time)
				end
			end,
		},
		{
			at = GATHERED - 0.03,
			keep = true,
			run = function(s)
				for i, piece in s.bits do -- one small white point is left
					go(piece, 0.05, C(0, 4, 0), if i == #s.bits then V(3, 3, 3) else TINY, "in", nil, nil, WHITE)
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 1)
				shrink(s.bits, 0.02, 0)
				Strokes.star(s.set, { s.core, s.color, rgb("3A1D08") }, some(s, 28), s.radius * 1.05, 5, 1.4, 0.55, rng:NextNumber(0, 1))
				local disc = take(s.set, "Disc", s.color, C(0, 0.1, 0), V(6, 0.05, 6), { clear = 0.25 })
				go(disc, 0.1, nil, V(s.radius * 1.3, 0.05, s.radius * 1.3), "out")
				go(disc, 0.35, nil, TINY, "in", nil, 0.18)
				Strokes.ring(s.set, s.core, 16, s.radius, 0.4)
				local spikes = Strokes.pick("SunSpikes", T.Rays)
				Strokes.ring(s.set, s.color, 20, s.radius * 1.1, 0.6, 0, spikes, 0.5)
				Vfx.chunks(s.set.floor, s.color, some(s, 20), 1.4, 46, true)
			end,
		},
		{
			at = HIT + 0.1,
			run = function(s)
				Strokes.ring(s.set, rgb("7C6BFF"), 20, s.radius * 1.25, 0.65) -- the one accent, late
				Strokes.star(s.set, { rgb("FF8A3D"), s.core }, some(s, 14), s.radius * 0.6, 3.4, 2, 0.35, 0.2)
			end,
		},
		{
			at = HIT + 0.3,
			run = function(s)
				Strokes.ring(s.set, s.color, 26, s.radius * 1.05, 0.5, 0, T.Ring)
				Vfx.emit("Stars", world(s, V(0, 4, 0)), s.color, 9, some(s, 14))
			end,
		},
	},
}

---------------------------------------------------------------------------
-- playing them
---------------------------------------------------------------------------

local function sound(s: Show, id: string, beat: string)
	Bus.fire("Beat", { what = "Ult", id = id, beat = beat, position = s.set.feet, mine = s.mine })
end

-- a four-pointed glint on the hero
local function glint(feet: Vector3, color: Color3)
	Vfx.emit("Flare", feet + V(0, 6, 0), color:Lerp(WHITE, 0.6), 13, 1)
	Vfx.emit("Glow", feet + V(0, 4, 0), color, 10, 1)
end

local function place(s: Show)
	local feet = Vfx.feetOf(s.player)
	if feet then
		if s.handle.clock < HIT then
			Pieces.follow(s.set, Strokes.floorOf(feet), feet)
		end
		if s.aura then
			Pieces.follow(s.aura, Strokes.floorOf(feet), feet)
		end
	end
end

local function step(ult: Ult, s: Show, dt: number)
	local h = s.handle
	if not ult.stays or s.aura then
		place(s)
	end
	if not s.aura or h.clock <= HIT then
		return
	end
	-- an aura waits while the cards are open and ends with its hero
	local run = State.run
	h.rate = if run and run.paused then 0 else 1
	local character = s.player.Character
	if not run or not character or s.player:GetAttribute("Down") then
		h:cancel()
		return
	end
	local before = math.floor(s.pulse * 4)
	s.pulse += dt
	if math.floor(s.pulse * 4) ~= before then
		burn(s)
	end
end

local function finish(s: Show)
	Pieces.close(s.set)
	if s.aura then
		Pieces.close(s.aura)
	end
	local i = table.find(playing, s)
	if i then
		table.remove(playing, i)
	end
end

-- `late` = seconds since the press on the server
function Ults.play(id: string, player: Player, feet: Vector3, color: Color3, seconds: number, late: number)
	local ult = SHOWS[id]
	if not ult then
		return
	end
	local mine = player == Players.LocalPlayer
	local floor = Strokes.floorOf(feet)
	local s = {
		set = Pieces.open(floor, feet),
		aura = if ult.aura and seconds > 0 then Pieces.open(floor, feet) else nil,
		player = player,
		color = color,
		core = color:Lerp(WHITE, if Vfx.calm() then 0.5 else 0.82),
		dark = color:Lerp(BLACK, 0.72),
		radius = Weapons.ULT_RADIUS[id],
		seconds = seconds,
		quality = Vfx.quality(mine),
		mine = mine,
		calm = Vfx.calm(),
		pulse = 0,
		bits = {},
	} :: Show
	table.insert(playing, s)

	local beats: { Timeline.Beat } = {}
	local function add(at: number, run: (Show) -> (), kept: boolean?)
		table.insert(beats, {
			at = at,
			keep = kept,
			run = function(handle)
				s.handle = handle
				run(s)
			end,
		})
	end
	add(0, function()
		if not (mine and os.clock() - toldAt < 1.5) then -- your own came with the press
			glint(feet, color)
			sound(s, id, "tell")
		end
	end, true)
	add(0.04, function()
		if s.handle.clock < 0.22 then -- later it would sound into the silence
			sound(s, id, "gather")
		end
	end, true)
	add(GATHERED, function()
		sound(s, id, "hold")
	end)
	add(HIT, function()
		sound(s, id, "hit")
	end, true)
	for _, beat in ult.beats do
		add(beat.at, beat.run, beat.keep)
	end
	local length = ult.length
	if s.aura then
		length = math.max(length, HIT + seconds)
		add(HIT + seconds - 0.35, function()
			table.clear(s.bits)
			local aura = s.aura
			if aura then
				for i, piece in aura.list do
					go(piece, 0.25, nil, TINY, "in", nil, 0.08 * (i % 3) / 3)
				end
			end
		end)
	end
	Vfx.big(ult.length)
	local handle = Timeline.play(beats, {
		length = length,
		from = math.clamp(late, 0, HIT),
		step = function(current, dt)
			s.handle = current
			step(ult, s, dt)
		end,
	})
	s.handle = handle
	handle:add(function()
		finish(s)
	end)
end

local function onUlt(data: any)
	local player = data.player
	local hero = Weapons.heroById[data.hero]
	local feet = data.position or Vfx.feetOf(player)
	if not player or not hero or not feet then
		return
	end
	local late = if data.at then math.max(workspace:GetServerTimeNow() - data.at, 0) else 0
	if late < 1.5 then -- older ones happened while this client was still loading
		Ults.play(hero.ult, player, feet, hero.color, data.seconds or 0, late)
	end
end

-- the answer of the server takes a moment: the glint comes with the press
local function onPress()
	local run = State.run
	if not run or run.ult < 1 or run.paused or run.down or os.clock() - toldAt < 0.6 then
		return
	end
	local feet = Vfx.feetOf()
	local hero = Weapons.heroById[State.profile and State.profile.hero or ""]
	if feet and hero then
		toldAt = os.clock()
		glint(feet, hero.color)
		Bus.fire("Beat", { what = "Ult", id = hero.ult, beat = "tell", position = feet, mine = true })
	end
end

local function stopAll()
	for i = #playing, 1, -1 do
		playing[i].handle:cancel()
	end
end

function Ults.init()
	Bus.on("Ult", onUlt)
	Bus.on("UltPressed", onPress)
	Bus.on("RunStart", stopAll)
	Bus.on("RunClosed", stopAll)
	Bus.on("ResultsClosed", stopAll)
	Bus.on("Flight", stopAll)
	Bus.on("RunEnd", function()
		for i = #playing, 1, -1 do
			if playing[i].aura then
				playing[i].handle:cancel()
			end
		end
	end)
end

return Ults
