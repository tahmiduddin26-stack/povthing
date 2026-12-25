--!strict
-- The WEAPONS page: every gun, what it is good at, its level, one big button to buy or upgrade it with coins,
-- and what it costs with Robux, at level 1 and at max level. Its second part is Menus/Gadgets.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Gadgets = require(script.Parent.Gadgets)
local UI = require(script.Parent.Parent.UI)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local C = UI.Colors

local Page = { title = "WEAPONS", parts = { { section = "guns", text = "GUNS" }, { section = "gadgets", text = "GADGETS" } } }

local function growth(level: number): number
	return 1 + (level - 1) * Weapons.GUN_DAMAGE_PER_LEVEL
end

-- damage a second when everything hits
local function power(gun: Weapons.Gun, level: number): number
	return gun.damage * gun.count * gun.rate * growth(level)
end

-- how many monsters one shot can reach
local function crowd(gun: Weapons.Gun): number
	return if gun.kind == "rocket" then gun.radius elseif gun.kind == "chain" then gun.count else gun.count * (gun.pierce + 1)
end

type Stat = { title: string, color: Color3, value: (Weapons.Gun, number) -> number, words: ((Weapons.Gun, number) -> string)?, most: number }
local STATS: { Stat } = {
	{
		title = "DAMAGE",
		color = C.Orange,
		value = power,
		words = function(gun, level)
			return UI.number(math.floor(power(gun, level) + 0.5))
		end,
		most = 0,
	},
	{
		title = "SPEED",
		color = C.Yellow,
		value = function(gun)
			return gun.rate
		end,
		most = 0,
	},
	{
		title = "RANGE",
		color = C.Teal,
		value = function(gun)
			return gun.range
		end,
		most = 0,
	},
	{ title = "CROWDS", color = C.Pink, value = crowd, most = 0 },
}
for _, stat in STATS do
	for _, gun in Weapons.guns do
		stat.most = math.max(stat.most, stat.value(gun, Weapons.GUN_LEVELS))
	end
end

local function statusOf(gun: Weapons.Gun, profile: any): string
	local level = profile.guns[gun.id]
	if profile.gun == gun.id then
		return `EQUIPPED  LV {level}`
	elseif level then
		return `LEVEL {level}`
	elseif gun.robux then
		return "SPECIAL"
	end
	return `{UI.number(gun.coins)} COINS`
end

function Page.build(menu: any, area: Frame, section: string?): any
	if section == "gadgets" then
		return Gadgets.build(menu, area)
	end
	local profile: any = nil
	local chosen: Weapons.Gun = Weapons.guns[1]
	local robuxPrices: { [string]: string } = {}
	local bars: { UI.Bar } = {}
	local paint: () -> ()

	local show = menu.showcase(area, Weapons.guns, function(id: string)
		chosen = Weapons.gunById[id]
		if profile then
			paint()
		end
	end)
	local side: Frame = show.side
	local levelWords = UI.label({ TextSize = 22, Role = "title", Size = UDim2.fromOffset(372, 24), Parent = show.foot })
	local setPips = menu.pips(show.foot, Weapons.GUN_LEVELS, { Position = UDim2.fromOffset(6, 28), Size = UDim2.fromOffset(360, 12) })

	for i, stat in STATS do
		local y = (i - 1) * 44
		UI.label({
			Text = stat.title,
			TextSize = 24,
			Role = "title",
			Align = "Left",
			Position = UDim2.fromOffset(4, y),
			Size = UDim2.fromOffset(100, 32),
			Parent = side,
		})
		bars[i] =
			UI.bar({ Position = UDim2.fromOffset(110, y + 2), Size = UDim2.fromOffset(266, 28), Color = stat.color, TextSize = 22, Value = 0, Parent = side })
	end

	local nextPanel = UI.panel({
		Name = "Next",
		Color = (UI.themeOf(area) :: UI.Theme).card2,
		Position = UDim2.fromOffset(4, 186),
		Size = UDim2.fromOffset(374, 76),
		Parent = side,
	})
	local nextTitle =
		UI.label({ TextSize = 22, Role = "title", Tone = "strong", Position = UDim2.fromOffset(10, 8), Size = UDim2.fromOffset(354, 26), Parent = nextPanel })
	local nextWords = UI.label({ TextSize = 20, Position = UDim2.fromOffset(10, 38), Size = UDim2.fromOffset(354, 28), Parent = nextPanel })

	local main: any, equip: any
	main = menu.priceButton({
		Name = "Main",
		TextSize = 38,
		Position = UDim2.fromOffset(4, 274),
		Size = UDim2.fromOffset(374, 64),
		OnClick = function()
			local name = if profile.guns[chosen.id] then "UpgradeGun" else "BuyGun"
			menu.act({ button = main.button, label = main.label, name = name, data = { id = chosen.id }, sound = "Purchase", quiet = name == "BuyGun" })
		end,
		Parent = side,
	})
	equip = menu.priceButton({
		Name = "Equip",
		TextSize = 28,
		Position = UDim2.fromOffset(4, 350),
		Size = UDim2.fromOffset(374, 64),
		OnClick = function()
			menu.act({ button = equip.button, label = equip.label, name = "EquipGun", data = { id = chosen.id }, sound = "CardPick" })
		end,
		Parent = side,
	})

	-- WITH ROBUX: the gun at level 1 next to the gun at max level. A gun you own only has the second one, beside EQUIP
	local orWords = UI.label({
		Text = "OR WITH ROBUX",
		TextSize = 22,
		Role = "title",
		Position = UDim2.fromOffset(4, 262),
		Size = UDim2.fromOffset(374, 26),
		Parent = side,
	})
	local function offer(name: string, title: string, variant: string, x: number, keys: { [string]: string })
		local button, price
		button, price = UI.button({
			Name = name,
			Variant = variant,
			TextSize = 32,
			Position = UDim2.fromOffset(x, 294),
			Size = UDim2.fromOffset(182, 120),
			OnClick = function()
				menu.buy(button, price, keys[chosen.id])
			end,
			Parent = side,
		})
		local head = UI.label({ Text = title, TextSize = 26, Role = "title", Size = UDim2.new(1, -16, 0, 30), Parent = button })
		local words = UI.label({ TextSize = 18, Position = UDim2.fromOffset(8, 42), Size = UDim2.new(1, -16, 0, 24), Parent = button })
		return function(level: number?) -- nil = not on offer
			button.Visible = level ~= nil
			if not level then
				return
			end
			local key = keys[chosen.id]
			local small = profile.guns[chosen.id] ~= nil
			button.Position = UDim2.fromOffset(x, if small then 350 else 294)
			button.Size = UDim2.fromOffset(182, if small then 64 else 120)
			head.Position = UDim2.fromOffset(8, if small then 4 else 10)
			words.Visible = not small
			words.Text = `DAMAGE {UI.number(math.floor(power(chosen, level) + 0.5))}`
			price.Position = UDim2.fromOffset(8, if small then 30 else 70)
			price.Size = UDim2.new(1, -16, 0, if small then 30 else 40)
			price.Text = if menu.onSale(key) then robuxPrices[key] or "" else "COMING SOON"
			UI.setEnabled(button, menu.onSale(key))
		end
	end
	local offerFirst = offer("RobuxFirst", "LEVEL 1", "card", 4, Economy.GUN_PASSES)
	local offerMax = offer("RobuxMax", "MAX LEVEL", "teal", 196, Economy.GUN_MAX)

	local function paintOwned(level: number)
		local top = level >= Weapons.GUN_LEVELS
		if top then
			nextTitle.Text = "MAX LEVEL"
			nextWords.Text = "AS STRONG AS IT GETS"
			main.set("MAX LEVEL", nil, false)
		else
			nextTitle.Text = `LEVEL {level + 1} GIVES`
			nextWords.Text = `DAMAGE {UI.number(math.floor(power(chosen, level) + 0.5))} > {UI.number(math.floor(power(chosen, level + 1) + 0.5))}`
			local cost = Weapons.gunUpgradeCost(chosen, level)
			main.set(`UPGRADE {UI.number(cost)}`, "coin", profile.coins >= cost, "yellow")
		end
		equip.button.Size = UDim2.fromOffset(if top then 374 else 182, 64)
		local on = profile.gun == chosen.id
		equip.set(if on then "EQUIPPED" else "EQUIP", nil, not on, "teal")
		offerFirst(nil)
		offerMax(if top then nil else Weapons.GUN_LEVELS)
	end

	local function paintNew()
		if chosen.robux then
			nextTitle.Text = "SPECIAL GUN"
			nextWords.Text = "ROBUX ONLY, YOURS FOREVER"
		else
			local cost = chosen.coins
			main.set(`BUY {UI.number(cost)}`, "coin", profile.coins >= cost, "yellow")
		end
		offerFirst(1)
		offerMax(Weapons.GUN_LEVELS)
	end

	function paint()
		local level: number? = profile.guns[chosen.id]
		levelWords.Text = if level then `LEVEL {level} / {Weapons.GUN_LEVELS}` else "NOT YOURS YET"
		setPips(level or 0)
		for i, stat in STATS do
			bars[i].set(stat.value(chosen, level or 1) / stat.most, 0.25)
			bars[i].label.Text = if stat.words then stat.words(chosen, level or 1) else ""
		end
		local new = level == nil
		nextPanel.Visible = not new or chosen.robux == true
		main.button.Visible = not new or not chosen.robux
		main.button.Position = UDim2.fromOffset(4, if new then 188 else 274)
		equip.button.Visible = not new
		orWords.Visible = new and not chosen.robux
		if level then
			paintOwned(level)
		else
			paintNew()
		end
	end

	for _, keys in { Economy.GUN_PASSES, Economy.GUN_MAX } do
		for id, key in keys do
			menu.price(key, function(text: string)
				robuxPrices[key] = text
				if profile and chosen.id == id then
					paint()
				end
			end)
		end
	end

	return {
		first = main.button,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			for _, gun in Weapons.guns do
				show.status(gun.id, statusOf(gun, new), new.gun == gun.id)
			end
			if opening then
				show.pick(new.gun)
			else
				paint()
			end
		end,
	}
end

return Page
