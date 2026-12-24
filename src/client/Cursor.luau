--!strict
-- The controller cursor: Roblox's own, on while something wants it and gone again when nothing does, so the sticks go back to the game.
-- The left stick moves it, A clicks, the right stick scrolls the list on screen. Mouse, keyboard and touch never see it.
--
-- Cursor.show(who, target, dropped)   `who` wants the cursor, it starts on `target`. Asking again leaves the cursor where the player put it.
--                                dropped() runs when Roblox put it away by itself
-- Cursor.hide(who)
-- Cursor.hold(who, on)           a show that runs on top (client/Reveal, client/PackShow) puts it away for a while
-- Cursor.on() -> boolean         does somebody want it right now?

local GamepadService = game:GetService("GamepadService")
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local StarterPlayer = game:GetService("StarterPlayer")
local UserInputService = game:GetService("UserInputService")

local Input = require(script.Parent.Input)

local Cursor = {}
Cursor.offAt = 0 -- os.clock() when it last went away: that press must not do a second thing

local DEAD = 0.2 -- of the stick
local NO_CURSOR = 0.3 -- seconds. No cursor by then: the D-pad walks from button to button instead
local SCROLL = 1500 -- pixels a second with the stick all the way

local wants: { [string]: GuiObject | boolean } = {}
local drops: { [string]: () -> () } = {}
local holds: { [string]: boolean } = {}
local stick = Vector2.zero

function Cursor.on(): boolean
	return next(wants) ~= nil and next(holds) == nil and Input.mode() == "Gamepad"
end

-- the hero and the camera let go of the sticks meanwhile: these two are Roblox's own controls
local frozen: { InputContext } = {}
local function freeze(on: boolean)
	if on and #frozen == 0 then
		local module = StarterPlayer:FindFirstChild("PlayerModule")
		local contexts = module and module:FindFirstChild("InputContexts")
		for _, name in { "CharacterContext", "CameraContext" } do
			local context = contexts and contexts:FindFirstChild(name)
			if context and context:IsA("InputContext") and context.Enabled then
				context.Enabled = false
				table.insert(frozen, context)
			end
		end
	elseif not on then
		for _, context in frozen do
			context.Enabled = true
		end
		table.clear(frozen)
	end
end

local function targetOf(): GuiObject?
	for _, wanted in wants do
		if typeof(wanted) == "Instance" and wanted:IsDescendantOf(Players.LocalPlayer) then
			return wanted
		end
	end
	return nil
end

local function selectTarget()
	if Cursor.on() and not GamepadService.GamepadCursorEnabled then
		GuiService.SelectedObject = targetOf()
	end
end

local wasOn = false
local function apply()
	local on = Cursor.on()
	freeze(on)
	if on == wasOn then
		return
	end
	wasOn = on
	GuiService.SelectedObject = nil
	if on then
		GamepadService:EnableGamepadCursor(targetOf())
		task.delay(NO_CURSOR, selectTarget)
	else
		Cursor.offAt = os.clock()
		GamepadService:DisableGamepadCursor()
	end
end

-- Roblox puts its cursor away by itself on B and View: whatever it was for goes too, or the pad would steer nothing
local function onChanged()
	if GamepadService.GamepadCursorEnabled then
		GuiService.SelectedObject = nil
		return
	end
	task.defer(function()
		if Cursor.on() and not GamepadService.GamepadCursorEnabled then
			for who, dropped in table.clone(drops) do
				Cursor.hide(who)
				dropped()
			end
		end
	end)
end

function Cursor.show(who: string, target: GuiObject?, dropped: () -> ())
	wants[who], drops[who] = target or true, dropped
	if wasOn then
		selectTarget() -- the page changed, its old button is gone
	end
	apply()
end

function Cursor.hide(who: string)
	wants[who], drops[who] = nil, nil
	apply()
end

function Cursor.hold(who: string, on: boolean)
	holds[who] = if on then true else nil
	apply()
end

-- the biggest list on screen that has something to scroll
local function listOnScreen(): ScrollingFrame?
	local best: ScrollingFrame?, most = nil, 0
	for _, gui in Players.LocalPlayer.PlayerGui:GetChildren() do
		if gui:IsA("ScreenGui") and gui.Enabled then
			for _, list in gui:QueryDescendants("ScrollingFrame") do
				local frame = list :: ScrollingFrame
				local window, canvas = frame.AbsoluteWindowSize, frame.AbsoluteCanvasSize
				local size = window.X * window.Y
				if frame.Visible and frame.ScrollingEnabled and size > most and (canvas.X > window.X + 1 or canvas.Y > window.Y + 1) then
					best, most = frame, size
				end
			end
		end
	end
	return best
end

local scrolling: ScrollingFrame? = nil
local function step(dt: number)
	if stick.Magnitude < DEAD or not Cursor.on() then
		scrolling = nil
		return
	end
	local list = scrolling or listOnScreen()
	scrolling = list
	if list then
		local push = stick.Unit * ((stick.Magnitude - DEAD) / (1 - DEAD)) ^ 2 * SCROLL * dt
		local most = list.AbsoluteCanvasSize - list.AbsoluteWindowSize
		local sideways = most.X > most.Y
		-- a map that only goes sideways also listens to up and down
		local x = if sideways then (if math.abs(push.X) > math.abs(push.Y) then push.X else -push.Y) else 0
		local at = list.CanvasPosition + Vector2.new(x, if sideways then 0 else -push.Y)
		list.CanvasPosition = Vector2.new(math.clamp(at.X, 0, math.max(most.X, 0)), math.clamp(at.Y, 0, math.max(most.Y, 0)))
	end
end

function Cursor.init()
	GuiService.AutoSelectGuiEnabled = false -- the View button and the touchpad are the game's
	local function feel(input: InputObject)
		if input.KeyCode == Enum.KeyCode.Thumbstick2 then
			stick = if input.UserInputState == Enum.UserInputState.End then Vector2.zero else Vector2.new(input.Position.X, input.Position.Y)
		end
	end
	UserInputService.InputChanged:Connect(feel)
	UserInputService.InputEnded:Connect(feel)
	RunService.RenderStepped:Connect(step)
	GamepadService:GetPropertyChangedSignal("GamepadCursorEnabled"):Connect(onChanged)
	Input.onMode(apply)
end

return Cursor
