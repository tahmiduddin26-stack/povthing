--!strict
-- The end of a run. VICTORY: goo in the planet's colour covers the window's place, splits, three stars stamp in, the rewards fly into the
-- wallet and a new planet shows itself. DEFEATED: the window slides up and says something kind. A tap finishes everything at once and
-- the big button works as soon as the window is there. The times are in WIN and LOSS.
-- Opens on Bus "RunEnd". The big button fires "FlyPressed" (on to the next planet, or the same one again after a loss) and waits
-- for the trip to start, HUB fires "ResultsClosed". Whoever does nothing is taken along by the server.
-- Lost on a planet that is NOT SAFE, with coins for something better: then the big button is UPGRADE, which goes home and opens that menu.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Bus = require(script.Parent.Bus)
local Input = require(script.Parent.Input)
local Menus = require(script.Parent.Menus)
local ScreenFx = require(script.Parent.ScreenFx)
local State = require(script.Parent.State)
local Sticker = require(script.Parent.Sticker)
local StylePicture = require(script.Parent.StylePicture)
local Timeline = require(script.Parent.Timeline)
local UI = require(script.Parent.UI)
local Verdict = require(script.Parent.Verdict)
local Sectors = require(ReplicatedStorage.Shared.Sectors)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Power = require(ReplicatedStorage.Shared.Power)
local Rigs = require(ReplicatedStorage.Shared.Rigs)
local Worlds = require(ReplicatedStorage.Shared.Worlds)

local Results = {}
local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
-- The places below are those of the wide window. layOut() changes them for a phone held upright: one tall window with the rewards
-- under the stats and the buttons under each other
local upright = false
local WIDTH, HEIGHT = 940, 500
local COLUMN = 420
local HOME = UDim2.new(0.5, 0, 0.5, 4)
local AWAY = UDim2.fromOffset(0, 4000)
local RIGHT = WIDTH - COLUMN - 34 -- where the rewards start
local COINS_Y, ACCOUNT_Y, MONSTERS_Y, TOMORROW_Y, VERDICT_Y = 56, 164, 214, 352, 404
local RIBBON = 52 -- how far it sticks out over the window
local FOOT_Y = 0 -- upright: the planet's name and the countdown, with the buttons after them
local CHOICE = 310 -- wide: CONTINUE and HUB side by side
local HOME_AFTER = 1.2 -- seconds: the picture between the planet and the hub
local DEAF = 0.4 -- seconds without an answer to a tap: buttons are still being mashed from the fight

-- seconds after the end of the run
local WIN = { goo = 0.05, window = 0.4, stats = 0.5, stars = { 0.6, 0.85, 1.05 }, coins = 1.25, fly = 1.5, wallet = 1.9, account = 1.9, extra = 2.2 }
local LOSS = { window = 0.05, stats = 0.3, stars = {}, coins = 0.55, fly = 0.85, wallet = 1.25, account = 1.1, extra = 1.4 }
local GROW, SPLIT = 0.25, 0.3 -- of the goo
local FLY_TIME = 0.4
local STAR_BIG = 1.22 -- the third one
local STAGE = { y = 214, height = 198 } -- where a new planet shows itself
local STRIP = { y = 360, height = 52 } -- and where it stays
local PLANET_STAY = 0.85 -- between its hit and the strip

local gui: ScreenGui
local screen: Frame? = nil
local finished = false
local deafUntil = 0
local show: Timeline.Handle? = nil
local hurry = false
local waiting = false -- the crew was called, the server has not answered yet
local onward = false -- the big button goes on, otherwise it goes home
local refusal: string? = nil -- why the big button is locked: the planet is too dangerous for the crew
local upgrade: string? = nil -- the menu behind UPGRADE, when that is the big button. The small one is TRY AGAIN then
local mainButton: TextButton? = nil
local sideButton: TextButton? = nil -- HUB or TRY AGAIN
local finishers: { () -> () } = {}

local function levelTitle(level: any): string
	if type(level) == "table" then
		return level.title or ""
	elseif type(level) == "number" then
		return Worlds.level(level).title
	end
	return ""
end

local function count(label: TextLabel, target: number, format: (number) -> string)
	if hurry then
		label.Text = format(target)
	else
		table.insert(finishers, UI.countUp(label, target, { time = 0.45, format = format }))
	end
end

-- LEFT: STARS, STATS, TEAM ------------------------------------------------------------------------------------------

local function buildStars(panel: Frame): { Frame }
	local slots = {}
	for i = 1, 3 do
		local slot = UI.new("Frame", {
			Name = `Star{i}`,
			AnchorPoint = CENTER,
			Position = UDim2.fromOffset(34 + COLUMN / 2 + (i - 2) * 122, if i == 2 then 104 else 118),
			Size = UDim2.fromOffset(106, 106),
			BackgroundTransparency = 1,
			Rotation = (i - 2) * 10,
			ZIndex = 3,
			Parent = panel,
		})
		UI.icon("star", 0, {
			Name = "Empty",
			Size = UDim2.fromScale(0.94, 0.94),
			Position = UDim2.fromScale(0.03, 0.03),
			ImageColor3 = C.Ink,
			ImageTransparency = 0.35,
			Parent = slot,
		})
		table.insert(slots, slot)
	end
	return slots
end

local function stampStar(handle: Timeline.Handle, layer: Frame, slot: Frame, i: number)
	local last = i == 3
	local size = if last then STAR_BIG else 1
	local star =
		UI.icon("star", 0, { Size = UDim2.fromScale(size, size), AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), ZIndex = 5, Parent = slot })
	if last and slot.Parent then
		UI.rays(slot.Parent, C.Yellow, 210, { Position = slot.Position, ImageTransparency = 0.35 })
	end
	if hurry then
		return
	end
	UI.sound("Star")
	ScreenFx.stamp(handle, star, if last then 3.2 else 2.4, 0.11)
	local at = ScreenFx.at(layer, slot)
	ScreenFx.ring(handle, layer, at, C.Yellow, if last then 380 else 190, if last then 0.5 else 0.35, if last then 18 else 9)
	ScreenFx.burst(handle, layer, at, { count = if last then 26 else 8, color = C.Yellow, speed = if last then 900 else 480, size = 22, stars = last })
	if last then
		UI.sound("Milestone")
	end
end

-- instead of stars after a loss
local function buildComfort(panel: Frame)
	local close = State.run ~= nil and State.run.sector >= Sectors.fights(State.run.level.index)
	UI.label({
		Text = if close then "SO CLOSE!" else "GOOD FIGHT!",
		TextSize = 54,
		Role = "title",
		Color = C.Yellow,
		Position = UDim2.fromOffset(34, 58),
		Size = UDim2.fromOffset(COLUMN, 62),
		Parent = panel,
	})
	UI.label({
		Text = "YOUR COINS MAKE YOU STRONGER",
		TextSize = 21,
		Position = UDim2.fromOffset(34, 124),
		Size = UDim2.fromOffset(COLUMN, 32),
		Parent = panel,
	})
end

local function stat(panel: Frame, x: number, icon: string, caption: string): TextLabel
	local tile = UI.panel({
		Position = UDim2.fromOffset(x, 186),
		Size = UDim2.fromOffset(COLUMN / 2 - 8, 66),
		Color = C.Raised,
		Cut = 14,
		Shadow = 5,
		Outline = 3,
		Parent = panel,
	})
	UI.icon(icon, 48, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 10, 0.5, 0), Parent = tile })
	UI.label({
		Text = caption,
		TextSize = 16,
		Color = C.Soft,
		Align = "Left",
		Position = UDim2.fromOffset(68, 6),
		Size = UDim2.new(1, -76, 0, 20),
		Parent = tile,
	})
	return UI.label({
		Text = "0",
		TextSize = 34,
		Role = "title",
		Align = "Left",
		Position = UDim2.fromOffset(68, 25),
		Size = UDim2.new(1, -76, 0, 36),
		Parent = tile,
	})
end

local function buildTeam(panel: Frame, team: { any })
	table.sort(team, function(a, b)
		return a.kills > b.kills
	end)
	for i, mate in team do
		if i > GameConfig.MaxParty then
			break
		end
		local row = UI.new("Frame", {
			Name = "Mate",
			Position = UDim2.fromOffset(34, 266 + (i - 1) * 40),
			Size = UDim2.fromOffset(COLUMN, 34),
			BackgroundColor3 = if i == 1 and #team > 1 then C.Line else C.Raised,
			Parent = panel,
		}, { UI.cut(10), UI.stroke(3) })
		UI.icon(if i == 1 and #team > 1 then "crown" else "person", 30, { Position = UDim2.fromOffset(8, 2), Parent = row })
		UI.label({
			Text = string.upper(mate.name),
			TextSize = 18,
			Align = "Left",
			Position = UDim2.fromOffset(46, 0),
			Size = UDim2.fromOffset(230, 34),
			Parent = row,
		})
		UI.label({
			Text = if mate.kills == 1 then "1 KILL" else `{UI.number(mate.kills)} KILLS`,
			TextSize = 24,
			Role = "title",
			Align = "Right",
			Position = UDim2.fromOffset(280, 0),
			Size = UDim2.fromOffset(COLUMN - 292, 34),
			Parent = row,
		})
	end
end

-- RIGHT: REWARDS ----------------------------------------------------------------------------------------------------

local COIN_AT = -66 -- the coin's middle, from the middle of its tile: coin and number together sit in the centre

local function rewardTile(panel: Frame): (Frame, TextLabel)
	local tile = UI.panel({
		Position = UDim2.fromOffset(RIGHT, COINS_Y),
		Size = UDim2.fromOffset(COLUMN, 84),
		Color = C.Raised,
		Cut = 16,
		Shadow = 5,
		Outline = 3,
		Visible = false,
		Parent = panel,
	})
	UI.icon("coin", 76, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.new(0.5, COIN_AT, 0.5, 0), Parent = tile })
	local label = UI.label({
		Text = "+0",
		TextSize = 56,
		Role = "title",
		Color = C.Yellow,
		Align = "Left",
		Position = UDim2.new(0.5, COIN_AT + 48, 0, 0),
		Size = UDim2.new(0.5, -COIN_AT - 56, 1, 0),
		Parent = tile,
	})
	return tile, label
end

local function plus(n: number): string
	return `+{UI.number(n)}`
end

local function accountShare(): number
	local account = State.profile and State.profile.account
	return if account then math.clamp(account.xp / Economy.accountNeed(account.level), 0, 1) else 0
end

local function showAccount(panel: Frame, x: number, rewards: any)
	local account = State.profile and State.profile.account
	local levelUps = rewards.levelUps or 0
	local up = type(levelUps) == "number" and levelUps > 0
	local bar = UI.bar({ Position = UDim2.fromOffset(x, ACCOUNT_Y), Size = UDim2.fromOffset(COLUMN, 38), Value = 0, TextSize = 26, Parent = panel })
	bar.label.Text = `+{UI.number(rewards.accountXp or 0)} XP`
	bar.set(accountShare(), if hurry then 0 else 0.35)
	local level = UI.pill({
		Text = `LV {if account then account.level else 1}`,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(x + 34, ACCOUNT_Y + 19),
		Size = UDim2.fromOffset(88, 44),
		Color = C.Line,
		ZIndex = 4,
		Parent = panel,
	})
	if up then
		if not hurry then
			UI.sound("LevelUp")
			UI.pop(level, 1.4)
		end
		local tag = UI.panel({
			AnchorPoint = CENTER,
			Position = UDim2.fromOffset(x + COLUMN - 62, ACCOUNT_Y + 2),
			Size = UDim2.fromOffset(130, 34),
			Color = C.Orange,
			Cut = 10,
			Shadow = 4,
			Outline = 3,
			Rotation = 4,
			ZIndex = 6,
			Parent = panel,
		})
		UI.label({ Text = "LEVEL UP!", TextSize = 26, Role = "title", Parent = tag })
	end
end

local function showNewMonsters(panel: Frame, x: number, models: { string })
	local shown = math.min(#models, 4)
	local step = (COLUMN + 9) // 4
	UI.label({
		Text = if #models == 1 then "NEW MONSTER FOUND!" else `{#models} NEW MONSTERS FOUND!`,
		TextSize = 26,
		Role = "title",
		Color = C.Teal,
		Align = "Left",
		Position = UDim2.fromOffset(x, MONSTERS_Y),
		Size = UDim2.fromOffset(COLUMN, 30),
		Parent = panel,
	})
	for i = 1, shown do
		local tile = UI.panel({
			Position = UDim2.fromOffset(x + (i - 1) * step, MONSTERS_Y + 34),
			Size = UDim2.fromOffset(step - 9, 98),
			Color = C.Raised,
			Cut = 14,
			Shadow = 5,
			Outline = 3,
			Parent = panel,
		})
		UI.viewport({ Model = models[i], Spin = false, Size = UDim2.new(1, -8, 1, -20), Position = UDim2.fromOffset(4, 0), Parent = tile })
		local entry = Monsters.byName[models[i]]
		UI.label({
			Text = if entry then entry.title else string.upper(models[i]),
			TextSize = 18,
			Role = "title",
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -2),
			Size = UDim2.new(1, 0, 0, 22),
			ZIndex = 5,
			Parent = tile,
		})
		if not hurry then
			UI.rise(tile, 16 + i * 6)
		end
	end
	if not hurry then
		UI.sound("Card")
	end
end

-- TOMORROW ----------------------------------------------------------------------------------------------------------

-- what waits tomorrow when it is something to keep, for who leaves before the DAILY page of the hub comes up
type Prize = { reward: any, style: any, title: string }

local function tomorrowPrize(): Prize?
	local profile = State.profile
	local today = Menus.today()
	if not profile or profile.tomorrow >= today then
		return nil
	end
	local reward = Economy.dailyReward(Economy.tomorrow(profile.daily.streak, profile.daily.last, today), profile.guns)
	local style = if reward.style then Extras.styleById[reward.style] else nil
	local title = if style then style.title elseif reward.gun then Weapons.gunById[reward.gun].title else nil
	return if title then { reward = reward, style = style, title = title } else nil
end

local function buildTomorrow(panel: Frame, prize: Prize): Frame
	local reward, style, title = prize.reward, prize.style, prize.title
	local strip = UI.panel({
		Name = "Tomorrow",
		Position = UDim2.fromOffset(RIGHT, TOMORROW_Y),
		Size = UDim2.fromOffset(COLUMN, 44),
		Color = C.Orange,
		Cut = 12,
		Shadow = 4,
		Outline = 3,
		Visible = false,
		ZIndex = 5,
		Parent = panel,
	})
	if reward.gun then
		UI.viewport({ Model = reward.gun, Spin = false, Position = UDim2.fromOffset(8, -21), Size = UDim2.fromOffset(84, 84), Parent = strip })
	elseif style then
		StylePicture.new(style, (State.profile :: any).hero, Vector2.new(84, 40), { Position = UDim2.fromOffset(8, 2), ZIndex = 3, Parent = strip })
	end
	UI.label({
		Text = `TOMORROW: {title}!`,
		TextSize = 28,
		Role = "title",
		Position = UDim2.fromOffset(98, 0),
		Size = UDim2.fromOffset(COLUMN - 110, 44),
		Parent = strip,
	})
	return strip
end

-- WALLET ------------------------------------------------------------------------------------------------------------

type Purse = { pill: Frame, label: TextLabel, gain: number, tile: Frame, tileLabel: TextLabel }

-- a small pill over the window's corner and the big tile. The pill starts with what the player had before this run
local function buildPurse(panel: Frame, rewards: any): Purse
	local pill, label = UI.pill({
		Icon = "coin",
		Position = UDim2.new(1, -184, 0, if upright then -94 else -46), -- upright the ribbon reaches too far for the corner
		Size = UDim2.fromOffset(180, 36),
		TextSize = 26,
		Color = C.Raised,
		ZIndex = 7,
		Parent = panel,
	})
	local tile, tileLabel = rewardTile(panel)
	return { pill = pill, label = label, gain = rewards.coins or 0, tile = tile, tileLabel = tileLabel }
end

local function saved(): number
	return if State.profile then State.profile.coins or 0 else 0
end

local function showTile(purse: Purse)
	purse.tile.Visible = true
	if not hurry then
		UI.rise(purse.tile)
		UI.sound("Coins")
	end
	count(purse.tileLabel, purse.gain, plus)
end

local function flyToWallet(handle: Timeline.Handle, layer: Frame, purse: Purse, pieces: number)
	if purse.gain <= 0 then
		return
	end
	local from = ScreenFx.at(layer, purse.tile) + UDim2.fromOffset(COIN_AT, 0) -- its coin
	ScreenFx.fly(handle, layer, from, ScreenFx.at(layer, purse.pill), "coin", pieces, FLY_TIME, function(i)
		UI.pop(purse.pill, 1.18)
		if i % 2 == 1 then
			UI.sound("Coins")
		end
	end)
end

local function countWallet(purse: Purse)
	local total = saved()
	if hurry or purse.gain <= 0 then
		purse.label.Text = UI.number(total)
	else
		table.insert(finishers, UI.countUp(purse.label, total, { from = math.max(total - purse.gain, 0), time = 0.5 }))
	end
end

-- A NEW PLANET ------------------------------------------------------------------------------------------------------

type Planet = { frame: Frame, picture: GuiObject, ribbon: Frame, words: TextLabel, color: Color3 }

-- built at once and out of sight, so its mesh is there when it is needed
local function buildPlanet(panel: Frame, index: number): Planet
	local level = Worlds.level(index)
	local color: Color3 = level.color
	local frame = UI.panel({
		Name = "Planet",
		Position = UDim2.fromOffset(RIGHT, STAGE.y),
		Size = UDim2.fromOffset(COLUMN, STAGE.height),
		Color = UI.shade(color, 0.45),
		Cut = 14,
		Shadow = 5,
		Visible = false,
		ZIndex = 5,
		Parent = panel,
	})
	local place = { Name = "Globe", AnchorPoint = CENTER, Position = UDim2.fromOffset(COLUMN / 2, 86), Size = UDim2.fromOffset(168, 168), Parent = frame }
	local model = `Globe{Worlds.list[index].id}`
	local picture: GuiObject
	if Rigs.models[model] then
		local props = table.clone(place) :: any
		props.Model = model
		picture = UI.viewport(props)
	else -- its globe is not made yet: a plain ball
		local props = table.clone(place) :: any
		props.Size = UDim2.fromOffset(130, 130)
		picture = UI.new("Frame", props, { UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0) }), UI.stroke(4) })
	end
	ScreenFx.shadow(picture, true)
	local ribbon = UI.ribbon({
		Text = level.title,
		Color = color,
		TextSize = 34,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(COLUMN / 2, 164),
		Size = UDim2.fromOffset(330, 46),
		Visible = false,
		ZIndex = 6,
		Parent = frame,
	})
	local words = UI.label({
		Text = `{level.title} IS OPEN!`,
		TextSize = 28,
		Role = "title",
		Position = UDim2.fromOffset(64, 0),
		Size = UDim2.fromOffset(COLUMN - 76, STRIP.height),
		Visible = false,
		Parent = frame,
	})
	return { frame = frame, picture = picture, ribbon = ribbon, words = words, color = color }
end

-- the stage becomes a strip, so the new monsters get their room
local function settlePlanet(planet: Planet)
	planet.frame.Visible = true
	ScreenFx.shadow(planet.picture, false, planet.color)
	local time = if hurry then 0.01 else 0.2 -- always a tween: it takes over from one that still runs
	planet.ribbon.Visible = false
	for part, goal in
		{
			[planet.frame] = { Position = UDim2.fromOffset(RIGHT, STRIP.y), Size = UDim2.fromOffset(COLUMN, STRIP.height) },
			[planet.picture] = { Position = UDim2.fromOffset(36, STRIP.height / 2), Size = UDim2.fromOffset(46, 46) },
		} :: { [GuiObject]: any }
	do
		UI.tween(part, time, goal, Enum.EasingStyle.Quart)
	end
	task.delay(time, function()
		planet.words.Visible = true
	end)
end

local function planetBeats(planet: Planet, start: number, getLayer: () -> Frame): { Timeline.Beat }
	local hit = start + ScreenFx.UNVEIL_HIT
	local beats = ScreenFx.unveil(start, getLayer, planet.picture, planet.color, 180, function()
		if not hurry then
			ScreenFx.flash(C.White, 0.45)
			UI.sound("LevelUp")
		end
	end)
	table.insert(beats, {
		at = start - 0.01,
		run = function()
			planet.frame.Visible = true
			UI.rise(planet.frame)
			UI.sound("Open")
		end,
	})
	table.insert(beats, {
		at = hit + 0.1,
		run = function()
			UI.unroll(planet.ribbon)
			UI.sound("Card")
		end,
	})
	table.insert(beats, {
		at = hit + PLANET_STAY,
		keep = true,
		run = function()
			settlePlanet(planet)
		end,
	})
	return beats
end

-- THE SHOW ----------------------------------------------------------------------------------------------------------

local function remove(): boolean
	local old, running = screen, show
	screen, show, mainButton, sideButton = nil, nil, nil, nil
	if running then
		running:cancel()
	end
	UI.holdToasts("Results", false)
	if old then
		Input.setContext("Results", false)
		Input.setContext("Menu", false)
		GuiService.SelectedObject = nil
		old:Destroy()
	end
	return old ~= nil
end

local function close()
	if remove() then
		Bus.fire("ResultsClosed")
	end
end

-- everything that was still to come happens now
local function skip()
	if finished or hurry or os.clock() < deafUntil then
		return
	end
	hurry = true
	if show then
		show:skip()
	end
	for _, finish in finishers do
		finish()
	end
	table.clear(finishers)
end

-- back in the hub this menu comes up, unless they are already doing something else
local function openAtHome(menu: string)
	task.spawn(function()
		local player, from = Players.LocalPlayer, os.clock()
		while player:GetAttribute("RunId") ~= nil and os.clock() - from < 20 do
			task.wait(0.1)
		end
		task.wait(HOME_AFTER)
		if not Menus.isOpen() and player:GetAttribute("FlyAt") == nil then
			Menus.open(menu)
		end
	end)
end

-- a key or pad button may still be meant for the fight, so the first press only ends the show. A press on the button itself counts
local function press(button: "main" | "side" | "home", direct: boolean?)
	if not screen or os.clock() < deafUntil then
		return
	elseif not finished then
		skip()
		if not direct then
			deafUntil = os.clock() + 0.3
			return
		end
	end
	local onMain = button == "main"
	if onMain and upgrade then
		close()
		openAtHome(upgrade)
	elseif button == "home" or not onward or (not onMain and not upgrade) then
		close()
	elseif refusal then
		UI.sound("Error")
		local locked = if upgrade then sideButton else mainButton
		if locked then
			UI.shake(locked)
		end
		UI.toast(refusal, "info")
	elseif not waiting then
		waiting = true
		local pressed, asked = if onMain then mainButton else sideButton, screen
		if pressed then
			UI.setEnabled(pressed, false)
		end
		Bus.fire("FlyPressed")
		-- the screen goes away when the trip starts. No answer: let them press again
		task.delay(4, function()
			if pressed and screen == asked then
				waiting = false
				UI.setEnabled(pressed, true)
			end
		end)
	end
end

-- E, ENTER or A: the button the pad has selected, or the big one
local function continue()
	press(if sideButton ~= nil and GuiService.SelectedObject == sideButton then "side" else "main")
end

local function goHome()
	press("home")
end

local function direct(): boolean
	return Input.mode() ~= "Gamepad"
end

-- where the big button goes: the next planet after a win, this one again after a loss
local function destination(data: any): number?
	if data.next then
		return data.next
	end
	return if data.win or type(data.level) ~= "number" then nil else data.level
end

-- the danger of that planet, over the button. `power` = the strongest of the crew, as the server counts it
local function buildVerdict(panel: Frame, data: any)
	refusal, upgrade = nil, nil
	local planet = destination(data)
	if not planet or type(data.power) ~= "number" then
		return
	end
	local need = Power.need(planet)
	local band = Power.band(data.power, need)
	if band == "danger" and not data.locked then
		band = "unsafe" -- a saved planet, which can always be gone on with
	end
	if not data.win and (band == "unsafe" or band == "danger") then
		upgrade = if State.profile then Sticker.upgrade(State.profile) else nil
	end
	local words = Power.looks[band].title
	if data.locked then
		local missing = UI.number(Power.missing(data.power, planet))
		words ..= `  -  GET {missing} MORE POWER`
		refusal = Power.refusal(data.power, planet)
	elseif data.power < math.huge then -- TEST POWER has no number
		words ..= `  -  POWER {UI.number(data.power)} OF {UI.number(need)}`
	end
	local chip = Verdict.chip({ Position = UDim2.fromOffset(RIGHT, VERDICT_Y), Size = UDim2.fromOffset(COLUMN, 36), ZIndex = 7, Parent = panel }, 26)
	chip.set(band, words)
end

-- why the hub is worth a visit, on the button that goes there
local function stickOn(button: GuiButton)
	-- at its right end, beside the word: upright inside the button, wide it hangs over the edge, more so on the small one
	local over = if upright then -90 elseif button.Size.X.Offset < 250 then 42 else 8
	local tell = Sticker.stick(button, { Position = UDim2.new(1, over, 0.5, 0) })
	Sticker.keep(tell, function()
		return button:IsDescendantOf(game)
	end)
end

local function buildButtons(panel: Frame, data: any)
	onward = data.next ~= nil or not data.win
	local alone = not onward
	local choose = data.choose == true -- CONTINUE or HUB, both as big
	local word: string = if choose
		then "CONTINUE"
		elseif data.next then `FLY TO {levelTitle(data.next)}`
		elseif onward and (data.sector or 1) > 1 then `BACK TO SECTOR {Sectors.shown(data.level, data.sector)}`
		elseif onward then "TRY AGAIN"
		else "HUB"
	local again = word
	if upgrade then
		word = "UPGRADE"
	elseif refusal then
		word = "LOCKED"
	end
	local gray = refusal ~= nil and not upgrade
	local main = UI.button({
		Text = word,
		Icon = if gray then "lock" else nil,
		Variant = if gray then "gray" else "yellow",
		Sound = if gray then false else nil,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, if choose then -34 elseif alone then 0 elseif upgrade then 6 else 30, 1, 2),
		Size = UDim2.fromOffset(if choose then CHOICE elseif alone then 330 elseif upgrade then 390 else 440, 84),
		TextSize = 50,
		ZIndex = 8,
		OnClick = function()
			press("main", direct())
		end,
		Parent = panel,
	})
	mainButton = main
	if upright then
		main.Position, main.Size = UDim2.new(0.5, 0, 0, FOOT_Y + 90), UDim2.fromOffset(COLUMN, 88)
	end
	Input.chip(main, "Continue", { Position = UDim2.new(1, -4, 0, 4) })
	if alone then
		stickOn(main)
		return
	end
	local side = UI.button({
		Text = if not upgrade then "HUB" elseif refusal then "LOCKED" else again,
		Variant = if choose then "teal" else "navy",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, if choose then 296 elseif upgrade then 338 else 360, 1, 2),
		Size = UDim2.fromOffset(if choose then CHOICE elseif upgrade then 230 else 170, if choose then 84 else 68),
		TextSize = if choose then 50 elseif upgrade then 34 else 38,
		ZIndex = 8,
		OnClick = function()
			press("side", direct())
		end,
		Parent = panel,
	})
	sideButton = side
	if upright then
		side.Position, side.Size = UDim2.new(0.5, 0, 0, FOOT_Y + 190), UDim2.fromOffset(COLUMN, if choose then 88 else 68)
	end
	if not upgrade then
		stickOn(side)
		Input.chip(side, "Close", { Position = UDim2.new(1, -4, 0, 4) })
	end
	main.NextSelectionRight = side
	side.NextSelectionLeft = main
end

-- what happens by itself, second by second
local function countDown(frame: Frame, panel: Frame, data: any)
	local label = UI.label({
		Text = "",
		TextSize = 18,
		Color = C.White,
		Align = "Left",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 34, 1, -8),
		Size = UDim2.fromOffset(230, 22),
		Parent = panel,
	})
	if upright then
		label.AnchorPoint, label.Position = Vector2.new(1, 0), UDim2.new(1, -34, 0, FOOT_Y + 5)
		label.TextXAlignment = Enum.TextXAlignment.Right
	end
	for left = data.seconds or 0, 1, -1 do
		if screen ~= frame then
			return
		end
		if data.choose then
			label.Text = if left <= 10 then `BACK TO HUB IN {left}` else "" -- they take their time to choose
		else
			label.Text = `{if data.next and not data.locked then "TAKING OFF" else "BACK TO HUB"} IN {left}`
		end
		task.wait(1)
	end
end

local function focus()
	if screen and mainButton and Input.mode() == "Gamepad" then
		GuiService.SelectedObject = mainButton
	end
end

-- where everything goes. Upright nothing leaves a gap: what this run did not bring takes no room
local function layOut(data: any, rewards: any, tomorrow: boolean)
	upright = UI.isUpright()
	if not upright then
		WIDTH, HEIGHT, COLUMN, HOME = 940, 500, 420, UDim2.new(0.5, 0, 0.5, 4)
		RIGHT = WIDTH - COLUMN - 34
		COINS_Y, ACCOUNT_Y, MONSTERS_Y, TOMORROW_Y, VERDICT_Y = 56, 164, 214, 352, 404
		STAGE.y, STRIP.y = 214, 360
		UI.atLeast(gui, 1200)
		return
	end
	WIDTH, COLUMN, RIGHT = 600, 532, 34
	COINS_Y = 266 + math.clamp(#(data.team or {}), 0, GameConfig.MaxParty) * 40 + 12
	ACCOUNT_Y = COINS_Y + 108
	local y = ACCOUNT_Y + 52
	MONSTERS_Y, STAGE.y = y, y
	local found = #(rewards.newMonsters or {}) > 0
	if found then
		y += 146
	end
	STRIP.y, TOMORROW_Y = y, y
	if rewards.unlocked then
		y = math.max(y + STRIP.height, STAGE.y + STAGE.height) + 12
	elseif tomorrow then
		y += 56
	end
	VERDICT_Y = y
	if destination(data) and type(data.power) == "number" then
		y += 46
	end
	FOOT_Y = y
	HEIGHT = y + (if data.next ~= nil or not data.win then 250 else 158)
	-- the ribbon stays below Roblox's buttons, the purse fits beside them
	local camera = workspace.CurrentCamera
	local high, bar = if camera then camera.ViewportSize.Y else 800, GuiService.TopbarInset.Height
	UI.atLeast(gui, WIDTH + 40, (HEIGHT + RIBBON + 18) * high / math.max(high - bar, 1))
	local scale = UI.scaleOf(gui:FindFirstChild("Screen") :: GuiObject)
	HOME = UDim2.new(0.5, 0, 0.5, math.max(40, (bar - high / 2) / scale + RIBBON + HEIGHT / 2))
end

-- puts the show together. Beats marked keep also run when somebody taps, then without any movement
local function open(data: any)
	remove()
	finished, hurry, waiting = false, false, false
	deafUntil = os.clock() + DEAF
	table.clear(finishers)
	UI.holdToasts("Results", true)
	local rewards = data.rewards or {}
	local win = data.win == true
	local when = if win then WIN else LOSS
	local frame = UI.new("Frame", { Name = "Screen", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Parent = gui })
	screen = frame
	local later = if rewards.unlocked then nil else tomorrowPrize() -- a new planet needs the place
	layOut(data, rewards, later ~= nil)
	Input.setContext("Results", true)
	Input.setContext("Menu", true) -- B goes home
	UI.dim(frame, skip, 0.45)
	local panel = UI.panel({
		AnchorPoint = CENTER,
		Position = HOME + AWAY,
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
		Cut = 34,
		Outline = 6,
		Shadow = 12,
		Texture = true,
		ZIndex = 2,
		Parent = frame,
	})
	UI.ribbon({
		Text = if win and not data.next then "YOU BEAT THE GALAXY!" elseif win then "VICTORY!" else "DEFEATED",
		Color = if win then C.Yellow else C.Line,
		TextSize = 62,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0, -8),
		Size = UDim2.fromOffset(440, 80),
		ZIndex = 6,
		Parent = panel,
	})
	local slots = if win then buildStars(panel) else {}
	if not win then
		buildComfort(panel)
	end
	local timeLabel = stat(panel, 34, "clock", "TIME")
	local killLabel = stat(panel, 34 + COLUMN / 2 + 8, "flame", "KILLS")
	buildTeam(panel, table.clone(data.team or {}))
	UI.label({
		Text = levelTitle(data.level),
		TextSize = 26,
		Role = "title",
		Color = C.Soft,
		AnchorPoint = Vector2.new(0, 1),
		Position = if upright then UDim2.fromOffset(34, FOOT_Y + 32) else UDim2.new(0, 34, 1, -30),
		Size = UDim2.fromOffset(if upright then 300 else 230, 30),
		Align = "Left",
		Parent = panel,
	})
	local purse = buildPurse(panel, rewards)
	local planet = if rewards.unlocked then buildPlanet(panel, rewards.unlocked) else nil
	local tomorrow = if later then buildTomorrow(panel, later) else nil
	buildVerdict(panel, data)
	buildButtons(panel, data)
	task.spawn(countDown, frame, panel, data)

	local color = if type(data.level) == "number" then Worlds.level(data.level).color else (data.level and data.level.color) or C.Teal
	local layer: Frame
	local split: ((number) -> ())? = nil
	local beats: { Timeline.Beat } = {}
	local function beat(at: number, keep: boolean, run: (Timeline.Handle) -> ())
		table.insert(beats, { at = at, keep = keep, run = run })
	end

	beat(0, true, function(handle)
		layer = ScreenFx.layer(handle, frame, 5)
	end)
	if win then
		beat(WIN.goo, false, function(handle)
			split = ScreenFx.goo(handle, layer, HOME, Vector2.new(WIDTH, HEIGHT), color, GROW)
			UI.sound("Goo")
		end)
	end
	beat(when.window, true, function(handle)
		panel.Position = HOME
		purse.label.Text = UI.number(math.max(saved() - purse.gain, 0)) -- the save is here by now
		if win then
			UI.rays(frame, C.Yellow, 1300, { ImageTransparency = 0.55 })
		end
		if split and not hurry then
			split(SPLIT)
			ScreenFx.flash(C.White, 0.5)
			ScreenFx.burst(handle, layer, UDim2.fromScale(0.5, 0.5), { count = 36, color = color, speed = 1700, size = 48, life = 0.8 })
			UI.sound("Slam")
		elseif not hurry then
			UI.rise(panel, 70, 0.25)
		end
		focus()
	end)
	beat(when.stats, true, function()
		count(timeLabel, data.time or 0, UI.time)
		count(killLabel, data.kills or 0, UI.number)
	end)
	for i, at in when.stars do
		if i <= (rewards.stars or 0) then
			beat(at, true, function(handle)
				stampStar(handle, layer, slots[i], i)
			end)
		end
	end
	beat(when.coins, true, function()
		showTile(purse)
	end)
	beat(when.fly, false, function(handle)
		flyToWallet(handle, layer, purse, if win then 9 else 4)
	end)
	beat(when.wallet, true, function()
		countWallet(purse)
	end)
	beat(when.account, true, function()
		showAccount(panel, RIGHT, rewards)
	end)
	local extra = when.extra
	if planet then
		local more = planetBeats(planet, extra, function()
			return layer
		end)
		table.move(more, 1, #more, #beats + 1, beats)
		extra += ScreenFx.UNVEIL_HIT + PLANET_STAY + 0.15
	end
	local found = rewards.newMonsters or {}
	if #found > 0 then
		beat(extra, true, function()
			showNewMonsters(panel, RIGHT, found)
		end)
		extra += 0.2
	end
	if tomorrow then
		beat(extra, true, function()
			tomorrow.Visible = true
			if not hurry then
				UI.rise(tomorrow)
			end
		end)
	end
	extra += 0.6 -- the last blobs
	show = Timeline.play(beats, {
		length = extra,
		skipTo = extra,
		onDone = function()
			finished = true
			UI.holdToasts("Results", false)
		end,
	})
end

function Results.init()
	gui = UI.root("Results", 40, Enum.ScreenInsets.DeviceSafeInsets)
	UI.atLeast(gui, 1200)
	UI.blurWhile("Results", function()
		return screen ~= nil
	end)
	Bus.on("RunEnd", open)
	Bus.on("RunClosed", remove) -- the server took everyone home already
	Bus.on("Flight", remove) -- a team mate may have pressed first
	Bus.on("Loading", remove)
	Input.on("Continue", continue)
	Input.on("Close", function()
		if screen then
			goHome()
		end
	end)
	Input.onMode(focus)
end

return Results
