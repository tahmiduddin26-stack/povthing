--!strict
-- The SETTINGS page: how loud music and sounds are, screen shake, less flashing, the tutorial once more, which way round the screen is (phones), codes, and test buttons for admins (the server checks them again).

local Players = game:GetService("Players")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Sound = require(script.Parent.Parent.Sound)
local UI = require(script.Parent.Parent.UI)
local Screen = require(ReplicatedFirst:WaitForChild("First"):WaitForChild("Screen")) :: any
local Worlds = require(ReplicatedStorage.Shared.Worlds)

type Toggle = { key: string, flipped: boolean, button: TextButton, label: TextLabel }

local C = UI.Colors
local TOGGLES = {
	{ key = "shake", title = "SCREEN SHAKE" },
	{ key = "flash", title = "LESS FLASHING", flipped = true }, -- saved as flash = true for normal
} :: { { key: string, title: string, flipped: boolean? } }

-- how loud: a bar to drag, and a button on each side for a controller
local VOLUMES = { { key = "music", title = "MUSIC" }, { key = "sfx", title = "SOUNDS" } }
local ROW = 85
local TOGGLES_Y = #VOLUMES * ROW
local STEP = 0.1
type Volume = { key: string, first: TextButton, busy: () -> boolean, show: (number) -> () }

local Page = { title = "SETTINGS" }

local function buildBox(parent: Instance, hint: string, props: { [string]: any }): TextBox
	local box = UI.new("TextBox", {
		Name = "Box",
		BackgroundColor3 = C.White,
		BorderSizePixel = 0,
		FontFace = UI.Body,
		TextColor3 = UI.edge(parent),
		PlaceholderText = hint,
		PlaceholderColor3 = UI.tone(parent, "soft"),
		Text = "",
		TextSize = 24,
		ClearTextOnFocus = false,
		ZIndex = 3,
	}, { UI.cut(12), UI.stroke(4, UI.edge(parent)) } :: { Instance })
	for key, value in props do
		box[key] = value
	end
	box.Parent = parent
	return box
end

local function buildVolumes(menu: any, area: Frame): { Volume }
	local list = {}
	for i, entry in VOLUMES do
		local row = UI.panel({ Name = entry.key, Position = UDim2.fromOffset(0, (i - 1) * ROW), Size = UDim2.fromOffset(500, 73), Parent = area })
		UI.label({
			Text = entry.title,
			TextSize = 30,
			Role = "title",
			Align = "Left",
			Position = UDim2.fromOffset(20, 0),
			Size = UDim2.fromOffset(130, 73),
			Parent = row,
		})
		local value, touched, dragging = 1, 0, false
		local bar = UI.bar({ Position = UDim2.fromOffset(222, 14), Size = UDim2.fromOffset(196, 44), Color = C.Teal, TextSize = 26, Parent = row })
		local function show(new: number)
			value = new
			bar.set(new)
			bar.label.Text = if new <= 0 then "OFF" else `{math.round(new * 100)}%`
		end
		-- heard at once, saved when it rests
		local function set(new: number)
			new = math.clamp(math.round(new * 20) / 20, 0, 1)
			if new == value then
				return
			end
			show(new)
			Sound.setVolume(entry.key, new)
			touched += 1
			local mine = touched
			task.delay(0.4, function()
				if mine == touched then
					menu.invoke("SetSetting", { key = entry.key, value = value })
					if mine == touched then
						touched = 0
					end
				end
			end)
		end
		local grip = UI.new("TextButton", {
			Name = "Grip",
			Text = "",
			BackgroundTransparency = 1,
			Selectable = false,
			Position = UDim2.fromOffset(-6, -14),
			Size = UDim2.new(1, 12, 1, 28),
			ZIndex = 6,
			Parent = bar.frame,
		})
		local function follow(input: InputObject)
			set((input.Position.X - bar.frame.AbsolutePosition.X) / bar.frame.AbsoluteSize.X)
		end
		local moved: RBXScriptConnection? = nil
		grip.InputBegan:Connect(function(input)
			if dragging or input.UserInputType ~= Enum.UserInputType.MouseButton1 and input.UserInputType ~= Enum.UserInputType.Touch then
				return
			end
			dragging = true
			follow(input)
			local ended: RBXScriptConnection
			moved = UserInputService.InputChanged:Connect(function(other)
				if other == input or input.UserInputType == Enum.UserInputType.MouseButton1 and other.UserInputType == Enum.UserInputType.MouseMovement then
					follow(other)
				end
			end)
			ended = UserInputService.InputEnded:Connect(function(other)
				if other == input or other.UserInputType == input.UserInputType then
					dragging = false
					ended:Disconnect()
					if moved then
						moved:Disconnect()
						moved = nil
					end
				end
			end)
		end)
		local less = UI.button({
			Name = "Less",
			Text = "-",
			TextSize = 40,
			Position = UDim2.fromOffset(152, 8),
			Size = UDim2.fromOffset(58, 56),
			OnClick = function()
				set(value - STEP)
			end,
			Parent = row,
		})
		UI.button({
			Name = "More",
			Text = "+",
			TextSize = 40,
			Position = UDim2.fromOffset(430, 8),
			Size = UDim2.fromOffset(58, 56),
			OnClick = function()
				set(value + STEP)
			end,
			Parent = row,
		})
		list[i] = {
			key = entry.key,
			first = less,
			busy = function()
				return dragging or touched > 0
			end,
			show = show,
		}
	end
	return list
end

local function buildToggles(menu: any, area: Frame): { Toggle }
	local toggles = {}
	for i, entry in TOGGLES do
		local row = UI.panel({ Name = entry.key, Position = UDim2.fromOffset(0, TOGGLES_Y + (i - 1) * ROW), Size = UDim2.fromOffset(500, 73), Parent = area })
		UI.label({
			Text = entry.title,
			TextSize = 32,
			Role = "title",
			Align = "Left",
			Position = UDim2.fromOffset(20, 0),
			Size = UDim2.fromOffset(290, 73),
			Parent = row,
		})
		local toggle: Toggle
		local button, label = UI.button({
			TextSize = 32,
			Position = UDim2.fromOffset(340, 9),
			Size = UDim2.fromOffset(144, 56),
			OnClick = function()
				local value = (toggle.label.Text ~= "ON") ~= toggle.flipped
				menu.act({ button = toggle.button, label = toggle.label, name = "SetSetting", data = { key = entry.key, value = value }, quiet = true })
			end,
			Parent = row,
		})
		toggle = { key = entry.key, flipped = entry.flipped == true, button = button, label = label }
		toggles[i] = toggle
	end
	return toggles
end

-- the opening film and the training once more
local function buildTraining(menu: any, area: Frame)
	local handheld = Screen.handheld() -- shares its row with the screen button
	local button, label
	button, label = UI.button({
		Name = "Training",
		Text = if handheld then "TUTORIAL" else "PLAY THE TUTORIAL",
		TextSize = 32,
		Position = UDim2.fromOffset(0, TOGGLES_Y + #TOGGLES * ROW + 4),
		Size = UDim2.fromOffset(if handheld then 176 else 500, 68),
		OnClick = function()
			menu.act({ button = button, label = label, name = "Training", quiet = true })
		end,
		Parent = area,
	})
end

-- phones and tablets: hold the game upright or on its side. client/ScreenChoice turns the screen when it is saved
local function buildScreen(menu: any, area: Frame): (any) -> ()
	if not Screen.handheld() then
		return function() end
	end
	local button, label
	button, label = UI.button({
		Name = "Screen",
		Variant = "teal",
		TextSize = 30,
		Position = UDim2.fromOffset(188, TOGGLES_Y + #TOGGLES * ROW + 4),
		Size = UDim2.fromOffset(312, 68),
		OnClick = function()
			local other = if Screen.mode == "portrait" then "landscape" else "portrait"
			menu.act({ button = button, label = label, name = "SetSetting", data = { key = "screen", value = other }, quiet = true })
		end,
		Parent = area,
	})
	return function(settings: any)
		label.Text = if settings.screen == "landscape" then "SCREEN: LANDSCAPE" else "SCREEN: PORTRAIT" -- "" = upright so far
	end
end

local function buildCodes(menu: any, area: Frame)
	local panel = UI.panel({
		Name = "Codes",
		Color = (UI.themeOf(area) :: UI.Theme).card2,
		Position = UDim2.fromOffset(520, 0),
		Size = UDim2.fromOffset(540, 176),
		Parent = area,
	})
	UI.icon("ticket", 44, { Position = UDim2.fromOffset(16, 12), Parent = panel })
	UI.label({
		Text = "CODES",
		TextSize = 32,
		Role = "title",
		Align = "Left",
		Position = UDim2.fromOffset(70, 12),
		Size = UDim2.fromOffset(300, 44),
		Parent = panel,
	})
	local box = buildBox(panel, "TYPE A CODE", { Position = UDim2.fromOffset(18, 80), Size = UDim2.fromOffset(330, 68) })
	local redeem, label
	local function send()
		if string.gsub(box.Text, "%s", "") == "" then
			UI.toast("TYPE A CODE FIRST", "info")
			return
		end
		menu.act({
			button = redeem,
			label = label,
			name = "RedeemCode",
			data = { code = string.sub(box.Text, 1, 40) },
			sound = "Purchase",
			done = function()
				if box.Parent then
					box.Text = ""
				end
			end,
		})
	end
	redeem, label = UI.button({
		Text = "REDEEM",
		TextSize = 32,
		Position = UDim2.fromOffset(366, 82),
		Size = UDim2.fromOffset(156, 64),
		OnClick = send,
		Parent = panel,
	})
	box.FocusLost:Connect(function(enter: boolean)
		if enter then
			send()
		end
	end)
end

local function buildAdmin(menu: any, area: Frame)
	local panel = UI.panel({ Name = "Admin", Position = UDim2.fromOffset(520, 194), Size = UDim2.fromOffset(540, 220), Color = UI.tint(C.Pink), Parent = area })
	UI.label({
		Text = "ADMIN",
		TextSize = 28,
		Role = "title",
		Align = "Left",
		Position = UDim2.fromOffset(18, 10),
		Size = UDim2.fromOffset(120, 44),
		Parent = panel,
	})
	local box = buildBox(panel, "NUMBER", { Position = UDim2.fromOffset(150, 12), Size = UDim2.fromOffset(176, 44) })
	local sure = 0
	local commands = {
		{ text = "+ COINS", command = "Coins", arg = "amount", usual = 10000 },
		{ text = "SET PLANET", command = "SetLevel", arg = "level", usual = Worlds.COUNT },
		{ text = "UNLOCK ALL", command = "UnlockAll" },
		{ text = "STARTER SHOW", command = "PackShow" }, -- plays the show of the starter pack again, gives nothing
		{ text = "RESET SAVE", command = "ResetData", danger = true },
		{ text = "TEST POWER", command = "TestPower", top = true }, -- as strong as every planet asks for, to try them all
	} :: { { text: string, command: string, arg: string?, usual: number?, danger: boolean?, top: boolean? } }
	for i, entry in commands do
		local button, label
		button, label = UI.button({
			Text = entry.text,
			Variant = if entry.danger then "red" else "plain",
			TextSize = 26,
			Position = if entry.top then UDim2.fromOffset(340, 10) else UDim2.fromOffset(18 + (i - 1) % 3 * 170, 72 + (i - 1) // 3 * 70),
			Size = if entry.top then UDim2.fromOffset(176, 48) else UDim2.fromOffset(158, 56),
			OnClick = function()
				if entry.danger and os.clock() - sure > 3 then
					sure = os.clock()
					UI.toast("PRESS AGAIN TO ERASE THE SAVE", "info")
					return
				end
				local args = {}
				if entry.arg then
					args[entry.arg] = math.floor(tonumber(box.Text) or entry.usual :: number)
				end
				menu.act({ button = button, label = label, name = "Admin", data = { command = entry.command, args = args }, sound = "Coins" })
			end,
			Parent = panel,
		})
	end
end

function Page.build(menu: any, area: Frame): any
	local volumes = buildVolumes(menu, area)
	local toggles = buildToggles(menu, area)
	buildTraining(menu, area)
	local showScreen = buildScreen(menu, area)
	buildCodes(menu, area)
	if Players.LocalPlayer:GetAttribute("Admin") == true then
		buildAdmin(menu, area)
	end
	return {
		first = volumes[1].first,
		refresh = function(profile: any)
			showScreen(profile.settings)
			for _, volume in volumes do
				if not volume.busy() then
					volume.show(tonumber(profile.settings[volume.key]) or 1)
				end
			end
			for _, toggle in toggles do
				local on = (profile.settings[toggle.key] ~= false) ~= toggle.flipped
				toggle.label.Text = if on then "ON" else "OFF"
				UI.setVariant(toggle.button, if on then "teal" else "gray")
			end
		end,
	}
end

return Page
