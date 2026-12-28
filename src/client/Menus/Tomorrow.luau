--!strict
-- COME BACK TOMORROW: once a day, back in the hub after a good stretch of play (client/HubHud). The seven days of this week, what
-- tomorrow pays, how far it is to day 7. When today's reward is still waiting it is claimed right here.
-- REMIND ME opens Roblox's own question for notifications, only where a reminder can really be sent (server/Reminders).
-- On a phone held upright the widest tile stands on top, the other days three in a row under it, the buttons at the bottom.

local ExperienceNotificationService = game:GetService("ExperienceNotificationService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Reveal = require(script.Parent.Parent.Reveal)
local StylePicture = require(script.Parent.Parent.StylePicture)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local WIDTH, GAP = 1060, 10
local BIG = 238 -- the widest tile: the day that waits when it gives something to keep, otherwise day 7
local TOP, HIGH = 62, 216
local TALL_TOP, TALL_COLUMNS = 70, 3
local TALL_BUTTON = 86
local LOOKS = { "LootCoin", "LootCoin", "LootCoinPile", "LootCoinPile", "LootChestWood", "LootChestGold", "LootChestCosmic" }

local Page = { title = "DAILY" }

-- the streak that is shown, and whether it can be claimed now
local function streakOf(menu: any, profile: any): (number, boolean)
	local new = Economy.nextStreak(profile.daily.streak, profile.daily.last, menu.today())
	return math.max(new or profile.daily.streak, 1), new ~= nil
end

local function canRemind(): boolean
	if workspace:GetAttribute("Reminders") ~= true then
		return false
	end
	local ok, can = pcall(function()
		return (ExperienceNotificationService :: any):CanPromptOptInAsync()
	end)
	return ok and can == true
end

-- its name when a reward is something to keep
local function titleOf(reward: any): string?
	if reward.style then
		return Extras.styleById[reward.style].title
	end
	return if reward.gun then Weapons.gunById[reward.gun].title else nil
end

type Mark = "done" | "next" | "later"

-- where the tile of day i stands in its row, and how wide it is
local function placeOf(menu: any, row: Frame, i: number, big: number): (Vector2, number)
	if menu.upright() then
		local width = row.Size.X.Offset
		if i == big then
			return Vector2.zero, width
		end
		local small = (width - GAP * (TALL_COLUMNS - 1)) // TALL_COLUMNS
		local n = if i > big then i - 2 else i - 1 -- among the small ones
		return Vector2.new(n % TALL_COLUMNS * (small + GAP), (1 + n // TALL_COLUMNS) * (HIGH + GAP)), small
	end
	local days = #Economy.DAILY
	local small = (WIDTH - BIG - GAP * (days - 1)) / (days - 1)
	return Vector2.new((i - 1) * (small + GAP) + (if i > big then BIG - small else 0), 0), if i == big then BIG else small
end

local function buildDay(menu: any, row: Frame, i: number, big: number, day: number, reward: any, hero: string, mark: Mark, word: string)
	local at, wide = placeOf(menu, row, i, big)
	local tile = UI.panel({
		Name = `Day{i}`,
		Position = UDim2.fromOffset(at.X, at.Y),
		Size = UDim2.fromOffset(wide, HIGH),
		Color = if mark == "next" then C.Yellow elseif mark == "done" then UI.tint(C.Green) else nil,
		Parent = row,
	})
	UI.label({ Text = `DAY {day}`, TextSize = 28, Role = "title", Position = UDim2.fromOffset(6, 8), Size = UDim2.fromOffset(wide - 12, 32), Parent = tile })
	local prize = if reward.style then Extras.styleById[reward.style] else nil
	if prize then
		StylePicture.new(prize, hero, Vector2.new(wide - 20, 92), { Position = UDim2.fromOffset(10, 42), ZIndex = 3, Parent = tile })
	else
		local _, set = menu.model({
			AnchorPoint = CENTER,
			Position = UDim2.fromOffset(wide / 2, 88),
			Size = if reward.gun and i == big then UDim2.fromOffset(170, 160) else UDim2.fromOffset(100, 100),
			Spin = false,
			Parent = tile,
		})
		set(reward.gun or LOOKS[i])
	end
	local title = titleOf(reward)
	if title then
		UI.label({
			Text = title,
			TextSize = 32,
			Role = "title",
			Tone = "strong",
			Position = UDim2.fromOffset(6, 136),
			Size = UDim2.fromOffset(wide - 12, 34),
			Parent = tile,
		})
	else
		menu.rewardRow(tile, { coins = reward.coins }, 28, { Position = UDim2.fromOffset(4, 136), Size = UDim2.fromOffset(wide - 8, 36) })
	end
	UI.label({
		Text = word,
		TextSize = 26,
		Role = "title",
		Tone = if mark == "done" then "good" elseif mark == "next" then "text" else "soft",
		Position = UDim2.fromOffset(4, 174),
		Size = UDim2.fromOffset(wide - 8, 32),
		Parent = tile,
	})
end

function Page.build(menu: any, area: Frame): any
	local profile: any = nil
	local shown = ""
	local upright = menu.upright()
	local width, height = area.Size.X.Offset, area.Size.Y.Offset
	local rows = 1 + math.ceil((#Economy.DAILY - 1) / TALL_COLUMNS)
	local grid = if upright then rows * (HIGH + GAP) - GAP else HIGH
	local button = if upright then Vector2.new(width - 20, TALL_BUTTON) else Vector2.new(380, 76)

	local head = UI.label({ TextSize = 46, Role = "title", Tone = "strong", Size = UDim2.fromOffset(width, 52), Parent = area })
	local row = UI.new("Frame", {
		Name = "Days",
		Position = UDim2.fromOffset(0, if upright then TALL_TOP else TOP),
		Size = UDim2.fromOffset(width, grid),
		BackgroundTransparency = 1,
		Parent = area,
	})
	local line = UI.label({
		TextSize = 30,
		Role = "title",
		Wrap = upright,
		Position = UDim2.fromOffset(0, if upright then TALL_TOP + grid + GAP else 288),
		Size = UDim2.fromOffset(width, if upright then 68 else 38),
		Parent = area,
	})

	local ready, remindable = false, false
	local main, mainLabel
	main, mainLabel = UI.button({
		Name = "Main",
		Variant = "green",
		TextSize = 40,
		Size = UDim2.fromOffset(button.X, button.Y),
		OnClick = function()
			if not ready then
				menu.close()
				return
			end
			local streak = streakOf(menu, profile)
			menu.act({
				button = main,
				label = mainLabel,
				name = "ClaimDaily",
				sound = "Coins",
				quiet = true,
				pay = if Extras.prizes[streak] then nil else row,
				done = function(_, got)
					if got and got.style then
						Reveal.show({ title = `DAY {streak} REWARD!`, color = C.Orange, parts = menu.rewardParts(got) })
					end
				end,
			})
		end,
		Parent = area,
	})
	local remind: TextButton
	local function place() -- one question at a time: first the claim, then the reminder
		remind.Visible = remindable and not ready
		if upright then -- under each other, the main one alone takes the lowest place
			local lowest = height - button.Y - 4
			main.Position = UDim2.fromOffset(10, if remind.Visible then lowest - button.Y - 12 else lowest)
		else
			main.Position = UDim2.fromOffset(if remind.Visible then WIDTH / 2 + 10 else (WIDTH - 380) / 2, 338)
		end
	end
	remind = UI.button({
		Name = "Remind",
		Variant = "teal",
		Icon = "clock",
		Text = "REMIND ME",
		TextSize = 40,
		Position = if upright then UDim2.fromOffset(10, height - button.Y - 4) else UDim2.fromOffset(WIDTH / 2 - 390, 338),
		Size = UDim2.fromOffset(button.X, button.Y),
		Visible = false,
		OnClick = function()
			pcall(function() -- Roblox asks at most once a month, whatever the answer
				(ExperienceNotificationService :: any):PromptOptIn()
			end)
			remindable = false
			place()
		end,
		Parent = area,
	})
	place()
	task.spawn(function()
		if canRemind() and remind.Parent then
			remindable = true
			place()
		end
	end)

	local function paint()
		local streak, now = streakOf(menu, profile)
		ready = now
		place()
		head.Text = if now then "TODAY'S REWARD IS READY!" else "COME BACK TOMORROW!"
		if mainLabel.Text ~= "..." then
			mainLabel.Text = if now then `CLAIM DAY {streak}!` else "KEEP PLAYING"
			UI.setVariant(main, if now then "yellow" else "green")
		end
		-- after day 7 the row already shows the next week
		local done = if now then streak - 1 else streak
		local days = #Economy.DAILY
		local base = if now then (streak - 1) // days * days else streak // days * days
		local key = `{streak}{now}{profile.unlocked}{profile.hero}`
		if key ~= shown then
			shown = key
			row:ClearAllChildren()
			local big = if titleOf(Economy.dailyReward(done + 1, profile.guns)) then done + 1 - base else days
			for i = 1, days do
				local at = base + i
				local mark: "done" | "next" | "later" = if at <= done then "done" elseif at == done + 1 then "next" else "later"
				local word = if mark == "done" then "CLAIMED" elseif mark == "later" then "" elseif now then "TODAY" else "TOMORROW"
				local reward = Economy.dailyReward(at, if mark == "done" then nil else profile.guns) -- what they got stays as it was
				buildDay(menu, row, i, big, at, Economy.scaled(reward, profile.unlocked), profile.hero, mark, word)
			end
		end
		-- the next thing to keep, from tomorrow on. On day 7 that is the one of day 8
		local first = done + (if now then 2 else 1)
		local at = first
		while at < base + days and not titleOf(Economy.dailyReward(at, profile.guns)) do
			at += 1
		end
		local prize = titleOf(Economy.dailyReward(at, profile.guns)) or "THE BIG ONE"
		line.Text = if at == first then `TOMORROW YOU GET {prize}!` else `{prize} ON DAY {at}. EVERY DAY YOU PLAY COUNTS`
	end

	return {
		first = main,
		refresh = function(new: any)
			profile = new
			paint()
		end,
	}
end

return Page
