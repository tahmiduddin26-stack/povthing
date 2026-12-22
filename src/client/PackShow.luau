--!strict
-- The big show for a bought pack: a crate falls from the sky, something inside wants out, it bursts, the gun rises, coins and gems
-- fly into the wallet, and your own hero ends up holding the prize. Beat sheet in VFX.md.
-- It plays on a small round stage high above the hub, built on this client only. The camera tips up into the sky, and there the place
-- changes unseen. So no shop, sign or player can stand in the way, and nobody else notices: they see you stand still for a moment.
-- Everything is saved before it starts, nothing here decides anything. Nearly all of it is worked out from the clock alone,
-- so a skip simply sets the clock. restore() puts camera, controls, screens and light back, whatever ended the show.
--
-- PackShow.init()             once, after UI and Input. Loads what the show needs
-- PackShow.play(spec, done)   done() when it is over, also after stop()
-- PackShow.tap()              what a tap, E, ENTER or pad A does: jump to the end card, then close it
-- PackShow.stop()             ends it at once
-- PackShow.await(productId)   waits until Roblox's own purchase window is closed, never long
-- PackShow.busy() -> boolean  one is on screen
-- PackShow.ready() -> boolean the meshes are there
--
-- Another pack only needs another spec (client/Reveal). `short` starts it shortly before the crate bursts, 2 s in.

local ContentProvider = game:GetService("ContentProvider")
local GuiService = game:GetService("GuiService")
local Lighting = game:GetService("Lighting")
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Remotes = require(Shared.Remotes)
local Rigs = require(Shared.Rigs)
local Bus = require(script.Parent.Bus)
local CameraRig = require(script.Parent.Game.CameraRig)
local Flight = require(script.Parent.Flight)
local Input = require(script.Parent.Input)
local Pieces = require(script.Parent.Pieces)
local Sound = require(script.Parent.Sound)
local State = require(script.Parent.State)
local Strokes = require(script.Parent.Strokes)
local Timeline = require(script.Parent.Timeline)
local UI = require(script.Parent.UI)
local Vfx = require(script.Parent.Vfx)

export type Spec = {
	title: string, -- on the crate's ribbon
	model: string, -- what rises out of the crate, a model with one piece
	name: string, -- the ribbon under it
	gun: string?, -- the same model, when it is a gun the hero can hold and equip. Without it the thing flies into the gem counter
	coins: number, -- what the pack added. The counters run from the profile's amount minus this
	gems: number,
	short: boolean?,
}

type Actor = { part: BasePart, size: Vector3 }
type Shard = { part: BasePart, home: CFrame, speed: Vector3, spin: Vector3 }
type Loot = {
	part: BasePart,
	size: Vector3,
	coin: boolean,
	order: number, -- 1 = the first of its kind to leave
	at: Vector3,
	speed: Vector3,
	turn: CFrame,
	from: number, -- when it jumps out of the crate
	leaves: number, -- when it sets off for the counter
	bend: Vector3,
	gone: boolean,
}
type Counter = { pill: Frame, label: TextLabel, before: number, after: number, count: number, gain: TextLabel }
type Hero = {
	figure: Flight.Figure,
	lift: { [string]: number }, -- how high the root is above the floor in each pose
	gun: number?, -- which part is the gun in its hand
}
type Show = {
	spec: Spec,
	done: () -> (),
	handle: Timeline.Handle?,
	folder: Folder,
	set: Pieces.Set,
	grade: ColorCorrectionEffect,
	conns: { RBXScriptConnection },
	hidden: { ScreenGui },
	root: BasePart?, -- of the real character, held in place
	selected: GuiObject?,
	body: Actor,
	lid: Actor?,
	seam: Part,
	glow: PointLight,
	splits: { { part: Part, at: CFrame, size: Vector3, group: number } },
	stars: { { part: BasePart, angle: number, far: number, late: number } },
	shards: { Shard },
	loot: { Loot },
	prize: Actor,
	shade: Highlight,
	hero: Hero?,
	backdrop: Part,
	rays: Part,
	sun: Decal,
	coins: Counter?,
	gems: Counter?,
	crateRibbon: Frame,
	nameRibbon: Frame,
	hint: TextLabel,
	buttons: { TextButton },
	wear: TextButton?,
	wearLabel: TextLabel?,
	asking: boolean, -- EQUIP is on its way to the server
	leaving: number?, -- the clock when it was closed
	carded: number?, -- the clock when the end card came
	trail: number,
	twinkle: number,
}

local PackShow = {}

-- THE BEATS, in seconds ----------------------------------------------------------------------------------------------

local CUT = 0.32 -- the camera sees only sky: from the hub to the stage
local DROP, LAND = 0.5, 1.15
local THUMPS = { 1.75, 2.15, 2.4 } -- 0.6, 0.4 and 0.25 apart
local HOP = 0.24 -- how long the crate is up after a thump
local GATHER, HOLD, HIT = 2.45, 2.95, 3.2
local ECHO = 0.07
local RISE, TOP, COLOUR = 3.35, 3.95, 4.15
local AIM, VOLLEY = 4.28, 4.5
local FLOW, GEM_FLOW, FLIGHT = 5, 5.6, 0.5 -- coins set off, gems set off, seconds in the air
local FLOW_SPAN = { coins = 0.75, gems = 0.5 }
local REACH, HANDOVER, CATCH = 5.95, 6.1, 6.45
local CARD = 6.9 -- the end card, a skip lands here
local SHORT_FROM = 2
local SKIP_AFTER = 1
local REST = 0.35 -- no closing in the moment the card appears
local UP_TIME, DOWN_TIME = 0.22, 0.34 -- leaving: up into the sky, down onto the roof
local WINDOW_WAIT = 6

-- THE LOOK -----------------------------------------------------------------------------------------------------------

local V, C, A, HEX = Vector3.new, CFrame.new, CFrame.Angles, Color3.fromHex
local ZERO, TINY = Vector3.zero, Vector3.one * 0.05
local PARKED = C(0, 9000, 0)
local ORIGIN = V(0, 1500, 0) -- the middle of the stage's floor, far above the roof
local HERO_AT = V(-9.5, 0, 2.5)
local CRATE = 2.2 -- times the size of the model
local FROM = V(16, 50, -64) -- where the crate comes out of the sky
local TILT = 68 -- degrees the camera tips up from its place in the hub
local GRAVITY = 70
local BIG = 11 -- studs, the longest side of the prize when it hangs over the crate

local WHITE, CREAM = Color3.new(1, 1, 1), HEX("FFF3D0")
local GOLD, ORANGE, RUST, EMBER = HEX("FFC52E"), HEX("FF8420"), HEX("B43A0E"), HEX("5E170A")
local CYAN = HEX("3FE0F5") -- the one accent, late and little
local DUSK = HEX("8F665C") -- the light before the crate lands
local FIRE = { CREAM, GOLD, EMBER, ORANGE } -- every burst: near white, full colour, dark
-- the whole picture behind the crate goes one step on with every blow
local LADDER = {
	{ at = LAND, color = HEX("7A1F12") },
	{ at = THUMPS[1], color = HEX("B83A10") },
	{ at = THUMPS[2], color = HEX("E8620F") },
	{ at = THUMPS[3], color = HEX("FF851C") },
	{ at = HIT, color = HEX("FFB22C") },
}

local T = GameConfig.Assets
local CENTER = Vector2.new(0.5, 0.5)
local COINS, GEMS, STARS = { 10, 16, 24 }, { 5, 8, 12 }, { 4, 6, 9 } -- by quality
local ROCKETS = { 3, 4, 5 }
-- where the shots burst, and in what colour
local SKY = {
	{ at = V(-3, 28, -14), color = ORANGE },
	{ at = V(12, 24, -12), color = GOLD },
	{ at = V(-16, 23, -12), color = CYAN },
	{ at = V(5, 35, -18), color = GOLD },
	{ at = V(22, 31, -16), color = ORANGE },
}
-- cracks of light on the front of the crate, in studs of the model: x, y, length, angle, blow that opens it
local SPLITS = {
	{ 0.95, 0.75, 0.75, 50, 1 },
	{ 1.1, 1.3, 0.6, 115, 1 },
	{ -0.9, 1.35, 0.8, 40, 2 },
	{ -1.15, 0.8, 0.65, 110, 2 },
	{ 0.35, 1.75, 0.6, 70, 2 },
	{ -0.35, 0.5, 0.8, 20, 3 },
	{ 0.45, 0.45, 0.6, 140, 3 },
	{ -0.4, 1.8, 0.5, 125, 3 },
}

local function turn(x: number, y: number?, z: number?): CFrame
	return A(math.rad(x), math.rad(y or 0), math.rad(z or 0))
end

-- where a limb points, seen from the part it hangs on. +X lifts it forward (the same as in client/Flight)
local POSES: { [string]: { [string]: CFrame } } = {
	look = {
		Head = turn(24),
		LeftUpperArm = turn(6, 0, -12),
		RightUpperArm = turn(6, 0, 12),
		LeftUpperLeg = turn(0, 0, -5),
		RightUpperLeg = turn(0, 0, 5),
	},
	brace = {
		UpperTorso = turn(-14),
		Head = turn(8),
		LeftUpperArm = turn(100, -20),
		RightUpperArm = turn(110, 20),
		LeftLowerArm = turn(40),
		RightLowerArm = turn(35),
		LeftUpperLeg = turn(45, 0, -8),
		RightUpperLeg = turn(20, 0, 8),
		LeftLowerLeg = turn(-70),
		RightLowerLeg = turn(-55),
		LeftFoot = turn(25),
		RightFoot = turn(35),
	},
	lean = {
		UpperTorso = turn(-12),
		Head = turn(6, 0, 10),
		LeftUpperArm = turn(14, 0, -30),
		RightUpperArm = turn(14, 0, 30),
		LeftUpperLeg = turn(12, 0, -6),
		RightUpperLeg = turn(-6, 0, 6),
		LeftLowerLeg = turn(-12),
	},
	cheer = {
		Head = turn(18),
		LeftUpperArm = turn(20, 0, -150),
		RightUpperArm = turn(20, 0, 150),
		LeftUpperLeg = turn(0, 0, -10),
		RightUpperLeg = turn(0, 0, 10),
	},
	reach = {
		Head = turn(24),
		LeftUpperArm = turn(10, 0, -35),
		RightUpperArm = turn(150, 0, 12),
		LeftUpperLeg = turn(0, 0, -8),
		RightUpperLeg = turn(0, 0, 8),
	},
	-- the gun up over the shoulder, the other fist on the hip
	hold = {
		UpperTorso = turn(4),
		Head = turn(4, 0, -4),
		RightUpperArm = turn(0, -24) * turn(112),
		LeftUpperArm = turn(-8, 0, -48),
		LeftLowerArm = turn(12, 0, 88),
		LeftUpperLeg = turn(0, 0, -11),
		RightUpperLeg = turn(0, 0, 11),
	},
}
local ACT = { -- when the hero goes into which pose, and how fast
	{ at = -1, pose = "look", time = 0.1 },
	{ at = LAND, pose = "brace", time = 0.1 },
	{ at = LAND + 0.45, pose = "lean", time = 0.3 },
	{ at = GATHER, pose = "brace", time = 0.35 },
	{ at = RISE + 0.45, pose = "cheer", time = 0.3 },
	{ at = REACH, pose = "reach", time = 0.25 },
	{ at = CATCH, pose = "hold", time = 0.12 },
}

type Shot = { at: number, eye: Vector3, look: Vector3, fov: number, way: "out" | "both" | "line" }
local HERO_SHOT: Shot = { at = CARD, eye = HERO_AT + V(2.5, 4, 18.5), look = HERO_AT + V(0, 2.5, 0), fov = 40, way = "both" }
-- the camera is on its way to each of these and arrives at `at`. Before the landing it follows the crate
local SHOTS: { Shot } = {
	{ at = LAND, eye = V(3, 2.4, 30), look = V(0, 5, 0), fov = 50, way = "line" },
	{ at = HOLD, eye = V(-0.5, 3.2, 20), look = V(0, 4.7, 0), fov = 45, way = "line" },
	{ at = HIT, eye = V(-0.5, 3.2, 20), look = V(0, 4.7, 0), fov = 45, way = "line" },
	{ at = HIT + 0.14, eye = V(0, 4.5, 33), look = V(0, 7, 0), fov = 60, way = "out" },
	{ at = AIM, eye = V(-3, 4, 31), look = V(0, 9.6, 0), fov = 50, way = "both" },
	{ at = VOLLEY + 0.4, eye = V(0, 4, 34), look = V(1, 17, 0), fov = 62, way = "out" },
	{ at = FLOW + 0.4, eye = V(-1, 6, 34), look = V(-1.5, 8, 0), fov = 52, way = "both" },
	{ at = HANDOVER - 0.1, eye = V(-2, 6, 33), look = V(-2.5, 7.5, 0), fov = 51, way = "line" },
	HERO_SHOT,
}

local player = Players.LocalPlayer
local rng = Random.new()
local gui: ScreenGui
local current: Show? = nil
local windowClosed = -math.huge -- os.clock() when Roblox's purchase window was closed last

-- SMALL HELPERS ------------------------------------------------------------------------------------------------------

local function part01(t: number, from: number, to: number): number
	return math.clamp((t - from) / (to - from), 0, 1)
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

local function out(k: number): number
	return 1 - (1 - k) ^ 4
end

local function say(name: string, pitch: number?)
	Sound.play(name, nil, pitch)
end

-- client/Sound plays a sound for most of these and lets the music step back
local function beat(name: string, k: number?)
	Bus.fire("Beat", { what = "Pack", beat = name, position = ORIGIN, mine = true, k = k })
end

local moveParts: { BasePart } = {}
local moveFrames: { CFrame } = {}

local function move(part: BasePart, at: CFrame)
	table.insert(moveParts, part)
	table.insert(moveFrames, at)
end

local function flush()
	workspace:BulkMoveTo(moveParts, moveFrames, Enum.BulkMoveMode.FireCFrameChanged)
	table.clear(moveParts)
	table.clear(moveFrames)
end

local function resize(part: BasePart, size: Vector3)
	if (part.Size - size).Magnitude > 0.004 then
		part.Size = size:Max(TINY)
	end
end

-- EFFECTS made of the shared pieces, standing upright so that the low camera sees their full shape ----------------------

-- long needles all round, a few long and many short, some dark
local function fan(set: Pieces.Set, at: Vector3, count: number, length: number, width: number, stay: number)
	for i = 1, count do
		local seat = C(at) * A(0, 0, (i + rng:NextNumber(-0.3, 0.3)) / count * math.pi * 2)
		local long = length * (if i % 4 == 1 then 1 elseif i % 2 == 1 then rng:NextNumber(0.6, 0.75) else rng:NextNumber(0.34, 0.5))
		local wide = width * (0.6 + 0.4 * long / length)
		local needle = Pieces.take(set, "Blob", FIRE[(i - 1) % #FIRE + 1], seat * C(0, 1, 0), V(wide, 2, 0.5))
		Pieces.go(needle, 0.08, seat * C(0, long / 2, 0), V(wide, long, 0.5), "out")
		Pieces.go(needle, 0.24, seat * C(0, long * 0.64, 0), V(0.05, long * 0.9, 0.4), "in", nil, stay * rng:NextNumber(0.6, 1.1))
	end
end

local function halo(set: Pieces.Set, at: Vector3, color: Color3, radius: number, time: number, wait: number?)
	local plate = Pieces.take(set, "Flat", color, C(at) * A(math.pi / 2, 0, 0), V(1, 0.05, 1), { texture = T.Shockwave, clear = 1 })
	Pieces.go(plate, 0.001, nil, V(3, 0.05, 3), "line", 0, wait)
	Pieces.go(plate, time, nil, V(radius * 2, 0.05, radius * 2), "out", 1, (wait or 0) + 0.002)
end

-- a shot bursts in the sky: a white blob, goo flies out, hangs, drips down
local function firework(set: Pieces.Set, at: Vector3, color: Color3, count: number)
	local core = Pieces.take(set, "Blob", CREAM, C(at), V(2, 2, 2))
	Pieces.go(core, 0.06, nil, V(8, 8, 3), "out")
	Pieces.go(core, 0.14, nil, TINY, "in", nil, 0.07)
	local tones = { color, color:Lerp(WHITE, 0.65), color:Lerp(EMBER, 0.45) }
	for i = 1, count do
		local angle = (i + rng:NextNumber(-0.25, 0.25)) / count * math.pi * 2
		local reach = rng:NextNumber(5, 9.5)
		local big = rng:NextNumber(1, 1.9)
		local there = at + V(math.cos(angle) * reach, math.sin(angle) * reach, rng:NextNumber(-2, 3))
		local drop = Pieces.take(set, "Blob", tones[(i - 1) % 3 + 1], C(at) * A(0, 0, angle), V(big, big, big))
		Pieces.go(drop, 0.26, C(there) * A(0, 0, angle), V(big * 1.7, big * 0.7, big), "out")
		Pieces.go(drop, rng:NextNumber(0.4, 0.65), C(there - V(0, rng:NextNumber(3, 7), 0)), V(0.05, 0.5, 0.05), "in", nil, 0.28)
	end
	halo(set, at, color:Lerp(WHITE, 0.5), 10, 0.4)
	Vfx.emit("Stars", ORIGIN + at, color, 5, Strokes.share(8, Vfx.quality()))
end

-- WHERE THINGS ARE at a moment ------------------------------------------------------------------------------------------

-- the crate: its frame, how it is squashed, and how far the lid is open
local function crateAt(t: number): (CFrame, Vector3, number)
	if t < LAND then
		local u = part01(t, DROP, LAND)
		local at = V(FROM.X * (1 - u), FROM.Y * (1 - u * u), FROM.Z * (1 - u))
		return C(ORIGIN + at) * A(0, (1 - u) * 2.5, math.sin(u * 9) * 0.18 * (1 - u)), V(0.9, 1.14, 0.9), 0
	end
	local since = t - LAND
	local squash = 0.32 * math.exp(-9 * since) * math.cos(24 * since)
	local up, lean, lid, shiver = 0, 0, 0, 0
	for i, at in THUMPS do
		local x = (t - at) / HOP
		if x > 0 and x < 1 then
			local k = math.sin(math.pi * x)
			up += (0.5 + 0.45 * i) * k
			lean += (if i % 2 == 0 then -1 else 1) * (0.05 + 0.03 * i) * k
			lid += (0.2 + 0.12 * i) * k
		elseif x >= 1 then
			local after = (x - 1) * HOP
			squash += (0.07 + 0.04 * i) * math.exp(-14 * after) * math.cos(26 * after)
		end
	end
	local fill = smooth(part01(t, GATHER, HOLD))
	if t < HOLD then
		shiver = fill * 0.15
	else
		squash = 0 -- nothing moves
	end
	local swell = 1 + 0.12 * fill
	local frame = C(ORIGIN + V(math.sin(t * 95) * shiver, up, 0)) * A(0, 0, lean + math.sin(t * 81) * shiver * 0.15)
	return frame, V(1 + squash * 0.6, 1 - squash, 1 + squash * 0.6) * swell, math.max(lid, 0.2 * fill)
end

-- what rises out of the crate: its middle, and 0..1 of its big size. It turns once and stops with its side to the camera
local function prizeAt(t: number): (CFrame, number)
	local up = out(part01(t, RISE, TOP))
	local yaw = -math.pi / 2 - math.pi * 2 * (1 - smooth(part01(t, RISE, COLOUR)))
	local aim = 1.2 * smooth(part01(t, AIM, VOLLEY - 0.05)) - 0.9 * smooth(part01(t, VOLLEY + 0.5, FLOW + 0.2))
	local kick = if t >= VOLLEY then math.exp(-9 * (t - VOLLEY)) else 0
	local bob = math.sin(t * 3) * 0.25
	return C(ORIGIN + V(0, 3 + 7.5 * up + bob - 2.2 * kick, 0)) * A(0, yaw, 0) * A(aim + 0.25 * kick, 0, 0), 0.25 + 0.75 * up
end

local function ladderAt(t: number): Color3
	local fade = if Vfx.calm() then 0.35 else 0.07
	local color = LADDER[1].color
	for _, step in LADDER do
		color = color:Lerp(step.color, part01(t, step.at, step.at + fade))
	end
	return color
end

-- how dark the light is: dusk while it falls, a little less on the ground, darkest in the hold, gone with the hit
local function duskAt(t: number): number
	if t < LAND then
		return smooth(part01(t, 0, 0.3))
	elseif t < HIT then
		return 0.45 + 0.35 * smooth(part01(t, GATHER, HOLD))
	end
	return 0
end

local function shotAt(t: number): (Vector3, Vector3, number)
	local first = SHOTS[1]
	if t <= first.at then
		local u = part01(t, DROP, LAND)
		local at = crateAt(t).Position - ORIGIN
		return first.eye, at:Lerp(first.look, u * u) + V(0, 2.5 * (1 - u), 0), 40 + 10 * u
	end
	for i = 2, #SHOTS do
		local a, b = SHOTS[i - 1], SHOTS[i]
		if t < b.at then
			local k = part01(t, a.at, b.at)
			k = if b.way == "out" then out(k) elseif b.way == "both" then smooth(k) else k
			local fov = a.fov + (b.fov - a.fov) * k
			for _, blow in THUMPS do -- every blow pulls the picture closer for a moment
				if t >= blow then
					fov -= 3.5 * math.exp(-10 * (t - blow)) * (1 - part01(t, GATHER, HOLD))
				end
			end
			return a.eye:Lerp(b.eye, k), a.look:Lerp(b.look, k), fov
		end
	end
	return HERO_SHOT.eye, HERO_SHOT.look, HERO_SHOT.fov
end

-- CAMERA -------------------------------------------------------------------------------------------------------------

-- the hub's own picture, tipped up by a part of TILT
local function hubPicture(dt: number, up: number)
	CameraRig.follow(dt, false)
	local camera = workspace.CurrentCamera
	camera.CFrame *= A(math.rad(TILT * up), 0, 0)
end

local function direct(dt: number)
	local show = current
	local handle = show and show.handle
	if not show or not handle then
		CameraRig.follow(dt, false)
		return
	end
	local t = handle.clock
	local gone = if show.leaving then t - show.leaving else 0
	if t < CUT then
		hubPicture(dt, (t / CUT) ^ 2)
		return
	elseif gone > UP_TIME then
		hubPicture(dt, 1 - out(part01(gone, UP_TIME, UP_TIME + DOWN_TIME)))
		return
	end
	local eye, look, fov = shotAt(t)
	-- square screens see less to the sides, so step back a little
	local view = workspace.CurrentCamera.ViewportSize
	local back = math.clamp(1.7 / (view.X / math.max(view.Y, 1)), 1, 1.35)
	eye = look + (eye - look) * V(back, 1, back)
	local up = math.rad(45) * (gone / UP_TIME) ^ 2
	CameraRig.shot(CFrame.lookAt(ORIGIN + eye, ORIGIN + look) * A(up, 0, 0), ORIGIN + look, fov)
end

-- BUILDING THE STAGE ---------------------------------------------------------------------------------------------------

local function newPart(show: Show, shape: Enum.PartType, color: Color3, size: Vector3, at: CFrame, neon: boolean): Part
	local part = Instance.new("Part")
	part.Anchored = true
	part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
	part.TopSurface, part.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	part.Shape = shape
	part.Material = if neon then Enum.Material.Neon else Enum.Material.SmoothPlastic
	part.Color = color
	part.Size = size
	part.CFrame = at
	part.Parent = show.folder
	return part
end

-- one mesh, or nil while it is not uploaded or did not load
local function mesh(show: Show, model: string, piece: string, scale: number): Actor?
	local rig = Rigs.models[model]
	local store = ReplicatedStorage:FindFirstChild("Models")
	if not rig or not store or not store:FindFirstChild(`{model}__{piece}`) then
		return nil
	end
	local part = Models.piece(model, piece)
	local size = rig.pieces[piece].size * scale
	part.Size = size
	part.CFrame = PARKED
	part.Parent = show.folder
	return { part = part, size = size }
end

local function meshOr(show: Show, model: string, scale: number, color: Color3): Actor
	return mesh(show, model, "Body", scale)
		or { part = newPart(show, Enum.PartType.Ball, color, Vector3.one * scale, PARKED, true), size = Vector3.one * scale }
end

local function buildFloor(show: Show)
	local flat = A(0, 0, math.pi / 2)
	for _, ring in { { 31, 3, EMBER, -0.3 }, { 29.5, 3, ORANGE, -0.15 }, { 27.5, 3, CREAM, 0 }, { 14, 3, GOLD, 0.06 }, { 12.8, 3, CREAM, 0.12 } } :: { any } do
		local size = V(ring[2], ring[1] * 2, ring[1] * 2)
		newPart(show, Enum.PartType.Cylinder, ring[3], size, C(ORIGIN + V(0, ring[4] - ring[2] / 2, 0)) * flat, false)
	end
end

local function buildCrate(show: Show)
	for _, s in SPLITS do
		table.insert(show.splits, {
			part = newPart(show, Enum.PartType.Block, CREAM, TINY, PARKED, true),
			at = C(s[1] * CRATE, s[2] * CRATE, -1.74 * CRATE) * A(0, 0, math.rad(s[4])),
			size = V(s[3], 0.13, 0.12) * CRATE,
			group = s[5],
		})
	end
	for i = 1, STARS[Vfx.quality()] do
		local star = meshOr(show, "LootStar", 1.1, GOLD)
		table.insert(show.stars, { part = star.part, angle = i * 2.4, far = rng:NextNumber(17, 25), late = rng:NextNumber(0, 0.3) })
	end
	-- the pieces it bursts into. Two of them come right at the camera
	local rig = Rigs.models.PackCrate
	local eye = V(0, 4.5, 33)
	for name, piece in if rig then rig.pieces else {} do
		local actor = mesh(show, "PackCrate", name, CRATE)
		if actor then
			local at = A(0, math.pi, 0) * (piece.center * CRATE)
			local away = V(at.X, 0, at.Z)
			away = if away.Magnitude > 0.5 then away.Unit else V(0, 0, -1)
			local speed = away * rng:NextNumber(16, 28) + V(0, rng:NextNumber(20, 36), 0)
			if name == "Extra" then
				speed = (eye + V(5, 2, 0) - at) / 0.55 + V(0, GRAVITY * 0.27, 0)
			elseif name == "LegR" then
				speed = (eye + V(-6, 0, 0) - at) / 0.65 + V(0, GRAVITY * 0.32, 0)
			end
			local spin = V(rng:NextNumber(-9, 9), rng:NextNumber(-9, 9), rng:NextNumber(-9, 9))
			table.insert(show.shards, { part = actor.part, home = C(at) * A(0, math.pi, 0), speed = speed, spin = spin })
		end
	end
	local lid = show.lid
	if lid then
		local center = Rigs.models.LootSkyCrate.pieces.Head.center * CRATE
		local home = A(0, math.pi, 0) * C(center)
		table.insert(show.shards, { part = lid.part, home = home, speed = V(-14, 52, -16), spin = V(-3, 2, 2.5) })
	end
end

local function buildLoot(show: Show)
	local quality = Vfx.quality()
	local function add(coin: boolean, count: number)
		for i = 1, count do
			local actor = if coin then meshOr(show, "LootCoin", 1.5, GOLD) else meshOr(show, if i % 3 == 0 then "LootGemLarge" else "LootGemMedium", 1.5, CYAN)
			local angle = rng:NextNumber(0, math.pi * 2)
			local wide = rng:NextNumber(4, 15)
			local starts = if coin then FLOW else GEM_FLOW
			local span = if coin then FLOW_SPAN.coins else FLOW_SPAN.gems
			table.insert(show.loot, {
				part = actor.part,
				size = actor.size,
				coin = coin,
				order = i,
				at = V(0, 3.5, 0),
				speed = V(math.cos(angle) * wide, rng:NextNumber(30, 52), math.sin(angle) * wide * 0.8 + 2),
				turn = A(rng:NextNumber(-0.4, 0.4), rng:NextNumber(0, 6), rng:NextNumber(-0.4, 0.4)),
				from = HIT + 0.45 * (i - 1) / count,
				leaves = starts + span * (i - 1) / math.max(count - 1, 1),
				bend = V(rng:NextNumber(-9, 9), rng:NextNumber(6, 14), rng:NextNumber(4, 12)),
				gone = false,
			})
		end
	end
	if show.spec.coins > 0 then
		add(true, COINS[quality])
	end
	if show.spec.gems > 0 then
		add(false, GEMS[quality])
	end
end

-- how far the lowest visible part hangs below the root in a pose
local function depthOf(figure: Flight.Figure, pose: string, gun: number?): number
	local low = 0
	for i, at in figure.poses[pose] do
		local part = figure.parts[i]
		if i ~= gun and part.Transparency < 1 then
			local half = part.Size / 2
			local reach = math.abs(at.RightVector.Y) * half.X + math.abs(at.UpVector.Y) * half.Y + math.abs(at.LookVector.Y) * half.Z
			low = math.max(low, reach - at.Position.Y)
		end
	end
	return low
end

local function buildHero(show: Show)
	local gun = show.spec.gun
	local fine, figure = pcall(Flight.double, player, show.folder, POSES, gun)
	if not fine then
		warn(`[PackShow] no hero: {figure}`)
		return
	elseif not figure then
		return
	end
	local hero: Hero = { figure = figure, lift = {}, gun = nil }
	for i, part in figure.parts do
		if gun and part.Name == `{gun}__Body` then
			hero.gun = i
			part.Transparency = 1 -- the big one flies here and stays
		end
	end
	for name in POSES do
		hero.lift[name] = depthOf(figure, name, hero.gun)
	end
	show.hero = hero
end

-- THE SCREEN -----------------------------------------------------------------------------------------------------------

local function buildCounter(icon: string, side: number, after: number, gain: number, count: number): Counter
	local place = { AnchorPoint = Vector2.new(if side < 0 then 1 else 0, 0), Position = UDim2.new(0.5, side * 12, 0, 14) }
	local pill, label = UI.pill({
		Icon = icon,
		Color = RUST,
		Text = UI.number(after - gain),
		TextSize = 38,
		AnchorPoint = place.AnchorPoint,
		Position = place.Position,
		Size = UDim2.fromOffset(226, 56),
		ZIndex = 5,
		Parent = gui,
	})
	local plus = UI.label({
		Text = `+{UI.number(gain)}`,
		TextSize = 32,
		Role = "title",
		Color = GOLD,
		AnchorPoint = place.AnchorPoint,
		Position = place.Position + UDim2.fromOffset(0, 62),
		Size = UDim2.fromOffset(226, 40),
		Visible = false,
		ZIndex = 5,
		Parent = gui,
	})
	return { pill = pill, label = label, before = after - gain, after = after, count = count, gain = plus }
end

local function buildRibbon(text: string, color: Color3): Frame
	return (
		UI.ribbon({
			Text = text,
			Color = color,
			TextSize = 58,
			AnchorPoint = CENTER,
			Position = UDim2.new(0.5, 0, 1, -158),
			Size = UDim2.fromOffset(math.clamp(UI.textWidth(text, 58, "title") + 120, 340, 760), 78),
			Visible = false,
			ZIndex = 6,
			Parent = gui,
		})
	)
end

local function hintText(): string
	return if Input.mode() == "Touch" then "TAP TO SKIP" else `{Input.glyph("Next")} TO SKIP`
end

local leave: (Show) -> ()

local function askWear(show: Show)
	local button, label, gun = show.wear, show.wearLabel, show.spec.gun
	if not button or not label or not gun or not button.Visible or show.asking or show.leaving then
		return
	end
	show.asking = true
	label.Text = "..."
	task.spawn(function()
		local remote = Remotes.func("HubAction") :: any
		local called, ok = pcall(function(): any
			return (remote:InvokeServer("EquipGun", { id = gun }))
		end)
		if current ~= show or show.leaving then
			return
		end
		show.asking = false
		if called and ok == true then
			label.Text = "EQUIPPED!"
			say("CardPick")
			leave(show)
		else
			label.Text = "EQUIP"
			UI.sound("Error")
			UI.shake(button)
		end
	end)
end

local function buildButtons(show: Show, gun: string?)
	local profile = State.profile
	local wearable = gun ~= nil and profile ~= nil and profile.guns[gun] ~= nil and profile.gun ~= gun
	if wearable then
		local wear, label = UI.button({
			Name = "Equip",
			Text = "EQUIP",
			Variant = "yellow",
			TextSize = 52,
			AnchorPoint = Vector2.new(1, 1),
			Position = UDim2.new(0.5, -12, 1, -24),
			Size = UDim2.fromOffset(300, 82),
			Selectable = false,
			Visible = false,
			ZIndex = 7,
			OnClick = function()
				askWear(show)
			end,
			Parent = gui,
		})
		Input.chip(wear, "Wear", { Position = UDim2.new(1, -8, 0, 4) })
		show.wear, show.wearLabel = wear, label
		table.insert(show.buttons, wear)
	end
	local go = UI.button({
		Name = "Continue",
		Text = "CONTINUE",
		Variant = "orange",
		TextSize = 44,
		AnchorPoint = Vector2.new(if wearable then 0 else 0.5, 1),
		Position = UDim2.new(0.5, if wearable then 12 else 0, 1, -24),
		Size = UDim2.fromOffset(300, 82),
		Selectable = false,
		Visible = false,
		ZIndex = 7,
		OnClick = function()
			leave(show)
		end,
		Parent = gui,
	})
	Input.chip(go, "Next", { Position = UDim2.new(1, -8, 0, 4) })
	table.insert(show.buttons, go)
end

local function countTo(counter: Counter?, share: number)
	if counter then
		counter.label.Text = UI.number(if share >= 1 then counter.after else math.floor(counter.before + (counter.after - counter.before) * share))
	end
end

-- EVERY FRAME ----------------------------------------------------------------------------------------------------------

local function stepCrate(show: Show, t: number)
	if t >= HIT then
		return -- burst: the beat has put it away
	end
	local frame, squash, open = crateAt(t)
	local base = frame * A(0, math.pi, 0) -- models face -Z, the camera stands at +Z
	local pieces = Rigs.models.LootSkyCrate.pieces
	resize(show.body.part, show.body.size * squash)
	move(show.body.part, base * C(pieces.Body.center * CRATE * squash))
	local lid = show.lid
	if lid then
		local joint = pieces.Head.joint
		resize(lid.part, lid.size * squash)
		move(lid.part, base * C(joint * CRATE * squash) * A(open, 0, 0) * C((pieces.Head.center - joint) * CRATE * squash))
	end
	local lit = t >= THUMPS[1]
	if lit then
		local tone = ladderAt(t):Lerp(CREAM, 0.7)
		resize(show.seam, V(3.45 * CRATE * squash.X, 0.25 + open * 7, 3.45 * CRATE * squash.Z))
		move(show.seam, base * C(0, (2.15 * CRATE + open * 2) * squash.Y, 0) * A(open * 0.5, 0, 0))
		show.seam.Color = tone
		show.glow.Color = tone
		show.glow.Brightness = 1.5 + 9 * open + 2 * part01(t, GATHER, HOLD)
	end
	for _, split in show.splits do
		local k = out(part01(t, THUMPS[split.group], THUMPS[split.group] + 0.08))
		if k > 0 then
			resize(split.part, split.size * V(k, 0.6 + k * 0.4 + part01(t, GATHER, HOLD), 1))
			move(split.part, base * C(split.at.Position * squash) * split.at.Rotation)
		end
	end
end

local function stepStars(show: Show, t: number)
	for _, star in show.stars do
		local k = part01(t, THUMPS[1] + star.late, HOLD - 0.04)
		if k > 0 and k < 1 then
			local far = star.far * (1 - k * k) + 1
			local angle = star.angle + k * k * 2.2
			local at = V(math.cos(angle) * far, 3 + math.sin(angle) * far * 0.55 + 4 * (1 - k), 1)
			at = V(at.X, math.max(at.Y, 1), at.Z)
			move(star.part, C(ORIGIN + at) * A(1.2, t * 7 + star.angle, 0))
		else
			move(star.part, PARKED)
		end
	end
end

local function stepShards(show: Show, t: number)
	local s = t - HIT
	if s < 0 then
		return
	end
	for _, shard in show.shards do
		local at = shard.home.Position + shard.speed * s - V(0, GRAVITY / 2 * s * s, 0)
		if s > 1.6 or at.Y < -25 then
			move(shard.part, PARKED)
		else
			local spin = shard.spin * s
			move(shard.part, C(ORIGIN + at) * A(spin.X, spin.Y, spin.Z) * shard.home.Rotation)
		end
	end
end

-- a point in the world that lies under a counter on the screen
local function under(counter: Counter): Vector3
	local middle = counter.pill.AbsolutePosition + counter.pill.AbsoluteSize * Vector2.new(0.2, 0.5)
	local ray = workspace.CurrentCamera:ScreenPointToRay(middle.X, middle.Y)
	return ray.Origin + ray.Direction * 12
end

local function arrive(counter: Counter, item: Loot)
	local share = item.order / counter.count
	countTo(counter, share)
	UI.pop(counter.label, 1.12)
	say(if item.coin then "Coin" else "Gem", 1 + share * 0.6)
end

local function stepLoot(show: Show, t: number, dt: number)
	for _, item in show.loot do
		if item.gone or t < item.from then
			continue
		end
		local counter = if item.coin then show.coins else show.gems
		if t < item.leaves or not counter then
			item.speed -= V(0, GRAVITY * dt, 0)
			item.at += item.speed * dt
			if item.at.Y < 0.7 and item.speed.Y < 0 then -- bounces once or twice, then lies there
				local v = item.speed
				item.at = V(item.at.X, 0.7, item.at.Z)
				item.speed = if v.Y < -9 then V(v.X * 0.5, -v.Y * 0.32, v.Z * 0.5) else ZERO
			end
			local spin = if item.speed == ZERO then item.at.X else t * 8 + item.order
			move(item.part, C(ORIGIN + item.at) * A(0, spin, 0) * item.turn)
			continue
		end
		local k = part01(t, item.leaves, item.leaves + FLIGHT)
		if k >= 1 then
			item.gone = true
			move(item.part, PARKED)
			arrive(counter, item)
			continue
		end
		local from = ORIGIN + item.at
		local goal = under(counter)
		local way = k * k * (1.5 - 0.5 * k)
		local bend = from + item.bend
		local at = from:Lerp(bend, way):Lerp(bend:Lerp(goal, way), way)
		resize(item.part, item.size * (1 - 0.72 * way))
		move(item.part, C(at) * A(0, t * 12, 0) * item.turn)
	end
end

local function stepHero(show: Show, t: number): CFrame?
	local hero = show.hero
	if not hero then
		return nil
	end
	local index = 1
	for i, act in ACT do
		if t >= act.at then
			index = i
		end
	end
	local act = ACT[index]
	local before = ACT[math.max(index - 1, 1)].pose
	local pose = act.pose
	if pose == "hold" and not hero.gun then
		pose = "cheer"
	end
	local k = smooth(part01(t, act.at, act.at + act.time))
	local hop = 0
	if act.pose == "cheer" then
		hop = math.abs(math.sin((t - act.at) * 6.5)) * 0.9
	elseif act.pose == "hold" then
		hop = math.sin(math.pi * part01(t, CATCH, CATCH + 0.28)) * 1.1
	end
	local lift = hero.lift[before] + (hero.lift[pose] - hero.lift[before]) * k
	local at = ORIGIN + HERO_AT + V(0, lift + hop, 0)
	local front = V(11, 0, 9):Lerp(V(2.5, 0, 18), smooth(part01(t, REACH, CATCH)))
	local sway = math.sin((t - CATCH) * 1.4) * 0.03 * part01(t, CARD, CARD + 1)
	local root = CFrame.lookAt(at, at + front) * A(0, sway, 0)
	local a, b = hero.figure.poses[before], hero.figure.poses[pose]
	local hand: CFrame? = nil
	for i, part in hero.figure.parts do
		local frame = root * a[i]:Lerp(b[i], k)
		if i == hero.gun then
			hand = frame
		else
			move(part, frame)
		end
	end
	return hand
end

local function stepPrize(show: Show, t: number, hand: CFrame?)
	local prize = show.prize
	if t < RISE then
		return
	end
	local frame, share = prizeAt(t)
	local size = prize.size * share
	local k = smooth(part01(t, HANDOVER, CATCH))
	if k > 0 then
		local hero = show.hero
		local goal, small = hand, if hero and hero.gun then hero.figure.parts[hero.gun].Size else size
		if not goal then -- no hand to hold it: into the gem counter
			if k >= 1 or not show.gems then
				move(prize.part, PARKED)
				return
			end
			goal, small = C(under(show.gems)), prize.size * 0.05
		end
		frame = frame:Lerp(goal :: CFrame, k) + V(0, math.sin(math.pi * k) * 2.5, 0)
		size = size:Lerp(small, k)
	end
	resize(prize.part, size)
	move(prize.part, frame)
end

local function stepScenery(show: Show, t: number)
	local show_ = part01(t, LAND, LAND + 0.28)
	local wide = 480 * out(show_)
	if show.leaving then
		wide *= 1 - part01(t, show.leaving, show.leaving + UP_TIME * 0.8) ^ 2
	end
	show.backdrop.Color = ladderAt(t)
	resize(show.backdrop, V(1, wide, wide))
	local _, look = shotAt(math.max(t, LAND))
	move(show.rays, if show.leaving or t < LAND then PARKED else C(ORIGIN + V(look.X * 2, look.Y, -96)) * A(0, 0, t * 0.12))
	show.sun.Transparency = 0.86 - 0.36 * part01(t, HIT, HIT + 0.05) - 0.03 * #THUMPS * part01(t, THUMPS[1], THUMPS[3])
	local dusk = duskAt(t)
	show.grade.Enabled = dusk > 0.01
	show.grade.TintColor = WHITE:Lerp(DUSK, dusk)
end

local finish: (Show) -> ()

local function step(show: Show, handle: Timeline.Handle, dt: number)
	local t = handle.clock
	if show.leaving and t - show.leaving >= UP_TIME + DOWN_TIME then
		handle:cancel()
		finish(show)
		return
	end
	stepCrate(show, t)
	stepStars(show, t)
	stepShards(show, t)
	stepLoot(show, t, math.min(dt, 0.05))
	stepPrize(show, t, stepHero(show, t))
	stepScenery(show, t)
	flush()
	if t > DROP and t < LAND and t - show.trail > 0.025 then -- goo and stars stay behind the falling crate
		show.trail = t
		local at = crateAt(t).Position - ORIGIN + V(rng:NextNumber(-3, 3), rng:NextNumber(3, 9), 0)
		local big = rng:NextNumber(2, 4)
		local drop = Pieces.take(show.set, "Blob", if rng:NextInteger(1, 3) == 1 then CREAM else ORANGE, C(at), V(big, big, big))
		Pieces.go(drop, 0.5, C(at + V(0, -1.5, 0)), TINY, "in")
		Vfx.emit("Stars", ORIGIN + at, GOLD, 5, 1)
	elseif t > CARD and not show.leaving and t - show.twinkle > 1.3 then -- the end stays nearly still: one glint now and then
		show.twinkle = t
		Vfx.emit("Flare", show.prize.part.Position + V(rng:NextNumber(-1, 1), rng:NextNumber(0, 2), 1), WHITE, 3, 1)
	end
	show.hint.Visible = t >= SKIP_AFTER and t < CARD
end

-- THE BEATS --------------------------------------------------------------------------------------------------------------

local function onLand(show: Show)
	local set, quality = show.set, Vfx.quality()
	Vfx.shake(0.75, 0.4)
	Strokes.cracks(set, EMBER, 15, Strokes.share(8, quality), 3, 0.7, 0.12, 1.4)
	Strokes.dust(set, CREAM, Strokes.share(16, quality), 8, 24, 2.2, 0.55)
	Strokes.ring(set, GOLD, 5, 24, 0.45)
	halo(set, V(0, 4, -5), GOLD, 20, 0.4)
	Vfx.emit("Stars", ORIGIN + V(0, 6, 3), GOLD, 6, Strokes.share(10, quality))
	UI.unroll(show.crateRibbon, 0.2)
	beat("land")
end

local function onThump(show: Show, i: number)
	local set, quality = show.set, Vfx.quality()
	Vfx.shake(0.2 + 0.12 * i, 0.2)
	fan(set, V(0, 5.5, -4.5), Strokes.share(8 + 3 * i, quality), 9 + 3.5 * i, 1.1, 0.12)
	Strokes.dust(set, CREAM, Strokes.share(6 + i, quality), 7, 12 + i, 1.4, 0.35)
	beat("thump", i)
end

local function onGather(show: Show)
	Strokes.pull(show.set, GOLD, Strokes.share(20, Vfx.quality()), 24, HOLD - GATHER - 0.05, 1.1)
	UI.rollUp(show.crateRibbon)
	beat("gather")
end

local function onHit(show: Show)
	local set, quality = show.set, Vfx.quality()
	Vfx.flash(CREAM, 0.9, 0.22, true)
	Vfx.shake(1.1, 0.55)
	for _, thing in show.splits do
		thing.part.CFrame = PARKED
	end
	show.seam.CFrame = PARKED
	show.body.part.CFrame = PARKED
	local core = Pieces.take(set, "Blob", CREAM, C(0, 5, -2), V(4, 4, 4))
	Pieces.go(core, 0.07, nil, V(24, 24, 6), "out")
	Pieces.go(core, 0.16, nil, TINY, "in", nil, 0.09)
	fan(set, V(0, 5, -4), Strokes.share(26, quality), 34, 2.4, 0.16)
	halo(set, V(0, 5, -3), WHITE, 30, 0.45)
	Strokes.star(set, FIRE, Strokes.share(12, quality), 24, 2, 0.4, 0.12)
	if #show.shards <= 1 then -- the pieces are not uploaded yet: plain boards
		for i = 1, Strokes.share(14, quality) do
			local angle = i / 14 * math.pi * 2
			local way = V(math.cos(angle), math.abs(math.sin(angle)) + 0.3, 0.9)
			local board = Pieces.take(set, "Block", if i % 3 == 0 then CREAM else ORANGE, C(way * 3) * A(i, i, 0), V(3, 1, 0.5), { dull = true })
			Pieces.go(board, 0.5, C(way * 24) * A(i * 3, i * 5, i), nil, "out")
			Pieces.go(board, 0.3, C(way * 26 - V(0, 14, 0)) * A(i * 4, i * 6, i), TINY, "in", nil, 0.5)
		end
	end
	beat("hit")
end

local function onEcho(show: Show)
	local set, quality = show.set, Vfx.quality()
	halo(set, V(0, 5, -3.5), CYAN, 38, 0.75)
	Strokes.ring(set, CYAN, 6, 28, 0.6)
	Strokes.dust(set, CREAM, Strokes.share(14, quality), 8, 26, 2.4, 0.6)
	Vfx.emit("Stars", ORIGIN + V(0, 7, 2), GOLD, 8, Strokes.share(16, quality))
end

local function onColour(show: Show)
	local at = prizeAt(COLOUR).Position - ORIGIN
	show.shade.FillTransparency = 1
	halo(show.set, at + V(0, 0, -4), WHITE, 17, 0.4)
	fan(show.set, at + V(0, 0, -5), Strokes.share(12, Vfx.quality()), 15, 1.2, 0.1)
	Vfx.emit("Flare", ORIGIN + at + V(4, 2, 4), WHITE, 9, 1)
	Vfx.shake(0.25, 0.2)
	UI.unroll(show.nameRibbon, 0.2)
	beat("reveal")
end

local function onVolley(show: Show)
	local frame = prizeAt(VOLLEY)
	local tip = (frame * C(0, 0.6, -show.prize.size.Z * 0.5)).Position - ORIGIN
	show.shade.Enabled = false
	Vfx.shake(0.5, 0.25)
	for i = 1, ROCKETS[Vfx.quality()] do
		local goal = SKY[i].at
		local seat = CFrame.lookAt(tip, goal)
		local time = 0.2 + 0.07 * i
		for l, tone in { SKY[i].color, CREAM } do -- a long coloured drop with a bright heart
			local wide = if l == 1 then 1.5 else 0.8
			local shot = Pieces.take(show.set, "Blob", tone, seat, V(wide, wide, 4))
			Pieces.go(shot, time, C(goal) * seat.Rotation, V(wide, wide, 7), "line")
			Pieces.go(shot, 0.03, nil, TINY, "line", nil, time)
		end
	end
	Vfx.emit("Burst", ORIGIN + tip, GOLD, 9, 1)
	fan(show.set, tip + V(0, 0, -1), Strokes.share(8, Vfx.quality()), 9, 1, 0.05)
	say("Cannon")
	say(show.spec.gun or "GunScatter")
	beat("volley")
end

local function onCatch(show: Show)
	local set, quality = show.set, Vfx.quality()
	local at = HERO_AT + V(0, 5, -3)
	halo(set, at, CREAM, 15, 0.45)
	fan(set, at, Strokes.share(14, quality), 13, 1.2, 0.1)
	Vfx.emit("Stars", ORIGIN + at + V(0, 2, 4), GOLD, 5, Strokes.share(12, quality))
	Vfx.shake(0.3, 0.2)
	say("Cheer")
	beat("catch")
end

-- everything as it must be at the end, whether it was watched or skipped
local function onCard(show: Show)
	show.carded = CARD
	Pieces.close(show.set)
	for _, item in show.loot do
		item.gone = true
		item.part.CFrame = PARKED
	end
	for _, list in { show.shards, show.stars, show.splits } :: { any } do
		for _, thing in list do
			thing.part.CFrame = PARKED
		end
	end
	show.body.part.CFrame = PARKED
	show.seam.CFrame = PARKED
	show.shade.Enabled = false
	for _, counter in { show.coins or false, show.gems or false } do
		if counter then
			countTo(counter, 1)
			counter.gain.Visible = true
		end
	end
	show.crateRibbon.Visible = false
	if not show.nameRibbon.Visible then
		UI.unroll(show.nameRibbon, 0.2)
	end
	for i, button in show.buttons do
		UI.rise(button, 24 + 10 * i, 0.2)
	end
	beat("card")
end

local function beatsOf(show: Show): { Timeline.Beat }
	local function on(at: number, fn: () -> (), keep: boolean?): Timeline.Beat
		return { at = at, run = fn, keep = keep }
	end
	local beats = {
		on(0, function()
			say("Swing", 0.8)
		end),
		on(CUT + 0.02, function()
			Vfx.emit("Flare", ORIGIN + FROM + V(0, 4, 8), WHITE, 14, 1)
			Vfx.emit("Spark", ORIGIN + FROM + V(0, 4, 8), GOLD, 7, 6)
			beat("tell")
		end),
		on(LAND, function()
			onLand(show)
		end),
		on(GATHER, function()
			onGather(show)
		end),
		on(HOLD, function()
			beat("hold")
		end),
		on(HIT, function()
			onHit(show)
		end),
		on(HIT + ECHO, function()
			onEcho(show)
		end),
		on(RISE, function()
			show.shade.Enabled = true
			beat("rise")
		end),
		on(COLOUR, function()
			onColour(show)
		end),
		on(FLOW, function()
			say("Swing", 1.2)
		end),
		on(CATCH, function()
			onCatch(show)
		end),
		on(CARD, function()
			onCard(show)
		end, true),
	}
	for i, at in THUMPS do
		table.insert(
			beats,
			on(at, function()
				onThump(show, i)
			end)
		)
	end
	table.insert(
		beats,
		on(VOLLEY, function()
			onVolley(show)
		end)
	)
	for i = 1, ROCKETS[Vfx.quality()] do
		table.insert(
			beats,
			on(VOLLEY + 0.2 + 0.07 * i, function()
				firework(show.set, SKY[i].at, SKY[i].color, Strokes.share(13, Vfx.quality()))
				say("PackFirework", 0.9 + 0.09 * i)
			end)
		)
	end
	return beats
end

-- START AND END -----------------------------------------------------------------------------------------------------------

local KEEP = { PackShow = true, VfxFlash = true, Title = true, TouchGui = true } -- screens that stay

-- puts everything back. Every way out goes through here, once
local function restore(show: Show)
	CameraRig.director = nil
	for _, connection in show.conns do
		connection:Disconnect()
	end
	Pieces.close(show.set)
	show.folder:Destroy()
	show.grade:Destroy()
	Input.setContext("Show", false)
	for _, screen in show.hidden do
		screen.Enabled = true
	end
	gui.Enabled = false
	for _, child in gui:GetChildren() do
		if child:IsA("GuiObject") then
			child:Destroy()
		end
	end
	if show.root then
		show.root.Anchored = false
	end
	if not Flight.active then -- a flight has its own wishes
		GuiService.TouchControlsEnabled = true
	end
	if not State.run then -- also when a trip starts in this very frame: it reads the camera
		CameraRig.jump()
		CameraRig.follow(1 / 60, false)
	end
	local selected = show.selected
	if selected and Input.mode() == "Gamepad" and selected:IsDescendantOf(game) then
		GuiService.SelectedObject = selected
	end
end

function finish(show: Show)
	if current == show then
		current = nil
		restore(show)
		show.done()
	end
end

function leave(show: Show)
	local handle = show.handle
	if handle and not show.leaving then
		show.leaving = handle.clock
		show.hint.Visible = false
		UI.rollUp(show.nameRibbon)
		for _, button in show.buttons do
			button.Visible = false
		end
		for _, counter in { show.coins or false, show.gems or false } do
			if counter then
				counter.pill.Visible, counter.gain.Visible = false, false
			end
		end
		say("Swing")
	end
end

function PackShow.tap()
	local show = current
	local handle = show and show.handle
	if not show or not handle or handle.clock < SKIP_AFTER then
		return
	elseif not show.carded then
		handle:skip()
	elseif handle.clock > show.carded + REST then
		leave(show)
	end
end

function PackShow.stop()
	local show = current
	if show then
		if show.handle then
			show.handle:cancel()
		end
		finish(show)
	end
end

-- everything other screens and the character must do meanwhile: nothing
local function takeOver(show: Show)
	for _, screen in (player :: any).PlayerGui:GetChildren() do
		if screen:IsA("ScreenGui") and screen.Enabled and not KEEP[screen.Name] then
			table.insert(show.hidden, screen)
			screen.Enabled = false
		end
	end
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if root then
		root.Anchored = true
		show.root = root
	end
	show.selected = GuiService.SelectedObject
	GuiService.SelectedObject = nil
	GuiService.TouchControlsEnabled = false
	Input.setContext("Show", true)
	table.insert(show.conns, player.CharacterRemoving:Connect(PackShow.stop))
	table.insert(show.conns, player:GetAttributeChangedSignal("RunId"):Connect(PackShow.stop))
	if humanoid then
		table.insert(show.conns, humanoid.Died:Connect(PackShow.stop))
	end
	gui.Enabled = true
	CameraRig.director = direct
end

local function build(spec: Spec, done: () -> ()): Show
	local folder = Instance.new("Folder")
	folder.Name = "PackShow"
	local show = {
		spec = spec,
		done = done,
		folder = folder,
		set = Pieces.open(ORIGIN, ORIGIN),
		grade = UI.new("ColorCorrectionEffect", { Name = "PackShowLight", Enabled = false, Parent = Lighting }),
		conns = {},
		hidden = {},
		splits = {},
		stars = {},
		shards = {},
		loot = {},
		buttons = {},
		asking = false,
		trail = 0,
		twinkle = 0,
	} :: any
	current = show -- from here on stop() can clean up
	folder.Parent = workspace

	buildFloor(show)
	show.backdrop = newPart(show, Enum.PartType.Cylinder, LADDER[1].color, TINY, C(ORIGIN + V(0, 20, -110)) * A(0, math.pi / 2, 0), true)
	show.rays = newPart(show, Enum.PartType.Block, WHITE, V(250, 250, 0.05), PARKED, false)
	show.rays.Transparency = 1
	show.sun = UI.new("Decal", { Face = Enum.NormalId.Back, Texture = T.Rays, Color3 = CREAM, Transparency = 1, Parent = show.rays })
	show.body = meshOr(show, "LootSkyCrate", CRATE, ORANGE)
	show.body.part.CastShadow = true
	show.lid = mesh(show, "LootSkyCrate", "Head", CRATE)
	show.seam = newPart(show, Enum.PartType.Block, CREAM, TINY, PARKED, true)
	show.glow = UI.new("PointLight", { Range = 34, Brightness = 0, Parent = show.seam })
	buildCrate(show)
	buildLoot(show)
	local rig = Rigs.models[spec.model]
	local size = if rig then rig.pieces.Body.size else Vector3.one
	show.prize = meshOr(show, spec.model, BIG / math.max(size.X, size.Y, size.Z), ORANGE)
	show.prize.part.CastShadow = true
	show.shade = UI.new("Highlight", {
		Adornee = show.prize.part,
		FillColor = EMBER,
		FillTransparency = 0,
		OutlineColor = CREAM,
		OutlineTransparency = 0,
		DepthMode = Enum.HighlightDepthMode.Occluded,
		Enabled = false,
		Parent = folder,
	})
	buildHero(show)

	UI.dim(gui, PackShow.tap, 1)
	local profile = State.profile
	local quality = Vfx.quality()
	if spec.coins > 0 then
		show.coins = buildCounter("coin", if spec.gems > 0 then -1 else 1, profile.coins, spec.coins, COINS[quality])
	end
	if spec.gems > 0 then
		show.gems = buildCounter("gem", if spec.coins > 0 then 1 else -1, profile.gems, spec.gems, GEMS[quality])
	end
	show.crateRibbon = buildRibbon(spec.title, ORANGE)
	show.nameRibbon = buildRibbon(spec.name, ORANGE)
	show.hint = UI.label({
		Text = hintText(),
		TextSize = 24,
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -22),
		Size = UDim2.fromOffset(400, 34),
		Visible = false,
		ZIndex = 6,
		Parent = gui,
	})
	buildButtons(show, spec.gun)
	return show
end

function PackShow.busy(): boolean
	return current ~= nil
end

function PackShow.ready(): boolean
	return Models.ready() and State.profile ~= nil
end

function PackShow.play(spec: Spec, done: () -> ())
	PackShow.stop()
	local show = build(spec, done)
	takeOver(show)
	local from = if spec.short then SHORT_FROM else 0
	if from > 0 then
		Vfx.flash(CREAM, 0.7, 0.2, true) -- a short show has no trip through the sky
	end
	show.handle = Timeline.play(beatsOf(show), {
		length = math.huge,
		skipTo = CARD,
		from = from,
		step = function(handle, dt)
			step(show, handle, dt)
		end,
		onDone = function() -- a frame went wrong
			finish(show)
		end,
	})
end

function PackShow.await(productId: number)
	if productId == 0 then
		return -- free in Studio, there is no window
	end
	local from = os.clock()
	while windowClosed < from - 10 and os.clock() - from < WINDOW_WAIT do
		task.wait()
	end
end

local WARM_TIME = 20 -- seconds

local function preload()
	Models.waitReady()
	local store = ReplicatedStorage:FindFirstChild("Models") :: Instance
	local list: { Instance } = {}
	for _, name in { "LootSkyCrate", "PackCrate", "LootCoin", "LootGemMedium", "LootGemLarge", "LootGemBoss", "LootStar", "GunScatter" } do
		local rig = Rigs.models[name]
		for piece in if rig then rig.pieces else {} do
			local found = store:FindFirstChild(`{name}__{piece}`)
			if found then
				table.insert(list, found)
			end
		end
	end
	for _, texture in { T.Rays, T.Shockwave, T.Star, T.Flare } do
		table.insert(list, UI.new("Decal", { Texture = texture }))
	end
	ContentProvider:PreloadAsync(list)

	-- a mesh colour that has never been drawn in 3D comes up grey for its first seconds. Draw each one once, as a
	-- copy under the hub floor, inside the camera view, while the title and the hub are on screen
	local specks: { BasePart } = {}
	local seen: { [string]: boolean } = {}
	for _, item in list do
		if item:IsA("MeshPart") and item.TextureID ~= "" and not seen[item.TextureID] then
			seen[item.TextureID] = true
			local speck = item:Clone()
			speck.Name = "Warm"
			speck.Size = Vector3.one * 2
			speck.Anchored, speck.CanCollide, speck.CanQuery, speck.CanTouch, speck.CastShadow = true, false, false, false, false
			table.insert(specks, speck)
		end
	end
	local until_ = os.clock() + WARM_TIME
	while os.clock() < until_ do
		local camera = workspace.CurrentCamera
		if camera then
			for i, speck in specks do
				speck.CFrame = camera.CFrame * CFrame.new((i - #specks / 2) * 1.2, -8, -90) -- in view, under the floor
				speck.Parent = camera
			end
		end
		task.wait()
	end
	for _, speck in specks do
		speck:Destroy()
	end
end

function PackShow.init()
	gui = UI.root("PackShow", 60, Enum.ScreenInsets.DeviceSafeInsets)
	gui.Enabled = false
	Input.on("Next", PackShow.tap)
	Input.on("Wear", function()
		if current then
			askWear(current)
		end
	end)
	MarketplaceService.PromptProductPurchaseFinished:Connect(function()
		windowClosed = os.clock()
	end)
	task.spawn(preload)
end

return PackShow
