--!strict
-- The film between two sectors: the crew goes into the planet's gate, rides its tunnel and comes out in another part of the world.
-- What is different on every planet stands in shared/Gates. client/Game changes the arena during the ride (`leave`, then ready()).

local ContentProvider = game:GetService("ContentProvider")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Doors = require(Shared.Doors)
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Monsters = require(Shared.Monsters)
local Sectors = require(Shared.Sectors)
local Shows = require(Shared.Gates)
local Worlds = require(Shared.Worlds)

local Bus = require(script.Parent.Bus)
local CameraRig = require(script.Parent.Game.CameraRig)
local Flight = require(script.Parent.Flight)
local Gates = require(script.Parent.Game.Gates)
local Input = require(script.Parent.Input)
local TripSound = require(script.Parent.TripSound)
local UI = require(script.Parent.UI)
local Vfx = require(script.Parent.Vfx)

export type Plan = {
	world: number,
	origin: Vector3,
	spot: Vector3, -- where my hero stands afterwards
	crew: { Player },
	sector: number, -- where the ride goes
	level: Worlds.Level,
	need: number, -- monsters that wait there
	twist: string?, -- and how they come (shared/Sectors)
	door: string?, -- the prize of the gate they took (shared/Doors)
	prize: { coins: number, planet: number? }?, -- for beating the boss
	leave: () -> (), -- the old arena is out of sight. Must not wait
	arrive: () -> (), -- the new one comes into sight
}

local SectorTrip = {}
SectorTrip.active = false

-- SETTINGS ------------------------------------------------------------------------------------------------------------

local ENTER, RIDE, LEAVE, SETTLE = 1.9, 2.6, 1.7, 0.45 -- seconds
local BACKWARDS = { Diner = true } -- rides with something tall at the back, which would hide the hero
local LONGEST = 11 -- the ride never waits longer for the arena
local SKIP_AFTER = 1
local HURRY = 3
local WIPE = 0.22 -- the screen closes and opens in this time
local LATE = 0.16 -- of the way, from one hero to the next
local FAR = Vector3.new(0, 1600, 0) -- the tunnel hangs up there
local PARKED = Vector3.new(0, -60, 0) -- the real character waits below the floor
local RINGS, STEP = 15, 9 -- of the tunnel: how many, and studs between them
local WIDE = 12 -- its radius
local FAST = 95 -- studs a second
local LIT = 5 -- every so many rings one is a light
local PROPS = 7
local PROP_PACE, PROP_FIRST = 0.8, 20 -- they fly past a little slower than the rings, the first one after so many studs
local BITS = 16 -- pieces in a splash
local SEATS = { CFrame.new(-6.2, -1, -8), CFrame.new(6.2, -1, -8), CFrame.new(0, 3.5, -15) } -- team mates on the ride, seen from mine
local AWAY = CFrame.new(0, -5000, 0)

local function turn(x: number, y: number?, z: number?): CFrame
	return CFrame.Angles(math.rad(x), math.rad(y or 0), math.rad(z or 0))
end

local POSES: { [string]: { [string]: CFrame } } = {
	stand = { LeftUpperArm = turn(0, 0, -8), RightUpperArm = turn(0, 0, 8) },
	runA = {
		UpperTorso = turn(-14),
		LeftUpperArm = turn(60),
		RightUpperArm = turn(-55),
		LeftLowerArm = turn(70),
		RightLowerArm = turn(70),
		LeftUpperLeg = turn(-35),
		RightUpperLeg = turn(65),
		LeftLowerLeg = turn(-60),
		RightLowerLeg = turn(-45),
	},
	runB = {
		UpperTorso = turn(-14),
		LeftUpperArm = turn(-55),
		RightUpperArm = turn(60),
		LeftLowerArm = turn(70),
		RightLowerArm = turn(70),
		LeftUpperLeg = turn(65),
		RightUpperLeg = turn(-35),
		LeftLowerLeg = turn(-45),
		RightLowerLeg = turn(-60),
	},
	tuck = {
		UpperTorso = turn(-35),
		Head = turn(-20),
		LeftUpperArm = turn(70),
		RightUpperArm = turn(70),
		LeftLowerArm = turn(60),
		RightLowerArm = turn(60),
		LeftUpperLeg = turn(115),
		RightUpperLeg = turn(115),
		LeftLowerLeg = turn(-125),
		RightLowerLeg = turn(-125),
	},
	dive = {
		LeftUpperArm = turn(172, 0, 8),
		RightUpperArm = turn(172, 0, -8),
		LeftUpperLeg = turn(-8, 0, -4),
		RightUpperLeg = turn(-8, 0, 4),
		LeftFoot = turn(-40),
		RightFoot = turn(-40),
	},
	cheer = {
		Head = turn(12),
		LeftUpperArm = turn(20, 0, -140),
		RightUpperArm = turn(20, 0, 140),
		LeftUpperLeg = turn(40),
		RightUpperLeg = turn(-10),
		LeftLowerLeg = turn(-70),
		RightLowerLeg = turn(-35),
	},
	sit = {
		LeftUpperArm = turn(25, 0, -130),
		RightUpperArm = turn(25, 0, 130),
		LeftUpperLeg = turn(85, 0, -8),
		RightUpperLeg = turn(85, 0, 8),
		LeftLowerLeg = turn(-25),
		RightLowerLeg = turn(-25),
	},
	surf = {
		UpperTorso = turn(-14),
		LeftUpperArm = turn(10, 0, -80),
		RightUpperArm = turn(10, 0, 80),
		LeftUpperLeg = turn(55, 0, -14),
		RightUpperLeg = turn(20, 0, 14),
		LeftLowerLeg = turn(-60),
		RightLowerLeg = turn(-45),
	},
	hang = {
		Head = turn(15),
		LeftUpperArm = turn(176, 0, 4),
		RightUpperArm = turn(176, 0, -4),
		LeftUpperLeg = turn(22),
		RightUpperLeg = turn(-8),
		LeftLowerLeg = turn(-35),
		RightLowerLeg = turn(-55),
	},
	push = {
		UpperTorso = turn(-10),
		LeftUpperArm = turn(85),
		RightUpperArm = turn(95),
		LeftUpperLeg = turn(25),
		RightUpperLeg = turn(-20),
		LeftLowerLeg = turn(-20),
	},
}

-- STATE ---------------------------------------------------------------------------------------------------------------------

type Bit = { part: Part, at: Vector3, speed: Vector3, left: number, size: number }
type Ride = { part: MeshPart, center: CFrame }
type Prop = { part: MeshPart, along: number, angle: number, spin: number }

local player = Players.LocalPlayer
local plan: Plan? = nil
local thread: thread? = nil
local hurry, canSkip, arenaReady, landed = false, false, false, false
local stage: Folder? = nil
local heroes: { Flight.Figure } = {}
local bits: { Bit } = {}
local nextBit = 0
local frame = 0

local screen: ScreenGui, cover: Frame, hint: TextLabel
local card: Frame, cardTitle: TextLabel, cardWords: TextLabel, cardPrize: TextLabel, cardBar: UI.Bar
local pips: { Frame } = {}
local ridden = 0 -- seconds of the ride so far
local skipContext: InputContext

local moveParts: { BasePart } = {}
local moveFrames: { CFrame } = {}

local function move(part: BasePart, at: CFrame)
	table.insert(moveParts, part)
	table.insert(moveFrames, at)
end

local function flush()
	if #moveParts > 0 then
		workspace:BulkMoveTo(moveParts, moveFrames, Enum.BulkMoveMode.FireCFrameChanged)
		table.clear(moveParts)
		table.clear(moveFrames)
	end
end

local function place(figure: Flight.Figure, at: CFrame, pose: string, into: string?, share: number?)
	local offsets = figure.poses[pose]
	local others = if into then figure.poses[into] else offsets
	for i, part in figure.parts do
		move(part, at * (if into then offsets[i]:Lerp(others[i], share or 1) else offsets[i]))
	end
end

local function part(shape: Enum.PartType, color: Color3, neon: boolean): Part
	local new = Instance.new("Part")
	new.Shape = shape
	new.Color = color
	new.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
	new.Anchored = true
	new.CanCollide, new.CanQuery, new.CanTouch, new.CastShadow = false, false, false, false
	new.CFrame = AWAY
	new.Parent = stage
	return new
end

-- SMALL MATHS -----------------------------------------------------------------------------------------------------------------

local function clamp(k: number): number
	return math.clamp(k, 0, 1)
end

-- the part of 0..1 between a and b, as 0..1
local function span(k: number, a: number, b: number): number
	return clamp((k - a) / (b - a))
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

local function out(k: number): number
	return 1 - (1 - k) ^ 3
end

-- a jump from a to b, `high` studs over the straight line
local function arc(a: Vector3, b: Vector3, high: number, k: number): Vector3
	return a:Lerp(b, k) + Vector3.new(0, 4 * high * k * (1 - k), 0)
end

local function facing(at: Vector3, to: Vector3): CFrame
	local way = Vector3.new(to.X - at.X, 0, to.Z - at.Z)
	return if way.Magnitude > 0.05 then CFrame.lookAlong(at, way) else CFrame.new(at)
end

local function stride(k: number): number
	return 0.5 + 0.5 * math.sin(k * 42)
end

-- SPLASHES ----------------------------------------------------------------------------------------------------------------------

local function splash(at: Vector3, way: Vector3, show: Shows.Show, power: number)
	local colors = { show.a, show.b, show.glow }
	for i = 1, if Vfx.calm() then BITS // 2 else BITS do
		nextBit = nextBit % #bits + 1
		local b = bits[nextBit]
		local side = Vector3.new(math.random() - 0.5, math.random() - 0.3, math.random() - 0.5)
		b.at = at + side * 3
		b.speed = (way * (0.5 + math.random() * 0.6) + side * 1.1) * power
		b.size = 0.5 + math.random() * 1.1
		b.left = 0.45 + math.random() * 0.4
		b.part.Color = colors[i % 3 + 1]
	end
end

local function stepBits(dt: number)
	for _, b in bits do
		if b.left > 0 then
			b.left -= dt
			b.speed -= Vector3.new(0, 70 * dt, 0)
			b.at += b.speed * dt
			local size = b.size * clamp(b.left / 0.3)
			b.part.Size = Vector3.one * math.max(size, 0.05)
			move(b.part, if b.left > 0 then CFrame.new(b.at) else AWAY)
		end
	end
end

-- THE LOOP -----------------------------------------------------------------------------------------------------------------------

local function hold(current: Plan)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if root then
		root.Anchored = true
		root.CFrame = CFrame.new(if landed then current.spot else current.spot + PARKED)
	end
end

-- WHAT COMES NEXT: the sector, what waits there, and how long the ride still takes

local ALL = ENTER + RIDE + LEAVE

local function stepCard(dt: number)
	ridden += dt
	local most = if arenaReady or ridden > ENTER + RIDE - WIPE then ALL else ENTER + RIDE - WIPE -- a slow device rides on until the arena stands
	ridden = math.min(ridden, most)
	cardBar.set(ridden / ALL)
	local left = math.max(math.ceil(ALL - ridden), 1)
	local words = `THERE IN {left}`
	if cardBar.label.Text ~= words then
		cardBar.label.Text = words
	end
end

local function fillCard(new: Plan)
	ridden = 0
	local twist = if new.twist then Sectors.byId[new.twist] else nil
	local here, count = Sectors.shown(new.level.index, new.sector), Sectors.count(new.level.index)
	cardTitle.Text = `NEXT: SECTOR {here} OF {count}`
	if twist then
		cardWords.Text = if twist.title ~= "" then `{twist.title}. {new.need} MONSTERS` else `{new.need} MONSTERS TO CLEAR`
	else
		cardWords.Text = `THE BOSS: {Monsters.byName[new.level.final].title}`
	end
	local prize = new.prize
	local won = if new.door then Doors.prizes[new.door] else nil
	cardPrize.Text = if won and twist
		then `CLEAR IT TO WIN: {won.word}!`
		elseif prize then `BEAT {Monsters.byName[new.level.final].title}: +{UI.number(prize.coins)} COINS!`
		else ""
	for i, pip in pips do
		pip.Visible = i <= count
		pip.Position = UDim2.new(0.5, (i - 1 - count / 2) * 44 + 2, 0, 90)
		pip.BackgroundColor3 = if i < here then UI.Colors.Teal elseif i == here then UI.Colors.Yellow else UI.Colors.Line
	end
	card.Visible = true
	stepCard(0)
end

-- every frame with 0..1 and the seconds since the last one
local function play(current: Plan, seconds: number, fn: (number, number) -> ())
	local t = 0
	repeat
		frame = math.min(RunService.PreRender:Wait(), 0.05) * (if hurry then HURRY else 1)
		t += frame
		hold(current)
		fn(clamp(t / seconds), frame)
		stepCard(frame)
		stepBits(frame)
		flush()
	until t >= seconds
end

-- the circle that covers the screen: 0 = gone, 1 = everything
local function wipe(k: number)
	local size = screen.AbsoluteSize.Magnitude * 1.05 * k / UI.scaleOf(cover)
	cover.Visible = k > 0
	cover.Size = UDim2.fromOffset(size, size)
end

-- the camera looks up after a hero who jumps high
local function lift(mouth: Vector3, at: Vector3): Vector3
	return Vector3.new(0, math.max(at.Y - mouth.Y - 3, 0) * 0.55, 0)
end

local function closeUp(at: Vector3, focus: Vector3, fov: number, k: number, before: CFrame?)
	local shot = CFrame.lookAt(at, focus)
	CameraRig.shot(if before then before:Lerp(shot, k) else shot, focus, fov)
end

-- INTO THE GATE -------------------------------------------------------------------------------------------------------------------

-- from: in front of the gate, lip: just outside of the mouth, deep: out of sight, way: where the mouth looks
type Spots = { from: Vector3, lip: Vector3, deep: Vector3, way: Vector3, mouth: Vector3, up: boolean, radius: number }

-- they answer: where the hero is, how it stands, and how far it has got to a second pose
local ENTERS: { [string]: (number, Spots) -> (CFrame, string, string?, number?) } = {
	-- a hop to the rim, a short look, swallowed
	gulp = function(k, s)
		if k < 0.45 then
			local j = span(k, 0.08, 0.45)
			return facing(arc(s.from, s.lip, 6, j), s.mouth), "runA", "tuck", j
		elseif k < 0.62 then
			return facing(s.lip + Vector3.new(0, math.sin(k * 60) * 0.25, 0), s.mouth), "cheer"
		end
		local j = span(k, 0.62, 0.78)
		return CFrame.new(s.lip:Lerp(s.deep, j * j)) * facing(s.from, s.mouth).Rotation, "cheer", "dive", j
	end,
	-- a slow, brave walk, and the lid falls shut behind the hero
	step = function(k, s)
		local j = span(k, 0, 0.72)
		local at = if j < 0.7 then s.from:Lerp(s.lip, j / 0.7) else s.lip:Lerp(s.deep, (j - 0.7) / 0.3)
		return facing(at, s.mouth), "runA", "runB", stride(k * 0.6)
	end,
	-- two bounces, then a somersault
	bounce = function(k, s)
		if k < 0.3 then
			return facing(arc(s.from, s.lip, 7, k / 0.3), s.mouth), "runA", "tuck", k / 0.3
		elseif k < 0.68 then
			local j = span(k, 0.3, 0.68)
			return facing(arc(s.lip, s.lip, 9, j), s.mouth) * turn(-360 * smooth(j)), "tuck"
		end
		local j = span(k, 0.68, 0.84)
		return facing(s.lip:Lerp(s.deep, j), s.mouth), "cheer"
	end,
	-- a run and a header
	dive = function(k, s)
		if k < 0.25 then
			return facing(s.from + Vector3.new(0, 0, 2.5 * (1 - k * 4)), s.mouth), "runA", "runB", stride(k)
		end
		local j = span(k, 0.25, 0.8)
		local now, ahead = arc(s.from, s.deep, 12, j), arc(s.from, s.deep, 12, j + 0.03)
		return CFrame.lookAt(now, ahead) * turn(-90), "tuck", "dive", span(j, 0, 0.35)
	end,
	-- in a hurry
	run = function(k, s)
		local j = span(k, 0.1, 0.7)
		local start = s.from + Vector3.new(0, 0, 4)
		local at = if s.up then arc(start, s.deep, 8, j) else start:Lerp(s.deep, j * j)
		return facing(at, s.mouth), "runA", "runB", stride(k * 1.3)
	end,
	-- round and round, closer and closer
	whirl = function(k, s)
		if k < 0.25 then
			return facing(arc(s.from, s.lip + Vector3.new(0, 1, s.radius * 1.6), 4, k / 0.25), s.mouth), "runA", "cheer", k / 0.25
		end
		local j = span(k, 0.25, 0.85)
		local angle, wide = math.pi / 2 + j * j * 16, s.radius * 1.6 * (1 - j)
		local round = if s.up
			then Vector3.new(math.cos(angle) * wide, 1 - j, math.sin(angle) * wide)
			else Vector3.new(math.cos(angle), math.sin(angle), 0) * wide
		return CFrame.new(s.lip:Lerp(s.deep, j ^ 4) + round) * CFrame.Angles(j * 3, -angle, 0), "cheer", "tuck", j
	end,
	-- down on the back and in
	slide = function(k, s)
		if k < 0.32 then
			return facing(s.from + Vector3.new(0, 0, 5 * (1 - k / 0.32)), s.mouth), "runA", "runB", stride(k)
		end
		local j = span(k, 0.32, 0.78)
		local low = arc(s.from - Vector3.new(0, 1.4, 0), s.deep, if s.up then 8 else 0, j)
		return facing(low, s.mouth) * turn(24), "runA", "sit", span(j, 0, 0.2)
	end,
	-- a careful hand first, then the gate pulls
	press = function(k, s)
		if k < 0.35 then
			return facing(s.from:Lerp(s.lip, smooth(k / 0.35)), s.mouth), "runA", "runB", stride(k * 0.7)
		elseif k < 0.62 then
			return facing(s.lip + Vector3.new(math.sin(k * 90) * 0.08, 0, 0), s.mouth), "stand", "push", span(k, 0.35, 0.45)
		end
		local j = span(k, 0.62, 0.8)
		return facing(s.lip:Lerp(s.deep, j * j), s.mouth) * turn(-35 * j), "push", "dive", j
	end,
	-- in, a moment of quiet, and BANG
	fuse = function(k, s)
		if k < 0.3 then
			return facing(arc(s.from, s.deep, 11, k / 0.3), s.mouth), "runA", "tuck", k / 0.3
		elseif k < 0.68 then
			return CFrame.new(s.deep), "tuck"
		end
		local j = span(k, 0.68, 1)
		return CFrame.lookAlong(s.deep:Lerp(s.mouth + s.way * 60, j), s.way, Vector3.zAxis) * turn(-90), "dive"
	end,
	-- slowly under, waving
	sink = function(k, s)
		if k < 0.35 then
			return facing(arc(s.from, s.lip, 6, k / 0.35), s.mouth), "runA", "cheer", k / 0.35
		end
		local j = span(k, 0.35, 0.9)
		return CFrame.new(s.lip:Lerp(s.deep, j) + Vector3.new(0, math.sin(j * 14) * 0.3 * (1 - j), 0)) * CFrame.Angles(
			0,
			math.pi + j * 5,
			math.sin(j * 11) * 0.12
		),
			"cheer"
	end,
	-- lifted, turned, drawn in
	beam = function(k, s)
		local high = s.lip + Vector3.new(0, 5, 0) + (if s.up then Vector3.zero else s.way * 2)
		if k < 0.6 then
			local j = smooth(span(k, 0.1, 0.6))
			return CFrame.new(s.from:Lerp(high, j)) * CFrame.Angles(math.sin(j * 6) * 0.3, j * 9, 0), "stand", "cheer", span(k, 0.1, 0.25)
		end
		local j = span(k, 0.6, 0.85)
		return CFrame.new(high:Lerp(s.deep, j ^ 3)) * CFrame.Angles(0, 9 + j * 14, 0), "cheer", "dive", j
	end,
}

-- when it is gone (or, for the cannon, fired)
local GONE: { [string]: number } = {
	gulp = 0.76,
	step = 0.72,
	bounce = 0.82,
	dive = 0.76,
	run = 0.68,
	whirl = 0.82,
	slide = 0.74,
	press = 0.78,
	fuse = 0.68,
	sink = 0.86,
	beam = 0.84,
}

-- OUT OF THE GATE ------------------------------------------------------------------------------------------------------------------

-- `on` = where the hero lands
local LEAVES: { [string]: (number, Spots, Vector3) -> (CFrame, string, string?, number?) } = {
	spit = function(k, s, on)
		local j = span(k, 0.18, 0.78)
		return facing(arc(s.deep, on, 11, j), on + Vector3.zAxis) * turn(-720 * j), "tuck", "cheer", span(k, 0.6, 0.78)
	end,
	-- the lid opens a little, somebody looks out, and climbs down
	hatch = function(k, s, on)
		if k < 0.45 then
			local j = out(span(k, 0.12, 0.3))
			return facing(s.deep:Lerp(s.lip, j * 0.75), on) * CFrame.Angles(0, math.sin(k * 26) * 0.5, 0), "stand"
		end
		local j = span(k, 0.45, 0.85)
		return facing(arc(s.lip, on, 5, j), on + Vector3.zAxis), "tuck", "stand", j
	end,
	-- up, and down like a feather
	drift = function(k, s, on)
		if k < 0.3 then
			return CFrame.new(s.deep:Lerp(s.lip + Vector3.new(0, 9, 3), out(k / 0.3))) * CFrame.Angles(0, math.pi, 0), "hang"
		end
		local j = span(k, 0.3, 0.92)
		local sway = math.sin(j * 9) * (1 - j)
		return CFrame.new((s.lip + Vector3.new(0, 9, 3)):Lerp(on, j) + Vector3.new(sway * 4, 0, 0)) * CFrame.Angles(0, math.pi, sway * 0.5),
			"hang",
			"stand",
			span(k, 0.82, 0.92)
	end,
	-- carried by a jet, then a header into the arena
	fountain = function(k, s, on)
		local top = s.lip + Vector3.new(0, 8, 0)
		if k < 0.5 then
			local j = out(span(k, 0.1, 0.3))
			return CFrame.new(s.deep:Lerp(top, j) + Vector3.new(0, math.sin(k * 40) * 0.4, 0)) * CFrame.Angles(0, math.pi + k * 9, 0), "cheer"
		end
		local j = span(k, 0.5, 0.85)
		return facing(arc(top, on, 3, j), on + Vector3.zAxis) * turn(-360 * smooth(j)), "tuck", "stand", span(j, 0.7, 1)
	end,
	-- still on the ride (it is drawn under the hero)
	surf = function(k, s, on)
		local stop = on - Vector3.new(0, 0, 5) + Vector3.new(0, 0.6, 0)
		if k < 0.62 then
			local j = out(span(k, 0.1, 0.62))
			local high = if s.up then 7 else 1.5
			return facing(arc(s.deep, stop, high, j), on + Vector3.zAxis) * CFrame.Angles(0, 0, math.sin(k * 16) * 0.2), "surf"
		end
		local j = span(k, 0.62, 0.88)
		return facing(arc(stop, on, 4, j), on + Vector3.zAxis), "tuck", "stand", j
	end,
	pop = function(k, s, on)
		if k < 0.42 then
			local j = out(span(k, 0.1, 0.42))
			return CFrame.new(s.deep:Lerp(s.lip + Vector3.new(0, 13, 0), j)) * CFrame.Angles(0, math.pi, 0), "dive", "cheer", span(k, 0.3, 0.42)
		end
		local j = span(k, 0.42, 0.82)
		return facing((s.lip + Vector3.new(0, 13, 0)):Lerp(on, j * j), on + Vector3.zAxis) * turn(360 * j), "cheer", "stand", span(j, 0.8, 1)
	end,
	-- out like a spinning top that comes to rest
	unfold = function(k, s, on)
		local j = out(span(k, 0.12, 0.88))
		return CFrame.new(arc(s.deep, on, if s.up then 7 else 2.5, j)) * CFrame.Angles(0, math.pi + (1 - j) * 34, 0), "tuck", "stand", j
	end,
	beam = function(k, s, on)
		local high = s.lip + Vector3.new(0, 6, 5)
		if k < 0.35 then
			return CFrame.new(s.deep:Lerp(high, out(k / 0.35))) * CFrame.Angles(0, k * 20, 0), "cheer"
		end
		local j = smooth(span(k, 0.35, 0.9))
		return CFrame.new(high:Lerp(on, j)) * CFrame.Angles(0, math.pi + (1 - j) * 7, 0), "cheer", "stand", j
	end,
}
local LANDS: { [string]: number } = { spit = 0.78, hatch = 0.85, drift = 0.92, fountain = 0.85, surf = 0.88, pop = 0.82, unfold = 0.86, beam = 0.9 }

local function spotsOf(at: CFrame, facts: Shows.Facts): Spots
	local mouth = at * facts.mouth
	local way = if facts.up then Vector3.yAxis else at.LookVector
	-- in line with the mouth, which is not always in the middle
	local front = (if facts.up then at.Position else Vector3.new(mouth.X, at.Position.Y, at.Position.Z))
		+ at.LookVector * (if facts.up then 11 else 14)
		+ Vector3.new(0, 3, 0)
	return {
		from = front,
		mouth = mouth,
		way = way,
		lip = if facts.up then mouth + Vector3.new(0, 3.2, 0) else mouth + way * 2.5,
		deep = mouth - way * (if facts.up then 5.5 else 6),
		up = facts.up,
		radius = facts.radius,
	}
end

-- THE THREE SCENES ----------------------------------------------------------------------------------------------------------------------

local function gone(figure: Flight.Figure)
	for _, p in figure.parts do
		move(p, AWAY)
	end
end

local function enter(current: Plan, gate: Gates.Gate, at: CFrame)
	local show = gate.show
	local s = spotsOf(at, gate.facts)
	local way, when = ENTERS[show.enter], GONE[show.enter]
	local before = workspace.CurrentCamera.CFrame
	local side = if show.enter == "slide" or show.enter == "run" or show.enter == "step" then 15 else 9
	local swallowed = 0
	local high = Vector3.zero
	local last = when + LATE * (#heroes - 1)
	local long = math.max(1, last + 0.14)
	TripSound.into(show.enter, when, long, ENTER)
	play(current, ENTER * long, function(k, dt)
		k *= long
		TripSound.at(k)
		gate.spin += dt * (2 + k * 9)
		local swell, open = 1, 1
		for i, figure in heroes do
			local mine = k - (i - 1) * LATE
			if mine < when then
				if mine > -0.01 then
					local cf, pose, into, share = way(clamp(mine), s)
					place(figure, cf, pose, into, share)
					if i == 1 then
						high = high:Lerp(lift(s.mouth, cf.Position), math.min(dt * 12, 1))
					end
				else
					place(figure, facing(s.from + Vector3.new(i * 2, 0, 3), s.mouth), "stand")
				end
			elseif show.enter == "fuse" and mine < when + 0.3 then
				place(figure, way(clamp(mine), s))
			else
				gone(figure)
			end
			if mine >= when and swallowed < i then
				swallowed = i
				TripSound.gone(show.enter, i)
				splash(s.mouth, s.way, show, if show.enter == "fuse" then 34 else 20)
				Vfx.shake(if show.enter == "fuse" then 0.9 else 0.35, 0.3)
			end
			swell += 0.16 * math.exp(-((mine - when) / 0.06) ^ 2) -- a gulp per hero
		end
		if show.enter == "fuse" then
			swell -= 0.14 * span(k, 0.4, when) * (if k < when then 1 else 0)
		end
		if show.enter == "step" or show.enter == "gulp" or show.enter == "sink" then
			open = 1 - span(k, last + 0.02, last + 0.1) -- shut behind them
		end
		Gates.put(gate, at, open, swell)
		local push = smooth(span(k, 0, 0.35))
		local eye = s.mouth + Vector3.new(side * (1 - k * 0.5), if gate.facts.up then 15 - k * 3 else 7 - k * 2, 25 - k * 8)
		closeUp(eye + high * 0.6, s.mouth + Vector3.new(0, 1, 0) + high, 55 - span(k, last - 0.1, long) * 12, push, if k < 0.35 then before else nil)
		wipe(span(k, long - WIPE / ENTER, long) ^ 2)
	end)
end

type Tunnel = { rings: { { Part } }, props: { Prop }, rides: { Ride }, at: number }

local function buildTunnel(world: Worlds.World, show: Shows.Show): Tunnel
	local tunnel: Tunnel = { rings = {}, props = {}, rides = {}, at = 0 }
	local wide = 2 * WIDE * math.tan(math.pi / show.sides) * 1.03
	for i = 1, RINGS do
		local ring = {}
		for n = 1, show.sides do
			local glows = i % LIT == 0
			local panel = part(Enum.PartType.Block, if glows then show.glow elseif (i + n) % 2 == 0 then show.a else show.b, glows)
			panel.Size = Vector3.new(wide, 1, STEP * (if glows then 0.3 else 1.02))
			ring[n] = panel
		end
		tunnel.rings[i] = ring
	end
	local names = {}
	local prefix = `{world.kit}Prop`
	for name in Rigs.models do
		if string.sub(name, 1, #prefix) == prefix then
			table.insert(names, name)
		end
	end
	table.sort(names)
	for i = 1, if #names > 0 then PROPS else 0 do
		local data = Rigs.models[names[(i - 1) % #names + 1]].pieces.Body
		if data then
			local mesh = Models.piece(names[(i - 1) % #names + 1], "Body")
			local size = 5.5 / math.max(data.size.X, data.size.Y, data.size.Z)
			mesh.Size = data.size * size
			mesh.CanCollide, mesh.CanQuery, mesh.CanTouch, mesh.CastShadow = false, false, false, false
			mesh.Anchored = true
			mesh.Parent = stage
			table.insert(tunnel.props, { part = mesh, along = i / PROPS * RINGS * STEP, angle = i * 2.4, spin = i })
		end
	end
	local id = `Ride{world.id}`
	for _ = 1, if Rigs.models[id] then #heroes else 0 do
		local data = Rigs.models[id].pieces.Body
		local mesh = Models.piece(id, "Body")
		mesh.CanCollide, mesh.CanQuery, mesh.CanTouch = false, false, false
		mesh.Anchored = true
		mesh.Parent = stage
		table.insert(tunnel.rides, { part = mesh, center = CFrame.Angles(0, if BACKWARDS[world.id] then math.pi else 0, 0) * CFrame.new(data.center) })
	end
	return tunnel
end

-- the middle of the tunnel after `d` studs
local PATHS: { [string]: (number) -> (number, number) } = {
	drop = function(d)
		return math.sin(d / 60) * 5, -(d * 0.55) + math.sin(d / 40) * 6
	end,
	twist = function(d)
		return math.cos(d / 26) * 9, math.sin(d / 26) * 9
	end,
	waves = function(d)
		return math.sin(d / 70) * 6, math.sin(d / 24) * 11
	end,
	warp = function(d)
		return math.sin(d / 110) * 5, math.cos(d / 90) * 4
	end,
	bends = function(d)
		return math.sin(d / 28) * 17, math.sin(d / 60) * 4
	end,
	bumps = function(d)
		return math.sin(d / 80) * 5, math.abs(math.sin(d / 17)) * 7
	end,
}

local function drawTunnel(tunnel: Tunnel, base: Vector3, show: Shows.Show, facts: Shows.Facts, time: number)
	local path = PATHS[show.path]
	local d = tunnel.at
	local x0, y0 = path(d)
	local function middle(ahead: number): Vector3
		local x, y = path(d + ahead)
		return base + Vector3.new(x - x0, y - y0, -ahead)
	end
	local first = math.floor(d / STEP)
	for n = -2, RINGS - 3 do
		local number = first + n
		local ring = tunnel.rings[number % RINGS + 1]
		local ahead = number * STEP - d
		local at = CFrame.lookAt(middle(ahead), middle(ahead + 2)) * CFrame.Angles(0, 0, math.rad(show.turn * number) + math.pi / show.sides)
		local missing = show.gap > 0 and number % show.gap == 0
		for i, panel in ring do
			move(panel, if missing and i % 2 == 0 then AWAY else at * CFrame.Angles(0, 0, i / show.sides * math.pi * 2) * CFrame.new(0, -WIDE, 0))
		end
	end
	local long = RINGS * STEP
	for _, p in tunnel.props do
		local ahead = (p.along - d * PROP_PACE) % long - PROP_FIRST
		local at = CFrame.new(middle(ahead))
			* CFrame.Angles(0, 0, p.angle)
			* CFrame.new(0, WIDE * 0.68, 0)
			* CFrame.Angles(time * 1.7 + p.spin, time + p.spin, 0)
		move(p.part, at)
	end
	local lean = CFrame.lookAt(middle(0), middle(9)).Rotation
	local roll = (path(d + 10) - x0) * -0.05
	for i, figure in heroes do
		local seat = if i == 1 then CFrame.new(0, -4.5, 0) else CFrame.new(0, -4.5, 0) * SEATS[i - 1]
		local ahead = -seat.Z
		local wave = math.sin(time * 6 + i) * 0.35
		local under = CFrame.new(middle(ahead))
			* lean
			* CFrame.Angles(0, 0, roll)
			* CFrame.new(seat.X, seat.Y + wave, 0)
			* CFrame.Angles(math.sin(time * 5 + i) * 0.07, math.sin(time * 2.3 + i) * 0.22, 0)
		local ride = tunnel.rides[i]
		if ride then
			move(ride.part, under * ride.center)
		end
		if show.pose == "sit" then
			place(figure, under * CFrame.new(0, facts.seat + 1, 0), "sit")
		elseif show.pose == "hang" then
			place(figure, under * CFrame.new(0, facts.seat - 3.6, 0) * turn(math.sin(time * 4) * 12), "hang")
		else
			place(figure, under * CFrame.new(0, facts.seat + 2.6, 0) * CFrame.Angles(0, -0.6, 0), "surf")
		end
	end
	local eye = middle(-11) + Vector3.new(math.sin(time * 0.9) * 2.5, 1.5, 0)
	CameraRig.shot(CFrame.lookAt(eye, middle(14) - Vector3.new(0, 1.5, 0)) * CFrame.Angles(0, 0, roll * 0.5), middle(0), if show.path == "warp" then 84 else 72)
end

-- how many lights and props the crew has passed after `d` studs: each one is heard
local function passed(d: number): (number, number)
	return (d / STEP + 1) // LIT, (d * PROP_PACE + PROP_FIRST) // (RINGS * STEP / PROPS)
end

local function ride(current: Plan, tunnel: Tunnel, show: Shows.Show, facts: Shows.Facts)
	local base = current.origin + FAR
	local time = 0
	local lights, props = passed(tunnel.at)
	local function part2(dt: number)
		time += dt
		tunnel.at += FAST * (if show.path == "warp" then 1.5 else 1) * dt
		local light, prop = passed(tunnel.at)
		TripSound.tunnel(show.path)
		if light > lights then
			TripSound.ring(show.path, light)
		end
		local flew = tunnel.props[(prop - 1) % PROPS + 1]
		if flew and prop > props and prop % 2 == 0 then -- every second one is enough
			TripSound.pass(-math.sin(flew.angle))
		end
		lights, props = light, prop
		drawTunnel(tunnel, base, show, facts, time)
	end
	play(current, WIPE, function(k, dt)
		part2(dt)
		wipe((1 - k) ^ 2)
	end)
	current.leave()
	local began = os.clock()
	play(current, RIDE - 2 * WIPE, function(_, dt)
		part2(dt)
	end)
	while not arenaReady and os.clock() - began < LONGEST do
		play(current, 0.1, function(_, dt)
			part2(dt)
		end)
	end
	TripSound.rise()
	play(current, WIPE, function(k, dt)
		part2(dt)
		wipe(k ^ 2)
	end)
end

local function clearTunnel(tunnel: Tunnel)
	for _, ring in tunnel.rings do
		for _, p in ring do
			p:Destroy()
		end
	end
	for _, p in tunnel.props do
		p.part:Destroy()
	end
end

-- the picture of the run: over the player, like CameraRig.follow
local function resting(spot: Vector3): (CFrame, Vector3)
	local pitch, distance = CameraRig.rest(true)
	local target = Vector3.new(spot.X, spot.Y, spot.Z)
	return CFrame.new(target) * CFrame.Angles(-math.rad(pitch), 0, 0) * CFrame.new(0, 0, distance), target
end

local function leave(current: Plan, gate: Gates.Gate, tunnel: Tunnel)
	local G, show = GameConfig.Gate, gate.show
	local at = Gates.turned(current.origin.X + G.Exit.x, current.origin.Y, current.origin.Z + G.Exit.z)
	local s = spotsOf(at, gate.facts)
	local way, when = LEAVES[show.leave], LANDS[show.leave]
	local column = if show.leave == "fountain" or show.leave == "beam" then part(Enum.PartType.Cylinder, show.glow, true) else nil
	if column and show.leave == "beam" then
		column.Transparency = 0.82
	end
	current.arrive()
	Gates.put(gate, at, 0, 1)
	local rest, target = resting(current.spot)
	local fov = CameraRig.fov(true)
	local out1, down = false, 0
	local rise = Vector3.zero
	local long = 1 + LATE * (#heroes - 1)
	TripSound.out(show.leave, when)
	play(current, LEAVE * long, function(k, dt)
		k *= long
		TripSound.at(k)
		gate.spin += dt * 8
		local swell = 1 - 0.13 * span(k, 0, 0.12) + 0.3 * span(k, 0.12, 0.17) - 0.17 * span(k, 0.17, 0.34)
		Gates.put(gate, at, out(span(k, 0.06, if show.leave == "hatch" then 0.4 else 0.16)), swell)
		if not out1 and k > 0.14 then
			out1 = true
			TripSound.burst(show.leave)
			splash(s.mouth, s.way, show, 26)
			Vfx.shake(0.5, 0.3)
		end
		for i, figure in heroes do
			local mine = k - (i - 1) * LATE
			local on = current.spot + Vector3.new(if i == 1 then 0 else (i // 2) * (if i % 2 == 0 then -5 else 5), -0.5, 0)
			if mine > 0.05 then
				local cf, pose, into, share = way(clamp(mine), s, on)
				place(figure, cf, pose, into, share)
				if i == 1 then
					rise = rise:Lerp(lift(s.mouth, cf.Position), math.min(dt * 12, 1))
				end
				local r = tunnel.rides[i]
				if r and show.leave == "surf" then
					if mine < 0.62 then
						move(r.part, cf * CFrame.new(0, -2.8 - gate.facts.seat, 0) * r.center)
					elseif mine > 0.75 then
						move(r.part, AWAY)
					end
				elseif r then
					move(r.part, AWAY)
				end
				if column and i == 1 then
					local high = math.max(cf.Position.Y - 2 - current.origin.Y, 0.1)
					local thick = if show.leave == "beam" then 5.5 * (1 - span(k, 0.85, 1)) else gate.facts.radius * 1.1 * (1 - span(k, 0.5, 0.65))
					column.Size = Vector3.new(if show.leave == "beam" then 60 else high, math.max(thick, 0.05), math.max(thick, 0.05))
					local x, z = if show.leave == "beam" then cf.Position.X else s.mouth.X, if show.leave == "beam" then cf.Position.Z else s.mouth.Z
					move(column, if thick > 0.05 then CFrame.new(x, current.origin.Y + column.Size.X / 2, z) * turn(0, 0, 90) else AWAY)
				end
			else
				gone(figure)
				if tunnel.rides[i] then
					move(tunnel.rides[i].part, AWAY)
				end
			end
			if mine >= when and down < i then
				down = i
				TripSound.landed(i)
				Vfx.ring(on - Vector3.new(0, 2.3, 0), 7, show.glow, 0.35)
				Vfx.shake(0.35, 0.2)
			end
		end
		local close = CFrame.lookAt(s.mouth + Vector3.new(-8, 8 + k * 5, 22 + k * 8) + rise * 0.6, s.mouth + Vector3.new(0, 2, k * 7) + rise)
		local back = smooth(span(k, 0.6, long))
		CameraRig.shot(close:Lerp(rest, back), target, 55 + (fov - 55) * back)
		wipe((1 - span(k, 0, WIPE / LEAVE)) ^ 2)
	end)
	landed = true
	TripSound.closed()
	play(current, SETTLE, function(k)
		for i, figure in heroes do
			if i == 1 then
				gone(figure) -- the real one stands there now
			end
		end
		Gates.put(gate, at * CFrame.new(0, -22 * k * k, 0), 1 - k, 1) -- the way back is closed
		CameraRig.shot(rest, target, fov)
	end)
end

-- START AND END ----------------------------------------------------------------------------------------------------------------------------

local function finish()
	local current = plan
	if not current then
		return
	end
	plan, thread = nil, nil
	SectorTrip.active = false
	Bus.fire("Trip", false)
	TripSound.over()
	skipContext.Enabled = false
	GuiService.TouchControlsEnabled = true
	screen.Enabled, hint.Visible, card.Visible = false, false, false
	table.clear(heroes)
	table.clear(bits)
	table.clear(moveParts)
	table.clear(moveFrames)
	Gates.clear()
	if stage then
		stage:Destroy()
		stage = nil
	end
	workspace.CurrentCamera.FieldOfView = CameraRig.fov(true)
	landed = true
	hold(current)
end

local function journey(current: Plan)
	local world = Worlds.list[current.world]
	local folder = Instance.new("Folder")
	folder.Name = "SectorTrip"
	folder.Parent = workspace
	stage = folder
	local at = Gates.at or Gates.turned(current.spot.X, current.origin.Y, current.spot.Z - 14)
	local gate = Gates.make(world.id, folder)
	Gates.put(gate, at, 1)
	Gates.clear()
	for _, who in { player, table.unpack(current.crew) } do
		local figure = if #heroes < 4 then Flight.double(who, folder, POSES) else nil
		if figure then
			table.insert(heroes, figure)
		end
	end
	for i = 1, BITS * 3 do
		local ball = part(Enum.PartType.Ball, gate.show.glow, i % 3 == 0)
		bits[i] = { part = ball, at = Vector3.zero, speed = Vector3.zero, left = 0, size = 1 }
	end
	nextBit = 0
	cover.BackgroundColor3 = gate.show.b
	local tunnel = buildTunnel(world, gate.show)
	enter(current, gate, at)
	Gates.put(gate, AWAY, 0)
	ride(current, tunnel, gate.show, gate.facts)
	clearTunnel(tunnel)
	leave(current, gate, tunnel)
end

function SectorTrip.skip()
	if canSkip and not hurry then
		hurry = true
		TripSound.hurry()
		hint.Visible = false
	end
end

-- the new arena stands
function SectorTrip.ready()
	arenaReady = true
end

-- called off
function SectorTrip.stop()
	local running = thread
	thread = nil
	if running then
		pcall(task.cancel, running)
	end
	finish()
end

function SectorTrip.begin(new: Plan)
	SectorTrip.stop()
	plan = new
	SectorTrip.active = true
	Bus.fire("Trip", true)
	arenaReady, hurry, canSkip, landed = false, false, false, false
	screen.Enabled = true
	wipe(0)
	fillCard(new)
	skipContext.Enabled = true
	GuiService.TouchControlsEnabled = false
	task.delay(SKIP_AFTER, function()
		if plan == new then
			canSkip = true
			hint.Visible = true
		end
	end)
	thread = task.spawn(function()
		local ok, problem = pcall(journey, new)
		if plan ~= new then
			return
		end
		if not ok then
			warn(`[SectorTrip] {problem}`)
			new.leave() -- does nothing the second time
			while plan == new and not arenaReady do
				task.wait()
			end
			new.arrive()
		end
		finish()
	end)
	if plan ~= new then
		thread = nil
	end
end

-- Studio only: the attribute TripTest = 1 to 30 on the player plays that planet's film in an empty place, for looking at it from the hub
local function watchTest()
	if not RunService:IsStudio() then
		return
	end
	player:GetAttributeChangedSignal("TripTest"):Connect(function()
		local world = player:GetAttribute("TripTest")
		if typeof(world) ~= "number" or not Worlds.list[world] then
			return
		end
		local origin = Vector3.new(4000, 200, 4000)
		local floor = Instance.new("Part")
		floor.Anchored = true
		floor.Size = Vector3.new(500, 2, 500)
		floor.Position = origin - Vector3.new(0, 1, 0)
		floor.Color = Worlds.list[world].sky.ground
		floor.Parent = workspace
		CameraRig.director = function() end
		SectorTrip.begin({
			world = world,
			origin = origin,
			spot = origin + Vector3.new(0, 3.5, 26),
			crew = {},
			sector = 2 + world % 4,
			level = Worlds.level(math.min(world, Worlds.COUNT)),
			need = 150,
			leave = SectorTrip.ready,
			arrive = function() end,
		})
		while SectorTrip.active do
			task.wait()
		end
		floor:Destroy()
		CameraRig.director = nil
		player:SetAttribute("TripTest", nil)
	end)
end

function SectorTrip.init()
	watchTest()
	screen = UI.root("SectorTrip", 91, Enum.ScreenInsets.None)
	UI.atLeast(screen, 1000)
	screen.Enabled = false
	local tap = UI.new(
		"TextButton",
		{ Name = "Skip", Text = "", BackgroundTransparency = 1, Size = UDim2.new(1, 600, 1, 600), AutoButtonColor = false, Selectable = false, Parent = screen }
	)
	tap.Activated:Connect(SectorTrip.skip)
	cover = UI.new("Frame", {
		Name = "Cover",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		BorderSizePixel = 0,
		Visible = false,
		Parent = screen,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(1, 0) }) })
	hint = UI.label({
		TextSize = 22,
		Role = "title",
		Stroke = 4,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -18),
		Size = UDim2.fromOffset(300, 30),
		Visible = false,
		ZIndex = 5,
		Parent = screen,
	})
	card = UI.new("Frame", {
		Name = "Next",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 64),
		Size = UDim2.fromOffset(560, 190),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 5,
		Parent = screen,
	})
	cardTitle = UI.label({ TextSize = 46, Role = "title", Stroke = 5, Size = UDim2.new(1, 0, 0, 50), ZIndex = 5, Parent = card })
	cardWords = UI.label({
		TextSize = 26,
		Role = "title",
		Stroke = 4,
		Color = UI.Colors.Yellow,
		Position = UDim2.fromOffset(0, 52),
		Size = UDim2.new(1, 0, 0, 30),
		ZIndex = 5,
		Parent = card,
	})
	for i = 1, Sectors.COUNT do
		local pip = UI.new("Frame", {
			Size = UDim2.fromOffset(40, 12),
			BorderSizePixel = 0,
			ZIndex = 5,
			Parent = card,
		})
		UI.new("UICorner", { CornerRadius = UDim.new(0, 6), Parent = pip })
		UI.new("UIStroke", { Color = UI.Colors.Line, Thickness = 3, Parent = pip })
		pips[i] = pip
	end
	cardBar = UI.bar({
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 114),
		Size = UDim2.fromOffset(300, 30),
		Color = UI.Colors.Teal,
		TextSize = 22,
		Value = 0,
		ZIndex = 5,
		Parent = card,
	})
	cardPrize = UI.label({
		TextSize = 26,
		Role = "title",
		Stroke = 4,
		Position = UDim2.fromOffset(0, 154),
		Size = UDim2.new(1, 0, 0, 32),
		ZIndex = 5,
		Parent = card,
	})
	skipContext = UI.new("InputContext", { Name = "SectorTrip", Priority = 3500, Sink = true, Enabled = false })
	local action = UI.new("InputAction", { Name = "Skip", Type = Enum.InputActionType.Bool, Parent = skipContext })
	for _, key in { Enum.KeyCode.Space, Enum.KeyCode.Return, Enum.KeyCode.ButtonA } do
		UI.new("InputBinding", { Name = key.Name, KeyCode = key, Parent = action })
	end
	action.Pressed:Connect(SectorTrip.skip)
	skipContext.Parent = ReplicatedStorage
	Input.onMode(function(mode)
		hint.Text = if mode == "Touch" then "TAP TO SKIP" elseif mode == "Gamepad" then `{Input.glyph("Confirm")} TO SKIP` else "SPACE TO SKIP"
	end)
end

-- loads the planet's gate and ride before they are needed
function SectorTrip.fetch(world: number)
	local id = Worlds.list[world].id
	task.spawn(function()
		local meshes = {}
		for _, name in { `Gate{id}`, `Ride{id}` } do
			local rig = Rigs.models[name]
			for piece in if rig then rig.pieces else {} do
				table.insert(meshes, Models.piece(name, piece))
			end
		end
		ContentProvider:PreloadAsync(meshes)
	end)
end

return SectorTrip
