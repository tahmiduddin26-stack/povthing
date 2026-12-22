--!strict
-- The big moments that are not ultimates: ground slam, elites and bosses bursting, a boss landing, a new level, the surge.
-- Times follow the sheet in VFX.md. MonsterView keeps a beaten boss standing (and swelling) for as long as `hold` says.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Bus = require(script.Parent.Bus)
local Pieces = require(script.Parent.Pieces)
local Strokes = require(script.Parent.Strokes)
local Timeline = require(script.Parent.Timeline)
local Vfx = require(script.Parent.Vfx)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Moments = {}

local E = GameConfig.Effects
local T = GameConfig.Assets
local rgb = Color3.fromHex
local WHITE = Color3.new(1, 1, 1)
local BLACK = rgb("0B0814")
local GOLD = rgb("FFD23F")
local DUST = rgb("E8D8BC")
local SURGE = rgb("D8305A") -- goo, not the bright red of a warning
local TINY = Vector3.new(0.05, 0.05, 0.05)
local V, C, A = Vector3.new, CFrame.new, CFrame.Angles
local take, go, polar = Pieces.take, Pieces.go, Strokes.polar

local rng = Random.new()
local playing: { [Timeline.Handle]: boolean } = {}

local function some(count: number): number
	return Strokes.share(count, Vfx.quality())
end

local function tell(what: string, beat: string, position: Vector3, k: number?)
	Bus.fire("Beat", { what = what, beat = beat, position = position, mine = true, k = k })
end

-- opens a set, plays the beats, and hands everything back at the end
local function play(length: number, beats: { Timeline.Beat }, set: Pieces.Set, step: ((Timeline.Handle, number) -> ())?): Timeline.Handle
	local handle = Timeline.play(beats, { length = length, step = step })
	playing[handle] = true
	handle:add(function()
		playing[handle] = nil
		Pieces.close(set)
	end)
	Vfx.big(math.min(length, 1.5))
	return handle
end

---------------------------------------------------------------------------
-- ground slam
---------------------------------------------------------------------------

local function onSlamStart(feet: Vector3)
	local floor = Vfx.floorUnder(feet + V(0, 1, 0))
	Vfx.streak("Soft", feet + V(0, 5, 0), floor, GOLD, 4, 0.24)
	Vfx.streak("Core", feet + V(0, 3, 0), floor, WHITE, 1, 0.18)
end

local function onSlam(position: Vector3)
	local radius = Weapons.moves.Slam.radius * 1.2
	Vfx.slam(position, radius, GOLD)
	if Vfx.quality() == 1 then
		return
	end
	local floor = position + V(0, 0.3, 0)
	local set = Pieces.open(floor, floor)
	play(0.8, {
		{
			at = 0,
			run = function()
				Strokes.core(set, WHITE, 6, 1)
			end,
		},
		{
			at = 0.08,
			run = function()
				Strokes.cracks(set, rgb("3A2C28"), radius * 1.05, some(7), 3, 0.9, 0.06, 0.22)
				Strokes.dust(set, DUST, some(12), radius * 0.4, radius * 1.3, 3.4, 0.5)
			end,
		},
	}, set)
end

---------------------------------------------------------------------------
-- an elite falls
---------------------------------------------------------------------------

local function eliteFalls(data: any)
	local middle, color = data.position, data.color
	local floor = Vfx.floorUnder(middle) + V(0, 0.25, 0)
	local set = Pieces.open(floor, middle)
	local wide = (data.radius or 3) * 2
	play(1.1, {
		{
			at = 0,
			run = function()
				-- turns white from the inside while it swells, then stands still
				local glow = take(set, "Blob", color:Lerp(WHITE, 0.75), C(0, 0, 0), V(wide, wide, wide) * 0.5, { high = true, clear = 0.4 })
				go(glow, 0.1, nil, V(wide, wide, wide) * 1.35, "out", 0.15)
				go(glow, 0.03, nil, TINY, "line", nil, E.EliteFall)
			end,
		},
		{
			at = E.EliteFall,
			run = function()
				tell("Elite", "hit", middle)
				Strokes.core(set, WHITE, 9, 2)
				Strokes.splash(set, color, some(16), 3, 19, 3.2, 3, 0.5)
				Vfx.emit("Rays", middle, color:Lerp(WHITE, 0.5), 24, 1)
				Vfx.emit("Goo", middle, color, 17, 1)
				Vfx.emit("Burst", middle, color:Lerp(WHITE, 0.5), 21, 1)
				Vfx.emit("Drops", middle, color, 5, some(18))
				Vfx.splat(floor, color, 9)
				Vfx.chunks(floor, color, some(14), 1.3, 30, true)
				Vfx.shakeFrom(floor, 0.5, 0.4)
				Vfx.slow(0.08, 0.09) -- the pieces hang in the air for a blink
				Vfx.punch(0.045, 0.28)
			end,
		},
		{
			at = E.EliteFall + 0.07,
			run = function()
				Strokes.ring(set, color, 6, 22, 0.45)
				Strokes.ring(set, GOLD, 4, 15, 0.4, 0.06)
				Vfx.emit("Coins", middle, WHITE, 6, some(10))
				Vfx.emit("Stars", middle, GOLD, 5, some(8))
				Vfx.confetti(floor, some(14), 26, true)
			end,
		},
	}, set)
end

---------------------------------------------------------------------------
-- a boss falls
---------------------------------------------------------------------------

local POPS = { 0.12, 0.36, 0.54, 0.67, 0.77, 0.85, 0.91 } -- ever faster, then nothing

local function smallPop(set: Pieces.Set, middle: Vector3, color: Color3, wide: number, i: number)
	local angle = i * 2.4
	local offset = V(math.cos(angle), 0.35, math.sin(angle)) * wide * 0.45
	Vfx.emit("Goo", middle + offset, color, 6 + i, 1)
	Vfx.emit("Drops", middle + offset, color:Lerp(WHITE, 0.3), 3, some(5))
	Vfx.shakeFrom(middle, 0.1 + 0.03 * i, 0.12)
	tell("Boss", "pop", middle, i)
	-- and one more crack that light comes out of
	local ray = take(set, "Blob", rgb("FFF6D0"), polar(angle, 1, 1), V(1, 0.6, 2), { high = true })
	local long = wide * (0.9 + 0.08 * i)
	go(ray, 0.1, polar(angle, long * 0.5, 1.5) * A(0.25, 0, 0), V(1.7, 0.8, long), "out")
	go(ray, 0.05, nil, TINY, "line", nil, E.BossFall * (1 - POPS[i]))
end

local function bossFalls(data: any)
	local middle, color = data.position, data.color
	local floor = Strokes.floorOf(middle)
	local set = Pieces.open(floor, middle)
	local wide = math.max((data.radius or 6) * 2, 8)
	local fall = E.BossFall
	local beats: { Timeline.Beat } = {
		{
			at = 0,
			run = function()
				Vfx.slow(0.3, 0.45)
				Vfx.dim(0.9, fall)
				tell("Boss", "gather", middle)
				Strokes.shade(set, 42, fall * 0.75, fall)
				Strokes.cracks(set, rgb("FFF0B8"), 30, some(8), 5, 1.5, fall * 0.72, fall)
				Strokes.pull(set, color, some(14), 34, fall * 0.72, 2)
				-- the light inside
				local heart = take(set, "Blob", color:Lerp(WHITE, 0.8), C(0, 0, 0), TINY, { high = true, clear = 0.35 })
				go(heart, fall * 0.76, nil, V(wide, wide, wide) * 1.25, "in")
				go(heart, 0.03, nil, TINY, "line", nil, fall)
			end,
		},
		{
			at = fall * 0.78,
			run = function()
				tell("Boss", "hold", middle)
			end,
		},
		{
			at = fall,
			run = function()
				tell("Boss", "hit", middle)
				Vfx.flash(color:Lerp(WHITE, 0.75), 0.65, 0.25)
				Vfx.shake(1.1, 1)
				Vfx.slow(0.06, 0.13)
				Vfx.punch(0.1, 0.5)
				Strokes.core(set, WHITE, 24, 3)
				Strokes.star(set, { WHITE, color, BLACK }, some(20), 46, 4.4, 2, 0.4)
				Strokes.splash(set, color, some(30), 5, 40, 6.5, 4, 1.2)
				Vfx.emit("Glow", middle, color, 40, 1)
				Vfx.emit("Rays", middle, WHITE, 60, 1)
				for i = 1, 3 do
					local spot = middle + V(math.cos(i * 2.1), 0, math.sin(i * 2.1)) * wide * 0.4
					Vfx.emit("Goo", spot, color, 26, 1)
					Vfx.emit("Burst", spot, color:Lerp(WHITE, 0.5), 30, 1)
					Vfx.emit("Drops", spot, color, 7, some(12))
				end
				Vfx.chunks(floor, color, some(26), 1.9, 42, true)
				Vfx.emit("Coins", middle, WHITE, 7, some(16))
			end,
		},
		{
			at = fall + 0.1,
			run = function()
				Strokes.ring(set, color, 12, 48, 0.55, 0, Strokes.pick("GooRing", T.Shockwave))
				Strokes.ring(set, WHITE, 8, 34, 0.4, 0.05)
				Strokes.ring(set, GOLD, 10, 60, 0.8, 0.1, T.Ring)
				Vfx.confetti(floor, some(26), 42, true)
			end,
		},
		{
			at = fall + 0.35,
			run = function()
				-- goo rain, thick at first
				local count = some(22)
				for i = 1, count do
					local late = 0.95 * (i / count) ^ 1.3
					local angle, out = i * 2.4, rng:NextNumber(8, 42)
					local big = rng:NextNumber(1.6, 3)
					local at = polar(angle, out).Position
					local drop = take(set, "Blob", if i % 4 == 0 then color:Lerp(WHITE, 0.5) else color, C(at + V(0, 46, 0)), TINY, { dull = true })
					go(drop, 0.01, nil, V(big, big * 2, big), "line", nil, late)
					go(drop, 0.34, C(at + V(0, 0.5, 0)), nil, "in", nil, late + 0.01)
					go(drop, 0.06, C(at + V(0, 0.1, 0)), V(big * 2.6, 0.4, big * 2.6), "out", nil, late + 0.35)
					go(drop, 0.3, nil, TINY, "in", nil, late + 0.62)
				end
				Vfx.emit("Stars", middle, GOLD, 9, some(14))
				Vfx.emit("Coins", middle + V(0, 4, 0), WHITE, 6, some(14))
			end,
		},
		{
			at = fall + 0.75,
			run = function()
				Vfx.confetti(floor, some(20), 34, true)
				Vfx.emit("Coins", middle + V(0, 2, 0), WHITE, 6, some(12))
			end,
		},
	}
	for i, at in POPS do
		table.insert(beats, {
			at = at * fall,
			run = function()
				smallPop(set, middle, color, wide, i)
			end,
		})
	end
	play(3, beats, set)
end

local function onKill(data: any)
	local hold = data.hold or 0
	if hold >= E.BossFall then
		bossFalls(data)
	elseif hold > 0 then
		eliteFalls(data)
	end
end

---------------------------------------------------------------------------
-- a boss arrives
---------------------------------------------------------------------------

local function onArrive(data: any)
	local where: () -> Vector3 = data.where
	local floor = Strokes.floorOf(where())
	local set = Pieces.open(floor, floor)
	local wide = math.max(data.radius * 2, 10)
	local time = data.time
	play(
		time + 1.3,
		{
			{
				at = 0,
				run = function()
					tell("Arrive", "gather", floor)
					local rim = take(set, "Disc", rgb("5A2A48"), C(0, 0.02, 0), TINY, { dull = true, clear = 0.45 })
					go(rim, time, nil, V(wide * 2.3, 0.05, wide * 2.3), "in")
					go(rim, 0.1, nil, TINY, "in", nil, time)
					local shade = take(set, "Disc", BLACK, C(0, 0.08, 0), TINY, { dull = true, clear = 0.3 })
					go(shade, time, nil, V(wide * 1.8, 0.05, wide * 1.8), "in")
					go(shade, 0.1, nil, TINY, "in", nil, time)
				end,
			},
			{
				at = time,
				run = function()
					tell("Arrive", "hit", set.floor)
					Vfx.shake(0.95, 0.8)
					Strokes.core(set, WHITE, wide * 0.9, 1.5)
					Vfx.slam(set.floor, wide * 1.6, data.color)
					Strokes.cracks(set, rgb("2A1D2A"), wide * 2.6, some(10), 5, 2, 0.12, 0.7)
					Strokes.star(set, { data.color, BLACK }, some(12), wide * 1.8, 2.4, 0.6, 0.2)
				end,
			},
			{
				at = time + 0.08,
				run = function()
					Strokes.dust(set, DUST, some(22), wide * 0.6, wide * 2.8, 7, 0.85)
					Strokes.ring(set, data.color, wide * 0.5, wide * 3.2, 0.6)
					Vfx.chunks(set.floor, DUST, some(16), 1.5, 38, true)
				end,
			},
		},
		set,
		function(handle)
			if handle.clock < time then
				local at = Strokes.floorOf(where())
				Pieces.follow(set, at, at)
			end
		end
	)
end

---------------------------------------------------------------------------
-- a new level
---------------------------------------------------------------------------

local function onLevelUp()
	local feet = Vfx.feetOf()
	if not feet then
		return
	end
	local floor = feet + V(0, 0.3, 0)
	local set = Pieces.open(floor, floor)
	play(0.95, {
		{
			at = 0,
			run = function()
				Vfx.emit("Flare", feet + V(0, 6, 0), WHITE, 9, 1)
			end,
		},
		{
			at = 0.05,
			run = function()
				Strokes.pull(set, GOLD, some(12), 15, 0.15, 1.2)
				local plate = take(set, "Disc", rgb("8A5A10"), C(0, 0, 0), V(20, 0.05, 20), { clear = 0.4, dull = true })
				go(plate, 0.14, nil, V(5, 0.05, 5), "in")
				go(plate, 0.05, nil, TINY, "line", nil, 0.2)
			end,
		},
		{
			at = 0.25,
			run = function()
				Vfx.shake(0.18, 0.2)
				Strokes.core(set, WHITE, 7, 1.5)
				-- a big toy star on the floor: a gold one on a dark one
				for i = 1, 5 do
					local angle = i / 5 * math.pi * 2
					for l, look in { { rgb("B86A08"), 6.4, 14, 0.1 }, { GOLD, 4.8, 12, 0.4 }, { rgb("FFF3B8"), 1.8, 8.5, 0.7 } } :: { any } do
						local arm = take(set, "Blob", look[1], polar(angle, 1, look[4]), V(look[2] * 0.5, 0.5, 2), { dull = l == 1 })
						go(arm, 0.09, polar(angle, look[3] * 0.45, look[4]), V(look[2], 0.5, look[3]), "back")
						go(arm, 0.2, polar(angle, look[3] * 0.8, look[4]), TINY, "in", nil, 0.3 + 0.03 * i + 0.05 * (3 - l))
					end
				end
				Vfx.emit("Rays", feet + V(0, 2, 0), GOLD, 26, 1)
				Vfx.emit("Stars", feet + V(0, 3, 0), GOLD, 5, some(12))
			end,
		},
		{
			at = 0.33,
			run = function()
				Strokes.ring(set, GOLD, 5, 18, 0.45)
				Strokes.ring(set, WHITE, 4, 13, 0.35, 0.05)
				Vfx.emit("Spark", feet + V(0, 3, 0), WHITE, 4, some(10))
			end,
		},
	}, set)
end

---------------------------------------------------------------------------
-- the surge: a long roll of goo comes in from the edge and runs over the floor
---------------------------------------------------------------------------

local function onSurge()
	local feet = Vfx.feetOf()
	if not feet then
		return
	end
	local floor = Strokes.floorOf(feet)
	local set = Pieces.open(floor, floor)
	local time, count = E.SurgeWave, some(15)
	local step = 134 / count
	play(time + 0.7, {
		{
			at = 0,
			run = function()
				tell("Surge", "hit", feet)
				Vfx.shake(0.45, time)
				for i = 1, count do
					local x = (i - (count + 1) / 2) * step
					local bow = math.abs(x) * 0.18 -- the middle runs ahead
					local late = 0.02 * (i % 3)
					local from, to = V(x, 1, -56 - bow), V(x, 1, 52 - bow)
					local wide = step * 1.9
					local looks = {
						{ SURGE:Lerp(BLACK, 0.55), V(0, -0.8, -9), V(wide, 0.6, 26), 0.35 }, -- the wet trail
						{ SURGE, V(0, 0, 0), V(wide, 5 + i % 2 * 1.5, 9), 0.12 },
						{ rgb("FFC2D0"), V(0, 1.8, 3), V(wide * 0.8, 1.4, 2.2), 0.05 }, -- the bright crest
					} :: { any }
					for l, look in looks do
						local roll = take(set, "Blob", look[1], C(from + look[2]), TINY, { dull = l < 3, clear = look[4] })
						go(roll, 0.12, nil, look[3], "out", nil, late)
						go(roll, time, C(to + look[2]), nil, "line", nil, late + 0.12)
						go(roll, 0.22, nil, TINY, "in", nil, late + 0.12 + time)
					end
				end
				Vfx.dim(0.35, time * 0.6)
			end,
		},
		{
			at = time * 0.55 + 0.12, -- it rolls over the hero
			run = function()
				tell("Surge", "echo", feet)
				Vfx.emit("Drops", feet + V(0, 2, 0), SURGE, 5, some(16))
				Vfx.shake(0.4, 0.3)
			end,
		},
	}, set)
end

---------------------------------------------------------------------------
-- start
---------------------------------------------------------------------------

local function stopAll()
	for handle in table.clone(playing) do
		handle:cancel()
	end
end

Moments.play = play -- for client/Frenzy and client/Rare: stopped together with the others
Moments.tell = tell

function Moments.init()
	Bus.on("SlamStart", onSlamStart)
	Bus.on("Slam", onSlam)
	Bus.on("Kill", onKill)
	Bus.on("Arrive", onArrive)
	Bus.on("LevelUp", onLevelUp)
	Bus.on("SurgeStart", onSurge)
	Bus.on("RunStart", stopAll)
	Bus.on("RunClosed", stopAll)
	Bus.on("ResultsClosed", stopAll)
	Bus.on("Flight", stopAll)
end

return Moments
