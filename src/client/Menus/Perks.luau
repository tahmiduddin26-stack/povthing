--!strict
-- The PERKS page: eight cards with what you have now, what the next level adds and its price. Its second part is Menus/Boosts.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Boosts = require(script.Parent.Boosts)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

type Card = { perk: Weapons.Perk, bar: UI.Bar, now: TextLabel, price: any }

local C = UI.Colors
local COLUMNS = 4
local CARD = Vector2.new(254, 200)
local GAP = 14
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

local function buildCard(menu: any, area: Frame, perk: Weapons.Perk, i: number): Card
	local color = COLORS[perk.id] or C.Teal
	local panel = UI.panel({
		Name = perk.id,
		Position = UDim2.fromOffset((i - 1) % COLUMNS * (CARD.X + GAP), (i - 1) // COLUMNS * (CARD.Y + GAP)),
		Size = UDim2.fromOffset(CARD.X, CARD.Y),
		Parent = area,
	})
	UI.plate({ Color = color, Position = UDim2.fromOffset(12, 10), Size = UDim2.fromOffset(60, 60), Parent = panel })
	UI.icon(perk.icon, 52, { Position = UDim2.fromOffset(16, 14), Parent = panel })
	UI.label({
		Text = perk.title,
		TextSize = 32,
		Role = "title",
		Align = "Left",
		Position = UDim2.fromOffset(80, 8),
		Size = UDim2.fromOffset(166, 36),
		Parent = panel,
	})
	local now =
		UI.label({ TextSize = 18, Tone = "soft", Align = "Left", Position = UDim2.fromOffset(80, 44), Size = UDim2.fromOffset(166, 24), Parent = panel })
	local bar = UI.bar({ Position = UDim2.fromOffset(12, 75), Size = UDim2.fromOffset(230, 26), Color = color, TextSize = 19, Value = 0, Parent = panel })
	UI.label({ Text = `NEXT: {perk.blurb}`, TextSize = 17, Position = UDim2.fromOffset(8, 104), Size = UDim2.fromOffset(238, 26), Parent = panel })
	local price: any
	price = menu.priceButton({
		TextSize = 38,
		Position = UDim2.fromOffset(12, 136),
		Size = UDim2.fromOffset(230, 52),
		OnClick = function()
			menu.act({ button = price.button, label = price.label, name = "BuyPerk", data = { id = perk.id }, sound = "Purchase" })
		end,
		Parent = panel,
	})
	return { perk = perk, bar = bar, now = now, price = price }
end

function Page.build(menu: any, area: Frame, section: string?): any
	if section == "boosts" then
		return Boosts.build(menu, area)
	end
	local cards: { Card } = {}
	for i, perk in Weapons.perks do
		cards[i] = buildCard(menu, area, perk, i)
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
