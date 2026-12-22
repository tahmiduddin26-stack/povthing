--!strict
-- What you see while playing: bars, timer, boss bar, combo, the two round buttons, banners, damage numbers, the red edge and the DOWN card.
-- It only reads State.run and the Hp/MaxHp/Down/Reviving attributes of players with my RunId, and fires SMART's friends:
-- LeavePressed and RevivePressed. Hidden whenever State.run is nil or the results are up.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Bus = require(script.Parent.Bus)
local Heat = require(script.Parent.Heat)
local Icons = require(script.Parent.Icons)
local Input = require(script.Parent.Input)
local ScreenFx = require(script.Parent.ScreenFx)
local State = require(script.Parent.State)
local Timeline = require(script.Parent.Timeline)
local UI = require(script.Parent.UI)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Hud = {}
local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local player = Players.LocalPlayer
local root: Frame

local COMBO_TIME = 2.5
local LOW_HP = 0.3

-- writes a label only when the value behind it changed, so no text is built every frame
local written: { [TextLabel]: any } = {}
local function write(label: TextLabel, value: any, make: (any) -> string)
	if written[label] ~= value then
		written[label] = value
		label.Text = make(value)
	end
end

local function upperName(p: Player): string
	return string.upper(p.DisplayName)
end

local function teammates(): { Player }
	local id = player:GetAttribute("RunId")
	local list = {}
	if id ~= nil then
		for _, other in Players:GetPlayers() do
			if other ~= player and other:GetAttribute("RunId") == id then
				table.insert(list, other)
			end
		end
	end
	return list
end

-- TOP EDGE: EXPERIENCE, TIMER, BOSS ---------------------------------------------------------------------------------

local xpBar: UI.Bar
local levelBadge: Frame
local levelLabel: TextLabel
local shownXp, shownLevel = 0, 0

local function buildXp()
	xpBar = UI.bar({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 8), Size = UDim2.new(1, -32, 0, 14), Value = 0, Parent = root })
	levelBadge, levelLabel =
		UI.pill({ Position = UDim2.fromOffset(12, 2), Size = UDim2.fromOffset(84, 34), Color = C.Line, TextSize = 24, ZIndex = 2, Parent = root })
end

local function stepXp(run: State.Run, dt: number)
	if run.playerLevel ~= shownLevel then
		shownXp = 0
		shownLevel = run.playerLevel
		levelLabel.Text = `LV {shownLevel}`
		UI.pop(levelBadge, 1.3)
	end
	local want = if run.xpNeed > 0 then run.xp / run.xpNeed else 0
	shownXp += (want - shownXp) * math.min(dt * 12, 1)
	xpBar.set(shownXp)
end

local timer: Frame
local timerLabel: TextLabel
local surge: Frame
local surgeLabel: TextLabel
local surgeBox: Frame
local bossBar: UI.Bar
local shownBoss: string? = nil

local function buildTimer()
	timer, timerLabel =
		UI.pill({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 30), Size = UDim2.fromOffset(150, 44), TextSize = 34, Parent = root })
	surge, surgeLabel =
		UI.pill({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 80), Size = UDim2.fromOffset(170, 28), TextSize = 20, Parent = root })
	surgeBox = surge:FindFirstChild("Box") :: Frame
	bossBar = UI.bar({
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 32),
		Size = UDim2.fromOffset(480, 38),
		Color = C.Orange,
		TextSize = 28,
		Visible = false,
		Parent = root,
	})
end

local function countdown(seconds: number): string
	return if seconds > 0 then UI.time(seconds) else "FINAL FIGHT!"
end
local SURGE_WARNING = -1000
-- positive: seconds until the next surge. Negative: seconds of this surge, minus one.
local function surgeText(key: number): string
	if key == SURGE_WARNING then
		return "GET UP HIGH!"
	end
	return if key < 0 then `STAY UP! {-key - 1}` else `SURGE IN {UI.time(key)}`
end

local function stepTimer(run: State.Run)
	local boss = run.boss
	timer.Visible = boss == nil
	bossBar.frame.Visible = boss ~= nil
	if boss then
		bossBar.set(boss.hp)
		if boss.title ~= shownBoss then
			shownBoss = boss.title
			bossBar.label.Text = boss.title
			bossBar.color(if boss.elite then C.Yellow else C.Orange)
			UI.popIn(bossBar.frame, 0.7)
		end
	else
		shownBoss = nil
		write(timerLabel, math.max(math.ceil(run.length - run.time), 0), countdown)
	end
	local on = run.surge ~= nil
	surgeBox.BackgroundColor3 = if on then C.Orange else C.Raised
	if on then
		surge.Visible = true
		local left = math.max(math.ceil(run.surgeEnds - os.clock()), 0)
		write(surgeLabel, if run.surge == "warning" then SURGE_WARNING else -left - 1, surgeText)
	else
		local left = math.ceil(run.nextSurge)
		surge.Visible = left > 0 and left < 600
		write(surgeLabel, left, surgeText)
	end
end

-- TOP LEFT: HEALTH, CARDS, TEAM -------------------------------------------------------------------------------------

type TeamRow = { bar: UI.Bar, text: string }
type Chip = { frame: Frame, label: TextLabel, level: number }

local hpBar: UI.Bar
local heart: ImageLabel
local shownHp = -1
local cardRow: Frame
local chips: { [string]: Chip } = {}
local chipCount = 0
local teamRows: { TeamRow } = {}

local function buildHealth()
	hpBar = UI.bar({ Position = UDim2.fromOffset(34, 48), Size = UDim2.fromOffset(240, 32), Color = C.Pink, TextSize = 24, Parent = root })
	heart = UI.icon("heart", 50, { AnchorPoint = CENTER, Position = UDim2.fromOffset(32, 64), ZIndex = 4, Parent = root })
	cardRow = UI.new("Frame", {
		Name = "Cards",
		Position = UDim2.fromOffset(14, 94),
		Size = UDim2.fromOffset(440, 40),
		BackgroundTransparency = 1,
		Parent = root,
	}, {
		UI.new("UIListLayout", { FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, 7), SortOrder = Enum.SortOrder.LayoutOrder }),
	})
	for i = 1, GameConfig.MaxParty - 1 do
		local bar =
			UI.bar({ Position = UDim2.fromOffset(14, 144 + (i - 1) * 33), Size = UDim2.fromOffset(190, 25), Color = C.Pink, Visible = false, Parent = root })
		table.insert(teamRows, { bar = bar, text = "" })
	end
end

local function stepHealth(run: State.Run)
	local hp = math.ceil(run.hp)
	local key = hp * 10000 + math.ceil(run.maxHp)
	if key ~= shownHp then
		if key < shownHp then
			UI.pop(heart, 1.25)
		end
		shownHp = key
		hpBar.label.Text = `{hp} / {math.ceil(run.maxHp)}`
	end
	hpBar.set(if run.maxHp > 0 then run.hp / run.maxHp else 0, 0.12)
end

local function newChip(id: string): Chip?
	local ability, passive = Weapons.abilityById[id], Weapons.passiveById[id]
	local info: any = ability or passive or Weapons.legendaryById[id]
	if not info then
		return nil
	end
	chipCount += 1
	local frame = UI.new("Frame", {
		Name = id,
		Size = UDim2.fromOffset(37, 37),
		BackgroundColor3 = UI.shade(info.color, 0.55),
		LayoutOrder = chipCount,
		Parent = cardRow,
	}, { UI.cut(11), UI.stroke(3) })
	if ability then
		UI.viewport({ Model = ability.model, Size = UDim2.fromScale(1, 1), Spin = false, Parent = frame })
	else
		UI.icon(info.icon, 32, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), Parent = frame })
	end
	local label = UI.label({
		TextSize = 18,
		Role = "title",
		Fit = false,
		AnchorPoint = CENTER,
		Position = UDim2.new(1, -5, 1, -4),
		Size = UDim2.fromOffset(18, 18),
		ZIndex = 5,
		Parent = frame,
	})
	return { frame = frame, label = label, level = 0 }
end

local function stepCards(run: State.Run)
	for id, level in run.cards do
		local evolved = string.sub(id, -1) == "!" -- "OrbitSaw!" is the evolved OrbitSaw
		local base = if evolved then string.sub(id, 1, -2) else id
		local rank = if evolved then 100 else level
		local chip = chips[base] or newChip(base)
		if chip then
			chips[base] = chip
			if rank > chip.level then
				chip.level = rank
				chip.label.Text = if evolved then "!" else tostring(level)
				chip.label.TextColor3 = if rank >= GameConfig.Run.MaxCardLevel then C.Yellow else C.White
				if evolved then
					chip.frame.BackgroundColor3 = C.Yellow
				end
			end
		end
	end
end

local function stepTeam()
	local list = teammates()
	for i, row in teamRows do
		local mate = list[i]
		row.bar.frame.Visible = mate ~= nil
		if mate then
			local down = mate:GetAttribute("Down") == true
			local text = if down then `HELP {upperName(mate)}!` else upperName(mate)
			if row.text ~= text then
				row.text = text
				row.bar.label.Text = if #text > 18 then string.sub(text, 1, 17) .. "." else text
				row.bar.color(if down then C.Orange else C.Pink)
			end
			local hp, most = mate:GetAttribute("Hp") or 0, mate:GetAttribute("MaxHp") or 100
			row.bar.set(if down then 1 else (hp :: number) / math.max(most :: number, 1), 0.15)
		end
	end
end

-- TOP RIGHT: KILLS, COINS, LEAVE ------------------------------------------------------------------------------------

local coinPill: Frame
local coinLabel: TextLabel
local killLabel: TextLabel
local leaveButton: TextButton
local leaveHint: Frame
local leaveArmed = 0

local function disarmLeave()
	leaveArmed = 0
	leaveHint.Visible = false
	UI.setVariant(leaveButton, "navy")
end

local function pressLeave()
	if os.clock() < leaveArmed then
		disarmLeave()
		Bus.fire("LeavePressed")
		return
	end
	leaveArmed = os.clock() + 3
	UI.setVariant(leaveButton, "orange")
	UI.popIn(leaveHint, 0.7)
end

local function buildScore()
	local corner = Vector2.new(1, 0)
	coinPill, coinLabel =
		UI.pill({ Icon = "coin", Text = "0", AnchorPoint = corner, Position = UDim2.new(1, -88, 0, 32), Size = UDim2.fromOffset(136, 34), Parent = root })
	_, killLabel =
		UI.pill({ Text = "0 KILLS", AnchorPoint = corner, Position = UDim2.new(1, -88, 0, 74), Size = UDim2.fromOffset(136, 34), TextSize = 23, Parent = root })
	leaveButton = UI.iconButton({
		Name = "Leave",
		AnchorPoint = corner,
		Position = UDim2.new(1, -14, 0, 32),
		Size = UDim2.fromOffset(60, 60),
		OnClick = pressLeave,
		Parent = root,
	})
	UI.cross(leaveButton:FindFirstChild("Box") :: Frame, 24)
	leaveHint = UI.panel({
		AnchorPoint = corner,
		Position = UDim2.new(1, -14, 0, 118),
		Size = UDim2.fromOffset(250, 42),
		Color = C.Orange,
		Cut = 12,
		Shadow = 5,
		Visible = false,
		ZIndex = 6,
		Parent = root,
	})
	UI.label({ Text = "TAP AGAIN TO LEAVE", TextSize = 26, Role = "title", Parent = leaveHint })
end

local function killText(kills: number): string
	return if kills == 1 then "1 KILL" else `{UI.number(kills)} KILLS`
end

local function stepScore(run: State.Run)
	if written[coinLabel] ~= run.coins then
		UI.pop(coinPill, 1.1)
	end
	write(coinLabel, run.coins, UI.number)
	write(killLabel, run.kills, killText)
	if leaveArmed > 0 and os.clock() > leaveArmed then
		disarmLeave()
	end
end

-- RIGHT SIDE: COMBO -------------------------------------------------------------------------------------------------

local TIERS = {
	{ at = 100, color = C.Pink, text = 72, size = Vector2.new(196, 122) },
	{ at = 50, color = C.Orange, text = 64, size = Vector2.new(180, 114) },
	{ at = 25, color = C.Yellow, text = 56, size = Vector2.new(164, 106) },
	{ at = 10, color = C.Teal, text = 50, size = Vector2.new(148, 98) },
	{ at = 5, color = C.Line, text = 44, size = Vector2.new(134, 92) },
}
local CHEERS =
	{ [10] = "10 COMBO!", [25] = "25 MONSTER MASH!", [50] = "50 GOO STORM!", [100] = "100 MEGA MASH!", [150] = "150 TOO MANY!", [200] = "200 MONSTER PANIC!" }

local combo: Frame
local comboBox: Frame
local comboNumber: TextLabel
local comboFill: Frame
local comboTier: any = nil
local shownCombo = 0
local comboAt = 0
local comboPopAt = 0
local cheer: Frame
local cheerLabel: TextLabel
local cheerTurn = 0
local CHEER_TIME = 1.3
local CHEER_BIG = 50 -- from this combo on it splashes

local function buildCombo()
	combo = UI.new("Frame", {
		Name = "Combo",
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -22, 0.5, -62),
		Size = UDim2.fromOffset(134, 92),
		BackgroundTransparency = 1,
		Rotation = 4,
		Visible = false,
		Parent = root,
	})
	comboBox = UI.panel({
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		Texture = true,
		Shadow = 6,
		Parent = combo,
	})
	comboNumber = UI.label({
		TextSize = 44,
		Role = "title",
		Stroke = 5,
		Fit = false,
		Position = UDim2.fromScale(0, 0.04),
		Size = UDim2.fromScale(1, 0.58),
		Parent = combo,
	})
	UI.label({ Text = "COMBO", TextSize = 22, Role = "title", Fit = false, Position = UDim2.new(0, 0, 1, -40), Size = UDim2.new(1, 0, 0, 22), Parent = combo })
	comboFill = UI.new("Frame", {
		Name = "Left",
		Position = UDim2.new(0, 12, 1, -14),
		Size = UDim2.new(1, -24, 0, 6),
		BackgroundColor3 = C.White,
		BorderSizePixel = 0,
		ZIndex = 3,
		Parent = combo,
	})
	cheer, cheerLabel = UI.ribbon({
		AnchorPoint = Vector2.new(1, 0.5),
		Position = UDim2.new(1, -44, 0.5, -148),
		Size = UDim2.fromOffset(300, 46),
		TextSize = 34,
		Tilt = 3,
		Visible = false,
		ZIndex = 5,
		Parent = root,
	})
end

local function setCombo(count: number)
	if count > shownCombo and count >= 5 then
		for _, tier in TIERS do
			if count >= tier.at then
				if comboTier ~= tier then
					comboTier = tier
					combo.Size = UDim2.fromOffset(tier.size.X, tier.size.Y)
					comboBox.BackgroundColor3 = tier.color
					comboNumber.TextSize = tier.text
					UI.pop(combo, 1.35)
				elseif os.clock() - comboPopAt > 0.1 then
					comboPopAt = os.clock()
					UI.pop(combo, 1.1)
				end
				break
			end
		end
		comboNumber.Text = tostring(count)
		combo.Visible = true
	elseif count < 5 then
		combo.Visible = false
		comboTier = nil
	end
	shownCombo = count
end

local function stepCombo(run: State.Run)
	if run.combo ~= shownCombo then
		comboAt = os.clock()
		setCombo(run.combo)
	end
	if combo.Visible and not run.paused then
		local left = math.clamp(1 - (os.clock() - comboAt) / COMBO_TIME, 0, 1)
		comboFill.Size = UDim2.new(left, -24 * left, 0, 6)
	end
end

local function showCheer(count: number)
	cheerTurn += 1
	local turn = cheerTurn
	local color = C.Teal
	for _, tier in TIERS do
		if count >= tier.at then
			color = tier.color
			break
		end
	end
	(cheer:FindFirstChild("Box") :: Frame).BackgroundColor3 = color
	for _, tail in cheer:GetChildren() do
		if tail.Name == "Tail" then
			(tail :: Frame).BackgroundColor3 = UI.shade(color, 0.6)
		end
	end
	cheerLabel.Text = CHEERS[count] or `{count} COMBO!`
	UI.unroll(cheer, 0.2)
	UI.pop(combo, 1.5)
	if root.Visible then
		local big = count >= CHEER_BIG
		Timeline.play({
			{
				at = 0,
				run = function(handle)
					local layer = ScreenFx.layer(handle, root, 4)
					local at = ScreenFx.at(layer, combo)
					ScreenFx.ring(handle, layer, at, color, if big then 340 else 220, 0.4, if big then 16 else 9)
					ScreenFx.burst(handle, layer, at, { count = if big then 20 else 9, color = color, speed = if big then 800 else 500, stars = big })
				end,
			},
		}, { length = 0.9 })
	end
	task.delay(CHEER_TIME, function()
		if turn == cheerTurn then
			UI.rollUp(cheer)
		end
	end)
end

-- BOTTOM RIGHT: SMART AND ULT ---------------------------------------------------------------------------------------

local FILL_STEPS = 32
local FILLS: { ColorSequence } = {} -- the disc from empty to full, made once and swapped while it charges
do
	local dark, bright = Color3.new(0.32, 0.32, 0.42), Color3.new(1, 1, 1)
	for i = 0, FILL_STEPS do
		local edge = 1 - i / FILL_STEPS
		if i == 0 then
			table.insert(FILLS, ColorSequence.new(dark))
		elseif i == FILL_STEPS then
			table.insert(FILLS, ColorSequence.new(bright))
		else
			table.insert(
				FILLS,
				ColorSequence.new({
					ColorSequenceKeypoint.new(0, dark),
					ColorSequenceKeypoint.new(edge, dark),
					ColorSequenceKeypoint.new(math.min(edge + 0.001, 0.999), bright),
					ColorSequenceKeypoint.new(1, bright),
				})
			)
		end
	end
end

type Round = { button: TextButton, disc: Frame, gradient: UIGradient, label: TextLabel, step: number }
local smart: Round
local ult: Round
local hook: Round
local gadget: Round
local ultGlow: ImageLabel
local ultReady = false
local wasAirborne: boolean? = nil

-- `face` = how big it looks, when the thumb may land a little beside it
local function roundButton(name: string, action: string, size: number, color: Color3, face: number?): Round
	local seen = face or size
	local full = UI.new("UICorner", { CornerRadius = UDim.new(1, 0) })
	local button = UI.new("TextButton", {
		Name = name,
		Size = UDim2.fromOffset(size, size),
		BackgroundTransparency = 1,
		AutoButtonColor = false,
		Selectable = false,
		Text = "",
		ZIndex = 4,
		Parent = root,
	}, { full })
	local gradient = UI.new("UIGradient", { Rotation = 90, Color = FILLS[#FILLS] })
	local scale = UI.new("UIScale", { Name = "Pop" })
	local disc = UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = if face then UDim2.fromOffset(face, face) else UDim2.fromScale(1, 1),
		BackgroundColor3 = color,
		ZIndex = 2,
		Parent = button,
	}, { full:Clone(), UI.stroke(5), UI.shadow(6, 5), gradient, scale })
	local label = UI.label({ TextSize = math.round(seen * 0.32), Role = "title", Stroke = 4, Fit = false, ZIndex = 4, Parent = button })
	button.MouseButton1Down:Connect(function()
		UI.tween(scale, 0.06, { Scale = 0.88 })
	end)
	local function release()
		UI.tween(scale, 0.25, { Scale = 1 }, Enum.EasingStyle.Back)
	end
	button.MouseButton1Up:Connect(release)
	button.MouseLeave:Connect(release)
	Input.bindButton(action, button)
	Input.chip(button, action, { Position = UDim2.new(0.5, 0, 1, 2) })
	return { button = button, disc = disc, gradient = gradient, label = label, step = -1 }
end

local function setCharge(round: Round, value: number)
	local step = math.clamp(math.floor(value * FILL_STEPS + 0.001), 0, FILL_STEPS)
	if step ~= round.step then
		if step == FILL_STEPS and round.step >= 0 then
			UI.pop(round.button, 1.14)
		end
		round.step = step
		round.gradient.Color = FILLS[step + 1]
	end
end

local SKILL_SIZE, SKILL_FACE = 122, 92 -- the thumb gets 72 px on a small phone, the disc stays smaller than DASH
local HOOK_COLOR = Color3.fromHex("5FCB3A")

local function buildButtons()
	smart = roundButton("Smart", "Smart", 124, C.Teal)
	ult = roundButton("Ult", "Ult", 104, C.Line)
	hook = roundButton("Hook", "Hook", SKILL_SIZE, HOOK_COLOR, SKILL_FACE)
	gadget = roundButton("Gadget", "Gadget", SKILL_SIZE, C.Pink, SKILL_FACE)
	ult.label.Text = "ULT"
	ultGlow = UI.rays(ult.button, C.Yellow, 220, { ZIndex = 1, ImageTransparency = 0.1, Visible = false })
end

-- the word when it is ready, the seconds while it is not
local function stepSkill(round: Round, skill: State.Skill?, down: boolean)
	round.button.Visible = skill ~= nil and not down
	if skill then
		setCharge(round, 1 - skill.left / skill.total)
		local text = if skill.left > 0 then tostring(math.ceil(skill.left)) else skill.title
		if round.label.Text ~= text then
			round.label.Text = text
		end
	end
end

local function stepButtons(run: State.Run)
	stepSkill(hook, run.skills.hook, run.down)
	stepSkill(gadget, run.skills.gadget, run.down)
	if run.airborne ~= wasAirborne then
		wasAirborne = run.airborne
		smart.label.Text = if run.airborne then "SLAM" else "DASH"
		smart.disc.BackgroundColor3 = if run.airborne then C.Orange else C.Teal
	end
	setCharge(smart, run.dash)
	setCharge(ult, run.ult)
	local ready = run.ult >= 1
	if ready ~= ultReady then
		ultReady = ready
		ultGlow.Visible = ready
		ult.disc.BackgroundColor3 = if ready then C.Yellow else C.Line
	end
	smart.button.Visible = not run.down
	ult.button.Visible = not run.down
end

local function jumpButton(): GuiObject?
	local gui = player:WaitForChild("PlayerGui"):FindFirstChild("TouchGui")
	local jump = gui and gui:FindFirstChild("JumpButton", true)
	if jump and jump:IsA("GuiObject") and jump.AbsoluteSize.X > 0 then
		return jump
	end
	return nil
end

local function put(round: Round, x: number, y: number)
	local at = UDim2.new(1, x, 1, y)
	if round.button.Position ~= at then
		round.button.AnchorPoint, round.button.Position = CENTER, at
	end
end

-- SMART sits left of Roblox's jump button and ULT above it, measured from the real thing. HOOK and GADGET go round SMART, left and above
local function placeButtons()
	local jump = if Input.mode() == "Touch" then jumpButton() else nil
	local size = if jump then SKILL_SIZE else SKILL_FACE
	if hook.button.Size.X.Offset ~= size then
		hook.button.Size, gadget.button.Size = UDim2.fromOffset(size, size), UDim2.fromOffset(size, size)
	end
	if not jump then
		put(smart, -92, -100)
		put(ult, -218, -90)
		put(hook, -196, -212)
		put(gadget, -82, -236)
	else
		local s = UI.scale()
		local far = root.AbsolutePosition + root.AbsoluteSize
		local low = (far - jump.AbsolutePosition - jump.AbsoluteSize) / s -- from the screen corner to the button's, in design pixels
		local wide = jump.AbsoluteSize / s
		local smartRadius, ultRadius = smart.button.Size.X.Offset / 2, ult.button.Size.X.Offset / 2
		local smartX, smartY = -(low.X + wide.X + 18 + smartRadius), -math.max(low.Y + wide.Y / 2, smartRadius + 12)
		local ultX = -math.max(low.X + wide.X / 2, ultRadius + 12)
		local step = smartRadius + 10 + size / 2
		put(smart, smartX, smartY)
		put(ult, ultX, -(low.Y + wide.Y + 20 + ultRadius))
		put(hook, smartX - step, smartY)
		put(gadget, math.min(smartX, ultX - ultRadius - 8 - size / 2), smartY - step)
	end
end

-- BANNERS -----------------------------------------------------------------------------------------------------------

type Banner = { title: string, sub: string, color: Color3, hazard: boolean, big: boolean, time: number, at: number }
local banner: Frame
local bannerFace: Frame
local bannerTitle: TextLabel
local bannerSub: TextLabel
local bannerSubBox: Frame
local hazards: { Frame } = {}
local queue: { Banner } = {}
local showing = false
local bannerWord = 0
local BANNER_SIZE = Vector2.new(500, 76) -- wider than the screen by this much, and its height
local BANNER_Y = 152 -- from the top: under the timer, over the hero's head
local BANNER_IN, BANNER_OUT = 0.14, 0.12
local BANNER_LEAST = 0.8 -- a surge warning waits this long for another banner
local SPLASHES = { -0.36, 0.36 } -- where goo flies off the band

-- slanted black and yellow bars: three periods per piece, so the pieces join up
local function hazardStrip(y: number): Frame
	local strip = UI.new("Frame", {
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, y),
		Size = UDim2.fromOffset(2240, 18),
		BackgroundColor3 = C.Ink,
		BorderSizePixel = 0,
		ZIndex = 3,
		Parent = banner,
	}, { UI.stroke(4) })
	local keys = {}
	local span = 178 / (160 / 3) -- periods seen along the slanted gradient of a 160 x 18 piece
	local yellow = true
	table.insert(keys, ColorSequenceKeypoint.new(0, C.Yellow))
	for i = 1, math.floor(span * 2) do
		local t = i / (span * 2)
		if t < 0.998 then
			local before = if yellow then C.Yellow else C.Ink
			yellow = not yellow
			table.insert(keys, ColorSequenceKeypoint.new(t, before))
			table.insert(keys, ColorSequenceKeypoint.new(t + 0.001, if yellow then C.Yellow else C.Ink))
		end
	end
	table.insert(keys, ColorSequenceKeypoint.new(1, if yellow then C.Yellow else C.Ink))
	local colors = ColorSequence.new(keys)
	for i = 0, 13 do
		UI.new("Frame", {
			Position = UDim2.fromOffset(i * 160, 0),
			Size = UDim2.fromOffset(160, 18),
			BackgroundColor3 = C.White,
			BorderSizePixel = 0,
			Parent = strip,
		}, { UI.new("UIGradient", { Rotation = 45, Color = colors }) })
	end
	return strip
end

local function buildBanner()
	banner = UI.new("Frame", {
		Name = "Banner",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0, BANNER_Y),
		Size = UDim2.new(1, BANNER_SIZE.X, 0, BANNER_SIZE.Y),
		BackgroundTransparency = 1,
		Rotation = -2.5,
		Visible = false,
		ZIndex = 20,
		Parent = root,
	})
	bannerFace = UI.new("Frame", {
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BorderSizePixel = 0,
		Parent = banner,
	}, { UI.stroke(5), UI.shadow(9, 5) })
	UI.texture("rbxassetid://101194285864095", 56, 0).Parent = bannerFace
	hazards = { hazardStrip(0), hazardStrip(1) }
	bannerTitle = UI.label({ TextSize = 60, Role = "title", Stroke = 6, Fit = false, ZIndex = 4, Parent = banner })
	bannerSubBox = UI.panel({
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 1, 18),
		Size = UDim2.fromOffset(300, 42),
		Cut = 14,
		ZIndex = 5,
		Shadow = 5,
		Parent = banner,
	})
	bannerSub = UI.label({ TextSize = 28, Role = "title", Fit = false, Color = C.Yellow, Parent = bannerSubBox })
end

local function runTime(): number
	local run = State.run
	return if run then run.time else 0
end

-- the band opens from a thin line to its height, or closes to it. The words are there or not, they never grow
local function openBand(open: boolean)
	local time = if open then BANNER_IN else BANNER_OUT
	local style, dir = Enum.EasingStyle.Back, Enum.EasingDirection.Out
	if not open then
		style, dir = Enum.EasingStyle.Quad, Enum.EasingDirection.In
	end
	UI.tween(bannerFace, time, { Size = if open then UDim2.fromScale(1, 1) else UDim2.fromScale(0, 0.05) }, style, dir)
	for i, strip in hazards do
		UI.tween(strip, time, { Position = UDim2.fromScale(0.5, if open then i - 1 else 0.5) }, style, dir)
	end
end

local function splash(b: Banner)
	Timeline.play({
		{
			at = 0,
			run = function(handle)
				local layer = ScreenFx.layer(handle, root, 19)
				for _, x in SPLASHES do
					local at = UDim2.fromOffset((0.5 + x) * layer.AbsoluteSize.X / UI.scaleOf(layer), BANNER_Y)
					ScreenFx.burst(handle, layer, at, { count = 12, color = b.color, speed = 900, size = 34, life = 0.6 })
				end
				if b.hazard or b.big then
					ScreenFx.drips(handle, banner, root.AbsoluteSize.X / UI.scaleOf(root) * 0.9, UDim.new(1, -6), b.color, 9)
				end
			end,
		},
	}, { length = 1.1 })
end

local function playBanner(b: Banner)
	bannerWord += 1
	local mine = bannerWord
	bannerFace.BackgroundColor3 = b.color
	for _, strip in hazards do
		strip.Visible = b.hazard
		strip.Position = UDim2.fromScale(0.5, 0.5)
	end
	bannerTitle.Text = b.title
	bannerSub.Text = b.sub
	bannerSubBox.Size = UDim2.fromOffset(UI.textWidth(b.sub, 28, "title") + 44, 42)
	bannerTitle.Visible, bannerSubBox.Visible = false, false
	bannerFace.Size = UDim2.fromScale(0, 0.05)
	banner.Visible = true
	openBand(true)
	task.wait(BANNER_IN * 0.6)
	bannerTitle.Visible = true
	splash(b)
	task.delay(0.12, function()
		if mine == bannerWord and bannerTitle.Visible and b.sub ~= "" then
			UI.rise(bannerSubBox, -20, 0.14)
			UI.sound("Card")
		end
	end)
	local started = os.clock()
	while os.clock() - started < b.time do
		local nextUp = queue[1]
		local run = State.run
		if not run or run.paused or nextUp and nextUp.hazard and os.clock() - started > BANNER_LEAST then
			break -- a surge warning does not wait for anybody
		end
		task.wait(0.05)
	end
	bannerTitle.Visible, bannerSubBox.Visible = false, false
	openBand(false)
	task.wait(BANNER_OUT)
	banner.Visible = false
end

local function announce(title: string, sub: string, color: Color3, time: number, kind: ("hazard" | "big")?)
	local b = { title = title, sub = sub, color = color, hazard = kind == "hazard", big = kind == "big", time = time, at = runTime() }
	table.insert(queue, if b.hazard then 1 else #queue + 1, b)
	if showing then
		return
	end
	showing = true
	task.spawn(function()
		while #queue > 0 do
			local run = State.run
			if run and run.paused then
				task.wait(0.1)
			else
				local nextUp = table.remove(queue, 1) :: Banner
				if run and run.time - nextUp.at < 4 then -- old news is no news
					playBanner(nextUp)
				end
			end
		end
		showing = false
	end)
end

-- RED EDGE ----------------------------------------------------------------------------------------------------------

local edges: { Frame } = {}
local hurt = 0
local shownEdge = -1

local function buildEdges()
	local gui = UI.root("HudEdges", 5, Enum.ScreenInsets.None)
	local fade = NumberSequence.new(0, 1)
	for _, e in
		{
			{ UDim2.fromScale(0, 0), UDim2.fromScale(0.16, 1), 0 },
			{ UDim2.fromScale(0.84, 0), UDim2.fromScale(0.16, 1), 180 },
			{ UDim2.fromScale(0, 0), UDim2.fromScale(1, 0.2), 90 },
			{ UDim2.fromScale(0, 0.8), UDim2.fromScale(1, 0.2), 270 },
		}
	do
		table.insert(
			edges,
			UI.new("Frame", {
				Position = e[1],
				Size = e[2],
				BackgroundColor3 = Color3.fromHex("FF1F4B"),
				BackgroundTransparency = 1,
				BorderSizePixel = 0,
				Parent = gui,
			}, { UI.new("UIGradient", { Rotation = e[3], Transparency = fade }) })
		)
	end
end

local function setEdge(strength: number)
	if math.abs(strength - shownEdge) > 0.01 or strength == 0 and shownEdge ~= 0 then
		shownEdge = strength
		for _, edge in edges do
			edge.BackgroundTransparency = 1 - strength
			edge.Visible = strength > 0
		end
	end
end

local function stepEdge(run: State.Run, dt: number)
	hurt = math.max(hurt - dt * 2.2, 0)
	local low = 0
	if run.down then
		low = 0.6
	elseif run.hp < run.maxHp * LOW_HP then
		low = 0.4 + 0.2 * math.sin(os.clock() * 7)
	end
	setEdge(math.max(hurt, low))
end

-- DAMAGE NUMBERS ----------------------------------------------------------------------------------------------------

-- star: the burst behind a crit, it opens and closes while the number stays as it is
type Number = { label: TextLabel, star: ImageLabel, at: Vector3, born: number, life: number, amount: number, crit: boolean, drift: number }
local NUMBER_COUNT = 40
local numbers: { Number } = {}
local nextNumber = 1
local liveNumbers = 0
local NUMBER_SIZES = { { 400, 48 }, { 160, 41 }, { 60, 35 }, { 25, 30 }, { 0, 26 } } -- from this damage on, text size
local CRIT_MORE = 11
local CRIT_STAR = 0.22 -- seconds

local function buildNumbers()
	local gui = UI.new("ScreenGui", {
		Name = "HudNumbers",
		DisplayOrder = 6,
		ResetOnSpawn = false,
		ScreenInsets = Enum.ScreenInsets.None, -- so viewport points can be used as they are
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		Parent = player:WaitForChild("PlayerGui"),
	})
	for _ = 1, NUMBER_COUNT do
		local label =
			UI.label({ Role = "title", Stroke = 2.5, Fit = false, Visible = false, AnchorPoint = CENTER, Size = UDim2.fromOffset(20, 20), Parent = gui })
		local star = UI.icon("star", 0, {
			Image = Icons.Sunburst,
			ImageColor3 = C.Orange,
			AnchorPoint = CENTER,
			Visible = false,
			ZIndex = 1,
			Parent = gui,
		})
		table.insert(numbers, { label = label, star = star, at = Vector3.zero, born = 0, life = 0, amount = 0, crit = false, drift = 0 })
	end
end

local function writeNumber(n: Number)
	local text = tostring(math.max(math.round(n.amount), 1))
	n.label.Text = if n.crit then text .. "!" else text
	local size = 26
	for _, step in NUMBER_SIZES do
		if n.amount >= step[1] then
			size = step[2]
			break
		end
	end
	size += Heat.power() + (if n.crit then CRIT_MORE else 0)
	n.label.TextColor3 = if n.crit then C.Yellow else Heat.warm(C.White, 0.6)
	n.label.TextSize = math.round(size * UI.scale())
	n.label.ZIndex = if n.crit then 3 else 2
end

local function onHit(hit: { position: Vector3, amount: number, crit: boolean })
	if not root.Visible then
		return
	end
	local now = os.clock()
	for _, n in numbers do -- a burst on one monster becomes one bigger number
		if n.life > 0 and now - n.born < 0.12 and (n.at - hit.position).Magnitude < 3 then
			n.amount += hit.amount
			n.crit = n.crit or hit.crit
			writeNumber(n)
			return
		end
	end
	local n = numbers[nextNumber]
	nextNumber = nextNumber % NUMBER_COUNT + 1
	if n.life <= 0 then
		liveNumbers += 1
	end
	n.at, n.amount, n.crit, n.born = hit.position, hit.amount, hit.crit, now
	n.life = if hit.crit then 0.75 else 0.5
	n.drift = (if math.random() < 0.5 then -1 else 1) * math.random(8, 34)
	writeNumber(n)
end

local function stepNumbers()
	local camera = workspace.CurrentCamera
	if liveNumbers == 0 or not camera then
		return
	end
	local now, s = os.clock(), UI.scale()
	for _, n in numbers do
		if n.life > 0 then
			local t = (now - n.born) / n.life
			if t >= 1 then
				n.life = 0
				n.label.Visible, n.star.Visible = false, false
				liveNumbers -= 1
			else
				local point, seen = camera:WorldToViewportPoint(n.at)
				local rise = 1 - (1 - t) ^ 4 -- thrown up hard, then it hangs and starts to fall
				local spot = UDim2.fromOffset(point.X + n.drift * rise * s, point.Y - (18 + 60 * rise - 24 * t * t) * s)
				n.label.Visible = seen
				n.label.Position = spot
				local k = (now - n.born) / CRIT_STAR
				local bursts = seen and n.crit and k < 1
				if n.star.Visible ~= bursts then
					n.star.Visible = bursts
				end
				if bursts then
					local wide = 120 * math.sin((0.35 + 0.65 * k) * math.pi * 0.95) * s
					n.star.Size, n.star.Position = UDim2.fromOffset(wide, wide), spot
				end
			end
		end
	end
end

-- DOWN --------------------------------------------------------------------------------------------------------------

local downCard: Frame
local downText: TextLabel
local downCount: TextLabel
local downBar: UI.Bar
local reviveButton: TextButton
local downSince = 0

-- bought revives, for when the free ones are gone
local function packedRevives(): number
	local boosts = State.profile and State.profile.boosts
	return boosts and boosts.Revive or 0
end

local function pressRevive()
	local run = State.run
	if not run or not run.down or run.revives + packedRevives() <= 0 then
		return
	end
	-- a bought one waits longer: nobody should lose it by hammering the dash key
	if os.clock() - downSince > (if run.revives > 0 then 0.6 else 1.2) then
		downSince = os.clock() + 1 -- one press is enough, the server needs a moment
		UI.setEnabled(reviveButton, false)
		Bus.fire("RevivePressed")
	end
end

local function buildDown()
	downCard = UI.panel({
		Name = "Down",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 20),
		Size = UDim2.fromOffset(500, 260),
		Texture = true,
		Shadow = 10,
		Visible = false,
		ZIndex = 15,
		Parent = root,
	})
	UI.ribbon({
		Text = "YOU GOT SQUASHED!",
		Color = C.Orange,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0, 6),
		Size = UDim2.fromOffset(440, 72),
		ZIndex = 3,
		Parent = downCard,
	})
	reviveButton = UI.button({
		Text = "GET UP!",
		Icon = "heart",
		Variant = "teal",
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(250, 104),
		Size = UDim2.fromOffset(290, 78),
		OnClick = pressRevive,
		Parent = downCard,
	})
	Input.chip(reviveButton, "Smart", { Position = UDim2.new(1, -4, 0, 4) })
	downCount = UI.label({
		TextSize = 20,
		Color = C.Soft,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(250, 165),
		Size = UDim2.fromOffset(440, 28),
		Parent = downCard,
	})
	downText = UI.label({
		TextSize = 30,
		Role = "title",
		Color = C.Yellow,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(250, 200),
		Size = UDim2.fromOffset(450, 36),
		Parent = downCard,
	})
	downBar = UI.bar({ AnchorPoint = CENTER, Position = UDim2.fromOffset(250, 234), Size = UDim2.fromOffset(380, 18), Value = 0, Parent = downCard })
end

local function reviveText(left: number): string
	return if left == 0
		then ""
		elseif left < 0 then `USES 1 OF YOUR {-left} EXTRA REVIVES`
		elseif left == 1 then "1 FREE REVIVE LEFT"
		else `{left} FREE REVIVES LEFT`
end

local function stepDown(run: State.Run)
	if run.down ~= downCard.Visible then
		if run.down then
			downSince = os.clock()
			UI.setEnabled(reviveButton, true)
			UI.popIn(downCard)
			UI.sound("Open")
		else
			downCard.Visible = false
		end
	end
	if not run.down then
		return
	end
	if os.clock() > downSince + 1 then
		UI.setEnabled(reviveButton, true)
	end
	local alone = #teammates() == 0
	local packed = packedRevives()
	reviveButton.Visible = run.revives + packed > 0
	write(downCount, if run.revives > 0 then run.revives else -packed, reviveText)
	write(downText, alone, function()
		return if alone then "THE MONSTERS ARE WAITING..." else "A FRIEND CAN HELP YOU UP"
	end)
	downBar.frame.Visible = not alone
	downBar.set((player:GetAttribute("Reviving") or 0) :: number, 0.1)
end

-- EVERYTHING TOGETHER -----------------------------------------------------------------------------------------------

local lastRun: State.Run? = nil
local ended = false
local slowClock = 0

local function reset()
	ended = false
	hurt = 0
	shownLevel, shownXp, shownHp = 0, 0, -1
	chipCount = 0
	for _, chip in chips do
		chip.frame:Destroy()
	end
	table.clear(chips)
	table.clear(queue)
	table.clear(written)
	setCombo(0)
	cheer.Visible = false
	downCard.Visible = false
	disarmLeave()
end

local function step(dt: number)
	local run = State.run
	if run ~= lastRun then
		lastRun = run
		if run then
			reset()
		end
	end
	stepNumbers()
	local on = run ~= nil and not ended
	if root.Visible ~= on then
		root.Visible = on
		setEdge(0)
	end
	if not run or not on then
		return
	end
	stepXp(run, dt)
	stepTimer(run)
	stepHealth(run)
	stepScore(run)
	stepCombo(run)
	stepButtons(run)
	stepEdge(run, dt)
	slowClock += dt
	if slowClock > 0.2 then
		slowClock = 0
		stepCards(run)
		stepTeam()
		stepDown(run)
		placeButtons()
	end
end

local function listen()
	Bus.on("RunStart", function(run: State.Run)
		UI.dye(run.level.color, root) -- the boxes take the colour of the planet
	end)
	Bus.on("RunEnd", function()
		ended = true
		table.clear(queue)
	end)
	Bus.on("Hit", onHit)
	Bus.on("Hurt", function()
		hurt = 0.75
	end)
	Bus.on("ComboMilestone", showCheer)
	Bus.on("SurgeWarning", function()
		announce("THE FLOOR IS MONSTERS!", "GET UP HIGH!", C.Orange, 1.7, "hazard")
	end)
	Bus.on("SurgeEnd", function()
		UI.toast("SURGE OVER! NICE CLIMBING", "good")
	end)
	Bus.on("Elite", function(data)
		announce(data.title, "TOUGH ONE INCOMING", C.Line, 1.2)
	end)
	Bus.on("Boss", function(data)
		announce(data.title, "THE BOSS IS HERE!", C.Pink, 1.7, "big")
	end)
	Bus.on("Golden", function(data)
		if data.state == "spawn" then
			announce("GOLDEN MONSTER!", "CATCH IT BEFORE IT RUNS AWAY!", Color3.fromHex("F0A800"), 1.7, "big")
		end
	end)
	Bus.on("BossDown", function()
		announce("BOSS DOWN!", "", C.Teal, 1.3, "big")
	end)
	Bus.on("Down", function(who)
		if who ~= player and typeof(who) == "Instance" then
			UI.toast(`{upperName(who :: Player)} IS DOWN! STAND CLOSE TO HELP`, "bad")
		end
	end)
	Input.on("Smart", pressRevive)
end

-- where flying coins land
function Hud.coinCounter(): GuiObject
	return coinPill
end

function Hud.init()
	root = UI.new("Frame", { Name = "Root", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Visible = false, Parent = UI.root("Hud", 10) })
	buildXp()
	buildTimer()
	buildHealth()
	buildScore()
	buildCombo()
	buildButtons()
	buildBanner()
	buildEdges()
	buildNumbers()
	buildDown()
	placeButtons()
	setEdge(0)
	listen()
	RunService.RenderStepped:Connect(step)
end

return Hud
