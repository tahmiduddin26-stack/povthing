--!strict
-- The real models in the loading picture: monsters that come up out of the goo, the hero who hops, flower pots, planets.
-- Each one joins when it is ready and not before: mesh and colours loaded, then drawn for a moment as a speck in the 3D world behind
-- the picture and below the goo, because a mesh colour is grey until it has been drawn once. Slow device = fewer guests, never grey ones.
--
-- TitleCast.call(monsters, bosses, tower?)   who comes, in this order. Bosses take the places beside the title
-- TitleCast.hero(name)                       who hops
-- TitleCast.planets()                        the painted planets get their real globes
-- TitleCast.close()                          nobody new comes any more      TitleCast.clear()   everybody out

local ContentProvider = game:GetService("ContentProvider")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Rigs = require(ReplicatedStorage.Shared.Rigs)
local Motion = require(script.Parent.Motion)
local Sound = require(script.Parent.Sound)
local UI = require(script.Parent.UI)
local First: any = ReplicatedFirst:WaitForChild("First")
local Backdrop = require(First:WaitForChild("Backdrop")) :: any
local Sea = require(First:WaitForChild("Sea")) :: any

type Actor = { name: string, parts: { BasePart }, frames: { CFrame }, seat: any, since: number, height: number, lift: number, offset: number, seen: boolean }
type Limb = { part: BasePart, name: string, joint: Vector3, arm: Vector3 }
type Hero = { limbs: { Limb }, face: { { part: Part, at: Vector3 } } }

local TitleCast = {}

local WARM = 0.8 -- seconds as a speck in the world
local UNDER = 0.3 -- and under the goo
local HELPERS = 5 -- load at the same time
local LEAST_GAP = 0.16 -- between two arrivals, so they come up one after another
local HERO_SCALE = 1.1
local BOSS_SEATS = { 18, 19 }
local SKIN, INK = Color3.fromHex("FFCF9E"), Color3.fromHex("170A26")

local actors: { Actor } = {}
local hero: Hero? = nil
local cast = 0 -- goes up with every clear, so late arrivals know they are not wanted any more
local warmed: { [string]: boolean } = {}
local lastArrival = 0

-- GETTING READY -----------------------------------------------------------------------------------------------------

local function sourcesOf(model: string, mine: number): { [string]: MeshPart }?
	local folder = ReplicatedStorage:WaitForChild("Models")
	local rig = Rigs.models[model]
	if not rig then
		return nil
	end
	local found: { [string]: MeshPart } = {}
	for piece in rig.pieces do
		local mesh = folder:FindFirstChild(`{model}__{piece}`)
		while not mesh do
			if cast ~= mine or folder:GetAttribute("Ready") then
				return nil -- called off, or it will never come
			end
			task.wait(0.2)
			mesh = folder:FindFirstChild(`{model}__{piece}`)
		end
		found[piece] = mesh :: MeshPart
	end
	return found
end

-- draws every colour once, tiny, in front of the camera. The picture covers it
local function warm(sources: { [string]: MeshPart }, mine: number)
	local specks: { MeshPart } = {}
	for _, mesh in sources do
		if not warmed[mesh.TextureID] then
			local speck = mesh:Clone()
			speck.Name = "Warm"
			speck.Size = Vector3.one
			table.insert(specks, speck)
		end
	end
	local over = os.clock() + (if #specks > 0 then WARM else 0)
	while os.clock() < over and cast == mine do -- never once the picture is gone
		local camera = workspace.CurrentCamera
		if camera then
			for i, speck in specks do
				speck.CFrame = camera.CFrame * CFrame.new((i - (#specks + 1) / 2) * 1.2, 0, -12)
				speck.Parent = camera
			end
		end
		task.wait()
	end
	for _, speck in specks do
		warmed[speck.TextureID] = cast == mine
		speck:Destroy()
	end
end

-- the meshes of a model, loaded and warm. nil = missing, or nobody waits for them any more
local function ready(model: string, mine: number): { [string]: MeshPart }?
	local sources = sourcesOf(model, mine)
	if not sources then
		return nil
	end
	local list: { any } = {}
	for _, mesh in sources do
		table.insert(list, mesh)
		if mesh.TextureID ~= "" then
			table.insert(list, mesh.TextureID)
		end
	end
	ContentProvider:PreloadAsync(list)
	if cast ~= mine then
		return nil
	end
	warm(sources, mine)
	return if cast == mine then sources else nil
end

local function clone(source: MeshPart, size: Vector3, parent: Instance): MeshPart
	local part = source:Clone()
	part.Size = size
	part.CFrame = CFrame.new(0, -80, 0)
	part.Parent = parent
	return part
end

-- MONSTERS ----------------------------------------------------------------------------------------------------------

local function enter(model: string, seat: any, mine: number)
	local sources = ready(model, mine)
	if not sources then
		return
	end
	local rig = Rigs.models[model]
	local parts: { BasePart } = {}
	for i, piece in Motion.pieces(model) do
		parts[i] = clone(sources[piece], rig.pieces[piece].size * seat.scale, Sea.view)
	end
	local since = math.max(Sea.time + UNDER, lastArrival + LEAST_GAP)
	lastArrival = since
	local gait = Monsters.byName[model].gait
	table.insert(actors, {
		name = model,
		parts = parts,
		frames = table.create(#parts, CFrame.identity),
		seat = seat,
		since = since,
		height = rig.height * seat.scale,
		lift = if gait == "fly" then 2.6 elseif gait == "float" then 1 else -0.4,
		offset = #actors * 0.77,
		seen = false,
	})
	seat.taken = since - 0.1
end

local function backOut(k: number): number
	local r = k - 1
	return 1 + 2.7 * r * r * r + 1.7 * r * r
end

local function stepActor(a: Actor, heroX: number)
	local t = Sea.time
	local seat = a.seat
	local at: Vector3 = seat.at
	local k = math.clamp((t - a.since) / 0.5, 0, 1)
	local hidden = Sea.level - a.height - 1.5
	local y = hidden + (Sea.level + a.lift - hidden) * (if k > 0 then backOut(k) else 0) + Sea.waveAt(at.X, at.Z) * 0.7
	if k > 0 and not a.seen then
		a.seen = true
		Sea.splash(at, 4, if a.height > 10 then 1.6 else 0.8)
		Sound.play(if a.height > 10 then "GooBig" else "PopGoo", nil, 0.9 + a.offset * 0.03)
	end
	local leap = Sea.leapAt
	if leap then -- everybody jumps after the hero
		local q = math.clamp((t - leap - a.offset % 0.12) / 0.75, 0, 1)
		y += 11 * math.sin(q * math.pi)
	end
	local root = CFrame.lookAt(Vector3.new(at.X, y, at.Z), Vector3.new(at.X * 0.45 + heroX * 0.55, y, at.Z + 24))
	local beat = (t + a.offset * 1.9) % (2.6 + a.offset % 1.1)
	local attack = if leap then 0.5 elseif beat < 0.8 then beat / 0.8 else 0
	Motion.pose(a.name, root, seat.scale, t + a.offset, 0.45, attack, 0, a.frames, 1, 0)
	for i, part in a.parts do
		part.CFrame = a.frames[i]
	end
end

function TitleCast.call(monsters: { string }, bosses: { string }, tower: string?)
	local mine = cast
	local jobs: { () -> () } = {}
	local place = 0
	for _, name in monsters do
		place += 1
		local seat = Sea.seats[place]
		table.insert(jobs, function()
			enter(name, seat, mine)
		end)
	end
	for i, name in bosses do
		-- they come up in the middle of the crowd's arrival
		table.insert(jobs, math.min(4 + i * 3, #jobs + 1), function()
			enter(name, Sea.seats[BOSS_SEATS[i]], mine)
		end)
	end
	local nextJob = 1
	for _ = 1, HELPERS do
		task.spawn(function()
			while cast == mine and nextJob <= #jobs do
				local job = jobs[nextJob]
				nextJob += 1
				job()
			end
		end)
	end
	if tower then
		task.spawn(function()
			local sources = ready(tower, mine)
			if not sources then
				return
			end
			local size = Rigs.models[tower].pieces.Body.size
			local scale = 11 / math.max(size.X, size.Z)
			-- each platform changes its looks while it is under the goo
			Sea.onSink = function(i: number)
				local platform = Sea.platforms[i]
				if platform.real then
					return
				end
				platform.real = { parts = platform.parts, offsets = platform.offsets }
				for _, old in platform.parts do
					old.CFrame = CFrame.new(0, -80, 0)
				end
				local part = clone(sources.Body, size * scale, Sea.view)
				platform.parts = { part }
				platform.offsets = { CFrame.new(0, 0.3 - size.Y * scale / 2, 0) }
			end
		end)
	end
end

-- THE HERO ----------------------------------------------------------------------------------------------------------

local function turn(x: number, z: number): CFrame
	return CFrame.Angles(math.rad(x), 0, math.rad(z))
end

local STAND: { [string]: CFrame } = { ArmL = turn(0, -14), ArmR = turn(0, 14), LegL = turn(0, -5), LegR = turn(0, 5) }
local FLY: { [string]: CFrame } = { ArmL = turn(20, -140), ArmR = turn(20, 140), LegL = turn(50, -4), LegR = turn(-35, 4) }

local function newFace(shape: Enum.PartType, size: Vector3, color: Color3): Part
	return UI.new("Part", {
		Shape = shape,
		Size = size * HERO_SCALE,
		Color = color,
		Material = Enum.Material.SmoothPlastic,
		Anchored = true,
		CastShadow = false,
		CFrame = CFrame.new(0, -80, 0),
		Parent = Sea.view,
	})
end

function TitleCast.hero(name: string)
	local mine = cast
	task.spawn(function()
		local sources = ready(name, mine)
		if not sources or hero then
			return
		end
		local limbs: { Limb } = {}
		for piece, data in Rigs.models[name].pieces do
			local part = clone(sources[piece], data.size * HERO_SCALE, Sea.view)
			table.insert(limbs, { part = part, name = piece, joint = data.joint * HERO_SCALE, arm = (data.center - data.joint) * HERO_SCALE })
		end
		-- a suit leaves the face open: the mannequin's head looks out of it
		local block, v = Enum.PartType.Block, Vector3.new
		local face = {
			{ part = newFace(block, v(1.16, 1.16, 1.16), SKIN), at = v(0, 4.6, 0) },
			{ part = newFace(block, v(0.15, 0.3, 0.06), INK), at = v(-0.24, 4.68, -0.59) },
			{ part = newFace(block, v(0.15, 0.3, 0.06), INK), at = v(0.24, 4.68, -0.59) },
			{ part = newFace(block, v(0.42, 0.09, 0.06), INK), at = v(0, 4.36, -0.59) },
		}
		hero = { limbs = limbs, face = face }
		Sea.hopFrom = Sea.time + UNDER + 0.35 -- falls for the last 0.35 s, above the picture until then
	end)
end

local function stepHero(h: Hero)
	local feet, jump, way = Sea.hero()
	local t = Sea.time
	if Sea.hopFrom - t > 0.35 then
		feet = Vector3.new(0, 60, 0)
	end
	local air = math.clamp(math.sin(jump * math.pi) * 1.8, 0, 1)
	local leap = Sea.leapAt
	if leap then
		local q = math.max(t - leap, 0)
		feet += Vector3.new(0, 30 * q + 90 * q * q, 0)
		air = math.clamp(q * 8, 0, 1)
	end
	local lean = CFrame.Angles(math.rad(-14 * air), 0, 0)
	local breath = math.sin(t * 4) * 0.05
	local root = CFrame.new(feet) * CFrame.Angles(0, math.pi + way * (0.35 + 0.45 * air), 0) * lean
	for _, limb in h.limbs do
		local swing = if STAND[limb.name] then STAND[limb.name]:Lerp(FLY[limb.name], air) else CFrame.identity
		local up = if limb.name == "LegL" or limb.name == "LegR" then 0 else breath
		limb.part.CFrame = root * CFrame.new(limb.joint + Vector3.new(0, up, 0)) * swing * CFrame.new(limb.arm)
	end
	for _, f in h.face do
		f.part.CFrame = root * CFrame.new(f.at * HERO_SCALE + Vector3.new(0, breath, 0))
	end
end

-- PLANETS -----------------------------------------------------------------------------------------------------------

function TitleCast.planets()
	local mine = cast
	task.spawn(function()
		for _, flat: Frame in Backdrop.planets do
			local sources = if flat:FindFirstChild("Globe") then nil else ready(flat.Name, mine)
			if cast ~= mine then
				return
			elseif sources then
				local data = Rigs.models[flat.Name]
				local camera = UI.new("Camera", { FieldOfView = 20 })
				local far = data.height / 2 / math.sin(math.rad(10)) * 1.12
				camera.CFrame = CFrame.Angles(math.rad(-16), math.rad(200), math.rad(12)) * CFrame.new(0, 0, far)
				local globe = UI.new("ViewportFrame", {
					Name = "Globe",
					AnchorPoint = Vector2.new(0.5, 0.5),
					Position = UDim2.fromScale(0.5, 0.5),
					Size = UDim2.fromScale(1.5, 1.5), -- what stands on it reaches over the edge
					BackgroundTransparency = 1,
					Ambient = Color3.fromRGB(150, 145, 175),
					LightColor = Color3.fromRGB(255, 240, 225),
					LightDirection = camera.CFrame:VectorToWorldSpace(Vector3.new(0.7, -0.5, -0.6)),
					CurrentCamera = camera,
					Visible = false,
				})
				camera.Parent = globe
				local part = clone(sources.Body, data.pieces.Body.size, globe)
				part.CFrame = CFrame.identity
				globe.Parent = flat
				globe.Visible = true
				flat.BackgroundTransparency = 1
				local line = flat:FindFirstChildOfClass("UIStroke")
				if line then
					line.Enabled = false
				end
				UI.popIn(globe, 0.7)
			end
		end
	end)
end

-- COMING AND GOING --------------------------------------------------------------------------------------------------

local function step()
	local heroX = if Sea.hopFrom then Sea.hero().X else 0
	for _, a in actors do
		stepActor(a, heroX)
	end
	if hero then
		stepHero(hero)
	end
end

-- nobody new: the picture is about to go
function TitleCast.close()
	cast += 1
end

function TitleCast.clear()
	TitleCast.close()
	lastArrival = 0
	for _, a in actors do
		for _, part in a.parts do
			part:Destroy()
		end
	end
	table.clear(actors)
	if hero then
		for _, limb in hero.limbs do
			limb.part:Destroy()
		end
		for _, f in hero.face do
			f.part:Destroy()
		end
		hero = nil
	end
	Sea.onSink = nil
	for _, platform in Sea.platforms do
		if platform.real then -- the plain ones again
			for _, part in platform.parts do
				part:Destroy()
			end
			platform.parts, platform.offsets, platform.real = platform.real.parts, platform.real.offsets, nil
		end
	end
	for _, seat in Sea.seats do
		seat.taken = nil
	end
	Sea.hopFrom = nil
end

function TitleCast.init()
	table.insert(Backdrop.stepped, step)
end

return TitleCast
