--!strict
-- PORTRAIT OR LANDSCAPE? Phones and tablets are asked once, after their first run: until then they play upright. Each choice has a box under
-- it in which a fight plays the way it looks then (client/ScreenDemo). The answer turns the screen, locks it and is saved (settings.screen); SETTINGS changes it.
-- Computers and consoles never see this, they are always landscape.
--
-- ScreenChoice.wait()      asks if it has to, and comes back when the screen is the right way round

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Bus = require(script.Parent.Bus)
local ScreenDemo = require(script.Parent.ScreenDemo)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local Screen = require(ReplicatedFirst:WaitForChild("First"):WaitForChild("Screen")) :: any

local ScreenChoice = {}

local STUDIO = RunService:IsStudio()
local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local ROOM = Vector2.new(680, 1060) -- design pixels it needs
local WIDE = 600 -- of the buttons and the lying box
local SHAPES = { portrait = 9 / 19.5, landscape = 19.5 / 9 } -- of a phone
local TURN_TIME = 0.8 -- at most so long until the phone has turned
local LOAD_TIME = 4
local DEFAULT = "portrait" -- until they are asked. The loading picture already stands this way
local BACK_IN_HUB = 1.5 -- seconds after the results, when the curtain has gone

local ready, decided, asking = false, false, false

local function round(parent: Instance, x: number, y: number, size: number, color: Color3)
	UI.new("Frame", {
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(x, y),
		Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = color,
		ZIndex = 3,
		Parent = parent,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(1, 0) }), UI.stroke(3) })
end

-- a phone with the fight in it, and the most important parts of the HUD where they are in that mode
local function buildBox(parent: Instance, upright: boolean, pick: () -> ()): (TextButton, ViewportFrame)
	local box = UI.new("TextButton", {
		Name = "Phone",
		Text = "",
		AutoButtonColor = false,
		AnchorPoint = Vector2.new(0.5, 0),
		BackgroundColor3 = C.Ink,
		Parent = parent,
	}, { UI.cut(26), UI.stroke(5, C.White) })
	box.Activated:Connect(pick)
	local view = UI.new("ViewportFrame", {
		Name = "Fight",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, -16, 1, -16),
		BackgroundColor3 = Color3.fromHex("7CC95A"),
		Ambient = Color3.fromRGB(170, 165, 180),
		LightColor = Color3.fromRGB(255, 244, 224),
		LightDirection = Vector3.new(-0.35, -0.9, -0.45),
		Parent = box,
	}, { UI.cut(18) })
	local hud = UI.new("Frame", { Name = "Hud", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = 2, Parent = view })
	UI.bar({ Position = UDim2.fromOffset(12, 14), Size = UDim2.fromOffset(84, 13), Color = C.Pink, Value = 0.8, Parent = hud })
	UI.pill({
		Text = "87 LEFT",
		TextSize = 16,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, if upright then 36 else 10),
		Size = UDim2.fromOffset(78, 24),
		Parent = hud,
	})
	if upright then
		round(hud, 0.24, 0.87, 58, C.Line)
		round(hud, 0.66, 0.9, 36, C.Teal)
		round(hud, 0.86, 0.82, 32, C.Yellow)
		round(hud, 0.87, 0.92, 34, C.White)
	else
		round(hud, 0.13, 0.74, 58, C.Line)
		round(hud, 0.81, 0.82, 36, C.Teal)
		round(hud, 0.92, 0.56, 32, C.Yellow)
		round(hud, 0.92, 0.82, 34, C.White)
	end
	return box, view
end

local function save(mode: string)
	local remote = Remotes.func("HubAction") :: any
	task.spawn(function()
		for _ = 1, 3 do
			local called, ok = pcall(function(): any
				return remote:InvokeServer("SetSetting", { key = "screen", value = mode })
			end)
			if called and ok then
				return
			end
			task.wait(1)
		end
		warn("[ScreenChoice] the choice could not be saved, it is asked again next time")
	end)
end

local function ask(): string
	Remotes.event("RunAction"):FireServer("Choosing")
	ScreenDemo.preload(LOAD_TIME)
	local gui = UI.root("ScreenChoice", 110, Enum.ScreenInsets.CoreUISafeInsets) -- over the loading picture, below Roblox's own buttons
	UI.fitRoot(gui, ROOM)
	local back = UI.new("Frame", {
		Name = "Back",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, 600, 1, 600), -- also behind the camera notch
		BackgroundColor3 = Color3.fromHex("4B1C96"),
		Active = true,
		Parent = gui,
	})
	UI.new("UIGradient", { Rotation = 90, Color = ColorSequence.new(Color3.new(1, 1, 1), Color3.fromHex("8A6FC4")), Parent = back })
	local page = UI.new("Frame", {
		Name = "Page",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0),
		Size = UDim2.new(0, ROOM.X, 1, 0),
		BackgroundTransparency = 1,
		ZIndex = 2,
		Parent = gui,
	})
	local picked: string? = nil
	local function choose(mode: string)
		if not picked then
			picked = mode
			UI.sound("Open")
		end
	end
	local top = 16
	UI.label({
		Text = "HOW DO YOU WANT TO PLAY?",
		TextSize = 50,
		Role = "title",
		Stroke = 5,
		Position = UDim2.fromOffset(20, top),
		Size = UDim2.new(1, -40, 0, 60),
		Parent = page,
	})
	local demo = ScreenDemo.new()
	local parts = {}
	for _, mode in { "portrait", "landscape" } do
		local function pick()
			choose(mode)
		end
		local button = UI.button({
			Name = mode,
			Text = string.upper(mode),
			Variant = if mode == "portrait" then "yellow" else "teal",
			TextSize = 42,
			AnchorPoint = Vector2.new(0.5, 0),
			Size = UDim2.fromOffset(WIDE, 72),
			OnClick = pick,
			Parent = page,
		})
		local box, view = buildBox(page, mode == "portrait", pick)
		demo.show(view, mode == "portrait")
		parts[mode] = { button = button, box = box }
	end
	UI.label({
		Text = "YOU CAN CHANGE THIS IN SETTINGS",
		TextSize = 28,
		Role = "title",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -22),
		Size = UDim2.new(1, -40, 0, 34),
		Parent = page,
	})
	-- the upright box takes the height that is left
	local function arrange()
		local high = page.AbsoluteSize.Y / UI.scaleOf(page)
		local low = WIDE / SHAPES.landscape
		local y = top + 76
		local tall = math.clamp(high - y - 72 * 2 - 14 * 2 - 28 - low - 74, 240, 860)
		parts.portrait.button.Position = UDim2.new(0.5, 0, 0, y)
		parts.portrait.box.Position = UDim2.new(0.5, 0, 0, y + 86)
		parts.portrait.box.Size = UDim2.fromOffset(tall * SHAPES.portrait, tall)
		y += 86 + tall + 28
		parts.landscape.button.Position = UDim2.new(0.5, 0, 0, y)
		parts.landscape.box.Position = UDim2.new(0.5, 0, 0, y + 86)
		parts.landscape.box.Size = UDim2.fromOffset(WIDE, low)
	end
	arrange()
	page:GetPropertyChangedSignal("AbsoluteSize"):Connect(arrange)
	local running = RunService.RenderStepped:Connect(demo.step)
	if GuiService.SelectedObject == nil and UserInputService.PreferredInput == Enum.PreferredInput.Gamepad then
		GuiService.SelectedObject = parts.portrait.button -- a controller on a phone
	end
	while not picked do
		task.wait()
		if STUDIO and not picked then -- tests press with the attribute PickScreen on the player
			picked = Players.LocalPlayer:GetAttribute("PickScreen")
		end
	end
	local mode = picked :: string
	Screen.lock(mode)
	local from = os.clock()
	while Screen.isUpright() ~= (mode == "portrait") and os.clock() - from < TURN_TIME do
		task.wait()
	end
	running:Disconnect()
	demo.stop()
	UI.dropRoot(gui)
	return mode
end

function ScreenChoice.wait()
	local first = State.waitForProfile()
	while asking do
		task.wait()
	end
	if decided then
		return
	end
	ready = true
	local profile = State.profile or first
	local settings = profile.settings
	if not Screen.handheld() then
		Screen.lock("landscape")
	elseif settings.screen == "portrait" or settings.screen == "landscape" then
		Screen.lock(settings.screen)
	elseif profile.stats.runs == 0 then
		Screen.lock(DEFAULT)
		return -- not decided: asked after the first run
	else
		asking = true
		local ok, answer = pcall(ask)
		if ok then
			save(answer)
		else -- must never keep anybody out of the game
			warn(`[ScreenChoice] {answer}`)
			Screen.lock("landscape")
		end
		asking = false
	end
	decided = true
end

function ScreenChoice.init()
	-- changed in SETTINGS
	Bus.on("Profile", function(profile)
		local mode = profile.settings.screen
		if ready and not asking and Screen.handheld() and mode and mode ~= "" then
			Screen.lock(mode)
		end
	end)
	-- back in the hub after the first run
	for _, message in { "ResultsClosed", "RunClosed" } do
		Bus.on(message, function()
			task.delay(BACK_IN_HUB, ScreenChoice.wait)
		end)
	end
end

return ScreenChoice
