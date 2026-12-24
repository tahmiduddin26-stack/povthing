--!strict
-- The kill streak on the screen: the RAMPAGE meter under the combo, the coloured edge, the big stamps (Bus "Stamp"), the coins of a jackpot
-- that fly into the counters, and the arrow to a golden monster that is out of sight. Everything here is built once and used again.
-- Words are there or not: only the box behind them moves.

local RunService = game:GetService("RunService")

local Bus = require(script.Parent.Bus)
local Heat = require(script.Parent.Heat)
local Gates = require(script.Parent.Game.Gates)
local Hud = require(script.Parent.Hud)
local Input = require(script.Parent.Input)
local Rare = require(script.Parent.Rare)
local ScreenFx = require(script.Parent.ScreenFx)
local State = require(script.Parent.State)
local Timeline = require(script.Parent.Timeline)
local UI = require(script.Parent.UI)

local FrenzyHud = {}
local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local root: Frame

---------------------------------------------------------------------------
-- the meter, right under the combo
---------------------------------------------------------------------------

local meter: Frame
local meterName: TextLabel
local meterBar: UI.Bar
local shownPower = -1

local function buildMeter()
	meter = UI.new("Frame", {
		Name = "Meter",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -22, 0.5, 4),
		Size = UDim2.fromOffset(196, 46),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = root,
	})
	meterName = UI.label({ TextSize = 26, Role = "title", Stroke = 4, Fit = false, Align = "Right", Size = UDim2.new(1, -2, 0, 26), Parent = meter })
	Input.onMode(function(mode) -- on phones the buttons are down there, so it gets the line above the combo, its name on the left
		local touch = mode == "Touch"
		meter.Position = UDim2.new(1, -22, 0.5, if touch then -285 else 4)
		meterName.Position = if touch then UDim2.fromOffset(-206, 22) else UDim2.new()
	end)
	meterBar = UI.bar({ Position = UDim2.fromOffset(0, 28), Size = UDim2.new(1, 0, 0, 15), Value = 0, Parent = meter })
end

local function stepMeter()
	local power, look = Heat.power(), Heat.look()
	local paused = State.run == nil or State.run.paused -- level up cards and films have the screen to themselves
	local on = not paused and (power > 0 or Heat.fill > 0.12)
	if meter.Visible ~= on then
		meter.Visible = on
	end
	if not on then
		shownPower = -1
		return
	end
	if power ~= shownPower then
		local up = power > shownPower and shownPower >= 0
		shownPower = power
		meterName.Text = if look then look.name else ""
		meterName.TextColor3 = if look then look.color else C.White
		-- the bar is on its way to the next tier, so it has that one's colour already
		meterBar.color(if Heat.over then Heat.OVERDRIVE.color else (Heat.TIERS[power + 1] or Heat.OVERDRIVE).color)
		meterBar.set(Heat.fill)
		if up then
			UI.pop(meterBar.frame, 1.25)
		end
	end
	meterBar.set(Heat.fill)
end

---------------------------------------------------------------------------
-- the edge of the screen: glows in the colour of the tier. It breathes slowly, it never blinks
---------------------------------------------------------------------------

local EDGE = { 0, 0.06, 0.12, 0.18, 0.24, 0.32 } -- strength by power
local edges: { Frame } = {}
local edgeNow, edgeShown = 0, -1
local edgeColor = C.White

local function buildEdges()
	local gui = UI.root("FrenzyEdges", 4, Enum.ScreenInsets.None) -- under the red one, being hurt matters more
	for _, e in
		{
			{ UDim2.fromScale(0, 0), UDim2.fromScale(0.13, 1), 0 },
			{ UDim2.fromScale(0.87, 0), UDim2.fromScale(0.13, 1), 180 },
			{ UDim2.fromScale(0, 0), UDim2.fromScale(1, 0.16), 90 },
			{ UDim2.fromScale(0, 0.84), UDim2.fromScale(1, 0.16), 270 },
		}
	do
		table.insert(
			edges,
			UI.new("Frame", {
				Position = e[1],
				Size = e[2],
				BorderSizePixel = 0,
				Visible = false,
				Parent = gui,
			}, { UI.new("UIGradient", { Rotation = e[3], Transparency = NumberSequence.new(0, 1) }) })
		)
	end
end

local function stepEdges(dt: number)
	local power, look = Heat.power(), Heat.look()
	local now = os.clock()
	local paused = State.run == nil or State.run.paused -- choosing a card is a calm moment: no glow, no stamps
	root.Visible = not paused and not Hud.hushed()
	local want = if paused then 0 else EDGE[power] or 0
	if want > 0 and power >= 4 then
		want *= 0.88 + 0.12 * math.sin(now * 3)
	end
	edgeNow += (want - edgeNow) * math.min(1, dt * 5)
	if edgeNow < 0.01 and want == 0 then
		edgeNow = 0
	end
	if look then
		local goal = if Heat.over then look.color:Lerp(Heat.ACCENT, 0.5 + 0.5 * math.sin(now * 1.8)) else look.color
		edgeColor = edgeColor:Lerp(goal, math.min(1, dt * 6))
	end
	if math.abs(edgeNow - edgeShown) > 0.008 or (edgeNow == 0) ~= (edgeShown == 0) then
		edgeShown = edgeNow
		for _, edge in edges do
			edge.Visible = edgeNow > 0
			edge.BackgroundTransparency = 1 - edgeNow
			edge.BackgroundColor3 = edgeColor
		end
	end
end

---------------------------------------------------------------------------
-- stamps
---------------------------------------------------------------------------

-- rank: a smaller one never covers a bigger one. wait: it comes later instead of not at all
type Stamp = { text: string, sub: string?, color: Color3, deep: Color3, size: number, time: number, rank: number, wait: boolean? }
-- at the left, under the health: the middle of the screen belongs to the fight
local STAMP_AT = Vector2.new(200, 252)
local STAMP_SHARE = 0.6 -- of the asked size
local STAMP_SUB = 22
local LAND = 0.09
local LEAVE = 0.12

local stamp: Frame
local stampBox: Frame
local stampFace: Frame
local stampUnder: Frame
local stampScale: UIScale
local stampTitle: TextLabel
local stampSub: TextLabel
local stampSubBox: Frame
local stampRays: ImageLabel
local playing: { rank: number, handle: Timeline.Handle }? = nil
local later: { Stamp } = {}

local function buildStamp()
	stamp = UI.new("Frame", {
		Name = "Stamp",
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(STAMP_AT.X, STAMP_AT.Y),
		Size = UDim2.fromOffset(400, 100),
		BackgroundTransparency = 1,
		Rotation = -3,
		Visible = false,
		ZIndex = 10,
		Parent = root,
	})
	stampRays = UI.rays(stamp, C.Yellow, 260, { ImageTransparency = 0.5, Visible = false })
	stampScale = UI.new("UIScale", { Name = "Pop" })
	stampBox = UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		ZIndex = 2,
		Parent = stamp,
	}, { stampScale })
	stampUnder =
		UI.panel({ Name = "Under", Size = UDim2.new(1, 14, 1, 6), Position = UDim2.fromOffset(-7, -3), Rotation = 4, Cut = 30, Shadow = 0, Parent = stampBox })
	stampFace = UI.panel({ Name = "Face", Size = UDim2.fromScale(1, 1), Cut = 30, Outline = 6, Shadow = 9, Texture = true, ZIndex = 2, Parent = stampBox })
	stampTitle = UI.label({ TextSize = 90, Role = "title", Stroke = 7, Fit = false, ZIndex = 5, Parent = stamp })
	stampSubBox = UI.panel({ AnchorPoint = CENTER, Position = UDim2.new(0.5, 0, 1, 16), Cut = 13, Shadow = 5, ZIndex = 6, Parent = stamp })
	stampSub = UI.label({ TextSize = STAMP_SUB, Role = "title", Color = C.Yellow, Fit = false, Parent = stampSubBox })
end

local function hideStamp()
	stamp.Visible = false
	playing = nil
end

local playStamp: (Stamp) -> ()

local function stampDone()
	hideStamp()
	local following = table.remove(later, 1)
	if following then
		playStamp(following)
	end
end

function playStamp(s: Stamp)
	local before = playing
	if before then
		before.handle:cancel()
	end
	local size = math.round(s.size * STAMP_SHARE)
	local wide, high = UI.textWidth(s.text, size, "title") + 44, math.round(size * 1.02) + 8
	local layer: Frame
	stamp.Size = UDim2.fromOffset(wide, high)
	stamp.Position = UDim2.fromOffset(math.max(STAMP_AT.X, wide / 2 + 24), STAMP_AT.Y)
	stampFace.BackgroundColor3, stampUnder.BackgroundColor3 = s.color, s.deep
	stampTitle.Text, stampTitle.TextSize = s.text, size
	stampRays.Visible, stampRays.ImageColor3 = false, s.color
	stampTitle.Visible, stampSubBox.Visible = false, false
	local sub = s.sub
	if sub and sub ~= "" then
		stampSub.Text = sub
		stampSubBox.Size = UDim2.fromOffset(UI.textWidth(sub, STAMP_SUB, "title") + 32, 32)
	end
	stampScale.Scale = 1.35
	stamp.Visible = true
	local leaves = LAND + s.time
	local show = Timeline.play({
		{
			at = 0,
			run = function(handle)
				handle:tween(stampScale, LAND, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end,
		},
		{
			at = LAND,
			run = function(handle)
				stampTitle.Visible = true
				layer = ScreenFx.layer(handle, root, 0) -- behind the words
				local at = ScreenFx.at(layer, stamp)
				local big = s.rank >= 5
				ScreenFx.ring(handle, layer, at, s.color, wide * (if big then 1.3 else 1.1), 0.4, if big then 10 else 6)
				ScreenFx.burst(handle, layer, at, {
					count = 4 + s.rank,
					color = s.color,
					speed = 320 + s.rank * 30,
					size = 12 + s.rank,
					life = 0.45,
				})
				stampRays.Visible = big
				handle:tween(stampScale, 0.05, { Scale = 0.94 }) -- gives way for a moment
			end,
		},
		{
			at = LAND + 0.05,
			run = function(handle)
				handle:tween(stampScale, 0.16, { Scale = 1 }, Enum.EasingStyle.Back)
			end,
		},
		{
			at = LAND + 0.18,
			run = function()
				stampSubBox.Visible = sub ~= nil and sub ~= ""
			end,
		},
		{
			at = leaves,
			run = function(handle)
				stampTitle.Visible, stampSubBox.Visible, stampRays.Visible = false, false, false
				handle:tween(stampScale, LEAVE, { Scale = 0.01 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
			end,
		},
	}, { length = leaves + LEAVE, onDone = stampDone })
	playing = { rank = s.rank, handle = show }
end

local function onStamp(s: Stamp)
	local now = playing
	if not now or s.rank >= now.rank and not s.wait then
		playStamp(s)
	elseif s.wait and #later < 3 then
		table.insert(later, s)
	end
end

---------------------------------------------------------------------------
-- the jackpot: coins and gems fly from the monster into the counters
---------------------------------------------------------------------------

local gemPill: Frame
local gemLabel: TextLabel
local gemTurn = 0

local function buildGems()
	gemPill, gemLabel = UI.pill({
		Icon = "gem",
		Text = "+0",
		AnchorPoint = Vector2.new(1, 0),
		Position = UDim2.new(1, -234, 0, 32),
		Size = UDim2.fromOffset(100, 34),
		Visible = false,
		Parent = UI.root("FrenzyGems", 11, Enum.ScreenInsets.DeviceSafeInsets), -- in one row with the coins of client/Hud,
	})
end

local function onJackpot(data: any)
	local coins, gems = data.coins, data.gems
	local words = {}
	if coins > 0 then
		table.insert(words, `+{UI.number(coins)} COINS`)
	end
	if gems > 0 then
		table.insert(words, `+{gems} GEMS`)
	end
	onStamp({
		text = "JACKPOT!",
		sub = table.concat(words, "   "),
		color = Color3.fromHex("FFC21F"),
		deep = Color3.fromHex("A34100"),
		size = 100,
		time = 1.5,
		rank = 6,
		wait = playing ~= nil and playing.rank > 6,
	})
	gemTurn += 1
	local turn = gemTurn
	gemPill.Visible = gems > 0
	gemLabel.Text = "+0"
	Timeline.play({
		{
			at = 0.12,
			run = function(handle)
				local layer = ScreenFx.layer(handle, root, 12)
				local from = ScreenFx.atWorld(layer, data.at) or UDim2.fromOffset(root.AbsoluteSize.X / UI.scale() / 2, 330)
				if coins > 0 then
					local counter = Hud.coinCounter()
					ScreenFx.fly(handle, layer, from, ScreenFx.at(layer, counter), "coin", math.clamp(coins // 6, 8, 16), 0.6, function(i)
						UI.pop(counter, 1.18)
						Bus.fire("Beat", { what = "Golden", beat = "coin", mine = true, k = i })
					end)
				end
				if gems > 0 then
					local count = math.min(gems, 8)
					ScreenFx.fly(handle, layer, from, ScreenFx.at(layer, gemPill), "gem", count, 0.85, function(i)
						gemLabel.Text = `+{math.round(gems * i / count)}`
						UI.pop(gemPill, 1.25)
					end)
				end
			end,
		},
	}, {
		length = 3,
		onDone = function()
			if turn == gemTurn then
				gemPill.Visible = false
			end
		end,
	})
end

---------------------------------------------------------------------------
-- where the golden one is, when it is out of sight
---------------------------------------------------------------------------

local pointer: Frame
local pointerCoin: GuiObject, pointerGate: GuiObject
local tip: Frame
local SIDE, TOP, LOW = 64, 118, 60 -- how far the arrow stays from the edges
local BUTTONS = 330 -- the corner that belongs to the thumb

local function buildPointer()
	pointer = UI.new("Frame", {
		Name = "GoldenArrow",
		AnchorPoint = CENTER,
		Size = UDim2.fromOffset(54, 54),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = root,
	})
	tip = UI.new("Frame", {
		AnchorPoint = CENTER,
		Size = UDim2.fromOffset(24, 24),
		BackgroundColor3 = C.Yellow,
		BorderSizePixel = 0,
		Parent = pointer,
	}, { UI.stroke(4) })
	UI.new("Frame", {
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = C.Yellow,
		BorderSizePixel = 0,
		ZIndex = 2,
		Parent = pointer,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(1, 0) }), UI.stroke(4) })
	pointerCoin = UI.icon("coin", 42, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), ZIndex = 3, Parent = pointer })
	pointerGate = UI.icon("wind", 42, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), ZIndex = 3, Parent = pointer })
end

local function stepPointer()
	local run = State.run
	local gate = if run and run.gate and Gates.at then Gates.at.Position + Vector3.new(0, 5, 0) else nil -- the way out goes first
	local at, camera = gate or Rare.golden(), workspace.CurrentCamera
	if not at or not camera or (run and run.paused) or Hud.bannerUp() then
		pointer.Visible = false
		return
	end
	local point = camera:WorldToViewportPoint(at)
	local view = camera.ViewportSize
	if point.Z > 0 and point.X > 0 and point.X < view.X and point.Y > 0 and point.Y < view.Y then
		pointer.Visible = false
		return
	end
	local dx, dy = point.X - view.X / 2, point.Y - view.Y / 2
	if point.Z < 0 then
		dx, dy = -dx, -dy
	end
	local s = UI.scaleOf(root)
	local size = root.AbsoluteSize / s
	local halfX, halfY = size.X / 2 - SIDE, (size.Y - TOP - LOW) / 2
	local k = math.min(halfX / math.max(math.abs(dx), 0.001), halfY / math.max(math.abs(dy), 0.001))
	local x, y = size.X / 2 + dx * k, TOP + halfY + dy * k
	if x > size.X - BUTTONS and y > size.Y - BUTTONS then
		y = size.Y - BUTTONS
	end
	pointerCoin.Visible, pointerGate.Visible = gate == nil, gate ~= nil
	local angle = math.atan2(dy, dx)
	pointer.Position = UDim2.fromOffset(x, y)
	tip.Position = UDim2.new(0.5, math.cos(angle) * 27, 0.5, math.sin(angle) * 27)
	tip.Rotation = math.deg(angle) + 45
	pointer.Visible = true
end

---------------------------------------------------------------------------
-- start
---------------------------------------------------------------------------

local function reset()
	table.clear(later)
	local now = playing
	if now then
		now.handle:cancel()
	end
	hideStamp()
	gemPill.Visible = false
end

function FrenzyHud.init()
	root = UI.new("Frame", { Name = "Root", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Parent = UI.root("Frenzy", 11) })
	buildEdges()
	buildMeter()
	buildStamp()
	buildGems()
	buildPointer()
	Bus.on("Stamp", onStamp)
	Bus.on("Jackpot", onJackpot)
	for _, message in { "RunStart", "RunEnd", "RunClosed", "Flight" } do
		Bus.on(message, reset)
	end
	RunService.RenderStepped:Connect(function(dt)
		stepMeter()
		stepEdges(dt)
		stepPointer()
	end)
end

return FrenzyHud
