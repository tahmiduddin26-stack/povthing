--!strict
-- The INDEX page: all 110 monsters by family. Black shapes until you met them, coins for defeating many of the same kind.
-- Grid left and the chosen one right. Upright the chosen one is on a stage on top, then the families in two rows, the grid, and the buttons below.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Stand = require(script.Parent.Stand)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Worlds = require(ReplicatedStorage.Shared.Worlds)

type Cell = { button: TextButton, plate: Frame, count: TextLabel, set: (string?, boolean?) -> (), badge: (string?) -> () }
type Box = { at: UDim2, size: UDim2 }
-- where everything goes. chip, cell and total: inside their own button or panel
type Places = {
	chip: { top: number, columns: number, size: Vector2, step: Vector2, text: number },
	cell: { top: number, size: Vector2, step: Vector2, plate: Box, model: Box, count: Box, text: number },
	total: { title: Box, family: Box, all: Box, titleText: number, familyText: number, allText: number },
	detail: Box,
	plate: Box,
	title: Box,
	kind: Box,
	model: Box,
	bar: Box,
	claim: Box,
	claimAll: Box,
	text: { title: number, kind: number, bar: number, claim: number },
}

local C = UI.Colors
local COLUMNS = 4
local CELLS = 11 -- monsters in a family
local DEAL = 100 -- upright: height of the bar with the buttons

local Page = { title = "INDEX" }

local firstHome: { [string]: string } = {} -- the first planet a monster lives on
local firstPlanet: { [string]: number } = {} -- the first planet of a family
for i, world in Worlds.list do
	firstPlanet[world.family] = firstPlanet[world.family] or i
	for _, list in { world.regulars, world.elites, { world.final } } do
		for _, model in list do
			firstHome[model] = firstHome[model] or world.title
		end
	end
end

local bySet: { [string]: { Monsters.Monster } } = {}
for _, monster in Monsters.list do
	bySet[monster.set] = bySet[monster.set] or {}
	table.insert(bySet[monster.set], monster)
end

-- the next step: kills needed and level 1 coins for it, nil when all are claimed
local function nextStep(model: string, profile: any): { kills: number, coins: number }?
	return Economy.INDEX[Monsters.byName[model].tier][(profile.indexClaimed[model] or 0) + 1]
end

local function claimable(model: string, profile: any): boolean
	local step = nextStep(model, profile)
	return step ~= nil and (profile.index[model] or 0) >= step.kills
end

function Page.ready(_: any, profile: any): number
	local count = 0
	for model in profile.index do
		if Monsters.byName[model] and claimable(model, profile) then
			count += 1
		end
	end
	return count
end

-- opens where there is something to claim, else at the family of the newest planet
local function firstFamily(profile: any): number
	for f, family in Worlds.families do
		for _, monster in bySet[family.id] do
			if claimable(monster.model, profile) then
				return f
			end
		end
	end
	local newest = Worlds.list[math.clamp(profile.unlocked, 1, Worlds.COUNT)].family
	for f, family in Worlds.families do
		if family.id == newest then
			return f
		end
	end
	return 1
end

local function box(x: number, y: number, width: number, height: number): Box
	return { at = UDim2.fromOffset(x, y), size = UDim2.fromOffset(width, height) }
end

local function wide(): Places
	return {
		chip = { top = 0, columns = 10, size = Vector2.new(62, 44), step = Vector2.new(70, 0), text = 26 },
		cell = {
			top = 60,
			size = Vector2.new(164, 106),
			step = Vector2.new(176, 120),
			plate = box(9, 8, 146, 70),
			model = box(32, 2, 100, 80),
			count = box(6, 80, 152, 22),
			text = 18,
		},
		total = { title = box(6, 6, 152, 32), family = box(6, 38, 152, 36), all = box(6, 76, 152, 24), titleText = 28, familyText = 32, allText = 18 },
		detail = box(716, 0, 344, 418),
		plate = box(16, 78, 312, 168),
		title = box(10, 8, 324, 44),
		kind = box(10, 52, 324, 24),
		model = box(82, 77, 180, 170),
		bar = box(16, 256, 312, 28),
		claim = box(16, 294, 312, 52),
		claimAll = box(16, 354, 312, 52),
		text = { title = 38, kind = 18, bar = 22, claim = 30 },
	}
end

local function tall(area: Frame): Places
	local width, height = area.Size.X.Offset, area.Size.Y.Offset
	local stage = height - DEAL - 10 - 562 -- over two rows of families and three of monsters
	local half = (width - 18) / 2
	return {
		chip = { top = stage + 24, columns = 5, size = Vector2.new((width - 40) // 5, 56), step = Vector2.new((width - 40) // 5 + 10, 66), text = 34 },
		cell = {
			top = stage + 156,
			size = Vector2.new(157, 124),
			step = Vector2.new(167, 134),
			plate = box(9, 8, 139, 82),
			model = box(24, -2, 110, 98),
			count = box(6, 93, 145, 26),
			text = 22,
		},
		total = { title = box(6, 6, 145, 32), family = box(6, 38, 145, 44), all = box(6, 84, 145, 32), titleText = 30, familyText = 44, allText = 24 },
		detail = box(0, 0, width, stage),
		plate = box(0, 0, width, stage),
		title = box(12, 8, width - 24, 56),
		kind = box(12, 64, width - 24, 32),
		model = box((width - stage + 150) / 2, 80, stage - 150, stage - 150),
		bar = box((width - 420) / 2, stage - 58, 420, 44),
		claim = box(4, 10, half, 84),
		claimAll = box(14 + half, 10, half, 84),
		text = { title = 56, kind = 26, bar = 30, claim = 36 },
	}
end

function Page.build(menu: any, area: Frame): any
	local upright: boolean = menu.upright()
	local places = if upright then tall(area) else wide()
	local tab, grid = places.chip, places.cell
	local profile: any = nil
	local chosenFamily = 0
	local chosen = ""
	local chips: { { button: TextButton, badge: (string?) -> () } } = {}
	local cells: { Cell } = {}
	local paint: () -> ()

	local function openFamily(f: number)
		chosenFamily = f
		chosen = bySet[Worlds.families[f].id][1].model
		paint()
	end

	for f in Worlds.families do
		local button = UI.button({
			Name = `Family{f}`,
			Text = tostring(f),
			TextSize = tab.text,
			Cut = 10,
			Variant = "plain",
			Sound = "Tab",
			Position = UDim2.fromOffset((f - 1) % tab.columns * tab.step.X, tab.top + (f - 1) // tab.columns * tab.step.Y),
			Size = UDim2.fromOffset(tab.size.X, tab.size.Y),
			OnClick = function()
				openFamily(f)
			end,
			Parent = area,
		})
		chips[f] = { button = button, badge = UI.badge(button) }
	end
	for i = 1, CELLS do
		local button = UI.button({
			Name = `Monster{i}`,
			Variant = "card",
			Position = UDim2.fromOffset((i - 1) % COLUMNS * grid.step.X, grid.top + (i - 1) // COLUMNS * grid.step.Y),
			Size = UDim2.fromOffset(grid.size.X, grid.size.Y),
			OnClick = function()
				chosen = bySet[Worlds.families[chosenFamily].id][i].model
				paint()
			end,
			Parent = area,
		})
		local plate = UI.plate({ Color = C.White, Position = grid.plate.at, Size = grid.plate.size, Parent = button })
		local _, set = menu.model({ Position = grid.model.at, Size = grid.model.size, Spin = false, Parent = button })
		local count = UI.label({ TextSize = grid.text, Position = grid.count.at, Size = grid.count.size, Parent = button })
		cells[i] = { button = button, plate = plate, count = count, set = set, badge = UI.badge(button) }
	end
	local theme = UI.themeOf(area) :: UI.Theme
	local sum = places.total
	local total = UI.panel({
		Name = "Total",
		Color = theme.card2,
		Position = UDim2.fromOffset(3 * grid.step.X, grid.top + 2 * grid.step.Y),
		Size = UDim2.fromOffset(grid.size.X, grid.size.Y),
		Parent = area,
	})
	local familyTitle = UI.label({ TextSize = sum.titleText, Role = "title", Position = sum.title.at, Size = sum.title.size, Parent = total })
	local familyMet = UI.label({ TextSize = sum.familyText, Role = "title", Position = sum.family.at, Size = sum.family.size, Parent = total })
	local met = UI.label({ TextSize = sum.allText, Tone = "soft", Position = sum.all.at, Size = sum.all.size, Parent = total })

	-- THE CHOSEN ONE, right or below
	local text = places.text
	local detail = UI.panel({ Name = "Detail", Cut = if upright then 0 else nil, Position = places.detail.at, Size = places.detail.size, Parent = area })
	local setLight: (Color3) -> ()
	if upright then
		setLight = Stand.light(detail, { bleed = Stand.BLEED, podium = Vector2.new(620, 190), up = 110 })
	else
		local art = UI.panel({ Name = "Art", Cut = 12, Outline = 3, Shadow = 0, Position = places.plate.at, Size = places.plate.size, Parent = detail })
		setLight = Stand.light(art, { cut = 12, podium = Vector2.new(260, 80), up = 38 })
	end
	local deal = if upright then Stand.dealBar(area, DEAL) else detail
	local onStage = if upright then C.White else nil
	local title =
		UI.label({ TextSize = text.title, Role = "title", Color = onStage, ZIndex = 5, Position = places.title.at, Size = places.title.size, Parent = detail })
	local kind = UI.label({ TextSize = text.kind, Color = onStage, ZIndex = 5, Position = places.kind.at, Size = places.kind.size, Parent = detail })
	local _, setBig = menu.model({ Position = places.model.at, Size = places.model.size, Parent = detail })
	local bar = UI.bar({ Position = places.bar.at, Size = places.bar.size, Color = C.Teal, TextSize = text.bar, Value = 0, Parent = detail })
	local claim: any, all: any
	claim = menu.priceButton({
		TextSize = text.claim,
		Position = places.claim.at,
		Size = places.claim.size,
		OnClick = function()
			menu.act({ button = claim.button, label = claim.label, name = "ClaimIndex", data = { monster = chosen }, sound = "Coins" })
		end,
		Parent = deal,
	})
	-- everything that waits, of all families
	all = menu.priceButton({
		Name = "ClaimAll",
		TextSize = text.claim,
		Position = places.claimAll.at,
		Size = places.claimAll.size,
		OnClick = function()
			menu.act({ button = all.button, label = all.label, name = "ClaimAllIndex", sound = "Purchase", pay = all.button })
		end,
		Parent = deal,
	})

	local function paintAll()
		local coins = 0
		for model, kills in profile.index do
			local monster = Monsters.byName[model]
			for tier, step in if monster then Economy.INDEX[monster.tier] else {} do
				coins += if tier > (profile.indexClaimed[model] or 0) and kills >= step.kills then step.coins else 0
			end
		end
		if coins > 0 then
			all.set(`CLAIM ALL {UI.number(Economy.scaledCoins(coins, profile.unlocked))}`, "coin", true, "teal")
		else
			all.set("ALL CLAIMED", nil, false)
		end
	end

	local function paintDetail(info: Worlds.Family)
		local monster = Monsters.byName[chosen]
		local kills = profile.index[chosen]
		title.Text = if kills then monster.title else "???"
		kind.Text = if not kills
			then `LIVES ON {firstHome[chosen] or info.title}`
			elseif monster.tier == "boss" then "BIG BOSS"
			elseif monster.tier == "elite" then "ELITE"
			else string.upper(monster.role)
		setLight(info.color)
		setBig(chosen, kills == nil)
		local step = nextStep(chosen, profile)
		if step then
			bar.set((kills or 0) / step.kills, 0.2)
			bar.label.Text = `{UI.number(math.min(kills or 0, step.kills))} / {step.kills} DEFEATED`
			local coins = UI.number(Economy.scaledCoins(step.coins, profile.unlocked))
			claim.set(if claimable(chosen, profile) then `CLAIM {coins}` else coins, "coin", claimable(chosen, profile), "yellow")
		else
			bar.set(1, 0.2)
			bar.label.Text = `{UI.number(kills or 0)} DEFEATED`
			claim.set("MASTERED!", nil, false)
		end
	end

	function paint()
		local info = Worlds.families[chosenFamily]
		for f, chip in chips do
			local waiting = 0
			local family = Worlds.families[f].id
			for _, monster in bySet[family] do
				if claimable(monster.model, profile) then
					waiting += 1
				end
			end
			chip.badge(if waiting > 0 then tostring(waiting) else nil)
			UI.setVariant(chip.button, if f == chosenFamily then "yellow" elseif (firstPlanet[family] or 1) <= profile.unlocked then "teal" else "gray")
		end
		local metHere = 0
		for i, cell in cells do
			local model = bySet[info.id][i].model
			local kills = profile.index[model]
			cell.set(model, kills == nil)
			cell.plate.BackgroundColor3 = if kills then UI.plateColor(info.color) else theme.off
			metHere += if kills then 1 else 0
			cell.count.Text = if kills then `{UI.number(kills)} DEFEATED` else "???"
			cell.badge(if claimable(model, profile) then "!" else nil)
			UI.setVariant(cell.button, if model == chosen then "yellow" else "card")
		end
		local known = 0
		for model in profile.index do
			if Monsters.byName[model] then
				known += 1
			end
		end
		familyTitle.Text = info.title
		familyMet.Text = `{metHere} / {#bySet[info.id]}`
		met.Text = `ALL: {known} / {#Monsters.list}`
		paintDetail(info)
		paintAll()
	end

	return {
		first = cells[1].button,
		refresh = function(new: any)
			profile = new
			if chosenFamily == 0 then
				openFamily(firstFamily(new))
			else
				paint()
			end
		end,
	}
end

return Page
