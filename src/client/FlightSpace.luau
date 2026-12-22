--!strict
-- What a flight looks at: the planets with the patch of ground we stand on, clouds, moons and glow, the stars, the nebula and the light.
-- One set of parts serves both stages: `stage()` scales it up under the real arena or down to toys far away.
-- client/Flight decides when. clear() and dropSky() leave nothing behind, the light is given back by whoever read it.

local ContentProvider = game:GetService("ContentProvider")
local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Rigs = require(Shared.Rigs)
local Worlds = require(Shared.Worlds)
local FlightPath = require(script.Parent.FlightPath)
local UI = require(script.Parent.UI)

type Kind = "Body" | "Ground" | "Cloud" | "Moon" | "Air" | "Core"
type Piece = {
	part: BasePart,
	kind: Kind,
	size: Vector3, -- in planet radii, like everything here
	at: CFrame,
	scaled: CFrame, -- `at` on the stage of now
}
export type Planet = {
	index: number, -- 0 = the hub
	slot: number,
	centre: Vector3,
	pieces: { Piece },
	glows: { BillboardGui },
	glint: BasePart?,
	air: BasePart?,
	spin: number,
	drift: number, -- how far the clouds have moved
	moon: number, -- where the moon is on its way round
	plaza: BasePart?, -- the hub only
	low: number, -- studs the planet hangs under its place, so nothing of it comes through the real ground
	lift: number, -- studs its landing place is moved up
}

local FlightSpace = {}
FlightSpace.planets = {} :: { Planet }
FlightSpace.radius = 1

-- SETTINGS ------------------------------------------------------------------------------------------------------------

local BALL = 29.5 -- radius of the ball in a globe's mesh, its middle is its joint

-- the bare patch of every globe: the arena stands there. From assets/blender/bare_spots.py
local TOPS: { [string]: Vector3 } = {
	Arcade = Vector3.new(0.653, 0.663, 0.366),
	Bone = Vector3.new(0.711, 0.681, -0.175),
	Candy = Vector3.new(0.039, 0.625, -0.780),
	Cocoa = Vector3.new(0.334, 0.772, 0.541),
	Cosmos = Vector3.new(0.183, 0.664, -0.725),
	Diner = Vector3.new(0.130, 0.806, 0.577),
	Docks = Vector3.new(-0.028, 0.711, -0.703),
	Forge = Vector3.new(-0.415, 0.792, 0.449),
	Gardens = Vector3.new(-0.573, 0.745, 0.342),
	Glacier = Vector3.new(0.693, 0.682, 0.234),
	Hollow = Vector3.new(0.678, 0.725, -0.122),
	Honey = Vector3.new(0.039, 0.625, -0.780),
	Jungle = Vector3.new(0.713, 0.687, 0.138),
	Lagoon = Vector3.new(0.039, 0.625, -0.780),
	Molten = Vector3.new(-0.129, 0.622, -0.772),
	Neon = Vector3.new(0.008, 0.697, -0.717),
	Picnic = Vector3.new(0.205, 0.628, -0.750),
	Reef = Vector3.new(0.154, 0.748, 0.646),
	Sands = Vector3.new(0.695, 0.641, -0.326),
	Shroom = Vector3.new(0.702, 0.672, -0.236),
	Station = Vector3.new(0.653, 0.756, -0.042),
	Sundae = Vector3.new(0.373, 0.654, -0.659),
	Sunken = Vector3.new(-0.071, 0.629, 0.774),
	Swamp = Vector3.new(0.498, 0.625, 0.602),
	Wreck = Vector3.new(0.039, 0.625, -0.780),
}
-- how high the ground is at that place: Lagoon has an island there
local GROUND: { [string]: number } = { Lagoon = 1.056 }
-- mean colour of every floor tile seen from above, from assets/blender/floor_tints.py: the landing place is painted with it
local TINTS: { [string]: Color3 } = {
	Arcade = Color3.fromHex("38366D"),
	Bone = Color3.fromHex("8D5842"),
	Candy = Color3.fromHex("E894A7"),
	Cocoa = Color3.fromHex("784125"),
	Cosmos = Color3.fromHex("746A8F"),
	Diner = Color3.fromHex("8F9B86"),
	Docks = Color3.fromHex("69A4B1"),
	Forge = Color3.fromHex("654146"),
	Gardens = Color3.fromHex("49994B"),
	Glacier = Color3.fromHex("5A94C5"),
	Hollow = Color3.fromHex("5C598F"),
	Honey = Color3.fromHex("CB7A17"),
	Jungle = Color3.fromHex("237159"),
	Lagoon = Color3.fromHex("EBBA6A"),
	Molten = Color3.fromHex("4E4851"),
	Neon = Color3.fromHex("524C9B"),
	Picnic = Color3.fromHex("55A14E"),
	Reef = Color3.fromHex("247788"),
	Sands = Color3.fromHex("C98345"),
	Shroom = Color3.fromHex("6E4A99"),
	Station = Color3.fromHex("484D6D"),
	Sundae = Color3.fromHex("D993B7"),
	Sunken = Color3.fromHex("336999"),
	Swamp = Color3.fromHex("3F5F45"),
	Wreck = Color3.fromHex("9C8A6F"),
}
local HUB_FLOOR = Color3.fromHex("398F30") -- the lawn of assets/blender/hubfloor.py
-- the landing place, a round patch of the arena's ground that rises a little out of the ball. Its own radius, its middle
local PATCH, PATCH_AT = 0.82, 0.2015
-- the hub's round plaza over the toy one: radius, top. The toy portal reaches up to HUB_HIGH
local HUB_WIDE, HUB_TOP, HUB_HIGH = 0.405, 1.054, 1.35
local HUB_RISE = 22 -- studs the plaza rises to swallow the real shops

-- six pictures per sky, painted by assets/blender (out/sky)
local SKIES: { [string]: { ft: number, bk: number, lf: number, rt: number, up: number, dn: number } } = {
	blue = { ft = 90733912078705, bk = 110363285432333, lf = 78936363896554, rt = 123325215662170, up = 93562213824537, dn = 102372437217277 },
	violet = { ft = 78130337909527, bk = 138276669771107, lf = 107377858593259, rt = 132531872435761, up = 74864406925048, dn = 99682898475648 },
	teal = { ft = 90971612338071, bk = 83888160466188, lf = 105081933750458, rt = 140586420920192, up = 135253728705732, dn = 71320046429529 },
}

-- thin flat clouds: { latitude, longitude, size }. None below the equator, the far side of a big planet is never seen
local CLOUDS = { { 20, 10, 1 }, { -4, 80, 0.8 }, { 36, 140, 1.1 }, { 6, 205, 1 }, { 28, 270, 0.85 }, { -2, 325, 0.9 } }
local CLOUD_HEIGHT = 1.19
local AIR = 0.84 -- how clear the shell of air is
local MOON_WAY, MOON_TILT = 1.8, 12
local STARS, STAR_TIME = 34, 0.7
local HUB_COLOR = Color3.fromHex("8C7BFF")
local WHITE = Color3.new(1, 1, 1)
local ONE = Vector3.one
local T = GameConfig.Assets
local SUN = FlightPath.sun()

local folder: Folder? = nil
local stars: { { part: Part, size: number } } = {}
local starAge = 0
local curtain: { part: Part, sheet: Frame, clear: number }? = nil

-- MOVING THINGS: collected during a frame, then moved in one go -----------------------------------------------------------

local moveParts: { BasePart } = {}
local moveFrames: { CFrame } = {}
local moves = 0

function FlightSpace.move(part: BasePart, at: CFrame)
	moves += 1
	moveParts[moves] = part
	moveFrames[moves] = at
end
local move = FlightSpace.move

function FlightSpace.flush()
	for i = #moveParts, moves + 1, -1 do
		moveParts[i] = nil
		moveFrames[i] = nil
	end
	if moves > 0 then
		workspace:BulkMoveTo(moveParts, moveFrames, Enum.BulkMoveMode.FireCFrameChanged)
	end
	moves = 0
end

-- PARTS -----------------------------------------------------------------------------------------------------------------------

local function tame(part: BasePart, shadow: boolean)
	part.Anchored = true
	part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, shadow
	part.Parent = folder
end

function FlightSpace.part(shape: Enum.PartType, color: Color3, shadow: boolean): Part
	local part = Instance.new("Part")
	part.Material = Enum.Material.SmoothPlastic
	part.Shape = shape
	part.Color = color
	tame(part, shadow)
	return part
end
local newPart = FlightSpace.part

local function add(planet: Planet, part: BasePart, kind: Kind, size: Vector3, at: CFrame)
	table.insert(planet.pieces, { part = part, kind = kind, size = size, at = at, scaled = at })
end

local function idOf(index: number): string
	return if index == 0 then "Hub" else Worlds.list[index].id
end

local function colorOf(index: number): Color3
	return if index == 0 then HUB_COLOR else Worlds.list[index].color
end

-- the mesh pieces of a globe that have reached this client, nil while any is missing
function FlightSpace.meshes(index: number): { [string]: MeshPart }?
	local name = `Globe{idOf(index)}`
	local rig, store = Rigs.models[name], ReplicatedStorage:FindFirstChild("Models")
	if not rig or not store then
		return nil
	end
	local list = {}
	for piece in rig.pieces do
		local mesh = store:FindFirstChild(`{name}__{piece}`)
		if not mesh then
			return nil
		end
		list[piece] = mesh :: MeshPart
	end
	return list
end

-- turns the bare patch up, and what was on the pole towards the camera, a little to the sunny side
local function standing(index: number): CFrame
	local top = TOPS[idOf(index)]
	if index == 0 or not top then
		return CFrame.Angles(0, math.pi, 0) -- the front looks at the camera, so the portal is in the north
	end
	top = top.Unit
	local up = CFrame.fromAxisAngle(top:Cross(Vector3.yAxis).Unit, math.acos(top.Y))
	local pole = up.YVector
	return CFrame.Angles(0, math.rad(FlightPath.YAW - 50) - math.atan2(pole.X, pole.Z), 0) * up
end

-- a point on the ball, looking outwards along its Y
local function onBall(latitude: number, longitude: number): CFrame
	return CFrame.Angles(0, math.rad(longitude), 0) * CFrame.Angles(math.rad(90 - latitude), 0, 0)
end

-- no mesh yet: a ball with flat patches of land, hills and towers in the colours of the world
local function buildPlain(planet: Planet)
	local color = colorOf(planet.index)
	local ground = if planet.index == 0 then Color3.fromHex("343C74") else Worlds.list[planet.index].sky.ground
	add(planet, newPart(Enum.PartType.Ball, ground, true), "Body", ONE * 2, CFrame.identity)
	for i = 1, 14 do
		local latitude = math.deg(math.asin(0.72 - (i - 0.5) / 14 * 1.6)) -- keeps clear of the top
		local spot = onBall(latitude, i * 137.5)
		if i % 2 == 0 then
			local tall = 0.2 + i % 3 * 0.07
			local tint = color:Lerp(if i % 4 == 0 then WHITE else ground, 0.35)
			add(planet, newPart(Enum.PartType.Block, tint, true), "Body", Vector3.new(0.17, tall, 0.17), spot * CFrame.new(0, 0.97 + tall / 2, 0))
		else
			local size = 0.7 + i % 3 * 0.22
			local patch = newPart(Enum.PartType.Ball, ground:Lerp(color, 0.45 + i % 4 * 0.1), false)
			add(planet, patch, "Body", ONE * size, spot * CFrame.new(0, 1.018 - size / 2, 0))
		end
	end
end

local function buildClouds(planet: Planet)
	local tint = WHITE:Lerp(colorOf(planet.index), 0.15)
	for _, c in CLOUDS do
		local spot = onBall(c[1], c[2]) * CFrame.new(0, CLOUD_HEIGHT, 0)
		for i = 0, 2 do
			local wisp = newPart(Enum.PartType.Block, tint, false)
			local round = Instance.new("SpecialMesh")
			round.MeshType = Enum.MeshType.Sphere
			round.Parent = wisp
			wisp.Transparency = 0.45
			local size = Vector3.new(0.3 - i * 0.07, 0.022, 0.085 - i * 0.012) * c[3]
			add(planet, wisp, "Cloud", size, spot * CFrame.new((i - 1) * 0.1 * c[3], i * 0.012, (i % 2 * 2 - 1) * 0.035 * c[3]))
		end
	end
end

local function buildMoon(planet: Planet)
	local gray = Color3.fromHex("D9D2E8"):Lerp(colorOf(planet.index), 0.25)
	add(planet, newPart(Enum.PartType.Ball, gray, true), "Moon", ONE * 0.27, CFrame.identity)
	for i = 1, 3 do
		local size = 0.1 + i * 0.02
		local crater = newPart(Enum.PartType.Ball, gray:Lerp(Color3.new(0, 0, 0), 0.22), false)
		add(planet, crater, "Moon", ONE * size, onBall(20 - i * 15, i * 110) * CFrame.new(0, 0.139 - size / 2, 0))
	end
end

local function billboard(owner: BasePart, image: string, color: Color3, clear: number): BillboardGui
	local gui = UI.new("BillboardGui", { LightInfluence = 0, Adornee = owner, Parent = owner })
	UI.new("ImageLabel", {
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		Image = image,
		ImageColor3 = color,
		ImageTransparency = clear,
		Parent = gui,
	})
	return gui
end

local function buildGround(planet: Planet)
	if planet.index == 0 then
		local disc = newPart(Enum.PartType.Cylinder, HUB_FLOOR, false)
		planet.plaza = disc
		add(planet, disc, "Ground", Vector3.new(0.5, HUB_WIDE * 2, HUB_WIDE * 2), CFrame.new(0, HUB_TOP - 0.25, 0) * CFrame.Angles(0, 0, math.pi / 2))
		return
	end
	local id = idOf(planet.index)
	local high, tint = GROUND[id] or 1, TINTS[id] or Worlds.list[planet.index].sky.ground
	add(planet, newPart(Enum.PartType.Ball, tint, false), "Ground", ONE * PATCH * 2 * high, CFrame.new(0, PATCH_AT * high, 0))
end

-- the thin shell of air, the glow behind the planet (stronger on the sunny side) and the shine of the sun on it
local function buildAir(planet: Planet)
	local color = colorOf(planet.index)
	local air = newPart(Enum.PartType.Ball, color:Lerp(WHITE, 0.45), false)
	air.Transparency = 1
	planet.air = air
	add(planet, air, "Air", ONE * 2.09, CFrame.identity)
	local core = newPart(Enum.PartType.Ball, color, false)
	core.Transparency = 1
	add(planet, core, "Core", ONE * 0.1, CFrame.identity)
	planet.glows = { billboard(core, T.Glow, color:Lerp(WHITE, 0.1), 0.38), billboard(core, T.Glow, color:Lerp(WHITE, 0.55), 0) }
	if planet.slot <= 2 then
		local glint = newPart(Enum.PartType.Ball, WHITE, false)
		glint.Transparency = 1
		planet.glint = glint
		table.insert(planet.glows, billboard(glint, T.Glow, WHITE, 0.62))
	end
end

function FlightSpace.add(index: number, slot: number): Planet
	local planet: Planet = {
		index = index,
		slot = slot,
		centre = Vector3.zero,
		pieces = {},
		glows = {},
		glint = nil,
		air = nil,
		spin = 0,
		drift = 0,
		moon = if slot == 1 then -1.9 else 2.4,
		plaza = nil,
		low = 0,
		lift = 0,
	}
	local meshes = FlightSpace.meshes(index)
	if meshes then
		local turn = standing(index)
		for name, data in Rigs.models[`Globe{idOf(index)}`].pieces do
			local mesh = meshes[name]:Clone()
			tame(mesh, true)
			add(planet, mesh, "Body", data.size / BALL, turn * CFrame.new((data.center - Vector3.yAxis * 40) / BALL))
		end
	else
		buildPlain(planet)
	end
	buildAir(planet)
	if slot <= 2 then
		buildClouds(planet)
		buildMoon(planet)
		buildGround(planet)
	end
	table.insert(FlightSpace.planets, planet)
	return planet
end

function FlightSpace.open()
	FlightSpace.clear()
	local f = Instance.new("Folder")
	f.Name = "Space"
	f.Parent = workspace
	folder = f
end

function FlightSpace.clear()
	local f = folder
	folder = nil
	moves = 0
	FlightSpace.radius = 1
	curtain = nil
	table.clear(FlightSpace.planets)
	table.clear(stars)
	if f then
		f:Destroy()
	end
end

function FlightSpace.drop(planet: Planet)
	for _, piece in planet.pieces do
		piece.part:Destroy()
	end
	if planet.glint then
		planet.glint:Destroy()
	end
	local i = table.find(FlightSpace.planets, planet)
	if i then
		table.remove(FlightSpace.planets, i)
	end
end

-- the middle of a planet whose landing place carries a floor at `floor`
function FlightSpace.under(index: number, floor: Vector3, radius: number): Vector3
	if index == 0 then
		return floor - Vector3.yAxis * (HUB_TOP * radius - HUB_RISE)
	end
	return floor - Vector3.yAxis * ((PATCH + PATCH_AT) * (GROUND[idOf(index)] or 1) * radius + 0.9)
end

-- how round the ground of a landing place is: 1 / its radius
function FlightSpace.curve(index: number, radius: number): number
	return 1 / (PATCH * (GROUND[idOf(index)] or 1) * radius)
end

-- the real roof turns into the toy plaza. `paint`: one colour covers the floor's picture, `swallow`: it rises over the
-- shops, `grow`: the toy ones come out of it
function FlightSpace.hubGround(planet: Planet, radius: number, paint: number, swallow: number, grow: number)
	planet.low = ((HUB_HIGH - HUB_TOP) * radius + HUB_RISE + 3) * (1 - grow)
	planet.lift = (0.15 - HUB_RISE) * (1 - swallow)
	if planet.plaza then
		planet.plaza.Transparency = 1 - paint
	end
end

-- puts `anchor` at `centre` with this radius and everything else around it
function FlightSpace.stage(anchor: Planet, centre: Vector3, radius: number)
	FlightSpace.radius = radius
	for _, planet in FlightSpace.planets do
		planet.centre = centre + (FlightPath.SLOTS[planet.slot] - FlightPath.SLOTS[anchor.slot]) * radius
		for _, piece in planet.pieces do
			piece.part.Size = piece.size * radius
			piece.part.CastShadow = radius < 100 and (piece.kind == "Body" or piece.kind == "Moon")
			piece.scaled = piece.at.Rotation + piece.at.Position * radius
		end
		for i, gui in planet.glows do
			local size = (if i == 1 then 5.2 elseif i == 2 then 3.1 else 0.9) * radius
			gui.Size = UDim2.fromScale(size, size)
			gui.StudsOffsetWorldSpace = if i == 2 then SUN * 0.12 * radius else Vector3.zero
		end
	end
end

-- how much air there is over every planet: none while the camera stands on the ground
function FlightSpace.air(amount: number)
	for _, planet in FlightSpace.planets do
		if planet.air then
			planet.air.Transparency = 1 - (1 - AIR) * amount
		end
	end
end

-- one frame of turning. `pace`: 0 the planet stands still under the real arena, 1 it spins
function FlightSpace.step(dt: number, pace: number)
	local radius = FlightSpace.radius
	local eye = workspace.CurrentCamera.CFrame.Position
	for _, planet in FlightSpace.planets do
		planet.spin += dt * 0.16 * pace
		planet.drift += dt * 0.11
		planet.moon += dt * 0.55
		local centre = planet.centre - Vector3.yAxis * planet.low
		local home = CFrame.new(centre)
		local ground = CFrame.new(planet.centre + Vector3.yAxis * planet.lift)
		local body = home * CFrame.Angles(0, planet.spin, 0)
		local clouds = home * CFrame.Angles(0.06, planet.spin - planet.drift * 1.6, 0)
		local moon = home * CFrame.new(0, radius * 0.42, 0) * CFrame.Angles(math.rad(MOON_TILT), planet.moon, 0) * CFrame.new(0, 0, radius * MOON_WAY)
		for _, piece in planet.pieces do
			local kind = piece.kind
			local frame = if kind == "Body"
				then body
				elseif kind == "Ground" then ground
				elseif kind == "Cloud" then clouds
				elseif kind == "Moon" then moon
				else home
			move(piece.part, frame * piece.scaled)
		end
		if planet.glint then -- where the ball mirrors the sun into the camera
			local half = (SUN + (eye - centre).Unit).Unit
			move(planet.glint, CFrame.new(centre + half * radius * 1.06))
		end
	end
	if starAge < STAR_TIME and #stars > 0 then
		starAge += dt
		local k = math.clamp(starAge / STAR_TIME, 0.01, 1)
		for _, star in stars do
			star.part.Size = ONE * star.size * k
		end
	end
end

-- STARS AND SKY -----------------------------------------------------------------------------------------------------------------

-- little glowing stars between the planets, some near and some far, so they pass by at different speeds
function FlightSpace.addStars(from: Vector3, to: Vector3)
	local random = Random.new(11)
	local along = CFrame.lookAt(from, to)
	local length = (to - from).Magnitude
	starAge = 0
	for i = 1, STARS do
		local far = i / STARS
		local a = random:NextNumber(0, math.pi * 2)
		local out = random:NextNumber(75, 130) + far * 130
		local color = if i % 3 == 0 then Color3.fromHex("FFE9A8") elseif i % 3 == 1 then WHITE else Color3.fromHex("A9D8FF")
		local part = newPart(Enum.PartType.Ball, color, false)
		part.Material = Enum.Material.Neon
		part.Size = ONE * 0.05
		part.CFrame = along * CFrame.new(math.cos(a) * out, math.sin(a) * out, -length * random:NextNumber(-0.05, 1.5))
		table.insert(stars, { part = part, size = random:NextNumber(0.5, 1.1) + far * 0.7 })
	end
end

-- a plain dark sheet far behind everything hides the sky until its pictures are here, or Roblox shows its grey one
local CURTAINS: { [string]: Color3 } = { blue = Color3.fromHex("1A3576"), violet = Color3.fromHex("431E73"), teal = Color3.fromHex("0E4E64") }
local CURTAIN_FAR, CURTAIN_TIME = 20000, 0.35
local skyHere = false
local ownSky: Sky? = nil
local oldSky: Sky? = nil

local function newSky(name: string): Sky
	local ids = SKIES[name] or SKIES.blue
	local sky = Instance.new("Sky")
	sky.Name = "FlightSky"
	sky.CelestialBodiesShown = false
	sky.StarCount = 0
	sky.SkyboxFt, sky.SkyboxBk = `rbxassetid://{ids.ft}`, `rbxassetid://{ids.bk}`
	sky.SkyboxLf, sky.SkyboxRt = `rbxassetid://{ids.lf}`, `rbxassetid://{ids.rt}`
	sky.SkyboxUp, sky.SkyboxDn = `rbxassetid://{ids.up}`, `rbxassetid://{ids.dn}`
	return sky
end

-- all skies, for preloading
function FlightSpace.skies(): { Sky }
	local list = {}
	for name in SKIES do
		table.insert(list, newSky(name))
	end
	return list
end

local function hangCurtain(name: string)
	local part = newPart(Enum.PartType.Ball, WHITE, false)
	part.Transparency = 1
	local size = CURTAIN_FAR * 4
	local gui = UI.new("BillboardGui", { Size = UDim2.fromScale(size, size), LightInfluence = 0, Adornee = part, Parent = part })
	local sheet = UI.new("Frame", {
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = CURTAINS[name] or CURTAINS.blue,
		BorderSizePixel = 0,
		Parent = gui,
	})
	curtain = { part = part, sheet = sheet, clear = 0 }
end

function FlightSpace.hangSky(name: string)
	local sky = newSky(name)
	oldSky = Lighting:FindFirstChildOfClass("Sky")
	if oldSky then
		oldSky.Parent = nil
	end
	ownSky = sky
	sky.Parent = Lighting
	hangCurtain(name)
	skyHere = false
	task.spawn(function()
		ContentProvider:PreloadAsync({ sky })
		if ownSky == sky then
			skyHere = true
		end
	end)
end

-- the sheet stays behind everything and fades once the sky is here
function FlightSpace.fadeCurtain(dt: number)
	local own = curtain
	if not own then
		return
	end
	if skyHere then
		own.clear += dt / CURTAIN_TIME
		own.sheet.BackgroundTransparency = math.min(own.clear, 1)
	end
	if own.clear >= 1 then
		own.part:Destroy()
		curtain = nil
	else
		local eye = workspace.CurrentCamera.CFrame
		move(own.part, CFrame.new(eye.Position + eye.LookVector * CURTAIN_FAR))
	end
end

function FlightSpace.dropSky()
	local own, old = ownSky, oldSky
	ownSky, oldSky = nil, nil
	if own then
		own:Destroy()
	end
	if old then
		old.Parent = Lighting
	end
end

-- LIGHT ----------------------------------------------------------------------------------------------------------------------------

export type Light = {
	clock: number,
	latitude: number,
	brightness: number,
	diffuse: number,
	specular: number,
	density: number,
	haze: number,
	ambient: Color3,
	outdoor: Color3,
}

-- a strong sun from the side and little light in the shade: that makes a ball look like a ball
FlightSpace.SPACE_LIGHT = {
	clock = FlightPath.CLOCK,
	latitude = FlightPath.LATITUDE,
	brightness = 3.3,
	diffuse = 0.25,
	specular = 0.5,
	density = 0,
	haze = 0,
	ambient = Color3.fromRGB(58, 60, 104),
	outdoor = Color3.fromRGB(66, 70, 118),
} :: Light

function FlightSpace.readLight(): Light
	local air = Lighting:FindFirstChildOfClass("Atmosphere")
	return {
		clock = Lighting.ClockTime,
		latitude = Lighting.GeographicLatitude,
		brightness = Lighting.Brightness,
		diffuse = Lighting.EnvironmentDiffuseScale,
		specular = Lighting.EnvironmentSpecularScale,
		density = if air then air.Density else 0,
		haze = if air then air.Haze else 0,
		ambient = Lighting.Ambient,
		outdoor = Lighting.OutdoorAmbient,
	}
end

-- the light between two lights
function FlightSpace.light(a: Light, b: Light, k: number)
	local mix = FlightPath.mix
	Lighting.ClockTime = mix(a.clock, b.clock, k)
	Lighting.GeographicLatitude = mix(a.latitude, b.latitude, k)
	Lighting.Brightness = mix(a.brightness, b.brightness, k)
	Lighting.EnvironmentDiffuseScale = mix(a.diffuse, b.diffuse, k)
	Lighting.EnvironmentSpecularScale = mix(a.specular, b.specular, k)
	Lighting.Ambient = a.ambient:Lerp(b.ambient, k)
	Lighting.OutdoorAmbient = a.outdoor:Lerp(b.outdoor, k)
	local air = Lighting:FindFirstChildOfClass("Atmosphere")
	if air then
		local thin = math.min(k * 12, 1) -- gone before any sky is in sight, or it washes the stars out
		air.Density = mix(a.density, b.density, thin)
		air.Haze = mix(a.haze, b.haze, thin)
	end
end

return FlightSpace
