--!strict
-- The GALAXY MAP: every planet along a dotted route, the next one to finish in front. Pick one and fly there alone:
-- GO starts the same countdown as the portal (HubHud shows it). Locked planets say what to finish first,
-- the one that only waits for rocket fuel says how to get it.
-- Little 3D planets only live while they are on screen. While a model is missing its planet is a painted ball.
-- Lying, the side card stands beside the map. On a phone held upright it lies under it, with the invite row at the bottom.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SocialService = game:GetService("SocialService")

local Input = require(script.Parent.Parent.Input)
local Joining = require(script.Parent.Parent.Joining)
local State = require(script.Parent.Parent.State)
local UI = require(script.Parent.Parent.UI)
local Verdict = require(script.Parent.Parent.Verdict)
local Monsters = require(ReplicatedStorage.Shared.Monsters)
local Planets = require(ReplicatedStorage.Shared.Planets)
local Power = require(ReplicatedStorage.Shared.Power)
local Sectors = require(ReplicatedStorage.Shared.Sectors)
local Rigs = require(ReplicatedStorage.Shared.Rigs)
local Worlds = require(ReplicatedStorage.Shared.Worlds)

type Node = {
	x: number, -- the middle of the planet on the map
	button: TextButton,
	ball: Frame, -- the painted planet
	ring: Frame,
	lock: ImageLabel,
	title: TextLabel,
	line: TextLabel, -- what to beat first, under a locked planet
	stars: { ImageLabel },
	badge: (string?) -> (),
	danger: Verdict.Chip, -- only when the planet is more than you are ready for
	dots: { Frame }, -- the way here from the planet before
	view: ViewportFrame?,
}
type Portrait = { frame: Frame, set: (string?, boolean?) -> () }
type Card = { show: (number, any) -> (), fly: TextButton, join: TextButton }
type Box = { at: UDim2, size: UDim2 }

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local SPACE = Color3.fromHex("5A35B8")
local LATER = Color3.fromHex("8F6BE0") -- dots to planets that are still locked
local NO_STAR = Color3.fromRGB(74, 50, 112)
local DARK_GLOBE = Color3.fromRGB(62, 66, 104)

local MAP = Vector2.new(700, 418)
local EDGE = 8 -- the scroller's own border
local HEIGHT = 384 -- of the route
local STEP = 220 -- from one planet to the next
local FIRST = 130
local WIDTH = FIRST * 2 + STEP * (Worlds.COUNT - 1)
local PLANET = 124
local GLOBE = 188 -- a viewport this big shows a globe as big as the painted ball
local DOTS = { 0.36, 0.45, 0.55, 0.64 }
local STARS_IN_SKY = 140
local MOST_MONSTERS = 4 -- one row, the index has them all
local UPRIGHT_GAP = 8 -- upright: between the map, the card and the invite row
local FRIENDS_HIGH = 70 -- upright: the invite row

local function box(x: number, y: number, width: number, height: number): Box
	return { at = UDim2.fromOffset(x, y), size = UDim2.fromOffset(width, height) }
end

-- where everything stands in the side card, `text` = text sizes
local LYING = {
	high = 418,
	title = box(10, 6, 324, 42),
	number = box(16, 50, 180, 32),
	stars = { at = Vector2.new(216, 48), step = 38, size = 34 },
	monsters = { at = Vector2.new(20, 86), step = 82, size = 58 },
	final = { at = Vector2.new(20, 150), size = 58 },
	kind = box(92, 153, 238, 24),
	finalTitle = box(92, 177, 238, 30),
	mine = box(14, 216, 154, 62),
	asked = box(176, 216, 154, 62),
	caption = { y = 2, high = 20 }, -- in a power box, the number under it
	value = { y = 22, high = 38 },
	verdict = box(14, 284, 316, 38),
	fuel = box(14, 216, 316, 106), -- instead of the power boxes and the verdict
	fuelTitle = box(8, 5, 300, 26),
	tips = { at = Vector2.new(10, 33), step = 23, size = 22, wide = 270 },
	fly = box(14, 336, 316, 70),
	join = box(176, 336, 154, 70), -- beside it, both this wide
	word = { y = 1, high = 38 }, -- on the two buttons, a note under it
	note = { y = 38, high = 22 },
	over = box(196, 45, 136, 32),
	text = {
		title = 36,
		number = 26,
		kind = 22,
		finalTitle = 28,
		caption = 20,
		value = 42,
		verdict = 30,
		fuelTitle = 26,
		tip = 22,
		word = 46,
		note = 20,
		over = 20,
	},
}
local TALL: typeof(LYING) = {
	high = 530,
	title = box(10, 8, 640, 48),
	number = box(20, 71, 300, 44),
	stars = { at = Vector2.new(464, 67), step = 60, size = 52 },
	monsters = { at = Vector2.new(200, 208), step = 114, size = 100 },
	final = { at = Vector2.new(16, 138), size = 170 },
	kind = box(200, 138, 444, 30),
	finalTitle = box(200, 170, 444, 36),
	mine = box(16, 320, 160, 88),
	asked = box(186, 320, 160, 88),
	caption = { y = 6, high = 28 },
	value = { y = 34, high = 50 },
	verdict = box(356, 329, 288, 70),
	fuel = box(16, 314, 628, 98),
	fuelTitle = box(8, 4, 236, 90),
	tips = { at = Vector2.new(252, 5), step = 30, size = 28, wide = 332 },
	fly = box(16, 420, 628, 100),
	join = box(335, 420, 309, 100),
	word = { y = 4, high = 56 },
	note = { y = 60, high = 30 },
	over = box(436, 58, 208, 70),
	text = {
		title = 44,
		number = 34,
		kind = 26,
		finalTitle = 34,
		caption = 24,
		value = 52,
		verdict = 32,
		fuelTitle = 34,
		tip = 27,
		word = 56,
		note = 26,
		over = 30,
	},
}

local Play = { title = "GALAXY" }

-- Roblox decides whether this player may invite somebody here
function Play.canInvite(): boolean
	local ok, can = pcall(SocialService.CanSendGameInviteAsync, SocialService, Players.LocalPlayer)
	return ok and can
end

function Play.invite()
	local ok = Play.canInvite() and pcall(SocialService.PromptGameInvite, SocialService, Players.LocalPlayer)
	if not ok then
		UI.toast("INVITES ARE NOT AVAILABLE HERE", "bad")
	end
end

-- the band of a planet for this player. TEST POWER (admin) fits everywhere
local function bandOf(i: number, profile: any): Power.Band
	if Players.LocalPlayer:GetAttribute("TestPower") == true then
		return "ready"
	end
	local band = Power.band(Power.ofProfile(profile), Power.need(i))
	return if band == "danger" and Power.saved(profile, i) then "unsafe" else band
end

-- THE ROUTE -------------------------------------------------------------------------------------------------------

local function spot(i: number): Vector2
	return Vector2.new(FIRST + (i - 1) * STEP, 158 + math.sin(i * 1.3) * 68)
end

local function circle(props: { [string]: any }, children: { Instance }?): Frame
	local frame = UI.new("Frame", { AnchorPoint = CENTER, BorderSizePixel = 0 }, children)
	UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = frame })
	for key, value in props do
		frame[key] = value
	end
	return frame
end

-- a round planet with a shadow side and two craters, so it is clear without its model too
local function paintedBall(parent: Instance): Frame
	local ball = circle({ Name = "Ball", Position = UDim2.fromScale(0.5, 0.5), Size = UDim2.fromScale(1, 1), Parent = parent }, {
		UI.stroke(4),
		UI.new("UIGradient", { Rotation = 55, Color = ColorSequence.new(C.White, Color3.fromRGB(120, 115, 150)) }),
	})
	for _, crater in { { 0.32, 0.36, 0.26 }, { 0.64, 0.62, 0.2 }, { 0.62, 0.28, 0.12 } } do
		circle({
			Position = UDim2.fromScale(crater[1], crater[2]),
			Size = UDim2.fromScale(crater[3], crater[3]),
			BackgroundColor3 = Color3.new(0, 0, 0),
			BackgroundTransparency = 0.8,
			Parent = ball,
		})
	end
	return ball
end

local function buildDots(parent: Instance, i: number): { Frame }
	local dots = {}
	if i == 1 then
		return dots
	end
	local from, to = spot(i - 1), spot(i)
	for n, t in DOTS do
		local y = from.Y + (to.Y - from.Y) * (1 - math.cos(math.pi * t)) / 2
		dots[n] = circle({
			Name = "Dot",
			Position = UDim2.fromOffset(from.X + (to.X - from.X) * t, y),
			Size = UDim2.fromOffset(13, 13),
			Parent = parent,
		})
	end
	return dots
end

local function buildNode(parent: Instance, i: number): Node
	local world = Worlds.list[i]
	local at = spot(i)
	local dots = buildDots(parent, i)
	local button = UI.new("TextButton", {
		Name = world.id,
		Text = "",
		BackgroundTransparency = 1,
		AutoButtonColor = false,
		SelectionImageObject = UI.new("Frame", { BackgroundTransparency = 1 }), -- the ring shows it
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(at.X, at.Y),
		Size = UDim2.fromOffset(PLANET, PLANET),
		ZIndex = 2,
		Parent = parent,
	})
	local ring = circle({
		Name = "Ring",
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(PLANET + 22, PLANET + 22),
		BackgroundColor3 = C.Yellow,
		BackgroundTransparency = 0.75,
		Visible = false,
		ZIndex = 0,
		Parent = button,
	}, { UI.stroke(6, C.Yellow) })
	local ball = paintedBall(button)
	UI.pill({ Text = tostring(i), TextSize = 26, Position = UDim2.fromOffset(-6, -4), Size = UDim2.fromOffset(46, 34), ZIndex = 6, Parent = button })
	local function words(y: number, size: number, color: Color3): TextLabel
		return UI.label({
			TextSize = size,
			Role = "title",
			Color = color,
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 1, y),
			Size = UDim2.fromOffset(STEP - 12, 30),
			Parent = button,
		})
	end
	local stars = {}
	for n = 1, 3 do
		stars[n] = UI.icon("star", 32, {
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, (n - 2) * 36, 1, 40),
			Parent = button,
		})
	end
	return {
		x = at.X,
		button = button,
		ball = ball,
		ring = ring,
		lock = UI.icon("lock", 58, { AnchorPoint = CENTER, Position = UDim2.fromScale(0.5, 0.5), ZIndex = 6, Parent = button }),
		title = words(10, 26, C.White),
		line = words(38, 26, C.Soft),
		stars = stars,
		badge = UI.badge(button),
		danger = Verdict.chip(
			{ AnchorPoint = CENTER, Position = UDim2.new(0.5, 0, 1, -10), Size = UDim2.fromOffset(190, 30), ZIndex = 7, Parent = button },
			22
		),
		dots = dots,
		view = nil,
	}
end

local function paintNode(node: Node, i: number, profile: any)
	local world = Worlds.list[i]
	local open = i <= Planets.open(profile)
	local earned = profile.levels[tostring(i)] or 0
	node.ball.BackgroundColor3 = if open then world.color else UI.shade(world.color, 0.28)
	node.lock.Visible = not open
	local fuelling = Planets.fuelling(profile, i)
	node.title.Text = if open then world.title elseif fuelling then "ROCKET FUEL" else "FINISH"
	node.title.TextColor3 = if open then C.White else C.Soft
	node.line.Visible = not open
	node.line.Text = if fuelling then `{Planets.fuelShare(profile)}% FULL` elseif i > 1 then `{Worlds.list[i - 1].title} FIRST` else ""
	for n, star in node.stars do
		star.Visible = open
		star.ImageColor3 = if n <= earned then C.White else NO_STAR
	end
	for _, dot in node.dots do
		dot.BackgroundColor3 = if open then C.Yellow else LATER
	end
	node.badge(if open and earned == 0 then "NEW" else nil)
	local band = if open then bandOf(i, profile) else "ready"
	node.danger.frame.Visible = band ~= "ready"
	node.danger.set(band)
	if band == "danger" then
		node.lock.Visible = true
	end
	local view = node.view
	if view then
		view.ImageColor3 = if open then C.White else DARK_GLOBE
	end
end

local function buildSky(parent: Instance)
	local random = Random.new(25)
	for _ = 1, STARS_IN_SKY do
		local size = random:NextInteger(3, 6)
		circle({
			Name = "Star",
			Position = UDim2.fromOffset(random:NextInteger(0, WIDTH), random:NextInteger(0, HEIGHT)),
			Size = UDim2.fromOffset(size, size),
			BackgroundColor3 = C.Soft,
			BackgroundTransparency = random:NextNumber(0.2, 0.6),
			ZIndex = 0,
			Parent = parent,
		})
	end
end

-- THE SIDE CARD ---------------------------------------------------------------------------------------------------

local function buildPortrait(menu: any, parent: Instance, at: Vector2, size: number): Portrait
	local frame = UI.plate({
		Name = "Monster",
		Color = C.White,
		Position = UDim2.fromOffset(at.X, at.Y),
		Size = UDim2.fromOffset(size, size),
		Shadow = 4,
		Parent = parent,
	})
	local _, set = menu.model({ Position = UDim2.fromOffset(2, 2), Size = UDim2.fromOffset(size - 4, size - 4), Spin = false, Parent = frame })
	return { frame = frame, set = set }
end

-- HOW TO GET FUEL: every way there is (shared/Planets.refuel). Returns the box and what repaints it
local function buildFuel(parent: Instance, lay: typeof(LYING)): (Frame, (any) -> ())
	local plate = UI.panel({ Name = "Fuel", Position = lay.fuel.at, Size = lay.fuel.size, Cut = 10, Outline = 3, Shadow = 0, Parent = parent })
	UI.label({
		Text = "HOW TO GET FUEL",
		TextSize = lay.text.fuelTitle,
		Role = "title",
		Tone = "strong",
		Position = lay.fuelTitle.at,
		Size = lay.fuelTitle.size,
		Parent = plate,
	})
	local tips = lay.tips
	local function tip(n: number, icon: string, text: string): TextLabel
		local y = tips.at.Y + (n - 1) * tips.step
		UI.icon(icon, tips.size, { Position = UDim2.fromOffset(tips.at.X, y), Parent = plate })
		return UI.label({
			Text = text,
			TextSize = lay.text.tip,
			Role = "title",
			Dark = true,
			Align = "Left",
			Position = UDim2.fromOffset(tips.at.X + tips.size + 6, y),
			Size = UDim2.fromOffset(tips.wide, tips.size),
			Parent = plate,
		})
	end
	tip(1, "flame", "PLAY ANY PLANET, WIN OR LOSE")
	local longer = tip(2, "clock", "")
	tip(3, "person", "RUNS WITH FRIENDS COUNT TOO")
	return plate, function(profile: any)
		longer.Text = `LAST LONGER: UP TO {Planets.runShare(profile)}% A RUN`
	end
end

local function buildCard(menu: any, area: Frame, chosen: () -> number): Card
	local tall = menu.upright()
	local lay = if tall then TALL else LYING
	local card = UI.panel({
		Name = "Planet",
		Position = if tall then UDim2.fromOffset(0, area.Size.Y.Offset - FRIENDS_HIGH - UPRIGHT_GAP - lay.high) else UDim2.fromOffset(716, 0),
		Size = UDim2.fromOffset(if tall then area.Size.X.Offset else 344, lay.high),
		Parent = area,
	})
	local title = UI.label({ TextSize = lay.text.title, Role = "title", Position = lay.title.at, Size = lay.title.size, Parent = card })
	local number = UI.label({ TextSize = lay.text.number, Role = "title", Align = "Left", Position = lay.number.at, Size = lay.number.size, Parent = card })
	local stars = {}
	for n = 1, 3 do
		stars[n] = UI.icon("star", lay.stars.size, { Position = UDim2.fromOffset(lay.stars.at.X + (n - 1) * lay.stars.step, lay.stars.at.Y), Parent = card })
	end
	local portraits: { Portrait } = {}
	for n = 1, MOST_MONSTERS do
		portraits[n] = buildPortrait(menu, card, lay.monsters.at + Vector2.new((n - 1) * lay.monsters.step, 0), lay.monsters.size)
	end
	local final = buildPortrait(menu, card, lay.final.at, lay.final.size)
	local kind = UI.label({ TextSize = lay.text.kind, Role = "title", Align = "Left", Position = lay.kind.at, Size = lay.kind.size, Parent = card })
	local finalTitle =
		UI.label({ TextSize = lay.text.finalTitle, Role = "title", Align = "Left", Position = lay.finalTitle.at, Size = lay.finalTitle.size, Parent = card })
	-- YOUR POWER and NEEDS POWER side by side, the verdict under them
	local function powerBox(where: Box, caption: string): TextLabel
		local plate = UI.panel({
			Name = "Power",
			Position = where.at,
			Size = where.size,
			Cut = 10,
			Outline = 3,
			Shadow = 0,
			Parent = card,
		})
		local wide = where.size.X.Offset - 8
		UI.label({
			Text = caption,
			TextSize = lay.text.caption,
			Role = "title",
			Dark = true,
			Position = UDim2.fromOffset(4, lay.caption.y),
			Size = UDim2.fromOffset(wide, lay.caption.high),
			Parent = plate,
		})
		return UI.label({
			TextSize = lay.text.value,
			Role = "title",
			Dark = true,
			Position = UDim2.fromOffset(4, lay.value.y),
			Size = UDim2.fromOffset(wide, lay.value.high),
			Parent = plate,
		})
	end
	local mine = powerBox(lay.mine, "YOUR POWER")
	local asked = powerBox(lay.asked, "NEEDS POWER")
	local verdict = Verdict.chip({ Position = lay.verdict.at, Size = lay.verdict.size, Parent = card }, lay.text.verdict)
	local fuel, setFuel = buildFuel(card, lay)

	local fly, flyLabel
	local join, joinLabel
	local choice = false -- SOLO and JOIN side by side
	local locked = false
	local function go()
		local i = chosen()
		if locked then
			UI.sound("Error")
			UI.shake(fly)
			UI.toast(Power.refusal(Power.ofProfile(State.profile), i), "info")
			return
		end
		UI.sound("Click")
		local data = { level = i, solo = choice }
		menu.act({ button = fly, label = flyLabel, name = "PlaySolo", data = data, quiet = true, quick = true, done = menu.close })
	end
	fly, flyLabel = UI.button({
		Name = "Fly",
		Text = "GO!",
		Variant = "green",
		TextSize = lay.text.word,
		Position = lay.fly.at,
		Size = lay.fly.size,
		Sound = false, -- go() sounds: a locked planet answers with Error
		OnClick = go,
		Parent = card,
	})
	join, joinLabel = UI.button({
		Name = "Join",
		Text = "JOIN",
		Variant = "teal",
		TextSize = lay.text.word,
		Position = lay.join.at,
		Size = lay.join.size,
		Visible = false,
		OnClick = function()
			menu.act({ button = join, label = joinLabel, name = "Join", data = { level = chosen() }, quiet = true, quick = true, done = menu.close })
		end,
		Parent = card,
	})
	joinLabel.Position = UDim2.fromOffset(12, lay.word.y)
	joinLabel.Size = UDim2.new(1, -24, 0, lay.word.high)
	local help = UI.label({
		TextSize = lay.text.note,
		Role = "title",
		Dark = true,
		Position = UDim2.fromOffset(8, lay.note.y),
		Size = UDim2.fromOffset(lay.join.size.X.Offset - 16, lay.note.high),
		Parent = join,
	})
	help.TextTruncate = Enum.TextTruncate.AtEnd
	fly.NextSelectionRight = join
	join.NextSelectionLeft = fly
	-- only on a planet that was left halfway: where the stars are
	local over
	over = UI.button({
		Name = "StartOver",
		Text = "START OVER",
		Variant = "navy",
		TextSize = lay.text.over,
		Position = lay.over.at,
		Size = lay.over.size,
		OnClick = function()
			menu.act({ button = over, name = "StartOver", data = { level = chosen() }, quiet = true })
		end,
		Parent = card,
	})
	local solo = UI.label({
		Text = "PLAY SOLO",
		TextSize = lay.text.note,
		Role = "title",
		Dark = true,
		Position = UDim2.fromOffset(12, lay.note.y),
		Size = UDim2.new(1, -24, 0, lay.note.high),
		Parent = fly,
	})

	local function show(i: number, profile: any)
		local level = Worlds.level(i)
		local open = i <= Planets.open(profile)
		local earned = profile.levels[tostring(i)] or 0
		local plate = if open then UI.plateColor(level.color) else (UI.themeOf(card) :: UI.Theme).off
		title.Text = level.title
		number.Text = `PLANET {i}`
		local save = if open and profile.saves then profile.saves[tostring(i)] else nil
		-- never where starting over would lock the planet and lose the save
		over.Visible = save ~= nil and Power.allowed(Power.ofProfile(profile), i)
		for n, star in stars do
			star.ImageColor3 = if n <= earned then C.White else NO_STAR
			star.Visible = not over.Visible -- the button needs the room
		end
		local names = table.clone(level.regulars) -- the big ones come last
		table.move(level.elites, 1, #level.elites, #names + 1, names)
		for n, portrait in portraits do
			local name = names[n]
			portrait.frame.Visible = name ~= nil
			portrait.frame.BackgroundColor3 = plate
			portrait.set(name, name ~= nil and not profile.index[name])
		end
		final.frame.BackgroundColor3 = plate
		final.set(level.final, not open)
		kind.Text = if level.finalIsBoss then "BIG BOSS" else "FINAL MONSTER"
		kind.TextColor3 = UI.tone(kind, if level.finalIsBoss then "bad" else "strong")
		finalTitle.Text = if open then Monsters.byName[level.final].title else "???"
		local have, need = Power.ofProfile(profile), Power.need(i)
		local band = bandOf(i, profile)
		locked = open and band == "danger"
		mine.Text = UI.number(have)
		asked.Text = UI.number(need)
		verdict.set(band)
		local fuelling = Planets.fuelling(profile, i)
		fuel.Visible = fuelling
		setFuel(profile)
		for _, gui in { mine.Parent, asked.Parent, verdict.frame } :: { any } do
			gui.Visible = not fuelling
		end
		flyLabel.Position = UDim2.fromOffset(12, if open then lay.word.y else 0)
		flyLabel.Size = if open then UDim2.new(1, -24, 0, lay.word.high) else UDim2.new(1, -24, 1, 0)
		solo.Text = if locked
			then "PERKS, GUNS AND HEROES HELP"
			elseif save then `SECTOR {Sectors.shown(i, save.sector)} OF {Sectors.count(i)}, SAVED`
			else "PLAY SOLO"
		flyLabel.Text = if locked
			then `GET {UI.number(Power.missing(have, i))} MORE POWER`
			elseif save then "CONTINUE"
			elseif open then "GO!"
			else Planets.need(i, profile)
		solo.Visible = open
		-- somebody with room is on it: two equal buttons
		local game = Joining.pick(i)
		choice = game ~= nil
		join.Visible = choice
		fly.Size = if choice then lay.join.size else lay.fly.size
		if game then
			help.Text = `HELP {string.upper(game.name)}`
			flyLabel.Text = if open then "SOLO" else "LOCKED"
			flyLabel.Position = UDim2.fromOffset(12, lay.word.y)
			flyLabel.Size = UDim2.new(1, -24, 0, lay.word.high)
			solo.Visible = true
			solo.Text = if locked then "NEED POWER" elseif save then `SECTOR {Sectors.shown(i, save.sector)}` elseif open then "ON YOUR OWN" else ""
		end
		UI.setVariant(fly, if locked then "gray" else "green")
		UI.setEnabled(fly, open)
	end
	return { show = show, fly = fly, join = join }
end

-- lying: in the free strip beside the window's title. Upright: a row of its own under the card
local function buildFriends(menu: any, area: Frame)
	local tall = menu.upright()
	local y = if tall then area.Size.Y.Offset - FRIENDS_HIGH else -54
	local icon = if tall then box(8, y + 7, 56, 56) else box(286, y, 40, 40)
	local words = if tall then box(76, y, 380, FRIENDS_HIGH) else box(332, y, 276, 42)
	local invite = if tall then box(area.Size.X.Offset - 188, y, 188, FRIENDS_HIGH) else box(614, y - 1, 126, 44)
	UI.icon("person", icon.size.X.Offset, { Position = icon.at, Parent = area })
	UI.label({
		Text = "FRIENDS? USE THE PINK PAD!",
		TextSize = if tall then 32 else 26,
		Role = "title",
		Align = "Left",
		Position = words.at,
		Size = words.size,
		Parent = area,
	})
	UI.button({
		Name = "Invite",
		Text = "INVITE",
		Variant = "teal",
		TextSize = if tall then 38 else 28,
		Position = invite.at,
		Size = invite.size,
		OnClick = function()
			task.spawn(Play.invite)
		end,
		Parent = area,
	})
end

-- THE PAGE --------------------------------------------------------------------------------------------------------

function Play.build(menu: any, area: Frame): any
	local profile: any = nil
	local chosen = 0
	local nodes: { Node } = {}

	-- upright the map gets what the card and the invite row leave over
	local mapSize = if menu.upright() then Vector2.new(area.Size.X.Offset, area.Size.Y.Offset - TALL.high - FRIENDS_HIGH - UPRIGHT_GAP * 2) else MAP
	local map = UI.panel({ Name = "Map", Size = UDim2.fromOffset(mapSize.X, mapSize.Y), Color = SPACE, Theme = "Space", Parent = area })
	local scroller = UI.scroller({ Name = "Route", Direction = "X", Size = UDim2.fromScale(1, 1), Parent = map })
	local route = UI.new("Frame", { Name = "Planets", Size = UDim2.fromOffset(WIDTH, HEIGHT), BackgroundTransparency = 1, Parent = scroller })
	local card = buildCard(menu, area, function()
		return chosen
	end)
	buildFriends(menu, area)
	buildSky(route)

	-- screen pixels per map pixel, also right while the window still pops in
	local function pixels(): number
		return math.max(map.AbsoluteSize.X / mapSize.X, 0.01)
	end

	local function goTo(i: number, smooth: boolean)
		local k = pixels()
		local most = math.max(WIDTH + EDGE * 3 - mapSize.X, 0)
		local target = Vector2.new(math.clamp(nodes[i].x + EDGE - mapSize.X / 2, 0, most) * k, 0)
		if smooth then
			UI.tween(scroller, 0.3, { CanvasPosition = target })
		else
			scroller.CanvasPosition = target
		end
	end

	local function dropGlobe(node: Node)
		local view = node.view
		if view then
			node.view = nil
			node.ball.Visible = true
			view:Destroy()
		end
	end

	local function addGlobe(node: Node, i: number)
		local view, set = menu.model({
			AnchorPoint = CENTER,
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(GLOBE, GLOBE),
			ZIndex = 2,
			Parent = node.button,
		})
		node.view = view
		view.ChildAdded:Connect(function(child)
			if child:IsA("Model") and node.view == view then
				node.ball.Visible = false
			end
		end)
		set(`Globe{Worlds.list[i].id}`)
		view.ImageColor3 = if i <= Planets.open(profile) then C.White else DARK_GLOBE
	end

	-- phones draw locked planets as painted balls, that saves half of the 3D pictures
	local function refreshGlobes()
		if not profile then
			return
		end
		local left = scroller.CanvasPosition.X / pixels()
		local reach = GLOBE / 2
		for i, node in nodes do
			local seen = node.x > left - reach and node.x < left + mapSize.X + reach
			local wanted = seen and Rigs.models[`Globe{Worlds.list[i].id}`] ~= nil and (i <= Planets.open(profile) or Input.mode() ~= "Touch")
			if wanted and not node.view then
				addGlobe(node, i)
			elseif not wanted and node.view then
				dropGlobe(node)
			end
		end
	end

	local function choose(i: number)
		if chosen ~= i then
			if nodes[chosen] then
				nodes[chosen].ring.Visible = false
			end
			chosen = i
			nodes[i].ring.Visible = true
			card.fly.NextSelectionLeft = nodes[i].button
		end
		if profile then
			card.show(i, profile)
		end
	end

	for i in Worlds.list do
		local node = buildNode(route, i)
		nodes[i] = node
		local pressedAt = 0
		node.button.MouseButton1Down:Connect(function()
			pressedAt = scroller.CanvasPosition.X
		end)
		node.button.Activated:Connect(function()
			local pad = Input.mode() == "Gamepad" -- the cursor never drags
			if not pad and math.abs(scroller.CanvasPosition.X - pressedAt) >= 8 then
				return -- the map was dragged
			end
			local open = profile ~= nil and i <= Planets.open(profile)
			UI.sound(if open then "Tab" else "Error")
			if not open then
				UI.shake(node.button)
			end
			choose(i)
			goTo(i, true)
		end)
		node.button.SelectionGained:Connect(function()
			UI.sound("Hover")
			choose(i)
			goTo(i, true)
		end)
	end
	for i, node in nodes do
		node.button.NextSelectionLeft = if i > 1 then nodes[i - 1].button else node.button
		node.button.NextSelectionRight = if nodes[i + 1] then nodes[i + 1].button else card.fly
		node.button.NextSelectionDown = card.fly
	end

	scroller:GetPropertyChangedSignal("CanvasPosition"):Connect(refreshGlobes)
	map:GetPropertyChangedSignal("AbsoluteSize"):Connect(function() -- the window pops in, or the screen changed
		if chosen > 0 then
			goTo(chosen, false)
			refreshGlobes()
		end
	end)

	return {
		first = card.fly,
		shoulder = function(direction: number)
			local i = math.clamp(chosen + direction, 1, Worlds.COUNT)
			choose(i)
			goTo(i, true)
		end,
		refresh = function(new: any)
			local before = if profile then Planets.open(profile) else 0
			profile = new
			for i, node in nodes do
				paintNode(node, i, new)
			end
			if before ~= Planets.open(new) then -- just opened, or a new planet arrived
				local front = Planets.next(new)
				choose(front)
				goTo(front, false)
				task.delay(0.4, function() -- in case the map had no size yet
					if scroller.Parent and chosen == front and scroller.CanvasPosition.X < 1 then
						goTo(front, false)
					end
				end)
			else
				choose(chosen)
			end
			refreshGlobes()
		end,
	}
end

return Play
