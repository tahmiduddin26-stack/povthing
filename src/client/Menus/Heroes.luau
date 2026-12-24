--!strict
-- The HEROES page: who you can be, the bonus, the ability a run starts with and the ultimate, in words. Its second part is Menus/Style.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Style = require(script.Parent.Style)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Page = { title = "HEROES", parts = { { section = "heroes", text = "HEROES" }, { section = "style", text = "STYLE" } } }

type Info = { title: TextLabel, words: TextLabel }

-- `robuxPrice` = what a Robux hero costs, as the store words it
local function statusOf(hero: Weapons.Hero, profile: any, robuxPrice: string?): string
	if profile.hero == hero.id then
		return "EQUIPPED"
	elseif profile.heroes[hero.id] then
		return "YOURS"
	elseif hero.robux then
		return robuxPrice or ""
	end
	return `{UI.number(hero.coins)} COINS`
end

local function buildInfo(side: Frame, y: number, height: number, heading: string, icon: string, color: Color3): Info
	local panel = UI.panel({ Name = heading, Color = color, Position = UDim2.fromOffset(4, y), Size = UDim2.fromOffset(374, height), Parent = side })
	UI.icon(icon, 54, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 12, 0.5, 0), Parent = panel })
	UI.label({
		Text = heading,
		TextSize = 16,
		Tone = "soft",
		Align = "Left",
		Position = UDim2.fromOffset(78, 6),
		Size = UDim2.fromOffset(286, 20),
		Parent = panel,
	})
	return {
		title = UI.label({
			TextSize = 28,
			Role = "title",
			Tone = "strong",
			Align = "Left",
			Position = UDim2.fromOffset(78, 24),
			Size = UDim2.fromOffset(286, 32),
			Parent = panel,
		}),
		words = UI.label({
			TextSize = 17,
			Align = "Left",
			Wrap = true,
			Position = UDim2.fromOffset(78, 56),
			Size = UDim2.fromOffset(286, height - 60),
			Parent = panel,
		}),
	}
end

function Page.build(menu: any, area: Frame, section: string?): any
	if section == "style" then
		return Style.build(menu, area)
	end
	local profile: any = nil
	local chosen: Weapons.Hero = Weapons.heroes[1]
	local robuxPrices: { [string]: string } = {}
	local paint: () -> ()

	local show = menu.showcase(area, Weapons.heroes, function(id: string)
		chosen = Weapons.heroById[id]
		if profile then
			paint()
		end
	end)
	local side: Frame = show.side
	local theme = UI.themeOf(area) :: UI.Theme
	local bonus = UI.label({ TextSize = 32, Role = "title", Tone = "good", Size = UDim2.fromOffset(372, 40), Parent = show.foot })
	local starts = buildInfo(side, 0, 92, "STARTS EVERY RUN WITH", "star", theme.card)
	local ultimate = buildInfo(side, 104, 110, "ULTIMATE", "flame", theme.card2)
	UI.label({
		Text = "FILL THE ULTIMATE BY DEFEATING MONSTERS",
		TextSize = 17,
		Position = UDim2.fromOffset(4, 222),
		Size = UDim2.fromOffset(374, 24),
		Parent = side,
	})
	local missing = UI.label({ TextSize = 20, Position = UDim2.fromOffset(4, 290), Size = UDim2.fromOffset(374, 28), Parent = side })

	local main: any
	main = menu.priceButton({
		Name = "Main",
		TextSize = 42,
		Position = UDim2.fromOffset(4, 330),
		Size = UDim2.fromOffset(374, 84),
		OnClick = function()
			if profile.heroes[chosen.id] then
				menu.act({ button = main.button, label = main.label, name = "EquipHero", data = { id = chosen.id }, sound = "CardPick" })
			elseif chosen.robux then
				menu.buy(main.button, main.label, Economy.HERO_PASSES[chosen.id])
			else
				menu.act({ button = main.button, label = main.label, name = "BuyHero", data = { id = chosen.id }, sound = "Purchase", quiet = true })
			end
		end,
		Parent = side,
	})

	function paint()
		bonus.Text = chosen.bonus
		local ability = chosen.ability and Weapons.abilityById[chosen.ability]
		starts.title.Text = if ability then ability.title else "JUST THE GUN"
		starts.words.Text = if ability then ability.blurb else "ALL ABILITIES ARE FOUND IN THE RUN"
		ultimate.title.Text = chosen.ultTitle
		ultimate.words.Text = chosen.ultBlurb
		missing.Text = ""
		if profile.hero == chosen.id then
			main.set("EQUIPPED", nil, false)
		elseif profile.heroes[chosen.id] then
			main.set("EQUIP", nil, true, "teal")
		elseif chosen.robux then
			main.set(`GET IT {robuxPrices[chosen.id] or ""}`, nil, menu.onSale(Economy.HERO_PASSES[chosen.id]), "teal")
		else
			local short = chosen.coins - profile.coins
			main.set(`BUY {UI.number(chosen.coins)}`, "coin", short <= 0, "yellow")
			missing.Text = if short > 0 then `NEED {UI.number(short)} MORE COINS` else ""
		end
	end

	for id, key in Economy.HERO_PASSES do
		menu.price(key, function(text: string)
			robuxPrices[id] = text
			if profile then
				show.status(id, statusOf(Weapons.heroById[id], profile, text), profile.hero == id)
				if chosen.id == id then
					paint()
				end
			end
		end)
	end

	return {
		first = main.button,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			for _, hero in Weapons.heroes do
				show.status(hero.id, statusOf(hero, new, robuxPrices[hero.id]), new.hero == hero.id)
			end
			if opening then
				show.pick(new.hero)
			else
				paint()
			end
		end,
	}
end

return Page
