--!strict
-- What you see while walking around the hub: wallet and next goal, account level, the column of menu buttons, the starter offer
-- and one thing at the bottom: PLAY and PLAY WITH FRIENDS, the countdown to a flight, how the pads work, or the pad you stand on.
-- Hidden during a run (State.run or the RunId attribute). PLAY and the portal do the same: the server counts down from 5
-- (attributes FlyAt, FlyLevel, FlyPortal on the player). Bus "FlyCount" tells the portal which number to show, "PadCount" is the same for
-- the pad you stand on. client/Sound plays the countdown from both.
-- Controller: Y = play, start now or pick a planet, X = play with friends, B = leave, L1 = settings, D-pad down = invite friends, D-pad = planet on a pad.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Bus = require(script.Parent.Bus)
local Cursor = require(script.Parent.Cursor)
local Input = require(script.Parent.Input)
local Joining = require(script.Parent.Joining)
local Menus = require(script.Parent.Menus)
local PlayPage = require(script.Parent.Menus.Play)
local Reveal = require(script.Parent.Reveal)
local State = require(script.Parent.State)
local Sticker = require(script.Parent.Sticker)
local UI = require(script.Parent.UI)
local Verdict = require(script.Parent.Verdict)
local Economy = require(ReplicatedStorage.Shared.Economy)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local Planets = require(ReplicatedStorage.Shared.Planets)
local Power = require(ReplicatedStorage.Shared.Power)
local Sectors = require(ReplicatedStorage.Shared.Sectors)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local Worlds = require(ReplicatedStorage.Shared.Worlds)
local Sea = require(game:GetService("ReplicatedFirst"):WaitForChild("First"):WaitForChild("Sea")) :: any

type Goal = { title: string, page: string, price: number }

local C = UI.Colors
local UserInputService = game:GetService("UserInputService")
local MIN_PARTY = 2
local CENTER = Vector2.new(0.5, 0.5)
local TICK = 0.2
local LEVEL_DELAY = 0.25 -- the server hears about the planet when the leader stops tapping
local OFFER_MAX_LEVEL = 15 -- account level up to which a player counts as new
local COLUMN = { -- two side by side, each in the colours of its menu
	{ page = "Store", icon = "shop" },
	{ page = "Rewards", icon = "gift" },
	{ page = "Heroes", icon = "person" },
	{ page = "Quests", icon = "trophy" },
	{ page = "Weapons", icon = "gun" },
	{ page = "Pass", icon = "crown" },
	{ page = "Perks", icon = "flask" },
	{ page = "Index", icon = "book" },
}
local COLUMN_STEP = Vector2.new(88, 82)
-- hidden for now: every page has a shop or a character in the hub that opens it by walking up
local SHOW_COLUMN = false
local BADGED = { "Rewards", "Quests", "Pass", "Index" }

local HubHud = {}

local player = Players.LocalPlayer
local root: Frame
local menuSeen = 0 -- os.clock() when a menu was last open
local wasReading = false

-- the pad button that does the same, on its corner
local function padKey(parent: Instance, key: Enum.KeyCode)
	Input.chip(parent, key, { Position = UDim2.new(1, -6, 0, 4) })
end

-- WALLET, GOAL AND LEVEL --------------------------------------------------------------------------------------------

local walletPill: Frame
local walletLabel: TextLabel
local column: Frame -- the menu buttons
local columnDown = 0
local boost: Frame
local walletShown = -1
local inviteButton: TextButton
local showSticker: (Sticker.News?) -> ()
local goalButton: TextButton
local goalBar: UI.Bar
local goal: Goal? = nil
local levelLabel: TextLabel
local levelBar: UI.Bar
local rankLabel: TextLabel
local levelPill: Frame
local shownLevel = 0

local function pressGoal()
	if goal then
		UI.sound("Click")
		Menus.open(goal.page)
	end
end

local INVITE = Vector2.new(196, 42)

local function openInvite()
	Menus.open("Friends")
end

-- left of the coins: a friend with a plus. The sticker under it says what it pays
local function buildInvite()
	inviteButton = UI.button({
		Name = "InviteFriend",
		Theme = "Friends",
		Text = "INVITE FRIEND",
		Variant = "card", -- the friend is green
		TextSize = 25,
		AnchorPoint = Vector2.new(1, 0),
		Size = UDim2.fromOffset(INVITE.X, INVITE.Y),
		ZIndex = 3,
		OnClick = openInvite,
		Parent = root,
	})
	local word = inviteButton:FindFirstChild("Word") :: TextLabel
	word.Position, word.Size = UDim2.fromOffset(50, 0), UDim2.new(1, -58, 1, 0)
	UI.friend(inviteButton, 38, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 7, 0.5, 0) })
	Input.chip(inviteButton, Enum.KeyCode.DPadDown, { Position = UDim2.fromScale(0, 0) })
	showSticker = Sticker.stick(inviteButton, { Position = UDim2.new(0.36, 0, 1, 22) })
end

local function showInviteSticker(profile: any)
	local friends = profile.friends
	local prize = if profile.heroes[GameConfig.Invite.Hero] then "COINS" else "HERO"
	showSticker(if friends.claimed then nil else { text = if Menus.ready("Friends") > 0 then `GET {prize}!` else `FREE {prize}!`, menu = "Friends" })
end

local function buildWallet()
	local pill, label = UI.pill({
		Theme = "Coins",
		Icon = "coin",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -72, 0, 8),
		Size = UDim2.fromOffset(220, 42),
		TextSize = 30,
		OnPlus = function()
			Menus.open("Store", "coins")
		end,
		Parent = root,
	})
	walletPill, walletLabel = pill, label
	local settings = UI.iconButton({
		Name = "Settings",
		Theme = "Settings",
		Variant = "face",
		Icon = "gear",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -12, 0, 6),
		Size = UDim2.fromOffset(46, 46),
		ZIndex = 3, -- its sticker lies over the goal bar
		OnClick = function()
			Menus.open("Settings")
		end,
		Parent = root,
	})
	Input.chip(settings, Enum.KeyCode.ButtonL1, { Position = UDim2.fromScale(0, 1) })
	goalButton = UI.new("TextButton", {
		Name = "Goal",
		Text = "",
		BackgroundTransparency = 1,
		Selectable = false,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -12, 0, 62),
		Size = UDim2.fromOffset(340, 34),
		Parent = root,
	})
	goalBar = UI.bar({ Theme = "Level", Size = UDim2.fromScale(1, 1), Color = C.Teal, TextSize = 21, Value = 0, Parent = goalButton })
	Input.chip(goalButton, Enum.KeyCode.DPadUp, { Position = UDim2.new(0, -4, 0.5, 0) })
	goalButton.Activated:Connect(pressGoal)
	UI.reach(goalButton, pressGoal)
end

local function buildLevel()
	local pill, label = UI.pill({
		Theme = "Level",
		Position = UDim2.fromOffset(12, 8),
		Size = UDim2.fromOffset(88, 42),
		Color = UI.Themes.Level.face,
		TextSize = 28,
		ZIndex = 2,
		Parent = root,
	})
	levelPill, levelLabel = pill, label
	levelBar = UI.bar({ Theme = "Level", Position = UDim2.fromOffset(94, 15), Size = UDim2.fromOffset(200, 28), TextSize = 19, Value = 0, Parent = root })
	rankLabel = UI.label({
		TextSize = 24,
		Role = "title",
		Color = C.Yellow,
		Align = "Left",
		Position = UDim2.fromOffset(16, 54),
		Size = UDim2.fromOffset(280, 28),
		Parent = root,
	})
end

local function placeTop()
	local by, high, from = UI.topRow(root)
	local down = math.max(high - 8, 0) -- upright the level goes below Roblox's buttons, the wallet and the goal beside them
	levelPill.Position = UDim2.fromOffset(12 + by, 8 + down)
	levelBar.frame.Position = UDim2.fromOffset(94 + by, 15 + down)
	rankLabel.Position = UDim2.fromOffset(16 + by, 54 + down)
	columnDown = down
	if UI.isUpright() then
		local room = root.AbsoluteSize.X / UI.scaleOf(root) - from - 12 - 10
		walletPill.Size = UDim2.fromOffset(math.clamp(room - 60, 150, 220), 42)
		goalButton.Size = UDim2.fromOffset(math.clamp(room, 200, 340), 34)
		inviteButton.Position = UDim2.new(1, -12, 0, 108) -- no room beside the coins: under the goal
		boost.Position = UDim2.new(0.5, 0, 0, 158 + down)
	else
		walletPill.Size, goalButton.Size = UDim2.fromOffset(220, 42), UDim2.fromOffset(340, 34)
		inviteButton.Position = UDim2.new(1, -72 - 220 - 16, 0, 8)
		-- in the middle, or under the row where the invite button reaches that far
		local wide = root.AbsoluteSize.X / UI.scaleOf(root)
		boost.Position = UDim2.new(0.5, 0, 0, if wide / 2 - 308 - INVITE.X < 126 then 100 else 8)
	end
	local card = root:FindFirstChild("Offer") :: GuiObject?
	if card then
		card.Position = UDim2.new(1, -16, 0, if UI.isUpright() then 200 else 112) -- under the invite button and its sticker
	end
	if column.AnchorPoint.Y == 0 then
		column.Position = UDim2.fromOffset(14, 122 + down)
	end
end

local function showWallet(profile: any)
	local value = profile.coins
	if value ~= walletShown then
		if walletShown < 0 then
			walletLabel.Text = UI.number(value)
		else
			UI.countUp(walletLabel, value, { from = walletShown })
			UI.pop(walletLabel, 1.15)
		end
		walletShown = value
	end
end

local function showLevel(profile: any)
	local level, xp = profile.account.level, profile.account.xp
	if level ~= shownLevel then
		levelLabel.Text = `LV {level}`
		rankLabel.Text = Economy.rankTitle(level)
		if shownLevel > 0 then
			UI.pop(levelLabel, 1.3)
		end
		shownLevel = level
	end
	if level >= Economy.ACCOUNT_MAX then
		levelBar.set(1)
		levelBar.label.Text = "MAX LEVEL"
	else
		local need = Economy.accountNeed(level)
		levelBar.set(xp / need, 0.4)
		levelBar.label.Text = `{UI.number(xp)} / {UI.number(need)} XP`
	end
end

-- the cheapest gun or hero for coins that is still missing. After that the gun in your hands
local function nextGoal(profile: any): Goal?
	local best: Goal? = nil
	for _, shelf in
		{ { page = "Weapons", list = Weapons.guns :: any, owned = profile.guns }, { page = "Heroes", list = Weapons.heroes, owned = profile.heroes } }
	do
		for _, item in shelf.list do
			if item.coins > 0 and not shelf.owned[item.id] and (not best or item.coins < best.price) then
				best = { title = item.title, page = shelf.page, price = item.coins }
			end
		end
	end
	if best then
		return best
	end
	local level = profile.guns[profile.gun] or 1
	if level < Weapons.GUN_LEVELS then
		return {
			title = `{Weapons.gunById[profile.gun].title} LV {level + 1}`,
			page = "Weapons",
			price = Weapons.gunUpgradeCost(Weapons.gunById[profile.gun], level),
		}
	end
	return nil
end

local function showGoal(profile: any)
	goal = nextGoal(profile)
	local g = goal
	goalButton.Visible = g ~= nil
	if g then
		local have = profile.coins
		goalBar.set(have / g.price, 0.4)
		goalBar.color(if have >= g.price then C.Orange else C.Teal)
		goalBar.label.Text = if have >= g.price then `GET {g.title} NOW!` else `NEXT: {g.title} {UI.number(have)}/{UI.number(g.price)}`
	end
end

-- MENU BUTTONS ------------------------------------------------------------------------------------------------------

local badges: { [string]: (string?) -> () } = {}

local function buildColumn()
	column = UI.new("Frame", {
		Name = "Column",
		Visible = SHOW_COLUMN,
		AnchorPoint = Vector2.new(0, 0.5),
		Position = UDim2.new(0, 14, 0.5, 38),
		Size = UDim2.fromOffset(62 + COLUMN_STEP.X, 62 + COLUMN_STEP.Y * (#COLUMN / 2 - 1)),
		BackgroundTransparency = 1,
		Parent = root,
	})
	local cells: { TextButton } = {}
	for i, entry in COLUMN do
		local button = UI.iconButton({
			Name = entry.page,
			Icon = entry.icon,
			Text = string.upper(entry.page),
			Theme = entry.page,
			Variant = "face",
			Position = UDim2.fromOffset((i - 1) % 2 * COLUMN_STEP.X, (i - 1) // 2 * COLUMN_STEP.Y),
			Size = UDim2.fromOffset(62, 62),
			OnClick = function()
				Menus.open(entry.page)
			end,
			Parent = column,
		})
		cells[i] = button
		if table.find(BADGED, entry.page) then
			badges[entry.page] = UI.badge(button)
		end
	end
	-- on a phone the movement stick owns the lower left corner: four wide under the level bar instead of two wide at the side
	local function arrange()
		local touch = UserInputService.PreferredInput == Enum.PreferredInput.Touch
		local across = if touch then 4 else 2
		local down = math.ceil(#COLUMN / across)
		column.AnchorPoint = Vector2.new(0, if touch then 0 else 0.5)
		column.Position = if touch then UDim2.fromOffset(14, 122 + columnDown) else UDim2.new(0, 14, 0.5, 38)
		column.Size = UDim2.fromOffset(62 + COLUMN_STEP.X * (across - 1), 62 + COLUMN_STEP.Y * (down - 1))
		for i, button in cells do
			button.Position = UDim2.fromOffset((i - 1) % across * COLUMN_STEP.X, (i - 1) // across * COLUMN_STEP.Y)
		end
	end
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(arrange)
	arrange()
end

local function showBadges()
	for name, set in badges do
		local count = Menus.ready(name)
		set(if count == 0 then nil elseif name == "Rewards" then "!" else tostring(count))
	end
end

-- PLAY AND PLAY WITH FRIENDS ----------------------------------------------------------------------------------------

type Friends = { panel: Frame, invite: TextButton, ok: TextButton }

local GUIDE_RANGE = 24 -- walk this far from every pad and the card is gone
local BOTTOM = UDim2.new(0.5, 0, 1, -18)
local BOTTOM_UPRIGHT = UDim2.new(0.5, 0, 1, -196) -- over the thumbs: the screen is too narrow to fit between them
local BOTTOM_TABLET = UDim2.new(0.5, 0, 1, -262) -- its jump button is bigger
local AT_BOTTOM = { "PlayButtons", "Friends", "Flight", "PadBar" }
local buttons: Frame
local play: TextButton
local playLabel: TextLabel
local friends: TextButton
local friendsLabel: TextLabel
local guide: Friends
local guiding = false

local function pressPlay()
	Menus.act({ button = play, label = playLabel, name = "PlaySolo", quiet = true, quick = true })
end

local function showInvite()
	guide.invite.Visible = false
	task.spawn(function()
		guide.invite.Visible = PlayPage.canInvite()
	end)
end

local function pressFriends()
	Menus.act({
		button = friends,
		label = friendsLabel,
		name = "FindPad",
		quiet = true,
		quick = true,
		done = function()
			guiding = true
			guide.panel.Visible = true
			showInvite()
			UI.sound("Open")
			UI.popIn(guide.panel, 0.7)
		end,
	})
end

local function closeGuide()
	guiding = false
	UI.sound("Close")
end

local function buildPlay()
	buttons = UI.new("Frame", {
		Name = "PlayButtons",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = BOTTOM,
		Size = UDim2.fromOffset(606, 96),
		BackgroundTransparency = 1,
		Parent = root,
	})
	play, playLabel = UI.button({
		Name = "Play",
		Text = "PLAY",
		Variant = "yellow",
		TextSize = 62,
		Size = UDim2.fromOffset(280, 96),
		OnClick = pressPlay,
		Parent = buttons,
	})
	padKey(play, Enum.KeyCode.ButtonY) -- Y
	friends, friendsLabel = UI.button({
		Name = "Friends",
		Text = "PLAY WITH FRIENDS",
		Variant = "pink",
		TextSize = 40,
		Position = UDim2.fromOffset(296, 0),
		Size = UDim2.fromOffset(310, 96),
		OnClick = pressFriends,
		Parent = buttons,
	})
	padKey(friends, Enum.KeyCode.ButtonX) -- X
end

local function buildGuide()
	local panel = UI.panel({
		Name = "Friends",
		Theme = "Pad",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = BOTTOM,
		Size = UDim2.fromOffset(600, 150),
		Visible = false,
		Parent = root,
	})
	UI.label({
		Text = "STEP ON THE PINK PAD WITH A FRIEND!",
		TextSize = 34,
		Role = "title",
		Position = UDim2.fromOffset(20, 14),
		Size = UDim2.fromOffset(560, 48),
		Parent = panel,
	})
	local invite = UI.button({
		Text = "INVITE",
		Variant = "teal",
		TextSize = 36,
		Position = UDim2.fromOffset(20, 76),
		Size = UDim2.fromOffset(272, 60),
		OnClick = function()
			task.spawn(PlayPage.invite)
		end,
		Parent = panel,
	})
	local ok = UI.button({
		Text = "OK",
		Variant = "plain",
		TextSize = 36,
		Sound = "Close",
		Position = UDim2.fromOffset(308, 76),
		Size = UDim2.fromOffset(272, 60),
		OnClick = function()
			guiding = false
		end,
		Parent = panel,
	})
	padKey(ok, Enum.KeyCode.ButtonB)
	padKey(invite, Enum.KeyCode.ButtonX)
	guide = { panel = panel, invite = invite, ok = ok }
end

local function nearPads(): boolean
	local character = player.Character
	local body = character and character:FindFirstChild("HumanoidRootPart")
	if not body or not body:IsA("BasePart") then
		return false
	end
	for _, at in HubLayout.pads do
		if Vector2.new(body.Position.X - at.x, body.Position.Z - at.z).Magnitude < GUIDE_RANGE then
			return true
		end
	end
	return false
end

-- THE COUNTDOWN TO A FLIGHT -----------------------------------------------------------------------------------------

type Trip = {
	panel: Frame,
	title: TextLabel,
	line: TextLabel,
	verdict: Verdict.Chip,
	planets: TextButton,
	stay: TextButton,
	stayLabel: TextLabel,
	solo: TextButton,
	join: TextButton,
}

local trip: Trip
local flyAt: number? = nil -- server time of the start
local shownCount: number? = nil

local TRIP, TRIP_CHOICE = 236, 310 -- height of the countdown, without and with SOLO and JOIN
local HELD = 100 -- a countdown this long stands still: the server waits for a press

local function waitingFor(): boolean
	return player:GetAttribute("JoinRun") ~= nil
end

local function stayHere()
	task.spawn(function()
		local ok, message = Menus.invoke(if waitingFor() then "JoinCancel" else "PlayStop")
		if not ok then
			UI.toast(message, "bad")
		end
	end)
end

local function pickPlanet()
	Menus.open("Play") -- an open menu calls the flight off, see tick()
end

local function playNow()
	task.spawn(function()
		Menus.invoke("PlayNow")
	end)
end

local function joinThem()
	local level = player:GetAttribute("FlyLevel")
	task.spawn(function()
		local ok, message = Menus.invoke("Join", { level = level })
		if not ok and message ~= "" then
			UI.toast(message, "bad")
			UI.sound("Error")
		end
	end)
end

local function buildTrip()
	local panel = UI.panel({
		Name = "Flight",
		Theme = "Play",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = BOTTOM,
		Size = UDim2.fromOffset(600, 236),
		Visible = false,
		Parent = root,
	})
	local planets = UI.button({
		Text = "PLANETS",
		Variant = "teal",
		TextSize = 34,
		Position = UDim2.fromOffset(20, 162),
		Size = UDim2.fromOffset(272, 60),
		OnClick = pickPlanet,
		Parent = panel,
	})
	padKey(planets, Enum.KeyCode.ButtonY) -- Y
	local stay, stayLabel = UI.button({
		Variant = "red",
		TextSize = 36,
		Position = UDim2.fromOffset(308, 162),
		Size = UDim2.fromOffset(272, 60),
		OnClick = stayHere,
		Parent = panel,
	})
	padKey(stay, Enum.KeyCode.ButtonB)
	local solo = UI.button({
		Text = "SOLO",
		Variant = "green",
		TextSize = 40,
		Position = UDim2.fromOffset(20, 162),
		Size = UDim2.fromOffset(272, 62),
		Visible = false,
		OnClick = playNow,
		Parent = panel,
	})
	padKey(solo, Enum.KeyCode.ButtonL1)
	local join = UI.button({
		Text = "JOIN",
		Variant = "teal",
		TextSize = 40,
		Position = UDim2.fromOffset(308, 162),
		Size = UDim2.fromOffset(272, 62),
		Visible = false,
		OnClick = joinThem,
		Parent = panel,
	})
	padKey(join, Enum.KeyCode.ButtonX)
	trip = {
		solo = solo,
		join = join,
		panel = panel,
		title = UI.label({ TextSize = 64, Role = "title", Position = UDim2.fromOffset(20, 8), Size = UDim2.fromOffset(560, 70), Parent = panel }),
		line = UI.label({
			TextSize = 24,
			Role = "title",
			Tone = "strong",
			Position = UDim2.fromOffset(20, 80),
			Size = UDim2.fromOffset(560, 32),
			Parent = panel,
		}),
		verdict = Verdict.chip({ Position = UDim2.fromOffset(20, 116), Size = UDim2.fromOffset(560, 36), Parent = panel }, 28),
		planets = planets,
		stay = stay,
		stayLabel = stayLabel,
	}
end

local function showCount()
	local at = flyAt
	local left = if at then math.max(math.ceil(at - Menus.now()), 0) else nil
	if left and left > HELD then
		left = nil -- held: nothing counts
	end
	if left == shownCount then
		return
	end
	shownCount = left
	Bus.fire("FlyCount", left)
	if left then
		trip.title.Text = if left > 0 then `FLYING IN {left}` else "HERE WE GO!"
		trip.planets.Visible = left > 0
		trip.stay.Visible = left > 0
	end
end

-- the server only counts down planets this player may start, so "too dangerous" cannot stand here
local function showVerdict(index: number, profile: any)
	local have, need = Power.ofProfile(profile), Power.need(index)
	local band = Power.band(have, need)
	if player:GetAttribute("TestPower") == true then
		band = "ready"
	elseif band == "danger" then
		band = "unsafe" -- a saved planet, which can always be gone on with
	end
	trip.verdict.set(band, `{Power.looks[band].title}  -  YOUR POWER {UI.number(have)}, NEEDS {UI.number(need)}`)
end

local function tripLines()
	local level, walking = player:GetAttribute("FlyLevel"), player:GetAttribute("FlyPortal") == true
	local index = if typeof(level) == "number" then level else 1
	local planet = Worlds.level(index).title
	local profile = State.profile
	trip.verdict.frame.Visible = profile ~= nil
	if profile then
		local save = profile.saves[tostring(index)]
		planet ..= if save then `  -  BACK TO SECTOR {Sectors.shown(index, save.sector)}` else ""
		showVerdict(index, profile)
	end
	trip.line.Text = if walking then `{planet}  -  WALK OUT TO CANCEL` else planet
	trip.stayLabel.Text = if walking then "LEAVE" else "CANCEL"
end

-- SERVER BOOST ------------------------------------------------------------------------------------------------------

local boostLabel: TextLabel

local function buildBoost()
	boost, boostLabel = UI.pill({
		Name = "Boost",
		Icon = "coin",
		Color = C.Orange,
		TextSize = 24,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 8),
		Size = UDim2.fromOffset(220, 40),
		Visible = false,
		Parent = root,
	})
end

local function showBoost()
	local ends = workspace:GetAttribute("BoostUntil")
	local left = if typeof(ends) == "number" then ends - Menus.now() else 0
	boost.Visible = left > 0
	if left > 0 then
		boostLabel.Text = `2X COINS {UI.time(left)}`
	end
end

-- STARTER OFFER -----------------------------------------------------------------------------------------------------

local offer: Frame? = nil

-- after the first run, for new players who can still use the gun in it
local function offerFits(profile: any): boolean
	return not profile.starterPack
		and profile.stats.runs > 0
		and profile.account.level <= OFFER_MAX_LEVEL
		and not profile.guns.GunScatter
		and Menus.onSale("STARTER_PACK")
end

local function buildOffer(profile: any): Frame
	local product = Economy.PRODUCTS.STARTER_PACK
	local card = UI.panel({
		Name = "Offer",
		Color = UI.shade(C.Orange, 0.8),
		Texture = true,
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -16, 0, 112),
		Size = UDim2.fromOffset(286, 190),
		Parent = root,
	})
	UI.label({ Text = product.title, TextSize = 30, Role = "title", Position = UDim2.fromOffset(10, 6), Size = UDim2.fromOffset(266, 34), Parent = card })
	UI.rays(card, C.White, 110, { Position = UDim2.fromOffset(62, 78), ImageTransparency = 0.5 })
	UI.viewport({ Model = "GunScatter", Position = UDim2.fromOffset(12, 34), Size = UDim2.fromOffset(100, 88), Parent = card })
	Menus.rewardRow(card, Economy.scaled(product.reward :: Economy.Reward, profile.unlocked), 22, {
		Vertical = true,
		Position = UDim2.fromOffset(116, 40),
		Size = UDim2.fromOffset(162, 90),
	})
	local button, label
	button, label = UI.button({
		Variant = "teal",
		TextSize = 28,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 1, -16),
		Size = UDim2.fromOffset(200, 48),
		OnClick = function()
			Menus.buy(button, label, "STARTER_PACK")
		end,
		Parent = card,
	})
	Menus.price("STARTER_PACK", function(text: string)
		label.Text = `GET IT  {text}`
	end)
	UI.popIn(card)
	return card
end

local function showOffer(profile: any)
	local fits = offerFits(profile)
	if fits and not offer then
		offer = buildOffer(profile)
	elseif not fits and offer then
		offer:Destroy()
		offer = nil
	end
end

-- PARTY PAD ---------------------------------------------------------------------------------------------------------

type PadBar = {
	panel: Frame,
	clock: TextLabel,
	title: TextLabel,
	line: TextLabel,
	left: TextButton,
	right: TextButton,
	start: TextButton,
	startLabel: TextLabel,
	leave: TextButton,
	leaveLabel: TextLabel,
	invite: TextButton,
	solo: TextButton,
}
local bar: PadBar
local pad: Instance? = nil
local wanted: number? = nil -- the planet the leader is tapping towards
local taps = 0

local function number(on: Instance, name: string): number
	local value = on:GetAttribute(name)
	return if typeof(value) == "number" then value else 0
end

local function isLeader(): boolean
	return pad ~= nil and pad:GetAttribute("Leader") == player.UserId
end

local function startPad()
	Menus.act({ button = bar.start, label = bar.startLabel, name = "PadStart", quiet = true, quick = true })
end

local function leavePad()
	Menus.act({ button = bar.leave, label = bar.leaveLabel, name = "PadLeave", quiet = true, quick = true })
end

local function listed(on: Instance, name: string): { string }
	local csv = on:GetAttribute(name)
	return if typeof(csv) == "string" and csv ~= "" then string.split(csv, ",") else {}
end

-- the two lines of the bar: where it goes, and what that means for you
local function padWords(on: Instance, index: number, alone: boolean): (string, string)
	if alone then
		return "WAITING FOR FRIENDS", "THE FLIGHT NEEDS 2 PLAYERS"
	end
	local planet = Worlds.level(index).title
	local boss = Players:GetPlayerByUserId(number(on, "Leader"))
	local name = if boss then string.upper(boss.DisplayName) else "THE LEADER"
	local guests = listed(on, "Guests")
	if table.find(guests, tostring(player.UserId)) then
		return `{name} TAKES YOU TO {planet}`, "YOU GET HELPER POWER!"
	end
	local line = if index == number(on, "Best")
		then "BEST FOR EVERYONE"
		elseif isLeader() then if #guests > 0 then "NEW FRIENDS GET HELPER POWER" else "PICK A PLANET"
		else `{name} PICKS THE PLANET`
	local have = number(on, "Power") -- the strongest on the pad counts
	if have > 0 then
		line = `{Power.looks[Power.band(have, Power.need(index))].title}  -  {line}`
	end
	return `{index}  {planet}`, line
end

-- one thing at a time: the flight, the pad under your feet, how pads work, or the two buttons
local function showBottom()
	local busy = flyAt ~= nil or waitingFor()
	trip.panel.Visible = busy
	bar.panel.Visible = not busy and pad ~= nil
	guide.panel.Visible = not busy and pad == nil and guiding
	buttons.Visible = not busy and pad == nil and not guiding
end

-- SOLO and JOIN stand in the countdown while the planet has a game with room. Also the words while a joiner is held
local function showChoice()
	if waitingFor() then
		local name = player:GetAttribute("JoinName")
		local when = player:GetAttribute("JoinWhen")
		trip.title.Text = `JOINING {string.upper(tostring(name or "THE CREW"))}`
		trip.line.Text = if when == "cards"
			then "THEY ARE PICKING CARDS. ONE MOMENT!"
			elseif when == "sector" then "THEY ARE AT THE GATE. ONE MOMENT!"
			else "THEY ARE FINISHING. ONE MOMENT!"
		trip.verdict.frame.Visible = false
		trip.solo.Visible, trip.join.Visible, trip.planets.Visible = false, false, false
		trip.stay.Visible = true
		trip.stayLabel.Text = "CANCEL"
		trip.panel.Size = UDim2.fromOffset(600, TRIP)
		trip.stay.Position = UDim2.fromOffset(164, 162)
		return
	end
	local at, level = flyAt, player:GetAttribute("FlyLevel")
	if not at or typeof(level) ~= "number" then
		return
	end
	local held = at - Menus.now() > HELD
	local game = if player:GetAttribute("FlySolo") then nil else Joining.pick(level)
	local choice = (held or game ~= nil) and (held or at > Menus.now())
	trip.solo.Visible = choice
	trip.join.Visible = choice and game ~= nil
	trip.panel.Size = UDim2.fromOffset(600, if choice then TRIP_CHOICE else TRIP)
	local row = if choice then 236 else 162
	trip.planets.Position = UDim2.fromOffset(20, row)
	trip.stay.Position = UDim2.fromOffset(308, row)
	if held then
		trip.title.Text = "PICK ONE"
		trip.planets.Visible, trip.stay.Visible = true, true
	end
	if game then
		trip.line.Text = `{Worlds.level(level).title}  -  {game.players} PLAYING, HELP {string.upper(game.name)}`
	else
		tripLines()
	end
end

local function onFlight()
	local at = player:GetAttribute("FlyAt")
	local before = flyAt
	flyAt = if typeof(at) == "number" then at else nil
	if flyAt then
		guiding = false
		tripLines()
		if not before then
			Bus.fire("PlayPressed")
			UI.popIn(trip.panel, 0.7)
			trip.panel.Visible = true
		end
	end
	showCount()
	showChoice()
	showBottom()
end

local function showPad()
	local on = pad
	if not on then
		return
	end
	local alone = #listed(on, "Players") < MIN_PARTY
	local leads = isLeader() and not alone
	local index = math.max(wanted or number(on, "Level"), 1)
	bar.title.Text, bar.line.Text = padWords(on, index, alone)
	bar.left.Visible = leads
	bar.right.Visible = leads
	bar.start.Visible = leads
	bar.leave.Visible = not alone
	bar.invite.Visible = alone
	bar.solo.Visible = alone
	bar.leave.Position = UDim2.fromOffset(if leads then 20 else 200, 104)
	if State.profile then
		UI.setEnabled(bar.left, index > 1)
		UI.setEnabled(bar.right, index < Planets.open(State.profile))
	end
end

local function turnLevel(by: number)
	local on, profile = pad, State.profile
	if not on or not profile or not isLeader() then
		return
	end
	local now = math.max(wanted or number(on, "Level"), 1)
	local target = math.clamp(now + by, 1, Planets.open(profile))
	if target == now then
		return
	end
	wanted = target
	taps += 1
	local mine = taps
	showPad()
	task.delay(LEVEL_DELAY, function()
		if mine ~= taps or pad ~= on then
			return
		end
		local ok, message = Menus.invoke("PadLevel", { level = target })
		if not ok then
			UI.toast(message, "bad")
		end
		if mine == taps then
			wanted = nil
			showPad()
		end
	end)
end

local function buildPadBar()
	local panel = UI.panel({
		Name = "PadBar",
		Theme = "Pad",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -18),
		Size = UDim2.fromOffset(600, 172),
		Visible = false,
		Parent = root,
	})
	local _, clock = UI.pill({
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0),
		Size = UDim2.fromOffset(190, 42),
		Color = C.Orange,
		TextSize = 28,
		ZIndex = 5,
		Parent = panel,
	})
	local function arrow(text: string, x: number, by: number): TextButton
		return (
			UI.button({
				Name = text,
				Text = text,
				Variant = "plain",
				TextSize = 40,
				Position = UDim2.fromOffset(x, 32),
				Size = UDim2.fromOffset(62, 62),
				OnClick = function()
					turnLevel(by)
				end,
				Parent = panel,
			})
		)
	end
	local start, startLabel = UI.button({
		Text = "GO!",
		TextSize = 38,
		Position = UDim2.fromOffset(236, 104),
		Size = UDim2.fromOffset(344, 56),
		OnClick = startPad,
		Parent = panel,
	})
	local leave, leaveLabel = UI.button({
		Text = "LEAVE",
		Variant = "orange",
		TextSize = 32,
		Position = UDim2.fromOffset(20, 104),
		Size = UDim2.fromOffset(200, 56),
		OnClick = leavePad,
		Parent = panel,
	})
	local invite = UI.button({
		Text = "INVITE",
		Variant = "teal",
		TextSize = 36,
		Position = UDim2.fromOffset(20, 104),
		Size = UDim2.fromOffset(272, 56),
		OnClick = function()
			task.spawn(PlayPage.invite)
		end,
		Parent = panel,
	})
	local solo = UI.button({
		Text = "PLAY SOLO",
		TextSize = 36,
		Position = UDim2.fromOffset(308, 104),
		Size = UDim2.fromOffset(272, 56),
		OnClick = pressPlay,
		Parent = panel,
	})
	padKey(start, Enum.KeyCode.ButtonY)
	padKey(solo, Enum.KeyCode.ButtonY)
	padKey(leave, Enum.KeyCode.ButtonB)
	padKey(invite, Enum.KeyCode.ButtonX)
	local left, right = arrow("<", 20, -1), arrow(">", 518, 1)
	Input.chip(left, Enum.KeyCode.DPadLeft, { Position = UDim2.fromOffset(4, 4) })
	Input.chip(right, Enum.KeyCode.DPadRight, { Position = UDim2.new(1, -4, 0, 4) })
	bar = {
		panel = panel,
		clock = clock,
		title = UI.label({ TextSize = 36, Role = "title", Position = UDim2.fromOffset(92, 28), Size = UDim2.fromOffset(416, 42), Parent = panel }),
		line = UI.label({ TextSize = 22, Tone = "soft", Position = UDim2.fromOffset(92, 70), Size = UDim2.fromOffset(416, 24), Parent = panel }),
		left = left,
		right = right,
		start = start,
		startLabel = startLabel,
		leave = leave,
		leaveLabel = leaveLabel,
		invite = invite,
		solo = solo,
	}
end

local function findPad(folder: Instance): Instance?
	local me = tostring(player.UserId)
	for _, model in folder:GetChildren() do
		local ids = model:GetAttribute("Players")
		if typeof(ids) == "string" and table.find(string.split(ids, ","), me) then
			return model
		end
	end
	return nil
end

local function onPads(folder: Instance)
	local found = findPad(folder)
	if found ~= pad then
		pad = found
		wanted = nil
		taps += 1
		if found then
			guiding = false
			UI.popIn(bar.panel, 0.7)
			UI.sound("Open")
		end
	end
	showPad()
	showBottom()
end

local function watchPads()
	local folder = workspace:WaitForChild("Hub"):WaitForChild("Pads")
	local function watch(model: Instance)
		model.AttributeChanged:Connect(function()
			onPads(folder)
		end)
	end
	folder.ChildAdded:Connect(watch)
	for _, model in folder:GetChildren() do
		watch(model)
	end
	onPads(folder)
end

local function showClock()
	local on = pad
	if on then
		local ends = number(on, "EndsAt")
		local left = math.max(math.ceil(ends - Menus.now()), 0)
		bar.clock.Text = if ends == 0 then `{#listed(on, "Players")} / {GameConfig.MaxParty}` elseif left > 0 then `STARTS IN {left}` else "HERE WE GO!"
	end
end

local padCount: number? = nil

-- seconds until the pad under your feet starts, for client/Sound. Goes on behind an open menu, the server counts there too
local function countPad()
	local ends = if pad then number(pad, "EndsAt") else 0
	local left = if ends > 0 then math.max(math.ceil(ends - Menus.now()), 0) else nil
	if left ~= padCount then
		padCount = left
		Bus.fire("PadCount", left)
	end
end

-- CONTROLLER --------------------------------------------------------------------------------------------------------

local pads: InputContext

local function buildPadKeys()
	pads = UI.new("InputContext", { Name = "Hub", Priority = 1500, Sink = false, Enabled = false })
	local K = Enum.KeyCode
	for key, fn in
		{
			[K.ButtonY] = function()
				if waitingFor() then
					return
				elseif flyAt then
					pickPlanet()
				elseif not pad or bar.solo.Visible then
					pressPlay()
				elseif isLeader() then
					startPad()
				end
			end,
			[K.ButtonX] = function()
				if trip.panel.Visible and trip.join.Visible then
					joinThem()
				elseif buttons.Visible then
					pressFriends()
				elseif (pad and bar.invite.Visible) or (guiding and guide.invite.Visible) then
					task.spawn(PlayPage.invite)
				end
			end,
			[K.ButtonL1] = function()
				if trip.panel.Visible and trip.solo.Visible then
					playNow()
					return
				end
				Menus.open("Settings")
			end,
			[K.DPadUp] = function()
				pressGoal()
			end,
			[K.DPadDown] = openInvite,
			[K.ButtonSelect] = function() -- a cursor for everything else
				if Cursor.on() then
					Cursor.hide("Hub")
				elseif os.clock() - Cursor.offAt > TICK * 2 then
					Cursor.show("Hub", if buttons.Visible then play else nil, function() end)
				end
			end,
			[K.ButtonB] = function()
				if Cursor.on() or os.clock() - Cursor.offAt < TICK * 2 then
					Cursor.hide("Hub")
				elseif flyAt or waitingFor() then
					stayHere()
				elseif pad then
					leavePad()
				elseif guiding then
					closeGuide()
				end
			end,
			[K.DPadLeft] = function()
				turnLevel(-1)
			end,
			[K.DPadRight] = function()
				turnLevel(1)
			end,
		} :: { [Enum.KeyCode]: () -> () }
	do
		local action = UI.new("InputAction", { Name = key.Name, Type = Enum.InputActionType.Bool, Parent = pads }, {
			UI.new("InputBinding", { KeyCode = key }),
		})
		action.Pressed:Connect(function()
			-- the press that closed a menu must not do a second thing here
			if root.Visible and not Menus.isOpen() and os.clock() - menuSeen > TICK * 2 then
				fn()
			end
		end)
	end
	pads.Parent = ReplicatedStorage
end

-- the cursor has no button of its own on the screen, so its sticker stands in the corner
local function buildCursorHint()
	local hint = UI.new("Frame", {
		Name = "CursorHint",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 14, 1, -14),
		Size = UDim2.fromOffset(170, 40),
		BackgroundTransparency = 1,
		Parent = root,
	})
	Input.chip(hint, Enum.KeyCode.ButtonSelect, { Position = UDim2.new(0, 20, 0.5, 0) })
	UI.label({
		Text = "CURSOR",
		TextSize = 24,
		Role = "title",
		Align = "Left",
		Position = UDim2.fromOffset(48, 0),
		Size = UDim2.fromOffset(120, 40),
		Parent = hint,
	})
	Input.onMode(function(mode)
		hint.Visible = mode == "Gamepad"
	end)
end

-- COME BACK TOMORROW ------------------------------------------------------------------------------------------------

local TOMORROW_AFTER = 8 * 60 -- seconds played today: a good stretch, but before most players leave
local SETTLE = 2 -- seconds in the hub first
local ranOnce = false -- a run came to its end since they joined
local hubSince = os.clock()
local tomorrowAsked = 0 -- day

local function standing(): boolean
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	return humanoid ~= nil and humanoid.FloorMaterial ~= Enum.Material.Air
end

-- once a day, never over anything else. Whoever came through the notification sees their reward instead
local function showTomorrow()
	local profile = State.profile
	local free = not (flyAt or waitingFor() or pad or guiding or Reveal.busy()) and os.clock() - hubSince > SETTLE and standing()
	if not profile or not free then
		return
	end
	if player:GetAttribute("OpenRewards") and profile.stats.runs > 0 then
		player:SetAttribute("OpenRewards", nil)
		Menus.open("Rewards")
		return
	end
	local today = Menus.today()
	if ranOnce and profile.tomorrow < today and tomorrowAsked < today and Menus.played() >= TOMORROW_AFTER then
		tomorrowAsked = today
		UI.deaf(0.6) -- nothing is pressed by accident
		Menus.open("Tomorrow")
		task.spawn(Menus.invoke, "TomorrowSeen")
	end
end

-- LIFE --------------------------------------------------------------------------------------------------------------

local function show()
	-- behind an open menu only the blurred hub is left
	-- the loading picture of big screens stands in the world (Sea.world): it hides nothing that lies on the screen
	local visible = State.run == nil and player:GetAttribute("RunId") == nil and not Menus.isOpen() and not Sea.world
	if root.Visible ~= visible then
		root.Visible = visible
		pads.Enabled = visible
		if not visible then
			Cursor.hide("Hub")
		end
	end
end

local function onProfile(profile: any)
	showWallet(profile)
	showLevel(profile)
	showGoal(profile)
	showOffer(profile)
	showBadges()
	showInviteSticker(profile)
	showPad()
end

local function placeBottom()
	local at = if not UI.isUpright() then BOTTOM elseif root.AbsoluteSize.X > 500 then BOTTOM_TABLET else BOTTOM_UPRIGHT
	for _, name in AT_BOTTOM do
		local thing = root:FindFirstChild(name) :: GuiObject?
		if thing and thing.Position ~= at then
			thing.Position = at
		end
	end
end

local function tick()
	placeTop()
	placeBottom()
	show()
	local reading = Menus.isOpen()
	if reading then
		if not wasReading and (flyAt or waitingFor()) then
			stayHere() -- nobody is sent off while they look at a menu
		end
		menuSeen = os.clock()
	end
	if not root.Visible then
		hubSince = os.clock()
	end
	wasReading = reading
	countPad()
	if root.Visible then
		if guiding and not nearPads() then
			guiding = false
		end
		showCount()
		showChoice()
		showBottom()
		showClock()
		showBoost()
		showTomorrow()
	end
end

-- a countdown is looked at right when its next number comes, so the beats are even
local function untilNext(): number
	local ends = flyAt or if pad then number(pad, "EndsAt") else 0
	local left = ends - Menus.now()
	return if left > 0 then math.min(TICK, left % 1 + 0.004) else TICK
end

function HubHud.init()
	root = UI.new("Frame", { Name = "Root", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Visible = false, Parent = UI.root("HubHud", 9) })
	buildWallet()
	buildInvite()
	buildLevel()
	buildColumn()
	buildPlay()
	buildGuide()
	buildTrip()
	buildBoost()
	buildPadBar()
	buildPadKeys()
	buildCursorHint()
	show()
	Bus.on("Profile", onProfile)
	if State.profile then
		onProfile(State.profile)
	end
	Bus.on("RunStart", function()
		ranOnce = true
		show()
	end)
	Bus.on("MenuShown", show)
	for _, name in { "FlyAt", "FlyLevel", "FlyPortal", "FlySolo", "JoinRun", "JoinWhen" } do
		player:GetAttributeChangedSignal(name):Connect(onFlight)
	end
	onFlight()
	player:GetAttributeChangedSignal("RunId"):Connect(show)
	task.spawn(watchPads)
	task.spawn(function()
		while true do
			tick()
			task.wait(untilNext())
		end
	end)
end

return HubHud
