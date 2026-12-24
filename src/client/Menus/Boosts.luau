--!strict
-- The BOOSTS part of the PERKS page: things for one run, bought with coins. How many you have, when one is used up, and its price.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Extras = require(ReplicatedStorage.Shared.Extras)
local Economy = require(ReplicatedStorage.Shared.Economy)
local UI = require(script.Parent.Parent.UI)

local CARD = Vector2.new(342, 414)
local GAP = 17

type Card = { boost: Extras.Boost, have: TextLabel, pips: (number) -> (), missing: TextLabel, price: any }

local Boosts = {}

local function buildCard(menu: any, area: Frame, boost: Extras.Boost, i: number): Card
	local panel = UI.panel({
		Name = boost.id,
		Position = UDim2.fromOffset((i - 1) * (CARD.X + GAP), 0),
		Size = UDim2.fromOffset(CARD.X, CARD.Y),
		Parent = area,
	})
	local function line(y: number, height: number, props: { [string]: any }): TextLabel
		props.Position = UDim2.fromOffset(14, y)
		props.Size = UDim2.fromOffset(CARD.X - 28, height)
		props.Parent = panel
		return UI.label(props)
	end
	UI.plate({ Color = boost.color, Position = UDim2.fromOffset(14, 14), Size = UDim2.fromOffset(CARD.X - 28, 100), Parent = panel })
	UI.icon(boost.icon, 92, { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 18), Parent = panel })
	line(118, 44, { Text = boost.title, TextSize = 38, Role = "title" })
	line(162, 48, { Text = boost.blurb, TextSize = 18, Wrap = true })
	line(212, 26, { Text = boost.when, TextSize = 17, Tone = "soft" })
	local have = line(242, 28, { TextSize = 24, Role = "title", Tone = "strong" })
	local pips =
		menu.pips(panel, boost.max, { Position = UDim2.fromOffset(24, 274), Size = UDim2.fromOffset(CARD.X - 48, 14), Color = boost.color, ZIndex = 4 })
	local missing = line(296, 24, { TextSize = 18 })
	local price: any
	price = menu.priceButton({
		Name = "Buy",
		TextSize = 34,
		Position = UDim2.fromOffset(16, 326),
		Size = UDim2.fromOffset(CARD.X - 32, 70),
		OnClick = function()
			menu.act({ button = price.button, label = price.label, name = "BuyBoost", data = { id = boost.id }, sound = "Purchase" })
		end,
		Parent = panel,
	})
	return { boost = boost, have = have, pips = pips, missing = missing, price = price }
end

function Boosts.build(menu: any, area: Frame): any
	local cards: { Card } = {}
	for i, boost in Extras.boosts do
		cards[i] = buildCard(menu, area, boost, i)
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
				if full then
					card.price.set("FULL", nil, false)
				else
					local price = UI.number(cost)
					local words = if boost.gives > 1 then `BUY {boost.gives} FOR {price}` else `BUY {price}`
					card.price.set(words, "coin", short <= 0, "yellow")
				end
			end
		end,
	}
end

return Boosts
