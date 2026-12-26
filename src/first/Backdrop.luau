--!strict
-- The loading picture: evening sky with planets, the goo sea (Sea), the name of the game and the goo at the front that also wipes it away.
-- Needs nothing but itself: no uploads, no shared code. So it stands in the very first frame. client/Title fills in the rest.
--
-- Backdrop.start()                       builds it once and shows it
-- Backdrop.show(ribbon, word, color)     the same picture with other words and goo, there at once
-- Backdrop.land(shake)                   the splat and the big word are there, the hit of the opening
-- Backdrop.leave(way, onBeat)            goo rises over everything, then drains away. onBeat("cover" | "drain" | "gone")
-- Backdrop.controls, Backdrop.fx, Backdrop.splat      layers for the bar and the effects, and where the word lands
-- Backdrop.planets                         the flat planets, to be covered by the real ones
--
-- The way out is worked out from the clock, and a second timer ends it even when nothing is drawn any more.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local TextService = game:GetService("TextService")
local UserInputService = game:GetService("UserInputService")

local Screen = require(script.Parent.Screen)
local Sea = require(script.Parent.Sea)

type Way = { lead: number, up: number, stay: number, down: number } -- seconds
type Rim = { holder: Frame, lumps: { { back: Frame, face: Frame, x: number, y: number, phase: number, ahead: number } }, faces: { Frame }, ahead: number }
type Eye = { ball: Frame, pupil: Frame, size: number, late: number }

local hex = Color3.fromHex
local WHITE, INK = Color3.new(1, 1, 1), hex("170A26")
local CENTER = Vector2.new(0.5, 0.5)
local GOO = hex("63DE3A")
local HOT, HOT_LIGHT = hex("FF5A1F"), hex("FF9A4D")
local FRONT = 106 -- how high the front goo stands, the bar and the tip lie on it
local WORD_WIDTH, WORD_WIDTH_UPRIGHT, WORD_SCALE = 760, 480, 1.75 -- the big word: at most so wide, letters at most so big
local PATIENCE = 6 -- seconds. Nobody took over: the word lands alone
local WORD_Y, WORD_Y_UPRIGHT = 180, 340
local EYES_X, EYES_X_UPRIGHT = 470, 210 -- the pairs in the front goo

-- place across the screen, down, size, colour, and the model that belongs there
local PLANETS = {
	{ 0.075, 118, 132, "FF8FC4", "GlobeCandy" },
	{ 0.93, 96, 100, "7FDCFF", "GlobeDocks" },
	{ 0.185, 40, 48, "7BE05A", "GlobeGardens" },
	{ 0.825, 38, 44, "FF7A2E", "GlobeMolten" },
}

local Backdrop = {}
Backdrop.WAYS = {
	enter = { lead = 0.42, up = 0.32, stay = 0.1, down = 0.55 }, -- the hero jumps out first
	quick = { lead = 0, up = 0.16, stay = 0.05, down = 0.4 }, -- the fight is waiting
}
Backdrop.goo = GOO
Backdrop.stepped = {} :: { (number) -> () } -- run every frame while the picture is up

local rng = Random.new(11)
local gui: ScreenGui
local scale: UIScale
local stage: Frame
local upright = false
local bigWord = ""
local ribbon: Frame
local ribbonWord: TextLabel
local splat: Frame
local splatScale: UIScale
local drips: { Frame } = {}
local word: Frame
local rims: { Rim } = {}
local eyes: { Eye } = {}
local rays: ImageLabel
local connection: RBXScriptConnection? = nil
local opened = 0
local landed: number? = nil
local leaving: number? = nil
local way: Way = Backdrop.WAYS.enter
local onBeat: ((string) -> ())? = nil
local covered, draining = false, false
local round = 0 -- counts every show and every leave

local function new(class: string, props: { [string]: any }): any
	local inst = Instance.new(class) :: any
	for key, value in props do
		if key ~= "Parent" then
			inst[key] = value
		end
	end
	inst.Parent = props.Parent
	return inst
end

local function shade(color: Color3, k: number): Color3
	if k > 1 then
		return color:Lerp(WHITE, k - 1)
	end
	local hue, saturation, value = color:ToHSV()
	return Color3.fromHSV(hue, math.min(saturation * (1.25 - 0.25 * k), 1), value * k) -- deeper, never gray
end

local function layer(name: string, z: number, parent: Instance): Frame
	return new("Frame", { Name = name, Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, ZIndex = z, Parent = parent })
end

local function blob(parent: Instance, color: Color3, at: UDim2, w: number, h: number, z: number): Frame
	local f = new("Frame", {
		Name = "Goo",
		AnchorPoint = CENTER,
		Position = at,
		Size = UDim2.fromOffset(w, h),
		BackgroundColor3 = color,
		BorderSizePixel = 0,
		ZIndex = z,
		Parent = parent,
	})
	new("UICorner", { CornerRadius = UDim.new(0.5, 0), Parent = f })
	return f
end

local function outline(parent: Instance, thickness: number)
	new("UIStroke", { Thickness = thickness, Color = INK, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = parent })
end

-- the same sizes as client/UI: laid out for 1280 x 720, a little bigger on touch screens
local function isUpright(): boolean
	local view = gui.AbsoluteSize -- the camera hears about a turned phone later
	return view.Y > view.X and Screen.handheld()
end

local function rescale()
	local view = gui.AbsoluteSize
	local s = if isUpright() then math.min(view.X / 720, view.Y / 1280) else math.min(view.X / 1280, view.Y / 720)
	if UserInputService.PreferredInput == Enum.PreferredInput.Touch then
		s *= 1.1
	end
	scale.Scale = math.clamp(s, 0.45, 1.35)
end

local function height(): number
	return gui.AbsoluteSize.Y / scale.Scale
end

-- BUILDING ----------------------------------------------------------------------------------------------------------

local function buildSky(): { Frame }
	local sky = layer("Sky", 1, stage)
	sky.BackgroundTransparency = 0
	sky.BorderSizePixel = 0
	sky.BackgroundColor3 = WHITE
	new("UIGradient", {
		Rotation = 90,
		Color = ColorSequence.new({
			ColorSequenceKeypoint.new(0, hex("1B0B45")),
			ColorSequenceKeypoint.new(0.16, hex("4B1C96")),
			ColorSequenceKeypoint.new(0.3, hex("E0408F")),
			ColorSequenceKeypoint.new(0.36, hex("FF9A5C")),
			ColorSequenceKeypoint.new(1, hex("FF9A5C")),
		}),
		Parent = sky,
	})
	rays = new("ImageLabel", {
		Name = "Rays",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0, WORD_Y),
		Size = UDim2.fromOffset(1900, 1900),
		BackgroundTransparency = 1,
		Image = "rbxassetid://137747806317271", -- Icons.Sunburst. Comes when it comes, nothing waits for it
		ImageColor3 = hex("FFD9F0"),
		ImageTransparency = 0.78,
		ZIndex = 2,
		Parent = sky,
	})
	for _ = 1, 22 do
		local size = rng:NextNumber(3, 7)
		blob(sky, hex("FFF3D0"), UDim2.new(rng:NextNumber(0.02, 0.98), 0, 0, rng:NextNumber(8, 150)), size, size, 2)
	end
	local planets = {}
	for i, p in PLANETS do
		local size = p[3] :: number
		local planet = blob(sky, hex(p[4] :: string), UDim2.new(p[1] :: number, 0, 0, p[2] :: number), size, size, 3)
		planet.Name = p[5] :: string
		outline(planet, 4)
		new("UIGradient", { -- a hard shadow on one side
			Rotation = 35,
			Color = ColorSequence.new({
				ColorSequenceKeypoint.new(0, WHITE),
				ColorSequenceKeypoint.new(0.6, WHITE),
				ColorSequenceKeypoint.new(0.601, hex("A58FC8")),
				ColorSequenceKeypoint.new(1, hex("A58FC8")),
			}),
			Parent = planet,
		})
		planets[i] = planet
	end
	return planets
end

local function buildEye(parent: Instance, at: UDim2, size: number, z: number): Eye
	local ballFrame = blob(parent, WHITE, at, size, size, z)
	outline(ballFrame, math.max(size * 0.12, 4))
	local pupil = blob(ballFrame, INK, UDim2.fromScale(0.5, 0.5), size * 0.46, size * 0.46, 2)
	blob(pupil, WHITE, UDim2.fromScale(0.68, 0.3), size * 0.14, size * 0.14, 3)
	return { ball = ballFrame, pupil = pupil, size = size, late = rng:NextNumber(0, 3) }
end

-- a row of lumps with a body under it. All dark edges lie under all faces, so it reads as one mass
local function buildRim(z: number, step: number, ahead: number): Rim
	local holder = layer("Rim", z, stage)
	local rim: Rim = { holder = holder, lumps = {}, faces = {}, ahead = ahead }
	local body = new("Frame", {
		Name = "Body",
		Position = UDim2.fromOffset(-20, 62),
		Size = UDim2.new(1, 40, 1, 420),
		BorderSizePixel = 0,
		ZIndex = 2,
		Parent = holder,
	})
	table.insert(rim.faces, body)
	local count = math.ceil(1900 / step)
	for i = 0, count do
		local x = (i - count / 2) * step
		local d = step * rng:NextNumber(1.35, 1.75)
		local y = 60 - rng:NextNumber(-8, 26)
		local at = UDim2.new(0.5, x, 0, y)
		local face = blob(holder, WHITE, at, d, d, 2)
		local back = blob(holder, INK, at, d + 14, d + 14, 1)
		table.insert(rim.faces, face)
		table.insert(rim.lumps, { back = back, face = face, x = x, y = y, phase = rng:NextNumber(0, 6), ahead = rng:NextNumber(0, 85) })
	end
	return rim
end

local function buildSplat()
	splat = new("Frame", {
		Name = "Splat",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0, WORD_Y),
		Size = UDim2.fromOffset(100, 100),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 12,
		Parent = stage,
	})
	splatScale = new("UIScale", { Name = "Pop", Parent = splat })
	word = new("Frame", {
		Name = "Word",
		AnchorPoint = CENTER,
		Position = splat.Position,
		Size = UDim2.fromOffset(100, 100),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 13,
		Parent = stage,
	})
end

-- the goo behind the word, as wide as the word needs
local function pourSplat(width: number)
	for _, child in splat:GetChildren() do
		if child:IsA("Frame") then
			child:Destroy()
		end
	end
	table.clear(drips)
	local function lump(x: number, y: number, w: number, h: number)
		local at = UDim2.new(0.5, x, 0.5, y)
		blob(splat, INK, at, w + 16, h + 16, 1)
		blob(splat, HOT, at, w, h, 2)
	end
	local half = width / 2
	lump(0, 0, width + 90, 176)
	local count = math.max(math.floor(width / 95), 4)
	for i = 0, count do
		local x = (i / count * 2 - 1) * half
		local d = rng:NextNumber(84, 128)
		lump(x, (if i % 2 == 0 then -1 else 1) * rng:NextNumber(48, 64), d, d)
	end
	for _, side in { -1, 1 } do
		lump(side * (half + 62), rng:NextNumber(-26, 26), 74, 74)
		lump(side * (half + 112), rng:NextNumber(-34, 34), 26, 26)
	end
	for i, x in { -0.72, -0.3, 0.2, 0.66 } do -- they get longer once the word is there
		local w = 26 + 7 * (i % 3)
		for z, grow in { 14, 0 } do
			local drip = blob(splat, if z == 1 then INK else HOT, UDim2.new(0.5, x * half, 0.5, 60), w + grow, 40 + grow, z)
			drip.AnchorPoint = Vector2.new(0.5, 0)
			drip:SetAttribute("Long", 50 + 22 * (i % 2) + 7 * i + grow)
			drip:SetAttribute("Late", 0.1 + 0.07 * i)
			table.insert(drips, drip)
		end
	end
	local shine = blob(splat, HOT_LIGHT, UDim2.new(0.5, -half * 0.72, 0.5, -70), 120, 16, 3)
	shine.Rotation = -4
end

-- big letters, each a little out of line. They stand still: only the goo behind them moves
local function setWord(text: string)
	bigWord = text
	for _, child in word:GetChildren() do
		child:Destroy()
	end
	table.clear(eyes)
	local widths, total = {}, 0
	for i = 1, #text do
		local wide = TextService:GetTextSize(string.sub(text, i, i), 100, Enum.Font.Bangers, Vector2.new(1000, 1000)).X
		widths[i] = wide + 3
		total += wide + 3
	end
	local k = math.min(WORD_SCALE, (if upright then WORD_WIDTH_UPRIGHT else WORD_WIDTH) / math.max(total, 1))
	new("UIScale", { Scale = k, Parent = word })
	local x = -total / 2
	for i = 1, #text do
		local letter = string.sub(text, i, i)
		local at = UDim2.new(0.5, x + widths[i] / 2, 0.5, if i % 2 == 0 then 3 else -3)
		x += widths[i]
		if letter == " " then
			continue
		end
		for z = 1, 2 do -- the hard shadow, then the letter
			local label = new("TextLabel", {
				AnchorPoint = CENTER,
				Position = at + UDim2.fromOffset(0, if z == 1 then 8 else 0),
				Size = UDim2.fromOffset(120, 120),
				Rotation = if i % 2 == 0 then 3 else -3,
				BackgroundTransparency = 1,
				Text = letter,
				TextSize = 100,
				FontFace = Font.fromEnum(Enum.Font.Bangers),
				TextColor3 = if z == 1 then INK else WHITE,
				ZIndex = z,
				Parent = word,
			})
			new("UIStroke", { Thickness = 6, Color = INK, LineJoinMode = Enum.LineJoinMode.Round, Parent = label })
			if z == 2 then
				new("UIGradient", { Rotation = 90, Color = ColorSequence.new(hex("FFF6B8"), hex("FFC414")), Parent = label })
			end
		end
		if letter == "O" and text == "MONSTERS!" then
			table.insert(eyes, buildEye(word, at, 34, 4))
		end
	end
	for _, side in { -1, 1 } do -- two more pairs in the front goo
		for n = 0, 1 do
			local holder = rims[2].holder
			local old = holder:FindFirstChild(`Eye{side}{n}`)
			if old then
				old:Destroy()
			end
			local eye = buildEye(holder, UDim2.new(0.5, side * (if upright then EYES_X_UPRIGHT else EYES_X) + n * 58 - 29, 0, 58 - n * 5), 50, 4)
			eye.late = side + 1.5 -- a pair blinks together
			eye.ball.Name = `Eye{side}{n}`
			table.insert(eyes, eye)
		end
	end
	pourSplat(total * k)
end

local function buildRibbon()
	ribbon = new("Frame", {
		Name = "Ribbon",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, -30, 0, 54),
		Size = UDim2.fromOffset(400, 74),
		Rotation = -3,
		BackgroundColor3 = INK,
		BorderSizePixel = 0,
		ZIndex = 14,
		Parent = stage,
	})
	new("UICorner", { CornerRadius = UDim.new(0, 14), Parent = ribbon })
	new("UIStroke", { Thickness = 4, Color = WHITE, ApplyStrokeMode = Enum.ApplyStrokeMode.Border, Parent = ribbon })
	ribbonWord = new("TextLabel", {
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		TextSize = 58,
		FontFace = Font.fromEnum(Enum.Font.Bangers),
		TextColor3 = WHITE,
		Parent = ribbon,
	})
end

-- the phone was turned: another place for the words, and more to the sides
local function turnPicture()
	local now = isUpright()
	if now == upright then
		return
	end
	upright = now
	Sea.turn(now)
	local y = if now then WORD_Y_UPRIGHT else WORD_Y
	splat.Position, word.Position, rays.Position = UDim2.new(0.5, 0, 0, y), UDim2.new(0.5, 0, 0, y), UDim2.new(0.5, 0, 0, y)
	ribbon.Position = UDim2.new(0.5, -30, 0, y - 126)
	if bigWord ~= "" then
		setWord(bigWord)
	end
end

local function setRibbon(text: string)
	ribbonWord.Text = text
	local wide = TextService:GetTextSize(text, 58, Enum.Font.Bangers, Vector2.new(4000, 1000)).X
	ribbon.Size = UDim2.fromOffset(wide + 60, 74)
end

local function paint(color: Color3)
	Backdrop.goo = color
	Sea.paint(color)
	for i, rim in rims do
		for _, face in rim.faces do
			face.BackgroundColor3 = shade(color, if i == 1 then 0.72 else 0.45) -- white words lie on the front one
		end
	end
end

-- EVERY FRAME -------------------------------------------------------------------------------------------------------

local function stepWord(now: number)
	local at = landed
	if not at then
		return
	end
	local t = now - at
	local pop = if t < 0.07 then 0.3 + 0.82 * (t / 0.07) else 1 + 0.12 * math.exp(-11 * (t - 0.07)) * math.cos(26 * (t - 0.07))
	splatScale.Scale = pop
	for _, drip in drips do
		local late, long = drip:GetAttribute("Late") :: number, drip:GetAttribute("Long") :: number
		local k = math.clamp((t - late) / 0.5, 0, 1)
		drip.Size = UDim2.fromOffset(drip.Size.X.Offset, 40 + (long - 40) * (1 - (1 - k) ^ 3) + math.sin(now * 1.6 + late * 30) * 3 * k)
	end
end

local function stepEyes(now: number)
	local target = if Sea.hopFrom then (Sea.hero()).X / 14 else math.sin(now * 0.9)
	for _, eye in eyes do
		local blink = (now + eye.late) % 3.6
		local open = if blink < 0.16 then math.abs(blink / 0.08 - 1) else 1
		eye.ball.Size = UDim2.fromOffset(eye.size, math.max(eye.size * open, 5))
		eye.pupil.Visible = open > 0.4
		eye.pupil.Position = UDim2.fromScale(0.5 + math.clamp(target, -1, 1) * 0.17, 0.44)
	end
end

-- how high the front goo stands, and how uneven it is
local function gooHeight(now: number): (number, number)
	local start = leaving
	if not start then
		return FRONT, 0
	end
	local full = height() + 210
	local t = now - start - way.lead
	if t < 0 then
		return FRONT - 26 * math.clamp((t + 0.2) / 0.2, 0, 1), 0 -- draws back before it comes
	elseif t < way.up then
		local k = t / way.up
		return FRONT - 26 + (full - FRONT + 26) * k * k, math.sin(k * math.pi)
	elseif t < way.up + way.stay then
		return full, 0
	end
	local k = math.min((t - way.up - way.stay) / way.down, 1)
	return full - (full + 330) * k * k, math.sin(k * math.pi)
end

local function setPicture(on: boolean)
	for _, child in stage:GetChildren() do
		if child:IsA("GuiObject") and child.Name ~= "Rim" then
			child.Visible = on
		end
	end
	if on then
		splat.Visible, word.Visible = landed ~= nil, landed ~= nil
	end
end

local function finish()
	round += 1
	leaving, landed = nil, nil
	if connection then
		connection:Disconnect()
		connection = nil
	end
	gui.Enabled = false
	local tell = onBeat
	onBeat = nil
	if tell then
		task.spawn(tell, "gone")
	end
end

local function stepWay(now: number)
	local start = leaving
	if not start then
		return
	end
	local t = now - start - way.lead - way.up
	if t >= 0 and not covered then
		covered = true
		setPicture(false)
		if onBeat then
			task.spawn(onBeat, "cover")
		end
	end
	if t >= way.stay and not draining then
		draining = true
		if onBeat then
			task.spawn(onBeat, "drain")
		end
	end
	if t >= way.stay + way.down then
		finish()
	end
end

local function step(dt: number)
	local now = os.clock()
	if not landed and not leaving and now - opened > PATIENCE then
		Backdrop.land(0)
	end
	if not covered then
		Sea.step(math.min(dt, 0.1))
		for _, fn in Backdrop.stepped do
			fn(dt)
		end
		stepWord(now)
		stepEyes(now)
		rays.Rotation = now * 7 % 360
	end
	local high, uneven = gooHeight(now)
	for i, rim in rims do
		rim.holder.Position = UDim2.new(0, 0, 1, -high - rim.ahead + (if i == 1 then math.sin(now * 1.3) * 5 else 0))
		if i == 2 or uneven ~= 0 then
			for _, l in rim.lumps do
				local at = UDim2.new(0.5, l.x, 0, l.y + math.sin(now * 1.8 + l.phase) * 5 - l.ahead * uneven)
				l.back.Position, l.face.Position = at, at
			end
		end
	end
	stepWay(now)
end

local function run()
	if connection then
		return
	end
	connection = RunService.RenderStepped:Connect(function(dt)
		local ok, problem = pcall(step, dt)
		if not ok then
			warn("[Backdrop] " .. tostring(problem))
			if leaving then
				finish()
			end
		end
	end)
end

-- WHAT OTHERS CALL --------------------------------------------------------------------------------------------------

function Backdrop.land(shake: number)
	if landed or leaving then
		return
	end
	landed = os.clock()
	Sea.rate = 1
	splatScale.Scale = 0.3
	splat.Visible, word.Visible = true, true
	Sea.hit(shake)
	Sea.splash(Vector3.new(0, 0, -14), 14, 1.4)
end

function Backdrop.isOpen(): boolean
	return gui.Enabled and not leaving
end

function Backdrop.landed(): boolean
	return landed ~= nil
end

function Backdrop.show(small: string, big: string, color: Color3?)
	round += 1
	leaving, covered, draining, onBeat = nil, false, false, nil
	opened, landed = os.clock(), nil
	Sea.reset()
	setRibbon(small)
	setWord(big)
	paint(color or GOO)
	setPicture(true)
	for i, rim in rims do
		rim.holder.ZIndex = 28 + i
	end
	gui.Enabled = true
	Backdrop.land(0)
	step(0) -- complete before it is seen
	run()
end

function Backdrop.leave(chosen: Way, tell: ((string) -> ())?)
	if leaving or not gui.Enabled then
		return
	end
	round += 1
	leaving, way, onBeat = os.clock(), chosen, tell
	covered, draining = false, false
	Sea.rate = 1
	Sea.leapAt = Sea.time
	for i, rim in rims do
		rim.holder.ZIndex = 60 + i -- over the title and the bar now
	end
	local mine = round
	task.delay(chosen.lead + chosen.up + chosen.stay + chosen.down + 0.5, function()
		if round == mine then
			finish()
		end
	end)
end

function Backdrop.start()
	if gui then
		return
	end
	local made = new("ScreenGui", {
		Name = "Title",
		DisplayOrder = 100,
		ResetOnSpawn = false,
		ScreenInsets = Enum.ScreenInsets.None,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
	})
	scale = new("UIScale", { Name = "ScreenScale", Parent = made })
	stage = layer("Stage", 1, made)
	stage.Active = true -- nothing behind it can be tapped
	made.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	gui = made
	rescale()
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(rescale)
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(rescale)

	local planets = buildSky()
	Sea.build(stage)
	buildSplat()
	buildRibbon()
	rims = { buildRim(29, 150, 34), buildRim(30, 132, 0) }
	turnPicture()
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(turnPicture)
	Backdrop.fx = layer("Fx", 20, stage)
	Backdrop.controls = layer("Controls", 40, stage)
	Backdrop.splat = splat
	Backdrop.planets = planets
	setRibbon("THE FLOOR IS")
	setWord("MONSTERS!")
	paint(GOO)
	opened = os.clock()
	step(0)
	run()
end

Backdrop.fx = nil :: Frame?
Backdrop.controls = nil :: Frame?
Backdrop.splat = nil :: Frame?
Backdrop.planets = {} :: { Frame }

return Backdrop
