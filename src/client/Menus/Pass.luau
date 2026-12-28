--!strict
-- The PASS page: thirty steps side by side, premium rewards on top and free ones below, claimed one by one or all at once.
-- Premium is the golden lane, free the light one. Green waits to be claimed, mint is done.
-- On a phone held upright the chosen reward is on a stage (Menus/Stand), the steps go downwards under it with the lanes side by side,
-- and the buttons are in the bar at the lower edge. A tap on a reward shows it, and claims it when it waits.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Stand = require(script.Parent.Stand)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

type Box = { at: UDim2, size: UDim2 }
-- inside a cell
type CellShape = { size: Vector2, art: Box, icon: number, name: Box, status: Box, plate: { x: number, y: number, wide: number, high: number }, text: Vector2 }
type Cell = { tier: number, premium: boolean, button: TextButton, status: TextLabel, lock: ImageLabel, claimed: boolean }
type Picture = { color: Color3, model: string?, big: string } -- `big` stands on the stage
type Lane = { text: string, color: Color3, at: Vector2, size: Vector2 }
-- where everything goes
type Places = {
	tier: Box,
	bar: Box,
	claim: Box,
	premium: Box,
	lanes: { premium: Vector2, free: Vector2, size: Vector2, text: number }, -- their names
	track: Box,
	step: Vector2,
	number: Box,
	premiumAt: Vector2, -- the cells in a step
	freeAt: Vector2,
	cell: CellShape,
	text: { tier: number, bar: number, button: number, number: number },
}

local C = UI.Colors
local STEP = 132 -- lying: width of one step
local GAP = 10
local HIGH = 134 -- lying: height of a cell
local ROW = 112 -- upright: height of one step
local NUMBER = 70 -- upright: room for the step's number left of the lanes
local DEAL = 100 -- upright: height of the bar with the buttons
local STAGE_SHARE = 0.36 -- upright: of the whole page
local SKY, VIOLET = Color3.fromHex("3FB8FF"), Color3.fromHex("B56BFF") -- behind the gold of the free and the premium lane

local Page = { title = "PASS" }

local function box(x: number, y: number, width: number, height: number): Box
	return { at = UDim2.fromOffset(x, y), size = UDim2.fromOffset(width, height) }
end

local function isClaimed(profile: any, tier: number, premium: boolean): boolean
	return (if premium then profile.pass.premium else profile.pass.free)[tier] == true
end

local function claimable(profile: any, tier: number, premium: boolean): boolean
	return Economy.passTier(profile.pass.xp) >= tier and (not premium or profile.pass.owned) and not isClaimed(profile, tier, premium)
end

local function waitingFor(profile: any): { { tier: number, premium: boolean } }
	local list = {}
	for tier = 1, Economy.passTier(profile.pass.xp) do
		for _, premium in { false, true } do
			if claimable(profile, tier, premium) then
				table.insert(list, { tier = tier, premium = premium })
			end
		end
	end
	return list
end

function Page.ready(_: any, profile: any): number
	return #waitingFor(profile)
end

-- REWARDS -----------------------------------------------------------------------------------------------------------

local function rewardOf(tier: number, premium: boolean, unlocked: number): any
	return Economy.scaled(if premium then Economy.PASS_PREMIUM[tier] else Economy.PASS_FREE[tier], unlocked)
end

local function pictureOf(reward: any, tier: number, premium: boolean): Picture
	if reward.hero then
		return { color = Weapons.heroById[reward.hero].color, model = reward.hero, big = reward.hero }
	elseif reward.gun then
		return { color = Weapons.gunById[reward.gun].color, model = reward.gun, big = reward.gun }
	end
	local color = if premium then VIOLET else SKY
	if tier % 5 == 0 then
		local chest = if premium then "LootChestGold" else "LootChestWood"
		return { color = color, model = chest, big = chest }
	end
	return { color = color, model = nil, big = "LootCoinPile" }
end

local function wordsOf(menu: any, reward: any): string
	local words = {}
	for i, part in menu.rewardParts(reward) do
		words[i] = part.text
	end
	return table.concat(words, " + ")
end

-- PLACES ------------------------------------------------------------------------------------------------------------

local function lying(): Places
	return {
		tier = box(2, 2, 150, 48),
		bar = box(166, 9, 330, 34),
		claim = box(516, 0, 200, 52),
		premium = box(732, 0, 326, 52),
		lanes = { premium = Vector2.new(2, 74), free = Vector2.new(2, 74 + HIGH + 38), size = Vector2.new(104, HIGH), text = 26 },
		track = box(114, 66, 950, 344),
		step = Vector2.new(STEP, HIGH * 2 + 38),
		number = box(STEP / 2, HIGH + 6, 54, 26),
		premiumAt = Vector2.zero,
		freeAt = Vector2.new(0, HIGH + 38),
		cell = {
			size = Vector2.new(STEP, HIGH),
			art = box(8, 8, STEP - 16, 58),
			icon = 46,
			plate = { x = 8, y = 71, wide = STEP - 16, high = 54 },
			name = box(10, 72, STEP - 20, 28),
			status = box(10, 98, STEP - 20, 25),
			text = Vector2.new(26, 20),
		},
		text = { tier = 30, bar = 22, button = 28, number = 22 },
	}
end

local function tall(area: Frame, stage: number): Places
	local width, height = area.Size.X.Offset, area.Size.Y.Offset
	local lane = (width - NUMBER - GAP * 2) // 2 -- width of one lane
	local half = (width - 18) / 2
	local head = stage + 12
	local names = head + 64
	local top = names + 50 -- the steps start here
	local premiumX, freeX = NUMBER + GAP, NUMBER + GAP * 2 + lane
	return {
		tier = box(2, head, 180, 52),
		bar = box(198, head + 5, width - 202, 42),
		claim = box(4, 10, half, 84), -- in the bar at the lower edge
		premium = box(14 + half, 10, half, 84),
		lanes = { premium = Vector2.new(premiumX, names), free = Vector2.new(freeX, names), size = Vector2.new(lane, 42), text = 30 },
		track = box(-8, top - 4, width + 22, height - DEAL - 6 - top),
		step = Vector2.new(width, ROW),
		number = box(NUMBER / 2, (ROW - 56) / 2, NUMBER - 4, 56),
		premiumAt = Vector2.new(premiumX, 0),
		freeAt = Vector2.new(freeX, 0),
		cell = {
			size = Vector2.new(lane, ROW),
			art = box(9, 8, 92, 93),
			icon = 68,
			plate = { x = 108, y = 8, wide = lane - 117, high = 93 },
			name = box(112, 14, lane - 125, 42),
			status = box(112, 58, lane - 125, 34),
			text = Vector2.new(38, 28),
		},
		text = { tier = 34, bar = 28, button = 34, number = 34 },
	}
end

-- CELLS -------------------------------------------------------------------------------------------------------------

local function buildCell(menu: any, step: Frame, tier: number, premium: boolean, reward: any, at: Vector2, shape: CellShape, onClick: (Cell) -> ()): Cell
	local cell: Cell
	local button = UI.button({
		Name = if premium then "Premium" else "Free",
		Variant = if premium then "card2" else "card",
		Position = UDim2.fromOffset(at.X, at.Y),
		Size = UDim2.fromOffset(shape.size.X, shape.size.Y),
		OnClick = function()
			onClick(cell)
		end,
		Parent = step,
	})
	local picture = pictureOf(reward, tier, premium)
	local art = Stand.art({ Color = picture.color, Position = shape.art.at, Size = shape.art.size, Parent = button })
	local middle = UDim2.fromScale(0.5, 0.5)
	if picture.model then
		local size = math.min(shape.art.size.X.Offset, shape.art.size.Y.Offset) + 4
		local _, set = menu.model({ AnchorPoint = Vector2.new(0.5, 0.5), Position = middle, Size = UDim2.fromOffset(size, size), Spin = false, Parent = art })
		set(picture.model)
	else
		UI.icon("coin", shape.icon, { AnchorPoint = Vector2.new(0.5, 0.5), Position = middle, Parent = art })
	end
	Stand.namePlate(button, shape.plate.x, shape.plate.y, shape.plate.wide, shape.plate.high)
	UI.label({
		Text = wordsOf(menu, reward),
		TextSize = shape.text.X,
		Role = "title",
		Color = C.White,
		Position = shape.name.at,
		Size = shape.name.size,
		Parent = button,
	})
	cell = {
		tier = tier,
		premium = premium,
		button = button,
		status = UI.label({ TextSize = shape.text.Y, Role = "title", Color = C.Yellow, Position = shape.status.at, Size = shape.status.size, Parent = button }),
		lock = UI.icon("lock", 28, { AnchorPoint = Vector2.new(1, 0), Position = UDim2.new(1, -3, 0, 3), ZIndex = 5, Parent = art }),
		claimed = false,
	}
	return cell
end

local function paintCell(cell: Cell, profile: any, chosen: boolean)
	local waits = claimable(profile, cell.tier, cell.premium)
	local claimed = isClaimed(profile, cell.tier, cell.premium)
	cell.claimed = claimed
	cell.lock.Visible = not claimed and not waits
	cell.status.Text = if claimed then "DONE" elseif waits then "CLAIM" else "LOCKED"
	cell.status.TextColor3 = if claimed then C.Teal else C.Yellow
	local variant = if claimed then "done" elseif waits then "green" elseif cell.premium then "card2" else "card"
	UI.setVariant(cell.button, if chosen then "on" else variant)
end

-- PAGE --------------------------------------------------------------------------------------------------------------

function Page.build(menu: any, area: Frame): any
	local upright: boolean = menu.upright()
	local width = area.Size.X.Offset
	local stageHigh = math.floor(area.Size.Y.Offset * STAGE_SHARE)
	local places = if upright then tall(area, stageHigh) else lying()
	local text = places.text
	local theme = UI.themeOf(area) :: UI.Theme
	local stage: Stand.Stage? = if upright then Stand.stage(menu, area, width, stageHigh) else nil
	local deal = if upright then Stand.dealBar(area, DEAL) else area
	local foot: TextLabel? = if stage then UI.label({ TextSize = 30, Role = "title", Tone = "strong", Parent = stage.foot }) else nil
	local profile: any = nil
	local price = ""
	local chosen: { tier: number, premium: boolean }? = nil -- on the stage
	local cells: { Cell } = {}
	local steps: { Frame } = {}
	local numbers: { Frame } = {}

	local _, tierLabel = UI.pill({ Size = places.tier.size, TextSize = text.tier, Position = places.tier.at, Parent = area })
	local bar = UI.bar({ Position = places.bar.at, Size = places.bar.size, TextSize = text.bar, Value = 0, Parent = area })
	local claim, claimLabel
	claim, claimLabel = UI.button({
		Name = "ClaimAll",
		Text = "CLAIM ALL",
		TextSize = text.button,
		Position = places.claim.at,
		Size = places.claim.size,
		OnClick = function()
			menu.act({ button = claim, label = claimLabel, name = "ClaimAllPass", sound = "Purchase" })
		end,
		Parent = deal,
	})
	local premium, premiumLabel
	premium, premiumLabel = UI.button({
		Name = "GetPremium",
		Variant = "teal",
		TextSize = text.button,
		Position = places.premium.at,
		Size = places.premium.size,
		OnClick = function()
			menu.buy(premium, premiumLabel, "PREMIUM_PASS")
		end,
		Parent = deal,
	})

	-- the names of the lanes: left of them, or over them
	local lanes: { Lane } = {
		{ text = "PREMIUM", color = C.Yellow, at = places.lanes.premium, size = places.lanes.size },
		{ text = "FREE", color = theme.plain, at = places.lanes.free, size = places.lanes.size },
	}
	for _, entry in lanes do
		local panel = UI.panel({
			Name = entry.text,
			Color = entry.color,
			Position = UDim2.fromOffset(entry.at.X, entry.at.Y),
			Size = UDim2.fromOffset(entry.size.X, entry.size.Y),
			Cut = if upright then 14 else nil,
			Shadow = if upright then 0 else nil,
			Parent = area,
		})
		UI.label({
			Text = entry.text,
			TextSize = places.lanes.text,
			Role = "title",
			Position = UDim2.fromOffset(6, 0),
			Size = UDim2.fromOffset(entry.size.X - 12, entry.size.Y),
			Parent = panel,
		})
	end

	local track = UI.scroller({
		Name = "Track",
		Direction = if upright then "Y" else "X",
		Padding = GAP,
		Position = places.track.at,
		Size = places.track.size,
		Parent = area,
	})
	for tier = 1, Economy.PASS_TIERS do
		local step = UI.new("Frame", {
			Name = `Step{tier}`,
			Size = UDim2.fromOffset(places.step.X, places.step.Y),
			BackgroundTransparency = 1,
			LayoutOrder = tier,
			Parent = track,
		})
		steps[tier] = step
		numbers[tier] = UI.panel({
			Name = "Number",
			AnchorPoint = Vector2.new(0.5, 0),
			Position = places.number.at,
			Size = places.number.size,
			Cut = 8,
			Outline = 3,
			Shadow = 0,
			Parent = step,
		})
		UI.label({ Text = tostring(tier), TextSize = text.number, Role = "title", Fit = false, Parent = numbers[tier] })
	end

	local function isChosen(cell: Cell): boolean
		return chosen ~= nil and chosen.tier == cell.tier and chosen.premium == cell.premium
	end

	local function paintStage()
		if not (stage and foot and chosen) then
			return
		end
		local tier, isPremium = chosen.tier, chosen.premium
		local reward = rewardOf(tier, isPremium, profile.unlocked)
		local picture = pictureOf(reward, tier, isPremium)
		local only = reward.coins and not reward.hero and not reward.gun
		stage.show({
			title = wordsOf(menu, reward) .. (if only then " COINS" else ""),
			blurb = `STEP {tier}, {if isPremium then "PREMIUM" else "FREE"}`,
			color = picture.color,
			model = picture.big,
		})
		foot.Text = if isClaimed(profile, tier, isPremium)
			then "YOURS"
			elseif claimable(profile, tier, isPremium) then "READY TO CLAIM"
			elseif isPremium and not profile.pass.owned then "NEEDS PREMIUM"
			else `REACH STEP {tier}`
	end

	local function press(cell: Cell)
		if stage then
			chosen = { tier = cell.tier, premium = cell.premium }
			for _, other in cells do
				paintCell(other, profile, isChosen(other))
			end
			paintStage()
			if not claimable(profile, cell.tier, cell.premium) then
				return
			end
		elseif cell.claimed then
			UI.toast("YOU HAVE THIS ONE!", "info")
			return
		end
		menu.act({ button = cell.button, label = cell.status, name = "ClaimPass", data = { i = cell.tier, premium = cell.premium }, sound = "Coins" })
	end

	-- the steps around the current one first, the rest over the next frames
	local function fill()
		local now = math.max(Economy.passTier(profile.pass.xp), 1)
		local order = {}
		for tier = 1, Economy.PASS_TIERS do
			order[tier] = tier
		end
		table.sort(order, function(a, b)
			local far, near = math.abs(a - now), math.abs(b - now)
			return if far == near then a > b else far < near
		end)
		for _, tier in order do
			menu.later(function()
				for _, isPremium in { true, false } do
					local at = if isPremium then places.premiumAt else places.freeAt
					local cell = buildCell(menu, steps[tier], tier, isPremium, rewardOf(tier, isPremium, profile.unlocked), at, places.cell, press)
					table.insert(cells, cell)
					paintCell(cell, profile, isChosen(cell))
				end
			end)
		end
		task.delay(0.4, function() -- once the window stands still
			local from = if upright then 1 else 2 -- so many steps before the current one stay in sight
			if track.Parent and now > from + 1 then
				local passed = (now - from) * ((if upright then ROW else STEP) + GAP) * UI.scaleOf(track)
				UI.tween(track, 0.35, { CanvasPosition = if upright then Vector2.new(0, passed) else Vector2.new(passed, 0) })
			end
		end)
	end

	menu.price("PREMIUM_PASS", function(new: string)
		price = new
		if profile and premium.Parent and not profile.pass.owned then
			premiumLabel.Text = `GET PREMIUM {price}`
		end
	end)

	return {
		first = claim,
		refresh = function(new: any)
			local opening = profile == nil
			local pass = new.pass
			local tier = Economy.passTier(pass.xp)
			local waiting = #waitingFor(new)
			profile = new
			tierLabel.Text = `STEP {tier}`
			if tier >= Economy.PASS_TIERS then
				bar.set(1, 0.2)
				bar.label.Text = "ALL STEPS DONE!"
			else
				bar.set(pass.xp % Economy.PASS_XP / Economy.PASS_XP, 0.2)
				bar.label.Text = `{pass.xp % Economy.PASS_XP} / {Economy.PASS_XP} XP`
			end
			claimLabel.Text = if waiting > 0 then `CLAIM ALL ({waiting})` else "CLAIM ALL"
			UI.setEnabled(claim, waiting > 0)
			premiumLabel.Text = if pass.owned then "PREMIUM IS YOURS" elseif menu.onSale("PREMIUM_PASS") then `GET PREMIUM {price}` else "PREMIUM COMING SOON"
			UI.setEnabled(premium, not pass.owned and menu.onSale("PREMIUM_PASS"))
			for i, number in numbers do
				number.BackgroundColor3 = if i <= tier then C.Yellow else theme.card
			end
			if opening then
				if stage then -- what comes next
					chosen = { tier = math.min(tier + 1, Economy.PASS_TIERS), premium = true }
				end
				fill()
			end
			for _, cell in cells do
				paintCell(cell, new, isChosen(cell))
			end
			paintStage()
		end,
	}
end

return Page
