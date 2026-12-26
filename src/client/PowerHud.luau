--!strict
-- What the HUD says about power-ups: the running ones with the time that is left, under the health on the left, and small arrows:
-- to a team mate who is down and out of sight, else to a health pack while my health is low and to the nearest power-up.
-- It only reads client/Game/Powerups. Hidden together with the HUD.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Hud = require(script.Parent.Hud)
local Icons = require(script.Parent.Icons)
local Input = require(script.Parent.Input)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local Movement = require(script.Parent.Game.Movement)
local Powerups = require(script.Parent.Game.Powerups)

local PowerHud = {}

local P = GameConfig.Powerups
local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local player = Players.LocalPlayer
local root: Frame
local size = Vector2.zero -- of the screen in design pixels
local left, rows = 0, 0 -- where the left column of the HUD begins, and how many team mates it shows
local slowAt = 0

---------------------------------------------------------------------------
-- what is running
---------------------------------------------------------------------------

type Chip = { kind: string, frame: Frame, bar: UI.Bar, place: number }
local CHIP = Vector2.new(88, 34)
local CHIP_ICON = 44 -- the pictures have empty edges
local CHIP_STEP = 94
local TEAM_ROW = 33 -- the same as in client/Hud
local chips: { Chip } = {}

local function buildChips()
	local kinds = {}
	for kind, info in P.Kinds do
		if info.seconds > 0 then
			table.insert(kinds, kind)
		end
	end
	table.sort(kinds)
	for _, kind in kinds do
		local frame = UI.new("Frame", { Name = kind, Size = UDim2.fromOffset(CHIP.X, CHIP.Y), BackgroundTransparency = 1, Visible = false, Parent = root })
		local bar = UI.bar({
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.fromScale(1, 0.5),
			Size = UDim2.fromOffset(CHIP.X - 18, 20),
			Color = Powerups.colors[kind],
			BackgroundColor3 = C.Ink,
			Parent = frame,
		})
		UI.icon(P.Kinds[kind].icon, CHIP_ICON, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, -6, 0.5, 0), Parent = frame })
		table.insert(chips, { kind = kind, frame = frame, bar = bar, place = -1 })
	end
end

local function stepChips(clock: number)
	local n = 0
	for _, chip in chips do
		local effect = Powerups.active[chip.kind]
		if chip.frame.Visible ~= (effect ~= nil) then
			chip.frame.Visible = effect ~= nil
			if effect then
				UI.pop(chip.frame, 1.2)
			end
		end
		if effect then
			local place = n * 1000 + rows * 10000 + Hud.teamTop() * 100000 + math.round(left) -- moves only when something around it changed
			if chip.place ~= place then
				chip.place = place
				chip.frame.Position = UDim2.fromOffset(14 + left + n * CHIP_STEP, Hud.teamTop() + rows * TEAM_ROW)
			end
			chip.bar.set((effect.ends - clock) / effect.seconds)
			n += 1
		end
	end
end

---------------------------------------------------------------------------
-- where to run
---------------------------------------------------------------------------

type Pointer = { frame: Frame, tip: Frame, icon: ImageLabel, rim: UIStroke, kind: string, x: number, y: number }
local SIDE, TOP, LOW = 40, 156, 104 -- from the edges: under the timer and the boss, over the toasts
local top = TOP -- upright the HUD reaches further down
local HALF = 28 -- half of a pointer with its tip
local BUTTONS = Vector2.new(370, 290) -- the corner of the round buttons
local BUTTONS_TOUCH = Vector2.new(460, 330)
local THUMB = Vector2.new(380, 330) -- where the thumb steers
local COLUMN = 280 -- width of health and team
local MATE_SIDE = 72 -- the big one with its word
local COMBO = 252 -- the combo box and its meter
local health: Pointer
local power: Pointer
local mate: Pointer

local function buildPointer(name: string): Pointer
	local round = UI.new("UICorner", { CornerRadius = UDim.new(1, 0) })
	local frame = UI.new("Frame", {
		Name = name,
		AnchorPoint = CENTER,
		Size = UDim2.fromOffset(40, 40),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = root,
	})
	local tip = UI.new("Frame", { AnchorPoint = CENTER, Size = UDim2.fromOffset(18, 18), BorderSizePixel = 0, Parent = frame }, { UI.stroke(3) })
	local rim = UI.stroke(4)
	UI.new("Frame", {
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = C.Ink,
		BorderSizePixel = 0,
		ZIndex = 2,
		Parent = frame,
	}, { round, rim })
	local icon = UI.icon("heart", 28, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), Parent = frame })
	return { frame = frame, tip = tip, icon = icon, rim = rim, kind = "", x = 0, y = 0 }
end

-- how far the point on the screen is from its middle, nil = in sight
local function outOfSight(camera: Camera, at: Vector3): (number?, number?)
	local point, view = camera:WorldToViewportPoint(at), camera.ViewportSize
	if point.Z > 0 and point.X > 0 and point.X < view.X and point.Y > 0 and point.Y < view.Y then
		return nil, nil
	end
	local turn = if point.Z < 0 then -1 else 1
	return (point.X - view.X / 2) * turn, (point.Y - view.Y / 2) * turn
end

-- on the edge of the screen in this direction, but never over a part of the HUD
local function edgeSpot(dx: number, dy: number): (number, number)
	local midX, midY = size.X / 2, size.Y / 2
	local touch = Input.mode() == "Touch"
	local down = if dy < 0 then midY - top else midY - LOW
	local k = math.min((midX - SIDE) / math.max(math.abs(dx), 0.001), down / math.max(math.abs(dy), 0.001))
	local x, y = midX + dx * k, midY + dy * k
	local corner = if touch then BUTTONS_TOUCH else BUTTONS
	if x > size.X - corner.X then
		y = math.min(y, size.Y - corner.Y)
	elseif touch and x < THUMB.X then
		y = math.min(y, size.Y - THUMB.Y)
	end
	if x < left + COLUMN + HALF then
		y = math.max(y, Hud.teamTop() + rows * TEAM_ROW + CHIP.Y + HALF)
	elseif x > size.X - COMBO and y > midY - 150 - Hud.comboLift() and y < midY + 78 - Hud.comboLift() then
		x = size.X - COMBO
	end
	return x, y
end

local function aim(p: Pointer, kind: string, picture: string, color: Color3, dx: number, dy: number, beside: Pointer?)
	p.x, p.y = edgeSpot(dx, dy)
	if beside and math.abs(beside.x - p.x) < HALF * 2 and math.abs(beside.y - p.y) < HALF * 2 then
		p.x, p.y = beside.x + (if dx > 0 then -HALF * 2 else HALF * 2), beside.y -- next to it, towards the middle
	end
	if p.kind ~= kind then
		p.kind = kind
		p.icon.Image = Icons.id(picture)
		p.rim.Color, p.tip.BackgroundColor3 = color, color
	end
	local angle = math.atan2(dy, dx)
	p.frame.Position = UDim2.fromOffset(p.x, p.y)
	p.tip.Position = UDim2.new(0.5, math.cos(angle) * 21, 0.5, math.sin(angle) * 21)
	p.tip.Rotation = math.deg(angle) + 45
	p.frame.Visible = true
end

local function nearestFallen(): Vector3?
	local id, best, near = player:GetAttribute("RunId"), nil, math.huge
	for _, other in Players:GetPlayers() do
		local character = if other ~= player and other:GetAttribute("Down") == true and other:GetAttribute("RunId") == id then other.Character else nil
		local spot = character and character.PrimaryPart
		local away = if spot then (spot.Position - Movement.position).Magnitude else math.huge
		if spot and away < near then
			best, near = spot.Position, away
		end
	end
	return best
end

local function stepPointers(run: State.Run)
	local camera = workspace.CurrentCamera
	health.frame.Visible, power.frame.Visible, mate.frame.Visible = false, false, false
	if not camera or Hud.bannerUp() or run.gate then -- at a gate, CONTINUE and HUB have the screen's edge
		return
	end
	local friend = nearestFallen()
	if friend then
		local dx, dy = outOfSight(camera, friend)
		if dx and dy then
			aim(mate, "Mate", "heart", C.Orange, dx, dy)
			local angle = math.atan2(dy, dx)
			mate.tip.Position = UDim2.new(0.5, math.cos(angle) * 24, 0.5, math.sin(angle) * 24)
			local x = if mate.x == size.X - COMBO then mate.x - HALF * 2 else mate.x -- clear of the combo box
			mate.frame.Position = UDim2.fromOffset(math.clamp(x, MATE_SIDE, size.X - MATE_SIDE), mate.y)
			return -- one thing at a time: they come first
		end
	end
	local kind: string?, toX, toY, near = nil, 0, 0, math.huge
	for _, item in Powerups.items do
		if item.kind == "Health" and run.hp >= run.maxHp * P.PointBelow then
			continue
		end
		local dx, dy = outOfSight(camera, item.at)
		if not dx or not dy then
			continue
		elseif item.kind == "Health" then
			aim(health, "Health", P.Kinds.Health.icon, Powerups.colors.Health, dx, dy)
		else
			local away = (item.at - Movement.position).Magnitude
			if away < near then
				kind, toX, toY, near = item.kind, dx, dy, away
			end
		end
	end
	if kind then
		aim(power, kind, P.Kinds[kind].icon, Powerups.colors[kind], toX, toY, if health.frame.Visible then health else nil)
	end
end

---------------------------------------------------------------------------
-- together
---------------------------------------------------------------------------

local function lookAround()
	local high
	left, high = UI.topRow(root)
	top = TOP + high * 0.8
	size = root.AbsoluteSize / UI.scaleOf(root)
	local id, mates = player:GetAttribute("RunId"), 0
	for _, other in Players:GetPlayers() do
		if other ~= player and id ~= nil and other:GetAttribute("RunId") == id then
			mates += 1
		end
	end
	rows = math.min(mates, GameConfig.MaxParty - 1)
end

local function step()
	local run = State.run
	-- `paused` is also true behind the results
	local on = run ~= nil and not run.paused and not run.down and not Hud.hushed()
	if root.Visible ~= on then
		root.Visible = on
	end
	if not run or not on then
		return
	end
	if os.clock() > slowAt then
		slowAt = os.clock() + 0.2
		lookAround()
	end
	stepChips(run.time)
	stepPointers(run)
end

function PowerHud.init()
	root = UI.new("Frame", { Name = "Root", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Visible = false, Parent = UI.root("PowerHud", 9) })
	buildChips()
	health, power, mate = buildPointer("HealthArrow"), buildPointer("PowerArrow"), buildPointer("MateArrow")
	-- a friend who needs help is the biggest thing to run to, and says so: a heart alone looks like a health pack
	UI.new("UIScale", { Scale = 1.7, Parent = mate.frame })
	mate.tip.Size = UDim2.fromOffset(28, 28)
	UI.label({
		Name = "Word",
		Text = "HELP!",
		TextSize = 20,
		Role = "title",
		Stroke = 3,
		ZIndex = 4,
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 1),
		Size = UDim2.fromOffset(74, 24),
		Parent = mate.frame,
	})
	RunService.RenderStepped:Connect(step)
end

return PowerHud
