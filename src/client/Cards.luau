--!strict
-- The level-up screen. A badge shows the old level, turns white and shows the new one, three or four cards burst out of it. The one you take
-- flies to your hero, the others fall. The run stands still meanwhile, so it is fast: PICK_AFTER seconds and you can choose.
-- Bus "Cards" opens it (or deals again after a reroll), Bus "Cards" with nil closes it. Fires PickCard (i) and Reroll.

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

type Choice = { id: string, kind: string, level: number, title: string, blurb: string, legendary: boolean? }
type Card = {
	holder: TextButton,
	box: Frame, -- the front: straight and at full size, because of its words
	back: Frame, -- without words, so it may turn and grow
	under: Frame, -- a tilted sheet behind the front
	rays: ImageLabel?, -- of a rare one, behind all the cards
	stroke: UIStroke,
	x: number,
	tilt: number,
	look: Look,
}

local WIDTH, HEIGHT, GAP = 252, 344, 26
local CARD_Y = -4 -- from the middle of the screen
local TILTS = { -4, 2.5, -2.5, 4 }

-- seconds after the level-up
local TURN_WHITE, NEW_NUMBER, LAUNCH = 0.1, 0.17, 0.2
local STEP, TRAVEL, FOLD = 0.03, 0.15, 0.06 -- from card to card, from the badge to its place, turning over
local PICK_AFTER = 0.45 -- a tap meant for the fight is not a choice
-- seconds after the choice
local TOKEN, HOME, LEAVE = 0.12, 0.38, 0.85 -- it becomes a drop of goo, reaches the hero, all is gone
local BADGE = 118
local BADGE_HOME = Vector2.new(226, -232) -- at an end of the ribbon
local DIM = 0.5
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
			model = if ability then ability.model else nil,
			icon = "star",
			tag = "EVOLVE!",
			tagColor = C.Orange,
			level = GameConfig.Run.MaxCardLevel,
			rare = true,
		}
	end
	local info: any = Weapons.abilityById[choice.id] or Weapons.passiveById[choice.id]
	if not info then
		return { color = C.Pink, icon = "heart", tag = nil, tagColor = C.Teal, level = 0, rare = false }
	end
	return {
		color = info.color,
		model = info.model,
		icon = info.icon or "star",
		tag = if choice.level <= 1 then "NEW!" else nil,
		tagColor = C.Teal,
		level = choice.level,
		rare = choice.level >= GameConfig.Run.MaxCardLevel,
	}
end

local function buildPicture(box: Frame, l: Look)
	local top = UI.new("Frame", {
		Name = "Picture",
		Position = UDim2.fromOffset(12, 12),
		Size = UDim2.new(1, -24, 0, 158),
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
			Position = UDim2.new(0.5, (i - (most + 1) / 2) * 34, 1, -26),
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
		UI.icon("star", if i == 0 then 42 else 32, { AnchorPoint = CENTER, Position = UDim2.new(0.5, i * 42, 1, -26), Parent = box })
	end
end

local pick: (number) -> ()
local highlight: (number) -> ()

local function buildCard(choice: Choice, index: number, count: number): Card
	local l = look(choice)
	local x = (index - (count + 1) / 2) * (WIDTH + GAP)
	local tilt = TILTS[(index - 1) % #TILTS + 1]
	local holder = UI.new("TextButton", {
		Name = `Card{index}`,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, CARD_Y),
		Size = UDim2.fromOffset(WIDTH, HEIGHT),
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
			if l.legendary then 700 else 520,
			{ Position = UDim2.new(0.5, x, 0.5, CARD_Y), ImageTransparency = 0.35, Visible = false, ZIndex = 4 }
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
	UI.label({ Text = choice.title, TextSize = 34, Role = "title", Position = UDim2.fromOffset(12, 178), Size = UDim2.new(1, -24, 0, 40), Parent = box })
	UI.label({
		Text = choice.blurb,
		TextSize = 20,
		Wrap = true,
		Color = C.Soft,
		Position = UDim2.fromOffset(16, 220),
		Size = UDim2.new(1, -32, 0, 74),
		Parent = box,
	})
	if l.legendary then
		buildLegend(box)
	else
		buildPips(box, l)
	end
	buildTag(box, l)
	Input.chip(box, `Card{index}`, { Position = UDim2.fromOffset(12, 14), ZIndex = 7 })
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
	return { holder = holder, box = box, back = back, under = under, rays = rays, stroke = stroke, x = x, tilt = tilt, look = l }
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
	return UDim2.new(0.5, card.x, 0.5, CARD_Y)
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
	Input.setContext("Cards", false)
	UI.holdToasts("Cards", false)
	badge.Visible, clock.frame.Visible, rerollButton.Visible = false, false, false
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
local function waitForTeam(mine: number)
	task.wait(0.7)
	while mine == deal and teamChoosing and State.run and State.run.paused do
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
				ScreenFx.ring(handle, layer, ScreenFx.at(layer, card.holder), color, 520, 0.35, 16)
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
				ScreenFx.burst(handle, layer, from, { count = 16, color = color, speed = 800, size = 30, life = 0.5, stars = card.look.rare })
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
			run = function(handle)
				showFront(card)
				if card.look.rare then -- lands harder: ring, stars, and the light behind it stays
					local layer = ScreenFx.layer(handle, screen, 4)
					local spot = ScreenFx.at(layer, card.holder)
					ScreenFx.ring(handle, layer, spot, card.look.color, 620, 0.45, 22)
					ScreenFx.burst(handle, layer, spot, { count = 24, color = card.look.color, speed = 1300, size = 30, stars = true })
					UI.sound(if card.look.legendary then "Reveal" else "Milestone")
					if card.look.legendary then
						ScreenFx.flash(LEGEND_GOLD, 0.4)
						ScreenFx.ring(handle, layer, spot, C.White, 900, 0.6, 14)
						ScreenFx.burst(handle, layer, spot, { count = 20, color = LEGEND_GOLD, speed = 1700, size = 24, life = 1, stars = true })
					end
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
				ScreenFx.gather(handle, layer, ScreenFx.at(layer, badge), C.Yellow, 330, 14, NEW_NUMBER)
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
			run = function(handle)
				local at = ScreenFx.at(layer, badge)
				paintBadge(C.Orange)
				badgeLabel.Text = `LV {level}`
				UI.pop(badge, 1.4)
				ScreenFx.ring(handle, layer, at, C.Yellow, 760, 0.4, 20)
				ScreenFx.burst(handle, layer, at, { count = 22, color = C.Yellow, speed = 1200, size = 26, life = 0.6, stars = true })
				UI.sound("Star")
			end,
		},
		{
			at = LAUNCH + 0.02,
			run = function(handle)
				handle:tween(badge, 0.18, { Position = UDim2.new(0.5, side * BADGE_HOME.X, 0.5, BADGE_HOME.Y) }, Enum.EasingStyle.Quart)
				UI.unroll(ribbon, 0.2)
			end,
		},
	}
end

local function dealCards(data: any)
	deal += 1
	stopMotion()
	clearCards()
	local fresh = not shown
	open, shown, picked = true, true, false
	local free, packed = data.rerolls or 0, data.packed or 0
	rerolls = free + packed
	ends = data.ends or os.clock() + GameConfig.Run.CardTime
	total = math.max(ends - os.clock(), 0.1)
	lastTick, dealtAt = 0, os.clock()
	waiting.Visible = false
	rerollLabel.Text = if free > 0 then `REROLL  x{free}` elseif packed > 0 then `USE PACK  x{packed}` else "REROLL"
	UI.setEnabled(rerollButton, rerolls > 0)
	clock.frame.Visible, rerollButton.Visible = true, true
	Input.setContext("Cards", true)
	UI.holdToasts("Cards", true)
	local beats: { Timeline.Beat } = {}
	if fresh then
		screen.Visible = true
		ribbon.Visible = false
		dim.Active = true
		UI.tween(dim, 0.08, { BackgroundTransparency = DIM })
		beats = badgeBeats(if State.run then State.run.playerLevel else 1, #data.choices)
	end
	local start = if fresh then LAUNCH else 0
	for i, choice in data.choices do
		cards[i] = buildCard(choice, i, #data.choices)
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
		Position = UDim2.new(0.5, 0, 0.5, 258),
		Size = UDim2.fromOffset(250, 60),
		ZIndex = 4,
		OnClick = reroll,
		Parent = screen,
	})
	rerollButton.Selectable = false -- the pad uses its own button, so A always takes the card
	Input.chip(rerollButton, "Reroll", { Position = UDim2.new(1, -4, 0, 4) })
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
	end)
	Bus.on("Cards", onCards)
	Bus.on("RunEnd", function()
		onCards(nil)
	end)
	RunService.RenderStepped:Connect(stepClock)
end

return Cards
