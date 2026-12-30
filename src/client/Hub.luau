--!strict
-- The living half of the rooftop hub: signs, shopkeepers, the PLAY portal, party pads, leaderboards, blimp and the sea of monsters below.
-- Everything is built once, and only shown and animated while the local player is in the hub (no RunId attribute).
-- Walking up to a shop fires OpenMenu, only the cross of the menu closes it. Standing in the portal is watched by the server (HubService).

local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Bus = require(script.Parent.Bus)
local HubLight = require(script.Parent.HubLight)
local State = require(script.Parent.State)
local Sticker = require(script.Parent.Sticker)
local CameraRig = require(script.Parent.Game.CameraRig)
local Swinger = require(script.Parent.Game.Swinger)
local Shared = ReplicatedStorage:WaitForChild("Shared")
local GameConfig = require(Shared:WaitForChild("GameConfig"))
local HubGround = require(Shared:WaitForChild("HubGround"))
local HubLayout = require(Shared:WaitForChild("HubLayout"))
local Models = require(Shared:WaitForChild("Models"))
local Monsters = require(Shared:WaitForChild("Monsters"))
local Planets = require(Shared:WaitForChild("Planets"))
local Power = require(Shared:WaitForChild("Power"))
local Rigs = require(Shared:WaitForChild("Rigs"))
local Worlds = require(Shared:WaitForChild("Worlds"))

type Joint = { part: BasePart, joint: CFrame, center: CFrame, parent: string, name: string }
type Npc = { root: CFrame, body: Joint, joints: { Joint }, wave: string, lift: CFrame, look: number, nod: number, raise: number, seed: number }
type Pad = {
	model: Model,
	line: TextLabel,
	planet: TextLabel,
	feet: { BasePart }, -- lit under everybody who stands here
	shown: string, -- the line on screen, so text is only set when it changes
}
type Floater = { root: BasePart, home: CFrame, phase: number, pace: number }
type Arm = { inner: Attachment, outer: Attachment, turn: number }
type Arrow = { root: BasePart, home: CFrame }
type Dummy = { root: BasePart, home: CFrame, hit: number, away: Vector3 }

local HEX = Color3.fromHex
local NAVY, CREAM, ORANGE, YELLOW, TEAL, INK = HEX("1F2B63"), HEX("FFF3D8"), HEX("FF7A1F"), HEX("FFD23F"), HEX("28D3C4"), HEX("141A3C")
local GO, GOLD = HEX("FF8A14"), HEX("FFD94A") -- the portal
local PINK = HEX("FF4DB8") -- the party pads
local ARMS = 6 -- of the swirl in the portal
local PIXELS = 40 -- per stud, on every panel
local NPC_RANGE = 95
local TALK_RANGE = 26
local WAVE_RANGE = 17
local QUESTS = Color3.fromHex("2F8FE8") -- the circle round Pip, the blue of the quest window
local WAVE_TIME = 2.6
local BOARD_ROWS = 10
local ZERO, UP = Vector3.zero, Vector3.new(0, 1, 0)
local REST = CFrame.new()

local Hub = {}

local player = Players.LocalPlayer
local COUNT_LIFT, COUNT_SIZE = 5.5, 7 -- of the number over the portal, in studs
local STICKER_AT = Vector3.new(0, 5, -5) -- seen from the shop: in front of the counter, where the purse at the top never covers it
local LINGER = 3 -- seconds the roof stays after its people have left
local folder = Instance.new("Folder")
folder.Name = "HubLocal"

local npcs: { Npc } = {}
local pads: { Pad } = {}
local sea: { Floater } = {}
local dummies: { Dummy } = {}
local arms: { Arm } = {}
local arrows: { Arrow } = {}
local globe: BasePart? = nil -- the planet you would fly to, over the portal
local globeHome = REST
local globeFor = 0
local planetLabel: TextLabel
local blimp: BasePart? = nil
local talking: { [Npc]: number } = {} -- when the current wave began
local menuOpen: string? = nil
local lastBounce = 0
local connection: RBXScriptConnection? = nil

-- reused every frame
local moveParts: { BasePart } = {}
local moveFrames: { CFrame } = {}
local moves = 0

local function move(part: BasePart, cframe: CFrame)
	moves += 1
	moveParts[moves] = part
	moveFrames[moves] = cframe
end

---------------------------------------------------------------- panels and text

local function ghostPart(size: Vector3, cframe: CFrame): Part
	local part = Instance.new("Part")
	part.Anchored = true
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	part.CastShadow = false
	part.Transparency = 1
	part.Size = size
	part.CFrame = cframe
	return part
end

-- an invisible board whose LookVector points at the reader
local function panel(cframe: CFrame, size: Vector2): (Part, SurfaceGui)
	local part = ghostPart(Vector3.new(size.X, size.Y, 0.05), cframe)
	local gui = Instance.new("SurfaceGui")
	gui.Face = Enum.NormalId.Front
	gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
	gui.PixelsPerStud = PIXELS
	gui.LightInfluence = 0
	gui.Adornee = part
	gui.Parent = part
	part.Parent = folder
	return part, gui
end

-- position and size are fractions of the panel, stroke is in studs
local function label(parent: Instance, text: string, color: Color3, box: { number }, stroke: number): TextLabel
	local item = Instance.new("TextLabel")
	item.BackgroundTransparency = 1
	item.Position = UDim2.fromScale(box[1], box[2])
	item.Size = UDim2.fromScale(box[3], box[4])
	item.Font = Enum.Font.Bangers
	item.TextScaled = true
	item.TextColor3 = color
	item.Text = text
	local line = Instance.new("UIStroke")
	line.Color = INK
	line.Thickness = stroke * PIXELS
	line.LineJoinMode = Enum.LineJoinMode.Round
	line.Parent = item
	item.Parent = parent
	return item
end

local function box(parent: Instance, fill: Color3, edge: Color3, radius: number, stroke: number): Frame
	local frame = Instance.new("Frame")
	local inset = stroke * PIXELS
	frame.Position = UDim2.fromOffset(inset, inset)
	frame.Size = UDim2.new(1, -2 * inset, 1, -2 * inset)
	frame.BackgroundColor3 = fill
	frame.BorderSizePixel = 0
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, radius * PIXELS)
	corner.Parent = frame
	local line = Instance.new("UIStroke")
	line.Color = edge
	line.Thickness = inset
	line.Parent = frame
	frame.Parent = parent
	return frame
end

-- big letters painted on the floor, read from the camera's side
local function floorText(at: CFrame, text: string, size: Vector2)
	local up = Vector3.yAxis
	local position = at.Position + up * 0.16
	local _, gui = panel(CFrame.lookAt(position, position + up, -at.LookVector), size)
	label(gui, text, CREAM, { 0.02, 0.06, 0.96, 0.88 }, 0.16)
end

-- the plain round base every shop has painted under it, with a bright rim
local function floorCircle(at: Vector3, radius: number)
	for i, look in { { radius, CREAM }, { radius - 0.5, QUESTS } } do
		local disc =
			ghostPart(Vector3.new(0.06, look[1] * 2, look[1] * 2), CFrame.new(at + Vector3.yAxis * (0.02 + i * 0.03)) * CFrame.Angles(0, 0, math.rad(90)))
		disc.Shape = Enum.PartType.Cylinder
		disc.Material = Enum.Material.SmoothPlastic
		disc.Color = look[2]
		disc.Transparency = 0
		disc.Parent = folder
	end
end

---------------------------------------------------------------- models

-- welds a model to its anchored root, so one CFrame moves all of it
local function weld(model: Model): BasePart
	local root = model.PrimaryPart :: BasePart
	for _, part in model:GetChildren() do
		if part:IsA("BasePart") and part ~= root then
			local joint = Instance.new("WeldConstraint")
			joint.Part0 = root
			joint.Part1 = part
			joint.Parent = part
			part.Massless = true
			part.Anchored = false
		end
	end
	model.Parent = folder
	return root
end

local function jointOf(model: Model, name: string, body: Vector3): Joint
	local data = Rigs.models[model.Name].pieces[name]
	local parent = data.parent or ""
	if name == "Extra" or name == "Tail" then -- hand props ride on the arm that holds them
		parent = if data.joint.X > 0.4 then "ArmR" elseif data.joint.X < -0.4 then "ArmL" else "Body"
	end
	local origin = if name == "Body" then ZERO elseif parent == "Body" then body else Rigs.models[model.Name].pieces[parent].joint
	return {
		part = model:FindFirstChild(name) :: BasePart,
		joint = CFrame.new(data.joint - origin),
		center = CFrame.new(data.center - data.joint),
		parent = parent,
		name = name,
	}
end

local function buildNpc(spec: HubLayout.Npc, seed: number)
	local cframe = HubLayout.npcCFrame(spec)
	local model = Models.build(spec.model)
	model:PivotTo(cframe)
	model.Parent = folder
	local pieces = Rigs.models[spec.model].pieces
	local body = pieces.Body.joint
	local joints = {}
	for _, name in { "Head", "ArmL", "ArmR", "Extra", "Tail" } do -- arms before what they hold, legs stay put
		if pieces[name] then
			table.insert(joints, jointOf(model, name, body))
		end
	end
	local lift = spec.lift
	table.insert(npcs, {
		root = cframe,
		body = jointOf(model, "Body", body),
		joints = joints,
		wave = spec.wave,
		lift = CFrame.Angles(math.rad(lift.X), math.rad(lift.Y), math.rad(lift.Z)),
		look = 0,
		nod = 0,
		raise = 0,
		seed = seed * 1.7,
	})
	-- the name on the front of the counter, or at the guide's feet
	local tag = cframe * CFrame.new(0, 1.3, -4.6)
	if not spec.shop then
		local flat = HubLayout.cframe(cframe.X, cframe.Z, 0) -- the guide looks at the spawn, the words at the camera
		tag = flat * CFrame.new(0, 0.7, -2.2)
		local _, speech = panel(flat * CFrame.new(0, 7, 0) * CFrame.Angles(math.rad(25), 0, 0), Vector2.new(9, 2.4))
		label(box(speech, CREAM, INK, 0.7, 0.14), "STEP IN FOR QUESTS!", ORANGE, { 0.05, 0.1, 0.9, 0.8 }, 0.1)
		if spec.talk then -- walking up to them opens it, as at a shop
			floorCircle(cframe.Position, HubLayout.TALK_RADIUS)
			floorText(flat * CFrame.new(0, 0, -4), string.upper(spec.talk), Vector2.new(8, 2.6))
		end
	end
	local _, gui = panel(tag * CFrame.Angles(math.rad(25), 0, 0), Vector2.new(4.6, 1.3))
	label(box(gui, NAVY, TEAL, 0.35, 0.1), spec.title, CREAM, { 0.06, 0.08, 0.88, 0.84 }, 0.07)
end

local function buildShops()
	for _, shop in HubLayout.shops do
		local cframe = HubLayout.cframe(shop.x, shop.z, shop.yaw)
		local _, gui = panel(HubLayout.signCFrame(cframe, shop.sign), shop.sign.size)
		label(gui, string.upper(shop.menu), YELLOW, { 0.04, 0.03, 0.92, 0.94 }, 0.13)
		floorText(cframe * CFrame.new(HubLayout.STAND - Vector3.new(0, 0, 0.5)), string.upper(shop.menu), Vector2.new(14, 4))
	end
end

-- the sticker over the stand that has something for them: a free reward, or something they can pay for
local function buildSticker()
	local holder = ghostPart(Vector3.new(1, 1, 1), CFrame.new())
	holder.Parent = folder
	local board = Instance.new("BillboardGui")
	board.Name = "Sticker"
	board.Size = UDim2.fromOffset(260, 80)
	board.LightInfluence = 0
	board.Adornee = holder
	board.Parent = holder
	local show = Sticker.stick(board, { Position = UDim2.fromScale(0.5, 0.5) })
	Sticker.keep(function(news)
		local open = player:GetAttribute("RunId") == nil and news ~= nil and menuOpen ~= news.menu
		show(if open then news else nil)
		if news then
			local shop = HubLayout.shop(news.menu)
			holder.CFrame = HubLayout.cframe(shop.x, shop.z, shop.yaw) * CFrame.new(STICKER_AT)
		end
	end, function()
		return true
	end)
end

---------------------------------------------------------------- the portal: the one way to play

local function levelTitle(index: number): string
	return Worlds.level(index).title
end

local function portalCFrame(): CFrame
	return HubLayout.cframe(HubLayout.portal.x, HubLayout.portal.z, 0)
end

local function buildSwirl(center: CFrame)
	local holder = ghostPart(Vector3.new(1, 1, 1), center)
	for i = 1, ARMS do
		local inner, outer = Instance.new("Attachment"), Instance.new("Attachment")
		inner.Parent = holder
		outer.Parent = holder
		local beam = Instance.new("Beam")
		beam.Attachment0 = inner
		beam.Attachment1 = outer
		beam.CurveSize0 = 0.8
		beam.CurveSize1 = 1.6
		beam.Width0 = 0.3
		beam.Width1 = 1.2
		beam.Segments = 12
		beam.FaceCamera = true
		beam.LightEmission = 0.8
		beam.LightInfluence = 0
		beam.Color = ColorSequence.new(CREAM, if i % 2 == 0 then GOLD else ORANGE)
		beam.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 0.1),
			NumberSequenceKeypoint.new(0.6, 0.35),
			NumberSequenceKeypoint.new(1, 1),
		})
		beam.Parent = holder
		table.insert(arms, { inner = inner, outer = outer, turn = i / ARMS * math.pi * 2 })
	end
	local light = Instance.new("PointLight")
	light.Color = GOLD
	light.Range = 16
	light.Brightness = 0.5 -- more turns the step white
	light.Parent = holder
	holder.Parent = folder
end

local function buildPortal()
	local portal, spec = portalCFrame(), HubLayout.portal
	local _, gui = panel(HubLayout.signCFrame(portal, spec.sign), spec.sign.size)
	label(gui, "PLAY", CREAM, { 0.02, 0, 0.96, 0.68 }, 0.16)
	planetLabel = label(gui, "", YELLOW, { 0.02, 0.67, 0.96, 0.32 }, 0.09)

	local center = portal * CFrame.new(spec.mouth.at)
	local glow = ghostPart(Vector3.new(spec.mouth.size.X, spec.mouth.size.Y, 0.4), center)
	glow.Material = Enum.Material.Neon
	glow.Color = GO
	glow.Transparency = 0.3
	local round = Instance.new("SpecialMesh")
	round.MeshType = Enum.MeshType.Sphere
	round.Parent = glow
	local sparks = Instance.new("ParticleEmitter")
	sparks.Texture = GameConfig.Assets.Sparkle
	sparks.Color = ColorSequence.new(CREAM, GOLD)
	sparks.LightEmission = 1
	sparks.LightInfluence = 0
	sparks.EmissionDirection = Enum.NormalId.Front
	sparks.Rate = 9
	sparks.Lifetime = NumberRange.new(1, 1.7)
	sparks.Speed = NumberRange.new(2, 4)
	sparks.RotSpeed = NumberRange.new(-120, 120)
	sparks.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, 0.9), NumberSequenceKeypoint.new(1, 0) })
	sparks.Parent = glow
	glow.Parent = folder
	buildSwirl(center * CFrame.new(0, 0, -0.5))
end

-- the seconds until you fly, big over the portal
local function buildCount()
	local spec = HubLayout.portal
	local holder = ghostPart(Vector3.one, portalCFrame() * CFrame.new(spec.globe) * CFrame.new(0, COUNT_LIFT, 0))
	local gui = Instance.new("BillboardGui")
	gui.Size = UDim2.fromScale(COUNT_SIZE, COUNT_SIZE)
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.Enabled = false
	local number = label(gui, "", YELLOW, { 0, 0, 1, 1 }, 0)
	local line = number:FindFirstChildOfClass("UIStroke") :: UIStroke
	line.StrokeSizingMode = Enum.StrokeSizingMode.ScaledSize
	line.Thickness = 0.07
	gui.Parent = holder
	holder.Parent = folder
	Bus.on("FlyCount", function(left: number?)
		gui.Enabled = left ~= nil and left > 0
		number.Text = tostring(left or "")
	end)
end

-- the name and the globe of the planet PLAY goes to
local function refreshPlanet()
	local profile = State.profile
	if not profile then
		return
	end
	local level = player:GetAttribute("FlyLevel")
	local have = Power.ofProfile(profile)
	local testing = player:GetAttribute("TestPower") == true -- admin: fits every planet
	local planet = if type(level) == "number" then level elseif testing then Planets.next(profile) else Power.play(profile)
	local band = if testing then "ready" else Power.band(have, Power.need(planet))
	planetLabel.Text = `{levelTitle(planet)}  -  {Power.looks[if band == "danger" then "unsafe" else band].title}`
	if not Models.ready() or planet == globeFor then
		return
	end
	globeFor = planet
	local old = globe and globe.Parent
	if old then
		old:Destroy()
	end
	globe = nil
	local name = `Globe{Worlds.list[globeFor].id}`
	if Rigs.models[name] then
		local spec = HubLayout.portal
		local model = Models.build(name, spec.globeScale)
		globeHome = portalCFrame() * CFrame.new(spec.globe) * CFrame.new(0, -40 * spec.globeScale, 0) -- a globe turns round its foot, 40 below its middle
		model:PivotTo(globeHome)
		globe = weld(model)
	end
end

local function buildArrows()
	if not Rigs.models.HubArrow then
		return
	end
	for _, at in HubLayout.arrows do
		local home = HubLayout.cframe(at.X, at.Y, 180)
		local model = Models.build("HubArrow")
		model:PivotTo(home)
		table.insert(arrows, { root = weld(model), home = home })
	end
end

-- the camera turns freely up here: the portal and its planet thin out when they stand between it and the hero
local veiled = 0
local function veilPortal(dt: number, hero: Vector3)
	local camera = workspace.CurrentCamera.CFrame.Position
	local middle = portalCFrame().Position
	local from, to = Vector2.new(camera.X, camera.Z), Vector2.new(hero.X, hero.Z)
	local spot = Vector2.new(middle.X, middle.Z)
	local along = to - from
	local k = math.clamp((spot - from):Dot(along) / math.max(along:Dot(along), 0.01), 0, 1)
	-- not while the hero stands at it from the front, where it is the thing to look at
	local between = (from + along * k - spot).Magnitude < 8 and k < 0.9 and camera.Y < HubLayout.FLOOR + 30
	veiled += ((if between then 0.8 else 0) - veiled) * (1 - math.exp(-10 * dt))
	local hub = workspace:FindFirstChild("Hub")
	local frame = hub and hub:FindFirstChild("HubPortal", true)
	for _, holder in { frame or false, globe and globe.Parent or false } do
		if holder then
			for _, part in holder:GetDescendants() do
				if part:IsA("BasePart") then
					part.LocalTransparencyModifier = veiled
				end
			end
		end
	end
end

local function animatePortal(now: number)
	local size = HubLayout.portal.mouth.size
	for _, arm in arms do
		local a = arm.turn - now * 1.4
		local direction = Vector3.new(math.cos(a), math.sin(a), 0)
		arm.inner.CFrame = CFrame.new(direction * 0.4) * CFrame.Angles(0, 0, a)
		-- the outer end lags behind the turn, which bends the arm into a spiral
		arm.outer.CFrame = CFrame.new(direction.X * size.X * 0.46, direction.Y * size.Y * 0.46, 0) * CFrame.Angles(0, 0, a + 1.3)
	end
	if globe then
		move(globe, globeHome * CFrame.new(0, math.sin(now * 1.3) * 0.2, 0) * CFrame.Angles(0, now * 0.6, 0))
	end
	for i, arrow in arrows do -- one hop after the other runs towards the portal
		local hop = math.max(math.sin(now * 5 - i * 1.1), 0)
		move(arrow.root, arrow.home * CFrame.new(0, hop * 0.7, -hop * 0.5))
	end
end

---------------------------------------------------------------- pads

local function refreshPad(pad: Pad)
	local csv = pad.model:GetAttribute("Players")
	local count = if type(csv) == "string" and csv ~= "" then #string.split(csv, ",") else 0
	local level = pad.model:GetAttribute("Level")
	local planet = if count > 1 and type(level) == "number" and level > 0 then `{levelTitle(level)}  ` else ""
	pad.planet.Text = `{planet}{count}/{GameConfig.MaxParty}`
	for i, disc in pad.feet do
		disc.Transparency = if i <= count then 0.35 else 1
	end
end

local function buildPad(index: number, model: Model)
	local at = HubLayout.pads[index]
	local cframe = HubLayout.cframe(at.x, at.z, 0)
	local _, gui = panel(HubLayout.signCFrame(cframe, HubLayout.padSign), HubLayout.padSign.size)
	label(gui, "PLAY WITH FRIENDS", CREAM, { 0.02, 0.02, 0.96, 0.44 }, 0.12)
	local feet = {}
	for i, spot in HubLayout.padPlaces do
		local disc = ghostPart(Vector3.new(0.1, 4.2, 4.2), cframe * CFrame.new(spot.X, 1.68, spot.Y) * CFrame.Angles(0, 0, math.pi / 2))
		disc.Shape = Enum.PartType.Cylinder
		disc.Material = Enum.Material.Neon
		disc.Color = YELLOW
		disc.Parent = folder
		feet[i] = disc
	end
	local pad: Pad = {
		model = model,
		line = label(gui, "", YELLOW, { 0.02, 0.46, 0.96, 0.3 }, 0.09),
		planet = label(gui, "", PINK, { 0.02, 0.76, 0.96, 0.22 }, 0.07),
		feet = feet,
		shown = "",
	}
	refreshPad(pad)
	model.AttributeChanged:Connect(function()
		refreshPad(pad)
	end)
	table.insert(pads, pad)
end

local function buildPads()
	local models = workspace:WaitForChild("Hub"):WaitForChild("Pads")
	for i = 1, #HubLayout.pads do
		buildPad(i, models:WaitForChild(`Pad{i}`) :: Model)
	end
end

---------------------------------------------------------------- leaderboards

-- "12.3K" for the narrow column
local function short(value: number): string
	for _, unit in { { 1e9, "B" }, { 1e6, "M" }, { 1e4, "K" } } do
		local size = if unit[2] == "K" then 1e3 else unit[1] :: number
		if value >= (unit[1] :: number) then
			return string.format("%.1f%s", value / size, unit[2] :: string)
		end
	end
	return tostring(math.floor(value))
end

-- each attribute holds JSON: a list of { userId, name, value }
local function boardRows(json: any): { { name: string, value: string } }
	local rows = {}
	if type(json) ~= "string" then
		return rows
	end
	local ok, list = pcall(HttpService.JSONDecode, HttpService, json)
	if not ok or type(list) ~= "table" then
		return rows
	end
	for i, entry in list do
		if type(entry) == "table" and #rows < BOARD_ROWS and type(i) == "number" then
			local value = entry.value or 0
			local name = tostring(entry.name or "?")
			table.insert(rows, { name = name, value = if type(value) == "number" then short(value) else tostring(value) })
		end
	end
	return rows
end

local function buildBoards()
	local boards = {}
	for _, item in HubLayout.boards do
		local cframe = HubLayout.cframe(item.x, item.z, item.yaw)
		local _, gui = panel(HubLayout.signCFrame(cframe, HubLayout.boardSign), HubLayout.boardSign.size)
		label(gui, item.title, YELLOW, { 0.02, 0.01, 0.96, 0.17 }, 0.09)
		local board = { key = item.key, names = {}, values = {} }
		for i = 1, BOARD_ROWS do
			local x = if i <= BOARD_ROWS / 2 then 0.02 else 0.52 -- two columns keep the names big enough to read
			local y = 0.19 + (i - 1) % (BOARD_ROWS / 2) * 0.16
			local color = if i <= 3 then ORANGE else CREAM
			local name = label(gui, "", color, { x, y, 0.33, 0.14 }, 0.05)
			local value = label(gui, "", TEAL, { x + 0.34, y, 0.12, 0.14 }, 0.05)
			name.TextXAlignment = Enum.TextXAlignment.Left
			value.TextXAlignment = Enum.TextXAlignment.Right
			board.names[i], board.values[i] = name, value
		end
		table.insert(boards, board)
	end

	local function refresh(source: Instance?)
		for _, board in boards do
			local rows = boardRows(source and source:GetAttribute(board.key))
			for r = 1, BOARD_ROWS do
				local row = rows[r]
				board.names[r].Text = if row then `{r}. {row.name}` elseif r == 1 then "BE THE FIRST!" else ""
				board.values[r].Text = if row then row.value else ""
			end
		end
	end

	refresh(nil)
	task.spawn(function()
		local source = ReplicatedStorage:WaitForChild("Leaderboards", 1e6)
		if source then
			refresh(source)
			source.AttributeChanged:Connect(function()
				refresh(source)
			end)
		end
	end)
end

---------------------------------------------------------------- below and around

local function buildGlow()
	local y = HubLayout.sea.y
	local plane = ghostPart(Vector3.new(1400, 1, 1000), CFrame.new(0, y - 0.5, -120))
	plane.Transparency = 0
	plane.Material = Enum.Material.Neon
	plane.Color = HEX("3A1C86")
	plane.Parent = folder
	for i, color in { HEX("FF4FD8"), TEAL } do -- two sizes of soft spots, so no pattern shows
		local spots = Instance.new("Texture")
		spots.Face = Enum.NormalId.Top
		spots.Texture = GameConfig.Assets.Glow
		spots.Color3 = color
		spots.Transparency = 0.35
		spots.StudsPerTileU = 90 + i * 47
		spots.StudsPerTileV = 70 + i * 39
		spots.OffsetStudsU = i * 40
		spots.Parent = plane
	end
end

-- spots in a jittered grid: mostly behind the back rail, where the camera looks, some along the sides
local function seaSpot(i: number, count: number, random: Random): Vector3
	local back = math.floor(count * 0.7)
	local jitterX, jitterZ = random:NextNumber(-7, 7), random:NextNumber(-6, 6)
	if i <= back then
		local columns = math.ceil(back / 4)
		local column, row = (i - 1) % columns, (i - 1) // columns
		local spread = 40 + row * 4
		return Vector3.new((column - (columns - 1) / 2 + row % 2 * 0.5) * spread + jitterX, 0, -118 - row * 38 + jitterZ)
	end
	local k = i - back - 1
	local side = if k % 2 == 0 then -1 else 1
	local step = k // 2
	return Vector3.new(side * (112 + step % 2 * 34) + jitterX, 0, -70 + step * 22 + jitterZ)
end

local function buildSea()
	buildGlow()
	local random = Random.new(7)
	local pool = {}
	for _, m in Monsters.list do
		if m.tier ~= "boss" then
			table.insert(pool, m)
		end
	end
	random:Shuffle(pool)
	local spec = HubLayout.sea
	for i = 1, spec.count do
		local monster = pool[(i - 1) % #pool + 1]
		local rig = Rigs.models[monster.model]
		local scale = spec.height * random:NextNumber(0.85, 1.25) / math.max(rig.height, rig.radius * 1.3)
		local at = seaSpot(i, spec.count, random) + Vector3.new(0, spec.y, 0)
		-- they all stare up at the roof
		local face = CFrame.lookAt(at, Vector3.new(at.X * 0.6, at.Y, 40)) * CFrame.Angles(math.rad(12), 0, 0)
		local model = Models.build(monster.model, scale)
		model:PivotTo(face)
		table.insert(sea, { root = weld(model), home = face, phase = random:NextNumber(0, 6.28), pace = random:NextNumber(2, 3.6) })
		task.wait()
	end
end

local function buildBlimp()
	local model = Models.build("HubBlimp")
	local sign = HubLayout.blimpSign
	for side = -1, 1, 2 do
		local at = CFrame.new(side * sign.at.X, sign.at.Y, sign.at.Z) * CFrame.Angles(0, -side * math.pi / 2, 0)
		local part, gui = panel(at, sign.size)
		label(gui, GameConfig.GameName, ORANGE, { 0.02, 0.04, 0.96, 0.92 }, 0.16)
		part.Parent = model
	end
	blimp = weld(model)
end

local function buildDummies()
	for _, item in HubLayout.dummies do
		local home = HubLayout.cframe(item.x, item.z, item.yaw)
		local model = Models.build(item.model)
		model:PivotTo(home)
		table.insert(dummies, { root = weld(model), home = home, hit = -10, away = Vector3.xAxis })
	end
end

---------------------------------------------------------------- every frame

local function animateNpc(npc: Npc, now: number, dt: number, head: Vector3)
	local offset = npc.root:PointToObjectSpace(head)
	local distance = offset.Magnitude
	if distance > NPC_RANGE then
		return
	end
	local yaw, pitch = math.sin(now * 0.5 + npc.seed) * 0.25, 0
	if distance < TALK_RANGE then
		yaw = math.clamp(math.atan2(-offset.X, -offset.Z), -1.1, 1.1)
		pitch = math.clamp((offset.Y - 4) / math.max(distance, 4), -0.35, 0.35)
	end
	local blend = 1 - math.exp(-7 * dt)
	npc.look += (yaw - npc.look) * blend
	npc.nod += (pitch - npc.nod) * blend

	-- one hello when you come close, ready again after you leave
	local started = talking[npc]
	if distance < WAVE_RANGE and not started then
		started = now
		talking[npc] = now
	elseif distance > WAVE_RANGE + 6 then
		talking[npc] = nil
	end
	local waving = started ~= nil and now - started < WAVE_TIME
	npc.raise += ((if waving then 1 else 0) - npc.raise) * blend

	local breath = math.sin(now * 2.1 + npc.seed)
	local body = npc.root * npc.body.joint * CFrame.new(0, 0.05 * breath + 0.03, 0) * CFrame.Angles(0.02 * breath, npc.look * 0.12, 0)
	move(npc.body.part, body * npc.body.center)
	local armL, armR = body, body
	for _, joint in npc.joints do
		local base = if joint.parent == "ArmL" then armL elseif joint.parent == "ArmR" then armR else body
		local at = base * joint.joint
		if joint.name == "Head" then
			at *= CFrame.Angles(npc.nod - 0.02 * breath, npc.look * 0.88, 0)
		elseif joint.name == "ArmL" or joint.name == "ArmR" then
			local side = if joint.name == "ArmL" then -1 else 1
			at *= CFrame.Angles(0.05 * breath, 0, side * 0.03 * (1 + breath))
			if joint.name == npc.wave and npc.raise > 0.01 then
				at *= REST:Lerp(npc.lift * CFrame.Angles(0, 0, math.sin(now * 11) * 0.3), npc.raise)
			end
			if side < 0 then
				armL = at
			else
				armR = at
			end
		end
		move(joint.part, at * joint.center)
	end
end

local function padLine(pad: Pad, time: number): string
	local ends = pad.model:GetAttribute("EndsAt")
	if type(ends) == "number" and ends > 0 then
		return `STARTS IN {math.max(math.ceil(ends - time), 0)}`
	end
	return if (pad.model:GetAttribute("Players") or "") ~= "" then "WAITING FOR FRIENDS" else "STEP ON TOGETHER"
end

local function showPadLines()
	local time = workspace:GetServerTimeNow()
	for _, pad in pads do
		local text = padLine(pad, time)
		if text ~= pad.shown then
			pad.shown = text
			pad.line.Text = text
		end
	end
end

local function animateAround(now: number)
	for _, monster in sea do
		local t = now * monster.pace + monster.phase
		local hop = math.abs(math.sin(t))
		move(monster.root, monster.home * CFrame.new(0, hop * 3.2, 0) * CFrame.Angles(0, math.sin(t * 0.5) * 0.2, math.sin(t) * 0.1))
	end
	local ship = blimp
	if ship then
		local spec = HubLayout.blimp
		local a = now / spec.time * math.pi * 2
		local at = Vector3.new(math.cos(a) * spec.radius.X, spec.y + math.sin(now * 0.8) * 1.5, math.sin(a) * spec.radius.Y)
		local ahead = Vector3.new(-math.sin(a) * spec.radius.X, 0, math.cos(a) * spec.radius.Y)
		move(ship, CFrame.lookAt(at, at + ahead) * CFrame.Angles(0, 0, math.sin(now * 0.6) * 0.05))
	end
end

local function animateDummies(now: number, position: Vector3, velocity: Vector3)
	for _, dummy in dummies do
		local since = now - dummy.hit
		local flat = (dummy.home.Position - position) * Vector3.new(1, 0, 1)
		if flat.Magnitude < 4.4 and since > 0.8 and velocity.Magnitude > 4 then
			dummy.hit = now
			dummy.away = if flat.Magnitude > 0.1 then flat.Unit else Vector3.xAxis
			since = 0
		end
		if since < 2.2 then
			local swing = math.sin(since * 11) * math.exp(-since * 2.6) * 0.5
			local axis = UP:Cross(dummy.away)
			move(dummy.root, CFrame.new(dummy.home.Position) * CFrame.fromAxisAngle(axis, swing) * dummy.home.Rotation)
		end
	end
end

local function bounce(root: BasePart, humanoid: Humanoid)
	local position = root.Position
	if os.clock() - lastBounce < 0.25 or position.Y - HubLayout.FLOOR > 6.2 or root.AssemblyLinearVelocity.Y > 12 then
		return
	end
	for _, at in HubLayout.trampolines do
		if Vector2.new(position.X - at.x, position.Z - at.z).Magnitude < HubLayout.TRAMPOLINE_RADIUS then
			lastBounce = os.clock()
			local v = root.AssemblyLinearVelocity
			humanoid:ChangeState(Enum.HumanoidStateType.Freefall)
			root.AssemblyLinearVelocity = Vector3.new(v.X, GameConfig.Platform.BounceSpeed * 0.85, v.Z)
			Bus.fire("Bounce", position)
			return
		end
	end
end

-- which stand the player is at. The open one keeps a wider ring, so menus don't flicker at the border.
local function standAt(position: Vector3): string?
	if player:GetAttribute("FlyAt") then
		return nil -- about to fly, no menu gets in the way
	end
	local best: string? = nil
	local bestDistance = math.huge
	local function try(menu: string, at: Vector3, radius: number)
		local distance = Vector2.new(at.X - position.X, at.Z - position.Z).Magnitude
		if distance < (if menu == menuOpen then radius + HubLayout.STAND_LEAVE - HubLayout.STAND_RADIUS else radius) and distance < bestDistance then
			best, bestDistance = menu, distance
		end
	end
	for _, shop in HubLayout.shops do
		try(shop.menu, HubLayout.cframe(shop.x, shop.z, shop.yaw):PointToWorldSpace(HubLayout.STAND), HubLayout.STAND_RADIUS)
	end
	for _, npc in HubLayout.npcs do
		if npc.talk then
			try(npc.talk, HubLayout.npcCFrame(npc).Position, HubLayout.TALK_RADIUS)
		end
	end
	return best
end

local STAND_EVERY = 0.1 -- seconds
local STAND_HIGH = 6 -- studs from the ground to the middle of the hero, more = up on something
local standAgain = 0

-- both feet on the ground: not on a rope, in a jump or on a roof
local function grounded(position: Vector3, humanoid: Humanoid): boolean
	return humanoid.FloorMaterial ~= Enum.Material.Air and not Swinger.busy() and position.Y - HubLayout.FLOOR < STAND_HIGH
end

local function checkStand(position: Vector3, humanoid: Humanoid)
	if os.clock() < standAgain then
		return
	end
	standAgain = os.clock() + STAND_EVERY
	local stand = standAt(position)
	if stand ~= menuOpen and stand and not grounded(position, humanoid) then
		stand = nil -- only passing over it
	end
	if stand == menuOpen then
		return
	end
	menuOpen = stand
	if stand then
		Bus.fire("OpenMenu", stand)
	end
end

local function step(dt: number)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local now = os.clock()
	local position = if root then root.Position else CFrame.new(HubLayout.spawn.x, HubLayout.FLOOR + 3, HubLayout.spawn.z).Position
	moves = 0
	for _, npc in npcs do
		animateNpc(npc, now, dt, position + Vector3.new(0, 1.5, 0))
	end
	showPadLines()
	animatePortal(now)
	if root then
		veilPortal(dt, root.Position)
	end
	animateAround(now)
	animateDummies(now, position, if root then root.AssemblyLinearVelocity else ZERO)
	for i = #moveParts, moves + 1, -1 do
		moveParts[i] = nil
		moveFrames[i] = nil
	end
	if CameraRig.flying then
		HubLight.stop()
	else
		HubLight.step(dt)
	end
	workspace:BulkMoveTo(moveParts, moveFrames, Enum.BulkMoveMode.FireCFrameChanged)
	if root and humanoid and humanoid.Health > 0 then
		bounce(root, humanoid)
		checkStand(position, humanoid)
	end
end

---------------------------------------------------------------- switching on and off

local function refreshActive()
	local active = player:GetAttribute("RunId") == nil
	if active then
		folder.Parent = workspace
	else -- a flight still looks back at the roof while it climbs
		task.delay(LINGER, function()
			if player:GetAttribute("RunId") ~= nil then
				folder.Parent = nil
			end
		end)
	end
	if active and not connection then
		connection = RunService.PreSimulation:Connect(step)
	elseif not active and connection then
		connection:Disconnect()
		connection = nil
		HubLight.stop()
		if menuOpen then
			menuOpen = nil
		end
	end
end

-- grass, flowers, bushes and stones: only to look at, so they are single pieces without a model round them
local function buildGarden()
	local garden = Instance.new("Folder")
	garden.Name = "Garden"
	for i, plant in HubGround.plants do
		local rig = Rigs.models[plant.model]
		if rig then
			local body = rig.pieces.Body
			local part = Models.piece(plant.model, "Body")
			part.Name = "Plant"
			part.CanQuery, part.CanTouch = false, false
			part.CastShadow = plant.model == "HubStones" or string.find(plant.model, "Bush") ~= nil
			part.Size = body.size * plant.scale
			part.CFrame = HubLayout.cframe(plant.x, plant.z, plant.yaw, plant.y) * CFrame.new(body.center * plant.scale)
			part.Parent = garden
		end
		if i % 60 == 0 then
			task.wait()
		end
	end
	garden.Parent = folder
end

function Hub.init()
	HubLight.init()
	player:GetAttributeChangedSignal("RunId"):Connect(refreshActive)
	refreshActive()
	buildShops()
	buildSticker()
	buildPortal()
	buildCount()
	Bus.on("Profile", refreshPlanet)
	player:GetAttributeChangedSignal("FlyLevel"):Connect(refreshPlanet)
	refreshPlanet()
	buildBoards()
	task.spawn(function()
		Models.waitReady()
		refreshPlanet()
		buildArrows()
		buildPads()
		for i, spec in HubLayout.npcs do
			buildNpc(spec, i)
		end
		buildDummies()
		buildBlimp()
		buildSea()
		buildGarden()
	end)
end

return Hub
