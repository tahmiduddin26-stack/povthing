--!strict
-- The STORE page: one part at a time, every card shows what it is, what you get and the price.
-- The colour of a thing is on the plate behind its picture, always another hue than the picture itself.
-- Nothing random is sold, and nothing pretends to run out.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)

type Art = { model: string?, icon: string?, color: Color3 }
type Card = { key: string, button: TextButton, label: TextLabel, price: string, words: TextLabel, rewards: Frame?, unlocked: number }
type Spec = { key: string, x: number, width: number, parent: Instance, order: number? }

local C = UI.Colors
local hex = Color3.fromHex
local HEIGHT = 400
local SKY, BLUE, VIOLET = hex("3FB8FF"), hex("5C7CFF"), hex("B56BFF") -- behind gold
local AMBER, CORAL, ROSE = hex("FF9A3C"), hex("FF7A6B"), hex("FF6FB0") -- behind blue gems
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
	GEMS_1 = { model = "LootGemSmall", color = C.Yellow },
	GEMS_2 = { model = "LootGemMedium", color = AMBER },
	GEMS_3 = { model = "LootGemLarge", color = CORAL },
	GEMS_4 = { model = "LootChestCosmic", color = ROSE },
	SERVER_BOOST = { icon = "coin", color = VIOLET },
}
local SECTIONS: { [string]: { string } } = {
	deals = { "STARTER_PACK", "VIP" },
	passes = { "DOUBLE_COINS", "FOURTH_CARD", "EXTRA_REVIVE", "HERO_NOVA", "GUN_STAR", "PREMIUM_PASS", "VIP" },
	gems = { "GEMS_1", "GEMS_2", "GEMS_3", "GEMS_4" },
	coins = { "COINS_1", "COINS_2", "COINS_3" },
	boost = { "SERVER_BOOST" },
}

local Store = {
	title = "STORE",
	parts = {
		{ section = "deals", text = "TOP DEALS" },
		{ section = "passes", text = "PASSES" },
		{ section = "gems", text = "GEMS" },
		{ section = "coins", text = "COINS" },
		{ section = "boost", text = "BOOST" },
	},
}

local function owned(key: string, profile: any): boolean
	return profile.passes[key] == true or (key == "STARTER_PACK" and profile.starterPack == true)
end

-- what the server will really hand over: coins grow with progress, a gun you have already becomes gems
local function rewardOf(key: string, profile: any): any?
	local product = Economy.PRODUCTS[key]
	if not product or not product.reward then
		return nil
	end
	local reward = Economy.scaled(product.reward, profile.unlocked)
	if reward.gun and profile.guns[reward.gun] then
		reward.gun = nil
		reward.gems = (reward.gems or 0) + Economy.DUPLICATE_GEMS
	end
	return reward
end

local function boostLeft(menu: any): number
	local ends = workspace:GetAttribute("BoostUntil")
	return if typeof(ends) == "number" then math.max(ends - menu.now(), 0) else 0
end

local function buildCard(menu: any, spec: Spec): Card
	local entry: any = Economy.PASSES[spec.key] or Economy.PRODUCTS[spec.key]
	local art = ART[spec.key]
	local width = spec.width
	local panel = UI.panel({
		Name = spec.key,
		Position = UDim2.fromOffset(spec.x, 6),
		Size = UDim2.fromOffset(width, HEIGHT),
		LayoutOrder = spec.order or 0,
		Parent = spec.parent,
	})
	UI.label({ Text = entry.title, TextSize = 38, Role = "title", Position = UDim2.fromOffset(10, 10), Size = UDim2.fromOffset(width - 20, 44), Parent = panel })
	local plate = UI.plate({ Color = art.color, Position = UDim2.fromOffset(14, 58), Size = UDim2.fromOffset(width - 28, 182), Parent = panel })
	UI.rays(plate, C.White, 174, { ImageTransparency = 0.5 })
	if art.model then
		local _, set = menu.model({ Position = UDim2.fromOffset(width / 2 - 92, 56), Size = UDim2.fromOffset(184, 184), Parent = panel })
		set(art.model)
	else
		UI.icon(art.icon or "star", 144, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromOffset(width / 2, 148), Parent = panel })
	end
	if entry.ribbon then
		UI.ribbon({
			Text = entry.ribbon,
			TextSize = 22,
			Tilt = -3,
			Color = C.Pink,
			Position = UDim2.fromOffset(width / 2 - 72, 226),
			Size = UDim2.fromOffset(144, 30),
			ZIndex = 6,
			Parent = panel,
		})
	end
	local words = UI.label({
		Text = entry.blurb,
		TextSize = 20,
		Wrap = true,
		Position = UDim2.fromOffset(12, 262),
		Size = UDim2.fromOffset(width - 24, 58),
		Parent = panel,
	})
	local card: Card
	local button, label = UI.button({
		TextSize = 36,
		Variant = "teal",
		Position = UDim2.fromOffset(14, HEIGHT - 72),
		Size = UDim2.fromOffset(width - 28, 58),
		OnClick = function()
			menu.buy(card.button, card.label, spec.key)
		end,
		Parent = panel,
	})
	card = { key = spec.key, button = button, label = label, price = "", words = words, rewards = nil, unlocked = 0 }
	return card
end

local function paint(menu: any, card: Card, profile: any)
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
		local width = card.words.Size.X.Offset
		card.rewards = menu.rewardRow(card.words.Parent, reward, 46, {
			Position = UDim2.fromOffset(12, 262),
			Size = UDim2.fromOffset(width, 58),
		})
	end
end

local function buildSection(menu: any, area: Frame, section: string): { Card }
	local keys = SECTIONS[section] or SECTIONS.deals
	local cards = {}
	if section == "passes" then
		local row = UI.scroller({ Direction = "X", Padding = 16, Position = UDim2.fromOffset(-8, -8), Size = UDim2.fromOffset(1076, 434), Parent = area })
		for i, key in keys do
			cards[i] = buildCard(menu, { key = key, x = 0, width = 236, parent = row, order = i })
		end
		return cards
	end
	local gap = 16
	local width = math.min((1060 - gap * (#keys - 1)) / #keys, 560)
	local left = (1060 - width * #keys - gap * (#keys - 1)) / 2
	for i, key in keys do
		cards[i] = buildCard(menu, { key = key, x = left + (i - 1) * (width + gap), width = width, parent = area })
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

function Store.build(menu: any, area: Frame, section: string?): any
	local current: any = nil
	local cards = buildSection(menu, area, section or "deals")
	for _, card in cards do
		menu.price(card.key, function(text: string)
			card.price = text
			if current and card.button.Parent then
				paint(menu, card, current)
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
				paint(menu, card, profile)
			end
		end,
	}
end

return Store
