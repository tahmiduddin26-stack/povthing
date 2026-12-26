--!strict
-- The INDEX page: all 110 monsters by family. Black shapes until you met them, coins for defeating many of the same kind.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Worlds = require(ReplicatedStorage.Shared.Worlds)

type Cell = { button: TextButton, plate: Frame, count: TextLabel, set: (string?, boolean?) -> (), badge: (string?) -> () }

local C = UI.Colors
local COLUMNS = 4
local CELL = Vector2.new(164, 106)
local CELLS = 11 -- monsters in a family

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

function Page.build(menu: any, area: Frame): any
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
			TextSize = 26,
			Cut = 10,
			Variant = "plain",
			Sound = "Tab",
			Position = UDim2.fromOffset((f - 1) * 70, 0),
			Size = UDim2.fromOffset(62, 44),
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
			Position = UDim2.fromOffset((i - 1) % COLUMNS * (CELL.X + 12), 60 + (i - 1) // COLUMNS * (CELL.Y + 14)),
			Size = UDim2.fromOffset(CELL.X, CELL.Y),
			OnClick = function()
				chosen = bySet[Worlds.families[chosenFamily].id][i].model
				paint()
			end,
			Parent = area,
		})
		local plate = UI.plate({ Color = C.White, Position = UDim2.fromOffset(9, 8), Size = UDim2.fromOffset(CELL.X - 18, 70), Parent = button })
		local _, set = menu.model({ Position = UDim2.fromOffset(32, 2), Size = UDim2.fromOffset(100, 80), Spin = false, Parent = button })
		local count = UI.label({ TextSize = 18, Position = UDim2.fromOffset(6, 80), Size = UDim2.fromOffset(CELL.X - 12, 22), Parent = button })
		cells[i] = { button = button, plate = plate, count = count, set = set, badge = UI.badge(button) }
	end
	local theme = UI.themeOf(area) :: UI.Theme
	local total = UI.panel({
		Name = "Total",
		Color = theme.card2,
		Position = UDim2.fromOffset(3 * (CELL.X + 12), 60 + 2 * (CELL.Y + 14)),
		Size = UDim2.fromOffset(CELL.X, CELL.Y),
		Parent = area,
	})
	local familyTitle = UI.label({ TextSize = 28, Role = "title", Position = UDim2.fromOffset(6, 6), Size = UDim2.fromOffset(CELL.X - 12, 32), Parent = total })
	local familyMet = UI.label({ TextSize = 32, Role = "title", Position = UDim2.fromOffset(6, 38), Size = UDim2.fromOffset(CELL.X - 12, 36), Parent = total })
	local met = UI.label({ TextSize = 18, Tone = "soft", Position = UDim2.fromOffset(6, 76), Size = UDim2.fromOffset(CELL.X - 12, 24), Parent = total })

	-- THE CHOSEN ONE, right
	local detail = UI.panel({ Name = "Detail", Position = UDim2.fromOffset(716, 0), Size = UDim2.fromOffset(344, 418), Parent = area })
	local plate = UI.plate({ Color = C.White, Position = UDim2.fromOffset(16, 78), Size = UDim2.fromOffset(312, 168), Parent = detail })
	UI.rays(plate, C.White, 160, { ImageTransparency = 0.6 })
	local title = UI.label({ TextSize = 38, Role = "title", Position = UDim2.fromOffset(10, 8), Size = UDim2.fromOffset(324, 44), Parent = detail })
	local kind = UI.label({ TextSize = 18, Position = UDim2.fromOffset(10, 52), Size = UDim2.fromOffset(324, 24), Parent = detail })
	local _, setBig = menu.model({ Position = UDim2.fromOffset(82, 77), Size = UDim2.fromOffset(180, 170), Parent = detail })
	local bar = UI.bar({ Position = UDim2.fromOffset(16, 256), Size = UDim2.fromOffset(312, 28), Color = C.Teal, TextSize = 22, Value = 0, Parent = detail })
	local claim: any, all: any
	claim = menu.priceButton({
		TextSize = 30,
		Position = UDim2.fromOffset(16, 294),
		Size = UDim2.fromOffset(312, 52),
		OnClick = function()
			menu.act({ button = claim.button, label = claim.label, name = "ClaimIndex", data = { monster = chosen }, sound = "Coins" })
		end,
		Parent = detail,
	})
	-- everything that waits, of all families
	all = menu.priceButton({
		Name = "ClaimAll",
		TextSize = 30,
		Position = UDim2.fromOffset(16, 354),
		Size = UDim2.fromOffset(312, 52),
		OnClick = function()
			menu.act({ button = all.button, label = all.label, name = "ClaimAllIndex", sound = "Purchase", pay = all.button })
		end,
		Parent = detail,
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
		plate.BackgroundColor3 = UI.plateColor(info.color)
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
