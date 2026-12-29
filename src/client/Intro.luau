--!strict
-- The opening film, 8 seconds, in the real arena of the first run: a quiet garden, the floor breaks open and is full of
-- monsters, the hero leaps, lands in the middle of them, and the name of the game stands there. The last picture is the
-- first one of the fight, so nothing jumps. Everything is worked out from the clock: a skip only sets it forward.
-- At the top of the leap time stops, the DASH button has turned into SMASH, and the film goes on when they press it. So everybody
-- has pressed it once before the fight begins.
--
-- Intro.play(plan)   waits until it is over      Intro.stop()   called off

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Worlds = require(Shared.Worlds)

local ArenaView = require(script.Parent.Game.ArenaView)
local CameraRig = require(script.Parent.Game.CameraRig)
local Slices = require(script.Parent.Game.Slices)
local Bus = require(script.Parent.Bus)
local Flight = require(script.Parent.Flight)
local Input = require(script.Parent.Input)
local Motion = require(script.Parent.Motion)
local Sound = require(script.Parent.Sound)
local UI = require(script.Parent.UI)
local Vfx = require(script.Parent.Vfx)

export type Plan = { origin: Vector3, spot: Vector3, level: Worlds.Level } -- spot: the middle of my hero, who stands there afterwards

local Intro = {}
Intro.active = false

local V = Vector3.new
local STUDIO = RunService:IsStudio()

-- THE BEATS, in seconds
local RUMBLE = 1.15 -- the floor shakes
local BREAK = 1.75 -- cut: they come out of it, the closest ones first
local BOSS = 2.75
local CLOSE = 4 -- cut: they close in, the hero ducks
local LEAP = 4.35
local SMASH = 4.75 -- DASH turns into SMASH
local SLOW = 4.95 -- time slows down, from here on the button can be pressed
local TOP = 5.28 -- time stands still until they do
local HIT = 5.75 -- lands, everything flies, the title
local HOME = 6.35 -- the camera goes up to its place
local CALM = 7.55 -- the title leaves
local LENGTH = 8

local CRAWL = 0.06 -- the slowest it gets on the way to the top
local PATIENCE = 8 -- seconds at the top, then the hero smashes without them
local SKIP_AFTER = 0.8
local SKIP_TO = 7.3
local RISE = 0.42 -- one monster out of the floor
local BURST = 0.75 -- its pieces fly
local HIGH = 21 -- studs the hero leaps
local FEW, MANY = 16, 30
local RINGS = { { 9, 0.2 }, { 15, 0.34 }, { 22, 0.46 } } -- studs from the hero, share of the monsters
local BOSS_FAR = 34
local AWAY = CFrame.new(0, -5000, 0)
local PARKED = V(0, -60, 0) -- the real character waits below the floor
local BAR = 0.1 -- of the screen, each black bar
local GOO = Color3.fromHex("63DE3A")
local HOT = Color3.fromHex("FF7A2E")

local function turn(x: number, y: number?, z: number?): CFrame
	return CFrame.Angles(math.rad(x), math.rad(y or 0), math.rad(z or 0))
end

local POSES: { [string]: { [string]: CFrame } } = {
	stand = { LeftUpperArm = turn(4, 0, -9), RightUpperArm = turn(4, 0, 9) },
	-- something is wrong with this floor
	look = {
		UpperTorso = turn(-16),
		Head = turn(-28),
		LeftUpperArm = turn(18, 0, -42),
		RightUpperArm = turn(18, 0, 42),
		LeftUpperLeg = turn(8, 0, -10),
		RightUpperLeg = turn(8, 0, 10),
	},
	guard = {
		UpperTorso = turn(-8),
		LeftUpperArm = turn(48, 0, -40),
		RightUpperArm = turn(48, 0, 40),
		LeftLowerArm = turn(65),
		RightLowerArm = turn(65),
		LeftUpperLeg = turn(28, 0, -12),
		RightUpperLeg = turn(-12, 0, 12),
		LeftLowerLeg = turn(-34),
		RightLowerLeg = turn(-24),
	},
	duck = {
		UpperTorso = turn(-32),
		Head = turn(22),
		LeftUpperArm = turn(-50, 0, -14),
		RightUpperArm = turn(-50, 0, 14),
		LeftUpperLeg = turn(80, 0, -10),
		RightUpperLeg = turn(80, 0, 10),
		LeftLowerLeg = turn(-112),
		RightLowerLeg = turn(-112),
	},
	leap = {
		Head = turn(16),
		LeftUpperArm = turn(150, 0, -26),
		RightUpperArm = turn(168, 0, 14),
		LeftUpperLeg = turn(62),
		RightUpperLeg = turn(-14),
		LeftLowerLeg = turn(-86),
		RightLowerLeg = turn(-34),
	},
	-- one knee and one fist on the floor
	land = {
		UpperTorso = turn(-38),
		Head = turn(30),
		LeftUpperArm = turn(-30, 0, -62),
		RightUpperArm = turn(62, 0, 6),
		LeftUpperLeg = turn(92, 0, -14),
		RightUpperLeg = turn(24, 0, 12),
		LeftLowerLeg = turn(-96),
		RightLowerLeg = turn(-112),
	},
}

type Guest = {
	model: string,
	parts: { BasePart },
	at: Vector3, -- where it comes up, on the floor
	near: Vector3, -- how close it gets
	born: number,
	height: number,
	phase: number,
	boss: boolean,
	burst: boolean,
}

local player = Players.LocalPlayer
local token = 0
local stage: Folder? = nil
local clock = 0
local wantSkip = false

local screen: ScreenGui
local bars: { Frame } = {}
local caption: TextLabel
local title: Frame
local hint: TextLabel
local skipContext: InputContext
local smashContext: InputContext
local smash: { button: TextButton, disc: Frame, label: TextLabel, beckon: (boolean) -> (), finger: Frame }
local pressed = false -- SMASH

local moveParts: { BasePart } = {}
local moveFrames: { CFrame } = {}

-- SMALL MATHS -------------------------------------------------------------------------------------------------------

local function span(t: number, from: number, to: number): number
	return math.clamp((t - from) / (to - from), 0, 1)
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

local function out(k: number): number
	return 1 - (1 - k) ^ 3
end

-- THE CAST ----------------------------------------------------------------------------------------------------------

-- is there open floor for something this wide? Places are seen from the middle of the arena
local function free(x: number, z: number, room: number): boolean
	local layout = ArenaView.layout
	if not layout then
		return true
	end
	for _, list in { layout.platforms, layout.scenery } :: { { any } } do
		for _, p in list do
			if math.abs(p.x - x) < p.half + room and math.abs(p.z - z) < p.halfZ + room then
				return false
			end
		end
	end
	return true
end

local function guest(plan: Plan, folder: Folder, model: string, offset: Vector3, born: number, boss: boolean): Guest?
	local rig = Rigs.models[model]
	local floor = V(plan.spot.X, plan.origin.Y, plan.spot.Z)
	local at = floor + offset
	if not free(at.X - plan.origin.X, at.Z - plan.origin.Z, rig.radius * (if boss then 0.7 else 0.5)) then
		return nil
	end
	local parts = {}
	for _, piece in Motion.pieces(model) do
		local part = Models.piece(model, piece)
		part.CFrame = AWAY
		part.Parent = folder
		table.insert(parts, part)
	end
	local keep = if boss then 0.72 else 0.42 -- part of the way that is left at the end
	return {
		model = model,
		parts = parts,
		at = at,
		near = floor + offset.Unit * math.max(offset.Magnitude * keep, 5.5),
		born = born,
		height = rig.height,
		phase = math.random() * 5,
		boss = boss,
		burst = false,
	}
end

local function cast(plan: Plan, folder: Folder, mine: number): { Guest }
	local guests: { Guest } = {}
	local count = if Vfx.quality() <= 1 then FEW else MANY
	local kinds = plan.level.regulars
	for ring, r in RINGS do
		local many = math.round(count * r[2])
		for i = 1, many do
			local angle = (i + (ring % 2) * 0.5) / many * math.pi * 2 + math.random() * 0.15
			local offset = V(math.cos(angle), 0, math.sin(angle)) * (r[1] + math.random() * 3)
			local new = guest(plan, folder, kinds[(i + ring) % #kinds + 1], offset, BREAK + 0.05 + (ring - 1) * 0.34 + math.random() * 0.3, false)
			if new then
				table.insert(guests, new)
			end
			if Slices.rest() and token ~= mine then
				return guests
			end
		end
	end
	-- the boss of the planet stands behind them all, where there is room for it
	for _, degrees in { 0, 22, -22, 42, -42, 60, -60 } do
		local angle = math.rad(degrees)
		local new = guest(plan, folder, plan.level.final, V(math.sin(angle), 0, -math.cos(angle)) * BOSS_FAR, BOSS, true)
		if new then
			table.insert(guests, new)
			break
		end
	end
	return guests
end

local function poseGuest(g: Guest, floor: Vector3, t: number, dt: number)
	local first = #moveParts + 1
	local look = V(floor.X - g.at.X, 0, floor.Z - g.at.Z)
	local since = t - g.born
	local gone = t - HIT - (if g.boss then 0.08 else (g.near - floor).Magnitude * 0.008)
	if since < 0 or gone >= BURST then
		for _, part in g.parts do
			table.insert(moveParts, part)
			table.insert(moveFrames, AWAY)
		end
		return
	end
	local rise = if g.boss then RISE * 1.9 else RISE
	local up = span(since, 0, rise)
	-- out of the floor, a little hop at the end of it
	local y = (out(up) - 1) * g.height * 1.15 + math.sin(math.pi * span(since, rise * 0.35, rise * 1.5)) * g.height * 0.3
	local walk = smooth(span(t, g.born + rise, HIT - 0.1))
	local at = g.at:Lerp(g.near, walk) + V(0, y, 0)
	if gone > 0 then
		-- thrown away from the hero, in pieces
		local k = gone / BURST
		at += -look.Unit * 16 * out(k)
		Motion.deathPose(g.model, CFrame.lookAlong(at, look), 1, k, moveFrames, first)
	else
		g.phase += dt
		local pace = if since > rise then (if g.boss then 0.6 else 1.1) else 0
		local roar = if g.boss then span(since, rise * 0.7, rise * 0.7 + 1.1) % 1 else 0
		Motion.pose(g.model, CFrame.lookAlong(at, look), 1, g.phase, pace, roar, 0, moveFrames, first, 0)
	end
	for _, part in g.parts do
		table.insert(moveParts, part)
	end
end

-- THE HERO ----------------------------------------------------------------------------------------------------------

local function poseHero(figure: Flight.Figure, spot: Vector3, t: number)
	local at, yaw = spot, 0 -- 0 = towards the camera of the first shot
	local from, into, share = "stand", "look", 0
	if t < BREAK then
		share = smooth(span(t, RUMBLE + 0.1, RUMBLE + 0.35))
	elseif t < CLOSE then
		from, into, share = "look", "guard", smooth(span(t, BREAK, BREAK + 0.25))
		-- turns round to see them all, the boss last
		yaw = 75 * smooth(span(t, BREAK + 0.3, BREAK + 0.65)) + 105 * smooth(span(t, BOSS + 0.1, BOSS + 0.5))
	elseif t < LEAP then
		from, into, share = "guard", "duck", smooth(span(t, CLOSE, LEAP - 0.06))
		at -= V(0, 1.1 * share, 0)
		yaw = 180
	elseif t < HIT then
		local k = span(t, LEAP, HIT)
		-- hangs at the top, comes down fast
		local high = if k < 0.68 then out(k / 0.68) else 1 - ((k - 0.68) / 0.32) ^ 2
		at += V(0, HIGH * high, 0)
		from, into, share = "duck", "leap", smooth(span(k, 0, 0.18))
		if k > 0.74 then
			from, into, share = "leap", "land", smooth(span(k, 0.74, 0.95))
		end
		yaw = 180 + 360 * smooth(span(k, 0.12, 0.8))
	else
		from, into, share = "land", "stand", smooth(span(t, HIT + 0.75, HIT + 1.25))
		at -= V(0, 1.35 * (1 - share), 0)
		yaw = 180
	end
	local root = CFrame.new(at) * CFrame.Angles(0, math.rad(180 + yaw), 0)
	local a, b = figure.poses[from], figure.poses[into]
	for i, part in figure.parts do
		table.insert(moveParts, part)
		table.insert(moveFrames, root * a[i]:Lerp(b[i], share))
	end
end

-- THE CAMERA --------------------------------------------------------------------------------------------------------

local function aim(t: number, spot: Vector3, height: number): (CFrame, Vector3, number)
	if t < BREAK then -- low and slow, towards the hero
		local k = smooth(span(t, 0, BREAK))
		local target = spot + V(0, 0.6 - 0.6 * smooth(span(t, RUMBLE, BREAK)), 0)
		return CFrame.lookAt(spot + V(7, 0.2, 15):Lerp(V(3.5, 0.4, 10.5), k), target), target, 46
	elseif t < CLOSE then -- high and wide: the whole floor
		local k = smooth(span(t, BREAK, CLOSE))
		local target = spot + V(0, 1, -5):Lerp(V(0, 3, -12), k)
		return CFrame.lookAt(spot + V(-17, 12, 24):Lerp(V(-6, 15, 29), k), target), target, 50
	end
	-- goes up with the leap and looks down past the hero at the horde, then waits over the place of the landing
	local flown = smooth(span(t, LEAP, LEAP + 0.75))
	local low = spot + V(8, 0.6, 14):Lerp(V(4, 37, 13), flown):Lerp(V(3, 13, 22), smooth(span(t, LEAP + 0.85, HIT)))
	local target = V(spot.X, height, spot.Z) + V(0, 1, 0)
	local close = CFrame.lookAt(low, target)
	if t < HOME then
		return close, target, 52
	end
	-- up to where the fight is seen from. The point it looks at stays on the hero all the way
	local k = smooth(span(t, HOME, LENGTH - 0.05))
	local pitch, distance = CameraRig.rest(true)
	local rest = CFrame.new(spot) * CFrame.Angles(-math.rad(pitch), 0, 0) * CFrame.new(0, 0, distance)
	local eye = low:Lerp(rest.Position, k)
	local at = target:Lerp(spot, k)
	local way = CFrame.lookAt(eye, at)
	return way:Lerp(CFrame.new(eye) * rest.Rotation, k ^ 6), at, 52 + (GameConfig.Camera.Fov - 52) * k
end

-- WORDS AND SOUNDS --------------------------------------------------------------------------------------------------

type Beat = { at: number, run: () -> () }

local function beats(floor: Vector3, guests: { Guest }): { Beat }
	local list: { Beat } = {
		{
			at = 0.3,
			run = function()
				caption.Text = "THE FLOOR LOOKS SAFE..."
				caption.Visible = true
			end,
		},
		{
			at = RUMBLE,
			run = function()
				Sound.play("BigTell")
				Sound.play("PlatformCrack", floor)
				Vfx.shake(0.35, 0.8)
				Vfx.ring(floor, 9, GOO, 0.5)
			end,
		},
		{
			at = BREAK,
			run = function()
				caption.Visible = false
				Vfx.shake(0.7, 0.7)
				Vfx.ring(floor, 26, GOO, 0.7)
				Sound.play("GooBig")
			end,
		},
		{
			at = BOSS + 0.35,
			run = function()
				Sound.play("RoarBoss")
				Vfx.shake(0.8, 0.8)
			end,
		},
		{
			at = LEAP,
			run = function()
				Sound.play("Jump")
				Vfx.ring(floor, 7, UI.Colors.White, 0.35)
			end,
		},
		{
			at = HIT,
			run = function()
				Sound.play("PackBurst")
				Sound.play("Slam")
				Sound.play("GooBig")
				Vfx.shake(1, 0.6)
				Vfx.flash(UI.Colors.White, 0.55, 0.22)
				Vfx.explosion(floor, 9, HOT)
				Vfx.ring(floor, 34, GOO, 0.55)
				Vfx.ring(floor, 22, UI.Colors.Yellow, 0.4)
				UI.popIn(title, 1.7)
			end,
		},
		{
			at = CALM,
			run = function()
				hint.Visible = false
				UI.popOut(title)
			end,
		},
	}
	for i, g in guests do
		table.insert(list, {
			at = g.born,
			run = function()
				Vfx.puddle(g.at + V(0, 0.2, 0), if g.boss then 11 else 3.4, GOO, 1.3)
				if g.boss then
					Sound.play("BossPop")
					Vfx.ring(g.at, 20, GOO, 0.5)
				elseif i % 3 == 1 then
					Sound.play("PopGoo", g.at, 0.8 + math.random() * 0.4)
				end
			end,
		})
	end
	table.sort(list, function(a, b)
		return a.at < b.at
	end)
	return list
end

-- THE BUTTON --------------------------------------------------------------------------------------------------------

-- the hero is at the top and waits for them
local function asking(t: number): boolean
	return t >= SLOW and t < HIT and not pressed
end

function Intro.smash()
	if not Intro.active or not asking(clock) then
		return -- as DASH it is only there to be seen
	end
	pressed = true
	Sound.play("Dash")
	Vfx.flash(UI.Colors.White, 0.3, 0.15)
	UI.pop(smash.button, 1.3)
end

local function stepButton(t: number)
	local up, ask = t >= SMASH and t < HOME, asking(t)
	smash.button.Visible = t >= BREAK and t < HIT + 0.25
	local word = if up then "SMASH" else "DASH"
	if smash.label.Text ~= word then
		smash.label.Text = word
		smash.disc.BackgroundColor3 = if up then UI.Colors.Orange else UI.Colors.Teal
		if up then
			UI.pop(smash.button, 1.35)
		end
	end
	smash.disc.BackgroundTransparency = if up then 0 else 0.35
	smash.beckon(ask)
	smash.finger.Visible = ask
	smash.finger.Position = UDim2.new(0.5, 0, 0, -14 - 12 * math.abs(math.sin(os.clock() * 5)))
	if t >= SLOW and t < HIT then
		caption.Visible = ask
		local key = Input.glyph("Smart")
		caption.Text = if key == "" then "TAP SMASH!" else `PRESS {key} TO SMASH!`
	end
	smashContext.Enabled = ask
end

-- how fast the film runs: slower and slower up to the top, and there it stands
local function pace(t: number): number
	if not asking(t) then
		return 1
	end
	return if t >= TOP then 0 else math.max((TOP - t) / (TOP - SLOW), CRAWL)
end

-- the black bars come with the first picture and open for the fight
local function frameBars(t: number)
	local k = BAR * (1 - smooth(span(t, HOME + 0.6, LENGTH)))
	for _, bar in bars do
		bar.Size = UDim2.fromScale(1, k)
	end
end

-- START AND END -----------------------------------------------------------------------------------------------------

local function hold(at: Vector3)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if root then
		root.Anchored = true
		root.CFrame = CFrame.lookAlong(at, -Vector3.zAxis)
		root.AssemblyLinearVelocity = Vector3.zero
	end
end

local function finish()
	if not Intro.active then
		return
	end
	Intro.active = false
	skipContext.Enabled = false
	smashContext.Enabled = false
	smash.beckon(false)
	screen.Enabled = false
	GuiService.TouchControlsEnabled = true
	ArenaView.reveal()
	if stage then
		stage:Destroy()
		stage = nil
	end
	table.clear(moveParts)
	table.clear(moveFrames)
	workspace.CurrentCamera.FieldOfView = GameConfig.Camera.Fov
	Bus.fire("FilmEnd")
end

local function show(plan: Plan, mine: number)
	local folder = Instance.new("Folder")
	folder.Name = "Intro"
	folder.Parent = workspace
	stage = folder
	local spot = plan.spot
	local floor = V(spot.X, plan.origin.Y, spot.Z)
	local figure = Flight.double(player, folder, POSES)
	local guests = cast(plan, folder, mine)
	if token ~= mine then
		return
	end
	local list = beats(floor, guests)
	local nextBeat, cut, waited = 1, 0, 0
	screen.Enabled = true
	skipContext.Enabled = true
	GuiService.TouchControlsEnabled = false
	Bus.fire("Film", LENGTH)
	while clock < LENGTH do
		local dt = math.min(RunService.PreRender:Wait(), 0.05)
		if token ~= mine then
			return
		end
		if STUDIO then -- the attribute IntroSpeed on the player: 0.1 = ten times slower, 0 = stands still, to look at it
			dt *= player:GetAttribute("IntroSpeed") or 1
		end
		if clock >= TOP and asking(clock) then
			waited += dt
			if waited > PATIENCE then
				pressed = true
			end
		end
		dt *= pace(clock)
		clock += dt
		if asking(clock) then
			wantSkip = false -- a tap beside the button is meant for the button
		end
		if wantSkip and clock > SKIP_AFTER and clock < SKIP_TO then
			clock = SKIP_TO
			nextBeat = #list + 1 -- nothing of what was skipped is heard or seen
			caption.Visible, hint.Visible, title.Visible = false, false, false
		end
		local t = clock
		hint.Visible = t > SKIP_AFTER and t < HOME and not asking(t)
		stepButton(t)
		while nextBeat <= #list and list[nextBeat].at <= t do
			list[nextBeat].run()
			nextBeat += 1
		end
		hold(if t >= LENGTH then spot else spot + PARKED)
		if figure then
			poseHero(figure, spot, t)
		end
		local body = moveFrames[1] -- the first part of the hero, for the camera
		for _, g in guests do
			poseGuest(g, floor, t, dt)
		end
		workspace:BulkMoveTo(moveParts, moveFrames, Enum.BulkMoveMode.FireCFrameChanged)
		table.clear(moveParts)
		table.clear(moveFrames)

		local shot = if t < BREAK then 1 elseif t < CLOSE then 2 elseif t < HOME + 0.8 then 3 else 4
		if shot ~= cut then
			cut = shot
			if shot == 4 then
				ArenaView.reveal()
			else
				ArenaView.prepare(spot)
			end
		end
		local height = if t < HIT and body then math.max(body.Position.Y, spot.Y - 1) else spot.Y - 1 + span(t, HIT, HOME)
		local eye, target, fov = aim(t, spot, height)
		CameraRig.shot(eye, target, fov)
		if shot < 4 then
			ArenaView.unveil(eye.Position, target)
		end
		frameBars(t)
	end
end

function Intro.skip()
	wantSkip = true
end

function Intro.stop()
	token += 1
	finish()
end

-- shows it and waits for its end. A film that breaks must not keep anybody from the game
function Intro.play(plan: Plan)
	Intro.stop()
	local mine = token
	Intro.active = true
	clock, wantSkip, pressed = 0, false, false
	caption.Visible, title.Visible, hint.Visible = false, false, false
	frameBars(0)
	local ok, problem = pcall(show, plan, mine)
	if not ok then
		warn(`[Intro] {problem}`)
	end
	if token == mine then
		hold(plan.spot)
		finish()
	end
end

local function buildScreen()
	screen = UI.root("Intro", 91, Enum.ScreenInsets.None)
	UI.atLeast(screen, 800)
	screen.Enabled = false
	local tap = UI.new("TextButton", {
		Name = "Skip",
		Text = "",
		BackgroundTransparency = 1,
		Size = UDim2.new(1, 600, 1, 600),
		AutoButtonColor = false,
		Selectable = false,
		Parent = screen,
	})
	tap.Activated:Connect(Intro.skip)
	for i = 0, 1 do
		bars[i + 1] = UI.new("Frame", {
			Name = "Bar",
			AnchorPoint = Vector2.new(0.5, i),
			Position = UDim2.fromScale(0.5, i),
			BackgroundColor3 = Color3.new(),
			BorderSizePixel = 0,
			Parent = screen,
		})
	end
	caption = UI.label({
		TextSize = 44,
		Role = "title",
		Stroke = 5,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -14),
		Size = UDim2.fromOffset(700, 56),
		Visible = false,
		Parent = screen,
	})
	title = UI.new("Frame", {
		Name = "Title",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.27),
		Size = UDim2.fromOffset(1000, 210),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = screen,
	})
	UI.label({ Text = "THE FLOOR IS", TextSize = 60, Role = "title", Stroke = 7, Size = UDim2.new(1, 0, 0, 70), Parent = title })
	UI.label({
		Text = "MONSTERS!",
		TextSize = 140,
		Role = "title",
		Color = HOT,
		Stroke = 11,
		Position = UDim2.fromOffset(0, 62),
		Size = UDim2.new(1, 0, 0, 148),
		Parent = title,
	})
	hint = UI.label({
		TextSize = 22,
		Role = "title",
		Stroke = 4,
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 40, 1, -24),
		Size = UDim2.fromOffset(240, 30),
		TextXAlignment = Enum.TextXAlignment.Left,
		Visible = false,
		ZIndex = 5,
		Parent = screen,
	})
end

-- looks like the round button of the fight (client/Hud), a bit bigger, in the same corner
local function buildButton()
	local round = UI.new("UICorner", { CornerRadius = UDim.new(1, 0) })
	local button = UI.new("TextButton", {
		Name = "Smash",
		Text = "",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(1, -130, 1, -140),
		Size = UDim2.fromOffset(150, 150),
		BackgroundTransparency = 1,
		AutoButtonColor = false,
		Selectable = false,
		Visible = false,
		ZIndex = 8,
		Parent = screen,
	}, { round })
	local disc = UI.new("Frame", {
		Name = "Box",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = UI.Colors.Teal,
		ZIndex = 2,
		Parent = button,
	}, { round:Clone(), UI.stroke(5), UI.shadow(6, 5) })
	local label = UI.label({ Text = "DASH", TextSize = 46, Role = "title", Stroke = 4, Fit = false, ZIndex = 4, Parent = button })
	-- a fat arrow that hops above it
	local finger = UI.new("Frame", {
		Name = "Pointer",
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(80, 86),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 6,
		Parent = button,
	})
	for layer, grow in { 7, 0 } do -- the dark edge, then the arrow
		local color = if layer == 1 then UI.Colors.Line else UI.Colors.Yellow
		UI.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, 7 - grow),
			Size = UDim2.fromOffset(28 + grow * 2, 40 + grow * 2),
			BackgroundColor3 = color,
			BorderSizePixel = 0,
			ZIndex = layer,
			Parent = finger,
		})
		for i = 0, 8 do -- the head, in steps that get narrower
			UI.new("Frame", {
				AnchorPoint = Vector2.new(0.5, 0),
				Position = UDim2.new(0.5, 0, 0, 40 + i * 4 - (if layer == 1 then 5 else 0)),
				Size = UDim2.fromOffset(66 - i * 7 + grow * 2, 5 + (if layer == 1 then 10 else 0)),
				BackgroundColor3 = color,
				BorderSizePixel = 0,
				ZIndex = layer,
				Parent = finger,
			})
		end
	end
	Input.chip(button, "Smart", { Position = UDim2.new(0.5, 0, 1, 2) })
	button.Activated:Connect(Intro.smash)
	smash = { button = button, disc = disc, label = label, beckon = UI.beckon(disc), finger = finger }
end

function Intro.init()
	buildScreen()
	buildButton()
	skipContext = UI.new("InputContext", { Name = "Intro", Priority = 3500, Sink = true, Enabled = false })
	local action = UI.new("InputAction", { Name = "Skip", Type = Enum.InputActionType.Bool, Parent = skipContext })
	for _, key in { Enum.KeyCode.Space, Enum.KeyCode.Return, Enum.KeyCode.ButtonA } do
		UI.new("InputBinding", { Name = key.Name, KeyCode = key, Parent = action })
	end
	action.Pressed:Connect(Intro.skip)
	skipContext.Parent = ReplicatedStorage
	-- the keys of the real one, and those of a jump: whoever hammers any of them meant this
	smashContext = UI.new("InputContext", { Name = "IntroSmash", Priority = 3600, Sink = true, Enabled = false })
	local hit = UI.new("InputAction", { Name = "Smash", Type = Enum.InputActionType.Bool, Parent = smashContext })
	for _, key in { Enum.KeyCode.LeftShift, Enum.KeyCode.RightShift, Enum.KeyCode.ButtonX, Enum.KeyCode.Space, Enum.KeyCode.ButtonA } do
		UI.new("InputBinding", { Name = key.Name, KeyCode = key, Parent = hit })
	end
	hit.Pressed:Connect(Intro.smash)
	smashContext.Parent = ReplicatedStorage
	Input.onMode(function(mode)
		hint.Text = if mode == "Touch" then "TAP TO SKIP" elseif mode == "Gamepad" then `{Input.glyph("Confirm")} TO SKIP` else "SPACE TO SKIP"
	end)
end

return Intro
