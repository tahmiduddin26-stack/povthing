--!strict
-- How the ten abilities look. Each grows with its level: bigger, more pieces, longer trails, and at level 5 a showpiece of its own.
-- Game/Arsenal moves the models and decides the hits. For everything it puts into the world it asks for a Look here:
--   begin -> follow every frame -> finish            things that come and go (a rocket, a puddle)
--   hold every frame                                 things that stay with their owner (saws, drones, the totem)
-- Weak devices and team mates get fewer pieces (client/Small), the lowest quality keeps only model, trail and size.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Pieces = require(script.Parent.Pieces)
local Small = require(script.Parent.Small)
local Strokes = require(script.Parent.Strokes)
local Vfx = require(script.Parent.Vfx)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local AbilityFx = {}

local T = GameConfig.Assets
local rgb = Color3.fromHex
local V, C, A = Vector3.new, CFrame.new, CFrame.Angles
local TAU = math.pi * 2
local UP = Vector3.yAxis
local TINY = V(0.05, 0.05, 0.05)
local WHITE = Color3.new(1, 1, 1)
local GOLD = rgb("FFD23F")
local PINK = rgb("FF6FD0")
local CREAM = rgb("FFF0D2")
local STEEL = rgb("AEBBE0")
local VOID = rgb("1A1030")
local CLOUD = { rgb("3A3560"), rgb("554F80"), rgb("6F6A9C") }
local TOP = 5 -- the highest level

local take, go, sized, polar = Pieces.take, Pieces.go, Pieces.sized, Strokes.polar
local emit, some, may = Small.emit, Small.some, Small.may

export type Look = {
	id: string,
	own: boolean,
	quality: number,
	level: number,
	top: boolean,
	evolved: boolean,
	radius: number,
	seconds: number,
	color: Color3,
	part: BasePart?, -- what carries the trail
	index: number, -- which one of several
	at: Vector3,
	born: number,
	tick: number,
	set: Pieces.Set?,
	bits: { Pieces.Piece },
}
export type Start = { own: boolean, level: number, evolved: boolean, at: Vector3, radius: number?, seconds: number?, part: Instance?, index: number? }
type Kind = { open: (l: Look) -> (), step: ((l: Look, clock: number) -> ())?, close: ((l: Look) -> ())? }

local KINDS: { [string]: Kind } = {}
local colors: { [string]: Color3 } = {}
for _, a in Weapons.abilities do
	colors[a.id] = a.color
end

local clock = 0

-- pieces that stay as long as the look, nil at the lowest quality
local function pieces(l: Look): Pieces.Set?
	if l.quality > 1 and not l.set then
		l.set = Pieces.open(l.at + V(0, 0.1, 0), l.at, true)
	end
	return l.set
end

-- a piece that grows to its size and stays
local function stay(l: Look, kind: Pieces.Kind, color: Color3, at: CFrame, size: Vector3, look: Pieces.Look?, wait: number?): Pieces.Piece?
	local set = pieces(l)
	if not set then
		return nil
	end
	local piece = take(set, kind, color, at, TINY, look)
	go(piece, 0.22, nil, size, "back", nil, wait)
	return piece
end

local function every(l: Look, seconds: number): boolean
	if clock < l.tick then
		return false
	end
	l.tick = clock + seconds
	return true
end

local function trail(l: Look, width: number, color: Color3, tail: Color3?, life: number, flat: boolean?)
	if l.part then
		Small.streak(l.part, width, color, tail, life * (if l.quality == 1 then 0.6 else 1), flat)
	end
end

---------------------------------------------------------------------------
-- ORBIT SAWS: glowing cuts behind the blades, longer with every level. Top: they run on a burning ring
---------------------------------------------------------------------------

KINDS.Saw = {
	open = function(l)
		local outer = l.index == 2
		trail(l, 0.7 + 0.3 * l.level, if outer then GOLD else l.color, if outer then PINK else GOLD, 0.08 + 0.035 * l.level)
	end,
	step = function(l)
		if l.level >= 3 and every(l, 0.3) and may("Touch", l.own) then
			emit("Spark", l.at, GOLD, 1.4 + 0.15 * l.level, 2)
		end
	end,
}

KINDS.OrbitSaw = {
	open = function(l)
		if l.top then
			for i = 1, if l.evolved then 2 else 1 do
				local wide = l.radius * (if i == 2 then 1.7 else 1) * 2.75
				local tone = if i == 2 then GOLD else l.color
				stay(l, "Flat", tone, C(0, 0.05 * i, 0), V(wide, 0.05, wide), { texture = T.Ring, spin = if i == 2 then -3 else 4, clear = 0.15 })
			end
		end
	end,
	step = function(l)
		if l.top and every(l, 0.35) and may("Show", l.own) then
			emit("FxFire", l.at + polar(clock * 5, l.radius, 1.6).Position, l.color, 4.5, 1)
		end
	end,
}

---------------------------------------------------------------------------
-- TOY TURRET: lands with a thump on its own mat. Top: it wears a crown
---------------------------------------------------------------------------

KINDS.Turret = {
	open = function(l)
		local wide = 6 + l.level
		stay(l, "Flat", l.color, C(0, 0.05, 0), V(wide, 0.05, wide), { texture = T.Ring, spin = 0.8 })
		if l.level >= 3 then
			stay(l, "Flat", WHITE, C(0, 0.1, 0), V(wide, 0.05, wide) * 0.72, { texture = T.Ring, spin = -1.4, clear = 0.2 }, 0.08)
		end
		if l.evolved then
			stay(l, "Flat", GOLD, C(0, 0.02, 0), V(wide, 0.05, wide) * 1.5, { texture = T.Rays, spin = 0.6, clear = 0.4 }, 0.1)
		end
		if l.top then
			stay(l, "KingCrown", GOLD, C(0, 4.5, 0), sized("KingCrown", 2.7, 1.5), { spin = 1.5 }, 0.3)
		end
		if may("Touch", l.own) then
			emit("FxPuff", l.at + UP, CREAM, 7, 1)
			Vfx.ring(l.at + V(0, 0.1, 0), wide * 0.7, l.color, 0.3)
		end
	end,
	close = function(l)
		emit("Smoke", l.at + UP * 1.5, WHITE, 5, some(5, l.own))
		if l.top and may("Show", l.own) then
			emit("Stars", l.at + UP * 3, GOLD, 4, some(8, l.own))
			Vfx.confetti(l.at, some(10, l.own), 22, true)
		end
	end,
}

---------------------------------------------------------------------------
-- STRIKE ROCKETS: a golden ring closes where it will land (never red). Their booms are in client/GunFx
---------------------------------------------------------------------------

KINDS.Rockets = {
	open = function(l)
		trail(l, 1.4 + 0.25 * l.level, GOLD, CREAM, 0.16 + 0.03 * l.level)
		local set = if l.own then pieces(l) else nil
		if set then
			local aim = take(set, "Flat", GOLD, C(0, 0.06, 0), TINY, { texture = T.Ring, spin = 3 })
			go(aim, 0.12, nil, V(l.radius * 1.7, 0.05, l.radius * 1.7), "out")
			go(aim, math.max(l.seconds - 0.12, 0.05), nil, V(2, 0.05, 2), "in", nil, 0.12)
		end
	end,
}

---------------------------------------------------------------------------
-- SPIKE TRAPS: bigger with every level, on a mat as wide as they hurt, and they jab. Top: a steel flower opens when one is laid
---------------------------------------------------------------------------

KINDS.SpikeTrap = {
	open = function(l)
		if l.level >= 2 and l.own then
			stay(l, "Flat", STEEL, A(0, l.born, 0), V(l.radius, 0.025, l.radius) * 2.1, { texture = T.SunSpikes, clear = 0.45 })
		end
		if may("Touch", l.own) then
			emit("Smoke", l.at + UP * 0.6, CREAM, 3, 3)
		end
		if l.top and may("Show", l.own) then
			local set = Small.set(l.at, 1.1)
			local count = some(9, l.own)
			for i = 1, count do
				local seat = polar(i / count * TAU, l.radius * 0.75, -0.3) * A(-0.6, i, 0)
				local tone = if i % 3 == 0 then GOLD else STEEL
				Strokes.spring(set, "Ice", tone, seat, sized("Ice", 3.4, 5.5), {
					wait = 0.02 * i,
					grow = 0.08,
					stay = 0.35,
					gone = 0.2,
					ease = "back",
					look = { dull = true },
				})
			end
			Strokes.wall(set, WHITE, 2, l.radius * 1.1, 1.6, 0.3)
		end
	end,
}

-- how far the spikes stick out, `t` seconds after they were laid. The jab comes with the hit, twice a second
function AbilityFx.jab(t: number): number
	local k = t % 0.5
	return if k < 0.16 then 0.7 * math.sin(k / 0.16 * math.pi) else 0
end

---------------------------------------------------------------------------
-- BOOMERANG: a whirl of blades around it. Top: two of them, gold in the trail, and stars when it is caught
---------------------------------------------------------------------------

KINDS.Boomerang = {
	open = function(l)
		trail(l, 0.8 + 0.4 * l.level, if l.top then GOLD else l.color, if l.top then l.color else WHITE, 0.12 + 0.04 * l.level)
		local wide = l.radius * 2
		if l.level >= 2 then
			stay(l, "Slash", l.color, C(0, 2, 0), sized("Slash", wide, 0.4), { spin = 20, clear = 0.1 })
		end
		if l.level >= 4 then
			local tone = if l.top then GOLD else l.color:Lerp(WHITE, 0.5)
			stay(l, "Slash", tone, C(0, 2.2, 0) * A(0, math.pi, 0), sized("Slash", wide * 0.9, 0.4), { spin = 20, clear = 0.1 })
		end
		if l.evolved and l.index == 1 then
			Vfx.wave("Shine", l.at + V(0, 0.2, 0), l.color, 3, 14, 0.35)
			Vfx.ring(l.at + V(0, 0.1, 0), 11, GOLD, 0.35)
		end
	end,
	step = function(l)
		if l.top and every(l, 0.14) and may("Touch", l.own) then
			emit("Stars", l.at + UP * 2, GOLD, 1.8, 1)
		end
	end,
	close = function(l)
		if l.level >= 3 and may("Touch", l.own) then
			Vfx.ring(l.at + V(0, 0.2, 0), 4, l.color, 0.22)
			if l.top then
				emit("Stars", l.at + UP * 3, GOLD, 2.6, some(5, l.own))
			end
		end
	end,
}

---------------------------------------------------------------------------
-- GOO GRENADE: drips on its way, a crown of goo where it lands, bubbles in the puddle. Top: a goo fountain in the middle
---------------------------------------------------------------------------

KINDS.GooGrenade = {
	open = function(l)
		trail(l, 1 + 0.2 * l.level, l.color, rgb("1C6B2E"), 0.18 + 0.02 * l.level)
	end,
}

KINDS.GooPuddle = {
	open = function(l)
		Vfx.cover(l.seconds)
		Vfx.puddle(l.at, l.radius, l.color, l.seconds)
		if may("Boom", l.own) and not Vfx.isBig() then
			local set = Small.set(l.at, 0.9)
			local crown = take(set, "Crown", l.color, A(0, l.born, 0), TINY)
			go(crown, 0.12, nil, sized("Crown", l.radius * 1.5, 3 + l.level), "out")
			go(crown, 0.22, nil, sized("Crown", l.radius * 1.9, 0.4), "in", 0.2, 0.18)
			go(crown, 0.03, nil, TINY, "line", nil, 0.42)
			emit("FxGoo", l.at + UP * 2, l.color, l.radius * 1.5, 1)
			Strokes.splash(set, l.color, some(3 + 2 * l.level, l.own), 2, l.radius * 1.15, 1.8, 2, 0.4)
		end
		local set = pieces(l)
		if not set then
			return
		end
		for _ = 1, some(1 + l.level, l.own) do -- the bubbles, they come up again and again
			local ball = take(set, "Blob", l.color:Lerp(WHITE, 0.4), CFrame.identity, TINY, { clear = 0.2 })
			if ball then
				table.insert(l.bits, ball)
			end
		end
		if l.top then
			for i = 1, if l.evolved then some(4, l.own) else 1 do
				local seat = if i == 1 then CFrame.identity else polar(i * TAU / 3, l.radius * 0.6)
				local tall = if i == 1 then 8 else 5
				local pillar = take(set, "Pillar", l.color, seat, TINY, { spin = 0.8 })
				go(pillar, 0.25, nil, sized("Pillar", tall * 0.6, tall), "back", nil, 0.12 * i)
				local beats = math.floor((l.seconds - 1) / 0.6)
				for k = 1, beats do -- it wobbles
					local high = tall * (if k % 2 == 0 then 1 else 0.72)
					go(pillar, 0.55, nil, sized("Pillar", tall * (if k % 2 == 0 then 0.6 else 0.72), high), "both", nil, 0.4 + 0.6 * (k - 1) + 0.12 * i)
				end
				go(pillar, 0.25, nil, TINY, "in", nil, math.max(l.seconds - 0.3, 0.4 + 0.6 * beats + 0.12 * i))
			end
		end
	end,
	step = function(l)
		if #l.bits == 0 or not every(l, 0.9 / #l.bits) or l.born + l.seconds - clock < 0.6 then
			return
		end
		l.index = l.index % #l.bits + 1
		local ball, big = l.bits[l.index], 1 + 0.25 * l.level * math.random()
		local seat = polar(math.random() * TAU, l.radius * math.sqrt(math.random()) * 0.85, 0.3)
		go(ball, 0.001, seat, TINY, "line", 0.2)
		go(ball, 0.45, nil, V(big, big, big) * 1.5, "both", nil, 0.01)
		go(ball, 0.08, nil, V(big, big * 0.4, big) * 2.4, "out", 1, 0.5)
	end,
}

---------------------------------------------------------------------------
-- BUZZ DRONE: a tail of light. Top: a sheriff's star above it. The squad flies in all colours
---------------------------------------------------------------------------

KINDS.Drone = {
	open = function(l)
		local tone = if l.evolved then Vfx.PARTY[l.index % #Vfx.PARTY + 1] else l.color
		if l.level >= 2 then
			trail(l, 0.5 + 0.2 * l.level, tone, WHITE, 0.14 + 0.06 * l.level)
		end
		if l.level >= 3 then
			stay(l, "Flat", tone, C(0, -0.2, 0), V(4.4, 0.05, 4.4), { texture = T.Ring, high = true, spin = 5, clear = 0.1 })
		end
		if l.top then
			stay(l, "Flat", GOLD, C(0, 3.6, 0), V(3.2, 0.05, 3.2), { texture = T.Star, high = true, spin = 2 })
		end
	end,
}

---------------------------------------------------------------------------
-- THUNDER TOTEM: a storm cloud gathers above it, one cloud more per level. Top: the eye opens and real bolts fall from the sky
---------------------------------------------------------------------------

KINDS.Totem = {
	open = function(l)
		local wide = 7 + l.level * 1.4
		stay(l, "Flat", l.color, C(0, 0.05, 0), V(wide, 0.05, wide), { texture = T.Ring, spin = 1.2 })
		if l.evolved then
			stay(l, "Flat", PINK, C(0, 0.1, 0), V(wide, 0.05, wide) * 1.35, { texture = T.Ring, spin = -1.6, clear = 0.2 })
		end
		for i = 1, l.level do
			local big = 2.4 + 0.2 * l.level
			local seat = polar(i / l.level * TAU, 0.8 + 0.25 * l.level, 9 + 0.5 * (i % 2))
			stay(l, "Blob", CLOUD[i % 3 + 1], seat, V(big * 1.3, big * 0.55, big), { dull = true, orbit = 0.9, clear = 0.1 }, 0.04 * i)
		end
		if l.top then
			stay(l, "Funnel", l.color, C(0, 9.4, 0), sized("Funnel", 5.6, 1.7), { spin = -5 }, 0.2)
		end
	end,
}

-- the totem stands somewhere new
function AbilityFx.planted(at: Vector3, level: number, own: boolean)
	Vfx.ring(at + V(0, 0.4, 0), 8 + level, colors.Totem, 0.4)
	if may("Touch", own) then
		emit("FxPuff", at + UP, CREAM, 7, 1)
		emit("FxArc", at + UP * 7, colors.Totem, 7, 1)
	end
end

function AbilityFx.strike(from: Vector3, to: Vector3, level: number, evolved: boolean, own: boolean)
	local color = colors.Totem
	Vfx.lightning(from, to, color, not own)
	if may("Touch", own) then
		emit("FxArc", to, color, 4.5 + level * 0.7, 1)
	end
	if level >= TOP and not Vfx.isBig() and may("Show", own) then
		local floor = Vfx.floorUnder(to)
		local set = Small.set(floor, 0.5)
		local bolt = take(set, "Fork", color:Lerp(WHITE, 0.6), A(0, math.random() * TAU, 0), TINY)
		go(bolt, 0.02, nil, sized("Fork", 9, 19), "line")
		go(bolt, 0.14, nil, V(1, 19, 0.2), "in", nil, 0.1, color)
		go(bolt, 0.01, nil, TINY, "line", nil, 0.25)
		Strokes.broken(set, CLOUD[1], color, 9, 0.04, 0.1)
	end
	if evolved and may("Touch", own) then
		Vfx.ring(Vfx.floorUnder(to) + V(0, 0.1, 0), 7, color, 0.28)
	end
end

---------------------------------------------------------------------------
-- FROST ORB: leaves a road of ice, splinters circle it. Top: crystals shoot up along the road
---------------------------------------------------------------------------

local function crystals(at: Vector3, count: number, out: number, tall: number, stays: number)
	local set = Small.set(at, stays + 0.5)
	local turn = math.random() * TAU
	for i = 1, count do
		local seat = polar(turn + i / count * TAU, out, -0.3) * A(-0.5, i, 0)
		local size = sized("Ice", tall * 0.75, tall) * (0.8 + 0.4 * math.random())
		Strokes.spring(
			set,
			"Ice",
			if i % 2 == 0 then WHITE else colors.FrostOrb,
			seat,
			size,
			{ grow = 0.09, stay = stays, gone = 0.25, look = { dull = true } }
		)
	end
	return set
end

KINDS.FrostOrb = {
	open = function(l)
		trail(l, math.min(2.5 + l.level * 1.3, l.radius * 1.3), l.color, WHITE, 0.4 + 0.22 * l.level, true)
		local count = some(1 + l.level, l.own)
		for i = 1, count do
			local tone = if i % 2 == 0 then WHITE else l.color
			stay(l, "Shard", tone, polar(i / count * TAU, 3.4 + 0.2 * l.level, 2) * A(0, math.pi / 2, 0), sized("Shard", 2.4), { orbit = 4, dull = true })
		end
	end,
	step = function(l)
		if l.top and l.quality > 1 and every(l, 0.32) and may("Show", l.own) then
			crystals(l.at, 2, 3.4, 5, 0.5)
		elseif l.quality > 1 and every(l, 0.3) and may("Touch", l.own) then
			emit("Smoke", l.at + UP, WHITE, 2.4, 1)
		end
	end,
	close = function(l)
		if l.evolved then
			Vfx.iceBurst(l.at + V(0, 0.3, 0), l.radius * 2)
		end
		if may("Boom", l.own) and not Vfx.isBig() then
			emit("FxFrost", l.at + UP * 2, l.color, l.radius * (if l.evolved then 3 else 1.2), 1)
			local set = crystals(l.at, some(3 + l.level, l.own), l.radius * (if l.evolved then 1.1 else 0.45), if l.evolved then 9 else 5, 0.35)
			Strokes.ring(set, WHITE, 2, l.radius * (if l.evolved then 2 else 1), 0.35)
		end
	end,
}

---------------------------------------------------------------------------
-- BLACK HOLE: a whirlpool in the floor that swallows splinters. Top: a burning rim, and it falls into itself at the end
---------------------------------------------------------------------------

KINDS.BlackHole = {
	open = function(l)
		Vfx.cover(l.seconds)
		local wide = l.radius * 1.35 -- half clear: the monsters in it must be seen
		stay(l, "Funnel", l.color, C(0, 0.1, 0), sized("Funnel", wide, 1.6 + 0.3 * l.level), { spin = -7, clear = 0.45 })
		if l.level >= 3 then
			stay(l, "Flat", PINK, C(0, 0.05, 0), V(wide, 0.05, wide) * 1.25, { texture = T.Ring, spin = -4, clear = 0.15 }, 0.1)
		end
		if l.top then
			stay(l, "Shock", GOLD, C(0, 0.3, 0), V(wide * 1.12, 1.6, wide * 1.12), { spin = -5 }, 0.15)
		end
		local set = pieces(l)
		for i = 1, if set then some(2 + 2 * l.level, l.own) else 0 do
			local tone = if i % 3 == 0 then PINK elseif i % 3 == 1 then l.color else WHITE
			local bit = take(set :: Pieces.Set, "Shard", tone, CFrame.identity, TINY, { orbit = -5, dull = true })
			if bit then
				table.insert(l.bits, bit)
			end
		end
		if may("Touch", l.own) then
			emit("FxSwirl", l.at + UP * 2, l.color, l.radius * 1.8, 1)
		end
	end,
	step = function(l)
		if #l.bits == 0 or not every(l, 0.55 / #l.bits) then
			return
		end
		l.index = l.index % #l.bits + 1
		local bit, angle = l.bits[l.index], math.random() * TAU
		go(bit, 0.001, polar(angle, l.radius * 1.15, 2.5), TINY, "line")
		go(bit, 0.12, nil, sized("Shard", 2.6), "out", nil, 0.01)
		go(bit, 0.33, polar(angle - 1, 0.6, 1.5), sized("Shard", 0.9), "in", nil, 0.14)
		go(bit, 0.01, nil, TINY, "line", nil, 0.48)
	end,
	close = function(l)
		if l.evolved or not may("Touch", l.own) then
			return -- its boom comes from client/GunFx
		end
		local set = Small.set(l.at, 0.8)
		local wide = l.radius * 1.4
		local hole = take(set, "Blob", VOID, C(0, 1.5, 0), V(wide * 0.4, 3, wide * 0.4), { dull = true })
		go(hole, 0.16, nil, TINY, "in")
		local rim = take(set, "Flat", l.color, C(0, 0.2, 0), V(wide, 0.05, wide), { texture = T.Shockwave })
		go(rim, 0.16, nil, TINY, "in")
		if l.top then
			local point = take(set, "Blob", WHITE, C(0, 1.5, 0), TINY)
			go(point, 0.05, nil, V(4, 2, 4), "out", nil, 0.17)
			go(point, 0.1, nil, TINY, "in", nil, 0.24)
			Strokes.wall(set, l.color, 2, l.radius, 2.4, 0.35, 0.2)
			Strokes.ring(set, PINK, 2, l.radius * 1.2, 0.35, 0.26)
		end
	end,
}

---------------------------------------------------------------------------
-- called by Game/Arsenal
---------------------------------------------------------------------------

-- which part of a model carries its trail: the one at its feet for the orb (it is the only one that never rolls), else the body
local function carrier(id: string, thing: Instance?): BasePart?
	if not thing then
		return nil
	elseif thing:IsA("BasePart") then
		return thing
	end
	local found = if id == "FrostOrb" then (thing :: Model).PrimaryPart else thing:FindFirstChild("Body")
	return found :: BasePart?
end

function AbilityFx.begin(id: string, s: Start): Look
	local quality = Vfx.quality(s.own)
	local l: Look = {
		id = id,
		own = s.own,
		quality = quality,
		level = s.level,
		top = s.level >= TOP,
		evolved = s.evolved,
		radius = s.radius or 5,
		seconds = s.seconds or 0,
		color = colors[id] or colors[if id == "Saw" then "OrbitSaw" else "GooGrenade"],
		part = carrier(id, s.part),
		index = s.index or 1,
		at = s.at,
		born = clock,
		tick = 0,
		set = nil,
		bits = {},
	}
	KINDS[id].open(l)
	return l
end

-- at = the feet of the thing, in the world
function AbilityFx.follow(l: Look, at: Vector3)
	if l.at ~= at then
		l.at = at
		if l.set then
			Pieces.follow(l.set, at + V(0, 0.1, 0), at)
		end
	end
	local step = KINDS[l.id].step
	if step then
		step(l, clock)
	end
end

-- quiet: without its last effect
function AbilityFx.finish(l: Look, quiet: boolean?)
	if l.part then
		Small.unstreak(l.part)
	end
	if l.set then
		Pieces.close(l.set)
		l.set = nil
	end
	table.clear(l.bits)
	local close = KINDS[l.id].close
	if close and not quiet then
		close(l)
	end
end

-- looks that stay with somebody, under any key. They start anew when level or quality change
local held: { [any]: { look: Look, sign: number } } = {}

-- (called for every saw in every frame, so no tables in the arguments)
function AbilityFx.hold(key: any, id: string, own: boolean, level: number, evolved: boolean, at: Vector3, radius: number, part: Instance?, index: number)
	local sign = level * 1000 + Vfx.quality(own) * 100 + (if evolved then 10 else 0) + index + radius / 1000
	local mine = held[key]
	if not mine or mine.sign ~= sign then
		if mine then
			AbilityFx.finish(mine.look, true)
		end
		local look = AbilityFx.begin(id, { own = own, level = level, evolved = evolved, at = at, radius = radius, part = part, index = index })
		mine = { look = look, sign = sign }
		held[key] = mine
	end
	AbilityFx.follow(mine.look, at)
end

function AbilityFx.release(key: any)
	local mine = held[key]
	if mine then
		held[key] = nil
		AbilityFx.finish(mine.look, true)
	end
end

function AbilityFx.clear()
	for key in held do
		AbilityFx.release(key)
	end
end

-- the run clock, before anything else in a frame
function AbilityFx.tick(now: number)
	clock = now
end

return AbilityFx
