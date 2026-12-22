--!strict
-- Every key, pad button and touch button of the game (JumpRequest stays Roblox's own), and the little key hints on the UI.
--
-- Input.init()                               call once, after UI.init()
-- Input.on(action, fn) -> disconnect         actions: Smart, Ult, Hook, Gadget / Card1..Card4, Left, Right, Confirm, Reroll / Continue / Close / Next, Wear / Enter
-- Input.setContext(name, on)                 contexts: Play, Cards, Results, Menu, Show, Title. Whoever opens a screen turns its context on and off
-- Input.bindButton(action, guiButton)        pressing that button counts as the action, at the moment of the touch
-- Input.mode() -> "Keyboard"|"Gamepad"|"Touch"     Input.onMode(fn(mode)) runs now and on every change
-- Input.glyph(action) -> string              "E", "X", "SQUARE"..., "" on touch
-- Input.chip(parent, action, props?) -> Frame      a key cap that shows the glyph, hidden on touch

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Bus = require(script.Parent.Bus)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)

local Input = {}

export type Mode = "Keyboard" | "Gamepad" | "Touch"
type ActionSpec = { keys: { Enum.KeyCode }, pad: { Enum.KeyCode } }

local K = Enum.KeyCode
local CONTEXTS: { [string]: { priority: number, sink: boolean, actions: { [string]: ActionSpec } } } = {
	Play = {
		priority = 2000,
		sink = false,
		actions = {
			Smart = { keys = { K.LeftShift, K.RightShift }, pad = { K.ButtonX } },
			Ult = { keys = { K.Q }, pad = { K.ButtonY } },
			Hook = { keys = { K.F }, pad = { K.ButtonR1 } },
			Gadget = { keys = { K.R }, pad = { K.ButtonL1 } },
		},
	},
	Menu = {
		priority = 2500,
		sink = false,
		actions = { Close = { keys = {}, pad = { K.ButtonB } } },
	},
	Cards = {
		priority = 3000,
		sink = true,
		actions = {
			Card1 = { keys = { K.One, K.KeypadOne }, pad = {} },
			Card2 = { keys = { K.Two, K.KeypadTwo }, pad = {} },
			Card3 = { keys = { K.Three, K.KeypadThree }, pad = {} },
			Card4 = { keys = { K.Four, K.KeypadFour }, pad = {} },
			Left = { keys = { K.Left }, pad = { K.DPadLeft } },
			Right = { keys = { K.Right }, pad = { K.DPadRight } },
			Confirm = { keys = { K.Return }, pad = { K.ButtonA } },
			Reroll = { keys = { K.R }, pad = { K.ButtonY } },
		},
	},
	Results = {
		priority = 3000,
		sink = true,
		actions = { Continue = { keys = { K.E, K.Return }, pad = { K.ButtonA } } },
	},
	-- the loading picture (client/Title). Nothing behind it hears the pad
	Title = {
		priority = 3600,
		sink = true,
		actions = {
			Enter = { keys = { K.Return, K.Space }, pad = { K.ButtonA } },
			Hush = { keys = {}, pad = { K.ButtonB, K.ButtonX, K.ButtonY, K.ButtonL1, K.ButtonR1 } },
		},
	},
	-- a big show (client/PackShow). Nothing swallows the pad buttons of the screens it hides
	Show = {
		priority = 3500,
		sink = true,
		actions = {
			Next = { keys = { K.E, K.Return }, pad = { K.ButtonA } },
			Wear = { keys = { K.F }, pad = { K.ButtonX } },
			Nothing = { keys = {}, pad = { K.ButtonB, K.ButtonY, K.ButtonL1, K.ButtonR1, K.DPadLeft, K.DPadRight } },
		},
	},
}

local KEY_NAMES: { [Enum.KeyCode]: string } =
	{ [K.One] = "1", [K.Two] = "2", [K.Three] = "3", [K.Four] = "4", [K.Left] = "<", [K.Right] = ">", [K.Return] = "ENTER", [K.LeftShift] = "SHIFT" }
local PAD_NAMES: { [Enum.KeyCode]: { xbox: string, playstation: string } } = {
	[K.ButtonA] = { xbox = "A", playstation = "CROSS" },
	[K.ButtonB] = { xbox = "B", playstation = "CIRCLE" },
	[K.ButtonX] = { xbox = "X", playstation = "SQUARE" },
	[K.ButtonY] = { xbox = "Y", playstation = "TRIANGLE" },
	[K.ButtonL1] = { xbox = "LB", playstation = "L1" },
	[K.ButtonR1] = { xbox = "RB", playstation = "R1" },
	[K.DPadLeft] = { xbox = "D-PAD", playstation = "D-PAD" },
	[K.DPadRight] = { xbox = "D-PAD", playstation = "D-PAD" },
}

local contexts: { [string]: InputContext } = {}
local actions: { [string]: InputAction } = {}
local specs: { [string]: ActionSpec } = {}
local modeListeners: { (Mode) -> () } = {}

local function build()
	local folder = UI.new("Folder", { Name = "Inputs" })
	for name, context in CONTEXTS do
		local c = UI.new("InputContext", { Name = name, Priority = context.priority, Sink = context.sink, Enabled = false, Parent = folder })
		contexts[name] = c
		for actionName, spec in context.actions do
			local action = UI.new("InputAction", { Name = actionName, Type = Enum.InputActionType.Bool, Parent = c })
			actions[actionName] = action
			specs[actionName] = spec
			for _, list in { spec.keys, spec.pad } do
				for _, key in list do
					UI.new("InputBinding", { Name = key.Name, KeyCode = key, Parent = action })
				end
			end
		end
	end
	folder.Parent = ReplicatedStorage
end
build()

function Input.on(action: string, fn: () -> ()): () -> ()
	local connection = actions[action].Pressed:Connect(function()
		if not UserInputService:GetFocusedTextBox() then
			fn()
		end
	end)
	return function()
		connection:Disconnect()
	end
end

function Input.setContext(name: string, on: boolean)
	contexts[name].Enabled = on
end

function Input.bindButton(action: string, button: GuiButton)
	UI.new("InputBinding", { Name = "Touch", UIButton = button, Parent = actions[action] })
end

function Input.mode(): Mode
	local preferred = UserInputService.PreferredInput
	if preferred == Enum.PreferredInput.Touch then
		return "Touch"
	elseif preferred == Enum.PreferredInput.KeyboardAndMouse then
		return "Keyboard"
	end
	return "Gamepad"
end

function Input.onMode(fn: (Mode) -> ())
	table.insert(modeListeners, fn)
	fn(Input.mode())
end

function Input.glyph(action: string): string
	local mode, spec = Input.mode(), specs[action]
	if mode == "Keyboard" then
		local key = spec.keys[1]
		return if key then KEY_NAMES[key] or string.upper(key.Name) else ""
	elseif mode == "Gamepad" then
		local names = spec.pad[1] and PAD_NAMES[spec.pad[1]]
		local playstation = UserInputService:GetStringForKeyCode(K.ButtonA) == "ButtonCross"
		return if names then (if playstation then names.playstation else names.xbox) else ""
	end
	return ""
end

function Input.chip(parent: Instance, action: string, props: { [string]: any }?): Frame
	local chip = UI.new("Frame", {
		Name = "Key",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Size = UDim2.fromOffset(32, 30),
		BackgroundColor3 = UI.Colors.White,
		ZIndex = 8,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(0, 6) }), UI.stroke(3), UI.shadow(4, 3) })
	for key, value in props or {} do
		chip[key] = value
	end
	local label = UI.label({ TextSize = 18, Dark = true, Fit = false, Parent = chip })
	Input.onMode(function()
		local text = Input.glyph(action)
		chip.Visible = text ~= ""
		label.Text = text
		chip.Size = UDim2.fromOffset(math.max(32, UI.textWidth(text, 18) + 16), 30)
	end)
	chip.Parent = parent
	return chip
end

-- the run buttons only talk to the run code while there is something to do
local function wireRun()
	for action, message in { Smart = "Smart", Ult = "UltPressed", Hook = "HookPressed", Gadget = "GadgetPressed" } do
		Input.on(action, function()
			local run = State.run
			if run and not run.down and not run.paused then
				Bus.fire(message)
			end
		end)
	end
	Bus.on("RunStart", function()
		Input.setContext("Play", true)
	end)
	Bus.on("RunEnd", function()
		Input.setContext("Play", false)
	end)
end

function Input.init()
	wireRun()
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(function()
		local mode = Input.mode()
		for _, fn in modeListeners do
			fn(mode)
		end
	end)
end

return Input
