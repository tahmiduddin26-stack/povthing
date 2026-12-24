--!strict
-- The ten ultimates. Each is a list of beats (VFX.md): tell, gather, hold, hit, echo, settle.
-- The hit is Weapons.ULT_IMPACT seconds after the press, the moment the server hurts the monsters.
-- Until then everything travels with the hero, afterwards it stays where it hit. Auras go on for as long as the boost.
-- Seen from about 70 studs above: big flat shapes count, tall thin ones do not.
-- Each has its own shape (a mesh of client/FxKit), its own mark on the floor, its own camera movement and its own later sounds ("echo").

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
local spring, sized = Strokes.spring, Pieces.sized

type Show = {
	id: string,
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
	named: { [number]: Pieces.Piece? }, -- the same for single ones, each in its place even if the pool was empty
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
local function strike(s: Show, power: number, shake: number)
	local floor = s.set.floor
	Strokes.core(s.set, s.core, 8 + 12 * power, 2)
	Vfx.emit("Glow", floor + V(0, 3, 0), s.color, 20 + 30 * power, 1)
	if s.mine then
		Vfx.flash(s.color:Lerp(WHITE, 0.7), 0.25 + 0.3 * power, 0.16)
	end
	Vfx.shakeFrom(floor, shake, 0.3 + 0.3 * shake)
end

-- a movement of the camera, for the one who pressed only. right and up in studs, roll in degrees
local function jolt(s: Show, right: number, up: number, roll: number, time: number)
	if s.mine then
		Vfx.kick(V(right, up, 0), roll, time)
	end
end

local function zoom(s: Show, amount: number, time: number, hold: number?)
	if s.mine then
		Vfx.punch(amount, time, hold)
	end
end

local function sound(s: Show, beat: string, k: number?)
	Bus.fire("Beat", { what = "Ult", id = s.id, beat = beat, position = s.set.feet, mine = s.mine, k = k })
end

-- something that is no piece, `wait` seconds from now. It never happens if the effect is called off before
local function later(s: Show, wait: number, run: () -> ())
	s.handle:add(task.delay(math.max(wait, 0), run))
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
-- ROOKIE, bubble blast: a soap bubble grows around the hero until it bursts into a crown of water with jets around it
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
				local skin = take(s.set, "Blob", s.color, C(0, 3, 0), V(3, 3, 3), { clear = 0.6, high = true })
				go(skin, time, nil, V(27, 22, 27), "both")
				-- the soap winds up around it
				local band = take(s.set, "Ribbon", s.color:Lerp(WHITE, 0.35), C(0, 0, 0), TINY, { high = true, spin = -9 })
				go(band, time, nil, sized("Ribbon", 31, 17), "both")
				-- the window that every cartoon bubble mirrors
				local shine = take(s.set, "Blob", WHITE, C(-1, 4, -1), TINY, { clear = 0.05, high = true })
				go(shine, time, C(-6.5, 11.5, -4) * A(0, 0.9, 0.3), V(6.5, 1, 2.6), "both")
				s.named = { skin, band, shine }
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.4, 0.3)
				zoom(s, -0.05, 0.4, 0.06) -- the picture breathes out
				local skin, band, shine = s.named[1], s.named[2], s.named[3]
				local wide = s.radius * 2
				go(skin, 0.09, nil, V(wide, 14, wide), "out", 0.8)
				go(skin, 0.07, nil, nil, "line", 1, 0.09)
				go(band, 0.12, nil, TINY, "in")
				go(shine, 0.04, nil, TINY, "line")
				-- the crown: up and out, then it falls flat
				for i = 1, if s.quality > 1 then 2 else 1 do
					local size, wait = wide * (if i == 1 then 0.9 else 0.52), 0.07 * (i - 1)
					local tone = if i == 1 then s.color else s.color:Lerp(WHITE, 0.45)
					local crown = take(s.set, "Crown", tone, A(0, i, 0), TINY)
					go(crown, 0.001, nil, sized("Crown", size * 0.35, 5), "line", nil, wait)
					go(crown, 0.15, nil, sized("Crown", size, 17), "out", nil, wait + 0.002)
					go(crown, 0.22, nil, sized("Crown", size * 1.12, 0.6), "in", 0.2, wait + 0.18)
					go(crown, 0.03, nil, TINY, "line", nil, wait + 0.41)
				end
				Strokes.sheet(s.set, s.color:Lerp(BLACK, 0.12), T.FxGoo, wide * 1.1, 1, 0.2)
				Strokes.splash(s.set, s.color, some(s, 14), 9, s.radius, 4, 3, 0.8)
				Vfx.emit("FxImpact", world(s, V(0, 5, 0)), s.core, 34, 1)
				Vfx.emit("Hearts", world(s, V(0, 5, 0)), WHITE, 6, some(s, 12))
			end,
		},
		{
			at = HIT + 0.12,
			run = function(s)
				local jets = some(s, 7)
				for i = 1, jets do
					local seat = polar(i / jets * math.pi * 2, s.radius * 0.74)
					spring(
						s.set,
						"Pillar",
						s.color,
						seat,
						sized("Pillar", 5.5, 10),
						{ grow = 0.12, stay = 0.1, gone = 0.22, wait = 0.05 * (i % 2), ease = "back" }
					)
				end
				-- small bubbles swell up and pop one after the other, faster and faster
				local count = some(s, 9)
				for i = 1, count do
					local at = 0.5 * (1 - (1 - i / count) ^ 1.6)
					local big = rng:NextNumber(5, 9)
					local spot = around(s.radius - 5, 10) + V(0, 2.5, 0)
					local ball = take(s.set, "Blob", s.color:Lerp(WHITE, 0.45), C(spot), TINY, { clear = 0.4 })
					go(ball, 0.16, nil, V(big, big, big), "back", nil, at)
					go(ball, 0.07, nil, V(big, big, big) * 1.5, "out", 1, at + 0.2)
					if i % 2 == 1 then
						later(s, at + 0.2, function()
							sound(s, "echo", i)
						end)
					end
				end
			end,
		},
	},
}

---------------------------------------------------------------------------
-- SIR SLAMMER, king quake: his crown slams down, and rocks burst out of the floor in three rings, each bigger than the last
---------------------------------------------------------------------------

type Ring = { at: number, count: number, wide: number, tall: number }
local ROCKS: { Ring } = {
	{ at = 0.36, count = 7, wide = 8, tall = 7 },
	{ at = 0.66, count = 10, wide = 10, tall = 10 },
	{ at = 0.95, count = 14, wide = 12, tall = 14 },
}

local function rocks(s: Show, k: number)
	local ring = ROCKS[k]
	local out, count = s.radius * ring.at, some(s, ring.count)
	for i = 1, count do
		local seat = polar((i + k * 0.4) / count * math.pi * 2, out, -0.4) * A(-0.45, 0, 0) * A(0, rng:NextNumber(-0.7, 0.7), 0)
		local tone = if i % 3 == 0 then s.color else s.color:Lerp(BLACK, 0.45)
		local size = sized("Rock", ring.wide, ring.tall) * rng:NextNumber(0.85, 1.15)
		spring(s.set, "Rock", tone, seat, size, { grow = 0.08, stay = 0.22 + 0.1 * (i % 3) / 3, gone = 0.24, look = { dull = true } })
	end
	Strokes.wall(s.set, if k == 2 then s.color else GOLD, out * 0.5, out * 1.25, 3 + k, 0.36)
	Strokes.dust(s.set, s.color:Lerp(WHITE, 0.5), some(s, 6), out * 0.6, out * 1.15, 4, 0.5)
	jolt(s, 0, -0.9 - 0.7 * k, 0, 0.24 + 0.06 * k)
	Vfx.shakeFrom(s.set.floor, 0.3 + 0.2 * k, 0.3 + 0.07 * k)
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
				local crown = keep(s, take(s.set, "KingCrown", GOLD, C(0, 3, 0), TINY, { high = true, spin = 1.5 }))
				go(crown, time, C(0, 13, 0), sized("KingCrown", 19, 11), "back")
				for i = 1, 4 do -- jewels turn with it
					local jewel = keep(s, take(s.set, "Blob", s.color, C(0, 5, 0), TINY, { high = true, orbit = 1.5 }))
					go(jewel, time, polar(i / 4 * math.pi * 2, 8.4, 14.6), V(2.4, 2.4, 2.4), "back")
				end
			end,
		},
		{
			at = HIT - 0.05,
			keep = true,
			run = function(s)
				for _, piece in s.bits do -- down it comes
					go(piece, 0.05, piece.cf - V(0, 12.6, 0), nil, "in")
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.5, 0.4)
				for i, piece in s.bits do
					if i == 1 then -- the crown is driven flat into the floor
						go(piece, 0.07, C(0, 0, 0), sized("KingCrown", 25, 5), "out")
						go(piece, 0.3, nil, V(27, 0.05, 27), "in", 0.4, 0.3)
						go(piece, 0.03, nil, TINY, "line", nil, 0.6)
					else
						go(piece, 0.03, nil, TINY, "line")
					end
				end
				table.clear(s.bits)
				Strokes.broken(s.set, s.dark, GOLD, s.radius * 2, 0.12, 0.85)
				Vfx.chunks(world(s, V(0, 0, 0)), s.color, some(s, 10), 1.1, 30, true)
				rocks(s, 1)
			end,
		},
		{
			at = HIT + 0.2,
			run = function(s)
				rocks(s, 2)
				sound(s, "echo", 1)
			end,
		},
		{
			at = HIT + 0.42,
			run = function(s)
				rocks(s, 3)
				sound(s, "echo", 2)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- PROF. VOLT, lightning storm: a thundercloud winds itself up above him and empties itself in forked bolts
---------------------------------------------------------------------------

local function fork(s: Show, spot: Vector3, tall: number, wait: number)
	local seat = C(spot) * A(0, rng:NextNumber(-0.7, 0.7), 0)
	local size = sized("Fork", tall * 0.52, tall)
	local bolt = take(s.set, "Fork", s.core, seat, TINY)
	go(bolt, 0.02, nil, size, "line", nil, wait)
	go(bolt, 0.05, nil, nil, "line", nil, wait + 0.05, s.color)
	go(bolt, 0.1, nil, V(size.X * 0.12, tall, 0.2), "in", nil, wait + 0.1)
	go(bolt, 0.01, nil, TINY, "line", nil, wait + 0.21)
	later(s, wait, function()
		Vfx.emit("FxArc", world(s, spot + V(0, 1.5, 0)), s.color, tall * 0.62, 1)
		Vfx.emit("Glow", world(s, spot + V(0, 1, 0)), s.core, tall * 0.4, 1)
	end)
end

local function volley(s: Show, count: number, k: number)
	local turn = rng:NextNumber(0, 6)
	for i = 1, count do
		local out = s.radius * (if i % 2 == 0 then rng:NextNumber(0.3, 0.45) else rng:NextNumber(0.55, 0.78))
		fork(s, polar(turn + i / count * math.pi * 2, out).Position, rng:NextNumber(24, 30), 0.03 * (i % 3))
	end
	jolt(s, if k % 2 == 0 then 0.9 else -0.9, -0.5, if k % 2 == 0 then 0.8 else -0.8, 0.16)
	if k > 0 then
		sound(s, "echo", k)
	end
end

local STORM = { rgb("2E2A44"), rgb("4A4568"), rgb("6B658C") }

SHOWS.storm = {
	length = 1.8,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, s.radius * 0.8, 6)
				zoom(s, -0.05, 0.15, left(s, HIT) - 0.05)
				local time, count = left(s, GATHERED), some(s, 14)
				local eye = keep(s, take(s.set, "Funnel", STORM[2], C(0, 10, 0), sized("Funnel", 16, 4), { clear = 0.3, spin = -5, dull = true }))
				go(eye, time, nil, sized("Funnel", 50, 9), "both")
				for i = 1, count do
					local angle = i / count * math.pi * 2
					local size = V(rng:NextNumber(15, 19), 6, rng:NextNumber(11, 14)) * (if s.quality == 3 then 1 else 1.3)
					local cloud = keep(s, take(s.set, "Blob", STORM[i % 3 + 1], polar(angle - 0.9, 52, 13), size * 0.3, { dull = true, clear = 0.3 }))
					go(cloud, time, polar(angle, 28 + 4 * (i % 3), 15 + i % 3), size, "both")
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.55, 0.55)
				for i, cloud in s.bits do -- lit from inside, for a moment. The eye opens, so the floor can be seen
					go(cloud, 0.03, nil, nil, "line", if i == 1 then 0.75 else nil, nil, if i % 2 == 0 then s.color else STORM[3])
					go(cloud, 0.18, nil, nil, "line", if i == 1 then 0.9 else 0.5, 0.05, STORM[i % 2 + 1])
				end
				Strokes.broken(s.set, s.dark, s.color, s.radius * 1.75, 0.05, 0.3)
				if not s.calm then -- it flickers
					Strokes.sheet(s.set, s.color, T.FxArc, s.radius * 1.7, 0.55, 0.45)
				end
				fork(s, V(0, 0, 0), 36, 0)
				volley(s, some(s, 5), 0)
			end,
		},
		{
			at = HIT + 0.17,
			run = function(s)
				volley(s, some(s, 4), 1)
			end,
		},
		{
			at = HIT + 0.36,
			run = function(s)
				volley(s, some(s, 6), 2)
				if not s.calm then
					Strokes.sheet(s.set, rgb("8C7BFF"), T.FxArc, s.radius * 1.9, 0.6, 0.5)
				end
				Strokes.wall(s.set, rgb("8C7BFF"), 14, s.radius, 3, 0.45)
				Vfx.shakeFrom(s.set.floor, 0.45, 0.3)
			end,
		},
		{
			at = HIT + 0.55,
			run = function(s)
				shrink(s.bits, 0.35, 0.35)
				Vfx.emit("Spark", world(s, V(0, 3, 0)), s.color, 6, some(s, 12))
			end,
		},
	},
}

---------------------------------------------------------------------------
-- CHEF CHOMP, dinner bell: the bell swings over a round table that is laid in one go. The camera sways with it
---------------------------------------------------------------------------

local BELL_TOP, BELL_TALL = 23, 17

local function swing(s: Show, tilt: number, scale: number, time: number, ease: Pieces.Ease, wait: number?)
	local tall = BELL_TALL * scale
	local hung = C(0, BELL_TOP, 0) * A(0, 0, tilt)
	go(s.named[1], time, hung * C(0, -tall, 0), sized("Bell", 16 * scale, tall), ease, nil, wait)
	go(s.named[2], time, C(0, BELL_TOP, 0) * A(0, 0, tilt * 1.35) * C(0, -tall, 0), V(4.4, 4.4, 4.4) * scale, ease, nil, wait)
end

-- one stroke of the bell: a wave you can see
local function ding(s: Show, color: Color3, k: number)
	Strokes.wall(s.set, color, 8, s.radius * (0.95 + 0.08 * k), 4, 0.42)
	Strokes.ring(s.set, WHITE, 6, s.radius * 0.9, 0.4, 0.05, T.Ring, 0.5)
	Vfx.emit("FxImpact", world(s, V(if k % 2 == 0 then 7 else -7, 8, 0)), s.core, 13, 1)
	Vfx.emit("Hearts", world(s, V(0, 5, 0)), WHITE, 8, some(s, 12))
	jolt(s, if k % 2 == 0 then 1.7 else -1.5, 0, (if k % 2 == 0 then 2.4 else -2) * (1 - 0.2 * k), 0.36)
end

SHOWS.feast = {
	length = 2,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 24, 8)
				local bell = take(s.set, "Bell", rgb("FFC52E"), C(0, BELL_TOP, 0), TINY, { high = true, dull = true })
				local clapper = take(s.set, "Blob", rgb("7A3C10"), C(0, BELL_TOP, 0), TINY, { high = true, dull = true })
				s.named = { bell, clapper }
				swing(s, 0.75, 1, left(s, GATHERED), "both")
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.35, 0.2)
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
					local seat = polar(angle, 19.5, 0.3)
					local plate = take(s.set, "Disc", WHITE, seat, TINY, { dull = true })
					go(plate, 0.14, nil, V(9.5, 0.3, 9.5), "back", nil, late)
					go(plate, 0.18, nil, TINY, "in", nil, gone)
					local rim = take(s.set, "Disc", rgb("6FD6C0"), seat + V(0, 0.1, 0), TINY, { dull = true })
					go(rim, 0.14, nil, V(6.8, 0.3, 6.8), "back", nil, late + 0.02)
					go(rim, 0.18, nil, TINY, "in", nil, gone)
					local food = take(s.set, "Blob", Vfx.PARTY[i % #Vfx.PARTY + 1], seat + V(0, 1.1, 0), TINY, { dull = true })
					go(food, 0.16, nil, V(4.4, 3.2, 3.6), "back", nil, late + 0.05)
					go(food, 0.12, nil, TINY, "in", nil, gone - 0.1)
					if i % 2 == 1 then
						later(s, late + 0.1, function() -- it is hot
							Vfx.emit("FxPuff", world(s, seat.Position + V(0, 4, 0)), WHITE, 6, 1)
						end)
					end
				end
				ding(s, GOLD, 0)
			end,
		},
		{
			at = HIT + 0.22,
			run = function(s)
				swing(s, 0.55, 1.05, 0.18, "both")
				ding(s, rgb("8CFF9E"), 1)
				sound(s, "echo", 1)
			end,
		},
		{
			at = HIT + 0.46,
			run = function(s)
				swing(s, -0.35, 1, 0.2, "both")
				ding(s, GOLD, 2)
				sound(s, "echo", 2)
			end,
		},
		{
			at = HIT + 0.95,
			run = function(s)
				swing(s, 0, 0.02, 0.28, "in")
			end,
		},
	},
}

---------------------------------------------------------------------------
-- FROSTINE, deep freeze: splinters close around her, ice shoots out of the floor in three rings, everything stands still, then it shatters
---------------------------------------------------------------------------

type Frost = { count: number, out: number, wide: number, tall: number, lean: number }
local ICE: { Frost } = {
	{ count = 6, out = 12, wide = 9, tall = 13, lean = 0.45 },
	{ count = 9, out = 0.42, wide = 12, tall = 13, lean = 0.6 },
	{ count = 14, out = 0.7, wide = 14, tall = 12, lean = 0.75 },
}
local STILL = 0.62 -- seconds nothing moves

SHOWS.freeze = {
	length = 1.9,
	beats = {
		{
			at = 0.05,
			keep = true,
			run = function(s)
				gather(s, 34, 10)
				local time, count = left(s, GATHERED), some(s, 12)
				for i = 1, count do
					local angle = i / count * math.pi * 2
					local tone = if i % 2 == 0 then s.color else s.color:Lerp(WHITE, 0.5)
					local shard = keep(s, take(s.set, "Shard", tone, polar(angle, 42, 8) * A(-0.3, 0, i), TINY, { high = true, dull = true }))
					go(shard, time * 0.3, nil, sized("Shard", 9), "out")
					go(shard, time * 0.7, polar(angle, 5.5, 6) * A(-1.25, 0, i), sized("Shard", 12), "in", nil, time * 0.3)
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.5, 0.35)
				zoom(s, 0.07, 0.3, STILL) -- the camera freezes with them
				shrink(s.bits, 0.05, 0)
				for l, ring in ICE do
					if s.quality == 1 and l == 2 then
						continue
					end
					local count = some(s, ring.count)
					for i = 1, count do
						local angle = (i + l * 0.5) / count * math.pi * 2
						local out = (if ring.out < 1 then ring.out * s.radius else ring.out) * rng:NextNumber(0.94, 1.06)
						local seat = polar(angle, out, -0.5) * A(-ring.lean, 0, 0) * A(0, i, 0)
						local tone = if i % 3 == 0 then s.color:Lerp(WHITE, 0.55) else s.color
						spring(s.set, "Ice", tone, seat, sized("Ice", ring.wide, ring.tall) * rng:NextNumber(0.85, 1.15), {
							wait = 0.045 * (l - 1),
							grow = 0.08,
							stay = STILL - 0.045 * l - 0.08 + 0.05 * (3 - l),
							gone = 0.1,
							look = { dull = true },
						})
					end
				end
				local ground = take(s.set, "Disc", s.color, C(0, 0.02, 0), V(6, 0.05, 6), { clear = 0.5, dull = true })
				go(ground, 0.14, nil, V(s.radius * 1.9, 0.05, s.radius * 1.9), "out")
				go(ground, 0.5, nil, nil, "line", 1, STILL + 0.1)
				Strokes.sheet(s.set, WHITE, T.FxFrost, s.radius * 1.95, 1.15, 0.3)
				Strokes.ring(s.set, WHITE, 10, s.radius * 0.9, 0.7, 0, Strokes.pick("FrostStar", T.Rays))
				Vfx.emit("Spark", world(s, V(0, 2, 0)), WHITE, 9, some(s, 14))
			end,
		},
		{
			at = HIT + STILL, -- it lets go
			run = function(s)
				sound(s, "echo", 1)
				jolt(s, 0, 0.8, 0, 0.2)
				Vfx.shakeFrom(s.set.floor, 0.4, 0.3)
				local count = some(s, 22)
				for i = 1, count do
					local angle, out = i * 2.4, s.radius * rng:NextNumber(0.2, 0.7)
					local turn = A(rng:NextNumber(0, 6), 0, rng:NextNumber(0, 6))
					local shard = take(s.set, "Shard", if i % 2 == 0 then WHITE else s.color, polar(angle, out, 4) * turn, sized("Shard", 5), { dull = true })
					go(shard, 0.2, polar(angle, out + 5, 11) * turn * A(1, 0, 1), nil, "out")
					go(shard, 0.25, polar(angle, out + 8, 0) * turn * A(2, 0, 2), sized("Shard", 1), "in", nil, 0.2)
					go(shard, 0.03, nil, TINY, "line", nil, 0.45)
				end
				Strokes.ring(s.set, s.color, 20, s.radius, 0.5)
				for i = 1, some(s, 4) do
					Vfx.emit("FxFrost", world(s, polar(i * 1.6, s.radius * 0.45, 3).Position), s.core, 18, 1)
				end
			end,
		},
	},
}

---------------------------------------------------------------------------
-- KABOOM, boom shower: shadows on the floor first, then the burning rocks that made them, one enormous
---------------------------------------------------------------------------

local FALL = V(16, 60, -14)
local TAIL = CFrame.lookAt(Vector3.zero, FALL) * A(-math.pi / 2, 0, 0) -- a meteor's flames point back up along its way
local HOT = rgb("FF8A2A")
local SCORCH = rgb("6B4A38")

-- a shadow that grows for `time` seconds, a meteor that falls into it, a boom
local function meteor(s: Show, spot: Vector3, size: number, time: number, k: number?)
	local rim = take(s.set, "Flat", rgb("FF9A2E"), C(spot + V(0, 0.16, 0)), TINY, { texture = T.Ring })
	go(rim, time * 0.8, nil, V(size * 2.2, 0.05, size * 2.2), "both")
	go(rim, 0.12, nil, TINY, "in", nil, time)
	local shade = take(s.set, "Disc", SCORCH, C(spot + V(0, 0.1, 0)), TINY, { dull = true, clear = 0.5 })
	go(shade, time * 0.8, nil, V(size * 1.5, 0.05, size * 1.5), "both")
	-- what stays is a light brown smudge. Anything dark and wide reads as a hole
	go(shade, 0.1, nil, V(size, 0.05, size), "out", 0.65, time)
	go(shade, 0.35, nil, nil, "line", 1, time + 0.3)
	local fall = math.min(0.28, time)
	local full = sized("Meteor", size * 1.25)
	local rock = take(s.set, "Meteor", HOT, TAIL + spot + FALL, TINY)
	go(rock, 0.01, nil, full, "line", nil, time - fall)
	go(rock, fall - 0.01, TAIL + spot + V(0, size * 0.35, 0), full, "in", nil, time - fall + 0.01)
	go(rock, 0.01, nil, TINY, "line", nil, time)
	Strokes.broken(s.set, s.dark, if size > 6 then HOT else nil, size * 3, 0.06, 0.45, time, C(spot + V(0, 0.2, 0)))
	Strokes.wall(s.set, rgb("FFC05A"), size * 0.5, size * 2.1, size * 0.4, 0.3, time, spot)
	later(s, time, function()
		local at = world(s, spot)
		Vfx.emit("FxBoom", at + V(0, size * 0.5, 0), HOT, size * 3.6, 1)
		Vfx.emit("Glow", at + V(0, 2, 0), GOLD, size * 3, 1)
		Vfx.chunks(at, s.color, some(s, 5), 0.8, 24, true)
		Vfx.shakeFrom(at, 0.18 + size * 0.03, 0.25)
		jolt(s, rng:NextNumber(-0.5, 0.5), -0.09 * size, 0, 0.18)
		if k then
			sound(s, "echo", k)
		end
	end)
	later(s, time + 0.3, function() -- what is left burns
		Vfx.emit("FxFire", world(s, spot + V(0, size * 0.5, 0)), HOT, size * 1.2, 1)
	end)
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
				local turn = rng:NextNumber(0, 6)
				meteor(s, polar(turn, 15).Position, 13, left(s, HIT))
				local first = math.max(some(s, 4), 2)
				for i = 1, first do
					meteor(s, polar(turn + (i + 0.2) / (first + 1) * math.pi * 2, 23).Position, 7, left(s, HIT) + 0.02 * i)
				end
				-- the rest comes in ever faster
				local after = some(s, 8)
				for i = 1, after do
					local spot = polar(turn + i * 2.4, s.radius * rng:NextNumber(0.6, 0.9)).Position
					meteor(s, spot, rng:NextNumber(4.6, 6), left(s, HIT + 0.12 + 0.6 * (1 - (1 - i / after) ^ 1.7)), i)
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.55, 0.75)
				zoom(s, 0.05, 0.5)
				Strokes.ring(s.set, s.color, 14, s.radius, 0.45)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- SHADE, shadow rush: a black pool with a burning rim, and hooded copies that break out of it and cut
---------------------------------------------------------------------------

-- a copy that runs from one place to the other and is gone after `gone` seconds
local function ghost(s: Show, from: CFrame, to: CFrame, time: number, ease: Pieces.Ease, gone: number, wide: number)
	local copy = take(s.set, "Ghost", s.color:Lerp(BLACK, 0.3), from, sized("Ghost", wide * 0.5), { dull = true })
	go(copy, time, to, sized("Ghost", wide), ease)
	go(copy, 0.12, nil, V(0.05, wide * 1.2, 0.05), "in", nil, gone)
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
				local rim = take(s.set, "Disc", s.color, C(0, 0.1, 0), TINY)
				go(rim, time, nil, V(15, 0.05, 15), "both")
				local pool = take(s.set, "Disc", BLACK, C(0, 0.2, 0), TINY, { dull = true })
				go(pool, time, nil, V(13.4, 0.05, 13.4), "both")
				local band = take(s.set, "Ribbon", s.color, C(0, 0, 0), sized("Ribbon", 40, 3), { high = true, spin = 10 })
				go(band, time, nil, sized("Ribbon", 13, 12), "in")
				s.named = { rim, pool, band }
				local count = some(s, 6)
				for i = 1, count do -- they step into him
					local angle = i / count * math.pi * 2
					ghost(s, polar(angle, 23) * A(0, math.pi, 0), polar(angle, 2) * A(0, math.pi, 0), time, "in", time, 8)
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.3, 0.2)
				if s.mine then -- for a blink the world has no colour
					Vfx.drain(0.8, 0.28)
				end
				zoom(s, 0.08, 0.3)
				local rim, pool, band = s.named[1], s.named[2], s.named[3]
				local wide = s.radius * 2
				go(rim, 0.09, nil, V(wide + 2.6, 0.05, wide + 2.6), "out")
				go(rim, 0.45, nil, TINY, "in", nil, 0.6)
				go(pool, 0.08, nil, V(wide, 0.05, wide), "out")
				go(pool, 0.4, nil, TINY, "in", nil, 0.62)
				go(band, 0.18, nil, sized("Ribbon", wide, 1), "out")
				go(band, 0.05, nil, TINY, "line", nil, 0.18)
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
					ghost(s, polar(angle, 2, 0.4), polar(angle, 25, 0.4), 0.2, "out", 0.32 + 0.04 * i, 13)
					-- and what it cuts at the end of its run
					local wait = 0.13 + 0.03 * i
					local cut = take(s.set, "Slash", s.color, polar(angle, 21, 3) * A(0, 0.7, 0), TINY)
					go(cut, 0.07, polar(angle, 25, 3), sized("Slash", 20, 1.6), "out", nil, wait)
					go(cut, 0.14, polar(angle, 29, 3) * A(0, -0.4, 0), V(24, 0.1, 3), "in", nil, wait + 0.09)
					go(cut, 0.02, nil, TINY, "line", nil, wait + 0.23)
				end
				if s.aura then
					local ring = take(s.aura, "Disc", s.color, C(0, 0.35, 0), TINY, { high = true })
					go(ring, 0.2, nil, V(9, 0.05, 9), "back", nil, 0.6)
					local hole = take(s.aura, "Disc", BLACK, C(0, 0.42, 0), TINY, { high = true, dull = true })
					go(hole, 0.2, nil, V(7.8, 0.05, 7.8), "back", nil, 0.6)
					local veil = take(s.aura, "Ribbon", s.color, C(0, 0.4, 0), TINY, { high = true, spin = 6 })
					go(veil, 0.25, nil, sized("Ribbon", 9.5, 4), "back", nil, 0.6)
				end
			end,
		},
		{
			at = HIT + 0.17,
			run = function(s)
				sound(s, "echo", 1)
				Strokes.ring(s.set, s.color, 12, s.radius * 1.35, 0.4)
				Vfx.emit("FxPuff", world(s, V(0, 3, 0)), s.color:Lerp(BLACK, 0.4), 22, 1)
				Vfx.afterimage(s.player, s.color)
			end,
		},
	},
}

---------------------------------------------------------------------------
-- DJ DISCO, dance fever: the floor becomes a disco floor under a mirror ball, and everything jumps on the beat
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

-- the pattern jumps on the beat, softly and at most three times a second. LESS FLASHING keeps the colours still
local function nextBeat(beat: number): (Show) -> ()
	return function(s)
		local color = Vfx.PARTY[beat % #Vfx.PARTY + 1]
		sound(s, "echo", beat)
		jolt(s, 0, -0.7, if beat % 2 == 0 then 1.1 else -1.1, 0.26)
		Strokes.wall(s.set, color, 7, s.radius * 0.62, 3.2, 0.34)
		Vfx.emit("Stars", world(s, around(24) + V(0, 4, 0)), color, 6, some(s, 6))
		if not s.calm then
			eachTile(s, function(i, x, z)
				go(s.bits[i], 0.1, nil, nil, "both", nil, nil, tileColor(x, z, beat))
			end)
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
				local ball = take(s.set, "Disco", rgb("DDE6FF"), C(0, 60, 0), sized("Disco", 14), { high = true, spin = 2.4, dull = true })
				go(ball, time, C(0, 19, 0), nil, "out")
				go(ball, 0.05, nil, sized("Disco", 17), "out", nil, left(s, HIT))
				go(ball, 0.15, nil, sized("Disco", 14), "both", nil, left(s, HIT) + 0.05)
				go(ball, 0.25, C(0, 60, 0), nil, "in", nil, left(s, HIT) + 1.35)
				go(ball, 0.02, nil, TINY, "line", nil, left(s, HIT) + 1.6)
				if s.mine then
					Vfx.dim(1, left(s, HIT))
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.35, 0.25)
				eachTile(s, function(i, x, z)
					go(s.bits[i], 0.05, nil, nil, "line", nil, nil, tileColor(x, z, 0))
				end)
				Strokes.wall(s.set, s.color, 16, s.radius, 4, 0.5)
				for i = 1, 2 do -- the light of the mirror ball turns over the floor
					local rays = take(s.set, "Flat", if i == 1 then WHITE else GOLD, C(0, 0.35 + i * 0.05, 0), V(10, 0.05, 10), {
						texture = T.Rays,
						clear = 0.35,
						spin = if i == 1 then 1.4 else -1,
					})
					go(rays, 0.1, nil, V(84, 0.05, 84), "out")
					go(rays, 0.5, nil, nil, "line", 1, 1.1)
				end
				local spots = some(s, 7)
				for i = 1, spots do -- round spots of light wander about
					local spot = take(s.set, "Disc", Vfx.PARTY[i % #Vfx.PARTY + 1], polar(i / spots * math.pi * 2, 17 + 14 * (i % 2), 0.3), TINY, {
						clear = 0.35,
						orbit = if i % 2 == 0 then 0.9 else -1.1,
					})
					go(spot, 0.1, nil, V(9, 0.05, 9), "back")
					go(spot, 0.3, nil, TINY, "in", nil, 1.15)
				end
				Vfx.emit("FxImpact", s.set.feet + V(0, 19, 0), WHITE, 26, 1)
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
-- FANG, rampage: two paws tear the floor open, left and right, then he burns until the boost is over
---------------------------------------------------------------------------

-- three blades sweep over the floor, and the gashes they leave
local function claws(s: Show, turn: number, way: number, reach: number, stay: number)
	for i = -1, 1 do
		local at = A(0, turn, 0) * C(0, 3 + i * 0.5, i * 9 + 6)
		local blade = take(s.set, "Slash", if i == 0 then s.core else s.color, at * A(0, way * 1.1, 0), TINY)
		local wait = 0.025 * (i + 1)
		go(blade, 0.02, nil, sized("Slash", reach * 0.7, 2.4), "line", nil, wait)
		go(blade, 0.11, at * A(0, way * -0.6, 0), sized("Slash", reach, 2.4), "out", nil, wait + 0.02)
		go(blade, 0.13, at * A(0, way * -0.8, 0), V(reach, 0.1, 3), "in", nil, wait + 0.14)
		go(blade, 0.02, nil, TINY, "line", nil, wait + 0.27)

		local lane = A(0, turn + math.pi / 2 + way * 0.5, 0) * C(i * 10, 0, math.abs(i) * 4) * A(0, i * -0.12, 0)
		local long = reach * (if i == 0 then 1 else 0.82)
		local tones = { { BLACK, 7, 0.2, 1.08 }, { s.color, 4.4, 0.45, 1 }, { s.core, 1.6, 0.7, 0.86 } } :: { any }
		for t, tone in tones do
			local late = 0.05 + wait
			local mark = take(s.set, "Blob", tone[1], lane * C(0, tone[3], long / 2), TINY, { dull = t == 1 })
			go(mark, 0.08, lane * C(0, tone[3], 0), V(tone[2], 0.5, long * tone[4]), "out", nil, late)
			-- the light goes first, the black scratch last
			go(mark, 0.25, nil, V(0.05, 0.4, long * tone[4]), "in", nil, late + stay + 0.16 * (3 - t))
		end
	end
	Vfx.emit("FxImpact", world(s, V(0, 4, 0)), s.core, 24, 1)
	jolt(s, way * 1.8, -0.5, way * -2.8, 0.3)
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
				local time, count = left(s, GATHERED), some(s, 16)
				for i = 1, count do -- a mane of spikes closes in
					local angle = i / count * math.pi * 2
					local tone = if i % 2 == 0 then s.dark else s.color
					local spike = keep(s, take(s.set, "Shard", tone, polar(angle, 26, 3), sized("Shard", 4), { high = true, dull = true }))
					go(spike, time, polar(angle, 8, 2) * A(0.5, 0, 0), sized("Shard", 11), "both")
				end
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(s)
				strike(s, 0.45, 0.5)
				for i, spike in s.bits do
					go(spike, 0.1, spike.cf * C(0, 0, -11), sized("Shard", 16), "out")
					go(spike, 0.18, nil, V(0.05, 0.4, 8), "in", nil, 0.12 + 0.02 * (i % 5))
				end
				table.clear(s.bits)
				claws(s, 0.4, 1, 48, 0.22)
				Vfx.chunks(s.set.floor, s.color, some(s, 12), 1.1, 32, true)
				if s.aura then
					local rim = take(s.aura, "Disc", s.color, C(0, 0.3, 0), TINY, { high = true })
					go(rim, 0.2, nil, V(15, 0.05, 15), "back", nil, 0.3)
					local floor = take(s.aura, "Disc", rgb("2A1040"), C(0, 0.38, 0), TINY, { high = true, dull = true })
					go(floor, 0.2, nil, V(13.6, 0.05, 13.6), "back", nil, 0.3)
					local count = some(s, 12)
					for i = 1, count do
						local tone = if i % 3 == 0 then s.core elseif i % 3 == 1 then s.color else rgb("FF5CA8")
						keep(s, take(s.aura, "Shard", tone, polar(i / count * math.pi * 2, 6.6, 1), TINY, { high = true, orbit = 2.2, dull = true }))
					end
				end
			end,
		},
		{
			at = HIT + 0.32, -- the other paw
			run = function(s)
				claws(s, -0.5, -1, 44, 0.3)
				sound(s, "echo", 1)
				Strokes.wall(s.set, s.color, 10, 32, 3.5, 0.4)
				Vfx.shakeFrom(s.set.floor, 0.6, 0.3)
			end,
		},
	},
}

-- the mane licks outwards in turn, small flames between it. Called a few times a second while the rage lasts
local function burn(s: Show)
	for i, spike in s.bits do
		local angle = i / #s.bits * math.pi * 2
		local tall = (if (i + math.floor(s.pulse * 4)) % 2 == 0 then 1 else 0.55) * rng:NextNumber(0.85, 1.1)
		go(spike, 0.24, polar(angle, 6.4 + tall, 1.4) * A(0.5, 0, 0), V(2, 1.8, 6.5 * tall), "both")
	end
	local aura = s.aura
	if aura and #s.bits > 0 then
		Vfx.emit("FxFire", aura.feet + polar(rng:NextNumber(0, 6), 6.5, 2.5).Position, if s.pulse % 0.5 < 0.25 then s.color else rgb("FF5CA8"), 6, 1)
	end
end

---------------------------------------------------------------------------
-- NOVA, supernova: a whirlpool of light drains into a black hole, shrinks to a point and turns white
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
				zoom(s, -0.1, 0.05, time) -- it pulls at the whole picture
				local pit = keep(s, take(s.set, "Funnel", s.color, C(0, 0.6, 0), sized("Funnel", 74, 5), { spin = 9, clear = 0.05 }))
				go(pit, time, nil, sized("Funnel", 24, 12), "in")
				local hole = keep(s, take(s.set, "Blob", BLACK, C(0, 5, 0), TINY, { dull = true }))
				go(hole, time * 0.8, nil, V(15, 10, 15), "both")
				Strokes.sheet(s.set, rgb("FF8A3D"), T.FxSwirl, 84, time + 0.1, 0.4)
				local count = some(s, 24)
				for i = 1, count do
					local far, late = rng:NextNumber(26, 46), time * 0.4 * (i % 5) / 5
					local tone = if i % 3 == 0 then rgb("7C6BFF") elseif i % 3 == 1 then s.color else s.core
					local bit = take(s.set, "Shard", tone, polar(i * 2.4, far, 3), sized("Shard", 5), { orbit = 6, dull = true })
					go(bit, time - late, polar(i * 2.4 + 1, 3, 4), sized("Shard", 2), "in", nil, late)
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
				strike(s, 1, 0.95)
				zoom(s, 0.14, 0.7)
				shrink(s.bits, 0.02, 0)
				Strokes.star(s.set, { s.core, s.color, rgb("3A1D08") }, some(s, 24), s.radius * 1.05, 5, 1.4, 0.55, rng:NextNumber(0, 1))
				Strokes.broken(s.set, rgb("3A1D08"), s.color, s.radius * 1.9, 0.09, 0.8)
				local disc = take(s.set, "Disc", s.color, C(0, 0.1, 0), V(6, 0.05, 6), { clear = 0.25 })
				go(disc, 0.1, nil, V(s.radius * 1.3, 0.05, s.radius * 1.3), "out")
				go(disc, 0.35, nil, TINY, "in", nil, 0.18)
				Strokes.wall(s.set, s.color, 16, s.radius, 7, 0.42)
				Strokes.ring(s.set, s.color, 20, s.radius * 1.1, 0.6, 0, Strokes.pick("SunSpikes", T.Rays), 0.5)
				local count = some(s, 18)
				for i = 1, count do -- splinters of the star
					local angle, out = i / count * math.pi * 2 + rng:NextNumber(-0.1, 0.1), s.radius * rng:NextNumber(0.7, 1.05)
					local tone = if i % 3 == 0 then rgb("7C6BFF") else s.color
					local splinter = take(s.set, "Shard", tone, polar(angle, 5, 3), sized("Shard", 4), { dull = true })
					go(splinter, 0.3, polar(angle, out, 5) * A(0, 0, 4), sized("Shard", 10), "out")
					go(splinter, 0.3, polar(angle, out * 1.08, 0.5) * A(0, 0, 7), TINY, "in", nil, 0.3)
				end
			end,
		},
		{
			at = HIT + 0.12,
			run = function(s)
				Strokes.wall(s.set, rgb("7C6BFF"), 18, s.radius * 1.2, 5, 0.6) -- the one accent, late
				Strokes.star(s.set, { rgb("FF8A3D"), s.core }, some(s, 12), s.radius * 0.6, 3.4, 2, 0.35, 0.2)
			end,
		},
		{
			at = HIT + 0.32,
			run = function(s)
				sound(s, "echo", 1)
				Strokes.ring(s.set, s.color, 26, s.radius * 1.05, 0.5, 0, T.Ring)
				Vfx.emit("Stars", world(s, V(0, 4, 0)), s.color, 9, some(s, 14))
			end,
		},
	},
}

---------------------------------------------------------------------------
-- playing them
---------------------------------------------------------------------------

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
	-- one big show at a time: a team mate's that starts into another one is drawn in its simplest form
	local crowded = false
	for _, other in playing do
		crowded = crowded or other.handle.clock < HIT + 0.6
	end
	local s = {
		id = id,
		set = Pieces.open(floor, feet),
		aura = if ult.aura and seconds > 0 then Pieces.open(floor, feet) else nil,
		player = player,
		color = color,
		core = color:Lerp(WHITE, if Vfx.calm() then 0.5 else 0.82),
		dark = color:Lerp(BLACK, 0.72),
		radius = Weapons.ULT_RADIUS[id],
		seconds = seconds,
		quality = if crowded and not mine then 1 else Vfx.quality(mine),
		mine = mine,
		calm = Vfx.calm(),
		pulse = 0,
		bits = {},
		named = {},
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
			sound(s, "tell")
		end
	end, true)
	add(0.04, function()
		if s.handle.clock < 0.22 then -- later it would sound into the silence
			sound(s, "gather")
		end
	end, true)
	add(GATHERED, function()
		sound(s, "hold")
	end)
	add(HIT, function()
		sound(s, "hit")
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
