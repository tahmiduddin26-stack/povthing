--!strict
-- The PERKS page: eight cards with what you have now, what the next level adds and its price. Its second part is Menus/Boosts.
-- Upright one perk is on the stage and the cards below choose it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Boosts = require(script.Parent.Boosts)
local Stand = require(script.Parent.Stand)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

type Card = { perk: Weapons.Perk, bar: UI.Bar, now: TextLabel, price: any }
type Box = { at: UDim2, size: UDim2 }
-- where everything of a card goes
type Places = {
	card: Vector2,
	plate: Box,
	icon: { at: UDim2, size: number },
	title: Box,
	now: Box,
	bar: Box,
	next: Box,
	buy: Box,
	text: { title: number, now: number, bar: number, next: number, buy: number },
}

local C = UI.Colors
local GAP, COLUMNS = 14, 4
local COLORS: { [string]: Color3 } = {
	Damage = C.Orange,
	MaxHp = C.Pink,
	FireRate = C.Yellow,
	Crit = Color3.fromHex("7BE05A"),
	Coins = C.Yellow,
	Xp = Color3.fromHex("B48CFF"),
	Magnet = C.Teal,
	Slam = C.Orange,
}

local Page = { title = "PERKS", parts = { { section = "perks", text = "PERKS" }, { section = "boosts", text = "BOOSTS" } } }

local function percent(value: number): string
	return `+{math.floor(value * 1000 + 0.5) / 10}%`
end

local function box(x: number, y: number, width: number, height: number): Box
	return { at = UDim2.fromOffset(x, y), size = UDim2.fromOffset(width, height) }
end

local function layOut(): Places
	return {
		card = Vector2.new(254, 200),
		plate = box(12, 10, 60, 60),
		icon = { at = UDim2.fromOffset(16, 14), size = 52 },
		title = box(80, 8, 166, 36),
		now = box(80, 44, 166, 24),
		bar = box(12, 75, 230, 26),
		next = box(8, 104, 238, 26),
		buy = box(12, 136, 230, 52),
		text = { title = 32, now = 18, bar = 19, next = 17, buy = 38 },
	}
end

local function buildCard(menu: any, area: Frame, perk: Weapons.Perk, i: number, places: Places): Card
	local color = COLORS[perk.id] or C.Teal
	local card, text = places.card, places.text
	local panel = UI.panel({
		Name = perk.id,
		Position = UDim2.fromOffset((i - 1) % COLUMNS * (card.X + GAP), (i - 1) // COLUMNS * (card.Y + GAP)),
		Size = UDim2.fromOffset(card.X, card.Y),
		Parent = area,
	})
	Stand.art({ Color = color, Position = places.plate.at, Size = places.plate.size, Parent = panel })
	UI.icon(perk.icon, places.icon.size, { Position = places.icon.at, Parent = panel })
	UI.label({
		Text = perk.title,
		TextSize = text.title,
		Role = "title",
		Align = "Left",
		Position = places.title.at,
		Size = places.title.size,
		Parent = panel,
	})
	local now = UI.label({ TextSize = text.now, Tone = "soft", Align = "Left", Position = places.now.at, Size = places.now.size, Parent = panel })
	local bar = UI.bar({ Position = places.bar.at, Size = places.bar.size, Color = color, TextSize = text.bar, Value = 0, Parent = panel })
	UI.label({ Text = `NEXT: {perk.blurb}`, TextSize = text.next, Position = places.next.at, Size = places.next.size, Parent = panel })
	local price: any
	price = menu.priceButton({
		TextSize = text.buy,
		Position = places.buy.at,
		Size = places.buy.size,
		OnClick = function()
			menu.act({ button = price.button, label = price.label, name = "BuyPerk", data = { id = perk.id }, sound = "Purchase" })
		end,
		Parent = panel,
	})
	return { perk = perk, bar = bar, now = now, price = price }
end

local function buildUpright(menu: any, area: Frame): any
	local profile: any = nil
	local chosen: Weapons.Perk = Weapons.perks[1]
	local paint: () -> ()
	local items: { Stand.Item } = {}
	for i, perk in Weapons.perks do
		items[i] = { id = perk.id, title = perk.title, blurb = `EVERY LEVEL: {perk.blurb}`, color = COLORS[perk.id] or C.Teal, icon = perk.icon }
	end
	local show = menu.showcase(area, items, function(id: string)
		for _, perk in Weapons.perks do
			if perk.id == id then
				chosen = perk
			end
		end
		if profile then
			paint()
		end
	end, { strip = 48, bigIcon = true })
	local wide = show.side.Size.X.Offset - 8
	local now = UI.label({ TextSize = 32, Role = "title", Tone = "good", Size = UDim2.fromOffset(372, 42), Parent = show.foot })
	local bar = UI.bar({ Position = UDim2.fromOffset(4, 4), Size = UDim2.fromOffset(wide, 40), Color = C.Teal, TextSize = 28, Value = 0, Parent = show.side })
	local words = UI.label({ TextSize = 24, Role = "title", Position = UDim2.fromOffset(4, 4), Size = UDim2.fromOffset(wide, 30), Parent = show.deal })
	local main: any
	main = menu.priceButton({
		Name = "Main",
		TextSize = 42,
		Position = UDim2.fromOffset(4, 40),
		Size = UDim2.fromOffset(wide, 88),
		OnClick = function()
			menu.act({ button = main.button, label = main.label, name = "BuyPerk", data = { id = chosen.id }, sound = "Purchase" })
		end,
		Parent = show.deal,
	})

	function paint()
		local level = profile.perks[chosen.id] or 0
		bar.color(COLORS[chosen.id] or C.Teal)
		bar.set(level / chosen.max, 0.25)
		bar.label.Text = `LEVEL {level} / {chosen.max}`
		now.Text = if level > 0 then `NOW {percent(chosen.per * level)}` else "NOT STARTED"
		if level >= chosen.max then
			words.Text = "AS STRONG AS IT GETS"
			main.set("MAX LEVEL", nil, false)
			return
		end
		local cost = Economy.perkCost(chosen, level)
		local short = cost - profile.coins
		words.Text = if short > 0 then `NEED {UI.number(short)} MORE COINS` else `LEVEL {level + 1} GIVES {percent(chosen.per * (level + 1))}`
		main.set(`UPGRADE {UI.number(cost)}`, "coin", short <= 0, "yellow")
	end

	return {
		first = main.button,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			for _, perk in Weapons.perks do
				local level = new.perks[perk.id] or 0
				local top = level >= perk.max
				show.status(perk.id, `LEVEL {level} / {perk.max}`, top, if top then "MAX" else `{UI.number(Economy.perkCost(perk, level))} COINS`)
			end
			if opening then
				show.pick(chosen.id)
			else
				paint()
			end
		end,
	}
end

function Page.build(menu: any, area: Frame, section: string?): any
	if section == "boosts" then
		return Boosts.build(menu, area)
	end
	if menu.upright() then
		return buildUpright(menu, area)
	end
	local cards: { Card } = {}
	local places = layOut()
	for i, perk in Weapons.perks do
		cards[i] = buildCard(menu, area, perk, i, places)
	end
	return {
		first = cards[1].price.button,
		refresh = function(profile: any)
			for _, card in cards do
				local perk = card.perk
				local level = profile.perks[perk.id] or 0
				card.bar.set(level / perk.max, 0.25)
				card.bar.label.Text = `LEVEL {level} / {perk.max}`
				card.now.Text = if level > 0 then `NOW {percent(perk.per * level)}` else "NOT STARTED"
				if level >= perk.max then
					card.price.set("MAX LEVEL", nil, false)
				else
					local cost = Economy.perkCost(perk, level)
					card.price.set(UI.number(cost), "coin", profile.coins >= cost, "yellow")
				end
			end
		end,
	}
end

return Page
