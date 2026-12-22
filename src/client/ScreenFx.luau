--!strict
-- Goo and toy effects on the screen: goo that covers a window and splits, bursts of blobs and stars, rings, streaks, things that fly.
-- Only shapes, never words. Every piece takes a Timeline handle and a layer and is gone when the handle ends.
-- Sizes and places are design pixels inside the layer (UI.root scales them). Used by Results, Cards, Menus, Reveal and Hud.
--
-- PLACES   layer(handle, parent, z)     at(layer, gui)     atWorld(layer, position)
-- GOO      goo(handle, layer, at, size, color, grow) -> split(time)    splat(parent, color, size) -> (Frame, setColor)
--          drips(handle, parent, width, y, color, count)               shell(handle, layer, at, size, color, to, time)
-- HIT      burst{...}  ring  gather  stamp  white  flash
-- MOVES    fly(handle, layer, from, to, icon, count, time, onHit)      travel(handle, layer, gui, to, time, color)
-- REVEAL   unveil(...) -> beats, the hit is UNVEIL_HIT after the start  shadow(picture, dark, color?)

local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Input = require(script.Parent.Input)
local Timeline = require(script.Parent.Timeline)
local UI = require(script.Parent.UI)
local Vfx = require(script.Parent.Vfx)

local ScreenFx = {}

type Handle = Timeline.Handle

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local MIDDLE = UDim2.fromScale(0.5, 0.5)
local EDGE = 6 -- the dark outline round goo
local SEAM = 70 -- how far the two halves of the goo reach over the middle
local RIM_STEP = 118 -- one blob on the rim every so many pixels
local MOST_BLOBS = 40
local PHONE_SHARE = 0.65 -- phones get this share of the blobs
local DARK = Color3.new(0.03, 0.03, 0.06)

ScreenFx.UNVEIL_HIT = 0.9

local rng = Random.new()

local function some(count: number): number
	return math.min(if Input.mode() == "Touch" then math.ceil(count * PHONE_SHARE) else count, MOST_BLOBS)
end

local function tones(color: Color3): { Color3 }
	return { color, color, UI.shade(color, 1.65), UI.shade(color, 0.6) }
end

-- PLACES ------------------------------------------------------------------------------------------------------------

function ScreenFx.layer(handle: Handle, parent: Instance, z: number?): Frame
	return handle:add(UI.new("Frame", {
		Name = "Fx",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		ZIndex = z or 20,
		Parent = parent,
	}))
end

-- the middle of any gui on screen, also one from another ScreenGui
function ScreenFx.at(layer: GuiObject, gui: GuiObject): UDim2
	local p = (gui.AbsolutePosition + gui.AbsoluteSize / 2 - layer.AbsolutePosition) / UI.scaleOf(layer)
	return UDim2.fromOffset(p.X, p.Y)
end

function ScreenFx.atWorld(layer: GuiObject, position: Vector3): UDim2?
	local camera = workspace.CurrentCamera
	if not camera then
		return nil
	end
	local point, seen = camera:WorldToScreenPoint(position)
	if not seen then
		return nil
	end
	local p = (Vector2.new(point.X, point.Y) - layer.AbsolutePosition) / UI.scaleOf(layer)
	return UDim2.fromOffset(p.X, p.Y)
end

-- SHAPES ------------------------------------------------------------------------------------------------------------

local function round(parent: Instance, color: Color3, at: UDim2, size: UDim2, z: number): Frame
	return UI.new("Frame", {
		Name = "Goo",
		AnchorPoint = CENTER,
		Position = at,
		Size = size,
		BackgroundColor3 = color,
		BorderSizePixel = 0,
		ZIndex = z,
		Parent = parent,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0) }) })
end

type Goal = { [string]: any }

local function tween(handle: Handle, inst: Instance, time: number, wait: number, goal: Goal, style: Enum.EasingStyle, dir: Enum.EasingDirection): Tween
	local speed = Timeline.speed * handle.rate
	local made = TweenService:Create(inst, TweenInfo.new(time / speed, style, dir, 0, false, wait / speed), goal)
	made:Play()
	return made
end

-- the next step of the same shape
local function after(made: Tween, fn: () -> ())
	made.Completed:Once(function(state)
		if state == Enum.PlaybackState.Completed then
			fn()
		end
	end)
end

-- runs every frame until it answers true
local function each(handle: Handle, step: (number) -> boolean)
	local connection: RBXScriptConnection
	connection = RunService.RenderStepped:Connect(function(dt: number)
		if step(math.min(dt, 0.05) * Timeline.speed * handle.rate) then
			connection:Disconnect()
		end
	end)
	handle:add(connection)
end

-- GOO ---------------------------------------------------------------------------------------------------------------

type Lump = { back: Frame, face: Frame, x: number, y: number, w: number, h: number, wait: number, wide: boolean, toX: number, toY: number }

-- Goo covers a window's place within `grow` seconds. The function that comes back splits it to both sides.
-- All dark edges lie under all coloured shapes, so many lumps look like one puddle.
-- Worked out from the wall clock, not from tweens: after slow frames it is simply further along, and gone when its time is over.
function ScreenFx.goo(handle: Handle, layer: GuiObject, at: UDim2, size: Vector2, color: Color3, grow: number): (number) -> ()
	local holder = handle:add(UI.new("Frame", { Name = "Puddle", Position = at, Size = UDim2.new(), BackgroundTransparency = 1, Parent = layer }))
	local edge = UI.shade(color, 0.3)
	local lumps: { Lump } = {}
	local halfX, halfY = size.X / 2, size.Y / 2

	local function lump(x: number, y: number, w: number, h: number, dx: number, dy: number, tone: Color3, corner: UDim, wait: number)
		local function shape(fill: Color3, z: number): Frame
			local f = round(holder, fill, UDim2.new(), UDim2.new(), z);
			(f:FindFirstChildOfClass("UICorner") :: UICorner).CornerRadius = corner
			return f
		end
		local wide = w > halfX
		table.insert(lumps, {
			back = shape(edge, 1),
			face = shape(tone, 2),
			x = x,
			y = y,
			w = w,
			h = h,
			wait = wait,
			wide = wide,
			toX = if wide then dx * (halfX + 90) else x + dx * 170,
			toY = if wide then rng:NextNumber(-30, 30) else y + dy * 130,
		})
	end

	for _, side in { -1, 1 } do
		lump(side * (halfX - SEAM) / 2, 0, halfX + SEAM, size.Y, side, 0, color, UDim.new(0, 64), 0)
	end
	local rim = math.max(math.floor((size.X + size.Y) * 2 / RIM_STEP * (if Input.mode() == "Touch" then PHONE_SHARE else 1)), 8)
	for i = 1, rim do
		local along = (i + rng:NextNumber(-0.25, 0.25)) / rim * (size.X + size.Y) * 2
		local x, y
		if along < size.X then
			x, y = along - halfX, -halfY
		elseif along < size.X + size.Y then
			x, y = halfX, along - size.X - halfY
		elseif along < size.X * 2 + size.Y then
			x, y = halfX - (along - size.X - size.Y), halfY
		else
			x, y = -halfX, halfY - (along - size.X * 2 - size.Y)
		end
		local d = rng:NextNumber(80, 150)
		lump(x * 0.97, y * 0.95, d, d, x / halfX, y / halfY, color, UDim.new(0.5, 0), rng:NextNumber(0, 0.35) * grow)
	end
	for i = 1, 5 do -- the drips hang from the lower edge
		local x = (i / 6 + rng:NextNumber(-0.05, 0.05)) * size.X - halfX
		local h = rng:NextNumber(110, 210)
		lump(x, halfY, rng:NextNumber(34, 54), h, x / halfX * 0.2, 1.6, color, UDim.new(0.5, 0), rng:NextNumber(0.2, 0.4) * grow)
	end
	local shines = {}
	for _, s in { { -0.36, -0.4, 150, 26 }, { -0.25, -0.4, 34, 26 }, { 0.37, -0.36, 26, 60 } } do
		local shine = round(holder, UI.shade(color, 1.65), UDim2.fromOffset(s[1] * size.X, s[2] * size.Y), UDim2.new(), 3)
		tween(handle, shine, grow * 0.4, grow * 0.6, { Size = UDim2.fromOffset(s[3], s[4]) }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		table.insert(shines, shine)
	end

	local out, inward = Enum.EasingDirection.Out, Enum.EasingDirection.In
	local function ease(t: number, style: Enum.EasingStyle, dir: Enum.EasingDirection): number
		return TweenService:GetValue(math.clamp(t, 0, 1), style, dir)
	end
	local speed = Timeline.speed * handle.rate
	local from, leaving, leave = os.clock(), 0, 0 -- leaving: when it was told to split

	local function place(l: Lump, x: number, y: number, w: number, h: number)
		local spot = UDim2.fromOffset(x, y)
		l.back.Position, l.face.Position = spot, spot
		local outline = if w > 0 and h > 0 then EDGE * 2 else 0
		l.back.Size, l.face.Size = UDim2.fromOffset(w + outline, h + outline), UDim2.fromOffset(w, h)
	end

	local connection: RBXScriptConnection
	local function step()
		if leaving == 0 then
			local t = (os.clock() - from) * speed
			for _, l in lumps do
				local k = ease((t - l.wait) / (grow - l.wait), Enum.EasingStyle.Back, out)
				local near = 0.25 + 0.75 * k
				place(l, l.x * near, l.y * near, math.max(l.w * k, 0), math.max(l.h * k, 0))
			end
			return
		end
		local t = (os.clock() - leaving) * speed / leave
		if t >= 1 then
			connection:Disconnect()
			holder:Destroy()
			return
		end
		for _, l in lumps do
			local move = ease(t, if l.wide then Enum.EasingStyle.Quart else Enum.EasingStyle.Quad, out)
			local x, y = l.x + (l.toX - l.x) * move, l.y + (l.toY - l.y) * move
			if l.wide then -- the halves get thin quickly, the lumps stay round and shrink last
				place(l, x, y, l.w * (1 - move), l.h * (1 - 0.65 * move))
			else
				local left = 1 - ease(t, Enum.EasingStyle.Quad, inward)
				place(l, x, y, l.w * left, l.h * left)
			end
		end
	end
	connection = RunService.RenderStepped:Connect(step)
	handle:add(connection)
	step()

	return function(time: number)
		for _, shine in shines do
			shine:Destroy()
		end
		leaving, leave = os.clock(), math.max(time, 0.01)
	end
end

local SPLAT = { -- x, y and size of the lumps round a small puddle, in parts of it
	{ 0, 0, 0.86 },
	{ -0.4, -0.2, 0.3 },
	{ -0.32, 0.32, 0.36 },
	{ 0.05, 0.45, 0.26 },
	{ 0.38, 0.28, 0.34 },
	{ 0.44, -0.12, 0.24 },
	{ 0.24, -0.4, 0.34 },
	{ -0.14, -0.45, 0.24 },
}

-- a small puddle to put a number or a picture on. It stays until its parent goes. Named Box, so UI.pop moves it and not the words
function ScreenFx.splat(parent: Instance, color: Color3, size: number): (Frame, (Color3) -> ())
	local box = UI.new(
		"Frame",
		{ Name = "Box", AnchorPoint = CENTER, Position = MIDDLE, Size = UDim2.fromOffset(size, size), BackgroundTransparency = 1, Parent = parent }
	)
	local backs, faces = {}, {}
	for i, s in SPLAT do
		local at = UDim2.fromScale(0.5 + s[1], 0.5 + s[2])
		backs[i] = round(box, C.Ink, at, UDim2.new(s[3], 10, s[3], 10), 1)
		faces[i] = round(box, color, at, UDim2.fromScale(s[3], s[3]), 2)
	end
	local shine = round(box, UI.shade(color, 1.65), UDim2.fromScale(0.3, 0.24), UDim2.fromScale(0.2, 0.09), 3)
	shine.Rotation = -30
	return box, function(new: Color3)
		for _, f in faces do
			f.BackgroundColor3 = new
		end
		shine.BackgroundColor3 = UI.shade(new, 1.65)
	end
end

-- drops that hang from an edge, get long and fall off
function ScreenFx.drips(handle: Handle, parent: Instance, width: number, y: UDim, color: Color3, count: number)
	for i = 1, count do
		local x = ((i - 0.5 + rng:NextNumber(-0.3, 0.3)) / count - 0.5) * width
		local w, h, wait = rng:NextNumber(14, 24), rng:NextNumber(26, 52), rng:NextNumber(0, 0.25)
		local drop = handle:add(round(parent, color, UDim2.new(0.5, x, y.Scale, y.Offset), UDim2.fromOffset(w, 0), 0))
		drop.AnchorPoint = Vector2.new(0.5, 0)
		UI.stroke(3).Parent = drop
		after(tween(handle, drop, 0.35, wait, { Size = UDim2.fromOffset(w, h) }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), function()
			local low = UDim2.new(0.5, x, y.Scale, y.Offset + h + 40)
			tween(handle, drop, 0.25, 0.1, { Size = UDim2.new(), Position = low }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end)
	end
end

-- an empty window that shrinks to the place it came from
function ScreenFx.shell(handle: Handle, layer: GuiObject, at: UDim2, size: Vector2, color: Color3, to: UDim2, time: number)
	local shell = handle:add(UI.new("Frame", {
		Name = "Shell",
		AnchorPoint = CENTER,
		Position = at,
		Size = UDim2.fromOffset(size.X, size.Y),
		BackgroundColor3 = color,
		BorderSizePixel = 0,
		Parent = layer,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(0, 40) }), UI.stroke(5) }))
	tween(handle, shell, time, 0, { Position = to, Size = UDim2.fromOffset(24, 24) }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
end

-- HIT ---------------------------------------------------------------------------------------------------------------

export type Burst = { count: number, color: Color3, speed: number?, gravity: number?, size: number?, life: number?, stars: boolean? }
type Bit = { gui: GuiObject, x: number, y: number, vx: number, vy: number, age: number, life: number, size: number, spin: number }

-- blobs (and stars) fly out fast, hang and fall. They shrink at the end and never fade
function ScreenFx.burst(handle: Handle, layer: GuiObject, at: UDim2, o: Burst)
	local count = some(o.count)
	local colors, gravity = tones(o.color), o.gravity or 700
	local bits: { Bit } = {}
	for i = 1, count do
		local angle = (i + rng:NextNumber(-0.4, 0.4)) / count * math.pi * 2
		local push = (o.speed or 700) * rng:NextNumber(0.35, 1)
		local size = (o.size or 26) * rng:NextNumber(0.45, 1.3)
		local gui: GuiObject
		if o.stars and i % 3 == 0 then
			size *= 1.7
			gui = UI.icon("star", size, { AnchorPoint = CENTER, Position = at, ZIndex = 8, Parent = layer })
		else
			gui = round(layer, colors[(i - 1) % #colors + 1], at, UDim2.fromOffset(size, size), 7)
		end
		handle:add(gui)
		bits[i] = {
			gui = gui,
			x = 0,
			y = 0,
			vx = math.cos(angle) * push,
			vy = math.sin(angle) * push,
			age = 0,
			life = (o.life or 0.8) * rng:NextNumber(0.7, 1.1),
			size = size,
			spin = rng:NextNumber(-200, 200),
		}
	end
	each(handle, function(dt)
		local slow = math.exp(-3.4 * dt)
		for i = #bits, 1, -1 do
			local b = bits[i]
			b.age += dt
			if b.age >= b.life then
				b.gui:Destroy()
				table.remove(bits, i)
				continue
			end
			b.vx *= slow
			b.vy = b.vy * slow + gravity * dt
			b.x += b.vx * dt
			b.y += b.vy * dt
			local size = b.size * math.min(1, (1 - b.age / b.life) / 0.4)
			b.gui.Position = at + UDim2.fromOffset(b.x, b.y)
			b.gui.Size = UDim2.fromOffset(size, size)
			b.gui.Rotation += b.spin * dt
		end
		return #bits == 0
	end)
end

-- starts thick and ends as a hairline
function ScreenFx.ring(handle: Handle, layer: GuiObject, at: UDim2, color: Color3, size: number, time: number, thickness: number?)
	local ring = handle:add(round(layer, color, at, UDim2.fromOffset(size * 0.2, size * 0.2), 6))
	ring.BackgroundTransparency = 1
	local line = UI.stroke(thickness or 14, color)
	line.Parent = ring
	tween(handle, ring, time, 0, { Size = UDim2.fromOffset(size, size) }, Enum.EasingStyle.Quart, Enum.EasingDirection.Out)
	tween(handle, line, time, 0, { Thickness = 0 }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
end

-- drops of goo rush inward
function ScreenFx.gather(handle: Handle, layer: GuiObject, at: UDim2, color: Color3, radius: number, count: number, time: number)
	local n = some(count)
	local colors = tones(color)
	for i = 1, n do
		local angle = i / n * math.pi * 2 + rng:NextNumber(-0.2, 0.2)
		local far = radius * rng:NextNumber(0.75, 1.15)
		local streak = handle:add(
			round(
				layer,
				colors[(i - 1) % #colors + 1],
				at + UDim2.fromOffset(math.cos(angle) * far, math.sin(angle) * far),
				UDim2.fromOffset(rng:NextNumber(30, 80), rng:NextNumber(7, 13)),
				5
			)
		)
		streak.Rotation = math.deg(angle)
		tween(handle, streak, time * rng:NextNumber(0.7, 1), 0, { Position = at, Size = UDim2.new() }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	end
end

local function popScale(gui: GuiObject): UIScale
	return gui:FindFirstChild("Pop") :: UIScale? or UI.new("UIScale", { Name = "Pop", Parent = gui })
end

-- slams a picture from too big down to its size. Not for anything with words in it
function ScreenFx.stamp(handle: Handle, gui: GuiObject, from: number, time: number)
	local scale = popScale(gui)
	scale.Scale = from
	tween(handle, scale, time, 0, { Scale = 1 }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
end

-- over everything, menus too. Vfx counts them for the whole game and dims instead with LESS FLASHING
function ScreenFx.flash(color: Color3, strength: number)
	Vfx.flash(color, strength, 0.2, true)
end

-- a splash of white over one thing while it changes. LESS FLASHING gets the colour instead
function ScreenFx.white(handle: Handle, layer: GuiObject, at: UDim2, color: Color3, size: number, grow: number, leave: number)
	local tone = if Vfx.calm() then UI.shade(color, 0.8) else C.White
	for i, s in SPLAT do
		local spot = at + UDim2.fromOffset(s[1] * size, s[2] * size)
		local blob = handle:add(round(layer, tone, at, UDim2.new(), 9))
		local full = UDim2.fromOffset(s[3] * size, s[3] * size)
		after(tween(handle, blob, grow, 0, { Position = spot, Size = full }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), function()
			local out = at + UDim2.fromOffset(s[1] * size * 1.8, s[2] * size * 1.8)
			tween(handle, blob, leave * (0.7 + i * 0.04), 0, { Position = out, Size = UDim2.new() }, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		end)
	end
end

-- MOVES -------------------------------------------------------------------------------------------------------------

type Flyer = { gui: GuiObject, wait: number, age: number, bend: Vector2, index: number }

local function offset(at: UDim2): Vector2
	return Vector2.new(at.X.Offset, at.Y.Offset)
end

-- pictures jump out of one place and are pulled into another, the first arrives after `time`
function ScreenFx.fly(handle: Handle, layer: GuiObject, from: UDim2, to: UDim2, icon: string, count: number, time: number, onHit: (number) -> ())
	local a, b = offset(from), offset(to)
	local flyers: { Flyer } = {}
	for i = 1, count do
		local gui = handle:add(UI.icon(icon, 44, { AnchorPoint = CENTER, Position = from, Visible = false, ZIndex = 10, Parent = layer }))
		local angle = rng:NextNumber(0, math.pi * 2)
		local bend = a + Vector2.new(math.cos(angle), math.sin(angle)) * rng:NextNumber(90, 190)
		table.insert(flyers, { gui = gui, wait = (i - 1) * 0.045, age = 0, bend = bend, index = i })
	end
	each(handle, function(dt)
		for i = #flyers, 1, -1 do
			local f = flyers[i]
			f.age += dt
			local t = (f.age - f.wait) / time
			if t >= 1 then
				f.gui:Destroy()
				table.remove(flyers, i)
				onHit(f.index)
			elseif t > 0 then
				local k = t * t * (1.6 - 0.6 * t)
				local p = a:Lerp(f.bend, k):Lerp(f.bend:Lerp(b, k), k)
				f.gui.Visible = true
				f.gui.Position = UDim2.fromOffset(p.X, p.Y)
			end
		end
		return #flyers == 0
	end)
end

-- moves something that hangs in the layer to a place in an arc, goo drops stay behind on the way
function ScreenFx.travel(handle: Handle, layer: GuiObject, gui: GuiObject, to: UDim2, time: number, color: Color3)
	local a, b = offset(gui.Position), offset(to)
	local bend = (a + b) / 2 - Vector2.new(0, 90)
	local colors = tones(color)
	local age, dropped = 0, 0
	each(handle, function(dt)
		age += dt
		local t = math.min(age / time, 1)
		local k = t * t
		local p = a:Lerp(bend, k):Lerp(bend:Lerp(b, k), k)
		gui.Position = UDim2.fromOffset(p.X, p.Y)
		if age - dropped > 0.018 then
			dropped = age
			local size = rng:NextNumber(20, 44)
			local spot = UDim2.fromOffset(p.X + rng:NextNumber(-14, 14), p.Y + rng:NextNumber(-14, 14))
			local drop = handle:add(round(layer, colors[rng:NextInteger(1, #colors)], spot, UDim2.fromOffset(size, size), 4))
			tween(handle, drop, 0.28, 0.02, { Size = UDim2.new() }, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end
		return t >= 1
	end)
end

-- REVEAL ------------------------------------------------------------------------------------------------------------

-- a picture as a dark shape, or as it is. `color` = the real colour of a plain painted ball
function ScreenFx.shadow(picture: GuiObject, dark: boolean, color: Color3?)
	if picture:IsA("ViewportFrame") or picture:IsA("ImageLabel") then
		(picture :: any).ImageColor3 = if dark then DARK else C.White
	else
		picture.BackgroundColor3 = if dark then DARK else color or C.White
	end
end

-- The beats of "something is in there": a dark shape shakes faster and faster, holds still, splashes white and is there.
-- The hit is a keep beat, so skipping the timeline to it always ends with the finished picture.
function ScreenFx.unveil(start: number, getLayer: () -> Frame, picture: GuiObject, color: Color3, size: number, onHit: (Handle) -> ()): { Timeline.Beat }
	local hit = start + ScreenFx.UNVEIL_HIT
	local beats: { Timeline.Beat } = {
		{
			at = start,
			run = function()
				ScreenFx.shadow(picture, true)
			end,
		},
		{
			at = start + 0.3,
			run = function(handle)
				local layer = getLayer()
				ScreenFx.gather(handle, layer, ScreenFx.at(layer, picture), color, size, 14, 0.42)
			end,
		},
		{
			at = hit - 0.07,
			run = function(handle)
				local layer = getLayer()
				ScreenFx.white(handle, layer, ScreenFx.at(layer, picture), color, size, 0.07, 0.3)
			end,
		},
		{
			at = hit,
			keep = true,
			run = function(handle)
				local layer = getLayer()
				local at = ScreenFx.at(layer, picture)
				ScreenFx.shadow(picture, false, color)
				picture.Rotation = 0
				ScreenFx.stamp(handle, picture, 1.25, 0.14)
				ScreenFx.ring(handle, layer, at, color, size * 1.9, 0.5)
				ScreenFx.burst(handle, layer, at, { count = 26, color = color, speed = size * 3.6, size = size * 0.12, stars = true })
				onHit(handle)
			end,
		},
	}
	for i, at in { 0.12, 0.42, 0.64 } do -- the gaps get shorter
		table.insert(beats, {
			at = start + at,
			run = function(handle)
				local turn = (if i % 2 == 0 then -1 else 1) * (6 + i * 3)
				picture.Rotation = turn
				tween(handle, picture, 0.14, 0.03, { Rotation = 0 }, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
				ScreenFx.stamp(handle, picture, 1 + i * 0.05, 0.12)
				UI.sound("Tick")
			end,
		})
	end
	return beats
end

return ScreenFx
