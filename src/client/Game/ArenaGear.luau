--!strict
-- Draws the parkour gear of an arena: zip lines, rails, bars, walls, nets, fans, rings, ramps, slabs, lifts and orbiting platforms.
-- The meshes of the `parkour` set are almost white and get the planet's colours here.
-- Only walls, nets and ramps are solid. Everything else is air for players and rays.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Worlds = require(Shared.Worlds)

export type Colors = {
	accent: Color3, -- everything you can use
	deck: Color3, -- tops of slabs
	side: Color3, -- their sides, posts
}
type Rotor = { part: BasePart, home: CFrame }

local ArenaGear = {}

local WHITE = Color3.new(1, 1, 1)
local rotors: { Rotor } = {}

function ArenaGear.colors(world: Worlds.World, planet: number): Colors
	return {
		accent = Arena.accent(planet),
		deck = world.color:Lerp(WHITE, 0.45),
		side = world.sky.ground:Lerp(world.color, 0.4):Lerp(Color3.new(0, 0, 0), 0.15),
	}
end

local function plain(size: Vector3, cf: CFrame, color: Color3, parent: Instance): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.Material = Enum.Material.SmoothPlastic
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Color = color
	p.Size = size
	p.CFrame = cf
	p.Parent = parent
	return p
end

local function solid(p: BasePart)
	p.Transparency = 1
	p.CanCollide, p.CanQuery = true, true
end

-- A piece of a model in a colour. A MeshPart cannot tint its texture, the old FileMesh can (VertexColor).
local function piece(model: string, name: string, cf: CFrame, scale: Vector3, color: Color3, parent: Instance): Part
	local data = Rigs.models[model].pieces[name]
	local source = Models.piece(model, name)
	local part = plain(data.size * scale, cf * CFrame.new(data.center * scale), WHITE, parent)
	part.Name = `{model}{name}`
	local mesh = Instance.new("SpecialMesh")
	mesh.MeshType = Enum.MeshType.FileMesh
	mesh.MeshId = source.MeshId
	mesh.TextureId = source.TextureID
	mesh.VertexColor = Vector3.new(color.R, color.G, color.B)
	mesh.Scale = data.size * scale / source.MeshSize
	mesh.Parent = part
	source:Destroy()
	return part
end

local ONE = Vector3.one

-- a frame at `at` whose X axis runs along `direction` and whose Y axis points up as far as it can
local function along(at: Vector3, direction: Vector3): CFrame
	local right = direction.Unit
	local look = Vector3.new(right.Z, 0, -right.X).Unit
	return CFrame.fromMatrix(at, right, right:Cross(look))
end

-- something thin that stands on the floor and reaches up to `to`
local function pole(origin: CFrame, at: Vector3, thick: number, color: Color3, parent: Instance)
	if at.Y > 0.5 then
		plain(Vector3.new(thick, at.Y, thick), origin * CFrame.new(at.X, at.Y / 2, at.Z), color, parent)
	end
end

-- PLATFORMS (their parts are moved by ArenaView) -----------------------------------------------------------------------

function ArenaGear.box(base: CFrame, p: Arena.Platform, bottom: number, colors: Colors, parent: Instance, parts: { BasePart })
	table.insert(parts, plain(Vector3.new(p.half * 2, p.top - bottom, p.halfZ * 2), base * CFrame.new(0, (p.top + bottom) / 2, 0), colors.deck, parent))
end

function ArenaGear.slab(base: CFrame, p: Arena.Platform, colors: Colors, parent: Instance, parts: { BasePart })
	local long, wide = math.max(p.half, p.halfZ), math.min(p.half, p.halfZ)
	local turn = if p.half >= p.halfZ then CFrame.identity else CFrame.Angles(0, math.pi / 2, 0)
	table.insert(parts, piece("ParkSlab", "Body", base * CFrame.new(0, p.top - 3, 0) * turn, Vector3.new(long / 11, 1, wide / 6), colors.deck, parent))
	local tall = p.top - 2 + 1 -- a little into the floor
	table.insert(parts, plain(Vector3.new(p.half * 2 - 2.4, tall, p.halfZ * 2 - 2.4), base * CFrame.new(0, tall / 2 - 1, 0), colors.side, parent))
end

function ArenaGear.floater(base: CFrame, p: Arena.Platform, colors: Colors, parent: Instance, parts: { BasePart })
	local name = if p.kind == "Lift" then "ParkLift" else "ParkOrbit"
	local scale = Vector3.new(p.half / 6, 1, p.halfZ / 6)
	local spin = if p.kind == "Orbit" and not p.alongX then CFrame.identity else CFrame.Angles(0, math.pi, 0)
	table.insert(parts, piece(name, "Body", base * CFrame.new(0, p.top - 3, 0) * spin, scale, colors.accent, parent))
	if p.kind == "Lift" then
		local tall = p.travel + 6 -- the piston that pushes it up
		table.insert(parts, plain(Vector3.new(2.4, tall, 2.4), base * CFrame.new(0, p.top - 2.5 - tall / 2, 0), colors.side, parent))
	end
end

-- a bright ring on the floor round pads and cannons
function ArenaGear.halo(base: CFrame, radius: number, colors: Colors, parent: Instance)
	local disc = plain(Vector3.new(0.4, radius * 2, radius * 2), base * CFrame.new(0, 0.2, 0) * CFrame.Angles(0, 0, math.pi / 2), colors.accent, parent)
	disc.Shape = Enum.PartType.Cylinder
	disc.Material = Enum.Material.Neon
end

-- FEATURES ------------------------------------------------------------------------------------------------------------

type Draw = (f: Arena.Feature, layout: Arena.Layout, colors: Colors, origin: CFrame, parent: Instance) -> ()
local draw: { [string]: Draw } = {}

function draw.Zip(f, _, colors, origin, parent)
	local way = Vector3.new(f.b.X - f.a.X, 0, f.b.Z - f.a.Z).Unit
	for _, at in { f.a, f.b } do
		local foot = at - Vector3.yAxis * 9 -- the cable lies in the wheel of the post
		piece("ParkZipPost", "Body", origin * CFrame.lookAlong(foot, way), ONE, colors.accent, parent)
		pole(origin, foot + Vector3.yAxis * 0.5, 1.8, colors.side, parent)
	end
	local cable = f.b - f.a
	local rope = plain(Vector3.new(cable.Magnitude, 0.55, 0.55), origin * along((f.a + f.b) / 2, cable), colors.accent:Lerp(WHITE, 0.35), parent)
	rope.Shape = Enum.PartType.Cylinder
	rope.Material = Enum.Material.Neon
	piece("ParkZipHandle", "Body", origin * CFrame.lookAlong(f.a + cable.Unit * 3 - Vector3.yAxis * 3, way), ONE, colors.accent, parent)
end

local function covered(layout: Arena.Layout, at: Vector3): boolean
	for _, p in layout.platforms do
		if math.abs(at.X - p.x) < p.half + 1.5 and math.abs(at.Z - p.z) < p.halfZ + 1.5 then
			return true
		end
	end
	return false
end

function draw.Rail(f, layout, colors, origin, parent)
	local line = f.b - f.a
	local count = math.max(math.round(line.Magnitude / 16), 1)
	local frame = along(f.a, line)
	local piecelong = line.Magnitude / count
	for i = 1, count do
		piece("ParkRail", "Body", origin * frame * CFrame.new((i - 0.5) * piecelong, -1, 0), Vector3.new(piecelong / 16, 1, 1), colors.accent, parent)
	end
	local stands = math.max(math.round(line.Magnitude / 22), 1)
	for i = 0, stands do
		local inset = if i == 0 then 1 elseif i == stands then -1 else 0
		local foot = f.a + line * (i / stands) + line.Unit * inset - Vector3.yAxis * 4
		if inset ~= 0 or not covered(layout, foot) then
			piece("ParkRailPost", "Body", origin * (along(Vector3.zero, Vector3.new(line.X, 0, line.Z)) + foot), ONE, colors.accent, parent)
			pole(origin, foot + Vector3.yAxis * 0.3, 1.4, colors.side, parent)
		end
	end
end

function draw.Bar(f, _, colors, origin, parent)
	local line = f.b - f.a
	piece("ParkBar", "Body", origin * along((f.a + f.b) / 2 - Vector3.yAxis * 0.7, line), Vector3.new(line.Magnitude / 10, 1, 1), colors.accent, parent)
	for _, at in { f.a, f.b } do
		pole(origin, at + Vector3.yAxis * 0.7, 1, colors.side, parent)
	end
end

local function sheet(name: string, long: number, high: number): Draw
	return function(f, _, colors, origin, parent)
		local line = f.b - f.a
		local across, up = math.max(math.round(line.Magnitude / long), 1), math.max(math.round(f.height / high), 1)
		local wide, tall = line.Magnitude / across, f.height / up
		local frame = origin * along(f.a, line)
		for i = 1, across do
			for k = 0, up - 1 do
				piece(name, "Body", frame * CFrame.new((i - 0.5) * wide, k * tall, 0), Vector3.new(wide / long, tall / high, 1), colors.accent, parent)
			end
		end
		local wall = plain(Vector3.new(line.Magnitude, f.height, 2), frame * CFrame.new(line.Magnitude / 2, f.height / 2, 0), WHITE, parent)
		wall.Name = f.kind
		solid(wall)
	end
end
draw.Wall = sheet("ParkWall", 16, 14)
draw.Net = sheet("ParkNet", 8, 12)

function draw.Ramp(f, _, colors, origin, parent)
	local way = Vector3.new(f.b.X - f.a.X, 0, f.b.Z - f.a.Z)
	local long, high = way.Magnitude, f.b.Y - f.a.Y
	local middle = Vector3.new((f.a.X + f.b.X) / 2, f.a.Y, (f.a.Z + f.b.Z) / 2)
	if not f.bare then
		piece("ParkRamp", "Body", origin * CFrame.lookAlong(middle, way), Vector3.new(f.half / 6, high / 8, long / 16), colors.accent, parent)
	end
	local wedge = Instance.new("WedgePart") -- its high end is at +Z
	wedge.Anchored = true
	wedge.CanTouch, wedge.CastShadow = false, false
	wedge.Size = Vector3.new(f.half * 2, high, long)
	wedge.CFrame = origin * CFrame.lookAlong(middle + Vector3.yAxis * high / 2, -way)
	wedge.Name = "Ramp"
	solid(wedge)
	wedge.Parent = parent
end

function draw.Ring(f, _, colors, origin, parent)
	local way = Vector3.new(f.b.X - f.a.X, 0, f.b.Z - f.a.Z)
	piece("ParkRing", "Body", origin * CFrame.lookAlong(f.a - Vector3.yAxis * 6, way), ONE, colors.accent, parent)
	pole(origin, f.a - Vector3.yAxis * 5.3, 1.6, colors.side, parent)
end

function draw.Fan(f, _, colors, origin, parent)
	local base = origin * CFrame.new(f.a)
	piece("ParkFan", "Body", base, ONE, colors.accent, parent)
	local rotor = piece("ParkFan", "Extra", base, ONE, WHITE, parent)
	table.insert(rotors, { part = rotor, home = rotor.CFrame })
	-- the updraft: a pale column with streaks rushing up through it
	local column = plain(
		Vector3.new(f.height, f.half * 1.7, f.half * 1.7),
		base * CFrame.new(0, 2 + f.height / 2, 0) * CFrame.Angles(0, 0, math.pi / 2),
		colors.accent:Lerp(WHITE, 0.6),
		parent
	)
	column.Shape = Enum.PartType.Cylinder
	column.Transparency = 0.86
	local source = plain(Vector3.new(f.half * 1.5, 0.2, f.half * 1.5), base * CFrame.new(0, 2.4, 0), WHITE, parent)
	source.Transparency = 1
	local wind = Instance.new("ParticleEmitter")
	wind.Texture = GameConfig.Assets.Streak
	wind.Color = ColorSequence.new(WHITE, colors.accent)
	wind.LightEmission = 0.4
	wind.Orientation = Enum.ParticleOrientation.VelocityParallel
	wind.EmissionDirection = Enum.NormalId.Top
	wind.SpreadAngle = Vector2.new(3, 3)
	wind.Speed = NumberRange.new(f.height)
	wind.Lifetime = NumberRange.new(0.8, 1)
	wind.Rate = 12
	wind.Size = NumberSequence.new(2.4)
	wind.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1), NumberSequenceKeypoint.new(0.2, 0.35), NumberSequenceKeypoint.new(1, 1) })
	wind.Parent = source
end

function ArenaGear.feature(f: Arena.Feature, layout: Arena.Layout, colors: Colors, origin: CFrame, parent: Instance)
	draw[f.kind](f, layout, colors, origin, parent)
end

-- adds the spinning fans to the list of parts to move
function ArenaGear.step(clock: number, parts: { BasePart }, frames: { CFrame })
	local turn = CFrame.Angles(0, clock * 14 % (math.pi * 2), 0)
	for _, r in rotors do
		table.insert(parts, r.part)
		table.insert(frames, r.home * turn)
	end
end

function ArenaGear.clear()
	table.clear(rotors)
end

return ArenaGear
