--!strict
-- The SETTINGS page: how loud music and sounds are, screen shake, less flashing, the tutorial once more, which way round the screen is (phones), codes, and test buttons for admins (the server checks them again).
-- Two columns, upright one under the other.

local Players = game:GetService("Players")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Sound = require(script.Parent.Parent.Sound)
local UI = require(script.Parent.Parent.UI)
local Screen = require(ReplicatedFirst:WaitForChild("First"):WaitForChild("Screen")) :: any
local Worlds = require(ReplicatedStorage.Shared.Worlds)

type Toggle = { key: string, flipped: boolean, button: TextButton, label: TextLabel }
type Box = { at: UDim2, size: UDim2 }
-- where everything goes. title, less, bar, more, toggle: inside their row. The rest of codes and admin: inside its panel
type Places = {
	row: { width: number, height: number, step: number },
	volume: { title: Box, less: Box, bar: Box, more: Box, titleText: number },
	toggle: { title: Box, button: Box, titleText: number },
	training: Box,
	trainingShared: Box, -- beside the screen button
	screen: Box,
	codes: Box,
	input: Box,
	redeem: Box,
	admin: Box,
	adminTitle: Box,
	number: Box,
	top: Box,
	command: { at: Vector2, size: Vector2, step: Vector2 },
}

local C = UI.Colors
local TOGGLES = {
	{ key = "shake", title = "SCREEN SHAKE" },
	{ key = "flash", title = "LESS FLASHING", flipped = true }, -- saved as flash = true for normal
} :: { { key: string, title: string, flipped: boolean? } }

-- how loud: a bar to drag, and a button on each side for a controller
local VOLUMES = { { key = "music", title = "MUSIC" }, { key = "sfx", title = "SOUNDS" } }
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

local function box(x: number, y: number, width: number, height: number): Box
	return { at = UDim2.fromOffset(x, y), size = UDim2.fromOffset(width, height) }
end

local function wide(): Places
	local under = (#VOLUMES + #TOGGLES) * 85 + 4
	return {
		row = { width = 500, height = 73, step = 85 },
		volume = { title = box(20, 0, 130, 73), less = box(152, 8, 58, 56), bar = box(222, 14, 196, 44), more = box(430, 8, 58, 56), titleText = 30 },
		toggle = { title = box(20, 0, 290, 73), button = box(340, 9, 144, 56), titleText = 32 },
		training = box(0, under, 500, 68),
		trainingShared = box(0, under, 176, 68),
		screen = box(188, under, 312, 68),
		codes = box(520, 0, 540, 176),
		input = box(18, 80, 330, 68),
		redeem = box(366, 82, 156, 64),
		admin = box(520, 194, 540, 220),
		adminTitle = box(18, 10, 120, 44),
		number = box(150, 12, 176, 44),
		top = box(340, 10, 176, 48),
		command = { at = Vector2.new(18, 72), size = Vector2.new(158, 56), step = Vector2.new(170, 70) },
	}
end

-- upright everything is under each other. With the admin panel the rows are lower to make room for it
local function tall(area: Frame, admin: boolean): Places
	local width, height = area.Size.X.Offset, area.Size.Y.Offset
	local row = if admin then 84 else (height - 266) // 5 -- five rows, the codes get the rest
	local step = row + (if admin then 12 else 16)
	local under = (#VOLUMES + #TOGGLES) * step
	local codes = under + step
	local codesHigh = if admin then 176 else height - codes
	local control = math.min(row - 14, 100)
	local top = (row - control) // 2
	local adminTop = codes + codesHigh + 14
	local commandHigh = (height - adminTop - 122) // 2
	local commandWide = (width - 56) // 3
	return {
		row = { width = width, height = row, step = step },
		volume = {
			title = box(20, 0, 150, row),
			less = box(178, top, 76, control),
			bar = box(270, (row - 56) // 2, width - 364, 56),
			more = box(width - 84, top, 72, control),
			titleText = 36,
		},
		toggle = { title = box(20, 0, width - 260, row), button = box(width - 220, top, 204, control), titleText = 36 },
		training = box(0, under, width, row),
		trainingShared = box(0, under, 250, row),
		screen = box(264, under, width - 264, row),
		codes = box(0, codes, width, codesHigh),
		input = box(18, 80, width - 230, codesHigh - 100),
		redeem = box(width - 194, 80, 176, codesHigh - 100),
		admin = box(0, adminTop, width, height - adminTop),
		adminTitle = box(18, 10, 120, 72),
		number = box(150, 10, 230, 72),
		top = box(width - 254, 10, 236, 72),
		command = { at = Vector2.new(18, 96), size = Vector2.new(commandWide, commandHigh), step = Vector2.new(commandWide + 10, commandHigh + 12) },
	}
end

local function buildVolumes(menu: any, area: Frame, places: Places): { Volume }
	local at = places.volume
	local list = {}
	for i, entry in VOLUMES do
		local position, size = UDim2.fromOffset(0, (i - 1) * places.row.step), UDim2.fromOffset(places.row.width, places.row.height)
		local row = UI.panel({ Name = entry.key, Position = position, Size = size, Parent = area })
		UI.label({
			Text = entry.title,
			TextSize = at.titleText,
			Role = "title",
			Align = "Left",
			Position = at.title.at,
			Size = at.title.size,
			Parent = row,
		})
		local value, touched, dragging = 1, 0, false
		local bar = UI.bar({ Position = at.bar.at, Size = at.bar.size, Color = C.Teal, TextSize = 26, Parent = row })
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
			Position = at.less.at,
			Size = at.less.size,
			OnClick = function()
				set(value - STEP)
			end,
			Parent = row,
		})
		UI.button({
			Name = "More",
			Text = "+",
			TextSize = 40,
			Position = at.more.at,
			Size = at.more.size,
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

local function buildToggles(menu: any, area: Frame, places: Places): { Toggle }
	local toggles = {}
	local at = places.toggle
	for i, entry in TOGGLES do
		local position = UDim2.fromOffset(0, (#VOLUMES + i - 1) * places.row.step)
		local row = UI.panel({ Name = entry.key, Position = position, Size = UDim2.fromOffset(places.row.width, places.row.height), Parent = area })
		UI.label({
			Text = entry.title,
			TextSize = at.titleText,
			Role = "title",
			Align = "Left",
			Position = at.title.at,
			Size = at.title.size,
			Parent = row,
		})
		local toggle: Toggle
		local button, label = UI.button({
			TextSize = 32,
			Position = at.button.at,
			Size = at.button.size,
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
local function buildTraining(menu: any, area: Frame, places: Places)
	local handheld = Screen.handheld() -- shares its row with the screen button
	local at = if handheld then places.trainingShared else places.training
	local button, label
	button, label = UI.button({
		Name = "Training",
		Text = if handheld then "TUTORIAL" else "PLAY THE TUTORIAL",
		TextSize = 32,
		Position = at.at,
		Size = at.size,
		OnClick = function()
			menu.act({ button = button, label = label, name = "Training", quiet = true })
		end,
		Parent = area,
	})
end

-- phones and tablets: hold the game upright or on its side. client/ScreenChoice turns the screen when it is saved
local function buildScreen(menu: any, area: Frame, places: Places): (any) -> ()
	if not Screen.handheld() then
		return function() end
	end
	local button, label
	button, label = UI.button({
		Name = "Screen",
		Variant = "teal",
		TextSize = 30,
		Position = places.screen.at,
		Size = places.screen.size,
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

local function buildCodes(menu: any, area: Frame, places: Places)
	local panel = UI.panel({
		Name = "Codes",
		Color = (UI.themeOf(area) :: UI.Theme).card2,
		Position = places.codes.at,
		Size = places.codes.size,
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
	local input = buildBox(panel, "TYPE A CODE", { Position = places.input.at, Size = places.input.size })
	local redeem, label
	local function send()
		if string.gsub(input.Text, "%s", "") == "" then
			UI.toast("TYPE A CODE FIRST", "info")
			return
		end
		menu.act({
			button = redeem,
			label = label,
			name = "RedeemCode",
			data = { code = string.sub(input.Text, 1, 40) },
			sound = "Purchase",
			done = function()
				if input.Parent then
					input.Text = ""
				end
			end,
		})
	end
	redeem, label = UI.button({
		Text = "REDEEM",
		TextSize = 32,
		Position = places.redeem.at,
		Size = places.redeem.size,
		OnClick = send,
		Parent = panel,
	})
	input.FocusLost:Connect(function(enter: boolean)
		if enter then
			send()
		end
	end)
end

local function buildAdmin(menu: any, area: Frame, places: Places)
	local panel = UI.panel({ Name = "Admin", Position = places.admin.at, Size = places.admin.size, Color = UI.tint(C.Pink), Parent = area })
	local command = places.command
	UI.label({
		Text = "ADMIN",
		TextSize = 28,
		Role = "title",
		Align = "Left",
		Position = places.adminTitle.at,
		Size = places.adminTitle.size,
		Parent = panel,
	})
	local number = buildBox(panel, "NUMBER", { Position = places.number.at, Size = places.number.size })
	local trial = Players.LocalPlayer:GetAttribute("Trial") == true -- here as a new player right now
	local commands = {
		{ text = "+ COINS", command = "Coins", arg = "amount", usual = 10000 },
		{ text = "SET PLANET", command = "SetLevel", arg = "level", usual = Worlds.COUNT },
		{ text = "UNLOCK ALL", command = "UnlockAll" },
		{ text = "STARTER SHOW", command = "PackShow" }, -- plays the show of the starter pack again, gives nothing
		{ text = if trial then "MY SAVE" else "PLAY AS NEW", command = "NewPlayer", variant = "teal" }, -- a visit as a new player, and back. The save is safe
		{ text = "TEST POWER", command = "TestPower", top = true }, -- as strong as every planet asks for, to try them all
	} :: { { text: string, command: string, arg: string?, usual: number?, variant: string?, top: boolean? } }
	for i, entry in commands do
		local x, y = command.at.X + (i - 1) % 3 * command.step.X, command.at.Y + (i - 1) // 3 * command.step.Y
		local button, label
		button, label = UI.button({
			Text = entry.text,
			Variant = entry.variant or "plain",
			TextSize = 26,
			Position = if entry.top then places.top.at else UDim2.fromOffset(x, y),
			Size = if entry.top then places.top.size else UDim2.fromOffset(command.size.X, command.size.Y),
			OnClick = function()
				local args = {}
				if entry.arg then
					args[entry.arg] = math.floor(tonumber(number.Text) or entry.usual :: number)
				end
				menu.act({ button = button, label = label, name = "Admin", data = { command = entry.command, args = args }, sound = "Coins" })
			end,
			Parent = panel,
		})
	end
end

function Page.build(menu: any, area: Frame): any
	local admin = Players.LocalPlayer:GetAttribute("Admin") == true
	local places = if menu.upright() then tall(area, admin) else wide()
	local volumes = buildVolumes(menu, area, places)
	local toggles = buildToggles(menu, area, places)
	buildTraining(menu, area, places)
	local showScreen = buildScreen(menu, area, places)
	buildCodes(menu, area, places)
	if admin then
		buildAdmin(menu, area, places)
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
