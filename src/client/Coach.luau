--!strict
-- Teaches the game: one short line at a time, each gone as soon as it was done. The very first run begins with a training
-- (server/School): move, shoot and jump without waves, in which nothing hurts. Crystals, hopping, slam and ult come as hints in
-- the fight that follows. SETTINGS plays all seven as a training again.
-- The skill buttons get theirs in the first run that has them.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Bus = require(script.Parent.Bus)
local Input = require(script.Parent.Input)
local Hud = require(script.Parent.Hud)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local Waymark = require(script.Parent.Waymark)
local ArenaView = require(script.Parent.Game.ArenaView)
local MonsterView = require(script.Parent.Game.MonsterView)
local Pickups = require(script.Parent.Game.Pickups)

local Coach = {}
local LAST = GameConfig.School.Done -- saved in profile.tutorial
local WALK = 24 -- studs to the first mark
local ULT_SHOW = 2.4 -- seconds to enjoy the ultimate
local FLAT = Vector3.new(1, 0, 1)
local LOW = 2.5 -- a platform down there counts as this much further away, squared
-- hints that come later, in this order
local SKILLS = {
	{ step = 7, name = "hook", action = "Hook", done = "HookThrown", touch = "TAP HOOK TO SWING UP", key = "%s = HOOK. SWING TO A TOWER" },
	{ step = 8, name = "gadget", action = "Gadget", done = "GadgetThrown", touch = "TAP THE NEW BUTTON TO THROW", key = "%s = THROW YOUR GADGET" },
	{ step = 9, name = "swing", action = "Hook", done = "SwingStarted", touch = "HOLD THE BUTTON WHEN IT PULSES", key = "SWING PULSES? HOLD %s" },
}
local LINE, TWO_LINES = 60, 92 -- height of the card
local TOASTS_OVER, TOASTS_ALONE = 44, 24 -- above the card, and without it: toasts share the lower edge with the hint
local player = Players.LocalPlayer

local gui: ScreenGui
local card: Frame
local line: TextLabel
local tap: TextButton -- lies over the card while a tap on it does something
local onTap: (() -> ())? = nil
local leading = false -- a lesson of the training is on
local head: Frame -- how far the training is, and SKIP
local progress: UI.Bar
local token = 0
local flying = false -- on the trip to the planet, nothing to teach yet

-- cards on screen, CONTINUE and HUB in the same place, lying on the floor, or on the way to the next sector: no hint, and its time stands still
local function busy(): boolean
	local run = State.run
	return run == nil or run.paused or run.down or run.gate ~= nil
end

-- upright: over the round buttons, and the progress under the row of health and coins
local TOP, TOP_UPRIGHT = 30, 50
local HINT, HINT_UPRIGHT = 28, 330

-- one line in the middle, or two when the buttons on the right leave no room for it (phones)
local function fit()
	local wide = UI.textWidth(line.Text, 32) * 1.06 + 76
	local middle = gui.AbsolutePosition.X + gui.AbsoluteSize.X / 2
	local upright = UI.isUpright()
	card.Position = UDim2.new(0.5, 0, 1, -(if upright then HINT_UPRIGHT else HINT))
	head.Position = UDim2.new(0.5, 0, 0, if upright then TOP_UPRIGHT else TOP)
	local room = if upright then 600 else 2 * ((Hud.buttonsLeft() - middle) / UI.scale() - 14)
	local size = if wide <= room then Vector2.new(wide, LINE) else Vector2.new(math.max(math.min(room, wide * 0.5 + 60), 240), TWO_LINES)
	local at = UDim2.fromOffset(math.floor(size.X), size.Y)
	if card.Size ~= at then
		card.Size = at
		if card.Visible then
			UI.toastLane(size.Y + TOASTS_OVER + (if upright then HINT_UPRIGHT - HINT else 0))
		end
	end
end

local function say(text: string)
	if busy() then
		line.Text = text
		fit()
		return -- until_ shows it as soon as there is room
	end
	if line.Text ~= text or not card.Visible then
		line.Text = text
		fit()
		card.Visible = true
		UI.toastLane(card.Size.Y.Offset + TOASTS_OVER + (if UI.isUpright() then HINT_UPRIGHT - HINT else 0))
		UI.popIn(card)
		UI.sound("Hover")
	end
end

local function done()
	UI.sound("Tick")
	if card.Visible then
		UI.popOut(card)
	end
	task.wait(0.35)
	if not busy() then
		UI.toastLane(TOASTS_ALONE)
	end
end

local function byMode(keyboard: string, gamepad: string, touch: string): string
	local mode = Input.mode()
	return if mode == "Touch" then touch elseif mode == "Gamepad" then gamepad else keyboard
end

local function feet(): Vector3?
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	return if root then root.Position - ArenaView.origin - Vector3.new(0, 3, 0) else nil
end

type Spot = { x: number, z: number, half: number, halfZ: number, top: number, id: number, kind: string }

-- the closest low platform, except the one called `but`. Nil when there is none within `most` studs
local function nearestPlatform(but: number?, most: number?): (Spot?, Vector3?)
	local at, layout = feet(), ArenaView.layout
	if not at or not layout then
		return nil, nil
	end
	local best: Spot?, bestD = nil, math.huge
	local reach = (most or math.huge) ^ 2
	for _, p in layout.platforms :: { any } do
		local d = (p.x - at.X) ^ 2 + (p.z - at.Z) ^ 2
		-- one further down the picture lies behind the card with the words
		local cost = if p.z > at.Z + p.halfZ then d * LOW else d
		local fits = p.kind == "Pillar" or p.kind == "Crumble" or (p.kind == "Rock" and p.halfZ > 8 and p.half > 8)
		if fits and p.top < 11 and d < reach and cost < bestD and p.id ~= but then
			best, bestD = p, cost
		end
	end
	return best, if best then ArenaView.origin + Vector3.new(best.x, best.top, best.z) else nil
end

-- stands with both feet on something
local function standing(): Vector3?
	local at = feet()
	local h = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
	return if at and h and h.FloorMaterial ~= Enum.Material.Air then at else nil
end

-- open floor a few steps away, towards the middle of the arena if that is free
local function walkTo(): Vector3
	local at, layout = feet() or Vector3.zero, ArenaView.layout
	for _, degrees in { -25, 25, 0, -60, 60, -90, 90, 130, -130, 180 } do
		local angle = math.rad(degrees)
		local x, z = at.X + math.sin(angle) * WALK, at.Z - math.cos(angle) * WALK
		local clear = math.abs(x) < 110 and math.abs(z) < 110
		if layout then
			for _, list in { layout.platforms, layout.scenery } :: { { any } } do
				for _, p in list do
					clear = clear and (math.abs(p.x - x) > p.half + 6 or math.abs(p.z - z) > p.halfZ + 6)
				end
			end
		end
		if clear then
			return ArenaView.origin + Vector3.new(x, 0, z)
		end
	end
	return ArenaView.origin + Vector3.new(at.X, 0, at.Z - WALK)
end

-- waits until `test` says yes. False when the run ended (stop() below) or the time is up.
local function until_(mine: number, seconds: number, test: () -> boolean): boolean
	local left = seconds
	while token == mine do
		head.Visible = leading and not busy()
		if busy() then
			card.Visible = false
		else
			if not card.Visible then
				card.Visible = true
				UI.toastLane(card.Size.Y.Offset + TOASTS_OVER + (if UI.isUpright() then HINT_UPRIGHT - HINT else 0))
			end
			fit()
			if test() then
				return true
			end
			if left <= 0 then
				return false
			end
		end
		local passed = task.wait(0.1)
		left -= if busy() then 0 else passed
	end
	return false
end

-- THE LESSONS. Each one says something and waits until it was done, or until its time is up. In the training
-- (run.school) the server sends the monsters for it, in any other run the player learns in the middle of the fight.

local function tellServer(name: string)
	Remotes.event("RunAction"):FireServer("Lesson", name)
end

local function hears(message: string): (() -> boolean, () -> ())
	local heard = false
	local stop = Bus.on(message, function()
		heard = true
	end)
	return function()
		return heard
	end, stop
end

local function learnMove(mine: number, school: boolean)
	local start, goal = feet() or Vector3.zero, walkTo()
	say(byMode("MOVE WITH W A S D", "MOVE WITH THE LEFT STICK", "DRAG LEFT TO MOVE"))
	Waymark.set(if school then goal else nil, 5)
	until_(mine, if school then 40 else 12, function()
		local at = feet()
		if not at then
			return false
		elseif not school then
			return ((at - start) * FLAT).Magnitude > 14
		end
		return ((at + ArenaView.origin - goal) * FLAT).Magnitude < 5.5
	end)
end

local function learnShoot(mine: number, school: boolean)
	if not school then
		return
	end
	tellServer("Shoot")
	say("MONSTERS! YOU SHOOT BY YOURSELF")
	local came = false
	local from = os.clock()
	until_(mine, 25, function()
		came = came or #MonsterView.list > 0
		return came and #MonsterView.list == 0 and os.clock() - from > 2.5
	end)
end

local function learnXp(mine: number)
	local function grown(): boolean
		local run = State.run
		return run ~= nil and run.playerLevel > 1
	end
	if not grown() then
		say("GRAB THE CRYSTALS TO LEVEL UP!")
		until_(mine, 30, function()
			Waymark.set(Pickups.nearest(), 3)
			return grown()
		end)
	end
end

local function learnJump(mine: number)
	local _, top = nearestPlatform()
	say(if ArenaView.flow then "RUN INTO THE ROCK TO CLIMB IT" else byMode("JUMP ON THE PLATFORM: SPACE", "JUMP ON THE PLATFORM: A", "JUMP ON THE PLATFORM"))
	Waymark.set(top, 4)
	until_(mine, 40, function()
		local at = standing()
		return at ~= nil and at.Y > 5
	end)
end

-- the swing that hangs closest
local function nearestSwing(): Vector3?
	local at, layout = feet(), ArenaView.layout
	local best, bestD = nil, math.huge
	if at and layout then
		for _, a in layout.anchors do
			local d = (a.x - at.X) ^ 2 + (a.z - at.Z) ^ 2
			if d < bestD then
				best, bestD = ArenaView.origin + Vector3.new(a.x, a.y, a.z), d
			end
		end
	end
	return best
end

-- planets with stick and JUMP only
local function learnSwing(mine: number)
	local swung, stop = hears("SwingStarted")
	say("RUN UNDER A SWING TO GRAB IT")
	until_(mine, 25, function()
		Waymark.set(nearestSwing(), 2)
		return swung()
	end)
	stop()
end

local function learnHop(mine: number)
	if ArenaView.flow then
		learnSwing(mine)
		return
	end
	local under = nearestPlatform(nil, 14)
	local _, top = nearestPlatform(if under then under.id else nil, 60)
	say("PLATFORMS SINK! HOP TO THE NEXT ONE")
	Waymark.set(top, 4)
	until_(mine, 14, function()
		local at = standing()
		if not at or at.Y < 5 then
			return false
		end
		local now = nearestPlatform(nil, 14)
		return now ~= nil and (under == nil or now.id ~= under.id)
	end)
end

local function learnSlam(mine: number, school: boolean)
	if school then
		tellServer("Slam")
	end
	local slammed, stop = hears("Slam")
	local dashed, stopDash = hears("Dash")
	local flow = ArenaView.flow
	local key = Input.glyph("Smart")
	say(if flow then "JUMP TWICE TO DASH" elseif key == "" then "JUMP, THEN TAP SLAM" else `JUMP, THEN PRESS {key} TO SLAM`)
	-- many tap the hint itself: the first tap jumps, the next one slams
	local wanted = false
	onTap = function()
		local h = player.Character and player.Character:FindFirstChildOfClass("Humanoid")
		if h and h.FloorMaterial ~= Enum.Material.Air then
			wanted = false
			h:ChangeState(Enum.HumanoidStateType.Jumping) -- Roblox's touch controls write h.Jump every frame
		else
			wanted = true
		end
	end
	tap.Visible = true
	Bus.fire("TeachSlam", true)
	until_(mine, 40, function()
		local run = State.run
		if wanted and run and run.airborne then
			wanted = false
			Bus.fire("Smart")
		end
		return slammed() or (flow and dashed())
	end)
	stop()
	stopDash()
	tap.Visible, onTap = false, nil
	Bus.fire("TeachSlam", false)
end

local function learnUlt(mine: number, school: boolean)
	if not school then
		return
	end
	tellServer("Ult")
	local used, stop = hears("Ult")
	local key = Input.glyph("Ult")
	say(if ArenaView.flow then "SURROUNDED! YOUR ULT FIRES BY ITSELF" elseif key == "" then "SURROUNDED! TAP ULT!" else `SURROUNDED! PRESS {key} FOR YOUR ULT!`)
	onTap = function()
		Bus.fire("UltPressed")
	end
	tap.Visible = true
	Bus.fire("TeachUlt", true)
	until_(mine, 30, used)
	stop()
	tap.Visible, onTap = false, nil
	Bus.fire("TeachUlt", false)
	if used() and token == mine then
		card.Visible = false
		task.wait(ULT_SHOW)
	end
end

local LESSONS: { (number, boolean) -> () } = { learnMove, learnShoot, learnXp, learnJump, learnHop, learnSlam, learnUlt }
-- the very first training: only what is needed to start fighting. GameConfig.School.Steps names them for the statistics
local BASICS: { (number, boolean) -> () } = { learnMove, learnShoot, learnJump }

local function showProgress(n: number?, of: number?)
	leading = n ~= nil
	head.Visible = leading
	Input.setContext("School", leading)
	if n and of then
		progress.set((n - 1) / of, 0.25)
		progress.label.Text = `TUTORIAL {n}/{of}`
	end
end

-- everything a lesson may have left on the screen
local function tidy()
	card.Visible, tap.Visible, onTap = false, false, nil
	Waymark.set(nil)
	Bus.fire("TeachSlam", false)
	Bus.fire("TeachUlt", false)
	showProgress(nil)
end

-- the training ends: the first one goes on as a fight, watched once more it leads back to the hub
local function graduate(run: State.Run)
	token += 1
	tidy()
	if run.school == "again" then
		Bus.fire("ResultsClosed")
	elseif run.school then
		tellServer("Over")
	end
end

local function teach(mine: number)
	while flying and token == mine do
		task.wait(0.1)
	end
	local run = State.run
	if not run or token ~= mine then
		return
	end
	local school = run.school ~= nil
	local lessons = if run.school == "first" then BASICS else LESSONS
	for i, lesson in lessons do
		if school then
			showProgress(i, #lessons)
			Remotes.event("RunAction"):FireServer("Taught", i + 1) -- 1 was the film
		end
		lesson(mine, school)
		if token ~= mine then
			return
		end
		Waymark.set(nil)
		done()
		if token ~= mine then
			return
		end
	end
	if school then
		Remotes.event("RunAction"):FireServer("Taught", #lessons + 2)
		graduate(run)
	else
		Remotes.func("HubAction"):InvokeServer("SetTutorial", { step = LAST })
	end
end

-- waits without a hint on screen. True when `test` said yes, or without a test when the time has passed
local function quietly(mine: number, seconds: number, test: (() -> boolean)?): boolean
	local left = seconds
	while token == mine and left > 0 do
		local passed = task.wait(0.1)
		if not busy() then
			if test and test() then
				return true
			end
			left -= passed
		end
	end
	return test == nil and token == mine
end

-- what the short first training leaves out, one at a time in the fight right after it
local function teachLater(mine: number)
	local ultReady, stopReady = hears("UltReady")
	local ultUsed, stopUsed = hears("Ult")
	local function finish()
		Waymark.set(nil)
		done()
	end

	local run = State.run
	if quietly(mine, 4) and run and run.playerLevel <= 1 then
		learnXp(mine)
		if token == mine then
			finish()
		end
	end
	local function onPlatform(): boolean
		local at = standing()
		return at ~= nil and at.Y > 5
	end
	if quietly(mine, 6) and quietly(mine, 60, onPlatform) then
		learnHop(mine)
		if token == mine then
			finish()
		end
	end
	if quietly(mine, 8) then
		learnSlam(mine, false)
		if token == mine then
			finish()
		end
	end
	local function charged(): boolean
		local now = State.run
		return ultReady() or (now ~= nil and now.ult >= 1)
	end
	if ArenaView.flow then
		if quietly(mine, 240, ultUsed) then
			say("YOUR ULT FIRES BY ITSELF WHEN IT IS FULL")
			until_(mine, 4, function()
				return false
			end)
			if token == mine then
				finish()
			end
		end
	elseif quietly(mine, 240, charged) and not ultUsed() then
		local key = Input.glyph("Ult")
		say(if key == "" then "TAP ULT!" else `PRESS {key} FOR YOUR ULT!`)
		onTap = function()
			Bus.fire("UltPressed")
		end
		tap.Visible = true
		Bus.fire("TeachUlt", true)
		until_(mine, 20, ultUsed)
		if token == mine then
			tap.Visible, onTap = false, nil
			Bus.fire("TeachUlt", false)
			finish()
		end
	end
	stopReady()
	stopUsed()
end

-- one hint for every skill button that is new
local function teachSkills(mine: number)
	while flying and token == mine do
		task.wait(0.1)
	end
	if ArenaView.flow then
		return -- no buttons here to talk about. They get their hints on the first planet that has them
	end
	for _, hint in SKILLS do
		while busy() and token == mine do
			task.wait(0.1)
		end
		if token ~= mine then
			return
		end
		local run, profile = State.run, State.profile
		if not run or not profile or profile.tutorial >= hint.step or not ((run.skills :: any)[hint.name] or hint.name == "swing") then
			continue
		end
		task.wait(5)
		if token ~= mine then
			return
		end
		local used = false
		local stop = Bus.on(hint.done, function()
			used = true
		end)
		local key = Input.glyph(hint.action)
		say(if key == "" then hint.touch else string.format(hint.key, key))
		until_(mine, 15, function()
			return used
		end)
		stop()
		if token ~= mine then
			return
		end
		done()
		if not used and (not State.run or (State.run :: State.Run).down) then
			return -- no time to read it: again in the next run
		end
		Remotes.func("HubAction"):InvokeServer("SetTutorial", { step = hint.step })
	end
end

function Coach.init()
	gui = UI.root("Coach", 12)
	card = UI.panel({
		Name = "Hint",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -28),
		Size = UDim2.fromOffset(500, 60),
		Cut = 16,
		Shadow = 5,
		Visible = false,
		Parent = gui,
	})
	line = UI.label({ Text = "", TextSize = 32, Wrap = true, Position = UDim2.fromOffset(16, 4), Size = UDim2.new(1, -32, 1, -8), Parent = card })
	tap = UI.new("TextButton", {
		Name = "Tap",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		Selectable = false,
		Text = "",
		ZIndex = 5,
		Visible = false,
		Parent = card,
	})
	tap.Activated:Connect(function()
		if onTap then
			onTap()
		end
	end)
	head = UI.new("Frame", {
		Name = "Head",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 30),
		Size = UDim2.fromOffset(406, 48),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = gui,
	})
	progress =
		UI.bar({ Size = UDim2.fromOffset(290, 44), Position = UDim2.fromOffset(0, 2), Color = UI.Colors.Yellow, Value = 0, TextSize = 26, Parent = head })
	local function skip()
		local run = State.run
		if run and run.school and not busy() then
			graduate(run)
		end
	end
	local button = UI.button({
		Text = "SKIP",
		Variant = "plain",
		TextSize = 24,
		Position = UDim2.fromOffset(306, 0),
		Size = UDim2.fromOffset(100, 48),
		OnClick = skip,
		Parent = head,
	})
	Input.chip(button, "Skip", { Position = UDim2.new(1, -4, 1, -2) })
	Input.on("Skip", skip)
	Bus.on("RunStart", function(run: State.Run)
		local profile = State.profile
		if run.school or (profile and (profile.tutorial or 0) < LAST) then
			token += 1
			task.spawn(teach, token)
		elseif profile and profile.tutorial < SKILLS[#SKILLS].step then
			token += 1
			task.spawn(teachSkills, token)
		end
	end)
	local function stop()
		token += 1
		tidy()
	end
	Bus.on("SchoolOver", function() -- also when the server had waited long enough
		stop()
		task.spawn(teachLater, token)
	end)
	Bus.on("Flight", function()
		flying = true
	end)
	Bus.on("FlightEnd", function()
		flying = false
	end)
	Bus.on("RunEnd", stop)
	Bus.on("RunClosed", stop)
	Bus.on("LeavePressed", stop)
end

return Coach
