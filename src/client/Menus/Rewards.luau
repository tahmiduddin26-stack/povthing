--!strict
-- The REWARDS page: seven days of daily rewards on top, day 7 twice as wide, and six gifts for playing today along a line below.
-- Days and gifts are two kinds of card, and the plate behind a picture says what is inside: coins, gems or both.
-- A whole card is the button. What it says at the bottom is its state: CLAIM, the time that is left, CLAIMED or how many days to go.
-- A claim pays with a burst and coins that fly into the wallet, day 7 gets the big reveal.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Reveal = require(script.Parent.Parent.Reveal)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)

type State = "ready" | "done" | "soon" | "locked"
type Card = {
	button: TextButton,
	size: Vector2,
	base: string, -- the button's look while it waits
	art: ViewportFrame,
	plate: Frame, -- behind the picture, in the colour of the reward
	color: Color3,
	tick: Frame,
	strip: Frame, -- the word at the bottom lies on it
	word: TextLabel,
	row: Vector2, -- middle of the amounts
	rowSize: Vector2,
	number: number, -- text size of the amounts
	stacked: boolean, -- coins above gems
	reward: Frame?,
	state: State?,
}
type Look = { model: string, fill: number } -- fill: how much of the picture's place it takes

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local WIDTH, GAP = 1060, 10
local DAY, LAST = Vector2.new(123, 200), Vector2.new(262, 200)
local DAYS_TOP = 30
local LINE_TOP, LINE_HEIGHT, KNOB = 268, 12, 24
local GIFT, GIFTS_TOP = Vector2.new(168, 124), 292
local STRIP = 34
local PULSE = 1 -- seconds between two beats of a card that is ready
-- of the plates: gold stands out on blue, blue gems on pink
local COLORS = { coins = Color3.fromHex("3F9BFF"), gems = Color3.fromHex("FF6FB0"), both = Color3.fromHex("FFB52E") }

local DAY_LOOKS: { Look } = {
	{ model = "LootCoin", fill = 0.8 },
	{ model = "LootGemSmall", fill = 0.85 },
	{ model = "LootCoinPile", fill = 1 },
	{ model = "LootGemMedium", fill = 1 },
	{ model = "LootChestWood", fill = 1.1 },
	{ model = "LootGemLarge", fill = 1.15 },
	{ model = "LootChestCosmic", fill = 1.15 },
}
local GIFT_LOOKS: { Look } = {
	{ model = "LootGift", fill = 0.9 },
	{ model = "LootGemSmall", fill = 0.9 },
	{ model = "LootCoinPile", fill = 1 },
	{ model = "LootGemMedium", fill = 1 },
	{ model = "LootChestWood", fill = 1.1 },
	{ model = "LootChestGold", fill = 1.15 },
}

local Page = { title = "REWARDS" }

-- the day that can be claimed now (or nil), and how many days of this week are done
local function daily(menu: any, profile: any): (number?, number)
	local streak = Economy.nextStreak(profile.daily.streak, profile.daily.last, menu.today())
	if streak then
		local i = Economy.dailyIndex(math.max(streak, 1))
		return i, i - 1
	end
	return nil, Economy.dailyIndex(math.max(profile.daily.streak, 1))
end

function Page.ready(menu: any, profile: any): number
	local count = if daily(menu, profile) then 1 else 0
	local played = menu.played()
	for i, gift in Economy.GIFTS do
		if not profile.gifts.claimed[i] and played >= gift.minutes * 60 then
			count += 1
		end
	end
	return count
end

local function colorOf(reward: any): Color3
	return if reward.coins and reward.gems then COLORS.both elseif reward.gems then COLORS.gems else COLORS.coins
end

-- PARTS -------------------------------------------------------------------------------------------------------------

local function buildTick(parent: Instance, at: Vector2, size: number): Frame
	local tick = UI.new("Frame", {
		Name = "Tick",
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(at.X, at.Y),
		Size = UDim2.fromOffset(size, size),
		BackgroundColor3 = C.Green,
		BorderSizePixel = 0,
		Visible = false,
		ZIndex = 5,
		Parent = parent,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0) }), UI.stroke(4, UI.edge(parent)) })
	for _, line in { { 0.35, 0.58, 0.32, 45 }, { 0.58, 0.48, 0.56, -50 } } do
		UI.new("Frame", {
			AnchorPoint = CENTER,
			Position = UDim2.fromScale(line[1], line[2]),
			Size = UDim2.fromScale(line[3], 0.15),
			Rotation = line[4],
			BackgroundColor3 = C.White,
			BorderSizePixel = 0,
			Parent = tick,
		}, { UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0) }) })
	end
	return tick
end

type Place = {
	name: string,
	at: Vector2,
	size: Vector2,
	base: string,
	art: Vector2, -- middle of the picture and its plate
	artSize: number,
	plate: Vector2,
	tick: Vector2,
	row: Vector2,
	rowSize: Vector2,
	number: number,
	stacked: boolean,
	spin: boolean,
}

local function buildCard(menu: any, area: Frame, place: Place, look: Look, color: Color3, onClick: (Card) -> ()): Card
	local card: Card
	local size = place.size
	local button = UI.button({
		Name = place.name,
		Variant = place.base,
		Position = UDim2.fromOffset(place.at.X, place.at.Y),
		Size = UDim2.fromOffset(size.X, size.Y),
		OnClick = function()
			onClick(card)
		end,
		Parent = area,
	})
	local holder =
		UI.new("Frame", { Name = "Art", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ClipsDescendants = true, ZIndex = 2, Parent = button })
	local plate = UI.plate({
		Color = color,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(place.art.X, place.art.Y),
		Size = UDim2.fromOffset(place.plate.X, place.plate.Y),
		Parent = holder,
	})
	local big = place.artSize * look.fill
	local art, set = menu.model({
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(place.art.X, place.art.Y),
		Size = UDim2.fromOffset(big, big),
		Spin = place.spin,
		ZIndex = 2,
		Parent = holder,
	})
	set(look.model)
	UI.label({
		Text = place.name,
		TextSize = 24,
		Role = "title",
		Position = UDim2.fromOffset(6, 5),
		Size = UDim2.fromOffset(size.X - 12, 26),
		ZIndex = 4,
		Parent = button,
	})
	local strip = UI.new("Frame", {
		Name = "Strip",
		Position = UDim2.fromOffset(7, size.Y - STRIP - 7),
		Size = UDim2.fromOffset(size.X - 14, STRIP),
		BackgroundTransparency = 1,
		ZIndex = 4,
		Parent = button,
	})
	UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BorderSizePixel = 0,
		ClipsDescendants = true,
		Parent = strip,
	}, {
		UI.cut(12),
		UI.stroke(3, UI.edge(button)),
		UI.new(
			"Frame",
			{ Name = "Fill", Size = UDim2.fromScale(0, 1), BackgroundColor3 = UI.tint(C.Teal):Lerp(C.Teal, 0.5), BorderSizePixel = 0 },
			{ UI.cut(12) }
		),
	})
	card = {
		button = button,
		size = size,
		base = place.base,
		art = art,
		plate = plate,
		color = color,
		tick = buildTick(button, place.tick, 38),
		strip = strip,
		word = UI.label({ TextSize = 25, Role = "title", Position = UDim2.fromOffset(5, 0), Size = UDim2.new(1, -10, 1, 0), ZIndex = 2, Parent = strip }),
		row = place.row,
		rowSize = place.rowSize,
		number = place.number,
		stacked = place.stacked,
	}
	return card
end

local function setReward(menu: any, card: Card, reward: any)
	if card.reward then
		card.reward:Destroy()
	end
	card.reward = menu.rewardRow(card.button, reward, card.number, {
		Vertical = card.stacked,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(card.row.X, card.row.Y),
		Size = UDim2.fromOffset(card.rowSize.X, card.rowSize.Y),
	})
end

-- share: how far the bar behind the word is, only while it waits
local function paint(card: Card, state: State, word: string, share: number?)
	card.word.Text = word
	local box = card.strip:FindFirstChild("Box") :: Frame
	local fill = box:FindFirstChild("Fill") :: Frame
	fill.Visible = state == "soon" and (share or 0) > 0.02
	fill.Size = UDim2.fromScale(math.clamp(share or 0, 0, 1), 1)
	if card.state == state then
		return
	end
	local before = card.state
	card.state = state
	local theme = UI.themeOf(card.button) :: UI.Theme
	UI.setVariant(card.button, if state == "ready" then "yellow" elseif state == "done" then "done" else card.base)
	box.BackgroundColor3 = if state == "ready" then C.Green elseif state == "done" then UI.tint(C.Green) elseif state == "soon" then C.White else theme.plain
	card.word.TextColor3 = UI.tone(card.word, if state == "done" then "good" else "text")
	card.plate.BackgroundColor3 = if state == "ready" then C.White elseif state == "done" then UI.tint(card.color) else UI.plateColor(card.color)
	card.tick.Visible = state == "done"
	if before and state == "done" then
		UI.pop(card.tick, 1.8)
		UI.sound("Star")
	elseif before and state == "ready" then
		UI.pop(card.button, 1.12)
	end
end

local function line(area: Frame, y: number, align: string): TextLabel
	return UI.label({
		TextSize = 25,
		Role = "title",
		Align = align,
		Position = UDim2.fromOffset(if align == "Left" then 4 else WIDTH / 2, y),
		Size = UDim2.fromOffset(WIDTH / 2 - 4, 26),
		Parent = area,
	})
end

-- PAGE --------------------------------------------------------------------------------------------------------------

function Page.build(menu: any, area: Frame): any
	local profile: any = nil
	local days: { Card }, gifts: { Card }, knobs: { Frame } = {}, {}, {}
	local scaledFor = 0
	local streakWords, tomorrow = line(area, 0, "Left"), line(area, 0, "Right")
	local giftWords, nextGift = line(area, 236, "Left"), line(area, 236, "Right")
	giftWords.Text = "GIFTS FOR PLAYING TODAY"

	for i, reward in Economy.DAILY do
		local last = i == #Economy.DAILY
		local size = if last then LAST else DAY
		days[i] = buildCard(
			menu,
			area,
			{
				name = if last then `DAY {i}: THE BIG ONE!` else `DAY {i}`,
				at = Vector2.new((i - 1) * (DAY.X + GAP), DAYS_TOP),
				size = size,
				base = "card",
				art = Vector2.new(size.X / 2, 71),
				artSize = if last then 128 else 112,
				plate = Vector2.new(size.X - 18, 78),
				tick = Vector2.new(size.X - 26, 48),
				row = Vector2.new(size.X / 2, 135),
				rowSize = Vector2.new(size.X - 6, 50),
				number = 38,
				stacked = false,
				spin = last,
			},
			DAY_LOOKS[i],
			colorOf(reward),
			function(card)
				if card.state == "done" then
					UI.toast("YOU HAVE THIS ONE!", "info")
				elseif daily(menu, profile) ~= i then
					UI.toast("NOT YET. ONE REWARD A DAY!", "info")
				else
					menu.act({
						button = card.button,
						label = card.word,
						name = "ClaimDaily",
						sound = "Coins",
						quiet = true,
						pay = if last then nil else card.art,
						done = function(_, got)
							if last and got then
								Reveal.show({ title = `DAY {i} REWARD!`, color = C.Orange, parts = menu.rewardParts(got) })
							end
						end,
					})
				end
			end
		)
	end

	local bar = UI.bar({ Position = UDim2.fromOffset(0, LINE_TOP), Size = UDim2.fromOffset(WIDTH, LINE_HEIGHT), Color = C.Green, Value = 0, Parent = area })
	local step = (WIDTH - GIFT.X) / (#Economy.GIFTS - 1)
	for i, gift in Economy.GIFTS do
		local x = (i - 1) * step
		knobs[i] = UI.new("Frame", {
			Name = "Knob",
			AnchorPoint = CENTER,
			Position = UDim2.fromOffset(x + GIFT.X / 2, LINE_TOP + LINE_HEIGHT / 2),
			Size = UDim2.fromOffset(KNOB, KNOB),
			BorderSizePixel = 0,
			ZIndex = 3,
			Parent = area,
		}, { UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0) }), UI.stroke(4, UI.edge(area)) })
		gifts[i] = buildCard(
			menu,
			area,
			{
				name = `{gift.minutes} MINUTES`,
				at = Vector2.new(x, GIFTS_TOP),
				size = GIFT,
				base = "card2",
				art = Vector2.new(39, 55),
				artSize = 84,
				plate = Vector2.new(64, 48),
				tick = Vector2.new(62, 58),
				row = Vector2.new(120, 55),
				rowSize = Vector2.new(94, 52),
				number = 36,
				stacked = true,
				spin = false,
			},
			GIFT_LOOKS[i],
			colorOf(gift.reward),
			function(card)
				if card.state == "done" then
					UI.toast("YOU HAVE THIS ONE!", "info")
				elseif menu.played() < gift.minutes * 60 then
					UI.toast("KEEP PLAYING TO OPEN IT!", "info")
				else
					menu.act({ button = card.button, label = card.word, name = "ClaimGift", data = { i = i }, sound = "Coins", quiet = true, pay = card.art })
				end
			end
		)
	end

	local function paintDays()
		local now, done = daily(menu, profile)
		local left = 86400 - menu.now() % 86400 -- the day changes at midnight UTC
		streakWords.Text = if now then "DAILY REWARD: READY!" else `DAILY REWARD: {done} OF {#days} DONE`
		tomorrow.Text = if now then "" else `NEXT REWARD IN {UI.time(left)}`
		if not now and done == #days then -- a new week begins tomorrow
			tomorrow.Text = `NEW WEEK IN {UI.time(left)}`
		end
		for i, card in days do
			local away = i - done - (if now then 1 else 0)
			if card.word.Text == "..." then
				continue -- on its way
			elseif i <= done then
				paint(card, "done", "CLAIMED")
			elseif i == now then
				paint(card, "ready", "CLAIM!")
			elseif away == 1 then
				paint(card, "soon", if now then "TOMORROW" else UI.time(left), if now then 0 else 1 - left / 86400)
			else
				paint(card, "locked", `IN {away} DAYS`)
			end
		end
	end

	-- the line goes from gift to gift, each stretch at its own speed
	local function paintLine(played: number)
		local at, before = 0, 0
		local from = 0
		for i, gift in Economy.GIFTS do
			local goal, middle = gift.minutes * 60, (GIFT.X / 2 + (i - 1) * step) / WIDTH
			if played < goal then
				at = from + (middle - from) * (played - before) / (goal - before)
				break
			end
			before, from = goal, middle
			at = if i == #Economy.GIFTS then 1 else middle
		end
		bar.set(at)
	end

	local function paintGifts()
		local played = menu.played()
		local coming = true
		nextGift.Text = "ALL GIFTS ARE OPEN!"
		for i, card in gifts do
			local goal = Economy.GIFTS[i].minutes * 60
			local left = goal - played
			local theme = UI.themeOf(area) :: UI.Theme
			knobs[i].BackgroundColor3 = if left <= 0 then C.Green else theme.card
			if left > 0 and coming then
				coming = false
				nextGift.Text = `NEXT GIFT IN {UI.time(math.ceil(left))}`
			end
			if card.word.Text == "..." then
				continue -- on its way
			elseif profile.gifts.claimed[i] then
				paint(card, "done", "CLAIMED")
			elseif left <= 0 then
				paint(card, "ready", "CLAIM!")
			else
				paint(card, "soon", UI.time(math.ceil(left)), played / goal)
			end
		end
		paintLine(played)
	end

	menu.every(PULSE, function()
		if profile then
			paintDays()
			paintGifts()
			for _, list in { days, gifts } do
				for _, card in list do
					if card.state == "ready" then
						UI.pop(card.strip, 1.08)
					end
				end
			end
		end
	end)

	return {
		first = days[1].button,
		refresh = function(new: any)
			profile = new
			if scaledFor ~= new.unlocked then -- coins grow with the levels you opened
				scaledFor = new.unlocked
				for i, card in days do
					setReward(menu, card, Economy.scaled(Economy.DAILY[i], scaledFor))
				end
				for i, card in gifts do
					setReward(menu, card, Economy.scaled(Economy.GIFTS[i].reward, scaledFor))
				end
			end
			paintDays()
			paintGifts()
		end,
	}
end

return Page
