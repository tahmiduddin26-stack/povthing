--!strict
-- The effects of the game: goo pops, rings, beams, warnings on the floor, camera shake, screen flashes and the light.
-- The big moments are built on top of it: client/Ults (ultimates) and client/Moments (slam, bosses, level up, surge).
-- Nothing is created per shot or per kill: emitters, flat pictures, shapes, chunks and beams come from pools.
-- Listens to the Bus itself. Other code may call the helpers further down (muzzle, explosion, telegraphCircle, ...).

local GuiService = game:GetService("GuiService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Bus = require(script.Parent.Bus)
local FxKit = require(script.Parent.FxKit)
local Glow = require(script.Parent.Glow)
local Heat = require(script.Parent.Heat)
local Pieces = require(script.Parent.Pieces)
local State = require(script.Parent.State)
local Timeline = require(script.Parent.Timeline)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Vfx = {}
Vfx.killStyle = nil :: ((middle: Vector3, floor: Vector3) -> ())? -- the bought kill effect, set by client/KillFx

local T = GameConfig.Assets
local rgb = Color3.fromHex
local WHITE = Color3.new(1, 1, 1)
local RED = rgb("FF1430")
local GOLD = rgb("FFD23F")
local ICE = rgb("8FE3FF")
local DUST = rgb("E8D8BC")
local PARTY = { rgb("FF5078"), rgb("FFC828"), rgb("50DC78"), rgb("50B4FF"), rgb("BE6EFF"), rgb("FF8C32") }
local PARKED = CFrame.new(0, 9000, 0)
local UPRIGHT = CFrame.Angles(0, 0, math.rad(90)) -- cylinders lie on their side by default
local UP = Vector3.yAxis

local rng = Random.new()
local folder = Instance.new("Folder")
folder.Name = "Vfx"
local started = false
local fxNow = 0 -- the clock of the small effects. It runs slower for a moment when a boss falls
local slowRate, slowUntil = 1, 0

---------------------------------------------------------------------------
-- quality: 1 phone in trouble, 2 normal, 3 everything
---------------------------------------------------------------------------

local COUNT = { 0.4, 0.7, 1 }
local CHUNKS = { 24, 60, 110 }
local KILLS_PER_TENTH = { 4, 8, 14 } -- full pops, the rest only get the cheap one
local KILLS_AT_ALL = 3 -- times that many: beyond it only the body bursts
local SPLAT_STAYS = { 0.6, 1.4, 2.4 } -- seconds a kill stays on the floor
local quality = 2
local ceiling = 2
local frameTime = 1 / 60
-- it goes down soon after the frames get slow, and up again only after a long calm, or it would swing to and fro
local CHECK = 0.5 -- seconds between two looks at the frame time
local SLOW, CALM = 1 / 38, 1 / 52 -- seconds per frame
local SLOW_CHECKS, CALM_CHECKS = 2, 16 -- in a row
local HITCH = 0.1 -- a single long frame counts as this much

local function readCeiling(): number
	local saved = 0
	pcall(function()
		saved = (UserSettings() :: any).GameSettings.SavedQualityLevel.Value
	end)
	if saved == 0 then -- automatic
		return if UserInputService.PreferredInput == Enum.PreferredInput.Touch then 2 else 3
	end
	return if saved <= 3 then 1 elseif saved <= 6 then 2 else 3
end

local function watchQuality()
	local slow, calm = 0, 0
	while true do
		task.wait(CHECK)
		ceiling = readCeiling()
		slow = if frameTime > SLOW then slow + 1 else 0
		calm = if frameTime < CALM then calm + 1 else 0
		if slow >= SLOW_CHECKS then
			quality, slow = math.max(1, quality - 1), 0
		elseif calm >= CALM_CHECKS then
			quality, calm = quality + 1, 0
		end
		quality = math.min(quality, ceiling)
	end
end

-- 1 to 3. Other players' big effects are drawn one step simpler
function Vfx.quality(mine: boolean?): number
	return if mine == false then math.max(quality - 1, 1) else quality
end

-- LESS FLASHING is switched on
function Vfx.calm(): boolean
	local settings = State.profile and State.profile.settings
	return settings ~= nil and settings.flash == false or GuiService.ReducedMotionEnabled
end

local function some(count: number): number
	return math.max(1, math.round(count * COUNT[quality]))
end

---------------------------------------------------------------------------
-- particles: a few emitters of each kind, moved to where they are needed and told to emit
---------------------------------------------------------------------------

type Kind = {
	texture: string,
	copies: number,
	life: { number },
	size: { number }, -- through its life, times the size asked for
	clear: { number }, -- transparency through its life
	speed: { number }?, -- times the size asked for
	spread: number?,
	drag: number?,
	fall: number?,
	light: number?,
	spin: number?,
	book: boolean?,
	upright: boolean?, -- keeps its foot down
	spare: string?, -- the kind that stands in until its picture is loaded. Such pictures are not asked for earlier
}
type Source = { seat: Attachment, emitter: ParticleEmitter }

local KINDS: { [string]: Kind } = {
	Burst = { texture = T.Burst, copies = 14, life = { 0.42, 0.42 }, size = { 1, 1.25 }, clear = { 0, 0 }, light = 0.3, book = true },
	Goo = { texture = T.Splat, copies = 14, life = { 0.4, 0.4 }, size = { 0.9, 1.15 }, clear = { 0, 0.1 }, light = 0.1, book = true },
	Drops = {
		texture = T.Glow,
		copies = 12,
		life = { 0.3, 0.5 },
		size = { 0.34, 0.26, 0 },
		clear = { 0, 0 },
		speed = { 2.4, 5 },
		spread = 70,
		fall = 60,
		light = 0.25,
	},
	Spark = {
		texture = T.Sparkle,
		copies = 14,
		life = { 0.18, 0.34 },
		size = { 0.5, 0 },
		clear = { 0, 0 },
		speed = { 4, 9 },
		spread = 180,
		drag = 6,
		light = 0.6,
		spin = 200,
	},
	Stars = {
		texture = T.Star,
		copies = 5,
		life = { 0.4, 0.6 },
		size = { 0.35, 0.42, 0 },
		clear = { 0, 0 },
		speed = { 3, 6 },
		spread = 180,
		drag = 4,
		light = 0.5,
		spin = 240,
	},
	Smoke = {
		texture = T.Smoke,
		copies = 10,
		life = { 0.35, 0.55 },
		size = { 0.35, 0.8, 1 },
		clear = { 0.25, 0.5, 1 },
		speed = { 0.9, 2 },
		spread = 80,
		drag = 4,
		light = 0.35,
		spin = 60,
	},
	Glow = { texture = T.Glow, copies = 14, life = { 0.14, 0.16 }, size = { 1, 0.5 }, clear = { 0.1, 1 }, light = 0.5 },
	Rays = { texture = T.Rays, copies = 5, life = { 0.45, 0.5 }, size = { 0.4, 1, 1.1 }, clear = { 0.1, 0.3, 1 }, light = 0.6, spin = 80 },
	Flare = { texture = T.Flare, copies = 6, life = { 0.1, 0.12 }, size = { 1, 0.4 }, clear = { 0, 0.4 }, light = 1 },
	Hearts = { texture = T.Heart, copies = 3, life = { 0.5, 0.6 }, size = { 0.3, 0.45, 0 }, clear = { 0, 0 }, speed = { 2, 4 }, spread = 50, light = 0.2 },
	Coins = {
		texture = T.Coin,
		copies = 3,
		life = { 0.4, 0.6 },
		size = { 0.3, 0.3, 0 },
		clear = { 0, 0 },
		speed = { 4, 7 },
		spread = 60,
		fall = 70,
		light = 0.2,
		spin = 180,
	},
	-- the effects kit
	FxGoo = { texture = T.FxGoo, copies = 6, life = { 0.5, 0.5 }, size = { 1, 1.1 }, clear = { 0, 0 }, light = 0, book = true, spare = "Goo" },
	FxBoom = { texture = T.FxBoom, copies = 10, life = { 0.5, 0.55 }, size = { 1, 1.12 }, clear = { 0, 0 }, light = 0, book = true, spare = "Burst" },
	FxPuff = { texture = T.FxPuff, copies = 8, life = { 0.6, 0.75 }, size = { 1, 1.2 }, clear = { 0, 0 }, light = 0, book = true, spin = 25, spare = "Smoke" },
	FxArc = { texture = T.FxArc, copies = 12, life = { 0.38, 0.45 }, size = { 1, 1.05 }, clear = { 0, 0 }, light = 0.6, book = true, spare = "Flare" },
	FxFrost = { texture = T.FxFrost, copies = 5, life = { 0.8, 0.85 }, size = { 1, 1.06 }, clear = { 0, 0 }, light = 0.4, book = true, spare = "Rays" },
	FxFire = {
		texture = T.FxFire,
		copies = 12,
		life = { 0.45, 0.6 },
		size = { 1, 1.1 },
		clear = { 0, 0 },
		light = 0.4,
		book = true,
		upright = true,
		spare = "Glow",
	},
	FxImpact = { texture = T.FxImpact, copies = 12, life = { 0.3, 0.32 }, size = { 1, 1.15 }, clear = { 0, 0 }, light = 0.6, book = true, spare = "Flare" },
	FxSwirl = { texture = T.FxSwirl, copies = 4, life = { 0.5, 0.55 }, size = { 1, 1.1 }, clear = { 0, 0 }, light = 0.4, book = true, spare = "Rays" },
}

local base = Instance.new("Part")
base.Name = "Sources"
base.Anchored = true
base.CanCollide, base.CanQuery, base.CanTouch, base.CastShadow = false, false, false, false
base.Transparency = 1
base.Size = Vector3.one * 0.1
base.CFrame = CFrame.identity
base.Parent = folder

local sources: { [string]: { Source } } = {}
local sourceTurn: { [string]: number } = {}
local sizes: { [string]: { [number]: NumberSequence } } = {}

local function sequence(values: { number }, scale: number): NumberSequence
	local points = {}
	for i, value in values do
		table.insert(points, NumberSequenceKeypoint.new((i - 1) / (#values - 1), value * scale))
	end
	return NumberSequence.new(points)
end

local function newSource(kind: Kind): Source
	local seat = Instance.new("Attachment")
	seat.Parent = base
	local e = Instance.new("ParticleEmitter")
	e.Enabled = false
	e.Rate = 0
	e.Texture = if kind.spare then "" else kind.texture
	e.Lifetime = NumberRange.new(kind.life[1], kind.life[2])
	e.Transparency = sequence(kind.clear, 1)
	e.Speed = NumberRange.new(0)
	e.SpreadAngle = Vector2.one * (kind.spread or 0)
	e.EmissionDirection = Enum.NormalId.Top
	e.Drag = kind.drag or 0
	e.Acceleration = UP * -(kind.fall or 0)
	e.LightEmission = kind.light or 0
	e.LightInfluence = 0
	e.ZOffset = if kind.speed then 1 else 14 -- the big pictures would sink into the floor otherwise
	if kind.book then
		e.FlipbookLayout = Enum.ParticleFlipbookLayout.Grid4x4
		e.FlipbookMode = Enum.ParticleFlipbookMode.OneShot
	end
	e.Rotation = if kind.upright then NumberRange.new(-12, 12) else NumberRange.new(0, 360)
	if kind.spin then
		e.RotSpeed = NumberRange.new(-kind.spin, kind.spin)
	end
	e.Parent = seat
	return { seat = seat, emitter = e }
end

local function emit(name: string, position: Vector3, color: Color3, size: number, count: number)
	local spare = KINDS[name] and KINDS[name].spare
	if spare and not FxKit.ready(KINDS[name].texture) then
		name = spare
	end
	local list = sources[name]
	if not list then
		return
	end
	local turn = sourceTurn[name] % #list + 1
	sourceTurn[name] = turn
	local source, kind = list[turn], KINDS[name]
	local step = math.max(0.5, math.round(size * 2) / 2)
	local curve = sizes[name][step]
	if not curve then
		curve = sequence(kind.size, step)
		sizes[name][step] = curve
	end
	local e = source.emitter
	if e.Texture == "" then
		e.Texture = kind.texture
	end
	source.seat.WorldPosition = position
	e.Size = curve
	e.Color = ColorSequence.new(color)
	if kind.speed then
		e.Speed = NumberRange.new(kind.speed[1] * step, kind.speed[2] * step)
	end
	e:Emit(count)
end

---------------------------------------------------------------------------
-- shapes: flat pictures on the floor, discs, balls and boxes that grow and go away
---------------------------------------------------------------------------

type Mode = "grow" | "hold" | "fill"
type Shape = {
	part: BasePart,
	decal: Decal?,
	sheet: Texture?, -- one picture of a flipbook, instead of a decal
	live: boolean,
	mode: Mode,
	born: number,
	life: number,
	size0: Vector3,
	size1: Vector3,
	clear0: number,
	clear1: number,
	turn: CFrame,
	from: Vector3,
	to: Vector3,
	fade: number, -- hold: seconds to appear and to shrink away
	warns: boolean, -- keeps real time, whatever the other effects do
	rests: boolean, -- lies there at full size, nothing to write
}
type ShapeKind = { copies: number, texture: string?, sheet: boolean?, shape: Enum.PartType?, neon: boolean? }

local SHAPES: { [string]: ShapeKind } = {
	Wave = { copies = 22, texture = T.Shockwave },
	Ring = { copies = 14, texture = T.Ring },
	Shine = { copies = 5, texture = T.Rays },
	Splat = { copies = 44, texture = T.Splat, sheet = true },
	Disc = { copies = 10, shape = Enum.PartType.Cylinder, neon = true },
	Puddle = { copies = 16, shape = Enum.PartType.Cylinder },
	Ball = { copies = 8, shape = Enum.PartType.Ball, neon = true },
	Box = { copies = 40, neon = true },
	-- warnings have their own, so a big fight can never use them up
	WarnDisc = { copies = 48, shape = Enum.PartType.Cylinder, neon = true },
	WarnRing = { copies = 24, texture = T.Shockwave },
	WarnBox = { copies = 48, neon = true },
}

local shapes: { [string]: { Shape } } = {}
local shapeTurn: { [string]: number } = {}
local live: { Shape } = {}

local function plainPart(name: string): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Material = Enum.Material.SmoothPlastic
	p.CFrame = PARKED
	return p
end

local function newShape(name: string, kind: ShapeKind): Shape
	local p = plainPart(name)
	p.Shape = kind.shape or Enum.PartType.Block
	p.Material = if kind.neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
	local decal: Decal?, sheet: Texture? = nil, nil
	if kind.texture then
		p.Transparency = 1
		local d: Decal = if kind.sheet then Instance.new("Texture") else Instance.new("Decal")
		d.Texture = kind.texture
		d.Face = Enum.NormalId.Top
		d.Parent = p
		decal = d
		sheet = if d:IsA("Texture") then d else nil
	end
	p.Parent = folder
	return {
		part = p,
		decal = decal,
		sheet = sheet,
		live = false,
		mode = "grow",
		born = 0,
		life = 0,
		size0 = Vector3.one,
		size1 = Vector3.one,
		clear0 = 0,
		clear1 = 1,
		turn = CFrame.identity,
		from = Vector3.zero,
		to = Vector3.zero,
		fade = 0.1,
		warns = string.sub(name, 1, 4) == "Warn",
		rests = false,
	}
end

local function setClear(shape: Shape, clear: number)
	local surface: any = shape.decal or shape.part
	surface.Transparency = clear
end

local function resize(shape: Shape, size: Vector3)
	shape.part.Size = size
	local sheet = shape.sheet
	if sheet then -- shows the seventh of the sixteen pictures, the full splat
		sheet.StudsPerTileU, sheet.StudsPerTileV = size.X * 4, size.Z * 4
		sheet.OffsetStudsU, sheet.OffsetStudsV = size.X * 2, size.Z
	end
end

local function updateShape(shape: Shape, now: number): boolean
	local age = now - shape.born
	if age >= shape.life then
		return false
	end
	local t = math.max(0, age / shape.life)
	local size, clear = shape.size1, shape.clear0
	if shape.mode == "grow" then
		local eased = 1 - (1 - t) ^ 3
		size = shape.size0:Lerp(shape.size1, eased)
		clear = shape.clear0 + (shape.clear1 - shape.clear0) * t * t
		t = eased
	elseif shape.mode == "fill" then
		size = shape.size0:Lerp(shape.size1, t)
	else
		local into = math.clamp(age / (shape.fade * 0.5), 0, 1)
		local out = math.clamp((shape.life - age) / shape.fade, 0, 1)
		local open = math.min(into, out)
		if open >= 1 and shape.rests then
			return true
		end
		shape.rests = open >= 1 and shape.from == shape.to
		size = shape.size0:Lerp(shape.size1, open)
	end
	resize(shape, size)
	setClear(shape, clear)
	shape.part.CFrame = shape.turn + shape.from:Lerp(shape.to, t)
	return true
end

local function takeShape(name: string, color: Color3, life: number, mode: Mode): Shape?
	local list = shapes[name]
	if not list then
		return nil
	end
	local turn = shapeTurn[name] % #list + 1
	shapeTurn[name] = turn
	local shape = list[turn]
	shape.mode, shape.life, shape.born = mode, life, if shape.warns then os.clock() else fxNow
	if shape.decal then
		shape.decal.Color3 = color
	else
		shape.part.Color = color
	end
	if not shape.live then
		shape.live = true
		table.insert(live, shape)
	end
	return shape
end

local function showShape(shape: Shape, size0: Vector3, size1: Vector3, clear0: number, clear1: number, turn: CFrame, from: Vector3, to: Vector3?)
	shape.size0, shape.size1 = size0, size1
	shape.clear0, shape.clear1 = clear0, clear1
	shape.turn, shape.from, shape.to = turn.Rotation, from, to or from
	shape.rests = false
	updateShape(shape, shape.born)
end

local lift = 0 -- neighbours lie at slightly different heights, so they never flicker
local function onFloor(position: Vector3): Vector3
	lift = (lift + 1) % 16
	return position + UP * (0.08 + lift * 0.012)
end

local function flat(diameter: number): Vector3
	return Vector3.new(diameter, 0.05, diameter)
end

local function disc(diameter: number, height: number): Vector3
	return Vector3.new(height, diameter, diameter)
end

-- a picture lying on the floor that grows and fades
local function wave(name: string, position: Vector3, color: Color3, from: number, to: number, life: number)
	local shape = takeShape(name, color, life, "grow")
	if shape then
		showShape(shape, flat(from * 2), flat(to * 2), 0, 1, CFrame.Angles(0, rng:NextNumber(0, 6), 0), onFloor(position))
	end
end

local function ball(position: Vector3, color: Color3, from: number, to: number, life: number, clear: number)
	local shape = takeShape("Ball", color, life, "grow")
	if shape then
		showShape(shape, Vector3.one * from * 2, Vector3.one * to * 2, clear, 1, CFrame.identity, position)
	end
end

local function column(position: Vector3, color: Color3, radius: number, height: number, life: number)
	local shape = takeShape("Disc", color, life, "grow")
	if shape then
		showShape(
			shape,
			disc(radius * 2, height * 0.3),
			disc(radius * 0.5, height),
			0.25,
			1,
			UPRIGHT,
			position + UP * height * 0.15,
			position + UP * height * 0.5
		)
	end
end

local function splat(position: Vector3, color: Color3, radius: number, stays: number?)
	local shape = takeShape("Splat", color, stays or 0.6, "hold")
	if shape then
		shape.fade = 0.32
		showShape(shape, flat(0.2), flat(radius * 2), 0.05, 0.05, CFrame.Angles(0, rng:NextNumber(0, 6), 0), onFloor(position))
	end
end

---------------------------------------------------------------------------
-- chunks: little pieces that fly, bounce once and shrink away. Confetti floats.
---------------------------------------------------------------------------

type Chunk = { part: Part, velocity: Vector3, spin: Vector3, born: number, life: number, size: Vector3, floor: number, floats: boolean, live: boolean }

local chunks: { Chunk } = {}
local flying: { Chunk } = {}
local chunkTurn = 0

local function newChunk(index: number): Chunk
	local p = plainPart("Chunk")
	p.Shape = if index % 3 == 0 then Enum.PartType.Block else Enum.PartType.Ball
	p.Size = Vector3.one * 0.6
	p.Parent = folder
	return { part = p, velocity = Vector3.zero, spin = Vector3.zero, born = 0, life = 0, size = Vector3.one, floor = 0, floats = false, live = false }
end

local function throwChunk(position: Vector3, color: Color3, size: Vector3, velocity: Vector3, life: number, floor: number, floats: boolean)
	if #chunks == 0 then
		return
	end
	chunkTurn = chunkTurn % math.min(#chunks, CHUNKS[quality]) + 1
	local chunk = chunks[chunkTurn]
	chunk.velocity, chunk.life, chunk.floor, chunk.floats, chunk.size = velocity, life, floor, floats, size
	chunk.spin = Vector3.new(rng:NextNumber(-9, 9), rng:NextNumber(-9, 9), rng:NextNumber(-9, 9))
	chunk.born = fxNow
	chunk.part.Color = color
	chunk.part.Size = size
	chunk.part.CFrame = CFrame.new(position) * CFrame.Angles(rng:NextNumber(0, 6), rng:NextNumber(0, 6), 0)
	if not chunk.live then
		chunk.live = true
		table.insert(flying, chunk)
	end
end

-- exact: the caller has already thought of the quality. push: they fly more to that side
local function chunkBurst(position: Vector3, color: Color3, count: number, size: number, power: number, exact: boolean?, push: Vector3?)
	for _ = 1, if exact then count else some(count) do
		local angle, out = rng:NextNumber(0, math.pi * 2), power * rng:NextNumber(0.5, 1.1)
		local velocity = Vector3.new(math.cos(angle) * out, power * rng:NextNumber(0.9, 1.7), math.sin(angle) * out)
		if push then
			velocity += push * power * rng:NextNumber(0.5, 1.4)
		end
		local shade = color:Lerp(WHITE, rng:NextNumber(0, 0.35))
		throwChunk(
			position + UP * size,
			shade,
			Vector3.one * size * rng:NextNumber(0.6, 1.2),
			velocity,
			rng:NextNumber(0.42, 0.6),
			position.Y + size * 0.3,
			false
		)
	end
end

local function confetti(position: Vector3, count: number, power: number, exact: boolean?)
	for _ = 1, if exact then count else some(count) do
		local angle, out = rng:NextNumber(0, math.pi * 2), power * rng:NextNumber(0.3, 1)
		local velocity = Vector3.new(math.cos(angle) * out, power * rng:NextNumber(0.8, 1.6), math.sin(angle) * out)
		throwChunk(
			position + UP * 2,
			PARTY[rng:NextInteger(1, #PARTY)],
			Vector3.new(0.9, 0.12, 0.55),
			velocity,
			rng:NextNumber(0.8, 1.2),
			position.Y + 0.1,
			true
		)
	end
end

local function updateChunk(chunk: Chunk, now: number, dt: number): boolean
	local age = now - chunk.born
	if age >= chunk.life then
		return false
	end
	local v = chunk.velocity
	if chunk.floats then
		local slow = math.exp(-3 * dt)
		v = Vector3.new(v.X * slow, math.max(v.Y - 60 * dt, -9), v.Z * slow)
	else
		v -= UP * 110 * dt
	end
	local frame = chunk.part.CFrame
	local position = frame.Position + v * dt
	if position.Y < chunk.floor and v.Y < 0 then
		position = Vector3.new(position.X, chunk.floor, position.Z)
		v = Vector3.new(v.X * 0.55, if chunk.floats then 0 else -v.Y * 0.45, v.Z * 0.55)
	end
	chunk.velocity = v
	local s = chunk.spin * dt
	chunk.part.CFrame = (frame.Rotation * CFrame.Angles(s.X, s.Y, s.Z)) + position
	local left = (chunk.life - age) / (chunk.life * 0.4)
	if left < 1 then
		chunk.part.Size = chunk.size * math.max(left, 0.05)
	end
	return true
end

---------------------------------------------------------------------------
-- beams
---------------------------------------------------------------------------

type Ray = { beam: Beam, a: Attachment, b: Attachment, born: number, life: number, width: number, live: boolean }

local FADES: { NumberSequence } = {}
for i = 0, 10 do
	FADES[i + 1] = NumberSequence.new(i / 10)
end
local rays: { [string]: { Ray } } = {}
local rayTurn: { [string]: number } = {}
local shining: { Ray } = {}

local function newRay(texture: string): Ray
	local a, b = Instance.new("Attachment"), Instance.new("Attachment")
	a.Parent, b.Parent = base, base
	local beam = Instance.new("Beam")
	beam.Attachment0, beam.Attachment1 = a, b
	beam.Texture = texture
	beam.TextureMode = Enum.TextureMode.Stretch
	beam.TextureLength = 1
	beam.TextureSpeed = 0
	beam.LightEmission = 0.25 -- more would wash out on bright floors
	beam.LightInfluence = 0
	beam.FaceCamera = true
	beam.Segments = 1
	beam.Enabled = false
	beam.Parent = folder
	return { beam = beam, a = a, b = b, born = 0, life = 0, width = 1, live = false }
end

local function shine(name: string, from: Vector3, to: Vector3, color: Color3, width: number, life: number)
	local list = rays[name]
	if not list then
		return
	end
	local turn = rayTurn[name] % #list + 1
	rayTurn[name] = turn
	local ray = list[turn]
	ray.a.WorldPosition, ray.b.WorldPosition = from, to
	ray.width, ray.life, ray.born = width, life, fxNow
	local beam = ray.beam
	beam.Color = ColorSequence.new(color)
	beam.Width0, beam.Width1 = width, width
	beam.Transparency = FADES[1]
	beam.Enabled = true
	if not ray.live then
		ray.live = true
		table.insert(shining, ray)
	end
end

local function updateRay(ray: Ray, now: number): boolean
	local t = (now - ray.born) / ray.life
	if t >= 1 then
		return false
	end
	local width = ray.width * (1 - t * t)
	ray.beam.Width0, ray.beam.Width1 = width, width
	ray.beam.Transparency = FADES[math.clamp(math.floor(t * t * 10) + 1, 1, 11)]
	return true
end

---------------------------------------------------------------------------
-- camera shake and the red tint
---------------------------------------------------------------------------

local shakeAmount, shakeTime, shakeBorn = 0, 0.2, 0

-- how much shake is left right now, 0..1
local function shakeLeft(now: number): number
	local t = (now - shakeBorn) / shakeTime
	return if t >= 1 then 0 else shakeAmount * (1 - t) ^ 2
end

-- amount: 0.2 a bump, 0.5 a slam, 1 a boss bursting
function Vfx.shake(amount: number, time: number)
	local now = os.clock()
	if amount >= shakeLeft(now) then
		shakeAmount, shakeTime, shakeBorn = math.min(amount, 1.2), math.max(time, 0.05), now
	end
end

-- one clear movement of the whole picture, there and back, unlike a shake: a jolt down, a sway to one side.
-- by = studs in the picture (right, up, back), roll = degrees
local kickBy, kickRoll, kickBorn, kickTime = Vector3.zero, 0, -10, 0.3
function Vfx.kick(by: Vector3, roll: number, time: number)
	kickBy, kickRoll, kickBorn, kickTime = by, math.rad(math.clamp(roll, -4, 4)), os.clock(), math.max(time, 0.08)
end

local function kicked(now: number): CFrame
	local t = (now - kickBorn) / kickTime
	if t < 0 or t >= 1 then
		return CFrame.identity
	end
	local k = math.sin(math.pi * math.sqrt(t)) -- fast there, slow back
	return CFrame.new(kickBy * k) * CFrame.Angles(0, 0, kickRoll * k)
end

-- SCREEN SHAKE is off, or the player asked Roblox for reduced motion
function Vfx.steady(): boolean
	local settings = State.profile and State.profile.settings
	return settings ~= nil and settings.shake == false or GuiService.ReducedMotionEnabled
end

-- the camera multiplies this in after placing itself
function Vfx.shakeOffset(): CFrame
	local now = os.clock()
	local left = shakeLeft(now)
	if Vfx.steady() then
		return CFrame.identity
	end
	local jolt = kicked(now)
	if left <= 0.001 then
		return jolt
	end
	local speed = now * 26
	local x, y, roll = math.noise(speed, 1.3), math.noise(speed, 7.7), math.noise(speed, 13.1)
	return jolt * CFrame.new(x * left * 3.2, y * left * 3.2, 0) * CFrame.Angles(0, 0, roll * left * 0.05)
end

-- shake that gets weaker the further away it happens
local function shakeFrom(position: Vector3, amount: number, time: number)
	local character = Players.LocalPlayer.Character
	local root = character and character.PrimaryPart
	local far = if root then (root.Position - position).Magnitude / 80 else 0
	if far < 1 then
		Vfx.shake(amount * (1 - far * far), time)
	end
end

---------------------------------------------------------------------------
-- the lens: a short zoom towards the hero
---------------------------------------------------------------------------

local lensAmount, lensBorn, lensHold, lensTime = 0, 0, 0, 0.2

local function lensLeft(now: number): number
	local t = math.clamp((now - lensBorn - lensHold) / lensTime, 0, 1)
	return lensAmount * (1 - t) ^ 3
end

-- amount: 0.04 an elite, 0.13 the biggest there is. Closer at once, stays for `hold`, then back out within `time`.
-- Below zero the picture gets wider instead
function Vfx.punch(amount: number, time: number, hold: number?)
	local now = os.clock()
	if math.abs(amount) >= math.abs(lensLeft(now)) then
		lensAmount, lensBorn, lensHold, lensTime = math.clamp(amount, -0.12, 0.15), now, hold or 0, math.max(time, 0.05)
	end
end

-- the camera multiplies its field of view with it. It is a kind of shake, so that setting switches it off too
function Vfx.lens(): number
	local now = os.clock()
	local left = lensLeft(now)
	if math.abs(left) <= 0.0005 or Vfx.steady() then
		return 1
	end
	return 1 - left * math.min((now - lensBorn) / 0.05, 1)
end

local tint: ColorCorrectionEffect? = nil
local surgeOn = false
local surgeTint, hurtTint = 0, 0
local shownTint, shownDark = -1, -1
local dark, darkWanted, darkUntil = 0, 0, 0
local gray, grayWanted, grayUntil, shownGray = 0, 0, 0, 0

-- The world steps back for a big moment: 0..1 darker for `time` seconds.
function Vfx.dim(amount: number, time: number)
	darkWanted, darkUntil = math.max(amount, if os.clock() < darkUntil then darkWanted else 0), os.clock() + time
end

-- The colours leave the world: 0..1 for `time` seconds, then they snap back.
function Vfx.drain(amount: number, time: number)
	grayWanted, grayUntil = amount, os.clock() + time
end

-- the small effects crawl for a moment. The game itself never slows down.
function Vfx.slow(rate: number, time: number)
	slowRate, slowUntil = rate, os.clock() + time
end

local function updateTint(dt: number)
	local want = if os.clock() < darkUntil then darkWanted else 0
	dark += (want - dark) * math.min(1, dt * (if want > dark then 12 else 7))
	local pale = if os.clock() < grayUntil then grayWanted else 0
	gray += (pale - gray) * math.min(1, dt * (if pale > gray then 30 else 16))
	surgeTint += ((if surgeOn then 1 else 0) - surgeTint) * math.min(1, dt * 3)
	hurtTint = math.max(0, hurtTint - dt * 3.5)
	local amount = surgeTint * 0.14 + hurtTint * 0.3
	if tint and (math.abs(amount - shownTint) > 0.002 or math.abs(dark - shownDark) > 0.004 or math.abs(gray - shownGray) > 0.004) then
		shownTint, shownDark, shownGray = amount, dark, gray
		tint.TintColor = WHITE:Lerp(rgb("FF6A6A"), amount):Lerp(rgb("6A6C9C"), dark * 0.6)
		tint.Saturation = surgeTint * 0.12 - gray * 0.9
		tint.Contrast = gray * 0.18
		tint.Enabled = amount > 0.003 or dark > 0.005 or gray > 0.005
	end
end

---------------------------------------------------------------------------
-- full screen flashes: every one of the game goes through here
---------------------------------------------------------------------------

local flashGui: ScreenGui? = nil
local flashFrame: Frame? = nil
local flashTimes: { number } = {}
local flashBorn, flashTime, flashStrength = 0, 0, 0

-- Lights up the whole screen and fades within `time`. strength 0..1. front = over the menus too, not only behind the HUD.
-- Never more than three in any second, never pure red. With LESS FLASHING on the screen dims softly instead.
-- Returns false when nothing was shown.
function Vfx.flash(color: Color3?, strength: number?, time: number?, front: boolean?): boolean
	local gui, frame = flashGui, flashFrame
	if not gui or not frame then
		return false
	end
	local now = os.clock()
	while flashTimes[1] and now - flashTimes[1] >= 1 do
		table.remove(flashTimes, 1)
	end
	local calm = Vfx.calm()
	if #flashTimes >= (if calm then 1 else GameConfig.Effects.FlashesPerSecond) then
		return false
	end
	table.insert(flashTimes, now)
	local look = color or WHITE
	if look.R > 0.7 and look.G < 0.45 and look.B < 0.45 then
		look = look:Lerp(WHITE, 0.65)
	end
	flashBorn, flashTime = now, math.max(time or 0.18, 0.05)
	flashStrength = math.clamp(strength or 0.5, 0, 0.9)
	if calm then
		look, flashStrength, flashTime = Color3.new(0.05, 0.04, 0.12), flashStrength * 0.4, math.max(flashTime, 0.4)
	end
	gui.DisplayOrder = if front then 900 else -5
	frame.BackgroundColor3 = look
	frame.BackgroundTransparency = 1 - flashStrength
	frame.Visible = true
	return true
end

local function updateFlash(now: number)
	local frame = flashFrame
	if frame and frame.Visible then
		local t = (now - flashBorn) / flashTime
		if t >= 1 then
			frame.Visible = false
		else
			frame.BackgroundTransparency = 1 - flashStrength * (1 - t) ^ 2
		end
	end
end

local function buildFlash()
	local gui = Instance.new("ScreenGui")
	gui.Name = "VfxFlash"
	gui.IgnoreGuiInset = true
	gui.ResetOnSpawn = false
	gui.DisplayOrder = -5
	local frame = Instance.new("Frame")
	frame.Name = "Flash"
	frame.Size = UDim2.fromScale(1, 1)
	frame.BorderSizePixel = 0
	frame.Active = false -- never takes a tap
	frame.Visible = false
	frame.Parent = gui
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	flashGui, flashFrame = gui, frame
end

---------------------------------------------------------------------------
-- outlines that keep red warnings visible through a big effect
---------------------------------------------------------------------------

type Guard = { ring: CylinderHandleAdornment?, box: BoxHandleAdornment?, ends: number }

local GUARDS = 12 -- of each kind
local ringGuards: { Guard } = {}
local boxGuards: { Guard } = {}
local ringTurn, boxTurn = 0, 0
local bigUntil, coveredUntil = 0, 0

-- a big effect covers the floor for so long: warnings get an outline drawn over everything
function Vfx.big(time: number)
	bigUntil = math.max(bigUntil, os.clock() + time)
end

-- such a show is running: guns and abilities keep it simple meanwhile
function Vfx.isBig(): boolean
	return os.clock() < bigUntil
end

-- a small one that lies on the floor (a puddle, a boom): warnings get the outline too
function Vfx.cover(time: number)
	coveredUntil = math.max(coveredUntil, os.clock() + time)
end

local function prepareGuard(shape: HandleAdornment): HandleAdornment
	shape.Adornee = base
	shape.AlwaysOnTop = true
	shape.ZIndex = 5
	shape.Color3 = RED
	shape.Transparency = 0.1
	shape.Visible = false
	shape.Parent = base
	return shape
end

local function buildGuards()
	for _ = 1, GUARDS do
		local ring = Instance.new("CylinderHandleAdornment")
		prepareGuard(ring)
		table.insert(ringGuards, { ring = ring, ends = 0 })
		for _ = 1, 2 do -- the two rails of a lane
			local box = Instance.new("BoxHandleAdornment")
			prepareGuard(box)
			table.insert(boxGuards, { box = box, ends = 0 })
		end
	end
end

local function guardCircle(spot: Vector3, radius: number, time: number)
	if #ringGuards == 0 then
		return
	end
	ringTurn = ringTurn % #ringGuards + 1
	local guard = ringGuards[ringTurn]
	local ring = guard.ring :: CylinderHandleAdornment
	ring.Radius, ring.InnerRadius, ring.Height = radius, math.max(radius - 0.7, 0), 0.1
	ring.CFrame = CFrame.new(spot) * CFrame.Angles(math.rad(90), 0, 0)
	guard.ends = os.clock() + time
end

local function guardRail(frame: CFrame, size: Vector3, time: number)
	if #boxGuards == 0 then
		return
	end
	boxTurn = boxTurn % #boxGuards + 1
	local guard = boxGuards[boxTurn]
	local box = guard.box :: BoxHandleAdornment
	box.CFrame, box.Size = frame, size
	guard.ends = os.clock() + time
end

local guardsOn = false

local function updateGuards(now: number)
	local covered = now < math.max(bigUntil, coveredUntil)
	if not covered and not guardsOn then
		return
	end
	guardsOn = covered
	for _, guard in ringGuards do
		(guard.ring :: CylinderHandleAdornment).Visible = covered and now < guard.ends
	end
	for _, guard in boxGuards do
		(guard.box :: BoxHandleAdornment).Visible = covered and now < guard.ends
	end
end

---------------------------------------------------------------------------
-- helpers for everyone
---------------------------------------------------------------------------

-- a ring on the floor that runs out to `radius`
function Vfx.ring(position: Vector3, radius: number, color: Color3, time: number)
	wave("Wave", position, color, radius * 0.25, radius, time)
end

function Vfx.beam(a: Vector3, b: Vector3, color: Color3, width: number)
	shine("Soft", a, b, color, width * 3.4, 0.18)
	shine("Core", a, b, color:Lerp(WHITE, 0.6), width * 0.55, 0.16)
	emit("Spark", b, color, 1.5, some(3))
end

-- a chunky zigzag, new every time. plain: fewer bends and no white core, for team mates
function Vfx.lightning(a: Vector3, b: Vector3, color: Color3, plain: boolean?)
	local along = b - a
	local length = along.Magnitude
	if length < 0.1 then
		return
	end
	if not plain then
		Glow.burst(b, color, 18, 1.2, 0.2)
	end
	local side = along:Cross(UP)
	side = if side.Magnitude < 0.1 then Vector3.xAxis else side.Unit
	local joints = math.clamp(math.round(length / 6), 2, if quality == 1 or plain then 3 else 6)
	local from, sign = a, if rng:NextNumber() < 0.5 then 1 else -1
	for i = 1, joints do
		local bend = if i == joints then 0 else sign * math.min(length * 0.12, 2.6) * rng:NextNumber(0.5, 1)
		local to = a + along * (i / joints) + side * bend + UP * bend * 0.4
		shine("Core", from, to, color, 1.3, 0.24)
		if quality > 1 and not plain then
			shine("Core", from, to, WHITE, 0.5, 0.2)
		end
		from, sign = to, -sign
	end
	emit("Glow", b, color, 6, 1)
	emit("Spark", b, color:Lerp(WHITE, 0.4), 2, some(5))
end

function Vfx.explosion(position: Vector3, radius: number, color: Color3)
	local middle = position + UP * 1.5
	ball(middle, color:Lerp(GOLD, 0.35), radius * 0.25, radius * 0.75, 0.24, 0.15)
	Vfx.ring(position, radius * 1.1, color, 0.34)
	Glow.burst(middle, color:Lerp(GOLD, 0.3), radius * 2.5, 1.8, 0.4)
	emit("Glow", middle, color, radius * 1.6, 1)
	emit("Smoke", middle, color:Lerp(WHITE, 0.55), radius * 0.6, some(6))
	emit("Spark", middle, GOLD, radius * 0.4, some(8))
	chunkBurst(position, color, 4, 0.7, 20)
	shakeFrom(position, math.clamp(radius / 40, 0.08, 0.4), 0.22)
end

function Vfx.iceBurst(position: Vector3, radius: number)
	Vfx.ring(position, radius, ICE, 0.4)
	Glow.burst(position, ICE, radius * 2.5, 1.6, 0.45)
	wave("Shine", position, WHITE, radius * 0.3, radius, 0.4)
	emit("Glow", position + UP, ICE, radius * 1.8, 1)
	emit("Spark", position + UP * 1.5, WHITE, radius * 0.35, some(10))
	-- shards standing up in a circle
	for i = 1, some(7) do
		local angle = i * 2.4
		local spot = position + Vector3.new(math.cos(angle), 0, math.sin(angle)) * radius * rng:NextNumber(0.35, 0.8)
		local shape = takeShape("Box", ICE:Lerp(WHITE, rng:NextNumber(0, 0.6)), 0.5, "hold")
		if shape then
			local tall = rng:NextNumber(2.4, 4.4)
			shape.fade = 0.2
			showShape(
				shape,
				Vector3.new(0.3, 0.2, 0.3),
				Vector3.new(1, tall, 1),
				0.15,
				0.15,
				CFrame.Angles(math.sin(angle) * 0.4, angle, -math.cos(angle) * 0.4),
				spot + UP * tall * 0.35
			)
		end
	end
end

-- lies on the floor for `time` seconds
function Vfx.puddle(position: Vector3, radius: number, color: Color3, time: number)
	local rim = takeShape("Puddle", color:Lerp(Color3.new(), 0.25), time, "hold")
	local spot = onFloor(position)
	if rim then
		rim.fade = 0.35
		showShape(rim, disc(0.3, 0.06), disc(radius * 2, 0.06), 0.3, 0.3, UPRIGHT, spot)
	end
	local top = takeShape("Puddle", color, time, "hold")
	if top then
		top.fade = 0.35
		showShape(top, disc(0.3, 0.08), disc(radius * 1.78, 0.08), 0.2, 0.2, UPRIGHT, spot + UP * 0.03)
	end
	emit("Drops", position + UP, color, 3, some(8))
end

-- red circle that fills up, and hits when it is full
function Vfx.telegraphCircle(position: Vector3, radius: number, time: number)
	local spot = onFloor(position) + UP * 0.15
	local whole = takeShape("WarnDisc", RED, time, "hold")
	if whole then
		whole.fade = 0.12
		showShape(whole, disc(radius * 1.2, 0.05), disc(radius * 2, 0.05), 0.55, 0.55, UPRIGHT, spot)
	end
	local fill = takeShape("WarnDisc", RED, time, "fill")
	if fill then
		showShape(fill, disc(0.2, 0.05), disc(radius * 2, 0.05), 0.25, 0.25, UPRIGHT, spot + UP * 0.06)
	end
	local edge = takeShape("WarnRing", WHITE:Lerp(RED, 0.35), time, "hold")
	if edge then
		edge.fade = 0.12
		-- the picture has a little air around the ring
		showShape(edge, flat(radius * 1.2), flat(radius * 2.2), 0, 0, CFrame.identity, spot + UP * 0.12)
	end
	guardCircle(spot, radius, time)
end

-- red lane from a to b that fills up from a
function Vfx.telegraphLine(a: Vector3, b: Vector3, width: number, time: number)
	local along = Vector3.new(b.X - a.X, 0, b.Z - a.Z)
	local length = along.Magnitude
	if length < 0.1 then
		return
	end
	local start = onFloor(a) + UP * 0.15
	local middle = start + along * 0.5
	local turn = CFrame.lookAt(Vector3.zero, along)
	local whole = takeShape("WarnBox", RED, time, "hold")
	if whole then
		whole.fade = 0.12
		showShape(whole, Vector3.new(width * 0.4, 0.05, length), Vector3.new(width, 0.05, length), 0.55, 0.55, turn, middle)
	end
	local fill = takeShape("WarnBox", RED, time, "fill")
	if fill then
		showShape(fill, Vector3.new(width, 0.05, 0.1), Vector3.new(width, 0.05, length), 0.25, 0.25, turn, start + UP * 0.06, middle + UP * 0.06)
	end
	for side = -1, 1, 2 do
		local edge = takeShape("WarnBox", WHITE:Lerp(RED, 0.35), time, "hold")
		if edge then
			edge.fade = 0.12
			local rail = Vector3.new(0.3, 0.06, length)
			local at = middle + turn.RightVector * side * width * 0.5 + UP * 0.1
			showShape(edge, rail, rail, 0.1, 0.1, turn, at)
			guardRail(turn + at, rail, time)
		end
	end
end

---------------------------------------------------------------------------
-- pops
---------------------------------------------------------------------------

local killWindow, killsInWindow = 0, 0
local downward = RaycastParams.new()
downward.RespectCanCollide = true

-- kills are reported at the middle of the monster, splats belong on whatever is under it
local function floorUnder(middle: Vector3): Vector3
	local hit = workspace:Raycast(middle, UP * -16, downward)
	return if hit then hit.Position else middle - UP * 2
end

local killTurn = 0

-- what the heat of the streak adds to a kill
local function hotPop(middle: Vector3, position: Vector3, power: number)
	local color = Heat.bright()
	killTurn += 1
	emit("Spark", middle, color, 1.6 + power * 0.25, some(2 + power // 2))
	if power >= 4 and killTurn % 3 == 0 then
		wave("Wave", position, color, 1.5, 6 + power * 0.5, 0.26)
	end
	if power >= 5 and killTurn % 4 == 0 then
		emit("Stars", middle, color, 3, some(3))
	end
end

-- push: the way it was hit, zero or one long
local function popRegular(middle: Vector3, color: Color3, mine: boolean, push: Vector3)
	local now = os.clock()
	if now - killWindow > 0.1 then
		killWindow, killsInWindow = now, 0
	end
	killsInWindow += 1
	if killsInWindow > KILLS_PER_TENTH[quality] * KILLS_AT_ALL then
		return
	end
	local power = if mine then Heat.power() else 0
	local grown = 1 + power * 0.05
	local position = floorUnder(middle)
	emit("Goo", middle, color, 6.5 * grown, 1)
	-- the puddle lands behind it, seen from the hero
	splat(position + push * 1.2, color, rng:NextNumber(2.4, 3.2) * grown, SPLAT_STAYS[quality])
	if killsInWindow > KILLS_PER_TENTH[quality] then
		return
	end
	emit("Burst", middle, color:Lerp(WHITE, 0.55), 7.5 * grown, 1)
	emit("Drops", middle, color, 3, some(7))
	chunkBurst(position, color, 4, 0.75, 17 + power, false, push)
	if mine and Vfx.killStyle then
		Vfx.killStyle(middle, position)
	end
	if mine then
		emit("Glow", middle, WHITE, 5 * grown, 1) -- the frame of the hit
		if power > 0 then
			hotPop(middle, position, power)
		end
	end
end

local function onKill(data: any)
	local color = data.color or rgb("7CF23F")
	if (data.hold or 0) == 0 then -- the others burst later, see client/Moments
		popRegular(data.position, color, data.mine == true, data.push or Vector3.zero)
	end
end

local lastHit = 0
local function onHit(data: any)
	local now = os.clock()
	if not data.crit and now - lastHit < 0.03 then
		return
	end
	lastHit = now
	local spot = data.position
	if data.crit then
		emit("Flare", spot, GOLD, 6, 1)
		emit("Stars", spot, GOLD, 2.5, some(3))
	else
		emit("Spark", spot, WHITE, 1.5, some(3))
	end
end

---------------------------------------------------------------------------
-- the player
---------------------------------------------------------------------------

-- where a player's feet are
local function feetOf(player: Player?): Vector3?
	local character = (player or Players.LocalPlayer).Character
	local root = character and character.PrimaryPart
	if not character or not root then
		return nil
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	return root.Position - UP * (root.Size.Y * 0.5 + (if humanoid then humanoid.HipHeight else 2))
end

local GHOST_PARTS = {
	"Head",
	"UpperTorso",
	"LowerTorso",
	"LeftUpperArm",
	"RightUpperArm",
	"LeftUpperLeg",
	"RightUpperLeg",
	"Torso",
	"Left Arm",
	"Right Arm",
	"Left Leg",
	"Right Leg",
}

local function afterimage(player: Player, color: Color3)
	local character = player.Character
	if not character then
		return
	end
	for _, name in GHOST_PARTS do
		local limb = character:FindFirstChild(name)
		if limb and limb:IsA("BasePart") then
			local shape = takeShape("Box", color, 0.3, "grow")
			if shape then
				showShape(shape, limb.Size, limb.Size * 0.75, 0.45, 1, limb.CFrame, limb.Position)
			end
		end
	end
end

local function heroColor(id: string?): Color3
	for _, hero in Weapons.heroes do
		if hero.id == id then
			return hero.color
		end
	end
	return rgb("4FE0D0")
end

local function onDash(position: Vector3)
	local player = Players.LocalPlayer
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character.PrimaryPart
	local forward = if humanoid and humanoid.MoveDirection.Magnitude > 0.1
		then humanoid.MoveDirection
		elseif root then root.CFrame.LookVector
		else -Vector3.zAxis
	local side = forward:Cross(UP)
	local color = heroColor(State.profile and State.profile.hero)
	for i = -1, 1 do
		local from = position + side * i * 1.3 + UP * (2.6 + i * 0.6)
		shine("Soft", from - forward * 2, from + forward * 15, color:Lerp(WHITE, 0.4), 1.4, 0.28)
	end
	emit("Smoke", position + UP * 0.5, WHITE, 3, some(4))
	for i = 0, some(3) - 1 do
		task.delay(i * 0.055, afterimage, player, color)
	end
end

local function onJump(feet: Vector3, double: boolean)
	Vfx.ring(feet, if double then 6 else 4.5, WHITE, 0.28)
	emit("Smoke", feet + UP * 0.4, WHITE, if double then 3 else 2, some(if double then 5 else 3))
	if double then
		emit("Spark", feet, ICE, 2, some(5))
	end
end

-- parkour: a puff where the feet or hands push off, streaks along fast rides, a ring that grows with the flow
local FLOW_COLORS = { WHITE, ICE, rgb("50DC78"), GOLD, rgb("FF6FD0") }
local PUFFS = { Geyser = 6, Vault = 3, Mantle = 3, WallKick = 5, WallLeft = 2, WallRight = 2, Climb = 2, Roll = 6, Slide = 5 }
local STREAKS = { Zip = true, Rail = true, Bar = true, Twist = true, Tube = true, Geyser = true, Portal = true }

local function onMove(data: any)
	local feet, name = data.position, data.name
	local color = FLOW_COLORS[math.max(data.flow, 1)]
	if PUFFS[name] then
		emit("Smoke", feet + UP * 0.6, DUST, 2.6, some(PUFFS[name]))
	end
	if STREAKS[name] and data.direction.Magnitude > 0.1 then
		local side = data.direction:Cross(UP)
		for i = -1, 1, 2 do
			local from = feet + side * i * 1.4 + UP * 3
			shine("Soft", from - data.direction * 3, from + data.direction * 11, color, 1.1, 0.26)
		end
	end
	if name == "Twist" then
		wave("Shine", feet + UP * 3, GOLD, 3, 12, 0.35)
		emit("Stars", feet + UP * 3, GOLD, 3, some(6))
	elseif name == "WallKick" then
		Vfx.ring(feet + UP * 2, 5, WHITE, 0.24)
	end
end

local function onGrind(data: any)
	local at = data.position
	if data.kind == "Rail" then
		emit("Spark", at + UP * 0.2, GOLD, 2, some(3))
	elseif data.kind == "Zip" then
		emit("Spark", at + UP * 7, ICE, 1.6, some(2))
	elseif data.kind == "Tube" then
		emit("Glow", at + UP * 3, ICE, 3, 1)
	elseif data.kind == "Updraft" then
		emit("Glow", at + UP, ICE, 2.5, 1)
	elseif data.kind ~= "Climb" and data.kind ~= "Swing" then
		emit("Smoke", at + UP * 0.4, DUST, 1.8, 1)
	end
end

local function slam(position: Vector3, radius: number, color: Color3)
	Vfx.ring(position, radius, color, 0.4)
	Vfx.ring(position, radius * 0.7, WHITE, 0.3)
	emit("Glow", position + UP, WHITE, radius, 1)
	for i = 1, some(6) do
		local angle = i * math.pi / 3
		emit("Smoke", position + Vector3.new(math.cos(angle), 0.1, math.sin(angle)) * radius * 0.4, DUST, 4, 2)
	end
	chunkBurst(position, DUST, 10, 0.9, 26)
	shakeFrom(position, 0.55, 0.35)
end

local function onHurt(amount: any)
	local feet = feetOf()
	hurtTint = math.clamp(0.5 + (tonumber(amount) or 10) / 40, 0.5, 1)
	Vfx.shake(0.3, 0.25)
	if feet then
		emit("Stars", feet + UP * 3, RED, 3, some(5))
		Vfx.ring(feet, 6, RED, 0.25)
	end
end

local function onHeal(amount: any)
	local feet = feetOf()
	if feet and (tonumber(amount) or 0) >= 5 then
		emit("Hearts", feet + UP * 3, WHITE, 4, some(5))
		wave("Ring", feet, rgb("8CFF9E"), 1, 6, 0.5)
	end
end

local function onMilestone(count: number)
	local feet = feetOf()
	if not feet then
		return
	end
	local big = math.clamp(math.log(math.max(count, 10) / 10, 2) / 4, 0.2, 1)
	Vfx.ring(feet, 12 + 20 * big, PARTY[rng:NextInteger(1, #PARTY)], 0.45)
	emit("Rays", feet + UP * 3, GOLD, 12 + 18 * big, 1)
	emit("Stars", feet + UP * 3, GOLD, 4, some(6 + 10 * big))
	confetti(feet, 10 + 30 * big, 24 + 12 * big)
	Vfx.shake(0.12 + 0.2 * big, 0.25)
end

---------------------------------------------------------------------------
-- the parts big effects are mixed from
---------------------------------------------------------------------------

Vfx.emit = emit -- (kind, position, colour, size, count)
Vfx.wave = wave -- (picture, position, colour, from, to, seconds)
Vfx.streak = shine -- (kind, from, to, colour, width, seconds)
Vfx.column = column
Vfx.chunks = chunkBurst
Vfx.confetti = confetti
Vfx.splat = splat
Vfx.slam = slam
Vfx.afterimage = afterimage
Vfx.shakeFrom = shakeFrom
Vfx.feetOf = feetOf
Vfx.floorUnder = floorUnder
Vfx.PARTY = PARTY

---------------------------------------------------------------------------
-- start
---------------------------------------------------------------------------

local function listen()
	Bus.on("Kill", onKill)
	Bus.on("Hit", onHit)
	Bus.on("Hurt", onHurt)
	Bus.on("Heal", onHeal)
	Bus.on("Dash", onDash)
	Bus.on("Jump", function(position)
		onJump(position, false)
	end)
	Bus.on("DoubleJump", function(position)
		onJump(position, true)
	end)
	Bus.on("Move", onMove)
	Bus.on("PortalJump", function(data)
		for _, at in { data.from, data.to } do
			wave("Shine", at, rgb("8FFFE0"), 3, 13, 0.35)
			emit("Stars", at, rgb("8FFFE0"), 3, some(7))
		end
	end)
	Bus.on("TubeOut", function(position)
		wave("Shine", position, ICE, 2, 9, 0.3)
		emit("Smoke", position, WHITE, 3, some(6))
	end)
	Bus.on("GeyserBurst", function(position)
		Vfx.ring(position, 7, WHITE, 0.3)
	end)
	Bus.on("Grind", onGrind)
	Bus.on("Skid", function(position)
		emit("Smoke", position + UP * 0.4, DUST, 2.4, some(4))
	end)
	Bus.on("Flow", function(data)
		local color = FLOW_COLORS[data.level]
		if data.level >= 2 then
			Vfx.ring(data.position, 4 + data.level, color, 0.3)
		end
		if data.level == #FLOW_COLORS then
			emit("Stars", data.position + UP * 3, color, 4, some(8))
		end
	end)
	Bus.on("PlatformCrack", function(position)
		emit("Smoke", position + UP * 0.5, DUST, 3, some(4))
		chunkBurst(position, DUST, 4, 0.6, 13)
	end)
	Bus.on("RockChip", function(position, color)
		emit("Smoke", position + UP * 0.5, DUST, 2, some(2))
		chunkBurst(position, color, 4, 0.8, 14)
	end)
	-- size = half its width, its height, half its depth
	Bus.on("RockBreak", function(position, size, color)
		for i = 1, 6 do
			local angle = i * math.pi / 3
			local at = position + Vector3.new(math.cos(angle) * size.X * 0.8, -size.Y * 0.4, math.sin(angle) * size.Z * 0.8)
			emit("Smoke", at, DUST, 8, some(3))
			chunkBurst(at, color, 3, 1.9, 20)
		end
		chunkBurst(position, color, 5, 2.4, 24)
		shakeFrom(position, 0.3, 0.45)
	end)
	Bus.on("PlatformSink", function(position)
		for i = 1, 4 do
			local angle = i * math.pi / 2
			emit("Smoke", position + Vector3.new(math.cos(angle) * 5, 0.5, math.sin(angle) * 5), DUST, 5, some(3))
		end
		chunkBurst(position, DUST, 9, 1, 20)
		Vfx.ring(position, 13, DUST, 0.4)
		shakeFrom(position, 0.12, 0.3)
	end)
	Bus.on("Siege", function(position) -- monsters start to climb there
		for i = 1, 5 do
			local angle = i * math.pi * 0.4
			emit("Smoke", position + Vector3.new(math.cos(angle) * 5, 1, math.sin(angle) * 5), DUST, 6, some(3))
		end
		chunkBurst(position + UP, DUST, 8, 1, 24)
		Vfx.ring(position + UP * 0.4, 11, rgb("FF6A4A"), 0.5)
		shakeFrom(position, 0.2, 0.45)
	end)
	Bus.on("Bounce", function(position)
		Vfx.ring(position, 9, rgb("FF6FD0"), 0.35)
		Vfx.ring(position, 6, WHITE, 0.25)
		emit("Stars", position + UP, rgb("FF9FE0"), 3, some(6))
	end)
	Bus.on("Cannon", function(position)
		emit("Glow", position + UP * 3, GOLD, 16, 1)
		emit("Smoke", position + UP * 3, WHITE, 6, some(9))
		emit("Stars", position + UP * 3, GOLD, 4, some(6))
		Vfx.ring(position, 12, GOLD, 0.35)
		shakeFrom(position, 0.35, 0.3)
	end)
	Bus.on("Launch", function(feet)
		slam(feet, 16, GOLD)
		column(feet, GOLD, 5, 70, 0.6)
		emit("Rays", feet + UP * 3, GOLD, 30, 1)
		emit("Stars", feet + UP * 2, GOLD, 6, some(14))
		Vfx.shake(0.6, 0.5)
	end)
	Bus.on("Dive", function()
		Vfx.shake(0.3, 0.9)
	end)
	Bus.on("FlightEnd", function(feet)
		if feet then -- nil when the trip was called off
			slam(feet, 24, GOLD)
			wave("Shine", feet, WHITE, 4, 20, 0.45)
			emit("Stars", feet + UP * 2, GOLD, 5, some(10))
			Vfx.shake(0.7, 0.4)
		end
	end)
	Bus.on("ComboMilestone", onMilestone)
	Bus.on("Slam", function(at)
		Glow.burst(at, GOLD, 28, 1.8, 0.35)
	end)
	Bus.on("Ult", function(d)
		for _, hero in Weapons.heroes do
			if hero.id == d.hero then
				Glow.burst(d.position, hero.color, 50, 3, 1)
			end
		end
	end)
	Bus.on("BossPhase", function(d)
		Glow.burst(d.position, rgb("FF6A3C"), 50, 3, 0.9)
	end)
	Bus.on("Revived", function(player)
		local feet = feetOf(player)
		if feet then
			column(feet, rgb("8CFF9E"), 4, 50, 0.55)
			emit("Hearts", feet + UP * 3, WHITE, 5, some(8))
		end
	end)
	Bus.on("Elite", function()
		Vfx.shake(0.3, 0.5)
	end)
	Bus.on("SurgeStart", function()
		surgeOn = true
	end)
	local function calm()
		surgeOn = false
	end
	Bus.on("SurgeEnd", calm)
	Bus.on("RunStart", calm)
	Bus.on("RunEnd", calm)
	Bus.on("Flight", calm)
end

-- A few of each at a time, so joining does not stutter. A pool can be used as soon as it exists.
local function buildPools()
	for name, kind in KINDS do
		local list = {}
		for _ = 1, kind.copies do
			table.insert(list, newSource(kind))
		end
		sourceTurn[name], sizes[name], sources[name] = 0, {}, list
	end
	task.wait()
	for name, kind in SHAPES do
		local list = {}
		for _ = 1, kind.copies do
			table.insert(list, newShape(name, kind))
		end
		shapeTurn[name], shapes[name] = 0, list
		task.wait()
	end
	for name, look in { Soft = { T.Glow, 40 }, Core = { "", 84 } } :: { [string]: { any } } do
		local list = {}
		for _ = 1, look[2] do
			table.insert(list, newRay(look[1]))
		end
		rayTurn[name], rays[name] = 0, list
	end
	for i = 1, CHUNKS[3] do
		table.insert(chunks, newChunk(i))
		if i % 25 == 0 then
			task.wait()
		end
	end
end

-- swaps the last one into the gap, so removing costs nothing
local function removeAt(list: { any }, i: number)
	list[i].live = false
	list[i] = list[#list]
	list[#list] = nil
end

local function step(dt: number)
	local now = os.clock()
	local slowed = dt * Timeline.speed * (if now < slowUntil then slowRate else 1)
	fxNow += slowed
	frameTime += (math.min(dt, HITCH) - frameTime) * 0.04
	for i = #live, 1, -1 do
		if not updateShape(live[i], if live[i].warns then now else fxNow) then
			live[i].part.CFrame = PARKED
			removeAt(live, i)
		end
	end
	local moving = math.min(slowed, 0.05)
	for i = #flying, 1, -1 do
		if not updateChunk(flying[i], fxNow, moving) then
			flying[i].part.CFrame = PARKED
			removeAt(flying, i)
		end
	end
	for i = #shining, 1, -1 do
		if not updateRay(shining[i], fxNow) then
			shining[i].beam.Enabled = false
			removeAt(shining, i)
		end
	end
	Pieces.step(dt * Timeline.speed)
	updateTint(dt)
	updateFlash(now)
	updateGuards(now)
end

-- what is still on screen, for tests: shapes, chunks, beams
function Vfx.busy(): (number, number, number)
	return #live, #flying, #shining
end

function Vfx.init()
	if started then
		return
	end
	started = true
	ceiling = readCeiling()
	quality = ceiling
	folder.Parent = workspace
	Glow.init(Vfx.quality, Vfx.calm)
	local cc = Instance.new("ColorCorrectionEffect")
	cc.Name = "VfxTint"
	cc.Enabled = false
	cc.Parent = Lighting
	tint = cc
	buildFlash()
	buildGuards()
	listen()
	FxKit.init()
	task.spawn(buildPools)
	task.spawn(Pieces.init, folder, GameConfig.Effects.Share[ceiling])
	task.spawn(watchQuality)
	RunService.PreRender:Connect(step)
end

return Vfx
