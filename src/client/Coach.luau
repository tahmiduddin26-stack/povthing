--!strict
-- Teaches the game during the very first run: one short line at a time, each gone as soon as it was done.
-- The skill buttons get theirs in the first run that has them.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Bus = require(script.Parent.Bus)
local Input = require(script.Parent.Input)
local Hud = require(script.Parent.Hud)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local Vfx = require(script.Parent.Vfx)
local ArenaView = require(script.Parent.Game.ArenaView)

local Coach = {}
local LAST = 6 -- tutorial steps, saved in profile.tutorial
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
local token = 0
local flying = false -- on the trip to the planet, nothing to teach yet

-- cards on screen, CONTINUE and HUB in the same place, lying on the floor, or on the way to the next sector: no hint, and its time stands still
local function busy(): boolean
	local run = State.run
	return run == nil or run.paused or run.down or run.gate ~= nil
end

-- one line in the middle, or two when the buttons on the right leave no room for it (phones)
local function fit()
	local wide = UI.textWidth(line.Text, 32) * 1.06 + 76
	local middle = gui.AbsolutePosition.X + gui.AbsoluteSize.X / 2
	local room = 2 * ((Hud.buttonsLeft() - middle) / UI.scale() - 14)
	local size = if wide <= room then Vector2.new(wide, LINE) else Vector2.new(math.max(math.min(room, wide * 0.5 + 60), 240), TWO_LINES)
	local at = UDim2.fromOffset(math.floor(size.X), size.Y)
	if card.Size ~= at then
		card.Size = at
		if card.Visible then
			UI.toastLane(size.Y + TOASTS_OVER)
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
		UI.toastLane(card.Size.Y.Offset + TOASTS_OVER)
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

local function nearestPlatform(): Vector3?
	local at, layout = feet(), ArenaView.layout
	if not at or not layout then
		return nil
	end
	local best, bestD = nil, math.huge
	for _, p in layout.platforms do
		local d = (p.x - at.X) ^ 2 + (p.z - at.Z) ^ 2
		if (p.kind == "Pillar" or p.kind == "Crumble") and p.top < 11 and d < bestD then
			best, bestD = ArenaView.origin + Vector3.new(p.x, p.top + 0.3, p.z), d
		end
	end
	return best
end

-- waits until `test` says yes. False when the run ended (stop() below) or the time is up.
local function until_(mine: number, seconds: number, test: () -> boolean, each: (() -> ())?): boolean
	local left = seconds
	local pulse = 0
	while token == mine do
		if busy() then
			card.Visible = false
		else
			if not card.Visible then
				card.Visible = true
				UI.toastLane(card.Size.Y.Offset + TOASTS_OVER)
			end
			fit()
			if test() then
				return true
			end
			if left <= 0 then
				return false
			end
			if each and os.clock() > pulse then
				pulse = os.clock() + 0.7
				each()
			end
		end
		local passed = task.wait(0.1)
		left -= if busy() then 0 else passed
	end
	return false
end

local function teach(mine: number)
	while flying and token == mine do
		task.wait(0.1)
	end
	local start = feet() or Vector3.zero
	say(byMode("MOVE WITH W A S D", "MOVE WITH THE LEFT STICK", "DRAG TO MOVE"))
	until_(mine, 12, function()
		local at = feet()
		return at ~= nil and ((at - start) * Vector3.new(1, 0, 1)).Magnitude > 14
	end)
	if token ~= mine then
		return
	end
	done()

	say("YOU SHOOT BY YOURSELF. GRAB THE XP!")
	until_(mine, 7, function()
		local run = State.run
		return run ~= nil and run.playerLevel > 1
	end)
	if token ~= mine then
		return
	end
	done()

	say(byMode("JUMP ON A PLATFORM: SPACE", "JUMP ON A PLATFORM: A", "JUMP ON A PLATFORM"))
	until_(mine, 25, function()
		local at = feet()
		return at ~= nil and at.Y > 5 and player.Character ~= nil and (player.Character :: any).Humanoid.FloorMaterial ~= Enum.Material.Air
	end, function()
		local spot = nearestPlatform()
		if spot then
			Vfx.ring(spot, 7, UI.Colors.Yellow, 0.7)
		end
	end)
	if token ~= mine then
		return
	end
	done()

	say("PLATFORMS SINK. KEEP HOPPING!")
	until_(mine, 5, function()
		return false
	end)
	if token ~= mine then
		return
	end
	done()

	local slammed = false
	local stop = Bus.on("Slam", function()
		slammed = true
	end)
	local key = Input.glyph("Smart")
	say(if key == "" then "JUMP, THEN TAP SLAM" else `JUMP, THEN PRESS {key} TO SLAM`)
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
	until_(mine, 30, function()
		local run = State.run
		if wanted and run and run.airborne then
			wanted = false
			Bus.fire("Smart")
		end
		return slammed
	end)
	stop()
	tap.Visible, onTap = false, nil
	Bus.fire("TeachSlam", false)
	if token ~= mine then
		return
	end
	done()
	if token == mine then
		Remotes.func("HubAction"):InvokeServer("SetTutorial", { step = LAST })
	end
end

-- one hint for every skill button that is new
local function teachSkills(mine: number)
	while flying and token == mine do
		task.wait(0.1)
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
	Bus.on("RunStart", function()
		local profile = State.profile
		if profile and (profile.tutorial or 0) < LAST then
			token += 1
			task.spawn(teach, token)
		elseif profile and profile.tutorial < SKILLS[#SKILLS].step then
			token += 1
			task.spawn(teachSkills, token)
		end
	end)
	local function stop()
		token += 1
		card.Visible = false
	end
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
