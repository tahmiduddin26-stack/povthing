--!strict
-- The STYLE part of the HEROES page: trails and kill effects for coins. The stage plays the chosen one all the time,
-- in flat pictures: particles do not show inside a ViewportFrame.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local UI = require(script.Parent.Parent.UI)

local CONFIRM = 3 -- seconds in which the second tap buys
local BITS = 22
local VICTIM = "Blorbit"
local HERO_AT = Vector2.new(230, 138)
local MIDDLE = Vector2.new(182, 148)
local WAIT, CYCLE = 0.8, 1.9 -- the monster bursts, and is back
local STUD = 26 -- pixels
local CENTER = Vector2.new(0.5, 0.5)
local assets = GameConfig.Assets :: { [string]: string }

type Bit = { image: ImageLabel, at: Vector2, speed: Vector2, fall: number, born: number, life: number, size: number }

local Style = {}

local function wornId(style: Extras.Style, profile: any): string
	return if style.kind == "trail" then profile.trail else profile.burst
end

local function statusOf(style: Extras.Style, profile: any): string
	if wornId(style, profile) == style.id then
		return "ON"
	elseif profile.styles[style.id] then
		return "YOURS"
	elseif style.prize then
		return `DAY {style.prize} ONLY`
	end
	return `{UI.number(style.coins)} COINS`
end

-- the little film on the stage. Returns what to show, and the hero to show it with
local function buildFilm(menu: any, stage: Frame): ((Extras.Style) -> (), (string) -> ())
	local view = UI.new("Frame", {
		Name = "Film",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, menu.STAGE_AT.Y),
		Size = UDim2.fromOffset(menu.STAGE_SIZE.X, menu.STAGE_SIZE.Y),
		BackgroundTransparency = 1,
		ClipsDescendants = true,
		ZIndex = 2,
		Parent = stage,
	})
	local colors = UI.new("UIGradient", { Transparency = NumberSequence.new(1, 0.1) })
	local ribbon = UI.new("Frame", {
		Name = "Ribbon",
		AnchorPoint = Vector2.new(1, 0.5),
		BackgroundColor3 = Color3.new(1, 1, 1),
		BorderSizePixel = 0,
		ZIndex = 2,
		Parent = view,
	}, { colors })
	-- upright it grows with the stage
	UI.new("UIScale", { Scale = math.min(if menu.upright() then 1.5 else 1, (stage.Size.Y.Offset - menu.STAGE_AT.Y - 58) / menu.STAGE_SIZE.Y), Parent = view })
	local heroView, setHero = menu.model({
		AnchorPoint = CENTER,
		Size = UDim2.fromOffset(210, 230),
		Spin = false,
		Yaw = math.pi / 2 + 0.55, -- runs to the right
		Pitch = 0.2,
		ZIndex = 4,
		Parent = view,
	})
	local victim, setVictim = menu.model({ AnchorPoint = CENTER, Size = UDim2.fromOffset(170, 170), Spin = false, ZIndex = 4, Parent = view })
	setVictim(VICTIM)
	local bits: { Bit } = {}
	for i = 1, BITS do
		local image = UI.new("ImageLabel", {
			Name = "Bit",
			AnchorPoint = CENTER,
			BackgroundTransparency = 1,
			ScaleType = Enum.ScaleType.Fit,
			Visible = false,
			ZIndex = 3, -- behind the hero
			Parent = view,
		})
		bits[i] = { image = image, at = MIDDLE, speed = Vector2.zero, fall = 0, born = 0, life = 0, size = 0 }
	end

	local style: Extras.Style? = nil
	local since, debt, turn = 0, 0, 0
	local burst = false
	local rng = Random.new()

	local function throw(at: Vector2, speed: Vector2, fall: number, life: number, size: number)
		local s = style :: Extras.Style
		turn = turn % BITS + 1
		local bit = bits[turn]
		bit.at, bit.speed, bit.fall, bit.life, bit.size, bit.born = at, speed, fall, life, size, os.clock()
		bit.image.ImageColor3 = s.colors[rng:NextInteger(1, #s.colors)]
		bit.image.Rotation = rng:NextNumber(-30, 30)
		bit.image.Visible = true
	end

	local function stepTrail(s: Extras.Style, dt: number, now: number)
		local bob = math.abs(math.sin(now * 11)) * 12
		heroView.Position = UDim2.fromOffset(HERO_AT.X, HERO_AT.Y - bob)
		ribbon.Position = UDim2.fromOffset(HERO_AT.X, HERO_AT.Y - bob * 0.5)
		debt += dt * (s.bits or 8) * 1.4
		while debt >= 1 do
			debt -= 1
			local from = HERO_AT + Vector2.new(-20, rng:NextNumber(-34, 40))
			throw(from, Vector2.new(-rng:NextNumber(190, 270), rng:NextNumber(-20, 20)), (s.fall or 0) * 5, 0.95, (s.bitSize or 1) * STUD * 1.3)
		end
	end

	local function stepBurst()
		if since < WAIT then
			victim.Visible = true
			victim.Position = UDim2.fromOffset(MIDDLE.X, MIDDLE.Y - math.abs(math.sin(since * 8)) * 10)
		elseif not burst then
			burst = true
			victim.Visible = false
			for i = 1, 16 do
				local angle = i / 16 * math.pi * 2 + rng:NextNumber(-0.2, 0.2)
				local speed = rng:NextNumber(150, 330)
				throw(MIDDLE, Vector2.new(math.cos(angle) * speed, math.sin(angle) * speed - 110), 420, rng:NextNumber(0.6, 0.95), rng:NextNumber(30, 54))
			end
		elseif since > CYCLE then
			since, burst = 0, false
		end
	end

	local stepper = RunService.Heartbeat:Connect(function(dt)
		local s, now = style, os.clock()
		if not s then
			return
		end
		since += dt
		if s.kind == "trail" then
			stepTrail(s, math.min(dt, 0.1), now)
		else
			stepBurst()
		end
		for _, bit in bits do
			if bit.image.Visible then
				local age = now - bit.born
				if age >= bit.life then
					bit.image.Visible = false
				else
					local at = bit.at + bit.speed * age + Vector2.new(0, bit.fall * age * age / 2)
					local size = bit.size * (1 - (age / bit.life) ^ 2)
					bit.image.Position = UDim2.fromOffset(at.X, at.Y)
					bit.image.Size = UDim2.fromOffset(size, size)
				end
			end
		end
	end)
	view.Destroying:Once(function()
		stepper:Disconnect()
	end)

	local function show(new: Extras.Style)
		style = new
		since, debt, burst = 0, 0, false
		local trail = new.kind == "trail"
		heroView.Visible, ribbon.Visible, victim.Visible = trail, trail, not trail
		for _, bit in bits do
			bit.image.Visible = false
			bit.image.Image = assets[new.texture]
		end
		if trail then
			local points = {}
			for i, color in new.colors do -- the first colour is the one next to the hero, on the right
				points[#new.colors - i + 1] = ColorSequenceKeypoint.new(1 - (i - 1) / (#new.colors - 1), color)
			end
			colors.Color = ColorSequence.new(points)
			ribbon.Size = UDim2.fromOffset(HERO_AT.X, (new.width or 1.5) * STUD)
		end
	end
	return show, setHero
end

local function buildWorn(side: Frame, x: number, y: number, wide: number, heading: string, color: Color3, headingSize: number): TextLabel
	local panel = UI.panel({ Name = heading, Color = color, Position = UDim2.fromOffset(x, y), Size = UDim2.fromOffset(wide, 80), Parent = side })
	UI.label({
		Text = heading,
		TextSize = headingSize,
		Tone = "soft",
		Position = UDim2.fromOffset(12, 8),
		Size = UDim2.fromOffset(wide - 24, 22),
		Parent = panel,
	})
	return UI.label({
		TextSize = 30,
		Role = "title",
		Tone = "strong",
		Position = UDim2.fromOffset(12, 32),
		Size = UDim2.fromOffset(wide - 24, 38),
		Parent = panel,
	})
end

function Style.build(menu: any, area: Frame): any
	local profile: any = nil
	local chosen = Extras.styles[1]
	local sure = 0 -- until then a second tap buys
	local film: ((Extras.Style) -> ())? = nil
	local paint: () -> ()

	local show = menu.showcase(area, Extras.styles, function(id: string)
		chosen = Extras.styleById[id]
		sure = 0
		if film then
			film(chosen)
		end
		if profile then
			paint()
		end
	end, { strip = 84 })
	local setHero: (string) -> ()
	film, setHero = buildFilm(menu, show.stage)
	local tall: boolean = menu.upright()
	local side: Frame, deal: Frame = show.side, show.deal
	local foot = UI.label({ TextSize = 28, Role = "title", Size = UDim2.fromOffset(372, 40), Parent = show.foot })
	local theme = UI.themeOf(area) :: UI.Theme
	local wide = side.Size.X.Offset - 8 -- of everything in it
	local half = (wide - 10) / 2
	local headingSize = if tall then 18 else 17
	-- upright side by side
	local trail = buildWorn(side, 4, 0, if tall then half else wide, "YOUR TRAIL", theme.card, headingSize)
	local burst =
		buildWorn(side, if tall then 14 + half else 4, if tall then 0 else 94, if tall then half else wide, "YOUR KILL EFFECT", theme.card2, headingSize)
	local looks = "JUST FOR LOOKS. ONE OF EACH AT A TIME"
	if not tall then
		UI.label({ Text = looks, TextSize = 18, Position = UDim2.fromOffset(4, 188), Size = UDim2.fromOffset(wide, 26), Parent = side })
	end
	local missing = UI.label({ TextSize = 20, Position = UDim2.fromOffset(4, if tall then 4 else 290), Size = UDim2.fromOffset(wide, 28), Parent = deal })

	local main: any
	local function buy()
		if os.clock() < sure then
			sure = 0
			menu.act({ button = main.button, label = main.label, name = "BuyStyle", data = { id = chosen.id }, sound = "Purchase" })
			return
		end
		sure = os.clock() + CONFIRM
		local mine = sure
		main.set("TAP AGAIN TO BUY", "coin", true, "orange")
		task.delay(CONFIRM, function()
			if sure == mine and main.button.Parent then
				sure = 0
				paint()
			end
		end)
	end
	main = menu.priceButton({
		Name = "Main",
		TextSize = 40,
		Position = UDim2.fromOffset(4, if tall then 40 else 330),
		Size = UDim2.fromOffset(wide, if tall then 88 else 84),
		OnClick = function()
			if profile.styles[chosen.id] then
				local on = wornId(chosen, profile) ~= chosen.id
				menu.act({
					button = main.button,
					label = main.label,
					name = "WearStyle",
					data = { id = chosen.id, on = on },
					sound = if on then "CardPick" else "Close",
				})
			else
				buy()
			end
		end,
		Parent = deal,
	})

	function paint()
		local short = chosen.coins - profile.coins
		local owned = profile.styles[chosen.id] == true
		local on = Extras.styleById[profile.trail]
		trail.Text = if on then on.title else "NONE"
		on = Extras.styleById[profile.burst]
		burst.Text = if on then on.title else "NORMAL GOO"
		foot.Text = if chosen.kind == "trail" then "TRAIL" else "KILL EFFECT"
		missing.Text = if not owned and chosen.prize
			then "CLAIM YOUR REWARD EVERY DAY"
			elseif not owned and short > 0 then `NEED {UI.number(short)} MORE COINS`
			elseif tall then looks
			else ""
		if wornId(chosen, profile) == chosen.id then
			main.set("TAKE OFF", nil, true, "plain")
		elseif owned then
			main.set("EQUIP", nil, true, "teal")
		elseif chosen.prize then
			main.set(`DAY {chosen.prize} REWARD`, "gift", false, "yellow")
		else
			main.set(`BUY {UI.number(chosen.coins)}`, "coin", short <= 0, "yellow")
		end
	end

	return {
		first = main.button,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			sure = 0
			setHero(new.hero)
			for _, style in Extras.styles do
				local kind = if style.kind == "trail" then "TRAIL" else "KILLS"
				local words = statusOf(style, new)
				show.status(style.id, if tall then words else `{kind}: {words}`, wornId(style, new) == style.id, kind)
			end
			if opening then
				show.pick(if new.trail ~= "" then new.trail elseif new.burst ~= "" then new.burst else Extras.styles[1].id)
			else
				paint()
			end
		end,
	}
end

return Style
