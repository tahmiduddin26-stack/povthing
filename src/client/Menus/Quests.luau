--!strict
-- The QUESTS page: today's three quests, their reward, and when the next ones come.
-- Lying three rows. On a phone held upright one quest is on the stage and the cards below choose it (Menus/Stand).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Icons = require(script.Parent.Parent.Icons)
local Stand = require(script.Parent.Stand)
local UI = require(script.Parent.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Worlds = require(ReplicatedStorage.Shared.Worlds)

type Look = { color: Color3, icon: string?, model: string? }
type Row = {
	panel: Frame,
	tray: Frame,
	icon: ImageLabel,
	setModel: (string?) -> (),
	setLight: (Color3) -> (),
	text: TextLabel,
	bar: UI.Bar,
	button: TextButton,
	label: TextLabel,
	reward: Frame?,
	shown: string,
}

local C = UI.Colors
local hex = Color3.fromHex
local WIDE, HIGH, GAP = 1060, 104, 16 -- lying: one row
local DAY = 86400

-- what stands on the podium for each kind of quest
local LOOKS: { [string]: Look } = {
	kills = { color = hex("7CF23F"), model = Worlds.list[1].regulars[1] },
	elites = { color = hex("FF7A2E"), model = Worlds.list[1].elites[1] },
	bosses = { color = hex("FF4F8B"), model = Worlds.list[1].final },
	runs = { color = hex("36E0C8"), icon = "rebirth" },
	wins = { color = hex("B56BFF"), icon = "trophy" },
	stars = { color = hex("5C7CFF"), icon = "star" },
	seconds = { color = hex("3FB8FF"), icon = "clock" },
	upgrades = { color = hex("FF9A3C"), icon = "dumbbell" },
}
local OTHER: Look = { color = hex("B56BFF"), icon = "trophy" }

local Page = { title = "QUESTS" }

local eventOf: { [string]: string } = {}
for _, quest in Economy.QUESTS do
	eventOf[quest.id] = quest.event
end

local function lookOf(quest: any): Look
	return LOOKS[eventOf[quest.id] or ""] or OTHER
end

local function claimable(quest: any): boolean
	return quest.have >= quest.goal and not quest.claimed
end

local function progress(quest: any): string
	return `{UI.number(quest.have)} / {UI.number(quest.goal)}`
end

function Page.ready(_: any, profile: any): number
	local count = 0
	for _, quest in profile.quests.list do
		if claimable(quest) then
			count += 1
		end
	end
	return count
end

local function countDown(menu: any, timer: TextLabel)
	local function tick()
		local left = DAY - math.floor(menu.now()) % DAY
		timer.Text = `NEW QUESTS IN {left // 3600}H {left % 3600 // 60}M`
	end
	tick()
	menu.every(5, tick)
end

-- LYING -------------------------------------------------------------------------------------------------------------

local function buildRow(menu: any, area: Frame, i: number): Row
	local panel = UI.panel({
		Name = `Quest{i}`,
		Position = UDim2.fromOffset(0, (i - 1) * (HIGH + GAP)),
		Size = UDim2.fromOffset(WIDE, HIGH),
		Parent = area,
	})
	local art = UI.panel({
		Name = "Art",
		Cut = 12,
		Outline = 3,
		Shadow = 0,
		Position = UDim2.fromOffset(14, 14),
		Size = UDim2.fromOffset(76, 76),
		Parent = panel,
	})
	local icon = UI.icon("trophy", 60, { Position = UDim2.fromOffset(22, 22), Parent = panel })
	local _, setModel = menu.model({ Position = UDim2.fromOffset(12, 10), Size = UDim2.fromOffset(80, 80), Spin = false, Parent = panel })
	Stand.namePlate(panel, 102, 12, 444, 40)
	local text = UI.label({
		TextSize = 30,
		Role = "title",
		Color = C.White,
		Align = "Left",
		Position = UDim2.fromOffset(114, 14),
		Size = UDim2.fromOffset(420, 36),
		Parent = panel,
	})
	local bar = UI.bar({
		Position = UDim2.fromOffset(104, 60),
		Size = UDim2.fromOffset(440, 30),
		Color = C.Teal,
		TextSize = 22,
		Value = 0,
		Parent = panel,
	})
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
	local button, label
	button, label = UI.button({
		TextSize = 34,
		Position = UDim2.fromOffset(836, 18),
		Size = UDim2.fromOffset(206, 68),
		OnClick = function()
			menu.act({ button = button, label = label, name = "ClaimQuest", data = { i = i }, sound = "Coins" })
		end,
		Parent = panel,
	})
	return {
		panel = panel,
		tray = tray,
		icon = icon,
		setModel = setModel,
		setLight = Stand.light(art, { cut = 12 }),
		text = text,
		bar = bar,
		button = button,
		label = label,
		reward = nil,
		shown = "",
	}
end

local function paintRow(menu: any, row: Row, quest: any)
	row.panel.Visible = quest ~= nil
	if not quest then
		return
	end
	row.panel.BackgroundColor3 = if quest.claimed then UI.tint(C.Green) else (UI.themeOf(row.panel) :: UI.Theme).card
	row.text.Text = quest.text
	row.bar.set(quest.have / quest.goal, 0.25)
	row.bar.label.Text = progress(quest)
	row.label.Text = if quest.claimed then "DONE" elseif claimable(quest) then "CLAIM" else "NOT YET"
	UI.setEnabled(row.button, claimable(quest))
	if row.shown == quest.id then
		return
	end
	row.shown = quest.id
	local look = lookOf(quest)
	row.setLight(look.color)
	row.setModel(look.model)
	row.icon.Visible = look.icon ~= nil
	row.icon.Image = Icons.id(look.icon or "trophy")
	if row.reward then
		row.reward:Destroy()
	end
	row.reward = menu.rewardRow(row.tray, quest.reward, 42, { Position = UDim2.fromOffset(10, 0), Size = UDim2.fromOffset(236, 72) })
end

local function buildLying(menu: any, area: Frame): any
	local rows: { Row } = {}
	for i = 1, Economy.QUEST_COUNT do
		rows[i] = buildRow(menu, area, i)
	end
	local timer = UI.label({
		TextSize = 28,
		Role = "title",
		Align = "Left",
		Position = UDim2.fromOffset(6, 364),
		Size = UDim2.fromOffset(400, 44),
		Parent = area,
	})
	UI.label({
		Text = `EVERY QUEST: +{Economy.QUEST_PASS_XP} PASS XP`,
		TextSize = 20,
		Align = "Right",
		Position = UDim2.fromOffset(638, 364),
		Size = UDim2.fromOffset(410, 44),
		Parent = area,
	})
	countDown(menu, timer)
	return {
		first = rows[1].button,
		refresh = function(profile: any)
			for i, row in rows do
				paintRow(menu, row, profile.quests.list[i])
			end
		end,
	}
end

-- UPRIGHT -----------------------------------------------------------------------------------------------------------

type Upright = { first: GuiButton, paint: (any) -> () }

-- for these three quests: the cards keep their words, only the numbers change
local function buildStand(menu: any, area: Frame, quests: { any }): Upright
	local now = quests
	local chosen = 1
	local ready = false
	local items: { Stand.Item } = {}
	for i, quest in quests do
		local look = lookOf(quest)
		items[i] = {
			id = tostring(i),
			title = quest.text,
			blurb = `AND +{Economy.QUEST_PASS_XP} PASS XP`,
			color = look.color,
			icon = look.icon,
			model = look.model,
		}
	end
	local paint: () -> ()
	local show = menu.showcase(area, items, function(id: string)
		chosen = tonumber(id) or 1
		if ready then
			paint()
		end
	end, { strip = 88, bigIcon = true })
	local wide = show.side.Size.X.Offset - 8
	local foot = UI.label({ TextSize = 32, Role = "title", Tone = "strong", Size = UDim2.fromOffset(372, 42), Parent = show.foot })
	local bar = UI.bar({ Position = UDim2.fromOffset(4, 4), Size = UDim2.fromOffset(wide, 44), Color = C.Teal, TextSize = 30, Value = 0, Parent = show.side })
	local timer = UI.label({ TextSize = 26, Role = "title", Position = UDim2.fromOffset(4, 56), Size = UDim2.fromOffset(wide, 30), Parent = show.side })
	countDown(menu, timer)
	local reward: Frame? = nil
	local button, label
	button, label = UI.button({
		Name = "Main",
		TextSize = 46,
		Position = UDim2.fromOffset(4, 40),
		Size = UDim2.fromOffset(wide, 88),
		OnClick = function()
			menu.act({ button = button, label = label, name = "ClaimQuest", data = { i = chosen }, sound = "Coins" })
		end,
		Parent = show.deal,
	})

	function paint()
		local quest = now[chosen]
		local can = claimable(quest)
		foot.Text = if quest.claimed then "DONE" elseif can then "READY TO CLAIM" else `{UI.number(quest.goal - quest.have)} TO GO`
		bar.set(quest.have / quest.goal, 0.25)
		bar.label.Text = progress(quest)
		label.Text = if quest.claimed then "DONE" elseif can then "CLAIM" else "NOT YET"
		UI.setEnabled(button, can)
		if reward then
			reward:Destroy()
		end
		reward = menu.rewardRow(show.deal, quest.reward, 32, { Position = UDim2.fromOffset(4, -8), Size = UDim2.fromOffset(wide, 48) })
	end

	-- the one that can be claimed comes first, then one that is not done yet
	local best = 1
	for i = #quests, 1, -1 do
		local quest = quests[i]
		if claimable(quest) or not quest.claimed and not claimable(quests[best]) then
			best = i
		end
	end
	show.pick(tostring(best))
	ready = true
	return {
		first = button,
		paint = function(new: { any })
			now = new
			for i, quest in new do
				local words = if quest.claimed then "DONE" elseif claimable(quest) then "CLAIM!" else progress(quest)
				show.status(tostring(i), words, quest.claimed or claimable(quest), if quest.reward.coins then `{UI.number(quest.reward.coins)} COINS` else nil)
			end
			paint()
		end,
	}
end

local function buildUpright(menu: any, area: Frame): any
	local handle: any = {}
	local shown = ""
	local stand: Upright? = nil
	function handle.refresh(profile: any)
		local quests = profile.quests.list
		if #quests == 0 then
			return
		end
		local ids = {}
		for i, quest in quests do
			ids[i] = quest.id
		end
		local key = table.concat(ids, " ")
		if key ~= shown then -- the first time, and at midnight
			shown = key
			area:ClearAllChildren()
			stand = buildStand(menu, area, quests)
			handle.first = (stand :: Upright).first
		end
		(stand :: Upright).paint(quests)
	end
	return handle
end

function Page.build(menu: any, area: Frame): any
	return if menu.upright() then buildUpright(menu, area) else buildLying(menu, area)
end

return Page
