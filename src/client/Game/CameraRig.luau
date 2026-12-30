--!strict
-- The camera. In runs it is behind the player and turns after them (yaw). client/Game/CameraMoves turns it and bends it with the moves. In the hub it is Roblox's own third-person
-- camera, which the player turns as in any other game; only shows (flights, PackShow) take it away from them for a moment.
-- Between planets client/Flight holds the camera: it uses the same view(), so it can hand over without a jump.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Arena = require(ReplicatedStorage.Shared.Arena)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local C, F = GameConfig.Camera, GameConfig.Flow.Camera
local ArenaView = require(script.Parent.ArenaView)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)

local CameraRig = {}
-- a show that holds the camera in the hub: called every frame instead of follow() (client/PackShow)
CameraRig.director = nil :: ((number) -> ())?
local focus: Vector3? = nil
local height = 0
local lead = Vector3.zero -- how far ahead of the hero it looks right now
local zoom = 1
local walking = false -- Roblox's camera has it
CameraRig.flying = false -- client/Flight holds it, also while its picture stands still
-- by client/Game/CameraMoves: bends the usual picture
CameraRig.lean = nil :: { pitch: number, far: number, fov: number, roll: number }?
CameraRig.yaw = 0 -- degrees, 0 looks north (-Z). Only in runs
local shotAt = 0 -- when a film last drew its picture

-- 1 = normal, larger = farther away (bosses)
function CameraRig.setZoom(value: number)
	zoom = value
end

-- THE GATE AND THE BOSS, on planets of GameConfig.Flow: the camera sinks, so they stand in the picture instead of being seen from above
type Show = { Pitch: number, Upright: number, Far: number, Toward: number, Most: number }
local show: Show? = nil
local showAt: (() -> Vector3?)? = nil -- in the world, nil = it is not there
local shownShow, shownToward = 0, Vector3.zero
local shownNear = 0 -- 0..1: the boss is on this side of the hero, where a low camera does not see far
local lastShow: Show = F.Gate

function CameraRig.setShow(kind: ("Gate" | "Boss")?, at: (() -> Vector3?)?)
	if kind and not ArenaView.flow then
		return
	end
	show, showAt = if kind then F[kind] else nil, at
	lastShow = show or lastShow
end

-- where the boss stands, for the arrow at the edge of the screen
function CameraRig.boss(): Vector3?
	local at = if show == F.Boss and showAt then showAt() else nil
	return if at then at + Vector3.new(0, 6, 0) else nil
end

-- the boss or the open gate
function CameraRig.showing(): Vector3?
	return if show and showAt then showAt() else nil
end

-- flat, from the hero to the camera
function CameraRig.back(): Vector3
	local a = math.rad(CameraRig.yaw)
	return Vector3.new(math.sin(a), 0, math.cos(a))
end

-- what has to be seen: my hero, and the boss or the gate
function CameraRig.subjects(): { Vector3 }
	local list = {}
	if focus then
		table.insert(list, Vector3.new(focus.X, height, focus.Z))
	end
	local thing = if show and showAt then showAt() else nil
	if thing then
		table.insert(list, thing + Vector3.new(0, 5, 0))
		table.insert(list, thing + Vector3.new(0, 12, 0))
	end
	return list
end

-- how much steeper or flatter, how much farther, and how much to the side
local function stepShow(dt: number, hero: Vector3): (number, number, Vector3)
	local k = 1 - math.exp(-F.Blend * dt)
	shownShow += ((if show then 1 else 0) - shownShow) * k
	local want, thing = Vector3.zero, if show and showAt then showAt() else nil
	if show and thing then
		local near = F.Near
		local side = math.clamp(((thing - hero):Dot(CameraRig.back()) - near.From) / near.Over, 0, 1)
		shownNear += (side - shownNear) * k
		local way = Vector3.new(thing.X - hero.X, 0, thing.Z - hero.Z) * (show.Toward + (near.Toward - show.Toward) * shownNear)
		local most = show.Most + (near.Most - show.Most) * shownNear
		want = if way.Magnitude > most then way.Unit * most else way
	else
		shownNear -= shownNear * k
	end
	shownToward = shownToward:Lerp(want, k)
	local flat = if UI.isUpright() then lastShow.Upright - F.Upright else lastShow.Pitch - F.Pitch
	return flat * (1 - F.Near.Steeper * shownNear) * shownShow, 1 + (lastShow.Far - 1 + F.Near.Far * shownNear) * shownShow, shownToward
end

-- THE HERO SHOT: the camera flies down in front of my hero, looks up at the flying gun, comes closer for the catch
-- and flies back up (client/Cheer). It swings to the side only a little, and not at all for who runs on: left stays left.
local SHOT = {
	In = 0.4, -- seconds down
	Out = 0.45, -- and back up
	From = -30, -- degrees to the side
	To = 24,
	Pitches = { 7, 20, 33, 46 }, -- degrees down, the first one with nothing in the way
	Far = 21, -- studs away while the gun flies
	Near = 16, -- for the catch
	Fov = 44,
}

type Shot = { time: number, length: number, push: number, calm: number, pitch: number, solids: { Instance } }
local shot: Shot? = nil

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

-- `length`: seconds until it is back over the player, `push`: when it comes closer
function CameraRig.hero(length: number, push: number)
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		return
	end
	ArenaView.prepare(root.Position)
	shot = { time = 0, length = length, push = push, calm = 1, pitch = SHOT.Pitches[1], solids = ArenaView.solids() }
end

local function aimShot(target: Vector3, yaw: number, pitch: number, distance: number): CFrame
	return CFrame.new(target) * CFrame.Angles(0, math.rad(yaw), 0) * CFrame.Angles(-math.rad(pitch), 0, 0) * CFrame.new(0, 0, distance)
end

-- `from`, `steep`, `away`: the usual picture it starts from and goes back to
local function stepShot(s: Shot, root: BasePart, dt: number, from: Vector3, steep: number, away: number)
	s.time += dt
	if s.time >= s.length then
		shot = nil
		ArenaView.reveal()
		return
	end
	local camera = workspace.CurrentCamera
	local v = root.AssemblyLinearVelocity
	local still = Vector2.new(v.X, v.Z).Magnitude < 4
	s.calm += ((if still then 1 else 0) - s.calm) * (1 - math.exp(-6 * dt))

	local close = smooth((s.time - s.push + 0.2) / 0.4)
	local target = root.Position + Vector3.new(0, 3.6 - 1 * close, 0)
	local distance = SHOT.Far + (SHOT.Near - SHOT.Far) * close * (0.4 + 0.6 * s.calm)
	local yaw = CameraRig.yaw + (SHOT.From + (SHOT.To - SHOT.From) * s.time / s.length) * s.calm

	local want = SHOT.Pitches[#SHOT.Pitches]
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = s.solids
	for _, pitch in SHOT.Pitches do
		local eye = aimShot(target, yaw, pitch, distance + 1).Position
		local off = eye - ArenaView.origin
		local out = math.max(math.abs(off.X), math.abs(off.Z)) > (if ArenaView.layout then ArenaView.layout.play else Arena.PLAY_HALF) -- behind the fence it has to look over it
		if (not out or pitch > 30) and not workspace:Spherecast(target, 1, eye - target, params) then
			want = pitch
			break
		end
	end
	s.pitch = if s.time < 0.1 then want else s.pitch + (want - s.pitch) * (1 - math.exp(-8 * dt))

	local weight = smooth(s.time / SHOT.In) * smooth((s.length - s.time) / SHOT.Out)
	local function mix(a: number, b: number): number
		return a + (b - a) * weight
	end
	-- the point it looks at goes first, so the hero never leaves the picture on the way
	local at = from:Lerp(target, math.min(weight * 2, 1))
	camera.CFrame = aimShot(at, mix(CameraRig.yaw, yaw), mix(steep, s.pitch), mix(away, distance)) * Vfx.shakeOffset()
	if weight > 0.2 then
		ArenaView.unveil(camera.CFrame.Position, target)
	end
	camera.FieldOfView += (SHOT.Fov - camera.FieldOfView) * weight
	camera.Focus = CFrame.new(at)
end

local shownZoom = 1
local pull, shownPull = 1, 1

-- the same on top, for a hero on a rope. Comes and goes faster
function CameraRig.setPull(value: number)
	pull = value
end

local close, shownClose = false, 0

-- my hero is down: near enough to see who helps and how they get up. Platforms in the way are not drawn meanwhile
function CameraRig.setClose(value: boolean)
	if value == close then
		return
	end
	close = value
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if shot then
		return -- the hero shot looks after them itself
	elseif value and root then
		ArenaView.prepare(root.Position)
	else
		ArenaView.reveal()
	end
end

-- the next step starts fresh at the player instead of gliding there
function CameraRig.jump()
	focus, shot, lead = nil, nil, Vector3.zero
	show, showAt, shownShow, shownToward, shownNear = nil, nil, 0, Vector3.zero, 0
	ArenaView.reveal()
	shownZoom, shownPull = zoom, pull
	close, shownClose = false, 0
end

-- hands the camera to the player, behind the hero and looking the way the old picture looked: at the portal
local function walk()
	local player, camera = Players.LocalPlayer, workspace.CurrentCamera
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not root or not humanoid or CameraRig.flying or os.clock() - shotAt < 0.25 then
		return
	elseif walking and camera.CameraType == Enum.CameraType.Custom and camera.CameraSubject == humanoid then
		return
	end
	walking = true
	local W = C.Walk
	local target = root.Position + Vector3.new(0, 1.5, 0)
	camera.FieldOfView = W.Fov
	camera.CameraSubject = humanoid
	camera.CFrame = CFrame.new(target) * CFrame.Angles(-math.rad(W.Pitch), 0, 0) * CFrame.new(0, 0, W.Distance)
	camera.Focus = CFrame.new(target)
	camera.CameraType = Enum.CameraType.Custom
	-- Roblox keeps its own distance: hold it for a moment, then give the wheel back
	player.CameraMaxZoomDistance = W.Distance
	player.CameraMinZoomDistance = W.Distance
	task.delay(0.1, function()
		player.CameraMaxZoomDistance = W.Max
		player.CameraMinZoomDistance = W.Min
	end)
end

-- looks at `target` from `distance` studs away, `pitch` degrees down
function CameraRig.view(target: Vector3, pitch: number, distance: number)
	walking = false
	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	camera.CFrame = CFrame.new(target) * CFrame.Angles(-math.rad(pitch), 0, 0) * CFrame.new(0, 0, distance) * Vfx.shakeOffset()
	camera.Focus = CFrame.new(target)
end

-- any other picture (flights)
function CameraRig.shot(at: CFrame, target: Vector3, fov: number)
	walking, shotAt = false, os.clock()
	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	camera.FieldOfView = fov
	camera.CFrame = at * Vfx.shakeOffset()
	camera.Focus = CFrame.new(target)
end

-- how wide the picture is, up and down
function CameraRig.fov(inRun: boolean): number
	return if inRun and ArenaView.flow then F.Fov else C.Fov
end

-- how steep and how far away the camera rests, for a picture this much wider than high
function CameraRig.restFor(inRun: boolean, aspect: number, upright: boolean): (number, number)
	local flow = inRun and ArenaView.flow
	local distance = if flow then F.Distance elseif inRun then C.Distance else C.HubDistance
	if upright then
		-- far enough to see `Across` studs from side to side, steeper so that it does not look half the arena ahead
		local across = if flow then F.Across elseif inRun then C.Upright.Across else C.Upright.HubAcross
		local away = across / (2 * math.tan(math.rad(CameraRig.fov(inRun) / 2)) * aspect)
		return if not inRun then C.Upright.HubPitch elseif ArenaView.flow then F.Upright else C.Upright.Pitch, math.max(away, distance * 1.35)
	end
	-- narrow windows see less to the sides, so step back a little
	if aspect < 1.7 then
		distance *= math.min(1.7 / aspect, 1.35)
	end
	return if not inRun then C.HubPitch elseif ArenaView.flow then F.Pitch else C.Pitch, distance
end

function CameraRig.rest(inRun: boolean): (number, number)
	local view = workspace.CurrentCamera.ViewportSize
	return CameraRig.restFor(inRun, view.X / math.max(view.Y, 1), UI.isUpright())
end

-- the landmark and what stands outside the fence are never between the camera and the hero: it comes closer instead. Rocks turn clear
local NEAREST = 12
local solids, solidsOf = {} :: { Instance }, nil :: any
local shownFar = math.huge
local blockedAt = 0 -- when something was last in the way

local function clearOf(dt: number, target: Vector3, pitch: number, distance: number): number
	if solidsOf ~= ArenaView.layout then
		solidsOf, solids = ArenaView.layout, ArenaView.solids()
	end
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = solids
	local from = target + Vector3.new(0, 3, 0)
	local eye = aimShot(target, CameraRig.yaw, pitch, distance).Position
	local hit = workspace:Spherecast(from, 1.2, eye - from, params)
	local want = if hit then math.max(hit.Distance - 1, NEAREST) else math.huge
	-- in fast but not in one jump, out slowly and not between two posts of the same thing
	local now = math.min(shownFar, distance)
	if want < now then
		shownFar, blockedAt = now + (want - now) * (1 - math.exp(-14 * dt)), os.clock()
	elseif os.clock() - blockedAt > 0.25 then
		shownFar = if want == math.huge and shownFar >= distance then want else math.min(shownFar + 30 * dt, want)
	end
	return math.min(distance, shownFar)
end

-- with the fence right behind the hero the camera is outside: it has to look down over the pickets
local OVER = { Pitch = 50, From = 17, Full = 6 } -- studs from the hero back to the fence
local shownOver = 0

local function overFence(dt: number, at: Vector3, pitch: number): number
	local half = if ArenaView.layout then ArenaView.layout.play else Arena.PLAY_HALF
	local off, back = at - ArenaView.origin, CameraRig.back()
	local room = math.huge
	for _, axis in { { off.X, back.X }, { off.Z, back.Z } } do
		if math.abs(axis[2]) > 0.05 then
			room = math.min(room, (half - math.sign(axis[2]) * axis[1]) / math.abs(axis[2]))
		end
	end
	local want = math.clamp((OVER.From - room) / (OVER.From - OVER.Full), 0, 1)
	shownOver += (want - shownOver) * (1 - math.exp(-5 * dt))
	return pitch + math.max(OVER.Pitch - pitch, 0) * shownOver
end

-- the usual picture: behind the player
function CameraRig.follow(dt: number, inRun: boolean)
	local camera = workspace.CurrentCamera
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		return
	end
	local lean = if inRun then CameraRig.lean else nil
	camera.FieldOfView = (CameraRig.fov(inRun) + (if lean then lean.fov else 0)) * Vfx.lens()
	local v = root.AssemblyLinearVelocity
	local flat = Vector3.new(v.X, 0, v.Z)
	-- eased, so a zigzag does not throw the picture from side to side
	local ahead = if flat.Magnitude > 2 then flat.Unit * C.Lead else Vector3.zero
	lead = lead:Lerp(ahead, 1 - math.exp(-4 * dt))
	local want = Vector3.new(root.Position.X, 0, root.Position.Z) + lead
	local at = focus
	if not at or (at - want).Magnitude > 90 then
		at = want
		height = root.Position.Y
	end
	local k = 1 - math.exp(-C.Smooth * dt)
	at = (at :: Vector3):Lerp(want, k)
	-- slower, so jumps feel high. Faster the farther it falls behind, so a spring box cannot throw the hero out of the picture
	local rise = root.Position.Y - height
	height += rise * (1 - math.exp(-(3.5 + math.max(math.abs(rise) - 8, 0) * 0.5) * dt))
	focus = at
	shownZoom += (zoom - shownZoom) * (1 - math.exp(-2 * dt))
	shownPull += (pull - shownPull) * (1 - math.exp(-3.5 * dt))

	local pitch, distance = CameraRig.rest(inRun)
	local target = (at :: Vector3) + Vector3.new(0, height, 0)
	shownClose += ((if close and inRun then 1 else 0) - shownClose) * (1 - math.exp(-4 * dt))
	target += CameraRig.back() * C.Down.Lift * shownClose
	distance *= shownZoom * shownPull * (1 + (C.Down.Near - 1) * shownClose)
	if inRun and (show or shownShow > 0.001) then
		local flatter, farther, toward = stepShow(dt, root.Position)
		pitch, distance, target = pitch + flatter, distance * farther, target + toward * (1 - shownClose)
	end
	if lean and not shot then
		local free = 1 - shownClose
		pitch = math.max(pitch + lean.pitch * free, F.Flattest)
		distance *= 1 + (lean.far - 1) * free
	end
	if inRun and ArenaView.flow then
		pitch = overFence(dt, root.Position, pitch)
	end
	CameraRig.view(target, pitch, distance)
	if inRun and ArenaView.flow and not shot then
		distance = clearOf(dt, target, pitch, distance)
		camera.CFrame = CFrame.new(target)
			* CFrame.Angles(0, math.rad(CameraRig.yaw), 0)
			* CFrame.Angles(-math.rad(pitch), 0, math.rad(if lean then lean.roll else 0))
			* CFrame.new(0, 0, distance)
			* Vfx.shakeOffset()
	end
	if inRun and ArenaView.flow and not close and not shot then
		ArenaView.seeThrough(camera.CFrame.Position, root.Position, dt)
	end
	if close and inRun and not shot then
		ArenaView.unveil(camera.CFrame.Position, root.Position)
	end
	if shot then
		stepShot(shot, root, dt, target, pitch, distance)
	end
end

function CameraRig.step(dt: number, inRun: boolean)
	local director = CameraRig.director
	if director and not inRun then
		walking = false
		director(dt)
	elseif not inRun then
		walk()
	else
		CameraRig.follow(dt, inRun)
	end
end

return CameraRig
