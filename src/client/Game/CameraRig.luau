--!strict
-- The camera high above the player, in the hub and in runs. It never turns, so left is always left.
-- Between planets client/Flight holds the camera: it uses the same view(), so it can hand over without a jump.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local C = require(ReplicatedStorage.Shared.GameConfig).Camera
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

local shownZoom = 1

-- the next step starts fresh at the player instead of gliding there
function CameraRig.jump()
	focus = nil
	shownZoom = zoom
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

-- how steep and how far away the camera rests
function CameraRig.rest(inRun: boolean): (number, number)
	local distance = if inRun then C.Distance else C.HubDistance
	-- narrow windows see less to the sides, so step back a little
	local view = workspace.CurrentCamera.ViewportSize
	local aspect = view.X / math.max(view.Y, 1)
	if aspect < 1.7 then
		distance *= math.min(1.7 / aspect, 1.35)
	end
	return if inRun then C.Pitch else C.HubPitch, distance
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

	local pitch, distance = CameraRig.rest(inRun)
	CameraRig.view((at :: Vector3) + Vector3.new(0, height, 0), pitch, distance * shownZoom)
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
