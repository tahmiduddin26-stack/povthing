--!strict
-- The trip from planet to planet as one long shot. The camera tips over the hero until only floor is in sight; meanwhile the
-- whole planet is pushed under the real ground. Then it pulls back until the round planet hangs in space, follows the hero
-- to the next one and dives down to the landing place there. The real floor bends over the planet and what stands on it
-- slides into the ground (FlightGround, FlightSpace.hubGround). Then only a round patch of the same colour is left, the real
-- world goes unseen, and the planets change from huge ones to toys in the same picture (see FlightPath).
-- client/Game starts it with Flight.begin(plan), builds the arena meanwhile and says Flight.ready() when it stands.
-- While Flight.active is true this module holds the camera, the light and the real character.
-- Whatever happens (landing, error, Flight.stop()), finish() puts all of them back and fires Bus "FlightEnd".

local ContentProvider = game:GetService("ContentProvider")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local HubLayout = require(Shared.HubLayout)
local Models = require(Shared.Models)
local Monsters = require(Shared.Monsters)
local Power = require(Shared.Power)
local Rigs = require(Shared.Rigs)
local Weapons = require(Shared.Weapons)
local Worlds = require(Shared.Worlds)
local Bus = require(script.Parent.Bus)
local FlightGround = require(script.Parent.FlightGround)
local FlightPath = require(script.Parent.FlightPath)
local FlightSpace = require(script.Parent.FlightSpace)
local CameraRig = require(script.Parent.Game.CameraRig)
local Input = require(script.Parent.Input)
local Outfit = require(script.Parent.Outfit)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)

export type Plan = {
	from: number, -- the planet we stand on, 0 = the hub
	level: Worlds.Level, -- where we go
	spot: Vector3, -- where the middle of the hero lands, FEET above the floor
	crew: { Player }, -- team mates
	leave: () -> (), -- the old world is out of sight: take it away
	arrive: () -> (), -- the new world comes into sight: light it
	failed: () -> (), -- the show broke, cover the screen another way
}
type Pose = { CFrame } -- one offset per part, seen from the root
export type Figure = { model: Model, parts: { BasePart }, poses: { [string]: Pose } }
type Wisp = { image: ImageLabel, at: number }
type Link = { a: BasePart, b: BasePart, name: string?, c0: CFrame, c1: CFrame }

local Flight = {}
Flight.active = false

-- SETTINGS ------------------------------------------------------------------------------------------------------------

local CROUCH, CLIMB, CROSS, DIVE, SETTLE = 0.45, 2.3, 2.5, 2.4, 0.4 -- seconds, 8 together
local SKIP_AFTER = 1
local HURRY = 3 -- a skipped flight goes on this many times as fast
local SWAP = 0.8 -- how far up the huge planet and the toy change places, after everything real has sunk
local TOUCHDOWN = 0.8 -- part of DIVE after which the feet are on the floor

local SPACE = Vector3.new(-3000, 2500, -5000) -- the hub is at 0, 100, 0 and the arenas from 0, 200, 6000 to the right
local TOY = 29.5 -- radius of a planet out there
local UNDER_ARENA, UNDER_HUB = 600, 250 -- radius while the real ground stands on it
local ARENA_MIDDLE = Vector3.new(0, 3.5, 26) -- where heroes land, seen from the middle of the arena's floor
local FORMATION = { Vector3.new(-6, 1, 5), Vector3.new(6, 1, 5), Vector3.new(0, -4, 10) }
local WISPS = { 0.16, 0.25, 0.34, 0.43, 0.52, 0.62 } -- how far up the thin clouds hang, along the climb
local FEET = 3.5
local PARKED = Vector3.new(0, -40, 0) -- the real character waits under the floor of the new arena

local T = GameConfig.Assets
local C = UI.Colors
local WHITE = Color3.new(1, 1, 1)
local CENTER = Vector2.new(0.5, 0.5)
local player = Players.LocalPlayer

-- STATE OF THE TRIP ---------------------------------------------------------------------------------------------------

local plan: Plan? = nil
local thread: thread? = nil
local arenaReady = false
local hurry = false
local canSkip = false
local landed = false
local cast: Folder? = nil -- the flying heroes
local hero: Figure? = nil
local mates: { Figure } = {}
local trails: { Trail } = {}
local home: FlightSpace.Planet? = nil
local goal: FlightSpace.Planet? = nil
local wind: Part? = nil
local jet: { Beam } = {} -- the glowing trail from the ground up to the hero: a soft wide one and a thin bright one
local jetFoot: Part? = nil
local wisps: { Wisp } = {}
local worldLight: FlightSpace.Light? = nil -- the light down on the ground
local pace = 0 -- how fast the planets turn
local heading = Vector3.yAxis
local frame = 0 -- seconds of the last frame

local ease = FlightPath.ease
local move = FlightSpace.move

local function realRoot(who: Player): BasePart?
	local character = who.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

-- the real character stands still: out of sight while its double flies, on its spot once that has landed
local function hold(current: Plan)
	local root = realRoot(player)
	if root then
		root.Anchored = true
		root.CFrame = CFrame.new(if landed then current.spot else current.spot + PARKED)
	end
end

-- runs `fn` every frame with 0..1. A slow frame of the arena being built stretches the show instead of cutting it.
local function play(current: Plan, seconds: number, fn: (number) -> ())
	local t = 0
	repeat
		frame = math.min(RunService.PreRender:Wait(), 0.05) * (if hurry then HURRY else 1)
		t += frame
		hold(current)
		fn(math.min(t / seconds, 1))
		FlightSpace.step(frame, pace)
		FlightSpace.fadeCurtain(frame)
		FlightSpace.flush()
	until t >= seconds
end

-- HEROES: anchored doubles of the characters, posed by hand -----------------------------------------------------------------

local function turn(x: number, y: number?, z: number?): CFrame
	return CFrame.Angles(math.rad(x), math.rad(y or 0), math.rad(z or 0))
end

-- where a limb points, seen from the part it hangs on. +X lifts it forward
local POSES: { [string]: { [string]: CFrame } } = {
	crouch = {
		UpperTorso = turn(-25),
		Head = turn(15),
		LeftUpperArm = turn(-45),
		RightUpperArm = turn(-45),
		LeftUpperLeg = turn(70),
		RightUpperLeg = turn(70),
		LeftLowerLeg = turn(-115),
		RightLowerLeg = turn(-115),
		LeftFoot = turn(45),
		RightFoot = turn(45),
	},
	fly = {
		Head = turn(40),
		RightUpperArm = turn(172),
		LeftUpperArm = turn(-12, 0, -8),
		RightUpperLeg = turn(18),
		RightLowerLeg = turn(-50),
		LeftUpperLeg = turn(-6),
		LeftFoot = turn(-35),
		RightFoot = turn(-35),
	},
	fall = {
		Head = turn(-15),
		LeftUpperArm = turn(20, 0, -120),
		RightUpperArm = turn(20, 0, 120),
		LeftUpperLeg = turn(45),
		RightUpperLeg = turn(15),
		LeftLowerLeg = turn(-70),
		RightLowerLeg = turn(-30),
	},
}
local R6: { [string]: string } =
	{ ["Left Arm"] = "LeftUpperArm", ["Right Arm"] = "RightUpperArm", ["Left Leg"] = "LeftUpperLeg", ["Right Leg"] = "RightUpperLeg" }

local function linksOf(from: Instance, links: { Link })
	for _, d in from:GetDescendants() do
		local joint = d:IsA("Motor6D") or d:IsA("AnimationConstraint")
		if joint or d:IsA("JointInstance") or d:IsA("WeldConstraint") then
			local j = d :: any
			local a, b = j.Part0 :: BasePart?, j.Part1 :: BasePart?
			if a and b then
				local welded = d:IsA("WeldConstraint")
				table.insert(links, {
					a = a,
					b = b,
					name = if joint then R6[b.Name] or b.Name else nil,
					c0 = if welded then a.CFrame:ToObjectSpace(b.CFrame) else j.C0,
					c1 = if welded then CFrame.identity else j.C1,
				})
			end
		end
	end
end

-- walks from the root along all joints and finds out where every part is in this pose
local function strike(root: BasePart, links: { Link }, turns: { [string]: CFrame }): { [BasePart]: CFrame }
	local at: { [BasePart]: CFrame } = { [root] = CFrame.identity }
	local found = true
	while found do
		found = false
		for _, link in links do
			local a, b = at[link.a], at[link.b]
			if a and not b then
				if link.name then
					at[link.b] = a * CFrame.new(link.c0.Position) * (turns[link.name] or CFrame.identity) * CFrame.new(-link.c1.Position)
				else
					at[link.b] = a * link.c0 * link.c1:Inverse()
				end
				found = true
			elseif b and not a and not link.name then
				at[link.a] = b * link.c1 * link.c0:Inverse()
				found = true
			end
		end
	end
	return at
end

local function dressUp(copy: Model, suit: string?, gun: string?): Instance?
	if not suit or not Rigs.models[suit] then
		return nil
	end
	local worn = Outfit.dress(copy, { hero = suit, gun = gun }) :: any
	if worn then
		return worn.holder
	end
	-- the original wears a suit, so its limbs are invisible: a plain avatar is better than none
	for _, part in copy:GetChildren() do
		if part:IsA("BasePart") and part.Name ~= "HumanoidRootPart" then
			part.Transparency = 0
		end
	end
	return nil
end

local function addTrail(root: BasePart, color: Color3)
	local a = UI.new("Attachment", { Position = Vector3.new(0, 0.5, 0), Parent = root })
	local b = UI.new("Attachment", { Position = Vector3.new(0, -0.5, 0), Parent = root })
	local trail = UI.new("Trail", {
		Attachment0 = a,
		Attachment1 = b,
		FaceCamera = true,
		Color = ColorSequence.new(color:Lerp(WHITE, 0.5), color),
		Transparency = NumberSequence.new(0.25, 1),
		WidthScale = NumberSequence.new(1, 0),
		Lifetime = 0.55,
		LightEmission = 1,
		LightInfluence = 0,
		Parent = root,
	})
	table.insert(trails, trail)
	UI.new("ParticleEmitter", {
		Texture = T.Sparkle,
		Color = ColorSequence.new(color:Lerp(WHITE, 0.4)),
		Size = NumberSequence.new(1.3, 0),
		Lifetime = NumberRange.new(0.4, 0.7),
		Speed = NumberRange.new(1, 4),
		SpreadAngle = Vector2.one * 180,
		Rate = 22,
		LightEmission = 0.8,
		LightInfluence = 0,
		Parent = root,
	})
end

-- switched off, a ribbon fades away where it is
local function setTrails(on: boolean)
	for _, trail in trails do
		if trail.Enabled ~= on then
			trail.Enabled = on
		end
	end
end

-- before the heroes jump to another place, or the ribbon would span the whole world
local function cutTrails()
	setTrails(false)
	for _, trail in trails do
		trail:Clear()
	end
end

local function colorOf(who: Player): Color3
	local suit = who:GetAttribute("Hero") :: string?
	local entry = suit and Weapons.heroById[suit]
	return if entry then entry.color else C.Teal
end

-- `poses` and `gun`: for shows that need other ones than a flight (client/PackShow)
local function figureOf(who: Player, parent: Folder, poses: { [string]: { [string]: CFrame } }?, gun: string?): Figure?
	local character = who.Character
	if not character or not realRoot(who) then
		return nil
	end
	local archivable = character.Archivable
	character.Archivable = true
	local copy = character:Clone()
	character.Archivable = archivable
	local root = copy:FindFirstChild("HumanoidRootPart") :: BasePart
	for _, d in copy:GetDescendants() do
		if
			d:IsA("LuaSourceContainer")
			or d:IsA("Sound")
			or d:IsA("Animator")
			or d:IsA("ForceField")
			or (d:IsA("Constraint") and not d:IsA("AnimationConstraint"))
		then
			d:Destroy()
		elseif d:IsA("Humanoid") then -- stays for the clothes, but must not think
			d.EvaluateStateMachine = false
			d.RequiresNeck = false
			d.BreakJointsOnDeath = false
			d.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
			d.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
		end
	end
	local suit = who:GetAttribute("Hero") :: string?
	local clothes = dressUp(copy, suit, gun)
	local links: { Link } = {}
	linksOf(copy, links)
	if clothes then
		linksOf(clothes, links)
		for _, piece in clothes:GetChildren() do
			piece.Parent = copy
		end
		clothes:Destroy()
	end

	local figure: Figure = { model = copy, parts = {}, poses = {} }
	for name, turns in poses or POSES do
		local at = strike(root, links, turns)
		if #figure.parts == 0 then
			for part in at do
				table.insert(figure.parts, part)
			end
		end
		local pose: Pose = {}
		for i, part in figure.parts do
			pose[i] = at[part] or CFrame.identity
		end
		figure.poses[name] = pose
	end
	for _, d in copy:GetDescendants() do
		if d:IsA("JointInstance") or d:IsA("WeldConstraint") or d:IsA("AnimationConstraint") then
			d:Destroy()
		elseif d:IsA("BasePart") then
			d.Anchored = true
			d.CanCollide, d.CanQuery, d.CanTouch, d.CastShadow = false, false, false, true
			if not table.find(figure.parts, d) then
				d.Transparency = 1
			else
				d.Parent = copy -- out of its accessory, or Roblox would weld it on again
			end
		end
	end
	if not poses then
		addTrail(root, colorOf(who))
	end
	copy.Name = "FlyingHero"
	copy.Parent = parent
	return figure
end
Flight.double = figureOf

local function place(figure: Figure?, at: CFrame, pose: string, into: string?, share: number?)
	if figure then
		local offsets = figure.poses[pose]
		local others = if into then figure.poses[into] else offsets
		for i, part in figure.parts do
			move(part, at * (if into then offsets[i]:Lerp(others[i], share or 1) else offsets[i]))
		end
	end
end

-- the frame of somebody who flies along `direction`: looks there, belly down (or away from the camera on the way up)
local function flying(at: Vector3, direction: Vector3): CFrame
	local belly = Vector3.new(0, -1, -1.2 * direction.Y)
	belly = (belly - direction * belly:Dot(direction)).Unit
	return CFrame.fromMatrix(at, belly:Cross(direction), -belly, -direction)
end

-- everybody in flight. `direction` is only a wish: heroes turn smoothly
local function fly(at: Vector3, direction: Vector3, roll: number)
	heading = heading:Lerp(direction.Unit, 1 - math.exp(-9 * frame)).Unit
	local way = flying(at, heading)
	place(hero, way * CFrame.Angles(-1.4, 0, 0) * CFrame.Angles(0, roll, 0), "fly")
	for i, mate in mates do
		place(mate, way * CFrame.new(FORMATION[i]) * CFrame.Angles(-1.4, 0, 0) * CFrame.Angles(0, -roll * i, 0), "fly")
	end
end

-- STREAKS, WISPS AND THE JET -------------------------------------------------------------------------------------------------

local function hidden(size: Vector3): Part
	local part = FlightSpace.part(Enum.PartType.Block, WHITE, false)
	part.Transparency = 1
	part.Size = size
	return part
end

-- streaks that rush past the hero, out of a wall far in front of the camera
local function addWind()
	local part = hidden(Vector3.new(80, 50, 1))
	UI.new("ParticleEmitter", {
		Name = "Streaks",
		Enabled = false,
		LockedToPart = true,
		Texture = T.Streak,
		EmissionDirection = Enum.NormalId.Back,
		Orientation = Enum.ParticleOrientation.VelocityParallel,
		Speed = NumberRange.new(190, 260),
		SpreadAngle = Vector2.zero,
		Lifetime = NumberRange.new(0.4, 0.5),
		Rate = 34,
		Size = NumberSequence.new(2.2),
		Squash = NumberSequence.new(1.8),
		Transparency = NumberSequence.new(0.4, 1),
		LightEmission = 1,
		LightInfluence = 0,
		Parent = part,
	})
	wind = part
end

local function setWind(on: boolean)
	local emitter = wind and wind:FindFirstChildOfClass("ParticleEmitter")
	if emitter and emitter.Enabled ~= on then
		emitter.Enabled = on
	end
end

local function blow(camera: CFrame)
	if wind then
		move(wind, camera * CFrame.new(0, 0, -90))
	end
end

-- thin clouds beside the way up (or down): the camera passes them one after the other
local function addWisps(rest: FlightPath.Rest, planet: FlightSpace.Planet, yaw: number, color: Color3)
	for i, k in WISPS do
		local shot = FlightPath.climb(rest, planet.centre, FlightSpace.radius, yaw, k)
		local far = (shot.at.Position - shot.focus).Magnitude
		local side = if i % 2 == 0 then 1 else -1
		local part = hidden(Vector3.one)
		part.CFrame = shot.at * CFrame.new(side * far * 0.5, (i % 3 - 1) * far * 0.2, 0)
		local gui = UI.new("BillboardGui", { Size = UDim2.fromScale(far * 0.62, far * 0.4), LightInfluence = 0, Adornee = part, Parent = part })
		local image = UI.new("ImageLabel", {
			Size = UDim2.fromScale(1, 1),
			BackgroundTransparency = 1,
			Image = T.Cloud,
			ImageColor3 = color:Lerp(WHITE, 0.85),
			ImageTransparency = 1,
			ScaleType = Enum.ScaleType.Fit,
			Parent = gui,
		})
		table.insert(wisps, { image = image, at = k })
	end
end

local function dropWisps()
	for _, wisp in wisps do
		local part = wisp.image:FindFirstAncestorWhichIsA("BasePart")
		if part then
			part:Destroy()
		end
	end
	table.clear(wisps)
end

-- k: how far up the camera is
local function fadeWisps(k: number)
	for _, wisp in wisps do
		local since = k - wisp.at
		wisp.image.ImageTransparency = if since < 0 then 1 else 0.35 + 0.65 * ease(since / 0.3)
	end
end

-- the ribbon that rises from the planet: wide down there, thin at the feet of the hero
local function addJet(foot: Vector3)
	local root = hero and hero.model:FindFirstChild("HumanoidRootPart")
	if not root then
		return
	end
	local color = colorOf(player)
	local part = hidden(Vector3.one)
	part.CFrame = CFrame.new(foot)
	jetFoot = part
	local a = UI.new("Attachment", { CFrame = CFrame.Angles(0, 0, math.pi / 2), Parent = part }) -- its X points up
	local b = UI.new("Attachment", { Position = Vector3.new(0, -2.2, 0), Parent = root })
	for i = 1, 2 do
		jet[i] = UI.new("Beam", {
			Attachment0 = a,
			Attachment1 = b,
			FaceCamera = true,
			Segments = 24,
			Width0 = 0,
			Width1 = 0,
			Texture = if i == 1 then T.Glow else "", -- stretched over the whole way: soft edges, soft ends
			TextureMode = Enum.TextureMode.Stretch,
			Color = ColorSequence.new(color, color:Lerp(WHITE, if i == 1 then 0.2 else 0.7)),
			Transparency = NumberSequence.new(if i == 1 then 0.5 else 1, if i == 1 then 0.2 else 0.15),
			LightEmission = 1,
			LightInfluence = 0,
			Parent = part,
		})
	end
end

local function setJet(amount: number, at: Vector3)
	if not jetFoot then
		return
	end
	local way = at - jetFoot.Position
	local length = way.Magnitude
	if length > 1 then -- leaves the ground half upwards, half towards the hero: a bow without a corner
		local up = (way.Unit + Vector3.yAxis * 0.25).Unit
		jetFoot.CFrame = CFrame.new(jetFoot.Position) * CFrame.fromMatrix(Vector3.zero, up:Cross(Vector3.zAxis).Unit, up)
	end
	for i, beam in jet do
		local wide = if i == 1 then 3.4 else 0.55
		beam.Enabled = amount > 0
		beam.Width0 = (0.3 + length * 0.004) * wide * amount
		beam.Width1 = wide * amount
		beam.CurveSize0 = length * 0.2
	end
end

local function dropJet()
	if jetFoot then
		jetFoot:Destroy()
	end
	jetFoot = nil
	table.clear(jet)
end

-- THE GROUND --------------------------------------------------------------------------------------------------------------------

local function dropSpace()
	FlightSpace.clear()
	FlightSpace.dropSky()
	FlightGround.restore()
	table.clear(wisps)
	home, goal, wind, jetFoot = nil, nil, nil, nil
	table.clear(jet)
	local light = worldLight
	worldLight = nil
	if light then
		FlightSpace.light(light, light, 0)
	end
end

-- THE CARD: name of the planet, the way through the galaxy, the skip hint -----------------------------------------------------------

local ROUTE = 7
local SHOWN, HIDDEN = UDim2.new(0.5, 0, 1, -34), UDim2.new(0.5, 0, 1, 300)
local ROUTE_SHOWN, ROUTE_HIDDEN = UDim2.new(0.5, 0, 0, 30), UDim2.new(0.5, 0, 0, -120)
local board: ScreenGui
local card: Frame
local band: Frame
local route: Frame
local dots: { Frame } = {}
local kicker: TextLabel
local title: TextLabel
local guardian: TextLabel
local hint: TextLabel
local cardOut = false
local skipContext: InputContext

local function buildRoute()
	route = UI.new("Frame", {
		Name = "Route",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = ROUTE_HIDDEN,
		Size = UDim2.fromOffset(ROUTE * 62, 44),
		BackgroundTransparency = 1,
		Parent = board,
	})
	UI.new("Frame", {
		Name = "Line",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, -62, 0, 6),
		BackgroundColor3 = C.Soft,
		BorderSizePixel = 0,
		Parent = route,
	}, { UI.stroke(3) })
	for i = 1, ROUTE do
		dots[i] = UI.new("Frame", {
			Name = "Planet",
			AnchorPoint = CENTER,
			Position = UDim2.new(0, (i - 0.5) * 62, 0.5, 0),
			BorderSizePixel = 0,
			ZIndex = 2,
			Parent = route,
		}, { UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0) }), UI.stroke(4) })
	end
end

local function buildCard()
	board = UI.root("FlightCard", 91, Enum.ScreenInsets.DeviceSafeInsets)
	UI.atLeast(board, 880)
	board.Enabled = false
	UI.new("TextButton", {
		Name = "Tap",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, 600, 1, 600),
		BackgroundTransparency = 1,
		AutoButtonColor = false,
		Selectable = false,
		Text = "",
		Parent = board,
	}).Activated
		:Connect(function()
			Flight.skip()
		end)
	buildRoute()
	card = UI.new("Frame", {
		Name = "Card",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = HIDDEN,
		Size = UDim2.fromOffset(820, 200),
		BackgroundTransparency = 1,
		Parent = board,
	})
	band = UI.new("Frame", {
		Name = "Band",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 4),
		Size = UDim2.fromOffset(780, 104),
		Rotation = -2,
		BorderSizePixel = 0,
		Parent = card,
	}, { UI.cut(26), UI.stroke(6), UI.shadow(8, 6) })
	kicker = UI.label({ TextSize = 44, Role = "title", Color = C.Yellow, Size = UDim2.new(1, 0, 0, 50), ZIndex = 4, Parent = card })
	title = UI.label({
		TextSize = 92,
		Role = "title",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 4),
		Size = UDim2.fromOffset(740, 104),
		ZIndex = 4,
		Parent = card,
	})
	guardian = UI.label({ TextSize = 30, AnchorPoint = Vector2.new(0, 1), Position = UDim2.fromScale(0, 1), Size = UDim2.new(1, 0, 0, 38), Parent = card })
	hint = UI.label({
		TextSize = 20,
		Color = C.Soft,
		Align = "Right",
		AnchorPoint = Vector2.new(1, 1),
		Position = UDim2.new(1, -28, 1, -20),
		Size = UDim2.fromOffset(200, 30),
		Visible = false,
		Parent = board,
	})
end

local function writeCard(level: Worlds.Level)
	kicker.Text = `PLANET {level.id}`
	title.Text = level.title
	band.BackgroundColor3 = UI.shade(level.color, 0.8)
	local final = Monsters.byName[level.final]
	guardian.Text = `{if level.finalIsBoss then "BIG BOSS" else "GUARDIAN"}: {if final then final.title else string.upper(level.final)}`
	guardian.TextColor3 = if level.finalIsBoss then C.Yellow else C.White
	local first = math.clamp(level.index - 3, 1, math.max(Worlds.COUNT - ROUTE + 1, 1))
	for i, dot in dots do
		local index = first + i - 1
		local here = index == level.index
		dot.Visible = index <= Worlds.COUNT
		dot.Size = UDim2.fromOffset(if here then 42 else 26, if here then 42 else 26)
		dot.BackgroundColor3 = if index <= level.index then Worlds.level(index).color else C.Line;
		(dot:FindFirstChildOfClass("UIStroke") :: UIStroke).Color = if here then C.Yellow else C.Ink
	end
end

local function showCard(on: boolean)
	if cardOut ~= on then
		cardOut = on
		UI.tween(card, 0.35, { Position = if on then SHOWN else HIDDEN }, if on then Enum.EasingStyle.Back else Enum.EasingStyle.Quad)
		UI.tween(route, 0.35, { Position = if on then ROUTE_SHOWN else ROUTE_HIDDEN }, Enum.EasingStyle.Quad)
		if on then
			UI.sound("Card")
		end
	end
end

local function buildSkip()
	skipContext = UI.new("InputContext", { Name = "Flight", Priority = 3500, Sink = true, Enabled = false })
	local action = UI.new("InputAction", { Name = "Skip", Type = Enum.InputActionType.Bool, Parent = skipContext })
	for _, key in { Enum.KeyCode.Space, Enum.KeyCode.Return, Enum.KeyCode.ButtonA } do
		UI.new("InputBinding", { Name = key.Name, KeyCode = key, Parent = action })
	end
	action.Pressed:Connect(function()
		Flight.skip()
	end)
	skipContext.Parent = ReplicatedStorage
	Input.onMode(function(mode)
		hint.Text = if mode == "Touch" then "TAP TO SKIP" elseif mode == "Gamepad" then `{Input.glyph("Confirm")} TO SKIP` else "SPACE TO SKIP"
	end)
end

-- THE TRIP, SCENE BY SCENE ---------------------------------------------------------------------------------------------------------

local spots: { CFrame } = {} -- where the team mates stood
local restNow: FlightPath.Rest = { focus = Vector3.zero, pitch = 0, distance = 1 }
local start = CFrame.identity
-- the picture the film starts from, however the player had turned it, and when it took over
local leaveFrom, leaveFov, leftAt = CFrame.identity, FlightPath.GROUND_FOV, 0
local LEAVE = 0.6 -- seconds to swing from there to the film's own picture
local yawNow = FlightPath.YAW
local aside = Vector3.zero -- how far the hero has circled away from its place

local function look(shot: FlightPath.Shot)
	local blend = ease((os.clock() - leftAt) / LEAVE)
	if blend < 1 then
		CameraRig.shot(leaveFrom:Lerp(shot.at, blend), shot.focus, leaveFov + (shot.fov - leaveFov) * blend)
	else
		CameraRig.shot(shot.at, shot.focus, shot.fov)
	end
end

local ground = Vector3.zero -- the middle of the huge planet the climb (or the dive) is reckoned with
local groundRadius = 1

-- a place on the way between ground and space, on the stage that stands right now
local function staged(at: Vector3, planet: FlightSpace.Planet): Vector3
	return planet.centre + (at - ground) * (FlightSpace.radius / groundRadius)
end

local function climbShot(planet: FlightSpace.Planet, k: number): FlightPath.Shot
	local shot = FlightPath.climb(restNow, ground, groundRadius, yawNow, k)
	return { at = shot.at.Rotation + staged(shot.at.Position, planet), focus = staged(shot.focus, planet), fov = shot.fov }
end

-- how the real ground and the planet fit together when the camera is this far up
local function shapeGround(planet: FlightSpace.Planet, k: number)
	if planet.index == 0 then
		FlightSpace.hubGround(planet, groundRadius, ease((k - 0.08) / 0.14), ease((k - 0.18) / 0.22), ease((k - 0.28) / 0.28))
	else
		FlightGround.shape(FlightSpace.curve(planet.index, groundRadius) * ease(k / 0.4), ease((k - 0.5) / 0.24), ease((k - 0.2) / 0.25))
	end
end

-- the server may have moved a character to the new arena already: then it starts where the camera still looks
local function standing(who: Player, focus: Vector3, side: number): CFrame
	local root = realRoot(who)
	if root and (root.Position - focus).Magnitude < 120 then
		local ahead = root.CFrame.LookVector * Vector3.new(1, 0, 1)
		return CFrame.lookAlong(root.Position, if ahead.Magnitude > 0.1 then ahead else -Vector3.zAxis)
	end
	return CFrame.new(focus + Vector3.new(side, 0, 0))
end

local function gather(current: Plan)
	local camera = workspace.CurrentCamera
	local focus = camera.Focus.Position
	leaveFrom, leaveFov, leftAt = camera.CFrame, camera.FieldOfView, os.clock()
	restNow = {
		focus = focus,
		pitch = math.max(math.deg(math.asin(math.clamp(-camera.CFrame.LookVector.Y, -1, 1))), 10),
		distance = math.max((camera.CFrame.Position - focus).Magnitude, 10),
	}
	local group = Instance.new("Folder")
	group.Name = "FlyingHeroes"
	group.Parent = workspace
	cast = group
	start = standing(player, focus, 0)
	hero = figureOf(player, group)
	cutTrails()
	table.clear(spots)
	for i, mate in current.crew do
		local figure = if i <= #FORMATION then figureOf(mate, group) else nil
		if figure then
			table.insert(mates, figure)
			table.insert(spots, standing(mate, focus, if i % 2 == 0 then 6 else -6))
		end
	end
	cutTrails()
end

-- crouch, while the camera tips over and the planets are made, one per frame
local function crouch(current: Plan)
	FlightSpace.open()
	local to = current.level.index
	local slot = 0
	play(current, CROUCH, function(k)
		slot += 1
		if slot == 1 then
			home = FlightSpace.add(current.from, 1)
		elseif slot == 2 then
			goal = FlightSpace.add(to, 2)
		elseif slot == 3 and to < Worlds.COUNT then
			FlightSpace.add(to + 1, 3)
		elseif slot == 4 then
			addWind()
		end
		local low = CFrame.new(0, -1.1 * ease(k * 2), 0)
		place(hero, start * low, "crouch")
		for i, mate in mates do
			place(mate, spots[i] * low, "crouch")
		end
		look(FlightPath.tip(restNow, k))
	end)
end

-- only floor is in sight: the flat world becomes a round one
local function goRound(current: Plan)
	local planet = home
	assert(planet and goal, "the planets were not made in time")
	worldLight = FlightSpace.readLight()
	local floor = start.Position - Vector3.yAxis * FEET
	local radius = UNDER_ARENA
	if current.from == 0 then
		FlightGround.hub()
		floor = Vector3.new(0, HubLayout.FLOOR, 0)
		radius = UNDER_HUB
	else
		floor = FlightGround.arena(Vector3.new(restNow.focus.X, current.spot.Y - FEET, restNow.focus.Z))
	end
	ground, groundRadius = FlightSpace.under(current.from, floor, radius), radius
	shapeGround(planet, 0)
	FlightSpace.stage(planet, ground, radius)
	FlightSpace.hangSky(Worlds.list[current.level.world].sky.space)
	addWisps(restNow, planet, FlightPath.YAW, current.level.color)
	addJet(start.Position - Vector3.yAxis * FEET)
end

-- nothing of the old world is left above the ground: it goes, and the huge planets become toys in the same picture
local function shrink(current: Plan)
	local planet = home :: FlightSpace.Planet
	current.leave()
	FlightGround.forget()
	dropWisps()
	FlightSpace.stage(planet, SPACE, TOY)
	if jetFoot then
		jetFoot.CFrame = CFrame.new(staged(jetFoot.Position, planet))
	end
	FlightSpace.addStars(SPACE, (goal :: FlightSpace.Planet).centre)
end

local function climb(current: Plan)
	local planet, light = home :: FlightSpace.Planet, worldLight :: FlightSpace.Light
	local toy = false
	heading = Vector3.yAxis
	Bus.fire("Launch", start.Position - Vector3.yAxis * 3)
	play(current, CLIMB, function(t)
		local k = FlightPath.rise(t)
		pace = k
		if k > SWAP and not toy then
			toy = true
			shrink(current)
		end
		local shot = climbShot(planet, k)
		look(shot)
		local share = 1 - ease(t / 0.45)
		local at = FlightPath.between(shot.at, start.Position, share)
		if t < 0.12 then -- stretching out of the crouch
			local stretch = ease(t / 0.12)
			place(hero, CFrame.new(at) * start.Rotation, "crouch", "fly", stretch)
			for i, mate in mates do
				place(mate, CFrame.new(FlightPath.between(shot.at, spots[i].Position, share)) * spots[i].Rotation, "crouch", "fly", stretch)
			end
		else
			fly(at, Vector3.new(0, 1, -ease((t - 0.6) / 0.4)), math.sin(t * 9) * 0.35)
		end
		if not toy then
			shapeGround(planet, k)
		end
		fadeWisps(k)
		setJet(ease(t / 0.2), at)
		FlightSpace.air(ease((k - SWAP + 0.12) / 0.2))
		FlightSpace.light(light, FlightSpace.SPACE_LIGHT, ease((k - 0.1) / 0.7))
	end)
end

local function cross(current: Plan)
	local from, to = home :: FlightSpace.Planet, goal :: FlightSpace.Planet
	pace = 1
	play(current, CROSS, function(k)
		local shot = FlightPath.cross(from.centre, to.centre, TOY, FlightPath.YAW, k)
		look(shot)
		blow(shot.at)
		local swing = math.sin(k * math.pi * 2)
		local at = shot.at * FlightPath.sway(k)
		fly(at, Vector3.new(-0.5 * math.cos(k * math.pi * 2), 0.45 - k * 0.6, -1), swing * 0.7)
		setJet(1 - ease(k / 0.35), at)
		setWind(k > 0.15 and k < 0.8)
		setTrails(k > 0.04 and k < 0.78) -- gone before the way bends, a ribbon with a corner looks broken
		if k > 0.2 then
			showCard(true)
		end
	end)
	dropJet()
end

-- circling gently until the arena stands
local function orbit(current: Plan)
	local planet = goal :: FlightSpace.Planet
	local time = 0
	yawNow, aside = FlightPath.YAW, Vector3.zero
	while not arenaReady do
		play(current, 0.3, function()
			time += math.min(frame, 0.05)
			yawNow = FlightPath.YAW + 16 * math.sin(time * 0.6)
			local shot = FlightPath.wide(planet.centre, TOY, yawNow)
			look(shot)
			aside = Vector3.new(-7 * (1 - math.cos(time * 1.1)), math.sin(time * 1.7) * 2, 0)
			fly(shot.at * (FlightPath.HERO + aside), Vector3.new(-0.5 * math.sin(time * 1.1), 0.1, -1), math.sin(time * 1.1) * 0.3)
		end)
	end
end

-- the other way round: toys become huge, and under the bare ground of the landing place waits the real arena
local function grow(current: Plan)
	local planet, old = goal :: FlightSpace.Planet, home :: FlightSpace.Planet
	cutTrails()
	FlightSpace.drop(old)
	home = nil
	local diffuse = (worldLight :: FlightSpace.Light).diffuse -- the game never touches this one
	current.arrive()
	worldLight = FlightSpace.readLight();
	(worldLight :: FlightSpace.Light).diffuse = diffuse
	FlightSpace.stage(planet, ground, groundRadius)
	addWisps(restNow, planet, yawNow, current.level.color)
end

local function dropCast()
	local group = cast
	cast, hero = nil, nil
	table.clear(mates)
	table.clear(trails)
	if group then
		group:Destroy()
	end
end

local function touchDown(current: Plan)
	landed = true
	hold(current)
	dropCast()
	Bus.fire("FlightEnd", current.spot - Vector3.yAxis * FEET)
end

local function dive(current: Plan)
	local planet = goal :: FlightSpace.Planet
	local toy = true
	showCard(false)
	local floor = FlightGround.arena(current.spot - ARENA_MIDDLE)
	ground, groundRadius = FlightSpace.under(current.level.index, floor, UNDER_ARENA), UNDER_ARENA
	local pitch, distance = CameraRig.rest(true)
	restNow = { focus = current.spot, pitch = pitch, distance = distance, fov = CameraRig.fov(true) }
	Bus.fire("Dive", workspace.CurrentCamera.CFrame * FlightPath.HERO)
	play(current, DIVE, function(t)
		local k = 1 - ease(t)
		pace = k
		if k < SWAP and toy then
			toy = false
			grow(current)
		end
		local shot = climbShot(planet, k)
		look(shot)
		blow(shot.at)
		setWind(t > 0.12 and t < 0.62)
		if not toy then
			shapeGround(planet, k)
		end
		fadeWisps(k)
		FlightSpace.air(ease((k - SWAP + 0.12) / 0.2))
		FlightSpace.light(if toy then FlightSpace.SPACE_LIGHT else worldLight :: FlightSpace.Light, FlightSpace.SPACE_LIGHT, ease((k - 0.1) / 0.7))
		if t >= TOUCHDOWN then
			if not landed then
				touchDown(current)
			end
			return
		end
		local at = FlightPath.between(shot.at, current.spot, ease((t - 0.38) / (TOUCHDOWN - 0.38))) + shot.at:VectorToWorldSpace(aside) * (1 - ease(t / 0.3))
		local flip = ease((t - 0.52) / 0.18)
		if flip <= 0 then
			local down = ease(t / 0.45)
			setTrails(t > 0.3)
			fly(at, Vector3.new(0, -0.35 - 0.65 * down, -0.95 + 0.8 * down), t * 7)
		else -- feet first
			setTrails(t < 0.76)
			local way = flying(at, heading)
			local body = (way * CFrame.Angles(-1.4, 0, 0)):Lerp(CFrame.new(at), flip)
			place(hero, body, "fly", "fall", flip)
			for i, mate in mates do
				local beside = at + Vector3.new(if i % 2 == 0 then 6 else -6, 0, i * 2)
				place(mate, body.Rotation + (way * FORMATION[i]):Lerp(beside, flip), "fly", "fall", flip)
			end
		end
	end)
	if not landed then
		touchDown(current)
	end
end

-- only floor is in sight again: away with the planet, then the camera leans back into its usual place
local function settle(current: Plan)
	dropSpace()
	play(current, SETTLE, function(k)
		look(FlightPath.tip(restNow, 1 - k))
	end)
end

local function journey(current: Plan)
	yawNow, pace = FlightPath.YAW, 0
	gather(current)
	crouch(current)
	goRound(current)
	climb(current)
	cross(current)
	orbit(current)
	canSkip, hint.Visible = false, false
	dive(current)
	settle(current)
end

-- START AND END ------------------------------------------------------------------------------------------------------------------------

-- puts everything back, from any point of the trip. Safe to call twice.
local function finish()
	local current = plan
	if not current then
		return
	end
	plan, thread = nil, nil
	Flight.active, CameraRig.flying = false, false
	skipContext.Enabled = false
	GuiService.TouchControlsEnabled = true
	board.Enabled, hint.Visible = false, false
	cardOut = false
	card.Position, route.Position = HIDDEN, ROUTE_HIDDEN
	dropSpace()
	dropCast()
	workspace.CurrentCamera.FieldOfView = CameraRig.fov(true)
	if not landed then
		landed = true
		hold(current) -- back above the floor. The run code lets go of the character
		Bus.fire("FlightEnd")
	end
end

function Flight.skip()
	if canSkip then
		hurry = true
		hint.Visible = false
	end
end

-- the arena stands: land as soon as it looks good
function Flight.ready()
	arenaReady = true
end

-- calls the trip off, for example because the server took us home
function Flight.stop()
	local running = thread
	thread = nil
	if running then
		pcall(task.cancel, running)
	end
	finish()
end

function Flight.begin(new: Plan)
	Flight.stop()
	plan = new
	Flight.active, CameraRig.flying = true, true
	arenaReady, hurry, canSkip, landed = false, false, false, false
	board.Enabled = true
	writeCard(new.level)
	skipContext.Enabled = true
	GuiService.TouchControlsEnabled = false
	Bus.fire("Flight", { from = new.from, to = new.level })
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
		finish()
		if not ok then
			warn(`[Flight] {problem}`)
			new.failed()
		end
	end)
	if plan ~= new then
		thread = nil -- it broke before the first frame
	end
end

local function fetch(index: number)
	local list: { Instance } = {}
	for _, mesh in FlightSpace.meshes(index) or {} do
		table.insert(list, mesh)
	end
	ContentProvider:PreloadAsync(list)
end

function Flight.init()
	buildCard()
	buildSkip()
	-- the planets of the next trip are fetched while there is time
	Bus.on("RunEnd", function(data)
		if data.next then
			fetch(data.next)
		end
	end)
	local fetched = false
	Bus.on("Profile", function()
		local profile = State.profile
		if profile and not fetched then
			fetched = true
			task.spawn(function()
				Models.waitReady()
				fetch(0)
				fetch(Power.play(profile))
				ContentProvider:PreloadAsync(FlightSpace.skies() :: any)
			end)
		end
	end)
end

return Flight
