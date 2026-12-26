--!strict
-- The camera high above the player, in the hub and in runs. It never turns, so left is always left.
-- Between planets client/Flight holds the camera: it uses the same view(), so it can hand over without a jump.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Arena = require(ReplicatedStorage.Shared.Arena)
local C = require(ReplicatedStorage.Shared.GameConfig).Camera
local ArenaView = require(script.Parent.ArenaView)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)

local CameraRig = {}
-- a show that holds the camera in the hub: called every frame instead of follow() (client/PackShow)
CameraRig.director = nil :: ((number) -> ())?
local focus: Vector3? = nil
local height = 0
local zoom = 1

-- 1 = normal, larger = farther away (bosses)
function CameraRig.setZoom(value: number)
	zoom = value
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
	local yaw = (SHOT.From + (SHOT.To - SHOT.From) * s.time / s.length) * s.calm

	local want = SHOT.Pitches[#SHOT.Pitches]
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Include
	params.FilterDescendantsInstances = s.solids
	for _, pitch in SHOT.Pitches do
		local eye = aimShot(target, yaw, pitch, distance + 1).Position
		local out = (eye - ArenaView.origin).Z > (if ArenaView.layout then ArenaView.layout.play else Arena.PLAY_HALF) -- behind the fence it has to look over it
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
	camera.CFrame = aimShot(at, yaw * weight, mix(steep, s.pitch), mix(away, distance)) * Vfx.shakeOffset()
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
	focus, shot = nil, nil
	ArenaView.reveal()
	shownZoom, shownPull = zoom, pull
	close, shownClose = false, 0
end

-- looks at `target` from `distance` studs away, `pitch` degrees down
function CameraRig.view(target: Vector3, pitch: number, distance: number)
	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	camera.CFrame = CFrame.new(target) * CFrame.Angles(-math.rad(pitch), 0, 0) * CFrame.new(0, 0, distance) * Vfx.shakeOffset()
	camera.Focus = CFrame.new(target)
end

-- any other picture (flights)
function CameraRig.shot(at: CFrame, target: Vector3, fov: number)
	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	camera.FieldOfView = fov
	camera.CFrame = at * Vfx.shakeOffset()
	camera.Focus = CFrame.new(target)
end

-- how steep and how far away the camera rests, for a picture this much wider than high
function CameraRig.restFor(inRun: boolean, aspect: number, upright: boolean): (number, number)
	local distance = if inRun then C.Distance else C.HubDistance
	if upright then
		-- far enough to see `Across` studs from side to side, steeper so that it does not look half the arena ahead
		local across = if inRun then C.Upright.Across else C.Upright.HubAcross
		local away = across / (2 * math.tan(math.rad(C.Fov / 2)) * aspect)
		return if inRun then C.Upright.Pitch else C.Upright.HubPitch, math.max(away, distance * 1.35)
	end
	-- narrow windows see less to the sides, so step back a little
	if aspect < 1.7 then
		distance *= math.min(1.7 / aspect, 1.35)
	end
	return if inRun then C.Pitch else C.HubPitch, distance
end

function CameraRig.rest(inRun: boolean): (number, number)
	local view = workspace.CurrentCamera.ViewportSize
	return CameraRig.restFor(inRun, view.X / math.max(view.Y, 1), UI.isUpright())
end

-- the usual picture: over the player
function CameraRig.follow(dt: number, inRun: boolean)
	local camera = workspace.CurrentCamera
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root then
		return
	end
	camera.FieldOfView = C.Fov * Vfx.lens()
	local v = root.AssemblyLinearVelocity
	local flat = Vector3.new(v.X, 0, v.Z)
	local lead = if flat.Magnitude > 2 then flat.Unit * C.Lead else Vector3.zero
	local want = Vector3.new(root.Position.X, 0, root.Position.Z) + lead
	local at = focus
	if not at or (at - want).Magnitude > 90 then
		at = want
		height = root.Position.Y
	end
	local k = 1 - math.exp(-C.Smooth * dt)
	at = (at :: Vector3):Lerp(want, k)
	height += (root.Position.Y - height) * (1 - math.exp(-3.5 * dt)) -- slower, so jumps feel high
	focus = at
	shownZoom += (zoom - shownZoom) * (1 - math.exp(-2 * dt))
	shownPull += (pull - shownPull) * (1 - math.exp(-3.5 * dt))

	local pitch, distance = CameraRig.rest(inRun)
	local target = (at :: Vector3) + Vector3.new(0, height, 0)
	shownClose += ((if close and inRun then 1 else 0) - shownClose) * (1 - math.exp(-4 * dt))
	target += Vector3.new(0, 0, C.Down.Lift * shownClose)
	distance *= shownZoom * shownPull * (1 + (C.Down.Near - 1) * shownClose)
	CameraRig.view(target, pitch, distance)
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
		director(dt)
	else
		CameraRig.follow(dt, inRun)
	end
end

return CameraRig
