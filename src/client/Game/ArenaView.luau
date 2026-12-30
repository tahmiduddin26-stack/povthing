--!strict
-- Builds the arena on this client: floor tiles, walls, platforms and decoration from the world's Blender kit,
-- the centrepiece, the parkour gear in the planet's colours, plus the invisible parts players stand on. Moves the platforms every frame.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local GameConfig = require(Shared.GameConfig)
local Brittle = require(Shared.Brittle)
local Anchors = require(script.Parent.Anchors)
local ArenaGear = require(script.Parent.ArenaGear)
local GroundColors = require(Shared.GroundColors)
local GroundTones = require(script.Parent.GroundTones)
local Slices = require(script.Parent.Slices)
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
	stage: number, -- rocks that break: how far the cracks are
	jolt: number, -- something hit it just now, 1 to 0
	broken: boolean, -- nothing but rubble
	sinking: boolean,
	fade: number, -- rocks: 0 = drawn, 1 = as clear as it gets
	pad: BasePart?,
	padHome: CFrame,
	spring: number,
}

local ArenaView = {}
ArenaView.origin = Vector3.zero
ArenaView.clock = 0 -- the run clock of this frame
ArenaView.area = 1 -- which part of the planet stands here, 1 to 5 like the sectors
ArenaView.layout = nil :: Arena.Layout?
ArenaView.flow = true -- stick and JUMP only, see GameConfig.Flow
ArenaView.anchors = nil :: Anchors.View? -- the hook anchors, client/Game/Swinger lights them up

local LAND = 2000 -- the planet's surface around the arena, only seen from far above and past the outer tiles

local folder: Folder? = nil
local stands: { Stand } = {}
local gear: ArenaGear.Colors? = nil -- the colours of this planet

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

local TILE = -2.16 -- the floor tiles lie a little low: their painted details would touch the tones on the ground (GroundTones) and flicker
local TALL = 1.8 -- studs: scenery from this height on throws a shadow, flowers and floor pieces do not

-- puts all pieces of a model at a place and hands them back. `tint` colours its texture, only together with `scale`
local function put(name: string, cf: CFrame, parent: Instance, list: { BasePart }?, turnPiece: { [string]: CFrame }?, scale: Vector3?, tint: Color3?)
	for piece, data in Rigs.models[name].pieces do
		if scale and tint then
			local part = ArenaGear.piece(name, piece, cf, scale, tint, parent)
			part.CastShadow = part.Size.Y > TALL
			part.Name = piece
			if list then
				table.insert(list, part)
			end
			continue
		end
		local part = Models.piece(name, piece)
		if scale then
			part.Size *= scale
			part.CastShadow = part.Size.Y > TALL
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
		part.CastShadow = part.Size.Y > TALL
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

-- between two pieces of the arena: a pause when this frame had enough. False when the arena was cleared meanwhile
local function goOn(mine: Folder): boolean
	return not Slices.rest() or folder == mine
end

-- false when the arena was cleared again while it was being built
local function buildGround(world: Worlds.World, layout: Arena.Layout, origin: CFrame, parent: Folder): boolean
	buildLand(world, origin, parent)
	local half = layout.half
	local size = half * 2 / GameConfig.Arena.Tiles
	local wide = if size == GameConfig.Arena.TileSize then nil else Vector3.new(size / GameConfig.Arena.TileSize, 1, size / GameConfig.Arena.TileSize)
	local tiles = GameConfig.Arena.Tiles + 4 -- two extra rows outside the walls
	for x = 1, tiles do
		for z = 1, tiles do
			if not goOn(parent) then
				return false
			end
			local at = Vector3.new((x - tiles / 2 - 0.5) * size, TILE, (z - tiles / 2 - 0.5) * size)
			put(`{world.kit}Tile`, origin * CFrame.new(at) * CFrame.Angles(0, math.pi / 2 * ((x * 3 + z * 5 + x * z) % 4), 0), parent, nil, nil, wide)
		end
	end
	for side = 0, 3 do
		local turn = CFrame.Angles(0, side * math.pi / 2, 0)
		for i = 0, half * 2 / 16 - 1 do
			if not goOn(parent) then
				return false
			end
			put(`{world.kit}Wall`, origin * turn * CFrame.new(-half + 8 + i * 16, 0, -half - 2), parent)
		end
		-- 3 studs behind the last place for a platform: a hero fits through there
		collider(Vector3.new(half * 2 + 20, 90, 4), origin * turn * CFrame.new(0, 40, -layout.play - 5), parent).Name = "Edge"
	end
	collider(Vector3.new(half * 2 + 160, 6, half * 2 + 160), origin * CFrame.new(0, -3, 0), parent).Name = "Floor"
	return true
end

-- half width the kit's caps are made for
local MADE = { Pillar = 5.8, Tower = 6.4, Crumble = 4 } :: { [string]: number }

local function buildColumn(kit: string, base: CFrame, p: Arena.Platform, tint: Color3?, parent: Folder, parts: { BasePart })
	local cap = if p.kind == "Tower" then `{kit}Tower` elseif p.kind == "Crumble" then `{kit}Crumble` else `{kit}Cap`
	local depth = if p.kind == "Tower" then 6 elseif p.kind == "Crumble" then 2 else 3
	local kx, kz = p.half / MADE[p.kind], p.halfZ / MADE[p.kind]
	local quarter = p.id % 4
	local scale = if quarter % 2 == 0 then Vector3.new(kx, 1, kz) else Vector3.new(kz, 1, kx)
	put(cap, base * CFrame.new(0, p.top - depth, 0) * CFrame.Angles(0, math.pi / 2 * quarter, 0), parent, parts, nil, scale, tint)
	local thin = if p.kind == "Crumble" then 0.62 else 1
	local y = p.top - depth - 8
	while y > -8 do
		put(`{kit}Column`, base * CFrame.new(0, y, 0), parent, parts, nil, Vector3.new(kx * thin, 1, kz * thin), tint)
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
	elseif p.kind == "Rock" then
		ArenaGear.rock(base, p, colors, parent, parts)
		if p.brittle then
			ArenaGear.cracks(base, p, 0, colors, parent, parts)
		end
	elseif p.kind == "Slab" then
		ArenaGear.slab(base, p, colors, parent, parts)
	elseif p.kind == "Lift" or p.kind == "Orbit" or p.kind == "Wheel" or p.kind == "Metronome" then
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
		put(
			`{W}Mover`,
			base * CFrame.new(0, p.top - 2, 0) * turn,
			parent,
			parts,
			nil,
			Vector3.new(long / 5.8, 1, wide / 3.8),
			GroundColors.tint(colors.deck, p.id)
		)
		thickness = 2
	else
		local tint = if p.kind == "Crumble" then nil else GroundColors.tint(colors.deck, p.id) -- crumbling ones must stay easy to tell
		buildColumn(W, base, p, tint, parent, parts)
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
		stage = 0,
		jolt = 0,
		broken = false,
		sinking = false,
		fade = 0,
		pad = pad,
		padHome = if pad then pad.CFrame else CFrame.identity,
		spring = 0,
	}
end

-- the centrepiece and the invisible boxes of its solid parts
local function buildLandmark(layout: Arena.Layout, colors: ArenaGear.Colors, origin: CFrame, bare: boolean, parent: Folder)
	local mark = layout.landmark
	if mark and not bare then
		put(
			mark.model,
			origin * CFrame.new(mark.x, 0, mark.z) * CFrame.Angles(0, math.rad(mark.turn), 0),
			parent,
			nil,
			nil,
			if layout.scale == 1 then nil else Vector3.new(layout.scale, 1, layout.scale)
		)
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
-- area: which part of the planet, 1 to 5 like the sectors
function ArenaView.build(worldIndex: number, seed: number, origin: Vector3, area: number)
	ArenaView.clear()
	local world = Worlds.list[worldIndex]
	local f = Instance.new("Folder")
	f.Name = "Arena"
	f.Parent = workspace
	folder = f
	ArenaView.origin, ArenaView.area = origin, area
	local layout = Arena.make(seed, worldIndex, area)
	ArenaView.layout = layout
	ArenaView.flow = GameConfig.Flow.Planets[worldIndex] == true
	local at = CFrame.new(origin)
	if not buildGround(world, layout, at, f) then
		return
	end
	GroundTones.build(worldIndex, area, at, f, layout.half / Arena.HALF)
	local colors = ArenaGear.colors(world, worldIndex)
	gear = colors
	local bare = layout.landmark ~= nil and Rigs.models[layout.landmark.model] == nil -- its mesh is not there yet: plain boxes
	buildLandmark(layout, colors, at, bare, f)
	for _, p in layout.platforms do
		if not goOn(f) then
			return
		end
		table.insert(stands, buildStand(world, colors, at, p, bare, f))
	end
	for _, feature in layout.features do
		if not goOn(f) then
			return
		end
		ArenaGear.feature(feature, layout, colors, at, f)
	end
	ArenaView.anchors = Anchors.build(layout.anchors, origin, f)
	local kinds = {}
	local prefix = `{world.kit}Prop`
	for name in Rigs.models do
		if string.sub(name, 1, #prefix) == prefix then
			table.insert(kinds, name)
		end
	end
	if #kinds == 0 then
		return
	end
	table.sort(kinds)
	for _, prop in layout.props do
		if not goOn(f) then
			return
		end
		put(kinds[(prop.index - 1) % #kinds + 1], at * CFrame.new(prop.x, 0, prop.z) * CFrame.Angles(0, math.rad(prop.turn), 0), f)
	end
end

local hidden: { [Stand]: boolean } = {}
local props: { BasePart } = {} -- poles, plants and other small things around the hero of a close shot
local gone: { BasePart } = {} -- those of them that are not drawn now
local NEAR, SMALL = 45, 40

local function setHidden(s: Stand, on: boolean)
	for _, m in s.parts do
		m.LocalTransparencyModifier = if on then 1 else s.fade * GameConfig.Flow.Fade
	end
end

-- does the line pass through this box, or closer than `room` to it?
local function crosses(box: BasePart, from: Vector3, to: Vector3, room: number): boolean
	local a, b = box.CFrame:PointToObjectSpace(from), box.CFrame:PointToObjectSpace(to)
	local half, way = box.Size / 2 + Vector3.one * room, b - a
	local first, last = 0, 1
	for _, axis in { "X", "Y", "Z" } do
		local p, d, h = (a :: any)[axis] :: number, (way :: any)[axis] :: number, (half :: any)[axis] :: number
		if math.abs(d) < 1e-4 then
			if math.abs(p) > h then
				return false
			end
		else
			local k1, k2 = (-h - p) / d, (h - p) / d
			first, last = math.max(first, math.min(k1, k2)), math.min(last, math.max(k1, k2))
		end
	end
	return first <= last
end

-- a close shot of a hero at `at` begins
function ArenaView.prepare(at: Vector3)
	ArenaView.reveal()
	table.clear(props)
	local mine: { [BasePart]: boolean } = {}
	for _, s in stands do
		for _, m in s.parts do
			mine[m] = true
		end
	end
	for _, p in if folder then folder:GetDescendants() else {} do
		if p:IsA("BasePart") and p.Name ~= "Tone" and not mine[p] and p.Transparency < 1 and p.LocalTransparencyModifier == 0 then
			local size = p.Size
			local top = p.Position.Y + math.max(size.X, size.Y, size.Z) / 2
			if (p.Position - at).Magnitude < NEAR and math.max(size.X, size.Y, size.Z) < SMALL and top > at.Y and p.Position.Y > ArenaView.origin.Y then
				table.insert(props, p)
			end
		end
	end
end

-- platforms and props between a close camera and the hero are not drawn until reveal(). They stay solid
function ArenaView.unveil(eye: Vector3, target: Vector3)
	for _, s in stands do
		if not hidden[s] and crosses(s.collider, eye, target, 2) then
			hidden[s] = true
			setHidden(s, true)
		end
	end
	for i = #props, 1, -1 do
		local p = props[i]
		if crosses(p, eye, target, 1.5) then
			p.LocalTransparencyModifier = 1
			table.insert(gone, p)
			table.remove(props, i)
		end
	end
end

function ArenaView.reveal()
	for s in hidden do
		setHidden(s, false)
	end
	table.clear(hidden)
	for _, p in gone do
		p.LocalTransparencyModifier = 0
	end
	table.clear(gone)
end

-- rocks between the usual camera and the hero turn clear, every frame
function ArenaView.seeThrough(eye: Vector3, hero: Vector3, dt: number)
	local k = 1 - math.exp(-9 * dt)
	for _, s in stands do
		if s.platform.kind ~= "Rock" or hidden[s] then
			continue
		end
		local want = if crosses(s.collider, eye, hero, 0.5) and hero.Y < s.collider.Position.Y + s.collider.Size.Y / 2 + 2 then 1 else 0
		if want == s.fade then
			continue
		end
		s.fade += (want - s.fade) * k
		if math.abs(want - s.fade) < 0.02 then
			s.fade = want
		end
		for _, m in s.parts do
			m.LocalTransparencyModifier = s.fade * GameConfig.Flow.Fade
		end
	end
end

-- what a close camera has to go around: everything solid but the platforms, the floor and the invisible edge
function ArenaView.solids(): { Instance }
	local list = {}
	for _, p in if folder then folder:GetChildren() else {} do
		if p:IsA("BasePart") and p.CanCollide and p.Name ~= "Edge" and p.Name ~= "Floor" and p:GetAttribute("Platform") == nil then
			table.insert(list, p)
		end
	end
	return list
end

function ArenaView.clear()
	table.clear(hidden)
	table.clear(props)
	table.clear(gone)
	if folder then
		folder:Destroy()
		folder = nil
	end
	table.clear(stands)
	ArenaGear.clear()
	GroundTones.clear()
	ArenaView.layout, ArenaView.anchors = nil, nil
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

-- a rock that breaks wears out: new cracks at every stage. at = where something hit it
function ArenaView.chip(id: number, wear: number, at: Vector3?)
	local s = stands[id]
	local colors, parent = gear, folder
	if not s or not colors or not parent or s.broken then
		return
	end
	local top = s.collider.Position + Vector3.new(0, s.collider.Size.Y / 2, 0)
	local base = CFrame.new(ArenaView.origin + Vector3.new(s.platform.x, 0, s.platform.z))
	local stage = Brittle.stage(wear)
	if at then
		s.jolt = 1
		Bus.fire("RockChip", ArenaView.origin + at, colors.block.stone)
	end
	if stage <= s.stage then
		return
	end
	for i = s.stage + 1, stage do
		local lines: { BasePart } = {}
		ArenaGear.cracks(base, s.platform, i, colors, parent, lines)
		for _, line in lines do
			table.insert(s.parts, line)
			table.insert(s.offsets, base:ToObjectSpace(line.CFrame))
			line.LocalTransparencyModifier = if hidden[s] then 1 else s.fade * GameConfig.Flow.Fade
		end
	end
	s.stage, s.jolt = stage, 1
	ArenaGear.wear(s.parts, stage / GameConfig.Brittle.Stages)
	Bus.fire("PlatformCrack", top)
end

-- it goes down in pieces
local function shatter(s: Stand, base: CFrame)
	local p = s.platform
	if gear and folder then
		ArenaGear.rubble(base, p, gear, folder)
		Bus.fire("RockBreak", base.Position + Vector3.new(0, p.top, 0), Vector3.new(p.half, p.top - (p.bottom or 0), p.halfZ), gear.block.stone)
	end
end

-- gone for good: not drawn, not solid, not moved any more
local function bury(s: Stand)
	s.broken = true
	for _, part in s.parts do
		part:Destroy()
	end
	table.clear(s.parts)
	table.clear(s.offsets)
	s.collider.CanCollide, s.collider.CanQuery = false, false
end

-- a player bounced: the pad jumps up
function ArenaView.kick(id: number)
	local s = stands[id]
	if s then
		s.spring = 1
	end
end

-- is it a rock that breaks and stands somebody at this place on it?
function ArenaView.below(id: number, at: Vector3): boolean
	local s = stands[id]
	if not s or not s.platform.brittle then
		return false
	end
	local half, off = s.collider.Size / 2, at - s.collider.Position
	return math.abs(off.X) < half.X + 1 and math.abs(off.Z) < half.Z + 1 and math.abs(off.Y - half.Y) < 2
end

-- how far it has sunk right now
function ArenaView.dropOf(id: number, clock: number): number
	local s = stands[id]
	return if s and s.touched then (Arena.drop(s.platform, s.touched, s.hold, clock)) else 0
end

-- the invisible box of a platform that is coming up again after sinking, nil = it is not
function ArenaView.rising(id: number, clock: number): BasePart?
	local s = stands[id]
	local t = if s and s.touched then clock - s.touched - s.hold else 0
	return if s and t >= GameConfig.Platform.SinkTime + GameConfig.Platform.DownTime then s.collider else nil
end

-- 0 = fresh, 1 = about to sink. Nil when it holds forever.
function ArenaView.strain(id: number, clock: number): number?
	local s = stands[id]
	if s and s.touched and not s.broken then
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
	ArenaView.clock = clock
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
		if s.broken then
			continue
		end
		if s.touched or s.moving or s.jolt > 0 then
			local x, lift, z = Arena.place(p, clock)
			local drop, tilt = 0, CFrame.identity
			if s.jolt > 0 then
				s.jolt = math.max(s.jolt - dt * 4, 0)
				tilt = CFrame.new(math.sin(clock * 61) * s.jolt * 0.16, 0, math.cos(clock * 53) * s.jolt * 0.16)
			end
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
					if p.brittle then
						shatter(s, origin * CFrame.new(x, 0, z))
					end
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
			if p.brittle and s.sinking and s.touched and clock - s.touched - s.hold > GameConfig.Platform.SinkTime then
				bury(s)
			end
		end
	end
	ArenaGear.step(clock, movedParts, movedFrames)
	if #movedParts > 0 then
		workspace:BulkMoveTo(movedParts, movedFrames, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

return ArenaView
