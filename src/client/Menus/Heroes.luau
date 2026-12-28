--!strict
-- The HEROES page: who you can be, the bonus, the ability a run starts with and the ultimate, in words. Its other parts, trails and kill effects, are Menus/Style.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Style = require(script.Parent.Style)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Page = {
	title = "HEROES",
	parts = { { section = "heroes", text = "HEROES" }, { section = "trail", text = "TRAILS" }, { section = "burst", text = "KILL EFFECTS" } },
}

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

-- `small` = the size of the heading and of the words under the name
local function buildInfo(side: Frame, x: number, y: number, wide: number, height: number, heading: string, icon: string, color: Color3, small: Vector2): Info
	local panel = UI.panel({ Name = heading, Color = color, Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(wide, height), Parent = side })
	UI.icon(icon, 54, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 12, 0.5, 0), Parent = panel })
	UI.label({
		Text = heading,
		TextSize = small.X,
		Tone = "soft",
		Align = "Left",
		Position = UDim2.fromOffset(78, 6),
		Size = UDim2.fromOffset(wide - 88, 20),
		Parent = panel,
	})
	return {
		title = UI.label({
			TextSize = 28,
			Role = "title",
			Tone = "strong",
			Align = "Left",
			Position = UDim2.fromOffset(78, 24),
			Size = UDim2.fromOffset(wide - 88, 32),
			Parent = panel,
		}),
		words = UI.label({
			TextSize = small.Y,
			Align = "Left",
			Wrap = true,
			Position = UDim2.fromOffset(78, 56),
			Size = UDim2.fromOffset(wide - 88, height - 60),
			Parent = panel,
		}),
	}
end

function Page.build(menu: any, area: Frame, section: string?): any
	if section == "trail" or section == "burst" then
		return Style.build(menu, area, section)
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
	end, { strip = 132 })
	local side: Frame = show.side
	local theme = UI.themeOf(area) :: UI.Theme
	local wide = side.Size.X.Offset - 8 -- of everything in it
	local bonus = UI.label({ TextSize = 32, Role = "title", Tone = "good", Size = UDim2.fromOffset(372, 40), Parent = show.foot })
	local tall: boolean = menu.upright()
	local deal: Frame = show.deal
	local small = if tall then Vector2.new(18, 18) else Vector2.new(16, 17)
	local half = (wide - 10) / 2
	-- upright side by side, under the stage
	local starts = if tall
		then buildInfo(side, 4, 0, half, 128, "RUN STARTS WITH", "star", theme.card, small)
		else buildInfo(side, 4, 0, wide, 92, "STARTS EVERY RUN WITH", "star", theme.card, small)
	local ultimate = if tall
		then buildInfo(side, 14 + half, 0, half, 128, "ULTIMATE", "flame", theme.card2, small)
		else buildInfo(side, 4, 104, wide, 110, "ULTIMATE", "flame", theme.card2, small)
	local how = "FILL THE ULTIMATE BY DEFEATING MONSTERS"
	if not tall then
		UI.label({ Text = how, TextSize = 17, Position = UDim2.fromOffset(4, 222), Size = UDim2.fromOffset(wide, 24), Parent = side })
	end
	local missing = UI.label({ TextSize = 20, Position = UDim2.fromOffset(4, if tall then 4 else 290), Size = UDim2.fromOffset(wide, 28), Parent = deal })

	local main: any
	main = menu.priceButton({
		Name = "Main",
		TextSize = 42,
		Position = UDim2.fromOffset(4, if tall then 40 else 330),
		Size = UDim2.fromOffset(wide, if tall then 88 else 84),
		OnClick = function()
			if profile.heroes[chosen.id] then
				menu.act({ button = main.button, label = main.label, name = "EquipHero", data = { id = chosen.id }, sound = "CardPick" })
			elseif chosen.robux then
				menu.buy(main.button, main.label, Economy.HERO_PASSES[chosen.id])
			else
				menu.act({ button = main.button, label = main.label, name = "BuyHero", data = { id = chosen.id }, sound = "Purchase", quiet = true })
			end
		end,
		Parent = deal,
	})

	function paint()
		bonus.Text = chosen.bonus
		local ability = chosen.ability and Weapons.abilityById[chosen.ability]
		starts.title.Text = if ability then ability.title else "JUST THE GUN"
		starts.words.Text = if ability then ability.blurb else "ALL ABILITIES ARE FOUND IN THE RUN"
		ultimate.title.Text = chosen.ultTitle
		ultimate.words.Text = chosen.ultBlurb
		missing.Text = if tall then how else ""
		if profile.hero == chosen.id then
			main.set("EQUIPPED", nil, false)
		elseif profile.heroes[chosen.id] then
			main.set("EQUIP", nil, true, "teal")
		elseif chosen.robux then
			main.set(`GET IT {robuxPrices[chosen.id] or ""}`, nil, menu.onSale(Economy.HERO_PASSES[chosen.id]), "teal")
		else
			local short = chosen.coins - profile.coins
			main.set(`BUY {UI.number(chosen.coins)}`, "coin", short <= 0, "yellow")
			missing.Text = if short > 0 then `NEED {UI.number(short)} MORE COINS` elseif tall then how else ""
		end
	end

	for id, key in Economy.HERO_PASSES do
		menu.price(key, function(text: string)
			robuxPrices[id] = text
			if profile then
				show.status(id, statusOf(Weapons.heroById[id], profile, text), profile.hero == id, Weapons.heroById[id].bonus)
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
				show.status(hero.id, statusOf(hero, new, robuxPrices[hero.id]), new.hero == hero.id, hero.bonus)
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
