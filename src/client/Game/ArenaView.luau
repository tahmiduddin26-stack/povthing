--!strict
-- Builds the arena on this client: floor tiles, walls, platforms and decoration from the world's Blender kit,
-- the centrepiece, the parkour gear in the planet's colours, plus the invisible parts players stand on. Moves the platforms every frame.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local GameConfig = require(Shared.GameConfig)
local ArenaGear = require(script.Parent.ArenaGear)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Worlds = require(Shared.Worlds)
local Bus = require(script.Parent.Parent.Bus)

type Stand = {
	platform: Arena.Platform,
	parts: { BasePart },
	offsets: { CFrame },
	collider: Part,
	colliderOffset: CFrame,
	moving: boolean,
	touched: number?,
	hold: number,
	sinking: boolean,
	pad: BasePart?,
	padHome: CFrame,
	spring: number,
}

local ArenaView = {}
ArenaView.origin = Vector3.zero
ArenaView.layout = nil :: Arena.Layout?

local LAND = 2000 -- the planet's surface around the arena, only seen from far above and past the outer tiles

local folder: Folder? = nil
local stands: { Stand } = {}

local function collider(size: Vector3, cf: CFrame, parent: Instance): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.Transparency = 1
	p.CastShadow = false
	p.Size = size
	p.CFrame = cf
	p.Parent = parent
	return p
end

-- puts all pieces of a model at a place and hands them back
local function put(name: string, cf: CFrame, parent: Instance, list: { BasePart }?, turnPiece: { [string]: CFrame }?, scale: Vector3?)
	for piece, data in Rigs.models[name].pieces do
		local part = Models.piece(name, piece)
		if scale then
			part.Size *= scale
			part.CFrame = cf * CFrame.new(data.center * scale)
			part.Name = piece
			part.Parent = parent
			if list then
				table.insert(list, part)
			end
			continue
		end
		local local_ = CFrame.new(data.center)
		if turnPiece and turnPiece[piece] then
			local_ = CFrame.new(data.joint) * turnPiece[piece] * CFrame.new(data.center - data.joint)
		end
		part.CFrame = cf * local_
		part.Name = piece
		part.Parent = parent
		if list then
			table.insert(list, part)
		end
	end
end

-- a disc in the colour of the planet, just under the tiles
local function buildLand(world: Worlds.World, origin: CFrame, parent: Folder)
	local land = Instance.new("Part")
	land.Name = "Land"
	land.Shape = Enum.PartType.Cylinder
	land.Anchored = true
	land.CanCollide, land.CanQuery, land.CanTouch, land.CastShadow = false, false, false, false
	land.Material = Enum.Material.SmoothPlastic
	land.Color = world.sky.ground
	land.Size = Vector3.new(1, LAND, LAND)
	land.CFrame = origin * CFrame.new(0, -1.7, 0) * CFrame.Angles(0, 0, math.pi / 2)
	land.Parent = parent
end

-- false when the arena was cleared again while it was being built
local function buildGround(world: Worlds.World, origin: CFrame, parent: Folder): boolean
	buildLand(world, origin, parent)
	local size = GameConfig.Arena.TileSize
	local tiles = GameConfig.Arena.Tiles + 4 -- two extra rows outside the walls
	for x = 1, tiles do
		for z = 1, tiles do
			local at = Vector3.new((x - tiles / 2 - 0.5) * size, -2, (z - tiles / 2 - 0.5) * size)
			put(`{world.kit}Tile`, origin * CFrame.new(at) * CFrame.Angles(0, math.pi / 2 * ((x * 3 + z * 5 + x * z) % 4), 0), parent)
		end
		if x % 3 == 0 then
			task.wait()
			if folder ~= parent then
				return false
			end
		end
	end
	local half = Arena.HALF
	for side = 0, 3 do
		local turn = CFrame.Angles(0, side * math.pi / 2, 0)
		for i = 0, half * 2 / 16 - 1 do
			put(`{world.kit}Wall`, origin * turn * CFrame.new(-half + 8 + i * 16, 0, -half - 2), parent)
		end
		collider(Vector3.new(half * 2 + 20, 90, 4), origin * turn * CFrame.new(0, 40, -Arena.PLAY_HALF - 4), parent)
	end
	collider(Vector3.new(half * 2 + 160, 6, half * 2 + 160), origin * CFrame.new(0, -3, 0), parent).Name = "Floor"
	return true
end

-- half width the kit's caps are made for
local MADE = { Pillar = 5.8, Tower = 6.4, Crumble = 4 } :: { [string]: number }

local function buildColumn(kit: string, base: CFrame, p: Arena.Platform, parent: Folder, parts: { BasePart })
	local cap = if p.kind == "Tower" then `{kit}Tower` elseif p.kind == "Crumble" then `{kit}Crumble` else `{kit}Cap`
	local depth = if p.kind == "Tower" then 6 elseif p.kind == "Crumble" then 2 else 3
	local kx, kz = p.half / MADE[p.kind], p.halfZ / MADE[p.kind]
	local quarter = p.id % 4
	local scale = if quarter % 2 == 0 then Vector3.new(kx, 1, kz) else Vector3.new(kz, 1, kx)
	put(cap, base * CFrame.new(0, p.top - depth, 0) * CFrame.Angles(0, math.pi / 2 * quarter, 0), parent, parts, nil, scale)
	local thin = if p.kind == "Crumble" then 0.62 else 1
	local y = p.top - depth - 8
	while y > -8 do
		put(`{kit}Column`, base * CFrame.new(0, y, 0), parent, parts, nil, Vector3.new(kx * thin, 1, kz * thin))
		y -= 8
	end
end

local function buildStand(world: Worlds.World, colors: ArenaGear.Colors, origin: CFrame, p: Arena.Platform, bare: boolean, parent: Folder): Stand
	local parts: { BasePart } = {}
	local W = world.kit
	local x, lift, z = Arena.place(p, 0)
	local base = origin * CFrame.new(x, lift, z)
	local thickness = 0 -- 0 = its collider reaches down to the floor
	if p.kind == "Solid" then
		if bare then
			ArenaGear.box(base, p, p.bottom or 0, colors, parent, parts)
		end
	elseif p.kind == "Slab" then
		ArenaGear.slab(base, p, colors, parent, parts)
	elseif p.kind == "Lift" or p.kind == "Orbit" then
		ArenaGear.floater(base, p, colors, parent, parts)
		thickness = 2.6
	elseif p.kind == "Bouncer" then
		put(`{W}Bouncer`, base * CFrame.Angles(0, math.pi / 2 * (p.id % 4), 0), parent, parts)
		ArenaGear.halo(base, p.half + 1.6, colors, parent)
	elseif p.kind == "Cannon" then
		put(
			`{W}Cannon`,
			base * CFrame.Angles(0, math.rad(p.angle), 0) * CFrame.Angles(0, math.pi, 0),
			parent,
			parts,
			{ Head = CFrame.Angles(math.rad(12), 0, 0) }
		)
		ArenaGear.halo(base, p.half + 1.6, colors, parent)
	elseif p.kind == "Mover" then
		local long, wide = if p.alongX then p.half else p.halfZ, if p.alongX then p.halfZ else p.half
		local turn = if p.alongX then CFrame.identity else CFrame.Angles(0, math.pi / 2, 0)
		put(`{W}Mover`, base * CFrame.new(0, p.top - 2, 0) * turn, parent, parts, nil, Vector3.new(long / 5.8, 1, wide / 3.8))
		thickness = 2
	else
		buildColumn(W, base, p, parent, parts)
	end

	local top = if p.kind == "Cannon" then 5 else p.top
	local size = Vector3.new(p.half * 2, if thickness > 0 then thickness else top - (p.bottom or 0), p.halfZ * 2)
	local part = collider(size, base * CFrame.new(0, top - size.Y / 2, 0), parent)
	part.Name = p.kind
	part:SetAttribute("Platform", p.id)

	local offsets = {}
	for _, m in parts do
		table.insert(offsets, base:ToObjectSpace(m.CFrame))
	end
	local pad = nil
	for _, m in parts do
		if m.Name == "Extra" then
			pad = m
		end
	end
	return {
		platform = p,
		parts = parts,
		offsets = offsets,
		collider = part,
		colliderOffset = base:ToObjectSpace(part.CFrame),
		moving = p.travel > 0,
		touched = nil,
		hold = p.hold,
		sinking = false,
		pad = pad,
		padHome = if pad then pad.CFrame else CFrame.identity,
		spring = 0,
	}
end

-- the centrepiece and the invisible boxes of its solid parts
local function buildLandmark(layout: Arena.Layout, colors: ArenaGear.Colors, origin: CFrame, bare: boolean, parent: Folder)
	local mark = layout.landmark
	if mark and not bare then
		put(mark.model, origin * CFrame.new(mark.x, 0, mark.z) * CFrame.Angles(0, math.rad(mark.turn), 0), parent)
	end
	for _, b in layout.scenery do
		local size = Vector3.new(b.half * 2, b.top - b.bottom, b.halfZ * 2)
		local part = collider(size, origin * CFrame.new(b.x, (b.top + b.bottom) / 2, b.z), parent)
		part.Name = "Scenery"
		if bare then
			part.Transparency = 0
			part.Material = Enum.Material.SmoothPlastic
			part.Color = colors.side
		end
	end
end

-- yields a few frames so phones never freeze. Stops by itself when clear() is called meanwhile
function ArenaView.build(worldIndex: number, seed: number, origin: Vector3)
	ArenaView.clear()
	local world = Worlds.list[worldIndex]
	local f = Instance.new("Folder")
	f.Name = "Arena"
	f.Parent = workspace
	folder = f
	ArenaView.origin = origin
	local layout = Arena.make(seed, worldIndex)
	ArenaView.layout = layout
	local at = CFrame.new(origin)
	if not buildGround(world, at, f) then
		return
	end
	local colors = ArenaGear.colors(world, worldIndex)
	local bare = layout.landmark ~= nil and Rigs.models[layout.landmark.model] == nil -- its mesh is not there yet: plain boxes
	buildLandmark(layout, colors, at, bare, f)
	for i, p in layout.platforms do
		table.insert(stands, buildStand(world, colors, at, p, bare, f))
		if i % 12 == 0 then
			task.wait()
			if folder ~= f then
				return
			end
		end
	end
	for i, feature in layout.features do
		ArenaGear.feature(feature, layout, colors, at, f)
		if i % 5 == 0 then
			task.wait()
			if folder ~= f then
				return
			end
		end
	end
	local props = {}
	local prefix = `{world.kit}Prop`
	for name in Rigs.models do
		if string.sub(name, 1, #prefix) == prefix then
			table.insert(props, name)
		end
	end
	if #props == 0 then
		return
	end
	table.sort(props)
	for _, prop in layout.props do
		put(props[(prop.index - 1) % #props + 1], at * CFrame.new(prop.x, 0, prop.z) * CFrame.Angles(0, math.rad(prop.turn), 0), f)
	end
end

function ArenaView.clear()
	if folder then
		folder:Destroy()
		folder = nil
	end
	table.clear(stands)
	ArenaGear.clear()
	ArenaView.layout = nil
end

-- the server says a platform was stepped on
function ArenaView.touch(id: number, at: number, hold: number)
	local s = stands[id]
	if s then
		if not s.touched then
			Bus.fire("PlatformCrack", s.collider.Position + Vector3.new(0, s.collider.Size.Y / 2, 0))
		end
		s.touched = at
		s.hold = hold
		s.sinking = false
	end
end

-- a player bounced: the pad jumps up
function ArenaView.kick(id: number)
	local s = stands[id]
	if s then
		s.spring = 1
	end
end

-- how far it has sunk right now
function ArenaView.dropOf(id: number, clock: number): number
	local s = stands[id]
	return if s and s.touched then (Arena.drop(s.platform, s.touched, s.hold, clock)) else 0
end

-- 0 = fresh, 1 = about to sink. Nil when it holds forever.
function ArenaView.strain(id: number, clock: number): number?
	local s = stands[id]
	if s and s.touched then
		return math.clamp((clock - s.touched) / s.hold, 0, 1)
	end
	return nil
end

function ArenaView.velocity(id: number, clock: number): Vector3
	local s = stands[id]
	if s and s.moving then
		local x0, y0, z0 = Arena.place(s.platform, clock)
		local x1, y1, z1 = Arena.place(s.platform, clock + 0.05)
		return Vector3.new((x1 - x0) / 0.05, (y1 - y0) / 0.05, (z1 - z0) / 0.05)
	end
	return Vector3.zero
end

local movedParts: { BasePart } = {}
local movedFrames: { CFrame } = {}

function ArenaView.step(clock: number, dt: number)
	table.clear(movedParts)
	table.clear(movedFrames)
	local origin = CFrame.new(ArenaView.origin)
	for _, s in stands do
		local p = s.platform
		if s.pad and s.spring > 0 then
			s.spring = math.max(s.spring - dt * 3, 0)
			local up = math.sin(s.spring * math.pi * 3) * s.spring * 1.6
			table.insert(movedParts, s.pad)
			table.insert(movedFrames, s.padHome * CFrame.new(0, up, 0))
		end
		if s.touched or s.moving then
			local x, lift, z = Arena.place(p, clock)
			local drop, tilt = 0, CFrame.identity
			if s.touched then
				local over
				drop, over = Arena.drop(p, s.touched, s.hold, clock)
				if over then
					s.touched = nil
				elseif drop == 0 then
					-- the longer it holds, the harder it shakes
					local k = math.clamp((clock - s.touched) / s.hold, 0, 1)
					local shake = k * k * 0.05
					tilt = CFrame.Angles(math.sin(clock * 47) * shake, 0, math.cos(clock * 41) * shake)
				elseif not s.sinking then
					s.sinking = true
					Bus.fire("PlatformSink", s.collider.Position + Vector3.new(0, s.collider.Size.Y / 2, 0))
				end
			end
			local steady = origin * CFrame.new(x, lift - drop, z)
			local at = steady * tilt
			for i, part in s.parts do
				table.insert(movedParts, part)
				table.insert(movedFrames, at * s.offsets[i])
			end
			table.insert(movedParts, s.collider)
			table.insert(movedFrames, steady * s.colliderOffset)
		end
	end
	ArenaGear.step(clock, movedParts, movedFrames)
	if #movedParts > 0 then
		workspace:BulkMoveTo(movedParts, movedFrames, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

return ArenaView
