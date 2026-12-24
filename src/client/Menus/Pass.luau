--!strict
-- The PASS page: thirty steps side by side, premium rewards on top and free ones below, claimed one by one or all at once.
-- Premium is the golden lane, free the light one. Green waits to be claimed, mint is done.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)

type Cell = { tier: number, premium: boolean, button: TextButton, label: TextLabel, lock: ImageLabel, claimed: boolean }

local C = UI.Colors
local STEP = 132 -- width of one step
local GAP = 10
local CELL = Vector2.new(STEP, 134)

local Page = { title = "PASS" }

local function isClaimed(profile: any, tier: number, premium: boolean): boolean
	return (if premium then profile.pass.premium else profile.pass.free)[tier] == true
end

local function waitingFor(profile: any): { { tier: number, premium: boolean } }
	local list = {}
	for tier = 1, Economy.passTier(profile.pass.xp) do
		if not isClaimed(profile, tier, false) then
			table.insert(list, { tier = tier, premium = false })
		end
		if profile.pass.owned and not isClaimed(profile, tier, true) then
			table.insert(list, { tier = tier, premium = true })
		end
	end
	return list
end

function Page.ready(_: any, profile: any): number
	return #waitingFor(profile)
end

local function buildCell(menu: any, column: Frame, tier: number, premium: boolean, unlocked: number): Cell
	local cell: Cell
	local button, label = UI.button({
		Name = if premium then "Premium" else "Free",
		Variant = if premium then "card2" else "card",
		TextSize = 24,
		Position = UDim2.fromOffset(0, if premium then 0 else CELL.Y + 38),
		Size = UDim2.fromOffset(CELL.X, CELL.Y),
		OnClick = function()
			if cell.claimed then
				UI.toast("YOU HAVE THIS ONE!", "info")
				return
			end
			menu.act({ button = cell.button, label = cell.label, name = "ClaimPass", data = { i = tier, premium = premium }, sound = "Coins" })
		end,
		Parent = column,
	})
	label.Position = UDim2.fromOffset(6, CELL.Y - 40)
	label.Size = UDim2.fromOffset(CELL.X - 12, 34)
	local reward = Economy.scaled(if premium then Economy.PASS_PREMIUM[tier] else Economy.PASS_FREE[tier], unlocked)
	menu.rewardRow(button, reward, 38, { Vertical = true, Position = UDim2.fromOffset(3, 6), Size = UDim2.fromOffset(CELL.X - 6, CELL.Y - 48) })
	cell = {
		tier = tier,
		premium = premium,
		button = button,
		label = label,
		lock = UI.icon("lock", 34, { AnchorPoint = Vector2.new(0.5, 1), Position = UDim2.new(0.5, 0, 1, -6), Parent = button }),
		claimed = false,
	}
	return cell
end

local function paintCell(cell: Cell, profile: any)
	local reached = Economy.passTier(profile.pass.xp) >= cell.tier
	local open = not cell.premium or profile.pass.owned
	local claimed = isClaimed(profile, cell.tier, cell.premium)
	cell.claimed = claimed
	cell.lock.Visible = not claimed and not (reached and open)
	cell.label.Text = if claimed then "DONE" elseif reached and open then "CLAIM" else ""
	UI.setVariant(cell.button, if claimed then "done" elseif reached and open then "green" elseif cell.premium then "card2" else "card")
	cell.label.TextColor3 = UI.tone(cell.label, if claimed then "good" else "text")
end

function Page.build(menu: any, area: Frame): any
	local profile: any = nil
	local price = ""
	local cells: { Cell } = {}
	local columns: { Frame } = {}
	local numbers: { Frame } = {}

	local tierPill, tierLabel = UI.pill({ Size = UDim2.fromOffset(150, 48), TextSize = 30, Position = UDim2.fromOffset(2, 2), Parent = area })
	local bar = UI.bar({ Position = UDim2.fromOffset(166, 9), Size = UDim2.fromOffset(330, 34), TextSize = 22, Value = 0, Parent = area })
	local claim, claimLabel
	claim, claimLabel = UI.button({
		Name = "ClaimAll",
		Text = "CLAIM ALL",
		TextSize = 28,
		Position = UDim2.fromOffset(516, 0),
		Size = UDim2.fromOffset(200, 52),
		OnClick = function()
			menu.act({ button = claim, label = claimLabel, name = "ClaimAllPass", sound = "Purchase" })
		end,
		Parent = area,
	})
	local premium, premiumLabel
	premium, premiumLabel = UI.button({
		Name = "GetPremium",
		Variant = "teal",
		TextSize = 28,
		Position = UDim2.fromOffset(732, 0),
		Size = UDim2.fromOffset(326, 52),
		OnClick = function()
			menu.buy(premium, premiumLabel, "PREMIUM_PASS")
		end,
		Parent = area,
	})

	local theme = UI.themeOf(area) :: UI.Theme
	for i, lane in { { text = "PREMIUM", color = C.Yellow }, { text = "FREE", color = theme.plain } } do
		local panel = UI.panel({
			Name = lane.text,
			Color = lane.color,
			Position = UDim2.fromOffset(2, 74 + (i - 1) * (CELL.Y + 38)),
			Size = UDim2.fromOffset(104, CELL.Y),
			Parent = area,
		})
		UI.label({ Text = lane.text, TextSize = 26, Role = "title", Position = UDim2.fromOffset(6, 0), Size = UDim2.fromOffset(92, CELL.Y), Parent = panel })
	end

	local track =
		UI.scroller({ Name = "Track", Direction = "X", Padding = GAP, Position = UDim2.fromOffset(114, 66), Size = UDim2.fromOffset(950, 344), Parent = area })
	for tier = 1, Economy.PASS_TIERS do
		local column = UI.new("Frame", {
			Name = `Step{tier}`,
			Size = UDim2.fromOffset(STEP, CELL.Y * 2 + 38),
			BackgroundTransparency = 1,
			LayoutOrder = tier,
			Parent = track,
		})
		columns[tier] = column
		numbers[tier] = UI.panel({
			Name = "Number",
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromOffset(STEP / 2, CELL.Y + 6),
			Size = UDim2.fromOffset(54, 26),
			Cut = 8,
			Outline = 3,
			Shadow = 0,
			Parent = column,
		})
		UI.label({ Text = tostring(tier), TextSize = 22, Role = "title", Fit = false, Parent = numbers[tier] })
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
					local cell = buildCell(menu, columns[tier], tier, isPremium, profile.unlocked)
					table.insert(cells, cell)
					paintCell(cell, profile)
				end
			end)
		end
		task.delay(0.4, function() -- once the window stands still
			if track.Parent and now > 3 then
				UI.tween(track, 0.35, { CanvasPosition = Vector2.new((now - 2) * (STEP + GAP) * UI.scaleOf(track), 0) })
			end
		end)
	end

	menu.price("PREMIUM_PASS", function(text: string)
		price = text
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
			tierPill.Visible = true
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
			for _, cell in cells do
				paintCell(cell, new)
			end
			if opening then
				fill()
			end
		end,
	}
end

return Page
