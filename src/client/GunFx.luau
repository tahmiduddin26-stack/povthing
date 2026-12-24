--!strict
-- How every gun looks: its flash at the muzzle, what flies, and what happens where it hits. Also the shots of turrets and drones and all booms.
-- Game/Arsenal decides when and where. Counted by client/Small, so 40 shots a second cost no more than a few.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FxKit = require(script.Parent.FxKit)
local Small = require(script.Parent.Small)
local Strokes = require(script.Parent.Strokes)
local Vfx = require(script.Parent.Vfx)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)

local GunFx = {}

local T = GameConfig.Assets
local rgb = Color3.fromHex
local V = Vector3.new
local UP = Vector3.yAxis
local WHITE = Color3.new(1, 1, 1)
local GOLD = rgb("FFD23F")
local HOT = rgb("FF9A2E") -- booms are orange, red belongs to warnings
local PINK = rgb("FF6FD0")
local CREAM = rgb("FFF0D2")
local AWAY = CFrame.new(0, -5000, 0)
local emit, some = Small.emit, Small.some

local folder: Folder? = nil

---------------------------------------------------------------------------
-- what flies
---------------------------------------------------------------------------

type Form = "Blob" | "Shard" | "Rocket" | "Star"
type Look = {
	form: Form,
	size: Vector3,
	tones: { Color3 }?, -- one after the other instead of the gun's colour
	spin: number?, -- radians a second, around the way it flies (a star: flat)
	trail: { width: number, life: number, tail: Color3?, from: number }?, -- from: the quality it needs
}
export type Dart = { part: BasePart, form: Form, spin: number, angle: number, trails: boolean }

local BACK = CFrame.Angles(math.pi / 2, 0, 0) -- the rocket is modelled nose down
local LOOKS: { [string]: Look } = {
	GunPopper = { form = "Blob", size = V(1.5, 1.5, 2.5), trail = { width = 1, life = 0.09, from = 3 } },
	GunScatter = { form = "Shard", size = V(1, 0.9, 2.5), tones = { rgb("FF8A3D"), GOLD, rgb("FF5CA8") }, spin = 14 },
	GunBuzz = { form = "Blob", size = V(0.6, 0.6, 2.7), tones = { rgb("FFE94A"), rgb("FF9A2E") } },
	GunRanger = { form = "Shard", size = V(1.3, 1.1, 7), spin = 9, trail = { width = 1.3, life = 0.16, from = 1 } },
	GunBoomtube = { form = "Rocket", size = V(1.95, 3.4, 1.95), spin = 5, trail = { width = 1.8, life = 0.3, tail = CREAM, from = 1 } },
	GunStarcannon = { form = "Star", size = V(4, 0.05, 4), spin = 11, trail = { width = 1.9, life = 0.24, tail = PINK, from = 1 } },
	Turret = { form = "Blob", size = V(0.8, 0.8, 2.2) },
	Drone = { form = "Shard", size = V(0.7, 0.6, 2.1) },
}

local pools: { [string]: { BasePart } } = {}
local toneTurn = 0

local function plain(): Part
	local p = Instance.new("Part")
	p.Material = Enum.Material.Neon
	p.Anchored = true
	p.CanCollide, p.CanTouch, p.CanQuery, p.CastShadow = false, false, false, false
	return p
end

local function newPart(form: Form): BasePart?
	if form == "Shard" then
		return FxKit.part("Shard")
	elseif form == "Rocket" then
		local models = ReplicatedStorage:FindFirstChild("Models")
		local source = models and models:FindFirstChild("ArmStrikeRocket__Body")
		return if source then source:Clone() :: any else nil
	end
	local p = plain()
	if form == "Star" then
		p.Transparency = 1
		local d = Instance.new("Decal")
		d.Name = "Picture"
		d.Texture = T.Star
		d.Face = Enum.NormalId.Top
		d.Parent = p
	else
		local mesh = Instance.new("SpecialMesh")
		mesh.MeshType = Enum.MeshType.Sphere
		mesh.Parent = p
	end
	return p
end

local function take(form: Form): (BasePart, Form)
	local pool = pools[form]
	local p = if pool then table.remove(pool) else nil
	p = p or newPart(form)
	if not p then
		return take("Blob") -- its mesh is not there yet
	end
	local part = p :: BasePart
	if part.Parent ~= folder then
		part.Parent = folder
	end
	return part, form
end

-- power: how hot the streak of the shooter is, 0 to 6. size: how big gun cards made the shot
function GunFx.launch(fx: string, color: Color3, at: Vector3, own: boolean, power: number, size: number): Dart
	local look = LOOKS[fx] or LOOKS.GunPopper
	local part, form = take(look.form)
	local tone = color
	if look.tones then
		toneTurn += 1
		tone = look.tones[toneTurn % #look.tones + 1]:Lerp(color, power / 8)
	end
	local picture = if form == "Star" then part:FindFirstChild("Picture") :: Decal? else nil
	if picture then
		picture.Color3 = tone
	elseif form ~= "Rocket" then
		part.Color = tone
		part.Material = Enum.Material.Neon
	end
	local wide = (1 + power * 0.08) * size
	part.Size =
		V(look.size.X * wide, look.size.Y * (if form == "Star" then 1 else wide), look.size.Z * (if form == "Star" then wide else (1 + power * 0.18) * size))
	part.CFrame = CFrame.new(at)
	local trail = look.trail
	local trails = trail ~= nil and Vfx.quality(own) >= trail.from
	if trail and trails then
		Small.streak(part, trail.width * wide, tone:Lerp(WHITE, 0.25), trail.tail, trail.life)
	end
	return { part = part, form = form, spin = look.spin or 0, angle = 0, trails = trails }
end

-- where the part has to be when the shot is at `at` and flies along `way`
function GunFx.frame(dart: Dart, at: Vector3, way: Vector3, dt: number): CFrame
	dart.angle += dart.spin * dt
	if dart.form == "Star" then
		return CFrame.new(at) * CFrame.Angles(0, dart.angle, 0)
	end
	local frame = CFrame.lookAlong(at, way)
	if dart.angle ~= 0 then
		frame *= CFrame.Angles(0, 0, dart.angle)
	end
	return if dart.form == "Rocket" then frame * BACK else frame
end

function GunFx.land(dart: Dart)
	if dart.trails then
		Small.unstreak(dart.part)
	end
	dart.part.CFrame = AWAY
	local pool = pools[dart.form] or {}
	pools[dart.form] = pool
	table.insert(pool, dart.part)
end

---------------------------------------------------------------------------
-- at the muzzle
---------------------------------------------------------------------------

type Flash = (at: Vector3, way: Vector3, side: Vector3, color: Color3, quality: number) -> ()
local buzz = 0

local MUZZLES: { [string]: Flash } = {
	-- a goo bubble pops
	GunPopper = function(at, way, _, color, quality)
		emit("Burst", at + way * 0.8, color:Lerp(WHITE, 0.3), 3.6, 1)
		if quality > 1 then
			emit("Drops", at + way, color, 0.9, 3)
		end
	end,
	-- a wide trumpet blast
	GunScatter = function(at, way, side, color, quality)
		emit("FxBoom", at + way * 1.6, color, 5.5, 1)
		if quality > 1 then
			for i = -2, 2 do
				Vfx.streak("Soft", at, at + (way + side * i * 0.2).Unit * (8 - math.abs(i)), if i % 2 == 0 then GOLD else color, 1.5, 0.12)
			end
			emit("Smoke", at + way * 2, CREAM, 3, 2)
		end
	end,
	-- wings: tiny sparks left and right in turn, now and then a shell
	GunBuzz = function(at, way, side, color, quality)
		buzz += 1
		local way2 = if buzz % 2 == 0 then side else -side
		emit("Flare", at + way * 0.6 + way2 * 0.5, color, 2.8, 1)
		if quality > 1 and buzz % 4 == 0 then
			Vfx.chunks(at - way, GOLD, 1, 0.35, 9, true, side)
		end
	end,
	-- a long cross of light
	GunRanger = function(at, way, side, color, quality)
		emit("FxImpact", at + way, color, 5.5, 1)
		if quality > 1 then
			Vfx.streak("Soft", at - side * 3.2, at + side * 3.2, color, 1.3, 0.12)
			Vfx.streak("Soft", at, at + way * 9, color:Lerp(WHITE, 0.4), 1.6, 0.12)
		end
	end,
	-- cold breath
	GunFrostray = function(at, way, _, color, quality)
		emit("Glow", at + way * 0.5, color, 3, 1)
		if quality > 1 then
			emit("Smoke", at + way * 1.5, WHITE, 1.6, 1)
		end
	end,
	-- fire in front, smoke out of the back
	GunBoomtube = function(at, way, _, _, quality)
		emit("FxFire", at + way * 1.6, HOT, 5.5, 1)
		emit("FxPuff", at - way * 5, CREAM, if quality > 1 then 6.5 else 4.5, 1)
	end,
	GunZapcoil = function(at, way, _, color, quality)
		emit("FxArc", at + way, color, 5, 1)
		if quality > 1 then
			emit("Spark", at + way, color:Lerp(WHITE, 0.5), 1.4, 3)
		end
	end,
	-- a handful of stars
	GunStarcannon = function(at, way, _, _, quality)
		emit("Burst", at + way, PINK, 4.2, 1)
		emit("Stars", at + way, GOLD, 2, if quality > 1 then 4 else 2)
	end,
	Turret = function(at, way, _, color)
		emit("Flare", at + way * 1.4, color, 2.6, 1)
	end,
	Drone = function(at, way, _, color)
		emit("Spark", at + way, color, 1.2, 2)
	end,
}

function GunFx.muzzle(fx: string, at: Vector3, way: Vector3, color: Color3, power: number, own: boolean)
	if not Small.may("Muzzle", own) then
		return
	end
	local flash = MUZZLES[fx]
	if flash then
		flash(at, way, way:Cross(UP), color, Vfx.quality(own))
	end
	if power >= 3 and Vfx.quality(own) > 1 then
		Vfx.streak("Soft", at, at + way * (3 + power), color, 0.8 + power * 0.12, 0.1)
	end
end

---------------------------------------------------------------------------
-- where it hits
---------------------------------------------------------------------------

local IMPACTS: { [string]: Flash } = {
	GunPopper = function(at, _, _, color, quality)
		emit("Goo", at, color, 3.6, 1)
		if quality > 1 then
			emit("Drops", at, color, 1.1, 3)
		end
	end,
	GunScatter = function(at, way, _, color, quality)
		emit("Spark", at, GOLD, 1.6, 2)
		if quality > 1 then
			Vfx.chunks(at - UP, color, 1, 0.55, 13, true, way)
		end
	end,
	GunBuzz = function(at, _, _, color)
		emit("Spark", at, color, 1.5, 2)
	end,
	-- it goes right through
	GunRanger = function(at, way, _, color, quality)
		emit("FxImpact", at, color, 6.5, 1)
		if quality > 1 then
			Vfx.streak("Soft", at - way, at + way * 7, color:Lerp(WHITE, 0.3), 1.7, 0.16)
		end
	end,
	GunFrostray = function(at, _, _, color)
		emit("Spark", at, color:Lerp(WHITE, 0.5), 1.8, 2)
	end,
	GunZapcoil = function(at, _, _, color)
		emit("FxArc", at, color, 6, 1)
	end,
	Turret = function(at, _, _, color)
		emit("Spark", at, color, 1.5, 2)
	end,
	Drone = function(at, _, _, color)
		emit("Spark", at, color, 1.5, 2)
	end,
}

function GunFx.impact(fx: string, at: Vector3, way: Vector3, color: Color3, own: boolean)
	local show = IMPACTS[fx]
	if show and Small.may("Impact", own) then
		show(at, way, way:Cross(UP), color, Vfx.quality(own))
	end
end

-- FROST RAY: a beam with a thread wound around it, frost where it ends
local wound = 0
function GunFx.beam(from: Vector3, to: Vector3, color: Color3, width: number, own: boolean)
	Vfx.streak("Soft", from, to, color:Lerp(rgb("2F7BFF"), 0.6), width * 4.6, 0.18)
	Vfx.beam(from, to, color, width)
	local along = to - from
	if Vfx.quality(own) > 1 and along.Magnitude > 2 then
		wound += 1
		local side = along.Unit:Cross(UP) * width * (if wound % 2 == 0 then 1.1 else -1.1)
		local a, b = from + along * 0.33 + side, from + along * 0.67 - side
		Vfx.streak("Core", from, a, WHITE, 0.35, 0.14)
		Vfx.streak("Core", a, b, WHITE, 0.35, 0.14)
		Vfx.streak("Core", b, to, WHITE, 0.35, 0.14)
	end
	if Small.may("Touch", own) then
		emit("FxFrost", to, color, 6, 1)
	end
end

---------------------------------------------------------------------------
-- booms. Radius is the real one: what stands inside was hit
---------------------------------------------------------------------------

type Boom = (at: Vector3, floor: Vector3, radius: number, color: Color3, own: boolean, level: number, big: boolean) -> ()

local function dressed(floor: Vector3, radius: number, own: boolean, big: boolean)
	local set = Small.set(floor, 0.9)
	Strokes.wall(set, GOLD, radius * 0.35, radius, if big then 3 else 1.8, 0.32)
	if big or Vfx.quality(own) == 3 then
		Strokes.broken(set, rgb("4A2A20"), HOT, radius * (if big then 1.7 else 1.2), 0.05, if big then 0.35 else 0.16)
	end
	return set
end

local BOOMS: { [string]: Boom } = {
	GunBoomtube = function(at, floor, radius, _, own)
		emit("FxBoom", at + UP * 1.5, HOT, radius * 1.6, 1)
		dressed(floor, radius, own, false)
		Vfx.chunks(floor, HOT, some(5, own), 0.8, 22, true)
	end,
	-- a star of needles, then a pink ring
	GunStarcannon = function(at, floor, radius, _, own)
		local set = Small.set(floor, 0.8)
		Strokes.star(set, { GOLD, WHITE, PINK }, some(10, own), radius * 1.05, 1.7, 1.6, 0.16)
		Strokes.ring(set, PINK, radius * 0.4, radius, 0.32, 0.06)
		emit("Burst", at + UP, GOLD, radius * 1.3, 1)
		emit("Stars", at + UP, GOLD, 4, some(7, own))
	end,
	-- bigger with every level. The last one of a full salvo breaks the floor
	Rockets = function(at, floor, radius, _, own, level, big)
		emit("FxBoom", at + UP * 2, HOT, radius * (if big then 2.1 else 1.2 + 0.08 * level), 1)
		local set = dressed(floor, radius, own, big)
		Vfx.chunks(floor, HOT, some(3 + level, own), 0.8, 22, true)
		if level >= 3 then
			Strokes.ring(set, WHITE, radius * 0.3, radius * 0.8, 0.3, 0.07)
		end
		if big then
			emit("Stars", at + UP * 2, GOLD, 5, some(10, own))
			Vfx.confetti(floor, some(14, own), 26, true)
		end
	end,
	-- steel flowers
	SpikeTrap = function(at, floor, radius, color, own)
		local set = Small.set(floor, 0.8)
		local count = some(8, own)
		for i = 1, count do
			local seat = Strokes.polar(i / count * math.pi * 2, radius * 0.55, -0.3) * CFrame.Angles(-0.7, i, 0)
			Strokes.spring(
				set,
				"Ice",
				if i % 2 == 0 then WHITE else color,
				seat,
				FxKit.size("Ice", 4, 7),
				{ grow = 0.07, stay = 0.18, gone = 0.2, look = { dull = true } }
			)
		end
		Strokes.wall(set, GOLD, radius * 0.3, radius, 2, 0.32)
		emit("FxImpact", at + UP * 2, WHITE, radius * 1.3, 1)
	end,
	-- everything it swallowed comes out again
	BlackHole = function(at, floor, radius, color, own)
		local set = Small.set(floor, 1)
		Strokes.core(set, color:Lerp(WHITE, 0.7), radius * 0.5, 2)
		Strokes.star(set, { color, PINK, WHITE }, some(12, own), radius * 1.05, 2, 2, 0.2)
		Strokes.wall(set, color, radius * 0.3, radius, 3.5, 0.4)
		emit("Stars", at + UP * 2, PINK, 5, some(9, own))
	end,
}

-- big: the last one of a salvo of the highest level
function GunFx.boom(fx: string, at: Vector3, radius: number, color: Color3, own: boolean, level: number, big: boolean)
	Vfx.cover(0.5)
	Vfx.shakeFrom(at, math.clamp(radius / 40, 0.08, 0.4) * (if own then 1 else 0.5) * (if big then 1.6 else 1), 0.22)
	local boom = BOOMS[fx]
	if boom and not Vfx.isBig() and Small.may("Boom", own) then
		boom(at, Vfx.floorUnder(at + UP * 0.5), radius, color, own, level, big)
	else -- how far it reached and that it hit is always to be seen
		Vfx.ring(at, radius * 1.1, color:Lerp(GOLD, 0.5), 0.3)
		Vfx.emit("Burst", at + UP * 1.5, color:Lerp(GOLD, 0.5), radius * 1.1, 1)
	end
end

---------------------------------------------------------------------------

function GunFx.start(parent: Folder)
	folder = parent
	table.clear(pools)
end

return GunFx
