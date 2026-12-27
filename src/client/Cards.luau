--!strict
-- The level-up screen. A badge shows the old level, turns white and shows the new one, three or four cards burst out of it. The one you take
-- flies to your hero, the others fall. The run stands still meanwhile, so it is fast: PICK_AFTER seconds and you can choose.
-- Bus "Cards" opens it (or deals again after a reroll), Bus "Cards" with nil closes it. Fires PickCard (i) and Reroll.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Bus = require(script.Parent.Bus)
local Icons = require(script.Parent.Icons)
local Input = require(script.Parent.Input)
local ScreenFx = require(script.Parent.ScreenFx)
local State = require(script.Parent.State)
local Timeline = require(script.Parent.Timeline)
local UI = require(script.Parent.UI)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Cards = {}
local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)

type Choice = { id: string, kind: string, level: number, title: string, blurb: string, legendary: boolean?, model: string? }
type Card = {
	holder: TextButton,
	box: Frame, -- the front: straight and at full size, because of its words
	press: Frame, -- the controller's A, on the card it would take
	back: Frame, -- without words, so it may turn and grow
	under: Frame, -- a tilted sheet behind the front
	rays: ImageLabel?, -- of a rare one, behind all the cards
	stroke: UIStroke,
	x: number,
	y: number, -- from the middle of the screen
	tilt: number,
	look: Look,
}

local WIDTH, HEIGHT, GAP = 252, 344, 26
local CHIP = 37
local CARD_Y = -4 -- from the middle of the screen
local LONG, LOW, BETWEEN = 640, 172, 22 -- upright every card is a wide row, one under the other
local wide = false
local lift = 0 -- how much farther out ribbon and clock go to make room for the rows
local TILTS = { -4, 2.5, -2.5, 4 }

-- seconds after the level-up
local TURN_WHITE, NEW_NUMBER, LAUNCH = 0.1, 0.17, 0.2
local STEP, TRAVEL, FOLD = 0.03, 0.15, 0.06 -- from card to card, from the badge to its place, turning over
local PICK_AFTER = 0.45 -- a tap meant for the fight is not a choice
-- seconds after the choice
local TOKEN, HOME, LEAVE = 0.12, 0.38, 0.85 -- it becomes a drop of goo, reaches the hero, all is gone
local BADGE = 118
local BADGE_HOME = Vector2.new(226, -232) -- at an end of the ribbon
local DIM = 0.45
local BLUR = 36 -- stronger than a menu: the fight behind the cards must not pull the eye
local player = Players.LocalPlayer

local gui: ScreenGui
local screen: Frame
local dim: TextButton
local ribbon: Frame
local badge: Frame
local badgeLabel: TextLabel
local paintBadge: (Color3) -> ()
local rerollButton: TextButton
local rerollLabel: TextLabel
local clock: UI.Bar
local waiting: Frame
local mine: Frame -- "YOUR CARDS": what you picked so far

local cards: { Card } = {}
local selected = 0
local open = false
local picked = false
local rerolls = 0 -- free ones and the bought ones together
local teamChoosing = false
local ends, total = 0, 1
local lastTick = 0
local dealtAt = 0
local deal = 0 -- counts deals, so old animations know they are over
local shown = false -- the screen is up. A reroll deals again without a new badge
local motion: Timeline.Handle? = nil

local LEGEND = Color3.fromHex("F09A00")
local LEGEND_GOLD = Color3.fromHex("FFD23F")
local LEGEND_HOLD = 0.24 -- it lies there face down and shakes before it turns over

-- ONE CARD ----------------------------------------------------------------------------------------------------------

type Look = { color: Color3, model: string?, icon: string, tag: string?, tagColor: Color3, level: number, rare: boolean, legendary: boolean? }

local function look(choice: Choice): Look
	if choice.legendary or choice.kind == "legendary" then
		local info = Weapons.legendaryById[choice.id]
		return {
			color = if info then info.color else C.Yellow,
			icon = if info then info.icon else "crown",
			tag = "LEGENDARY!",
			tagColor = LEGEND,
			level = 0,
			rare = true,
			legendary = true,
		}
	end
	if choice.kind == "evolve" then
		local ability = Weapons.abilityById[(string.gsub(choice.id, "!$", ""))]
		return {
			color = C.Yellow,
			model = if ability then ability.model else choice.model,
			icon = "star",
			tag = "EVOLVE!",
			tagColor = C.Orange,
			level = GameConfig.Run.MaxCardLevel,
			rare = true,
		}
	end
	local info: any = Weapons.abilityById[choice.id] or Weapons.passiveById[choice.id] or Weapons.gunCardById[choice.id]
	if not info then
		return { color = C.Pink, icon = "heart", tag = nil, tagColor = C.Teal, level = 0, rare = false }
	end
	return {
		color = info.color,
		model = info.model,
		icon = info.icon or "star",
		tag = if choice.kind == "gun" then "GUN" elseif choice.level <= 1 then "NEW!" else nil,
		tagColor = if choice.kind == "gun" then C.Orange else C.Teal,
		level = choice.level,
		rare = choice.level >= GameConfig.Run.MaxCardLevel,
	}
end

-- the card that brings this hero most: what is rare first, then what they already have, the closer to its top the better
local function advise(choices: { Choice }): number
	local best, most = 1, -1
	for i, choice in choices do
		local worth = choice.level
		if choice.legendary or choice.kind == "legendary" then
			worth = 100
		elseif choice.kind == "evolve" then
			worth = 90
		elseif Weapons.gunCardById[choice.id] then
			worth += 3
		elseif Weapons.abilityById[choice.id] then
			worth += 2
		end
		if worth > most then
			best, most = i, worth
		end
	end
	return best
end

-- the numbers in a line of words stand out in green
local function bright(blurb: string): string
	local safe = string.gsub(string.gsub(blurb, "&", "&amp;"), "<", "&lt;")
	return (string.gsub(safe, "[%+%-]?%d[%d%.]*%%?", '<font color="#8CFF5A">%0</font>'))
end

local function buildPicture(box: Frame, l: Look)
	local top = UI.new("Frame", {
		Name = "Picture",
		Position = UDim2.fromOffset(12, 12),
		Size = if wide then UDim2.new(0, 158, 1, -24) else UDim2.new(1, -24, 0, 158),
		BackgroundColor3 = UI.shade(l.color, 0.62),
		ClipsDescendants = true,
		ZIndex = 2,
		Parent = box,
	}, { UI.cut(16), UI.stroke(3) })
	local dots = UI.texture(Icons.Checker, 18, 0)
	UI.cut(16).Parent = dots
	dots.Parent = top
	UI.icon("star", 0, {
		Name = "Burst",
		Image = Icons.Sunburst,
		ImageColor3 = UI.shade(l.color, 1.3),
		ImageTransparency = 0.25,
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(150, 150),
		ZIndex = 1,
		Parent = top,
	})
	if l.model then
		UI.viewport({ Model = l.model, AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromOffset(156, 156), Parent = top })
	else
		UI.icon(l.icon, 118, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), Parent = top })
	end
end

local function buildPips(box: Frame, l: Look)
	local most = GameConfig.Run.MaxCardLevel
	for i = 1, most do
		local on = i <= l.level
		UI.new("Frame", {
			Name = "Pip",
			AnchorPoint = CENTER,
			Position = if wide then UDim2.new(0, 200 + (i - 1) * 34, 1, -28) else UDim2.new(0.5, (i - (most + 1) / 2) * 34, 1, -26),
			Size = UDim2.fromOffset(26, 14),
			BackgroundColor3 = if not on then C.Ink elseif i == l.level then C.Yellow else l.color,
			Rotation = -8,
			ZIndex = 3,
			Parent = box,
		}, { UI.new("UICorner", { CornerRadius = UDim.new(0, 4) }), UI.stroke(3, if on then C.Ink else C.Line) })
	end
end

local function buildTag(box: Frame, l: Look)
	if not l.tag then
		return
	end
	local tag = UI.new("Frame", {
		Name = "Tag",
		AnchorPoint = CENTER,
		Position = UDim2.new(1, -36, 0, 14),
		Size = UDim2.fromOffset(UI.textWidth(l.tag, 30, "title") + 30, 40),
		BackgroundColor3 = l.tagColor,
		Rotation = 9,
		ZIndex = 6,
		Parent = box,
	}, { UI.cut(12), UI.stroke(4), UI.shadow(4, 4) })
	UI.label({ Text = l.tag, TextSize = 30, Role = "title", Fit = false, Parent = tag })
end

-- gold all round: a frame whose light runs in a circle, three stars where the others have their level
local function buildLegend(box: Frame)
	local stroke = box:FindFirstChildOfClass("UIStroke") :: UIStroke
	stroke.Color, stroke.Thickness = C.White, 9
	local shine = UI.new("UIGradient", {
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, LEGEND),
			ColorSequenceKeypoint.new(0.42, LEGEND_GOLD),
			ColorSequenceKeypoint.new(0.5, C.White),
			ColorSequenceKeypoint.new(0.58, LEGEND_GOLD),
			ColorSequenceKeypoint.new(1, LEGEND),
		}),
		Parent = stroke,
	})
	TweenService:Create(shine, TweenInfo.new(2.2, Enum.EasingStyle.Linear, Enum.EasingDirection.Out, -1), { Rotation = 360 }):Play()
	for i = -1, 1 do
		UI.icon(
			"star",
			if i == 0 then 42 else 32,
			{ AnchorPoint = CENTER, Position = if wide then UDim2.new(0, 248 + i * 42, 1, -28) else UDim2.new(0.5, i * 42, 1, -26), Parent = box }
		)
	end
end

local ADVICE = "RECOMMENDED"
local function buildAdvice(box: Frame)
	local sign = UI.new("Frame", {
		Name = "Advice",
		AnchorPoint = CENTER,
		Position = if wide then UDim2.new(1, -96, 1, -4) else UDim2.new(0.5, 0, 1, 6),
		Size = UDim2.fromOffset(UI.textWidth(ADVICE, 22, "title") + 58, 34),
		BackgroundColor3 = C.Yellow,
		ZIndex = 6,
		Parent = box,
	}, { UI.cut(10), UI.stroke(4) })
	UI.icon("star", 24, { AnchorPoint = CENTER, Position = UDim2.new(0, 20, 0.5, 0), Parent = sign })
	UI.label({
		Text = ADVICE,
		TextSize = 22,
		Role = "title",
		Dark = true,
		Fit = false,
		Position = UDim2.fromOffset(30, 0),
		Size = UDim2.new(1, -36, 1, 0),
		Parent = sign,
	})
end

local pick: (number) -> ()
local highlight: (number) -> ()

-- side by side, or upright one under the other
local function seat(index: number, count: number): (number, number)
	local place = index - (count + 1) / 2
	if wide then
		return 0, CARD_Y + place * (LOW + BETWEEN)
	end
	return place * (WIDTH + GAP), CARD_Y
end

local function buildCard(choice: Choice, index: number, count: number, best: boolean): Card
	local l = look(choice)
	local x, y = seat(index, count)
	local tilt = TILTS[(index - 1) % #TILTS + 1] * (if wide then 0.35 else 1)
	local holder = UI.new("TextButton", {
		Name = `Card{index}`,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, CARD_Y),
		Size = if wide then UDim2.fromOffset(LONG, LOW) else UDim2.fromOffset(WIDTH, HEIGHT),
		Visible = false,
		BackgroundTransparency = 1,
		AutoButtonColor = false,
		Selectable = false,
		Text = "",
		ZIndex = 5,
		Parent = screen,
	})
	local under = UI.panel({
		Name = "Under",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		Color = if l.legendary then LEGEND_GOLD else UI.shade(l.color, if l.rare then 1 else 0.7),
		Outline = 5,
		Cut = 26,
		Shadow = 0,
		Rotation = tilt,
		Visible = false,
		ZIndex = 0,
		Parent = holder,
	})
	local rays = if l.rare
		then UI.rays(
			screen,
			if l.legendary then LEGEND_GOLD else l.color,
			if l.legendary then 560 else 460,
			{ Position = UDim2.new(0.5, x, 0.5, y), ImageTransparency = 0.6, Visible = false, ZIndex = 4 }
		)
		else nil
	local box = UI.panel({
		Name = "Front",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		Color = UI.shade(l.color, 0.3):Lerp(C.Body, 0.6),
		Outline = 6,
		Cut = 26,
		Shadow = 10,
		Visible = false,
		Parent = holder,
	})
	buildPicture(box, l)
	local align = if wide then "Left" else "Center"
	UI.label({
		Text = choice.title,
		TextSize = if wide then 38 else 34,
		Role = "title",
		Align = align,
		Position = if wide then UDim2.fromOffset(188, 16) else UDim2.fromOffset(12, 178),
		Size = if wide then UDim2.new(1, -300, 0, 42) else UDim2.new(1, -24, 0, 40),
		Parent = box,
	})
	UI.label({
		Text = bright(choice.blurb),
		RichText = true,
		TextSize = if wide then 23 else 20,
		Wrap = true,
		Align = align,
		Color = C.Soft,
		Position = if wide then UDim2.fromOffset(188, 58) else UDim2.fromOffset(16, 220),
		Size = if wide then UDim2.new(1, -212, 0, 60) else UDim2.new(1, -32, 0, 74),
		Parent = box,
	})
	if l.legendary then
		buildLegend(box)
	else
		buildPips(box, l)
	end
	buildTag(box, l)
	if best then
		buildAdvice(box)
	end
	Input.chip(box, `Card{index}`, { Position = UDim2.fromOffset(12, 14), ZIndex = 7 })
	local press = UI.new("Frame", { -- the pad's sticker, on the card it would take
		Name = "Press",
		Position = UDim2.new(0.5, 0, 1, 2),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 8,
		Parent = box,
	})
	Input.chip(press, Enum.KeyCode.ButtonA)
	holder.Activated:Connect(function()
		pick(index)
	end)
	holder.MouseEnter:Connect(function()
		if Input.mode() == "Keyboard" then
			highlight(index)
		end
	end)
	local back = UI.panel({
		Name = "Back",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		Color = if l.legendary then LEGEND_GOLD elseif l.rare then l.color else C.Line,
		Outline = 6,
		Cut = 26,
		Shadow = 10,
		Texture = true,
		ZIndex = 9,
		Parent = holder,
	})
	UI.icon("star", 0, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(0.52, 0.4), Parent = back })
	local stroke = box:FindFirstChildOfClass("UIStroke") :: UIStroke
	return { holder = holder, box = box, back = back, under = under, rays = rays, press = press, stroke = stroke, x = x, y = y, tilt = tilt, look = l }
end

local function showFront(card: Card)
	card.back.Visible = false
	card.box.Visible, card.under.Visible = true, true
	if card.rays then
		card.rays.Visible = true
	end
end

local function showBack(card: Card)
	card.box.Visible, card.under.Visible = false, false
	if card.rays then
		card.rays.Visible = false
	end
	UI.tween(card.back, 0.01, { Size = UDim2.fromScale(1, 1) }) -- takes over when it was just folding
	card.back.Visible = true
end

-- DEALING AND PICKING -----------------------------------------------------------------------------------------------

local function clearCards()
	for _, card in cards do
		card.holder:Destroy()
		if card.rays then
			card.rays:Destroy()
		end
	end
	table.clear(cards)
	selected = 0
end

local function rest(card: Card): UDim2
	return UDim2.new(0.5, card.x, 0.5, card.y)
end

function highlight(index: number)
	if not open or picked or selected == index or not cards[index] then
		return
	end
	selected = index
	UI.sound("Hover")
	for i, card in cards do
		local on = i == index
		if not card.look.legendary then -- keeps its gold
			card.stroke.Color = if on then C.Yellow else C.Ink
		end
		card.holder.ZIndex = if on then 6 else 5
		card.press.Visible = on
		UI.tween(card.holder, 0.16, { Position = rest(card) + UDim2.fromOffset(0, if on then -12 else 0) })
		UI.tween(card.under, 0.16, { Rotation = if on then card.tilt * 1.9 else card.tilt })
	end
end

local function stopMotion()
	local old = motion
	motion = nil
	if old then
		old:cancel()
	end
end

-- badge, ribbon, clock and button go at once, the dark cover right behind them: the run may already go on
local function leaveScreen()
	open, shown = false, false
	GuiService.TouchControlsEnabled = true
	Input.setContext("Cards", false)
	UI.holdToasts("Cards", false)
	badge.Visible, clock.frame.Visible, rerollButton.Visible, mine.Visible = false, false, false, false
	dim.Active = false
	UI.rollUp(ribbon)
	UI.tween(dim, 0.15, { BackgroundTransparency = 1 })
end

local function hideScreen()
	screen.Visible = false
	clearCards()
end

-- cards turn over before they tumble, so no word turns with them
local function throwAway(except: number?)
	for i, card in cards do
		if i ~= except then
			card.holder.Active = false
			showBack(card)
			UI.tween(card.holder, 0.4, {
				Position = UDim2.new(0.5, card.x * 1.25, 1.7, 0),
				Rotation = card.tilt * 9,
			}, Enum.EasingStyle.Back, Enum.EasingDirection.In)
		end
	end
end

local function close()
	stopMotion()
	throwAway(nil)
	leaveScreen()
	motion = Timeline.play({}, { length = 0.45, onDone = hideScreen })
end

-- with friends, the run waits until everybody has chosen
local function waitForTeam(this: number)
	task.wait(0.7)
	while this == deal and teamChoosing and State.run and State.run.paused do
		waiting.Visible = true
		task.wait(0.1)
	end
	waiting.Visible = false
end

local function heroSpot(layer: Frame): UDim2
	local character = player.Character
	local root = character and character.PrimaryPart
	local spot = root and ScreenFx.atWorld(layer, root.Position)
	return spot or UDim2.fromOffset(layer.AbsoluteSize.X / 2 / UI.scaleOf(layer), layer.AbsoluteSize.Y / 2 / UI.scaleOf(layer))
end

-- the chosen card becomes a drop of goo with its picture and flies into the hero
local function send(card: Card)
	local color = card.look.color
	local layer: Frame
	local token: Frame
	motion = Timeline.play({
		{
			at = 0,
			run = function(handle)
				layer = ScreenFx.layer(handle, screen, 9)
			end,
		},
		{
			at = TOKEN,
			run = function(handle)
				local from = ScreenFx.at(layer, card.holder)
				token = UI.new("Frame", {
					Name = "Token",
					AnchorPoint = CENTER,
					Position = from,
					Size = UDim2.fromOffset(170, 170),
					BackgroundTransparency = 1,
					ZIndex = 8,
					Parent = layer,
				})
				ScreenFx.splat(token, color, 170)
				local picture = card.box:FindFirstChild("Model", true) or card.box:FindFirstChild("Icon", true)
				if picture and picture:IsA("GuiObject") then
					picture.Size, picture.Position, picture.ZIndex = UDim2.fromOffset(110, 110), UDim2.fromScale(0.5, 0.5), 4
					picture.Parent = token
				end
				card.holder.Visible = false
				if card.rays then
					card.rays.Visible = false
				end
				ScreenFx.burst(handle, layer, from, { count = 7, color = color, speed = 600, size = 24, life = 0.35 })
				local scale = UI.new("UIScale", { Name = "Pop", Parent = token })
				handle:tween(scale, HOME - TOKEN, { Scale = 0.45 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
				ScreenFx.travel(handle, layer, token, heroSpot(layer), HOME - TOKEN, color)
			end,
		},
		{
			at = HOME,
			run = function(handle)
				token.Visible = false
				local at = heroSpot(layer)
				ScreenFx.ring(handle, layer, at, color, 210, 0.35, 12)
				ScreenFx.burst(handle, layer, at, { count = 10, color = color, speed = 420, size = 20, life = 0.4 })
				UI.sound("Star")
			end,
		},
	}, { length = LEAVE, onDone = hideScreen })
end

function pick(index: number)
	local card = cards[index]
	if not open or picked or not card or os.clock() - dealtAt < PICK_AFTER or card.back.Visible then
		return
	end
	picked, teamChoosing = true, true
	UI.sound("CardPick")
	Bus.fire("PickCard", index)
	stopMotion()
	throwAway(index)
	card.holder.ZIndex = 8
	card.stroke.Color = C.White
	if card.look.legendary then
		UI.sound("Evolve")
	end
	card.holder.Visible = true
	showFront(card)
	leaveScreen()
	send(card)
	task.spawn(waitForTeam, deal)
end

local function reroll()
	if not open or picked or #cards == 0 or os.clock() - dealtAt < PICK_AFTER then
		return
	elseif rerolls <= 0 then
		UI.sound("Error")
		UI.shake(rerollButton)
		return
	end
	picked = true -- nothing to take until the new cards are here
	stopMotion()
	UI.setEnabled(rerollButton, false)
	throwAway(nil)
	Bus.fire("Reroll")
end

-- one card out of the badge: it flies face down, turns over and is there
local function launchBeats(card: Card, at: number): { Timeline.Beat }
	local hold = if card.look.legendary then LEGEND_HOLD else 0
	local beats: { Timeline.Beat } = {
		{
			at = at,
			run = function(handle)
				card.holder.Visible = true
				card.back.Rotation = card.tilt * 9
				local small = UI.new("UIScale", { Name = "Pop", Scale = 0.3, Parent = card.back })
				handle:tween(small, TRAVEL, { Scale = 1 }, Enum.EasingStyle.Quart)
				handle:tween(card.back, TRAVEL, { Rotation = 0 }, Enum.EasingStyle.Quart)
				handle:tween(card.holder, TRAVEL, { Position = rest(card) }, Enum.EasingStyle.Quart)
				UI.sound("Card")
			end,
		},
		{
			at = at + TRAVEL + hold - FOLD,
			run = function(handle)
				handle:tween(card.back, FOLD, { Size = UDim2.fromScale(0, 1) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end,
		},
		{
			at = at + TRAVEL + hold,
			run = function()
				showFront(card)
				if card.look.rare then -- the light behind it is all it gets: nothing may fly over what has to be read
					UI.sound(if card.look.legendary then "Reveal" else "Milestone")
				end
			end,
		},
	}
	if hold > 0 then -- something is in there: two shakes, each a little harder
		for i, late in { 0.02, 0.1 } do
			table.insert(beats, {
				at = at + TRAVEL + late,
				run = function(handle)
					card.back.Rotation = (if i == 1 then -1 else 1) * (4 + i * 3)
					handle:tween(card.back, 0.07, { Rotation = 0 })
					local layer = ScreenFx.layer(handle, screen, 4)
					ScreenFx.gather(handle, layer, ScreenFx.at(layer, card.holder), LEGEND_GOLD, 380, 8, 0.12)
					UI.sound("Tick")
				end,
			})
		end
	end
	return beats
end

-- the old level, a splash of white, the new level. Then the badge makes room for the cards
local function badgeBeats(level: number, count: number): { Timeline.Beat }
	local layer: Frame
	local side = if count % 2 == 1 then 1 else -1 -- the end where no card has its tag
	return {
		{
			at = 0,
			run = function(handle)
				layer = ScreenFx.layer(handle, screen, 8)
				paintBadge(C.Line)
				badgeLabel.Text = `LV {math.max(level - 1, 1)}`
				badge.Position = UDim2.new(0.5, 0, 0.5, CARD_Y)
				badge.Visible = true
				UI.pop(badge, 1.35)
				ScreenFx.gather(handle, layer, ScreenFx.at(layer, badge), C.Yellow, 330, 8, NEW_NUMBER)
			end,
		},
		{
			at = TURN_WHITE,
			run = function(handle)
				ScreenFx.white(handle, layer, ScreenFx.at(layer, badge), C.Yellow, BADGE * 1.15, NEW_NUMBER - TURN_WHITE, 0.2)
			end,
		},
		{
			at = NEW_NUMBER,
			run = function()
				paintBadge(C.Orange)
				badgeLabel.Text = `LV {level}`
				UI.pop(badge, 1.4)
				UI.sound("Star")
			end,
		},
		{
			at = LAUNCH + 0.02,
			run = function(handle)
				handle:tween(badge, 0.18, { Position = UDim2.new(0.5, side * BADGE_HOME.X, 0.5, BADGE_HOME.Y - lift) }, Enum.EasingStyle.Quart)
				UI.unroll(ribbon, 0.2)
			end,
		},
	}
end

-- one little picture per card of this run, with its level. "!" = evolved
local function newChip(order: number, info: any, level: number, evolved: boolean)
	local frame = UI.new("Frame", {
		Name = "Chip",
		Size = UDim2.fromOffset(CHIP, CHIP),
		BackgroundColor3 = if evolved then C.Yellow else UI.shade(info.color, 0.55),
		LayoutOrder = order,
		Parent = mine,
	}, { UI.cut(11), UI.stroke(3) })
	if info.model then
		UI.viewport({ Model = info.model, Size = UDim2.fromScale(1, 1), Spin = false, Parent = frame })
	else
		UI.icon(info.icon, 32, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), Parent = frame })
	end
	UI.label({
		Text = if evolved then "!" else tostring(level),
		TextSize = 18,
		Role = "title",
		Color = if evolved or level >= GameConfig.Run.MaxCardLevel then C.Yellow else C.White,
		Fit = false,
		AnchorPoint = CENTER,
		Position = UDim2.new(1, -5, 1, -4),
		Size = UDim2.fromOffset(18, 18),
		ZIndex = 5,
		Parent = frame,
	})
end

local function showMine()
	for _, child in mine:GetChildren() do
		if child.Name == "Chip" then
			child:Destroy()
		end
	end
	local run = State.run
	local n = 0
	if run then
		if run.cards[Weapons.GUN_EVOLVED] then
			n += 1
			newChip(n, { color = C.Yellow, icon = "gun" }, 1, true)
		end
		for _, list in { Weapons.gunCards, Weapons.abilities, Weapons.passives, Weapons.legendaries } :: { { any } } do
			for _, info in list do
				local level = run.cards[info.id] or 0
				if level > 0 then
					n += 1
					newChip(n, info, level, run.cards[info.id .. "!"] ~= nil)
				end
			end
		end
	end
	mine.Visible = n > 0
end

local function dealCards(data: any)
	deal += 1
	stopMotion()
	clearCards()
	local fresh = not shown
	open, shown, picked = true, true, false
	wide = UI.isUpright()
	lift = if not wide then 0 elseif #data.choices > 3 then 206 else 108
	ribbon.Position = UDim2.new(0.5, 0, 0.5, -238 - lift)
	clock.frame.Position = UDim2.new(0.5, 0, 0.5, 206 + lift)
	rerollButton.Position = UDim2.new(0.5, 0, 0.5, 246 + lift)
	mine.Position = UDim2.new(0.5, 0, 0.5, 302 + lift)
	local free, packed = data.rerolls or 0, data.packed or 0
	rerolls = free + packed
	ends = data.ends or os.clock() + GameConfig.Run.CardTime
	total = math.max(ends - os.clock(), 0.1)
	lastTick, dealtAt = 0, os.clock()
	waiting.Visible = false
	rerollLabel.Text = if free > 0 then `REROLL  x{free}` elseif packed > 0 then `USE PACK  x{packed}` else "REROLL"
	UI.setEnabled(rerollButton, rerolls > 0)
	clock.frame.Visible, rerollButton.Visible = true, true
	showMine()
	Input.setContext("Cards", true)
	UI.holdToasts("Cards", true)
	GuiService.TouchControlsEnabled = false -- nobody moves while choosing
	local beats: { Timeline.Beat } = {}
	if fresh then
		screen.Visible = true
		ribbon.Visible = false
		dim.Active = true
		UI.tween(dim, 0.08, { BackgroundTransparency = DIM })
		beats = badgeBeats(if State.run then State.run.playerLevel else 1, #data.choices)
	end
	local start = if fresh then LAUNCH else 0
	local best = advise(data.choices)
	for i, choice in data.choices do
		cards[i] = buildCard(choice, i, #data.choices, i == best)
		local more = launchBeats(cards[i], start + (i - 1) * STEP)
		table.move(more, 1, #more, #beats + 1, beats)
	end
	table.insert(beats, {
		at = PICK_AFTER,
		run = function()
			if Input.mode() == "Gamepad" and selected == 0 then
				highlight(math.ceil(#cards / 2))
			end
		end,
	})
	motion = Timeline.play(beats, { length = 1.2 })
end

local function onCards(data: any)
	teamChoosing = false
	if data then
		dealCards(data)
	elseif open then -- time ran out or the run ended
		close()
	end
end

-- BUILD -------------------------------------------------------------------------------------------------------------

local function stepClock()
	if not open then
		return
	elseif not State.run then -- left the run in the middle of a choice
		close()
		return
	end
	local left = math.max(ends - os.clock(), 0)
	clock.set(left / total)
	local second = math.ceil(left)
	if second ~= lastTick then
		lastTick = second
		clock.color(if second <= 4 then C.Orange else C.Yellow)
		if second <= 3 and second > 0 then
			UI.sound("Tick")
		end
	end
end

local function build()
	gui = UI.root("Cards", 30, Enum.ScreenInsets.DeviceSafeInsets)
	screen = UI.new("Frame", { Name = "Screen", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Visible = false, Parent = gui })
	dim = UI.dim(screen, nil, 1)
	ribbon = UI.ribbon({
		Text = "LEVEL UP!",
		TextSize = 58,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, -238),
		Size = UDim2.fromOffset(400, 74),
		ZIndex = 4,
		Parent = screen,
	})
	badge = UI.new("Frame", {
		Name = "Badge",
		AnchorPoint = CENTER,
		Size = UDim2.fromOffset(BADGE, BADGE),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 6,
		Parent = screen,
	})
	local _, paint = ScreenFx.splat(badge, C.Orange, BADGE)
	paintBadge = paint
	badgeLabel = UI.label({ TextSize = 42, Role = "title", Fit = false, ZIndex = 5, Parent = badge })
	clock = UI.bar({
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 206),
		Size = UDim2.fromOffset(420, 16),
		Color = C.Yellow,
		ZIndex = 4,
		Parent = screen,
	})
	rerollButton, rerollLabel = UI.button({
		Text = "REROLL",
		Icon = "clover",
		Variant = "teal",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 246),
		Size = UDim2.fromOffset(250, 52),
		ZIndex = 4,
		OnClick = reroll,
		Parent = screen,
	})
	rerollButton.Selectable = false -- the pad uses its own button, so A always takes the card
	Input.chip(rerollButton, "Reroll", { Position = UDim2.new(1, -4, 0, 4) })
	mine = UI.new("Frame", {
		Name = "Mine",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 302),
		Size = UDim2.new(1, 0, 0, CHIP),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 4,
		Parent = screen,
	}, {
		UI.new("UIListLayout", {
			FillDirection = Enum.FillDirection.Horizontal,
			HorizontalAlignment = Enum.HorizontalAlignment.Center,
			VerticalAlignment = Enum.VerticalAlignment.Center,
			Padding = UDim.new(0, 7),
			SortOrder = Enum.SortOrder.LayoutOrder,
		}),
	})
	UI.label({ Text = "YOUR CARDS", TextSize = 24, Role = "title", Fit = false, LayoutOrder = 0, Size = UDim2.fromOffset(136, CHIP), Parent = mine })
	waiting =
		UI.panel({ AnchorPoint = CENTER, Position = UDim2.new(0.5, 0, 0.5, 200), Size = UDim2.fromOffset(330, 48), Cut = 14, Visible = false, Parent = gui })
	UI.label({ Text = "WAITING FOR FRIENDS", TextSize = 28, Role = "title", Parent = waiting })
end

local function move(by: number)
	if #cards > 0 then
		highlight(if selected == 0 then (if by > 0 then 1 else #cards) else (selected - 1 + by) % #cards + 1)
	end
end

function Cards.init()
	build()
	for i = 1, 4 do
		Input.on(`Card{i}`, function()
			pick(i)
		end)
	end
	Input.on("Left", function()
		move(-1)
	end)
	Input.on("Right", function()
		move(1)
	end)
	Input.on("Confirm", function()
		pick(selected)
	end)
	Input.on("Reroll", reroll)
	UI.blurWhile("Cards", function()
		return shown and State.run ~= nil
	end, BLUR)
	Bus.on("Cards", onCards)
	Bus.on("RunEnd", function()
		onCards(nil)
	end)
	RunService.RenderStepped:Connect(stepClock)
end

return Cards
