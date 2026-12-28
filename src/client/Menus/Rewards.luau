--!strict
-- The REWARDS page, one page to scroll: the seven days of daily rewards, four in a row and day 7 twice as wide, then the six gifts
-- for playing today, three in a row. All cards are built alike, nothing lies over anything else: name, picture, coins, state.
-- A whole card is the button. What it says at the bottom is its state: CLAIM, the time that is left, CLAIMED or how many days to go.
-- A claim pays with a burst and coins that fly into the wallet, a gun or style gets the big reveal.
-- On a phone held upright both parts are two in a row, day 7 fills its row and the lines over a part stand under each other.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Reveal = require(script.Parent.Parent.Reveal)
local StylePicture = require(script.Parent.Parent.StylePicture)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)

type State = "ready" | "done" | "soon" | "locked"
type Card = {
	button: TextButton,
	size: Vector2,
	base: string, -- the button's look while it waits
	art: ViewportFrame,
	setArt: (string?) -> (),
	plate: Frame, -- behind the picture, in the colour of the reward
	color: Color3,
	tick: Frame,
	strip: Frame, -- the word at the bottom lies on it
	word: TextLabel,
	reward: Frame?,
	name: TextLabel,
	prize: Frame?, -- the picture of a trail or kill effect, in place of `art`
	state: State?,
}
type Look = { model: string, fill: number } -- fill: how much of the picture's place it takes
type Shape = { width: number, head: number, dayColumns: number, giftColumns: number, stacked: boolean }

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local GAP = 12
local HIGH = 236
-- head: room for the words over each part. Day 7 is as wide as two cards
local LYING: Shape = { width = 1040, head = 46, dayColumns = 4, giftColumns = 3, stacked = false }
local TALL: Shape = { width = 640, head = 80, dayColumns = 2, giftColumns = 2, stacked = true }
-- inside a card, from the top
local PLATE_TOP, PLATE_HIGH, COINS_AT = 42, 90, 159
local STRIP = 42
local PULSE = 1 -- seconds between two beats of a card that is ready
local PLATE = Color3.fromHex("3F9BFF") -- gold stands out on blue

local DAY_LOOKS: { Look } = {
	{ model = "LootCoin", fill = 1.05 },
	{ model = "LootCoin", fill = 1.35 },
	{ model = "LootCoinPile", fill = 1.35 },
	{ model = "LootCoinPile", fill = 1.35 },
	{ model = "LootChestWood", fill = 1.35 },
	{ model = "LootChestGold", fill = 1.35 },
	{ model = "LootChestCosmic", fill = 1.35 },
}
local GIFT_LOOKS: { Look } = {
	{ model = "LootGift", fill = 1.35 },
	{ model = "LootCoin", fill = 1.35 },
	{ model = "LootCoinPile", fill = 1.35 },
	{ model = "LootCoinPile", fill = 1.35 },
	{ model = "LootChestWood", fill = 1.35 },
	{ model = "LootChestGold", fill = 1.35 },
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

-- the days of the week that is shown come after this streak
local function weekStart(menu: any, profile: any): number
	local streak = Economy.nextStreak(profile.daily.streak, profile.daily.last, menu.today()) or profile.daily.streak
	return (math.max(streak, 1) - 1) // #Economy.DAILY * #Economy.DAILY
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

type Place = { name: string, at: Vector2, size: Vector2, base: string, spin: boolean }

local function buildCard(menu: any, area: Frame, place: Place, look: Look, onClick: (Card) -> ()): Card
	local card: Card
	local size, middle = place.size, place.size.X / 2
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
		Color = PLATE,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(middle, PLATE_TOP + PLATE_HIGH / 2),
		Size = UDim2.fromOffset(size.X - 24, PLATE_HIGH),
		Parent = holder,
	})
	local big = PLATE_HIGH * look.fill
	local art, set = menu.model({
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(middle, PLATE_TOP + PLATE_HIGH / 2),
		Size = UDim2.fromOffset(big, big),
		Spin = place.spin,
		ZIndex = 2,
		Parent = holder,
	})
	set(look.model)
	local name = UI.label({
		Text = place.name,
		TextSize = 30,
		Role = "title",
		Position = UDim2.fromOffset(10, 7),
		Size = UDim2.fromOffset(size.X - 20, 32),
		ZIndex = 4,
		Parent = button,
	})
	local strip = UI.new("Frame", {
		Name = "Strip",
		Position = UDim2.fromOffset(12, size.Y - STRIP - 10),
		Size = UDim2.fromOffset(size.X - 24, STRIP),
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
		name = name,
		setArt = set,
		size = size,
		base = place.base,
		art = art,
		plate = plate,
		color = PLATE,
		tick = buildTick(button, Vector2.new(size.X - 38, PLATE_TOP + 25), 40),
		strip = strip,
		word = UI.label({ TextSize = 30, Role = "title", Position = UDim2.fromOffset(5, 0), Size = UDim2.new(1, -10, 1, 0), ZIndex = 2, Parent = strip }),
	}
	return card
end

local function setReward(menu: any, card: Card, reward: any)
	if card.reward then
		card.reward:Destroy()
	end
	card.reward = menu.rewardRow(card.button, reward, 44, {
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(card.size.X / 2, COINS_AT),
		Size = UDim2.fromOffset(card.size.X - 24, 44),
	})
end

local function setPrize(card: Card, id: string?, hero: string)
	if card.prize then
		card.prize:Destroy()
		card.prize = nil
	end
	card.art.Visible = id == nil
	if id then
		card.prize = StylePicture.new(Extras.styleById[id], hero, Vector2.new(card.size.X - 32, PLATE_HIGH - 8), {
			Position = UDim2.fromOffset(16, PLATE_TOP + 4),
			ZIndex = 2,
			Parent = card.art.Parent,
		})
	end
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

-- the two lines over a part: side by side, or under each other
local function lines(area: Frame, y: number, shape: Shape): (TextLabel, TextLabel)
	local wide = if shape.stacked then shape.width - 8 else shape.width / 2 - 4
	local function line(x: number, down: number, align: string): TextLabel
		return UI.label({
			TextSize = 32,
			Role = "title",
			Align = align,
			Position = UDim2.fromOffset(x, y + down),
			Size = UDim2.fromOffset(wide, 34),
			Parent = area,
		})
	end
	if shape.stacked then
		return line(4, 0, "Center"), line(4, 36, "Center")
	end
	return line(4, 0, "Left"), line(shape.width / 2, 0, "Right")
end

local function placeAt(i: number, columns: number, wide: number, top: number): Vector2
	return Vector2.new((i - 1) % columns * (wide + GAP), top + (i - 1) // columns * (HIGH + GAP))
end

-- PAGE --------------------------------------------------------------------------------------------------------------

function Page.build(menu: any, window: Frame): any
	local shape = if menu.upright() then TALL else LYING
	local daySize = Vector2.new((shape.width - GAP * (shape.dayColumns - 1)) // shape.dayColumns, HIGH)
	local big = Vector2.new(daySize.X * 2 + GAP, HIGH)
	local giftSize = Vector2.new((shape.width - GAP * (shape.giftColumns - 1)) // shape.giftColumns, HIGH)
	local giftsTop = shape.head + math.ceil((#Economy.DAILY + 1) / shape.dayColumns) * (HIGH + GAP) + 8
	local height = giftsTop + shape.head + math.ceil(#Economy.GIFTS / shape.giftColumns) * (HIGH + GAP)

	local view = UDim2.fromOffset(window.Size.X.Offset + 12, window.Size.Y.Offset + 18) -- the window that scrolls
	local list = UI.scroller({ Position = UDim2.fromOffset(-6, -6), Size = view, Parent = window })
	list.ScrollBarThickness = 12
	local area = UI.new("Frame", { Name = "Cards", Size = UDim2.fromOffset(shape.width, height), BackgroundTransparency = 1, Parent = list })
	local profile: any = nil
	local days: { Card }, gifts: { Card } = {}, {}
	local scaledFor, shownFor = 0, ""
	local streakWords, tomorrow = lines(area, 0, shape)
	local giftWords, nextGift = lines(area, giftsTop, shape)
	giftWords.Text = "GIFTS FOR PLAYING TODAY"

	for i = 1, #Economy.DAILY do
		local last = i == #Economy.DAILY
		local size = if last then big else daySize
		days[i] = buildCard(
			menu,
			area,
			{
				name = `DAY {i}`,
				at = placeAt(i, shape.dayColumns, daySize.X, shape.head),
				size = size,
				base = "card",
				spin = last,
			},
			DAY_LOOKS[i],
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
						pay = if last or card.prize then nil else card.art,
						done = function(_, got)
							if got and got.style then
								Reveal.show({ title = `DAY {profile.daily.streak} REWARD!`, color = C.Orange, parts = menu.rewardParts(got) })
							end
						end,
					})
				end
			end
		)
	end

	for i, gift in Economy.GIFTS do
		gifts[i] = buildCard(
			menu,
			area,
			{
				name = `{gift.minutes} MINUTES`,
				at = placeAt(i, shape.giftColumns, giftSize.X, giftsTop + shape.head),
				size = giftSize,
				base = "card2",
				spin = false,
			},
			GIFT_LOOKS[i],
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
			local day = profile.daily.streak + 1
			local prize = Extras.prizes[day]
			tomorrow.Text = `{if prize then prize.title else `DAY {day}`} IN {UI.time(left)}`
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

	local function paintGifts()
		local played = menu.played()
		local coming = true
		nextGift.Text = "ALL GIFTS ARE OPEN!"
		for i, card in gifts do
			local goal = Economy.GIFTS[i].minutes * 60
			local left = goal - played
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
	end

	menu.every(PULSE, function()
		if profile then
			paintDays()
			paintGifts()
			for _, cards in { days, gifts } do
				for _, card in cards do
					if card.state == "ready" then
						UI.pop(card.strip, 1.05)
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
				for i, card in gifts do
					setReward(menu, card, Economy.scaled(Economy.GIFTS[i].reward, scaledFor))
				end
			end
			local start = weekStart(menu, new)
			local _, done = daily(menu, new)
			local key = `{start} {done} {new.unlocked} {new.hero}`
			for gun in new.guns do
				key ..= gun
			end
			if shownFor ~= key then
				shownFor = key
				for i, card in days do
					local day = start + i
					-- a day behind them stays as it was: the gun, not the coins for who has it
					local reward = Economy.scaled(Economy.dailyReward(day, if i > done then new.guns else nil), new.unlocked)
					card.name.Text = if i == #days then `DAY {day}: THE BIG ONE!` else `DAY {day}`
					card.setArt(reward.gun or DAY_LOOKS[i].model)
					setReward(menu, card, reward)
					setPrize(card, reward.style, new.hero)
				end
			end
			paintDays()
			paintGifts()
		end,
	}
end

return Page
