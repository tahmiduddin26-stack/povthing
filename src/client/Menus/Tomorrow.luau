--!strict
-- COME BACK TOMORROW: once a day, back in the hub after a good stretch of play (client/HubHud). The seven days in a row, what
-- tomorrow pays, how far it is to day 7. When today's reward is still waiting it is claimed right here.
-- REMIND ME opens Roblox's own question for notifications, only where a reminder can really be sent (server/Reminders).

local ExperienceNotificationService = game:GetService("ExperienceNotificationService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Reveal = require(script.Parent.Parent.Reveal)
local StylePicture = require(script.Parent.Parent.StylePicture)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local WIDTH, GAP = 1060, 10
local LAST_WIDE = 238
local TOP, HIGH = 62, 216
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

local function buildDay(menu: any, row: Frame, i: number, reward: any, hero: string, mark: "done" | "next" | "later", word: string)
	local days = #Economy.DAILY
	local small = (WIDTH - LAST_WIDE - GAP * (days - 1)) / (days - 1)
	local wide = if i == days then LAST_WIDE else small
	local tile = UI.panel({
		Name = `Day{i}`,
		Position = UDim2.fromOffset((i - 1) * (small + GAP), 0),
		Size = UDim2.fromOffset(wide, HIGH),
		Color = if mark == "next" then C.Yellow elseif mark == "done" then UI.tint(C.Green) else nil,
		Parent = row,
	})
	UI.label({ Text = `DAY {i}`, TextSize = 28, Role = "title", Position = UDim2.fromOffset(6, 8), Size = UDim2.fromOffset(wide - 12, 32), Parent = tile })
	local prize = if reward.style then Extras.styleById[reward.style] else nil
	if prize then
		StylePicture.new(prize, hero, Vector2.new(wide - 20, 92), { Position = UDim2.fromOffset(10, 42), ZIndex = 3, Parent = tile })
	else
		local _, set = menu.model({
			AnchorPoint = CENTER,
			Position = UDim2.fromOffset(wide / 2, 88),
			Size = UDim2.fromOffset(100, 100),
			Spin = false,
			Parent = tile,
		})
		set(LOOKS[i])
	end
	if prize then
		UI.label({
			Text = prize.title,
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
	local head = UI.label({ TextSize = 46, Role = "title", Tone = "strong", Size = UDim2.fromOffset(WIDTH, 52), Parent = area })
	local row = UI.new("Frame", {
		Name = "Days",
		Position = UDim2.fromOffset(0, TOP),
		Size = UDim2.fromOffset(WIDTH, HIGH),
		BackgroundTransparency = 1,
		Parent = area,
	})
	local line = UI.label({ TextSize = 30, Role = "title", Position = UDim2.fromOffset(0, 288), Size = UDim2.fromOffset(WIDTH, 38), Parent = area })

	local ready, remindable = false, false
	local main, mainLabel
	main, mainLabel = UI.button({
		Name = "Main",
		Variant = "green",
		TextSize = 40,
		Size = UDim2.fromOffset(380, 76),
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
				pay = if Economy.dailyIndex(streak) == #Economy.DAILY then nil else row,
				done = function(_, got)
					if got and got.style then
						Reveal.show({ title = "DAY 7 REWARD!", color = C.Orange, parts = menu.rewardParts(got) })
					end
				end,
			})
		end,
		Parent = area,
	})
	local remind: TextButton
	local function place() -- one question at a time: first the claim, then the reminder
		remind.Visible = remindable and not ready
		main.Position = UDim2.fromOffset(if remind.Visible then WIDTH / 2 + 10 else (WIDTH - 380) / 2, 338)
	end
	remind = UI.button({
		Name = "Remind",
		Variant = "teal",
		Icon = "clock",
		Text = "REMIND ME",
		TextSize = 40,
		Position = UDim2.fromOffset(WIDTH / 2 - 390, 338),
		Size = UDim2.fromOffset(380, 76),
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
			mainLabel.Text = if now then `CLAIM DAY {Economy.dailyIndex(streak)}!` else "KEEP PLAYING"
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
			for i = 1, days do
				local at = base + i
				local mark: "done" | "next" | "later" = if at <= done then "done" elseif at == done + 1 then "next" else "later"
				local word = if mark == "done" then "CLAIMED" elseif mark == "later" then "" elseif now then "TODAY" else "TOMORROW"
				buildDay(menu, row, i, Economy.scaled(Economy.dailyReward(at), profile.unlocked), profile.hero, mark, word)
			end
		end
		local left = base + days - done - (if now then 1 else 0)
		local last = Economy.dailyReward(base + days)
		local prize = if last.style then Extras.styleById[last.style].title else "THE BIG ONE"
		line.Text = if left <= 0 then `THIS IS THE DAY: {prize}!` elseif left == 1 then `TOMORROW YOU GET {prize}!` else `{prize} IN {left} DAYS`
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
