--!strict
-- Draws the parkour gear of an arena: zip lines, rails, bars, walls, nets, fans, rings, ramps, slabs, lifts and orbiting platforms.
-- The meshes of the `parkour` set are almost white and get the planet's colours here.
-- The newer gear (wheels, metronomes, geysers, glass tubes, doors) comes from the `parkour2` set.
-- Only walls, nets and ramps are solid. Everything else is air for players and rays.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Blocks = require(Shared.Blocks)
local Curve = require(Shared.Layouts.Curve)
local GameConfig = require(Shared.GameConfig)
local GroundColors = require(Shared.GroundColors)
local Models = require(Shared.Models)
local Moves = require(Shared.Moves)
local Rigs = require(Shared.Rigs)
local Worlds = require(Shared.Worlds)
local Bus = require(script.Parent.Parent.Bus)

export type Colors = {
	accent: Color3, -- everything you can use
	deck: Color3, -- tops of slabs
	side: Color3, -- their sides, posts
	block: Blocks.Block, -- the big rocks
}
type Rotor = { part: BasePart, at: (clock: number) -> CFrame }
type Vent = { feature: Arena.Feature, place: Vector3, steam: ParticleEmitter, hiss: ParticleEmitter, last: number }

local ArenaGear = {}

local WHITE = Color3.new(1, 1, 1)
local rotors: { Rotor } = {}
local vents: { Vent } = {}

function ArenaGear.colors(world: Worlds.World, planet: number): Colors
	return {
		accent = Arena.accent(planet),
		deck = world.color:Lerp(WHITE, 0.45),
		side = world.sky.ground:Lerp(world.color, 0.4):Lerp(Color3.new(0, 0, 0), 0.15),
		block = Blocks.of(world.id, planet),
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
	table.insert(
		parts,
		plain(
			Vector3.new(p.half * 2, p.top - bottom, p.halfZ * 2),
			base * CFrame.new(0, (p.top + bottom) / 2, 0),
			GroundColors.shade(colors.deck, p.id),
			parent
		)
	)
end

function ArenaGear.slab(base: CFrame, p: Arena.Platform, colors: Colors, parent: Instance, parts: { BasePart })
	local long, wide = math.max(p.half, p.halfZ), math.min(p.half, p.halfZ)
	local turn = if p.half >= p.halfZ then CFrame.identity else CFrame.Angles(0, math.pi / 2, 0)
	table.insert(
		parts,
		piece("ParkSlab", "Body", base * CFrame.new(0, p.top - 3, 0) * turn, Vector3.new(long / 11, 1, wide / 6), GroundColors.shade(colors.deck, p.id), parent)
	)
	local tall = p.top - 2 + 1 -- a little into the floor
	table.insert(
		parts,
		plain(Vector3.new(p.half * 2 - 2.4, tall, p.halfZ * 2 - 2.4), base * CFrame.new(0, tall / 2 - 1, 0), GroundColors.shade(colors.side, p.id), parent)
	)
end

function ArenaGear.floater(base: CFrame, p: Arena.Platform, colors: Colors, parent: Instance, parts: { BasePart })
	if p.kind == "Wheel" then
		table.insert(parts, piece("ParkGondola", "Body", base * CFrame.new(0, p.top - 3, 0), Vector3.new(p.half / 5, 1, p.halfZ / 5), colors.accent, parent))
		return
	elseif p.kind == "Metronome" then
		local turn = if p.alongX then CFrame.identity else CFrame.Angles(0, math.pi / 2, 0)
		local size = Vector3.new(p.half / 5.5, 1, p.halfZ / 5.5)
		table.insert(parts, piece("ParkMetroDeck", "Body", base * CFrame.new(0, p.top - 2.6, 0) * turn, size, colors.accent, parent))
		return
	end
	local name = if p.kind == "Lift" then "ParkLift" else "ParkOrbit"
	local scale = Vector3.new(p.half / 6, 1, p.halfZ / 6)
	local spin = if p.kind == "Orbit" and not p.alongX then CFrame.identity else CFrame.Angles(0, math.pi, 0)
	table.insert(parts, piece(name, "Body", base * CFrame.new(0, p.top - 3, 0) * spin, scale, colors.accent, parent))
	if p.kind == "Lift" then
		local tall = p.travel + 6 -- the piston that pushes it up
		table.insert(parts, plain(Vector3.new(2.4, tall, 2.4), base * CFrame.new(0, p.top - 2.5 - tall / 2, 0), colors.side, parent))
	end
end

-- the shape that has to be stretched the least: half its length, half its width. All are 10 high
local ROCKS = { { "Ridge", 34, 11 }, { "Wide", 24, 14 }, { "Block", 15, 13 } } :: { { any } }

function ArenaGear.rock(base: CFrame, p: Arena.Platform, colors: Colors, parent: Instance, parts: { BasePart })
	local long, wide = math.max(p.half, p.halfZ), math.min(p.half, p.halfZ)
	local best, off = ROCKS[1], math.huge
	for _, r in ROCKS do
		local d = math.abs(math.log(long / wide * r[3] / r[2]))
		if d < off then
			best, off = r, d
		end
	end
	local bottom = p.bottom or 0
	local turn = (if p.half >= p.halfZ then 0 else 90) + p.id % 2 * 180
	local at = base * CFrame.new(0, bottom, 0) * CFrame.Angles(0, math.rad(turn), 0)
	local scale = Vector3.new(long / best[2], (p.top - bottom) / 10, wide / best[3])
	-- the higher, the more it changes colour: so it is easy to see what is on top
	local block, up = colors.block, math.clamp((p.top - 7) / 18, 0, 1)
	local name = block.kind .. best[1]
	table.insert(parts, piece(name, "Body", at, scale, GroundColors.shade(block.stone, p.id), parent))
	table.insert(parts, piece(name, "Extra", at, scale, GroundColors.shade(block.low:Lerp(block.high, up), p.id), parent))
	for _, part in parts do
		part.CastShadow = true
	end
end

-- CRACKS: thin dark lines on top of a rock that breaks and down its sides. The first few are there from the start, so it is easy to tell

local CRACK = Color3.fromRGB(38, 30, 34)

-- the lines of one stage, the same ones every time
function ArenaGear.cracks(base: CFrame, p: Arena.Platform, stage: number, colors: Colors, parent: Instance, parts: { BasePart })
	local rng = Random.new(p.id * 31 + stage)
	local color = colors.block.stone:Lerp(CRACK, 0.82)
	local wide = 0.45 + stage * 0.1
	for i = 1, 2 + stage do
		-- from somewhere on the edge to the middle
		local onX = rng:NextNumber() < p.half / (p.half + p.halfZ)
		local side = if (i + stage) % 2 == 0 then 1 else -1
		local along_ = rng:NextNumber(-0.8, 0.8)
		local x = if onX then along_ * p.half else side * (p.half - 0.3)
		local z = if onX then side * (p.halfZ - 0.3) else along_ * p.halfZ
		-- down the side
		local out = if onX then Vector3.new(0, 0, side) else Vector3.new(side, 0, 0)
		local tall = math.min(p.top - (p.bottom or 0), 9)
		local at = Vector3.new(x, p.top - 0.5, z) + out * 0.5
		for k = 1, 3 do
			local sideways = Vector3.new(math.abs(out.Z), 0, math.abs(out.X)) * rng:NextNumber(0.5, 1.6) * (if k % 2 == 0 then 1 else -1)
			local to = at - Vector3.yAxis * tall * 0.26 + sideways
			local line = plain(
				Vector3.new(wide * (1.1 - k * 0.2), 0.7, (to - at).Magnitude + 0.3),
				base * CFrame.lookAt(at, to, out) * CFrame.new(0, 0, -(to - at).Magnitude / 2),
				color,
				parent
			)
			table.insert(parts, line)
			at = to
		end
		-- over the top
		at = Vector3.new(x, p.top + 0.05, z)
		local goal = Vector3.new(-x * 0.15, at.Y, -z * 0.15)
		local steps = 3 + math.floor(math.max(p.half, p.halfZ) / 9)
		for k = 1, steps do
			local way = goal - at
			local bend = way:Cross(Vector3.yAxis).Unit * rng:NextNumber(0.8, 2.4) * (if k % 2 == 0 then 1 else -1)
			local to = at + way / (steps - k + 1.6) + bend
			local long = (to - at).Magnitude
			table.insert(
				parts,
				plain(
					Vector3.new(wide * (1.15 - k / steps * 0.6), 0.12, long + 0.25),
					base * CFrame.lookAt(at, to) * CFrame.new(0, 0, -long / 2),
					color,
					parent
				)
			)
			at = to
		end
	end
end

-- what is left of a broken rock: a few low lumps of it, nothing to climb and nothing in the way
function ArenaGear.rubble(base: CFrame, p: Arena.Platform, colors: Colors, parent: Instance)
	local rng = Random.new(p.id * 77)
	local name = colors.block.kind .. "Block"
	local color = GroundColors.shade(colors.block.stone, p.id):Lerp(WHITE, 0.4) -- the core of the mesh is dark
	for _ = 1, math.clamp(math.floor(p.half * p.halfZ / 28), 5, 11) do
		local size = rng:NextNumber(1.6, 3.4)
		local at = base
			* CFrame.new(rng:NextNumber(-0.85, 0.85) * p.half, (p.bottom or 0) + size * 0.1, rng:NextNumber(-0.85, 0.85) * p.halfZ)
			* CFrame.Angles(0, rng:NextNumber(0, 6.28), 0)
			* CFrame.Angles(math.pi / 2 + rng:NextNumber(-0.5, 0.5), 0, rng:NextNumber(-0.4, 0.4)) -- on its side, there it is made of blocks
			* CFrame.new(0, -size * 0.35, 0)
		piece(name, "Body", at, Vector3.new(size / 21, size / 14, size / 21), color, parent)
	end
end

-- a rock gets darker the more it is worn, 0 to 1
function ArenaGear.wear(parts: { BasePart }, worn: number)
	for _, part in parts do
		local mesh = part:FindFirstChildOfClass("SpecialMesh")
		if mesh then
			local fresh = part:GetAttribute("Fresh") :: Vector3?
			if not fresh then
				fresh = mesh.VertexColor
				part:SetAttribute("Fresh", fresh)
			end
			mesh.VertexColor = (fresh :: Vector3) * (1 - 0.3 * worn)
		end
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
	local home = rotor.CFrame
	table.insert(rotors, {
		part = rotor,
		at = function(clock)
			return home * CFrame.Angles(0, clock * 14 % (math.pi * 2), 0)
		end,
	})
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

-- turns the X axis of a model to the way a wheel or a metronome moves
local function facing(alongX: boolean): CFrame
	return if alongX then CFrame.identity else CFrame.Angles(0, -math.pi / 2, 0)
end

-- two rims with the cabins between them, a pair of legs before and behind
function draw.WheelFrame(f, layout, colors, origin, parent)
	local p = layout.platforms[f.platform :: number]
	local axle = origin * CFrame.new(f.a) * facing(p.alongX)
	local size = Vector3.new(f.height / 14, f.height / 14, 1.4)
	for side = -1, 1, 2 do
		local home = axle * CFrame.new(0, 0, side * (f.half + 1))
		local rim = piece("ParkWheel", "Body", home, size, colors.accent, parent)
		local off = home:ToObjectSpace(rim.CFrame)
		table.insert(rotors, {
			part = rim,
			at = function(clock)
				return home * CFrame.Angles(0, 0, Arena.turn(p, clock)) * off
			end,
		})
		local foot = axle * CFrame.new(0, -f.a.Y, side * (f.half + 2.9))
		piece("ParkWheelLeg", "Body", foot, Vector3.new(1, f.a.Y / 20, 1), colors.side:Lerp(WHITE, 0.35), parent)
	end
	local pin = plain(Vector3.new(f.half * 2 + 7.4, 2, 2), axle * CFrame.Angles(0, math.pi / 2, 0), colors.accent, parent)
	pin.Shape = Enum.PartType.Cylinder
end

function draw.Arm(f, layout, colors, origin, parent)
	local p = layout.platforms[f.platform :: number]
	local foot = origin * CFrame.new(f.a) * facing(p.alongX)
	piece("ParkMetroBase", "Body", foot, ONE, colors.side:Lerp(WHITE, 0.35), parent)
	local joint = 2.4 -- the slot of the base begins here
	local arm = piece("ParkMetroArm", "Body", foot, Vector3.new(1.9, (f.height - 2.2 - joint) / 16, 1.9), colors.accent, parent)
	local off = foot:ToObjectSpace(arm.CFrame)
	table.insert(rotors, {
		part = arm,
		at = function(clock)
			local lean = Arena.lean(p, clock) -- the deck circles round the floor, the arm has to reach it from the joint
			local x, y = math.sin(lean) * f.height, math.cos(lean) * f.height - 2.2
			return foot * CFrame.new(0, joint, 0) * CFrame.Angles(0, 0, -math.atan2(x, y - joint)) * off
		end,
	})
end

local function jet(name: string, source: BasePart, speed: number, life: number, rate: number, size: number, color: Color3): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Name = name
	e.Texture = GameConfig.Assets.Smoke
	e.Color = ColorSequence.new(WHITE, color)
	e.LightEmission = 0.35
	e.EmissionDirection = Enum.NormalId.Top
	e.SpreadAngle = Vector2.new(9, 9)
	e.Speed = NumberRange.new(speed * 0.8, speed)
	e.Drag = 1.5
	e.Lifetime = NumberRange.new(life * 0.7, life)
	e.Rate = rate
	e.Rotation = NumberRange.new(0, 360)
	e.Size = NumberSequence.new(size * 0.5, size)
	e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.2), NumberSequenceKeypoint.new(0.7, 0.5), NumberSequenceKeypoint.new(1, 1) })
	e.Enabled = false
	e.Parent = source
	return e
end

function draw.Geyser(f, _, colors, origin, parent)
	local base = origin * CFrame.new(f.a)
	local way = Vector3.new(f.b.X - f.a.X, 0, f.b.Z - f.a.Z)
	piece("ParkGeyser", "Body", base * CFrame.lookAlong(Vector3.zero, way), ONE, colors.accent, parent)
	local lid = piece("ParkGeyser", "Extra", base, ONE, WHITE, parent)
	local home = lid.CFrame
	table.insert(rotors, {
		part = lid,
		at = function(clock)
			local t = Moves.geyser(f, clock)
			local G = Moves.Geyser
			if t < G.Burst then -- dances on the steam
				return home * CFrame.new(0, 9 * math.sin(t / G.Burst * math.pi), 0) * CFrame.Angles(math.sin(clock * 23) * 0.3, clock * 9, 0)
			elseif t > G.Beat - G.Tell then
				return home * CFrame.new(0, math.abs(math.sin(clock * 34)) * 0.4, 0)
			end
			return home
		end,
	})
	local source = plain(Vector3.new(3, 0.2, 3), base * CFrame.new(0, 2, 0), WHITE, parent)
	source.Transparency = 1
	table.insert(vents, {
		feature = f,
		place = source.Position,
		steam = jet("Steam", source, 62, 0.8, 70, 7, colors.accent:Lerp(WHITE, 0.6)),
		hiss = jet("Hiss", source, 14, 0.6, 14, 3, WHITE),
		last = 0,
	})
end

function draw.Tube(f, _, colors, origin, parent)
	local length, last = 0, f.a
	for i = 1, 20 do
		local at = Curve.at(f, i / 20)
		length += (at - last).Magnitude
		last = at
	end
	for k = 0, 1 do
		local out = Curve.slope(f, k).Unit * (if k == 0 then -1 else 1)
		piece("ParkTubeMouth", "Body", origin * CFrame.lookAlong(Curve.at(f, k), out), ONE, colors.accent, parent)
	end
	local count = math.clamp(math.round(length / 7), 5, 16)
	for i = 1, count do
		local a, b = Curve.at(f, (i - 1) / count), Curve.at(f, i / count)
		local glass = plain(Vector3.new((b - a).Magnitude + 0.3, 5.8, 5.8), origin * along((a + b) / 2, b - a), colors.accent:Lerp(WHITE, 0.75), parent)
		glass.Shape = Enum.PartType.Cylinder
		glass.Transparency = 0.74
		if i < count then
			piece("ParkTubeRing", "Body", origin * CFrame.lookAlong(b, Curve.slope(f, i / count)), ONE, colors.accent, parent)
		end
	end
	for _, k in { 0.32, 0.68 } do
		local at = Curve.at(f, k)
		plain(Vector3.new(1.2, at.Y - 3, 1.2), origin * CFrame.new(at.X, (at.Y - 3) / 2, at.Z), colors.side, parent)
	end
end

function draw.Portal(f, _, colors, origin, parent)
	for _, door in { { f.a, f.half }, { f.b, f.height } } do
		local at, turn = door[1] :: Vector3, door[2] :: number
		local frame = origin * CFrame.new(at) * CFrame.Angles(0, math.rad(turn), 0)
		piece("ParkPortal", "Body", frame, ONE, colors.accent, parent)
		pole(origin, at, 3, colors.side, parent)
		local swirl = piece("ParkPortal", "Extra", frame, ONE, colors.accent:Lerp(WHITE, 0.4), parent)
		swirl.Material = Enum.Material.Neon
		local home = swirl.CFrame
		table.insert(rotors, {
			part = swirl,
			at = function(clock)
				return home * CFrame.new(0, 0, math.sin(clock * 3) * 0.15)
			end,
		})
		local sparkle = Instance.new("ParticleEmitter")
		sparkle.Texture = GameConfig.Assets.Glow
		sparkle.Color = ColorSequence.new(WHITE, colors.accent)
		sparkle.LightEmission = 0.8
		sparkle.Size = NumberSequence.new(1.1, 0)
		sparkle.Lifetime = NumberRange.new(0.6, 1)
		sparkle.Speed = NumberRange.new(3, 6)
		sparkle.Rate = 7
		sparkle.Parent = swirl
	end
end

function ArenaGear.feature(f: Arena.Feature, layout: Arena.Layout, colors: Colors, origin: CFrame, parent: Instance)
	draw[f.kind](f, layout, colors, origin, parent)
end

-- adds everything that turns to the list of parts to move, and lets the geysers blow
function ArenaGear.step(clock: number, parts: { BasePart }, frames: { CFrame })
	for _, r in rotors do
		table.insert(parts, r.part)
		table.insert(frames, r.at(clock))
	end
	local G = Moves.Geyser
	for _, v in vents do
		local t = Moves.geyser(v.feature, clock)
		local telling = t > G.Beat - G.Tell
		v.steam.Enabled, v.hiss.Enabled = t < G.Burst, telling
		if telling and v.last <= G.Beat - G.Tell then
			Bus.fire("GeyserHiss", v.place)
		elseif t < v.last then
			Bus.fire("GeyserBurst", v.place)
		end
		v.last = t
	end
end

ArenaGear.piece, ArenaGear.plain, ArenaGear.along = piece, plain, along -- the hub builds its rail with them

function ArenaGear.clear()
	table.clear(rotors)
	table.clear(vents)
end

return ArenaGear
