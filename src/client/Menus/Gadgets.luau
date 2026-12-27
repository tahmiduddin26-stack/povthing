--!strict
-- The GADGETS part of the WEAPONS page: what the hero throws by itself in runs. They come free with their planet, or earlier for coins.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Skills = require(ReplicatedStorage.Shared.Skills)
local UI = require(script.Parent.Parent.UI)

local CONFIRM = 3 -- seconds in which the second tap buys

local Gadgets = {}

local function statusOf(gadget: Skills.Gadget, profile: any): string
	if profile.gadget == gadget.id then
		return "EQUIPPED"
	elseif Skills.owns(profile, gadget.id) then
		return "YOURS"
	end
	return `PLANET {gadget.planet}`
end

local function buildFacts(side: Frame): (Skills.Gadget) -> ()
	local rows: { TextLabel } = {}
	for i = 1, 3 do
		local panel = UI.panel({ Name = "Fact", Position = UDim2.fromOffset(4, (i - 1) * 62), Size = UDim2.fromOffset(374, 52), Parent = side })
		rows[i] = UI.label({ TextSize = 24, Role = "title", Position = UDim2.fromOffset(12, 6), Size = UDim2.fromOffset(350, 40), Parent = panel })
	end
	local ready = UI.label({ TextSize = 24, Role = "title", Position = UDim2.fromOffset(4, 192), Size = UDim2.fromOffset(374, 32), Parent = side })
	return function(gadget)
		for i, row in rows do
			row.Text = gadget.facts[i]
		end
		ready.Text = `READY EVERY {gadget.cooldown} SECONDS`
	end
end

function Gadgets.build(menu: any, area: Frame): any
	local profile: any = nil
	local chosen = Skills.gadgets[1]
	local sure = 0 -- until then a second tap buys
	local paint: () -> ()

	local show = menu.showcase(area, Skills.gadgets, function(id: string)
		chosen = Skills.byId[id]
		sure = 0
		if profile then
			paint()
		end
	end)
	local side: Frame = show.side
	local foot = UI.label({ TextSize = 24, Role = "title", Size = UDim2.fromOffset(372, 40), Parent = show.foot })
	local setFacts = buildFacts(side)
	local how = UI.label({ TextSize = 20, Position = UDim2.fromOffset(4, 232), Size = UDim2.fromOffset(374, 32), Parent = side })

	local main: any
	local function buy()
		if os.clock() < sure then
			sure = 0
			menu.act({ button = main.button, label = main.label, name = "BuyGadget", data = { id = chosen.id }, sound = "Purchase" })
			return
		end
		sure = os.clock() + CONFIRM
		local mine, id = sure, chosen.id
		main.set("TAP AGAIN TO BUY", "coin", true, "orange")
		task.delay(CONFIRM, function()
			if sure == mine and chosen.id == id and main.button.Parent then
				sure = 0
				paint()
			end
		end)
	end
	main = menu.priceButton({
		Name = "Main",
		TextSize = 38,
		Position = UDim2.fromOffset(4, 276),
		Size = UDim2.fromOffset(374, 76),
		OnClick = function()
			if Skills.owns(profile, chosen.id) then
				menu.act({ button = main.button, label = main.label, name = "EquipGadget", data = { id = chosen.id }, sound = "CardPick" })
			else
				buy()
			end
		end,
		Parent = side,
	})

	function paint()
		local owned = Skills.owns(profile, chosen.id)
		setFacts(chosen)
		foot.Text = if owned then "YOURS" else `FREE AT PLANET {chosen.planet}`
		if profile.gadget == chosen.id then
			main.set("EQUIPPED", nil, false)
		elseif owned then
			main.set("EQUIP", nil, true, "teal")
		else
			main.set(`BUY NOW {UI.number(chosen.coins)}`, "coin", profile.coins >= chosen.coins, "yellow")
		end
		local missing = chosen.coins - profile.coins
		if profile.unlocked < Skills.GADGET_PLANET then
			how.Text = `OPENS ON PLANET {Skills.GADGET_PLANET}, THROWS BY ITSELF`
		elseif not owned and missing > 0 then
			how.Text = `NEED {UI.number(missing)} MORE COINS`
		else
			how.Text = "THROWS ITSELF AT THE BIGGEST CROWD"
		end
	end

	return {
		first = main.button,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			sure = 0
			for _, gadget in Skills.gadgets do
				show.status(gadget.id, statusOf(gadget, new), new.gadget == gadget.id)
			end
			if opening then
				show.pick(new.gadget)
			else
				paint()
			end
		end,
	}
end

return Gadgets
