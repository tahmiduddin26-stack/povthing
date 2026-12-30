--!strict
-- What you see while playing: bars, timer, boss bar, combo, the two round buttons, banners, damage numbers, the red edge and the DOWN card.
-- It only reads State.run and the Hp/MaxHp/Down/Reviving attributes of players with my RunId, and fires SMART's friends:
-- LeavePressed, RevivePressed, OnwardPressed and GiveUpPressed. Hidden whenever State.run is nil or the results are up.

local GuiService = game:GetService("GuiService")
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
local Bosses = require(ReplicatedStorage.Shared.Bosses)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Doors = require(ReplicatedStorage.Shared.Doors)
local Swings = require(ReplicatedStorage.Shared.Swings)
local Sectors = require(ReplicatedStorage.Shared.Sectors)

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
		UI.pop(levelBadge, 1.3)
	end
	local full = run.levelFull == true -- no more in this sector
	local text = if full then `LV {shownLevel} MAX` else `LV {shownLevel}`
	if levelLabel.Text ~= text then
		levelLabel.Text = text
		levelBadge.Size = UDim2.fromOffset(if full then 132 else 84, 34)
		xpBar.color(if full then C.Yellow else C.Teal)
	end
	local want = if full then 1 elseif run.xpNeed > 0 then run.xp / run.xpNeed else 0
	shownXp += (want - shownXp) * math.min(dt * 12, 1)
	xpBar.set(shownXp)
end

local timer: Frame
local timerLabel: TextLabel
local surge: Frame
local surgeLabel: TextLabel
local bossBar: UI.Bar
local pipRow: Frame
local sectorLabel: TextLabel
local pips: { { box: Frame, fill: Frame } } = {} -- one for each sector
local PIP, PIP_GAP = 26, 5 -- together as wide as the timer
local shownBoss: string? = nil
local BOSS_WIDTH, BOSS_LEAST = 480, 380

local function buildTimer()
	timer, timerLabel =
		UI.pill({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 30), Size = UDim2.fromOffset(150, 44), TextSize = 34, Parent = root })
	surge, surgeLabel =
		UI.pill({ AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 122), Size = UDim2.fromOffset(170, 28), TextSize = 20, Parent = root })
	local surgeBox = surge:FindFirstChild("Box") :: Frame
	surgeBox.BackgroundColor3 = C.Orange
	bossBar = UI.bar({
		AnchorPoint = Vector2.new(0.5, 0),
		Size = UDim2.fromOffset(BOSS_WIDTH, 38), -- placeTop() finds its place
		Color = C.Orange,
		TextSize = 28,
		Visible = false,
		Parent = root,
	})
end

local pipsFor = 0 -- the planet the row is made for

-- as many boxes as this planet has sectors, the last one is the final monster
local function fitPips(planet: number)
	pipsFor = planet
	local count = Sectors.count(planet)
	pipRow.Size = UDim2.fromOffset(count * (PIP + PIP_GAP) - PIP_GAP, 10)
	for i, pip in pips do
		pip.box.Visible = i <= count
		pip.fill.BackgroundColor3 = if i == count then C.Pink else C.Teal
	end
end

-- little boxes under the timer: done, the one you are in fills up, still to come
local function buildPips()
	pipRow = UI.new("Frame", {
		Name = "Sectors",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 106),
		Size = UDim2.fromOffset(Sectors.COUNT * (PIP + PIP_GAP) - PIP_GAP, 10),
		BackgroundTransparency = 1,
		Parent = root,
	})
	sectorLabel = UI.label({
		Name = "Sector",
		TextSize = 26,
		Role = "title",
		Stroke = 4,
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 75),
		Size = UDim2.fromOffset(260, 28),
		Parent = root,
	})
	for i = 1, Sectors.COUNT do
		local box = UI.new("Frame", {
			Position = UDim2.fromOffset((i - 1) * (PIP + PIP_GAP), 0),
			Size = UDim2.fromOffset(PIP, 10),
			BackgroundColor3 = C.Line,
			BorderSizePixel = 0,
			Parent = pipRow,
		})
		UI.new("UICorner", { CornerRadius = UDim.new(0, 5), Parent = box })
		UI.new("UIStroke", { Color = C.Line, Thickness = 3, Parent = box })
		local fill = UI.new("Frame", {
			Size = UDim2.fromScale(0, 1),
			BackgroundColor3 = if i == Sectors.COUNT then C.Pink else C.Teal,
			BorderSizePixel = 0,
			Parent = box,
		})
		UI.new("UICorner", { CornerRadius = UDim.new(0, 5), Parent = fill })
		table.insert(pips, { box = box, fill = fill })
	end
	-- where the boss changes its moves
	for _, share in Bosses.Phases do
		UI.new("Frame", {
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale(share, 0),
			Size = UDim2.new(0, 4, 1, 0),
			BackgroundColor3 = C.Line,
			BorderSizePixel = 0,
			ZIndex = 3,
			Parent = bossBar.frame,
		})
	end
end

local function stepPips(run: State.Run)
	if pipsFor ~= run.level.index then
		fitPips(run.level.index)
	end
	local cleared = if run.left and run.need then 1 - run.left / run.need else 0
	local here = Sectors.shown(run.level.index, run.sector)
	for i, pip in pips do
		local share = if i < here or run.boss then 1 elseif i > here then 0 else math.clamp(cleared, 0, 1)
		share = math.floor(share * PIP) / PIP -- only when a pixel changes
		if pip.fill.Size.X.Scale ~= share then
			pip.fill.Size = UDim2.fromScale(share, 1)
			pip.fill.Visible = share > 0
		end
	end
end

local function leftText(left: number): string
	return if left > 0 then `{UI.number(left)} LEFT` else "CLEAR!"
end
local SURGE_WARNING = -1000
local TEAM_WAIT = -2000
local ended = false
local DOOR_COLORS = { Coins = "yellow", Power = "teal", Heal = "pink", Revive = "green" } :: { [string]: string }
local hush = false -- the heroes cheer (client/Cheer): nothing may lie over them

local function gateText(key: number): string
	return if key == TEAM_WAIT then "WAITING FOR YOUR TEAM" else `PICK A GATE! {key}`
end

local function surgeText(key: number): string
	return if key == SURGE_WARNING then "GET UP HIGH!" else "CLEAR THEM ALL!"
end

local function stepTimer(run: State.Run)
	stepPips(run)
	local boss = run.boss
	timer.Visible = boss == nil and not run.school and (run.left ~= nil or run.gate ~= nil)
	bossBar.frame.Visible = boss ~= nil
	pipRow.Visible = boss == nil and not run.school
	sectorLabel.Visible = pipRow.Visible
	local where = `SECTOR {Sectors.shown(run.level.index, run.sector)} OF {Sectors.count(run.level.index)}`
	if sectorLabel.Text ~= where then
		sectorLabel.Text = where
	end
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
		write(timerLabel, run.left or 0, leftText)
	end
	local on, gate = run.surge ~= nil, run.gate
	surge.Visible = on or gate ~= nil and not hush
	if gate then
		write(surgeLabel, if gate.through then TEAM_WAIT else math.max(math.ceil(gate.ends - os.clock()), 0), gateText)
	elseif on then
		write(surgeLabel, if run.surge == "warning" then SURGE_WARNING else 0, surgeText)
	end
end

-- TOP LEFT: HEALTH, TEAM -------------------------------------------------------------------------------------

type TeamRow = { bar: UI.Bar, text: string }

local hpBar: UI.Bar
local heart: ImageLabel
local shownHp = -1
local teamRows: { TeamRow } = {}

local function buildHealth()
	hpBar = UI.bar({ Position = UDim2.fromOffset(34, 48), Size = UDim2.fromOffset(240, 32), Color = C.Pink, TextSize = 24, Parent = root })
	heart = UI.icon("heart", 50, { AnchorPoint = CENTER, Position = UDim2.fromOffset(32, 64), ZIndex = 4, Parent = root })
	for i = 1, GameConfig.MaxParty - 1 do
		local bar =
			UI.bar({ Position = UDim2.fromOffset(14, 94 + (i - 1) * 33), Size = UDim2.fromOffset(190, 25), Color = C.Pink, Visible = false, Parent = root })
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
local killPill: Frame
local killLabel: TextLabel
local leaveButton: TextButton
local leaveHint: Frame -- in the place of the coins and kills while it shows, so nothing lies over it
local leaveWords: TextLabel
local leaveArmed = 0

local function disarmLeave()
	leaveArmed = 0
	leaveHint.Visible = false
	coinPill.Visible, killPill.Visible = true, true
	UI.setVariant(leaveButton, "teal")
end

local function pressLeave()
	if os.clock() < leaveArmed then
		disarmLeave()
		Bus.fire("LeavePressed")
		return
	end
	leaveArmed = os.clock() + 3
	UI.setVariant(leaveButton, "orange")
	coinPill.Visible, killPill.Visible = false, false
	leaveWords.Text = if Input.mode() == "Touch" then "TAP AGAIN" else "PRESS AGAIN"
	UI.popIn(leaveHint, 0.7)
end

local function buildScore()
	local corner = Vector2.new(1, 0)
	coinPill, coinLabel =
		UI.pill({ Icon = "coin", Text = "0", AnchorPoint = corner, Position = UDim2.new(1, -106, 0, 32), Size = UDim2.fromOffset(136, 34), Parent = root })
	killPill, killLabel = UI.pill({
		Text = "0 KILLS",
		AnchorPoint = corner,
		Position = UDim2.new(1, -106, 0, 74),
		Size = UDim2.fromOffset(136, 34),
		TextSize = 23,
		Parent = root,
	})
	leaveButton = UI.iconButton({
		Name = "Leave",
		AnchorPoint = corner,
		Position = UDim2.new(1, -14, 0, 32),
		Size = UDim2.fromOffset(78, 76),
		Variant = "teal",
		OnClick = pressLeave,
		Parent = root,
	})
	local box = leaveButton:FindFirstChild("Box") :: Frame
	UI.house(box, 32, { Position = UDim2.fromScale(0.5, 0.34) })
	UI.label({ Text = "HUB", TextSize = 26, Role = "title", Stroke = 4, Position = UDim2.fromScale(0, 0.62), Size = UDim2.fromScale(1, 0.36), Parent = box })
	Input.chip(leaveButton, "Leave", { Position = UDim2.new(0.5, 0, 1, 18) })
	Input.on("Leave", function()
		if State.run then
			pressLeave()
		end
	end)
	leaveHint = UI.panel({
		AnchorPoint = corner,
		Position = UDim2.new(1, -106, 0, 32),
		Size = UDim2.fromOffset(136, 76),
		Color = C.Orange,
		Cut = 12,
		Shadow = 5,
		Visible = false,
		ZIndex = 6,
		Parent = root,
	})
	leaveWords = UI.label({ TextSize = 28, Role = "title", Position = UDim2.fromOffset(4, 7), Size = UDim2.fromOffset(128, 32), Parent = leaveHint })
	UI.label({ Text = "TO LEAVE", TextSize = 28, Role = "title", Position = UDim2.fromOffset(4, 37), Size = UDim2.fromOffset(128, 32), Parent = leaveHint })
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
		local left = math.ceil(math.clamp(1 - (os.clock() - comboAt) / COMBO_TIME, 0, 1) * 100) / 100
		if comboFill.Size.X.Scale ~= left then
			comboFill.Size = UDim2.new(left, -24 * left, 0, 6)
		end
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
	UI.pop(combo, 1.35) -- box and banner are enough: nothing flies over the number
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
local hookBeckon: (boolean) -> ()
local smartBeckon: (boolean) -> ()
local ultBeckon: (boolean) -> ()
local teachSlam = false -- client/Coach is explaining it: the button calls while it says SMASH
local teachUlt = false -- the same for the ultimate
local jump: Round -- only on a controller, a phone has Roblox's own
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
	smartBeckon = UI.beckon(smart.disc)
	ult = roundButton("Ult", "Ult", 104, C.Line)
	ultBeckon = UI.beckon(ult.disc)
	hook = roundButton("Hook", "Hook", SKILL_SIZE, HOOK_COLOR, SKILL_FACE)
	hookBeckon = UI.beckon(hook.disc)
	gadget = roundButton("Gadget", "Gadget", SKILL_SIZE, C.Pink, SKILL_FACE)
	jump = roundButton("Jump", "Jump", 78, C.Line)
	jump.label.Text = "JUMP"
	ult.label.Text = "ULT"
	ultGlow = UI.rays(ult.button, C.Yellow, 156, { ZIndex = 1, ImageTransparency = 0.45, Visible = false })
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
	local wait = run.swingWait
	if wait and not run.down then -- the last swing was held too long
		hook.button.Visible = true
		setCharge(hook, 1 - wait / Swings.Swing.Tired)
		local text = tostring(math.max(math.ceil(wait), 1))
		if hook.label.Text ~= text then
			hook.label.Text = text
		end
	elseif run.swing and not run.down then -- an anchor is in reach: free, whatever the hook itself is doing
		hook.button.Visible = true
		setCharge(hook, 1)
		if hook.label.Text ~= run.swing then
			hook.label.Text = run.swing
			UI.pop(hook.button, 1.12)
		end
	else
		stepSkill(hook, run.skills.hook, run.down)
	end
	hookBeckon((run.swing ~= nil or run.hookReach == true) and not run.down)
	stepSkill(gadget, run.skills.gadget, run.down)
	if run.airborne ~= wasAirborne then
		wasAirborne = run.airborne
		smart.label.Text = if run.airborne then "SMASH" else "DASH"
		smart.disc.BackgroundColor3 = if run.airborne then C.Orange else C.Teal
	end
	smartBeckon(teachSlam and run.airborne and not run.down)
	setCharge(smart, run.dash)
	setCharge(ult, run.ult)
	ultBeckon(teachUlt and run.ult >= 1 and not run.down)
	local ready = run.ult >= 1
	if ready ~= ultReady then
		ultReady = ready
		ultGlow.Visible = ready
		ult.disc.BackgroundColor3 = if ready then C.Yellow else C.Line
	end
	smart.button.Visible = not run.down
	if run.gate then -- nothing left to fight: their place belongs to the two gates and HUB
		smart.button.Visible, gadget.button.Visible = false, false
		hook.button.Visible = false
	end
	jump.button.Visible = not run.down and run.gate == nil and Input.mode() == "Gamepad"
	ult.button.Visible = not run.down and run.gate == nil
	if GameConfig.Flow.Planets[run.level.world] then -- client/Game/Autopilot works the HOOK and the GADGET
		hook.button.Visible, gadget.button.Visible = false, false
	end
end

local function jumpButton(): GuiObject?
	local gui = player:WaitForChild("PlayerGui"):FindFirstChild("TouchGui")
	local found = gui and gui:FindFirstChild("JumpButton", true)
	if found and found:IsA("GuiObject") and found.AbsoluteSize.X > 0 then
		return found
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
	put(jump, -318, -74)
	local touch = if Input.mode() == "Touch" then jumpButton() else nil
	local size = if touch then SKILL_SIZE else SKILL_FACE
	if hook.button.Size.X.Offset ~= size then
		hook.button.Size, gadget.button.Size = UDim2.fromOffset(size, size), UDim2.fromOffset(size, size)
	end
	if not touch then
		put(smart, -92, -100)
		put(ult, -218, -90)
		put(hook, -196, -212)
		put(gadget, -82, -214)
	else
		local s = UI.scale()
		local far = root.AbsolutePosition + root.AbsoluteSize
		local low = (far - touch.AbsolutePosition - touch.AbsoluteSize) / s -- from the screen corner to the button's, in design pixels
		local wide = touch.AbsoluteSize / s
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
local BANNER_SIZE = Vector2.new(500, 54) -- wider than the screen by this much, and its height
local BANNER_Y, BANNER_UNDER = 156, 172 -- from the top: under the timer, over the hero's head. Upright: below Roblox's buttons, under timer and boss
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
	bannerTitle = UI.label({ TextSize = 42, Role = "title", Stroke = 6, Fit = false, ZIndex = 4, Parent = banner })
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
				local layer = ScreenFx.layer(handle, root, 1) -- behind the words
				for _, x in SPLASHES do
					local at = UDim2.fromOffset((0.5 + x) * layer.AbsoluteSize.X / UI.scaleOf(layer), banner.Position.Y.Offset)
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
		if not run or run.paused or hush or nextUp and nextUp.hazard and os.clock() - started > BANNER_LEAST then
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
local giveUpButton: TextButton
local downSince = 0
local DOWN_OVER, DOWN_TITLE = 12, 26 -- from the lower edge, and how far the title sticks out over the card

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

-- no need to sit through the seconds when the whole crew is down
local TOASTS_ABOVE = 24 -- from the lower edge
local function pressGiveUp()
	local run = State.run
	if run and run.down and run.fallen and giveUpButton.Visible then
		UI.setEnabled(giveUpButton, false)
		Bus.fire("GiveUpPressed")
	end
end

local GET_UP, GIVE_UP = Vector2.new(270, 74), Vector2.new(160, 60)
local function buildDown()
	downCard = UI.panel({
		Name = "Down",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -DOWN_OVER),
		Size = UDim2.fromOffset(500, 108), -- placeDown() knows the rest
		Texture = true,
		Shadow = 10,
		Visible = false,
		ZIndex = 15,
		Parent = root,
	})
	UI.ribbon({
		Text = "YOU GOT SQUASHED!",
		Color = C.Orange,
		TextSize = 32,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0, -2),
		Size = UDim2.fromOffset(300, 44),
		ZIndex = 3,
		Parent = downCard,
	})
	reviveButton = UI.button({
		Text = "GET UP!",
		Icon = "heart",
		Variant = "teal",
		AnchorPoint = CENTER,
		Size = UDim2.fromOffset(GET_UP.X, GET_UP.Y),
		OnClick = pressRevive,
		Parent = downCard,
	})
	Input.chip(reviveButton, "Smart", { Position = UDim2.fromOffset(12, 4) }) -- GIVE UP and the title are on the right
	giveUpButton = UI.button({
		Text = "GIVE UP",
		Variant = "navy",
		TextSize = 28,
		AnchorPoint = CENTER,
		Size = UDim2.fromOffset(GIVE_UP.X, GIVE_UP.Y),
		OnClick = pressGiveUp,
		Parent = downCard,
	})
	Input.chip(giveUpButton, "GiveUp", { Position = UDim2.new(1, -4, 0, 4) })
	downCount = UI.label({
		TextSize = 20,
		Color = C.Soft,
		AnchorPoint = CENTER,
		Parent = downCard,
	})
	downText = UI.label({
		TextSize = 30,
		Role = "title",
		Color = C.Yellow,
		AnchorPoint = CENTER,
		Parent = downCard,
	})
	downBar = UI.bar({ AnchorPoint = CENTER, Size = UDim2.fromOffset(380, 16), Value = 0, Parent = downCard })
end

local function reviveText(left: number): string
	return if left == 0
		then ""
		elseif left < 0 then `USES 1 OF YOUR {-left} EXTRA REVIVES`
		elseif left == 1 then "1 FREE REVIVE LEFT"
		else `{left} FREE REVIVES LEFT`
end

local function downWords(run: State.Run, able: boolean, left: number): string
	local fallen = run.fallen
	if not fallen then
		return if #teammates() > 0 then "A FRIEND CAN HELP YOU UP" else ""
	elseif fallen.help then
		return `{string.upper(fallen.help)} IS COMING TO HELP!`
	elseif not fallen.hope then
		return "NO REVIVES LEFT"
	end
	return if able then `{math.ceil(left)} SECONDS LEFT` else "A FRIEND CAN STILL GET UP"
end

-- The card always keeps to the lower edge, where the buttons are otherwise: the hero, the monsters and the rescue stay in view.
-- It is flat, buttons on the left and words on the right. Upright there is no room for that: words under the buttons
local downLook = ""
local function placeDown(able: boolean, giveUp: boolean)
	local upright = UI.isUpright()
	local look = `{upright} {able} {giveUp}`
	if look == downLook then
		return
	end
	downLook = look
	local width, height, middle, room, y = 500, 108, 250, 450, 26 -- nothing to press
	if upright and (able or giveUp) then
		local both = able and giveUp
		width, height, middle, room, y = 560, 224, 280, 500, 114
		reviveButton.Position = UDim2.fromOffset(if both then 280 - (GIVE_UP.X + 14) / 2 else 280, 74)
		giveUpButton.Position = UDim2.fromOffset(if both then 280 + (GET_UP.X + 14) / 2 else 280, 74)
	elseif able or giveUp then
		width, height, y = 860, 130, 30
		local x = 26
		if able then
			reviveButton.Position = UDim2.fromOffset(x + GET_UP.X / 2, 74)
			x += GET_UP.X + 14
		end
		if giveUp then
			giveUpButton.Position = UDim2.fromOffset(x + GIVE_UP.X / 2, 74)
			x += GIVE_UP.X + 14
		end
		room = width - x - 26
		middle = x + room / 2
	end
	if able then -- the line with the number of revives
		downCount.Position, downCount.Size = UDim2.fromOffset(middle, y + 14), UDim2.fromOffset(room, 26)
		y += 28
	elseif giveUp and not upright then
		y += 10
	end
	downText.Position, downText.Size = UDim2.fromOffset(middle, y + 18), UDim2.fromOffset(room, 34)
	downBar.frame.Position, downBar.frame.Size = UDim2.fromOffset(middle, y + 50), UDim2.fromOffset(math.min(room, 420), 16)
	downCard.Size = UDim2.fromOffset(width, height)
	UI.toastLane(DOWN_OVER + height + DOWN_TITLE + 10)
end

-- nobody walks or jumps while down: Roblox's stick and jump button make room too
local thumbsAway = false
local function stepThumbs(run: State.Run?)
	local away = run ~= nil and run.down and not run.paused and not ended
	if away ~= thumbsAway then
		thumbsAway = away
		GuiService.TouchControlsEnabled = not away
	end
end

local function stepDown(run: State.Run)
	if run.down ~= downCard.Visible then
		if run.down then
			downSince = os.clock()
			UI.setEnabled(reviveButton, true)
			UI.setEnabled(giveUpButton, true)
			UI.popIn(downCard)
			UI.sound("Open")
		else
			downCard.Visible = false
			downLook = ""
			Input.setContext("Fallen", false)
			if not run.gate then -- the gates and HUB keep the messages above themselves
				UI.toastLane(TOASTS_ABOVE)
			end
		end
	end
	if not run.down then
		return
	end
	if os.clock() > downSince + 1 then
		UI.setEnabled(reviveButton, true)
	end
	local packed = packedRevives()
	local able = run.revives + packed > 0
	local fallen = run.fallen
	local left = if fallen then math.max(fallen.ends - os.clock(), 0) else 0
	reviveButton.Visible = able
	giveUpButton.Visible = fallen ~= nil and (able or fallen.help ~= nil)
	Input.setContext("Fallen", giveUpButton.Visible)
	placeDown(able, giveUpButton.Visible)
	downCount.Visible = able
	write(downCount, if run.revives > 0 then run.revives else -packed, reviveText)
	write(downText, downWords(run, able, left), tostring)
	downBar.frame.Visible = if fallen then fallen.hope else #teammates() > 0
	downBar.set(if fallen then left / fallen.seconds else (player:GetAttribute("Reviving") or 0) :: number, 0.2)
end

-- A SECTOR IS DONE: WHICH GATE, OR GO HOME ------------------------------------------------------------------------------

local DOOR, HOME, GAP = Vector2.new(300, 96), Vector2.new(140, 72), 16
local choiceBox: Frame
local doorsBox: Frame
local shownDoors: { number } = {} -- which gate the left and the right button stand for

local function pressDoor(side: number)
	local gate = if State.run then State.run.gate else nil
	if gate and choiceBox.Visible and not gate.pressed and shownDoors[side] then
		gate.pressed = true -- stepChoice takes the buttons away
		Bus.fire("OnwardPressed", shownDoors[side])
	end
end

-- the prize, and under it what waits there. Left and right as the camera sees the gates
local function fillDoors(run: State.Run)
	doorsBox:ClearAllChildren()
	table.clear(shownDoors)
	local gate = run.gate
	if not gate then
		return
	end
	local right = workspace.CurrentCamera.CFrame.RightVector
	for i in gate.doors do
		table.insert(shownDoors, i)
	end
	table.sort(shownDoors, function(a, b)
		local one, two = gate.doors[a], gate.doors[b]
		return one.x * right.X + one.z * right.Z < two.x * right.X + two.z * right.Z
	end)
	for side, i in shownDoors do
		local door = gate.doors[i]
		local prize = Doors.prizes[door.prize]
		local button, word = UI.button({
			Name = `Door{side}`,
			Text = prize.word,
			Icon = prize.icon,
			IconSize = 64,
			Variant = DOOR_COLORS[door.prize],
			TextSize = 34,
			Position = UDim2.fromOffset((side - 1) * (DOOR.X + GAP), 0),
			Size = UDim2.fromOffset(DOOR.X, DOOR.Y),
			OnClick = function()
				pressDoor(side)
			end,
			Parent = doorsBox,
		})
		word.Size = UDim2.new(1, -94, 0, 50)
		word.Position = UDim2.fromOffset(82, 8)
		UI.label({
			Text = Doors.danger(run.level, door.twist),
			TextSize = 24,
			Role = "title",
			Position = UDim2.fromOffset(82, 54),
			Size = UDim2.new(1, -94, 0, 32),
			ZIndex = word.ZIndex + 1,
			Parent = button,
		})
		Input.chip(button, `Door{side}`, { Position = UDim2.new(1, -4, 0, 4) })
	end
end

-- the sector is saved already, so one press is enough
local function pressHome()
	local gate = if State.run then State.run.gate else nil
	if gate and choiceBox.Visible and not gate.pressed then
		gate.pressed = true
		Bus.fire("LeavePressed")
	end
end

local homeButton: TextButton

local function buildChoice()
	choiceBox = UI.new("Frame", {
		Name = "Choice",
		AnchorPoint = Vector2.new(0.5, 1),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 12,
		Parent = root,
	})
	doorsBox = UI.new("Frame", {
		Name = "Doors",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.fromScale(0, 1),
		Size = UDim2.fromOffset(DOOR.X * 2 + GAP, DOOR.Y),
		BackgroundTransparency = 1,
		Parent = choiceBox,
	})
	homeButton = UI.button({
		Name = "Home",
		Text = "HUB",
		Variant = "gray",
		TextSize = 34,
		Size = UDim2.fromOffset(HOME.X, HOME.Y),
		OnClick = pressHome,
		Parent = choiceBox,
	})
	Input.chip(homeButton, "Home", { Position = UDim2.new(1, -4, 0, 4) })
end

-- HUB stands beside the gates, upright above them
local function placeChoice(upright: boolean)
	local wide = DOOR.X * 2 + GAP
	choiceBox.Position = UDim2.new(0.5, 0, 1, if upright then -178 else -22) -- over Roblox's jump button
	choiceBox.Size = if upright then UDim2.fromOffset(wide, DOOR.Y + GAP + HOME.Y) else UDim2.fromOffset(wide + GAP + HOME.X, DOOR.Y)
	homeButton.Position = if upright then UDim2.fromOffset((wide - HOME.X) / 2, 0) else UDim2.fromOffset(wide + GAP, DOOR.Y - HOME.Y)
end

local function stepChoice(run: State.Run?)
	local gate = if run then run.gate else nil
	local on = run ~= nil and gate ~= nil and not hush and not ended and not run.paused and not gate.through and not gate.pressed
	if on == choiceBox.Visible then
		return
	end
	Input.setContext("Gate", on)
	UI.toastLane(if on then TOASTS_ABOVE + choiceBox.Size.Y.Offset + 12 elseif run then TOASTS_ABOVE else nil)
	if on and run then
		fillDoors(run)
		UI.popIn(choiceBox, 0.7)
		UI.sound("Open")
	else
		choiceBox.Visible = false
	end
end

-- EVERYTHING TOGETHER -----------------------------------------------------------------------------------------------

local lastRun: State.Run? = nil
local slowClock = 0
local TEAM_Y = 94
local TEAM_UNDER, TEAM_UNDER_BOSS = 43, 92 -- below Roblox's buttons, upright the boss has the full width under the timer, the team comes after it
local teamY = TEAM_Y
local turned: boolean? = nil

-- what stands somewhere else on a phone that is held upright
local function turnLayout()
	local upright = UI.isUpright()
	if upright == turned then
		return
	end
	turned = upright
	combo.Position = UDim2.new(1, -22, 0.5, -62 - Hud.comboLift())
	cheer.Position = UDim2.new(1, if upright then -20 else -44, 0.5, -148 - Hud.comboLift())
	placeChoice(upright)
end

local function reset()
	ended = false
	hurt = 0
	shownLevel, shownXp, shownHp = 0, 0, -1
	table.clear(queue)
	table.clear(written)
	setCombo(0)
	cheer.Visible = false
	downCard.Visible = false
	downLook = ""
	Input.setContext("Fallen", false)
	disarmLeave()
end

-- The HUD starts at the very top, in the row of Roblox's own buttons. The left column and the experience bar begin
-- to the right of those buttons so nothing sits under them. The boss takes the place of the timer where the health
-- leaves enough room, else (phones) the row below.
local function placeTop()
	turnLayout()
	-- upright: experience, coins, kills and HUB beside Roblox's buttons, health and timer below them
	local by, high, from = UI.topRow(root)
	local down = if turned then math.max(high - 29, 0) else 0 -- for the timer and what hangs under it
	local hpY = if turned then math.max(high + 3, 48) else 48
	xpBar.frame.Position, xpBar.frame.Size = UDim2.new(0.5, from / 2, 0, 8), UDim2.new(1, -32 - from, 0, 14)
	levelBadge.Position = UDim2.fromOffset(12 + from, 2)
	hpBar.frame.Position = UDim2.fromOffset(34 + by, hpY)
	timer.Position = UDim2.new(0.5, 0, 0, 30 + down)
	sectorLabel.Position = UDim2.new(0.5, 0, 0, 75 + down)
	pipRow.Position = UDim2.new(0.5, 0, 0, 106 + down)
	surge.Position = UDim2.new(0.5, 0, 0, 122 + down)
	banner.Position = UDim2.new(0.5, 0, 0, if turned then hpY + 1 + BANNER_UNDER else BANNER_Y)
	local free = root.AbsoluteSize.X / UI.scaleOf(root) / 2 - 75 - 14 - (34 + by) -- up to the timer
	hpBar.frame.Size = UDim2.fromOffset(math.clamp(free, 150, 240), 32)
	heart.Position = UDim2.fromOffset(32 + by, hpY + 16)
	local room = 2 * (root.AbsoluteSize.X / UI.scaleOf(root) / 2 - (34 + by + 240) - 18)
	local beside = room >= BOSS_LEAST
	if not beside and #teammates() > 0 then
		room += 2 * (34 + by + 240 + 18 - (14 + by + 190 + 10)) -- between the team's health bars
	elseif not beside then
		room = BOSS_WIDTH
	end
	local width = math.clamp(room, 200, BOSS_WIDTH)
	if turned then
		width, beside = BOSS_WIDTH, false
	end
	teamY = (if not turned then TEAM_Y elseif bossBar.frame.Visible then hpY + TEAM_UNDER_BOSS else hpY + TEAM_UNDER)
	bossBar.frame.Position = UDim2.new(0.5, 0, 0, if turned then math.max(hpY + 43, 118) elseif beside then 34 else 88)
	bossBar.frame.Size = UDim2.fromOffset(width, 38)
	for i, row in teamRows do
		row.bar.frame.Position = UDim2.fromOffset(14 + by, teamY + (i - 1) * 33)
	end
end

local function step(dt: number)
	local run = State.run
	if run ~= lastRun then
		lastRun = run
		UI.toastLane(if run then TOASTS_ABOVE else nil)
		if run then
			reset()
		end
	end
	stepNumbers()
	stepThumbs(run)
	stepChoice(run)
	-- hidden behind the level up cards: a blur does not touch UI, so bars and buttons would stay sharp
	local on = run ~= nil and not ended and (not run.paused or run.down) and not hush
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
		stepTeam()
		stepDown(run)
		placeButtons()
		placeTop()
	end
end

local function listen()
	Bus.on("RunStart", function(run: State.Run)
		UI.dye(run.level.color, root) -- the boxes take the colour of the planet
	end)
	Bus.on("RunEnd", function()
		ended = true
		Input.setContext("Fallen", false)
		table.clear(queue)
	end)
	Bus.on("TeachSlam", function(on: boolean)
		teachSlam = on
	end)
	Bus.on("TeachUlt", function(on: boolean)
		teachUlt = on
	end)
	Bus.on("SchoolOver", function()
		announce("NOW IT'S REAL!", "THE FLOOR IS MONSTERS", C.Orange, 1.7, "hazard")
	end)
	Bus.on("Hit", onHit)
	Bus.on("Hurt", function()
		hurt = 0.75
	end)
	Bus.on("Guard", function(on) -- the horde cannot hurt us for a moment
		hpBar.color(if on then C.Teal else C.Pink)
	end)
	Bus.on("ComboMilestone", showCheer)
	Bus.on("SurgeWarning", function()
		announce("THE FLOOR IS MONSTERS!", "GET UP HIGH!", C.Orange, 1.7, "hazard")
	end)
	Bus.on("Sector", function(data)
		local run = State.run
		if data.title and run then
			announce(`SECTOR {data.n} OF {Sectors.count(run.level.index)}`, data.title, C.Teal, 1.6)
		end
	end)
	Bus.on("Gate", function(data)
		local run = State.run
		local gate = if run then run.gate else nil
		table.clear(queue) -- warnings of a sector that is over
		hush = true
		task.spawn(function()
			local left = data.opens - 0.4
			while left > 0 and State.run == run and run and run.gate == gate do
				local dt = task.wait()
				left -= if run.paused then 0 else dt
			end
			hush = false
			if run and State.run == run and run.gate == gate then
				local call = if data.won
					then `YOU WON {Doors.prizes[data.won].word}!`
					elseif data.n == Sectors.COUNT then "THE BOSS IS NEXT!"
					else "PICK A GATE!"
				announce(`SECTOR {Sectors.shown(run.level.index, data.n) - 1} CLEAR!`, call, C.Teal, 1.5)
			end
		end)
	end)
	Bus.on("GateThrough", function(who)
		if who and who ~= Players.LocalPlayer then
			UI.toast(`{string.upper(who.DisplayName)} WENT IN! HURRY!`, "good")
		end
	end)
	Bus.on("BossPhase", function(data)
		announce(data.title, if data.phase == 3 then "LAST STAND!" else "NEW MOVES!", C.Pink, 1)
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
	Input.on("GiveUp", pressGiveUp)
	for side = 1, 2 do
		Input.on(`Door{side}`, function()
			pressDoor(side)
		end)
	end
	Bus.on("DoorPrize", function(kind)
		UI.toast(`{Doors.prizes[kind].word}!`, "good")
	end)
	Input.on("Home", pressHome)
end

-- where the left column goes on under the health
function Hud.teamTop(): number
	return teamY
end

-- upright the combo sits higher: the hero is in the middle and the screen is narrow
function Hud.comboLift(): number
	return if UI.isUpright() then 190 else 0
end

-- where flying coins land
-- while it shows, nothing else may lie over the upper middle of the screen
function Hud.bannerUp(): boolean
	return banner.Visible or hush
end

-- the cheer has the whole screen
function Hud.hushed(): boolean
	return hush
end

-- the left edge of the round buttons on the screen: what sits at the bottom in the middle ends before it
function Hud.buttonsLeft(): number
	local edge = math.huge
	for round, face in { [hook] = SKILL_FACE, [ult] = 104, [smart] = 124 } do
		local button = round.button -- from its middle, which stands still while it beats
		edge = math.min(edge, button.AbsolutePosition.X + button.AbsoluteSize.X / 2 - face / 2 * UI.scale())
	end
	return edge
end

function Hud.coinCounter(): GuiObject
	return coinPill
end

function Hud.init()
	root = UI.new("Frame", { Name = "Root", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Visible = false, Parent = UI.root("Hud", 10) })
	buildXp()
	buildTimer()
	buildPips()
	buildHealth()
	buildScore()
	buildCombo()
	buildButtons()
	buildBanner()
	buildEdges()
	buildNumbers()
	buildDown()
	buildChoice()
	placeButtons()
	placeTop()
	setEdge(0)
	listen()
	RunService.RenderStepped:Connect(step)
end

return Hud
