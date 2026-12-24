--!strict
-- The QUESTS page: today's three quests, their reward, and when the next ones come.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)

type Row = { panel: Frame, tray: Frame, text: TextLabel, bar: UI.Bar, button: TextButton, label: TextLabel, reward: Frame?, shown: string }

local C = UI.Colors
local ROW = 104
local VIOLET = Color3.fromHex("B56BFF") -- behind the golden cup
local DAY = 86400

local Page = { title = "QUESTS" }

function Page.ready(_: any, profile: any): number
	local count = 0
	for _, quest in profile.quests.list do
		if quest.have >= quest.goal and not quest.claimed then
			count += 1
		end
	end
	return count
end

local function buildRow(menu: any, area: Frame, i: number): Row
	local panel = UI.panel({ Name = `Quest{i}`, Position = UDim2.fromOffset(0, (i - 1) * (ROW + 16)), Size = UDim2.fromOffset(1060, ROW), Parent = area })
	UI.plate({ Color = VIOLET, Position = UDim2.fromOffset(14, 14), Size = UDim2.fromOffset(76, 76), Parent = panel })
	UI.icon("trophy", 64, { Position = UDim2.fromOffset(20, 20), Parent = panel })
	local tray = UI.panel({
		Name = "Tray",
		Color = (UI.themeOf(area) :: UI.Theme).card2,
		Position = UDim2.fromOffset(562, 16),
		Size = UDim2.fromOffset(256, 72),
		Cut = 14,
		Outline = 3,
		Shadow = 0,
		Parent = panel,
	})
	local text =
		UI.label({ TextSize = 30, Role = "title", Align = "Left", Position = UDim2.fromOffset(104, 12), Size = UDim2.fromOffset(440, 36), Parent = panel })
	local bar = UI.bar({ Position = UDim2.fromOffset(104, 56), Size = UDim2.fromOffset(440, 30), Color = C.Teal, TextSize = 22, Value = 0, Parent = panel })
	local row: Row
	local button, label = UI.button({
		TextSize = 34,
		Position = UDim2.fromOffset(836, 18),
		Size = UDim2.fromOffset(206, 68),
		OnClick = function()
			menu.act({ button = row.button, label = row.label, name = "ClaimQuest", data = { i = i }, sound = "Coins" })
		end,
		Parent = panel,
	})
	row = { panel = panel, tray = tray, text = text, bar = bar, button = button, label = label, reward = nil, shown = "" }
	return row
end

local function paintRow(menu: any, row: Row, quest: any)
	row.panel.Visible = quest ~= nil
	if not quest then
		return
	end
	local done = quest.have >= quest.goal
	row.panel.BackgroundColor3 = if quest.claimed then UI.tint(C.Green) else (UI.themeOf(row.panel) :: UI.Theme).card
	row.text.Text = quest.text
	row.bar.set(quest.have / quest.goal, 0.25)
	row.bar.label.Text = `{UI.number(quest.have)} / {UI.number(quest.goal)}`
	row.label.Text = if quest.claimed then "DONE" elseif done then "CLAIM" else "NOT YET"
	UI.setVariant(row.button, "yellow")
	UI.setEnabled(row.button, done and not quest.claimed)
	if row.shown ~= quest.id then
		row.shown = quest.id
		if row.reward then
			row.reward:Destroy()
		end
		row.reward = menu.rewardRow(row.tray, quest.reward, 42, { Position = UDim2.fromOffset(10, 0), Size = UDim2.fromOffset(236, 72) })
	end
end

function Page.build(menu: any, area: Frame): any
	local rows: { Row } = {}
	for i = 1, Economy.QUEST_COUNT do
		rows[i] = buildRow(menu, area, i)
	end
	local timer =
		UI.label({ TextSize = 28, Role = "title", Align = "Left", Position = UDim2.fromOffset(6, 364), Size = UDim2.fromOffset(400, 44), Parent = area })
	UI.label({
		Text = `EVERY QUEST: +{Economy.QUEST_PASS_XP} PASS XP`,
		TextSize = 20,
		Align = "Right",
		Position = UDim2.fromOffset(638, 364),
		Size = UDim2.fromOffset(410, 44),
		Parent = area,
	})
	local function tick()
		local left = DAY - math.floor(menu.now()) % DAY
		timer.Text = `NEW QUESTS IN {left // 3600}H {left % 3600 // 60}M`
	end
	tick()
	menu.every(5, tick)
	return {
		first = rows[1].button,
		refresh = function(profile: any)
			for i, row in rows do
				paintRow(menu, row, profile.quests.list[i])
			end
		end,
	}
end

return Page
