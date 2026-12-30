--!strict
-- Every key, pad button and touch button of the game (JumpRequest stays Roblox's own), and the little key hints on the UI.
--
-- Input.init()                               call once, after UI.init()
-- Input.on(action, fn) -> disconnect         actions: Smart, Ult, Hook, Gadget / Card1..Card4, Left, Right, Confirm, Reroll / Continue / Close / Next, Wear / GiveUp
-- Input.held(action) -> boolean              for everything that is held down
-- Input.setContext(name, on)                 contexts: Play, School, Cards, Results, Menu, Show, Title. Whoever opens a screen turns its context on and off
-- Input.bindButton(action, guiButton)        pressing that button counts as the action, at the moment of the touch
-- Input.mode() -> "Keyboard"|"Gamepad"|"Touch"     Input.onMode(fn(mode)) runs now, on every change and when another controller is plugged in
-- Input.glyph(action) -> string              "E", "X", "SQUARE"..., "" on touch
-- Input.chip(parent, action | KeyCode, props?) -> Frame      a key cap on a keyboard, a sticker of the real button on a controller, hidden on touch.
--                                             With a KeyCode it is only there on a controller
-- In Studio the attribute TestPad on the player pretends that a controller is in use

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local GameConfig = require(game:GetService("ReplicatedStorage").Shared.GameConfig)
local Bus = require(script.Parent.Bus)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)

local Input = {}

export type Mode = "Keyboard" | "Gamepad" | "Touch"
type ActionSpec = { keys: { Enum.KeyCode }, pad: { Enum.KeyCode } }

local K = Enum.KeyCode
local STUDIO = RunService:IsStudio()
local player = Players.LocalPlayer
local CONTEXTS: { [string]: { priority: number, sink: boolean, actions: { [string]: ActionSpec } } } = {
	Play = {
		priority = 2000,
		sink = false,
		actions = {
			Smart = { keys = { K.LeftShift, K.RightShift }, pad = { K.ButtonX } },
			Ult = { keys = { K.Q }, pad = { K.ButtonY } },
			Hook = { keys = { K.F }, pad = { K.ButtonR1 } },
			Gadget = { keys = { K.R }, pad = { K.ButtonL1 } },
			Leave = { keys = {}, pad = { K.ButtonSelect } },
			Jump = { keys = { K.Space }, pad = { K.ButtonA } }, -- only for its sticker, the jump itself is Roblox's
		},
	},
	-- the training, client/Coach
	School = {
		priority = 2100,
		sink = false,
		actions = { Skip = { keys = {}, pad = { K.DPadUp } } },
	},
	-- a sector is done: one of the two gates, or HUB
	Gate = {
		priority = 2600,
		sink = false,
		actions = {
			Door1 = { keys = { K.One, K.KeypadOne }, pad = { K.ButtonX } },
			Door2 = { keys = { K.Two, K.KeypadTwo }, pad = { K.ButtonY } },
			Home = { keys = { K.H }, pad = { K.ButtonB } },
		},
	},
	-- everybody is down and somebody could still get up
	Fallen = {
		priority = 2600,
		sink = false,
		actions = { GiveUp = { keys = { K.G }, pad = { K.ButtonB } } },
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
			Left = { keys = { K.Left }, pad = { K.DPadLeft, K.Thumbstick1Left } },
			Right = { keys = { K.Right }, pad = { K.DPadRight, K.Thumbstick1Right } },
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
			Hush = { keys = { K.Return, K.Space }, pad = { K.ButtonA, K.ButtonB, K.ButtonX, K.ButtonY, K.ButtonL1, K.ButtonR1 } },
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
-- the buttons under the names Roblox gives them for the controller in use: words for hints, colours for stickers
local PAD_BUTTONS: { [string]: { word: string, color: Color3? } } = {
	ButtonA = { word = "A", color = Color3.fromHex("6FD13C") },
	ButtonB = { word = "B", color = Color3.fromHex("FF5A52") },
	ButtonX = { word = "X", color = Color3.fromHex("4FA3FF") },
	ButtonY = { word = "Y", color = Color3.fromHex("FFD03A") },
	ButtonLB = { word = "LB" },
	ButtonRB = { word = "RB" },
	ButtonCross = { word = "CROSS", color = Color3.fromHex("8DBBF0") },
	ButtonCircle = { word = "CIRCLE", color = Color3.fromHex("FF6B6B") },
	ButtonSquare = { word = "SQUARE", color = Color3.fromHex("F29BCB") },
	ButtonTriangle = { word = "TRIANGLE", color = Color3.fromHex("45DDB2") },
	ButtonL1 = { word = "L1" },
	ButtonR1 = { word = "R1" },
	DPadLeft = { word = "D-PAD" },
	DPadRight = { word = "D-PAD" },
}

-- A controller Roblox does not know gets its plain set, which mixes A B X Y with L1 and R1: that one becomes a whole Xbox set
local XBOX_NAMES: { [string]: string } =
	{ ButtonL1 = "ButtonLB", ButtonR1 = "ButtonRB", ButtonL2 = "ButtonLT", ButtonR2 = "ButtonRT", ButtonL3 = "ButtonLS", ButtonR3 = "ButtonRS" }

-- what this button is called on the controller in use, and its picture
local function padButton(key: Enum.KeyCode): (string, string)
	local name, picture = UserInputService:GetStringForKeyCode(key), tostring(UserInputService:GetImageForKeyCode(key))
	if UserInputService:GetStringForKeyCode(K.ButtonA) == "ButtonA" and XBOX_NAMES[name] then
		local plain = name
		name = XBOX_NAMES[plain]
		picture = string.gsub(picture, `DefaultController/{plain}`, `XboxController/{name}`)
	end
	return name, picture
end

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

-- is it down right now? Asked every frame, so a finger that slides off or a screen that opens never leaves it stuck
function Input.held(action: string): boolean
	return actions[action]:GetState() == true
end

function Input.setContext(name: string, on: boolean)
	contexts[name].Enabled = on
end

function Input.bindButton(action: string, button: GuiButton)
	UI.new("InputBinding", { Name = "Touch", UIButton = button, Parent = actions[action] })
end

function Input.mode(): Mode
	if STUDIO and player:GetAttribute("TestPad") then
		return "Gamepad"
	end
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
		local button = spec.pad[1] and PAD_BUTTONS[(padButton(spec.pad[1]))]
		return if button then button.word else ""
	end
	return ""
end

local STICKER_SIZE = 38

function Input.chip(parent: Instance, action: string | Enum.KeyCode, props: { [string]: any }?): Frame
	local corner = UI.new("UICorner")
	local stroke = UI.stroke(3)
	local chip = UI.new("Frame", { Name = "Key", AnchorPoint = Vector2.new(0.5, 0.5), ZIndex = 8 }, { corner, stroke, UI.shadow(4, 3) })
	for key, value in props or {} do
		chip[key] = value
	end
	local label = UI.label({ TextSize = 18, Dark = true, Fit = false, Parent = chip })
	local picture = UI.new("ImageLabel", {
		Name = "Picture",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, -4, 1, -4),
		BackgroundTransparency = 1,
		Parent = chip,
	})
	local pad: Enum.KeyCode? = if typeof(action) == "EnumItem" then action else specs[action].pad[1]
	local function draw(mode: Mode)
		local text = if typeof(action) == "string" then Input.glyph(action) else ""
		local sticker = mode == "Gamepad" and pad ~= nil
		chip.Visible = sticker or text ~= ""
		label.Visible, picture.Visible = not sticker, sticker
		if sticker and pad then
			local name, image = padButton(pad)
			local button = PAD_BUTTONS[name]
			local color = button and button.color
			picture.Image = image
			picture.ImageColor3 = color or UI.Colors.White
			chip.BackgroundColor3, stroke.Color = UI.Colors.Ink, UI.Colors.White
			corner.CornerRadius = UDim.new(0, if color then STICKER_SIZE / 2 else 10)
			chip.Size = UDim2.fromOffset(STICKER_SIZE, STICKER_SIZE)
		else
			label.Text = text
			chip.BackgroundColor3, stroke.Color = UI.Colors.White, UI.Colors.Ink
			corner.CornerRadius = UDim.new(0, 6)
			chip.Size = UDim2.fromOffset(math.max(32, UI.textWidth(text, 18) + 16), 30)
		end
	end
	Input.onMode(draw)
	chip.Destroying:Once(function()
		local at = table.find(modeListeners, draw)
		if at then
			table.remove(modeListeners, at)
		end
	end)
	chip.Parent = parent
	return chip
end

-- the run buttons only talk to the run code while there is something to do
local function wireRun()
	for action, message in { Smart = "Smart", Ult = "UltPressed", Hook = "HookPressed", Gadget = "GadgetPressed" } do
		Input.on(action, function()
			local run = State.run
			-- a planet with stick and JUMP: client/Game/Autopilot does the HOOK and the GADGET, DASH/SLAM and ULT are pressed by hand
			if run and not run.down and not run.paused and (action == "Smart" or action == "Ult" or not GameConfig.Flow.Planets[run.level.world]) then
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
	local function changed()
		local mode = Input.mode()
		for _, fn in table.clone(modeListeners) do
			fn(mode)
		end
	end
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(changed)
	-- another controller: Roblox renames its buttons, sometimes a moment after it is plugged in
	local function padName(): string
		return UserInputService:GetStringForKeyCode(K.ButtonA)
			.. UserInputService:GetStringForKeyCode(K.ButtonL1)
			.. tostring(UserInputService:GetImageForKeyCode(K.ButtonA))
	end
	local known = padName()
	local function look()
		local name = padName()
		if name ~= known then
			known = name
			changed()
		end
	end
	local function plugged()
		look()
		task.delay(0.5, look)
	end
	UserInputService.GamepadConnected:Connect(plugged)
	UserInputService.GamepadDisconnected:Connect(plugged)
	UserInputService.LastInputTypeChanged:Connect(look)
	if STUDIO then
		player:GetAttributeChangedSignal("TestPad"):Connect(changed)
	end
end

return Input
