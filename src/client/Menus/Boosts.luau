--!strict
-- The BOOSTS part of the PERKS page: things for one run, bought with coins. How many you have, when one is used up, and its price.
-- Three cards side by side. Upright one of them is on the stage and the cards below choose it.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Extras = require(ReplicatedStorage.Shared.Extras)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Stand = require(script.Parent.Stand)
local UI = require(script.Parent.Parent.UI)

local CARD = Vector2.new(342, 414)
local GAP = 17

type Card = { boost: Extras.Boost, have: TextLabel, pips: (number) -> (), missing: TextLabel, price: any }
type Box = { at: UDim2, size: UDim2 }
-- where everything of a card goes
type Places = {
	size: Vector2,
	plate: Box,
	icon: { at: UDim2, size: number },
	title: Box,
	blurb: Box,
	when: Box,
	have: Box,
	pips: Box,
	missing: Box,
	buy: Box,
	text: { title: number, blurb: number, when: number, have: number, missing: number, buy: number },
}

local Boosts = {}

local function box(x: number, y: number, width: number, height: number): Box
	return { at = UDim2.fromOffset(x, y), size = UDim2.fromOffset(width, height) }
end

local function columnPlaces(): Places
	local inner = CARD.X - 28
	return {
		size = CARD,
		plate = box(14, 14, inner, 100),
		icon = { at = UDim2.new(0.5, 0, 0, 18), size = 92 },
		title = box(14, 118, inner, 44),
		blurb = box(14, 162, inner, 48),
		when = box(14, 212, inner, 26),
		have = box(14, 242, inner, 28),
		pips = box(24, 274, CARD.X - 48, 14),
		missing = box(14, 296, inner, 24),
		buy = box(16, 326, CARD.X - 32, 70),
		text = { title = 38, blurb = 18, when = 17, have = 24, missing = 18, buy = 34 },
	}
end

local function buildCard(menu: any, area: Frame, boost: Extras.Boost, places: Places, at: UDim2): Card
	local panel = UI.panel({
		Name = boost.id,
		Position = at,
		Size = UDim2.fromOffset(places.size.X, places.size.Y),
		Parent = area,
	})
	local function line(where: Box, props: { [string]: any }): TextLabel
		props.Position = where.at
		props.Size = where.size
		props.Parent = panel
		return UI.label(props)
	end
	Stand.art({ Color = boost.color, Position = places.plate.at, Size = places.plate.size, Parent = panel })
	UI.icon(boost.icon, places.icon.size, { AnchorPoint = Vector2.new(0.5, 0), Position = places.icon.at, Parent = panel })
	line(places.title, { Text = boost.title, TextSize = places.text.title, Role = "title" })
	line(places.blurb, { Text = boost.blurb, TextSize = places.text.blurb, Wrap = true })
	line(places.when, { Text = boost.when, TextSize = places.text.when, Tone = "soft" })
	local have = line(places.have, { TextSize = places.text.have, Role = "title", Tone = "strong" })
	local pips = menu.pips(panel, boost.max, { Position = places.pips.at, Size = places.pips.size, Color = boost.color, ZIndex = 4 })
	local missing = line(places.missing, { TextSize = places.text.missing })
	local price: any
	price = menu.priceButton({
		Name = "Buy",
		TextSize = places.text.buy,
		Position = places.buy.at,
		Size = places.buy.size,
		OnClick = function()
			menu.act({ button = price.button, label = price.label, name = "BuyBoost", data = { id = boost.id }, sound = "Purchase" })
		end,
		Parent = panel,
	})
	return { boost = boost, have = have, pips = pips, missing = missing, price = price }
end

local function paintPrice(price: any, boost: Extras.Boost, cost: number, full: boolean, enough: boolean)
	if full then
		price.set("FULL", nil, false)
	else
		local words = UI.number(cost)
		price.set(if boost.gives > 1 then `BUY {boost.gives} FOR {words}` else `BUY {words}`, "coin", enough, "yellow")
	end
end

local function buildUpright(menu: any, area: Frame): any
	local profile: any = nil
	local chosen: Extras.Boost = Extras.boosts[1]
	local paint: () -> ()
	local show = menu.showcase(area, Extras.boosts, function(id: string)
		chosen = Extras.boostById[id]
		if profile then
			paint()
		end
	end, { strip = 72, bigIcon = true })
	local wide = show.side.Size.X.Offset - 8
	local have = UI.label({ TextSize = 32, Role = "title", Size = UDim2.fromOffset(372, 42), Parent = show.foot })
	local function line(parent: Frame, y: number): TextLabel
		return UI.label({ TextSize = 26, Role = "title", Position = UDim2.fromOffset(4, y), Size = UDim2.fromOffset(wide, 32), Parent = parent })
	end
	local when = line(show.side, 0)
	local pipsFor: { [string]: { holder: Frame, set: (number) -> () } } = {}
	for _, boost in Extras.boosts do
		local holder = UI.new("Frame", { Name = boost.id, Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Parent = show.side })
		local set = menu.pips(holder, boost.max, { Position = UDim2.fromOffset(8, 42), Size = UDim2.fromOffset(wide - 8, 22), Color = boost.color })
		pipsFor[boost.id] = { holder = holder, set = set }
	end
	local missing = line(show.deal, 2)
	local price: any
	price = menu.priceButton({
		Name = "Main",
		TextSize = 42,
		Position = UDim2.fromOffset(4, 40),
		Size = UDim2.fromOffset(wide, 88),
		OnClick = function()
			menu.act({ button = price.button, label = price.label, name = "BuyBoost", data = { id = chosen.id }, sound = "Purchase" })
		end,
		Parent = show.deal,
	})

	function paint()
		local count = profile.boosts[chosen.id] or 0
		local cost = Economy.scaledCoins(chosen.coins, profile.unlocked)
		local full = count + chosen.gives > chosen.max
		local short = cost - profile.coins
		have.Text = `YOU HAVE {count} / {chosen.max}`
		when.Text = chosen.when
		for id, pips in pipsFor do
			pips.holder.Visible = id == chosen.id
		end
		pipsFor[chosen.id].set(count)
		missing.Text = if full then "NO ROOM FOR MORE" elseif short > 0 then `NEED {UI.number(short)} MORE COINS` else "FOR ONE RUN"
		paintPrice(price, chosen, cost, full, short <= 0)
	end

	return {
		first = price.button,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			for _, boost in Extras.boosts do
				local cost = Economy.scaledCoins(boost.coins, new.unlocked)
				show.status(boost.id, `YOU HAVE {new.boosts[boost.id] or 0}`, false, `{UI.number(cost)} COINS`)
			end
			if opening then
				show.pick(chosen.id)
			else
				paint()
			end
		end,
	}
end

function Boosts.build(menu: any, area: Frame): any
	if menu.upright() then
		return buildUpright(menu, area)
	end
	local cards: { Card } = {}
	local places = columnPlaces()
	for i, boost in Extras.boosts do
		cards[i] = buildCard(menu, area, boost, places, UDim2.fromOffset((i - 1) * (CARD.X + GAP), 0))
	end
	return {
		first = cards[1].price.button,
		refresh = function(profile: any)
			for _, card in cards do
				local boost = card.boost
				local have = profile.boosts[boost.id] or 0
				local cost = Economy.scaledCoins(boost.coins, profile.unlocked)
				local short = cost - profile.coins
				local full = have + boost.gives > boost.max
				card.have.Text = `YOU HAVE {have} / {boost.max}`
				card.pips(have)
				card.missing.Text = if not full and short > 0 then `NEED {UI.number(short)} MORE COINS` else ""
				paintPrice(card.price, boost, cost, full, short <= 0)
			end
		end,
	}
end

return Boosts
