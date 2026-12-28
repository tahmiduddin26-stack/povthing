--!strict
-- The STORE page: one part at a time, every card shows what it is, what you get and the price.
-- The colour of a thing is on the plate behind its picture, always another hue than the picture itself.
-- Nothing random is sold, and nothing pretends to run out.
-- Upright one thing is on the stage with its button, and the cards below choose it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Stand = require(script.Parent.Stand)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)

type Art = { model: string?, icon: string?, color: Color3 }
type Card = { key: string, button: TextButton, label: TextLabel, price: string, words: TextLabel, rewards: Frame?, unlocked: number }
type Spec = { key: string, x: number, y: number, parent: Instance, order: number?, places: Places }
type Box = { at: UDim2, size: UDim2 }
-- where everything of a card goes. center and art: the middle and the size of the picture
type Places = {
	size: Vector2,
	title: Box,
	plate: Box,
	center: Vector2,
	art: number,
	ribbon: Vector2,
	words: Box,
	button: Box,
	text: { title: number, ribbon: number, words: number, button: number },
}

local C = UI.Colors
local hex = Color3.fromHex
local HEIGHT = 400
local SKY, BLUE, VIOLET = hex("3FB8FF"), hex("5C7CFF"), hex("B56BFF") -- behind gold
local AMBER, ROSE = hex("FF9A3C"), hex("FF6FB0")
local ART: { [string]: Art } = {
	STARTER_PACK = { model = "GunScatter", color = SKY },
	VIP = { icon = "crown", color = VIOLET },
	DOUBLE_COINS = { icon = "coin", color = SKY },
	FOURTH_CARD = { icon = "ticket", color = C.Teal },
	EXTRA_REVIVE = { icon = "heart", color = C.Yellow },
	HERO_NOVA = { model = "HeroNova", color = AMBER },
	GUN_STAR = { model = "GunStarcannon", color = ROSE },
	PREMIUM_PASS = { icon = "trophy", color = BLUE },
	COINS_1 = { model = "LootCoin", color = SKY },
	COINS_2 = { model = "LootCoinPile", color = BLUE },
	COINS_3 = { model = "LootChestGold", color = VIOLET },
	SERVER_BOOST = { icon = "coin", color = VIOLET },
}
local SECTIONS: { [string]: { string } } = {
	deals = { "STARTER_PACK", "VIP" },
	passes = { "DOUBLE_COINS", "FOURTH_CARD", "EXTRA_REVIVE", "HERO_NOVA", "GUN_STAR", "PREMIUM_PASS", "VIP" },
	coins = { "COINS_1", "COINS_2", "COINS_3" },
	boost = { "SERVER_BOOST" },
}

local Store = {
	title = "STORE",
	parts = {
		{ section = "deals", text = "TOP DEALS" },
		{ section = "passes", text = "PASSES" },
		{ section = "coins", text = "COINS" },
		{ section = "boost", text = "BOOST" },
	},
}

local function owned(key: string, profile: any): boolean
	return profile.passes[key] == true or (key == "STARTER_PACK" and profile.starterPack == true)
end

-- what the server will really hand over: coins grow with progress, a gun you have already becomes coins
local function rewardOf(key: string, profile: any): any?
	local product = Economy.PRODUCTS[key]
	if not product or not product.reward then
		return nil
	end
	local reward = Economy.scaled(product.reward, profile.unlocked)
	if reward.gun and profile.guns[reward.gun] then
		reward.gun = nil
		reward.coins = (reward.coins or 0) + Economy.duplicateCoins(profile.unlocked)
	end
	return reward
end

local function boostLeft(menu: any): number
	local ends = workspace:GetAttribute("BoostUntil")
	return if typeof(ends) == "number" then math.max(ends - menu.now(), 0) else 0
end

local function box(x: number, y: number, width: number, height: number): Box
	return { at = UDim2.fromOffset(x, y), size = UDim2.fromOffset(width, height) }
end

-- picture on top, then the words and the button
local function standing(width: number, height: number): Places
	local foot = 72
	local words = height - foot - 66
	local plate = words - 80
	return {
		size = Vector2.new(width, height),
		title = box(10, 10, width - 20, 44),
		plate = box(14, 58, width - 28, plate),
		center = Vector2.new(width / 2, 58 + plate / 2),
		art = math.min(plate + 2, width - 26),
		ribbon = Vector2.new(144, 30),
		words = box(12, words, width - 24, 58),
		button = box(14, height - foot, width - 28, foot - 14),
		text = { title = 38, ribbon = 22, words = 20, button = 36 },
	}
end

local function buildCard(menu: any, spec: Spec): Card
	local entry: any = Economy.PASSES[spec.key] or Economy.PRODUCTS[spec.key]
	local art = ART[spec.key]
	local places = spec.places
	local center, size = places.center, places.art
	local panel = UI.panel({
		Name = spec.key,
		Position = UDim2.fromOffset(spec.x, spec.y),
		Size = UDim2.fromOffset(places.size.X, places.size.Y),
		LayoutOrder = spec.order or 0,
		Parent = spec.parent,
	})
	UI.label({ Text = entry.title, TextSize = places.text.title, Role = "title", Position = places.title.at, Size = places.title.size, Parent = panel })
	Stand.art({ Color = art.color, Position = places.plate.at, Size = places.plate.size, Parent = panel })
	if art.model then
		local position = UDim2.fromOffset(center.X - size / 2, center.Y - size / 2 - 1)
		local _, set = menu.model({ Position = position, Size = UDim2.fromOffset(size, size), Parent = panel })
		set(art.model)
	else
		local position = UDim2.fromOffset(center.X, center.Y - 1)
		UI.icon(art.icon or "star", size - 40, { AnchorPoint = Vector2.new(0.5, 0.5), Position = position, Parent = panel })
	end
	if entry.ribbon then
		local bottom = places.plate.at.Y.Offset + places.plate.size.Y.Offset
		UI.ribbon({
			Text = entry.ribbon,
			TextSize = places.text.ribbon,
			Tilt = -3,
			Color = C.Pink,
			Position = UDim2.fromOffset(center.X - places.ribbon.X / 2, bottom - places.ribbon.Y / 2 + 1),
			Size = UDim2.fromOffset(places.ribbon.X, places.ribbon.Y),
			ZIndex = 6,
			Parent = panel,
		})
	end
	local words = UI.label({
		Text = entry.blurb,
		TextSize = places.text.words,
		Wrap = true,
		Position = places.words.at,
		Size = places.words.size,
		Parent = panel,
	})
	local card: Card
	local button, label = UI.button({
		TextSize = places.text.button,
		Variant = "teal",
		Position = places.button.at,
		Size = places.button.size,
		OnClick = function()
			menu.buy(card.button, card.label, spec.key)
		end,
		Parent = panel,
	})
	card = { key = spec.key, button = button, label = label, price = "", words = words, rewards = nil, unlocked = 0 }
	return card
end

local function paintCard(menu: any, card: Card, profile: any)
	local mine = owned(card.key, profile)
	local open = menu.onSale(card.key)
	card.label.Text = if mine then "OWNED" elseif open then card.price else "COMING SOON"
	UI.setEnabled(card.button, open and not mine)
	-- products show the real amounts instead of words
	local reward = if mine then nil else rewardOf(card.key, profile)
	if card.rewards then
		card.rewards:Destroy()
		card.rewards = nil
	end
	card.words.Visible = reward == nil
	if reward then
		card.rewards = menu.rewardRow(card.words.Parent, reward, 46, {
			Position = card.words.Position,
			Size = card.words.Size,
		})
	end
end

local function buildSection(menu: any, area: Frame, section: string): { Card }
	local keys = SECTIONS[section] or SECTIONS.deals
	local cards = {}
	if section == "passes" then
		local row = UI.scroller({ Direction = "X", Padding = 16, Position = UDim2.fromOffset(-8, -8), Size = UDim2.fromOffset(1076, 434), Parent = area })
		for i, key in keys do
			cards[i] = buildCard(menu, { key = key, x = 0, y = 6, places = standing(236, HEIGHT), parent = row, order = i })
		end
		return cards
	end
	local gap = 16
	local width = math.min((1060 - gap * (#keys - 1)) / #keys, 560)
	local left = (1060 - width * #keys - gap * (#keys - 1)) / 2
	for i, key in keys do
		local x = left + (i - 1) * (width + gap)
		cards[i] = buildCard(menu, { key = key, x = x, y = 6, places = standing(width, HEIGHT), parent = area })
	end
	return cards
end

-- the boost card counts down while somebody's boost is running
local function watchBoost(menu: any, card: Card)
	local function show()
		local left = boostLeft(menu)
		card.words.Text = if left > 0 then `RUNNING: {UI.time(left)} LEFT. BUY TO ADD 15 MINUTES` else Economy.PRODUCTS.SERVER_BOOST.blurb
	end
	show()
	menu.every(1, show)
end

local function buildUpright(menu: any, area: Frame, section: string): any
	local keys = SECTIONS[section] or SECTIONS.deals
	local items: { Stand.Item } = {}
	for i, key in keys do
		local entry: any = Economy.PASSES[key] or Economy.PRODUCTS[key]
		items[i] = { id = key, title = entry.title, blurb = entry.blurb, color = ART[key].color, icon = ART[key].icon, model = ART[key].model }
	end
	local profile: any = nil
	local chosen = keys[1]
	local prices: { [string]: string } = {}
	local paint: () -> ()
	local show = menu.showcase(area, items, function(id: string)
		chosen = id
		if profile then
			paint()
		end
	end, { strip = 0, bigIcon = true })
	local wide = show.deal.Size.X.Offset - 8
	local foot = UI.label({ TextSize = 32, Role = "title", Tone = "strong", Size = UDim2.fromOffset(372, 42), Parent = show.foot })
	local words = UI.label({ TextSize = 26, Role = "title", Position = UDim2.fromOffset(4, 2), Size = UDim2.fromOffset(wide, 34), Parent = show.deal })
	local rewards: Frame? = nil
	local button, label
	button, label = UI.button({
		Name = "Main",
		Variant = "teal",
		TextSize = 46,
		Position = UDim2.fromOffset(4, 40),
		Size = UDim2.fromOffset(wide, 88),
		OnClick = function()
			menu.buy(button, label, chosen)
		end,
		Parent = show.deal,
	})

	local function priceOf(key: string): string
		return if owned(key, profile) then "OWNED" elseif menu.onSale(key) then prices[key] or "" else "COMING SOON"
	end

	-- the boost counts down while somebody's is running
	local function tick()
		local left = if chosen == "SERVER_BOOST" then boostLeft(menu) else 0
		words.Text = if left > 0 then `RUNNING: {UI.time(left)} LEFT. BUY TO ADD 15 MINUTES` elseif Economy.PASSES[chosen] then "YOURS FOREVER" else ""
	end

	function paint()
		local entry: any = Economy.PASSES[chosen] or Economy.PRODUCTS[chosen]
		local mine = owned(chosen, profile)
		foot.Text = if mine
			then "YOURS"
			else entry.ribbon or (if Economy.PASSES[chosen] then "PAY ONCE" elseif chosen == "SERVER_BOOST" then "FOR EVERYONE" else "MORE COINS")
		label.Text = priceOf(chosen)
		UI.setEnabled(button, menu.onSale(chosen) and not mine)
		-- products show the real amounts instead of words
		if rewards then
			rewards:Destroy()
			rewards = nil
		end
		tick()
		local reward = if mine then nil else rewardOf(chosen, profile)
		if reward then
			words.Text = ""
			rewards = menu.rewardRow(show.deal, reward, 32, { Position = UDim2.fromOffset(4, -8), Size = UDim2.fromOffset(wide, 48) })
		end
	end

	local function paintCards()
		for _, key in keys do
			local entry: any = Economy.PASSES[key] or Economy.PRODUCTS[key]
			show.status(key, priceOf(key), owned(key, profile), entry.ribbon)
		end
	end
	for _, key in keys do
		menu.price(key, function(text: string)
			prices[key] = text
			if profile and button.Parent then
				paintCards()
				paint()
			end
		end)
	end
	if section == "boost" then
		menu.every(1, tick)
	end
	return {
		first = button,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			paintCards()
			if opening then
				show.pick(chosen)
			else
				paint()
			end
		end,
	}
end

function Store.build(menu: any, area: Frame, section: string?): any
	if menu.upright() then
		return buildUpright(menu, area, section or "deals")
	end
	local current: any = nil
	local cards = buildSection(menu, area, section or "deals")
	for _, card in cards do
		menu.price(card.key, function(text: string)
			card.price = text
			if current and card.button.Parent then
				paintCard(menu, card, current)
			end
		end)
		if card.key == "SERVER_BOOST" then
			watchBoost(menu, card)
		end
	end
	return {
		first = cards[1].button,
		refresh = function(profile: any)
			current = profile
			for _, card in cards do
				paintCard(menu, card, profile)
			end
		end,
	}
end

return Store
