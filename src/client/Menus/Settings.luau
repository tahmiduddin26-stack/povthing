--!strict
-- The SETTINGS page: music, sounds, screen shake, less flashing, codes, and test buttons for admins (the server checks them again).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(script.Parent.Parent.UI)
local Worlds = require(ReplicatedStorage.Shared.Worlds)

type Toggle = { key: string, flipped: boolean, button: TextButton, label: TextLabel }

local C = UI.Colors
local TOGGLES = {
	{ key = "music", title = "MUSIC" },
	{ key = "sfx", title = "SOUNDS" },
	{ key = "shake", title = "SCREEN SHAKE" },
	{ key = "flash", title = "LESS FLASHING", flipped = true }, -- saved as flash = true for normal
} :: { { key: string, title: string, flipped: boolean? } }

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

local function buildToggles(menu: any, area: Frame): { Toggle }
	local toggles = {}
	for i, entry in TOGGLES do
		local row = UI.panel({ Name = entry.key, Position = UDim2.fromOffset(0, (i - 1) * 96), Size = UDim2.fromOffset(500, 80), Parent = area })
		UI.label({
			Text = entry.title,
			TextSize = 32,
			Role = "title",
			Align = "Left",
			Position = UDim2.fromOffset(20, 0),
			Size = UDim2.fromOffset(290, 80),
			Parent = row,
		})
		local toggle: Toggle
		local button, label = UI.button({
			TextSize = 32,
			Position = UDim2.fromOffset(340, 12),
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
		{ text = "+ GEMS", command = "Gems", arg = "amount", usual = 1000 },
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
	local toggles = buildToggles(menu, area)
	buildCodes(menu, area)
	if Players.LocalPlayer:GetAttribute("Admin") == true then
		buildAdmin(menu, area)
	end
	return {
		first = toggles[1].button,
		refresh = function(profile: any)
			for _, toggle in toggles do
				local on = (profile.settings[toggle.key] ~= false) ~= toggle.flipped
				toggle.label.Text = if on then "ON" else "OFF"
				UI.setVariant(toggle.button, if on then "teal" else "gray")
			end
		end,
	}
end

return Page
