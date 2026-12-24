--!strict
-- The WEAPONS page: every gun, what it is good at, its level, and one big button to buy or upgrade it. Its second part is Menus/Gadgets.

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

local function robuxKey(id: string): string
	return Economy.GUN_PASSES[id] or ""
end

local function statusOf(gun: Weapons.Gun, profile: any): string
	local level = profile.guns[gun.id]
	if profile.gun == gun.id then
		return `EQUIPPED  LV {level}`
	elseif level then
		return `LEVEL {level}`
	elseif gun.robux then
		return "SPECIAL"
	elseif gun.gems > 0 then
		return `{UI.number(gun.gems)} GEMS`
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
		Position = UDim2.fromOffset(4, 276),
		Size = UDim2.fromOffset(374, 76),
		OnClick = function()
			local gun = chosen
			if profile.guns[gun.id] then
				menu.act({ button = main.button, label = main.label, name = "UpgradeGun", data = { id = gun.id }, sound = "Purchase" })
			elseif gun.robux then
				menu.buy(main.button, main.label, robuxKey(gun.id))
			else
				menu.act({ button = main.button, label = main.label, name = "BuyGun", data = { id = gun.id }, sound = "Purchase", quiet = true })
			end
		end,
		Parent = side,
	})
	equip = menu.priceButton({
		Name = "Equip",
		TextSize = 30,
		Position = UDim2.fromOffset(4, 362),
		Size = UDim2.fromOffset(374, 52),
		OnClick = function()
			if profile.guns[chosen.id] then
				menu.act({ button = equip.button, label = equip.label, name = "EquipGun", data = { id = chosen.id }, sound = "CardPick" })
			else
				menu.buy(equip.button, equip.label, robuxKey(chosen.id))
			end
		end,
		Parent = side,
	})

	local function paintNext(level: number?)
		if not level then
			nextTitle.Text = "GROWS WITH YOU"
			nextWords.Text = `{Weapons.GUN_LEVELS} LEVELS OF MORE DAMAGE`
		elseif level >= Weapons.GUN_LEVELS then
			nextTitle.Text = "MAX LEVEL"
			nextWords.Text = "AS STRONG AS IT GETS"
		else
			nextTitle.Text = `LEVEL {level + 1} GIVES`
			nextWords.Text = `DAMAGE {UI.number(math.floor(power(chosen, level) + 0.5))} > {UI.number(math.floor(power(chosen, level + 1) + 0.5))}`
		end
	end

	local function paintMain(level: number?)
		if level then
			if level >= Weapons.GUN_LEVELS then
				main.set("MAX LEVEL", nil, false)
			else
				local cost = Weapons.gunUpgradeCost(level)
				main.set(`UPGRADE {UI.number(cost)}`, "coin", profile.coins >= cost, "yellow")
			end
		elseif chosen.robux then
			main.set(`GET IT {robuxPrices[chosen.id] or ""}`, nil, menu.onSale(robuxKey(chosen.id)), "teal")
		elseif chosen.gems > 0 then
			main.set(`BUY {UI.number(chosen.gems)}`, "gem", profile.gems >= chosen.gems, "yellow")
		else
			main.set(`BUY {UI.number(chosen.coins)}`, "coin", profile.coins >= chosen.coins, "yellow")
		end
	end

	-- the small button equips a gun you own, and buys one you do not with Robux
	local function paintEquip(level: number?)
		if profile.gun == chosen.id then
			equip.set("EQUIPPED", nil, false)
		elseif level then
			equip.set("EQUIP", nil, true, "teal")
		elseif chosen.robux then
			equip.set("YOURS FOREVER", nil, false)
		elseif menu.onSale(robuxKey(chosen.id)) then
			equip.set(`OR BUY {robuxPrices[chosen.id] or ""}`, nil, true, "teal")
		else
			local currency = if chosen.gems > 0 then "gems" else "coins"
			local missing = (chosen :: any)[currency] - profile[currency]
			equip.set(if missing > 0 then `NEED {UI.number(missing)} MORE {string.upper(currency)}` else "YOU CAN BUY IT!", nil, false)
		end
	end

	function paint()
		local level: number? = profile.guns[chosen.id]
		levelWords.Text = if level then `LEVEL {level} / {Weapons.GUN_LEVELS}` else "NOT YOURS YET"
		setPips(level or 0)
		for i, stat in STATS do
			bars[i].set(stat.value(chosen, level or 1) / stat.most, 0.25)
			bars[i].label.Text = if stat.words then stat.words(chosen, level or 1) else ""
		end
		paintNext(level)
		paintMain(level)
		paintEquip(level)
	end

	for id, key in Economy.GUN_PASSES do
		menu.price(key, function(text: string)
			robuxPrices[id] = text
			if profile and chosen.id == id then
				paint()
			end
		end)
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
