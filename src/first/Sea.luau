--!strict
-- The 3D part of the loading picture: a sea of goo with eyes in it, three platforms that sink and come back, and the beat they do it on.
-- One ViewportFrame of plain parts, so it is complete in the first frame. client/TitleCast puts the real models in when they are loaded.
-- Everything stands where the clock says. Sea.time stops nearly still while Sea.rate is low (the HOLD before the title lands).
--
-- Sea.build(parent)      Sea.turn(upright)      Sea.step(dt)      Sea.paint(color)      Sea.splash(at, count, power)
-- Sea.hit(shake)         the title landed: a wave runs through the goo      Sea.leapAt = Sea.time: everything jumps, the way out
-- Sea.seats              where monsters stand. seat.taken = Sea.time: the eyes there go under and make room
-- Sea.hopFrom            when the hero first touches down, nil = no hero yet      Sea.hero() -> feet, part of the hop, direction
-- Sea.onSink(i)          platform i is completely under the goo, the moment to change how it looks

local V, C = Vector3.new, CFrame.new
local WHITE, INK = Color3.new(1, 1, 1), Color3.fromHex("170A26")

export type Seat = { at: Vector3, scale: number, taken: number? }
export type Platform = { parts: { BasePart }, offsets: { CFrame }, x: number, sunk: boolean }
type Lump = { part: Part, x: number, y: number, z: number, phase: number }
type Peeker = { parts: { Part }, seat: Seat, late: number, gone: number }
type Drop = { part: Part, from: Vector3, speed: Vector3, born: number, size: number }

local Sea = {}
Sea.time = 0.9 -- most eyes are already up in the first frame
Sea.rate = 1
Sea.tide = 0 -- 0..1, the goo rises while the game loads
Sea.hopFrom = nil :: number?
Sea.leapAt = nil :: number?
Sea.onSink = nil :: ((number) -> ())?
Sea.view = nil :: ViewportFrame?
Sea.level = 0
Sea.seats = {} :: { Seat }
Sea.platforms = {} :: { Platform }

-- the camera: low over the goo, so that the crowd stands in rows up to the title
local EYE = C(0, 13.6, 42) * CFrame.Angles(math.rad(-6), 0, 0)
local FOV, FOV_UPRIGHT = 40, 66 -- upright the picture is narrow: wider, or the platforms are out of it
local LOW, HIGH = -0.8, 0.5 -- the goo's height at tide 0 and 1

-- crests of goo from the back to the front. Everything behind a crest wears its colour, darker further away
local ROWS = {
	{ z = -46, r = 9, step = 11.5, count = 17, tone = 0.5 },
	{ z = -27, r = 7, step = 8.6, count = 17, tone = 0.66 },
	{ z = -12, r = 5, step = 6.4, count = 17, tone = 0.82 },
	{ z = 1.5, r = 4, step = 5.2, count = 17, tone = 1 },
}
local CREST = 1.15 -- how far a lump looks out of the goo

-- x, z, scale. In the order they fill up. The last two are for bosses, left and right of the title
local SEATS = {
	{ 7.2, 3.4, 1.15 },
	{ -7.2, 3.4, 1.15 },
	{ 19, -9, 1.25 },
	{ -19, -9, 1.25 },
	{ -15.5, 3.4, 1.15 },
	{ 15.5, 3.4, 1.15 },
	{ -6.2, -9, 1.2 },
	{ 6.2, -9, 1.2 },
	{ 0, -22, 1.3 },
	{ -23.5, 3.4, 1.15 },
	{ 23.5, 3.4, 1.15 },
	{ 27, -9, 1.25 },
	{ -27, -9, 1.25 },
	{ -10, -22, 1.3 },
	{ 10, -22, 1.3 },
	{ -19, -22, 1.3 },
	{ 19, -22, 1.3 },
	{ -34, -30, 0.95 },
	{ 34, -30, 0.95 },
}
local PEEKERS = 13 -- so many seats have eyes in them from the first frame on
local DROPS = 28

-- one hop, in parts of its time: stand, the platform gives way, jump
local HOP = 1.6 -- seconds
local GIVE, JUMP = 0.28, 0.6
local ROUTE = { 2, 3, 2, 1 }
Sea.TOP = 4.4 -- of a platform above the middle of the goo
local GAP, PLATFORM_Z = 12.5, -1
local DEPTH = 10 -- how far a platform goes down
local POT, POT_TOP = Color3.fromHex("C9653B"), Color3.fromHex("FF9BC8")

local rng = Random.new(7)
local camera: Camera
local slabs: { { part: Part, tone: number } } = {}
local lumps: { Lump } = {}
local tones: { [Part]: number } = {}
local peekers: { Peeker } = {}
local drops: { Drop } = {}
local nextDrop = 1
local hitAt, hitShake = -100, 0

local function shade(color: Color3, k: number): Color3
	if k > 1 then
		return color:Lerp(WHITE, k - 1)
	end
	local hue, saturation, value = color:ToHSV()
	return Color3.fromHSV(hue, math.min(saturation * (1.25 - 0.25 * k), 1), value * k) -- deeper, never gray
end

local function newPart(shape: Enum.PartType, size: Vector3, color: Color3): Part
	local p = Instance.new("Part")
	p.Shape = shape
	p.Size = size
	p.Color = color
	p.Material = Enum.Material.SmoothPlastic
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Parent = Sea.view
	return p
end

local function ball(size: number, color: Color3): Part
	return newPart(Enum.PartType.Ball, Vector3.one * size, color)
end

local function gooPart(shape: Enum.PartType, size: Vector3, tone: number): Part
	local p = newPart(shape, size, WHITE)
	tones[p] = tone
	return p
end

function Sea.paint(color: Color3)
	for part, tone in tones do
		part.Color = shade(color, tone)
	end
end

-- BUILDING ----------------------------------------------------------------------------------------------------------

local function buildGoo()
	for i, row in ROWS do
		local back = if i == 1 then -260 else ROWS[i - 1].z
		local slab = gooPart(Enum.PartType.Block, V(420, 2, row.z - back), row.tone)
		table.insert(slabs, { part = slab, tone = (row.z + back) / 2 })
		for n = 1, row.count do
			local x = (n - (row.count + 1) / 2) * row.step
			local y = CREST * rng:NextNumber(0.6, 1.25) - row.r
			local lump = gooPart(Enum.PartType.Ball, Vector3.one * row.r * 2, row.tone)
			table.insert(lumps, { part = lump, x = x + rng:NextNumber(-1, 1), y = y, z = row.z, phase = rng:NextNumber(0, 6) })
		end
	end
	local front = ROWS[#ROWS]
	table.insert(slabs, { part = gooPart(Enum.PartType.Block, V(420, 2, 60), 1.08), tone = front.z + 30 })
end

-- a lump of goo with two eyes
local function buildPeeker(seat: Seat, index: number)
	local body = gooPart(Enum.PartType.Ball, Vector3.one * 4.4 * seat.scale, if seat.at.Z > 0 then 1.12 else 0.95)
	local parts = { body }
	for _ = 1, 2 do
		table.insert(parts, ball(1.7 * seat.scale, WHITE))
		table.insert(parts, ball(0.95 * seat.scale, INK))
	end
	table.insert(peekers, { parts = parts, seat = seat, late = 0.08 * index, gone = 0 })
end

local function buildPlatform(x: number): Platform
	local upright = CFrame.Angles(0, 0, math.pi / 2)
	local pot = newPart(Enum.PartType.Cylinder, V(9, 7.4, 7.4), POT)
	local top = newPart(Enum.PartType.Cylinder, V(1, 9, 9), POT_TOP)
	return { parts = { pot, top }, offsets = { C(0, -5.2, 0) * upright, C(0, -0.5, 0) * upright }, x = x, sunk = false }
end

function Sea.build(parent: Instance): ViewportFrame
	camera = Instance.new("Camera")
	camera.FieldOfView = FOV
	camera.CFrame = EYE
	local view = Instance.new("ViewportFrame")
	view.Name = "Sea"
	view.Size = UDim2.fromScale(1, 1)
	view.BackgroundTransparency = 1
	view.BorderSizePixel = 0
	view.Ambient = Color3.fromRGB(165, 160, 185)
	view.LightColor = Color3.fromRGB(255, 244, 224)
	view.LightDirection = V(-0.35, -0.9, -0.65)
	view.CurrentCamera = camera
	view.ZIndex = 3
	camera.Parent = view
	view.Parent = parent
	Sea.view = view
	buildGoo()
	for i, s in SEATS do
		local seat: Seat = { at = V(s[1], 0, s[2]), scale = s[3], taken = nil }
		Sea.seats[i] = seat
		if i <= PEEKERS then
			buildPeeker(seat, i)
		end
	end
	for i = 1, 3 do
		Sea.platforms[i] = buildPlatform((i - 2) * GAP)
	end
	for i = 1, DROPS do
		drops[i] = { part = gooPart(Enum.PartType.Ball, Vector3.one, 1.25), from = Vector3.zero, speed = Vector3.zero, born = -100, size = 1 }
	end
	return view
end

function Sea.turn(upright: boolean)
	camera.FieldOfView = if upright then FOV_UPRIGHT else FOV
end

-- THE BEAT OF THE PLATFORMS -----------------------------------------------------------------------------------------

local function stop(k: number): number
	return ROUTE[k % #ROUTE + 1]
end

-- hops since the hero touched down
local function hops(): number
	local from = Sea.hopFrom
	return if from then (Sea.time - from) / HOP else -math.huge
end

-- 0 = up, 1 = under the goo
local function sunkAt(i: number, now: number): number
	if now < 0 then
		return 0
	end
	local this = math.floor(now)
	local down, up = 0, 0
	for k = this, math.max(this - #ROUTE, 0), -1 do -- when somebody stood on it last
		if stop(k) == i then
			local a = now - k
			if a >= JUMP then
				down = 0.3 + 0.7 * math.clamp((a - JUMP) / 0.25, 0, 1) ^ 2
			elseif a > GIVE then
				down = 0.3 * (a - GIVE) / (JUMP - GIVE)
			end
			break
		end
	end
	for k = this + 1, this + #ROUTE do -- and when it is needed again
		if stop(k) == i then
			up = math.clamp((0.55 - (k - now)) / 0.35, 0, 1)
			break
		end
	end
	return math.min(down, (1 - up) ^ 2)
end

local function platformY(i: number): number
	local now = hops()
	local sunk = sunkAt(i, now)
	local shiver = 0
	if sunk > 0 and sunk < 0.3 then
		shiver = math.sin(Sea.time * 60) * 0.06
	end
	return Sea.TOP - DEPTH * sunk + math.sin(Sea.time * 1.7 + i * 2) * 0.12 + shiver
end

-- where the hero's feet are, how far the jump is (0 = standing) and which way it goes
function Sea.hero(): (Vector3, number, number)
	local now = hops()
	if now < 0 then -- comes down from the sky
		local k = math.clamp(-now / 0.35, 0, 1)
		return V(0, platformY(ROUTE[1]) + 26 * (1 - (1 - k) ^ 2), PLATFORM_Z), if k > 0 then 0.6 else 0, 0
	end
	local k = math.floor(now)
	local a, b = stop(k), stop(k + 1)
	local fromX, toX = Sea.platforms[a].x, Sea.platforms[b].x
	local way = math.sign(toX - fromX)
	local u = (now - k - JUMP) / (1 - JUMP)
	if u <= 0 then
		return V(fromX, platformY(a), PLATFORM_Z), 0, way
	end
	local low = Sea.TOP - DEPTH * 0.3 -- the height it jumps from
	local y = low + (Sea.TOP - low) * u + 20 * u * (1 - u)
	return V(fromX + (toX - fromX) * u, y, PLATFORM_Z), u, way
end

-- MOVING ------------------------------------------------------------------------------------------------------------

function Sea.splash(at: Vector3, count: number, power: number)
	for _ = 1, count do
		local drop = drops[nextDrop]
		nextDrop = nextDrop % DROPS + 1
		local angle = rng:NextNumber(0, math.pi * 2)
		local out = rng:NextNumber(2, 7) * power
		drop.from = V(at.X, Sea.level, at.Z) + V(math.cos(angle), 0, math.sin(angle)) * 1.5
		drop.speed = V(math.cos(angle) * out, rng:NextNumber(12, 24) * power, math.sin(angle) * out)
		drop.born = Sea.time
		drop.size = rng:NextNumber(0.5, 1.3)
	end
end

function Sea.hit(shake: number)
	hitAt, hitShake = Sea.time, shake
end

-- everything afloat goes over the wave that runs outwards from the middle
local function waveAt(x: number, z: number): number
	local since = Sea.time - hitAt - math.sqrt(x * x + (z + 10) * (z + 10)) / 55
	return if since > 0 and since < 2 then math.sin(since * 9) * 2.4 * math.exp(-3.2 * since) else 0
end
Sea.waveAt = waveAt

local function stepPeeker(p: Peeker, heroX: number)
	local seat = p.seat
	local t = Sea.time
	p.gone = if seat.taken then (t - seat.taken) / 0.25 else 0
	local up = math.clamp((t - p.late) / 0.35, 0, 1)
	up = 1 - (1 - up) ^ 3
	local cycle = (t + p.late * 9) % (3.4 + p.late * 2)
	if cycle > 3 then -- ducks now and then
		up *= 1 - math.sin(math.min((cycle - 3) / 0.4, 1) * math.pi)
	end
	up *= 1 - math.clamp(p.gone, 0, 1)
	local s = seat.scale
	local at = seat.at
	local y = Sea.level - 3.4 * s + 3.6 * s * up + waveAt(at.X, at.Z) + math.sin(t * 2.2 + p.late * 20) * 0.18
	local look = CFrame.lookAt(V(at.X, y, at.Z), V(at.X * 0.4 + heroX * 0.6, y + 2, at.Z + 22))
	p.parts[1].CFrame = look
	for side = 0, 1 do
		local x = (side * 2 - 1) * 0.85 * s
		p.parts[2 + side * 2].CFrame = look * C(x, 1.35 * s, -1.25 * s)
		p.parts[3 + side * 2].CFrame = look * C(x, 1.42 * s, -1.72 * s)
	end
end

function Sea.step(dt: number)
	Sea.time += dt * Sea.rate
	local t = Sea.time
	Sea.level += ((LOW + (HIGH - LOW) * Sea.tide) - Sea.level) * math.min(dt * 2, 1)
	local level = Sea.level
	for _, slab in slabs do
		slab.part.CFrame = C(0, level - 1, slab.tone)
	end
	for _, l in lumps do
		local y = level + l.y + math.sin(t * 1.5 + l.phase) * 0.35 + waveAt(l.x, l.z)
		l.part.CFrame = C(l.x + math.sin(t * 0.6 + l.phase) * 0.8, y, l.z)
	end
	local heroAt = if Sea.hopFrom then (Sea.hero()) else V(math.sin(t * 0.9) * 12, 0, 0)
	for _, p in peekers do
		if p.gone < 1 or not p.seat.taken then
			stepPeeker(p, heroAt.X)
		end
	end
	for i, platform in Sea.platforms do
		local y = platformY(i)
		local root = C(platform.x, y, PLATFORM_Z)
		for n, part in platform.parts do
			part.CFrame = root * platform.offsets[n]
		end
		local sunk = y < Sea.TOP - DEPTH * 0.7
		if sunk ~= platform.sunk then
			platform.sunk = sunk
			Sea.splash(root.Position, 5, 0.8)
			if sunk and Sea.onSink then
				Sea.onSink(i)
			end
		end
	end
	for _, d in drops do
		local age = t - d.born
		local y = d.from.Y + d.speed.Y * age - 30 * age * age
		if age > 2 or y < level - 2 then
			d.part.CFrame = C(0, -60, 0)
		else
			d.part.Size = Vector3.one * d.size
			d.part.CFrame = C(d.from.X + d.speed.X * age, y, d.from.Z + d.speed.Z * age)
		end
	end
	local jolt = hitShake * math.exp(-9 * (t - hitAt)) * math.cos(38 * (t - hitAt))
	camera.CFrame = C(math.sin(t * 0.3) * 1.3, jolt * 1.1, 0) * EYE
end

-- back to the first frame, for the next time the picture is shown
function Sea.reset()
	Sea.time, Sea.rate, Sea.hopFrom, Sea.leapAt = 1, 1, nil, nil -- 1: the eyes are already up
	hitAt = -100
	for _, seat in Sea.seats do
		seat.taken = nil
	end
	for _, d in drops do
		d.born = -100
	end
end

return Sea
