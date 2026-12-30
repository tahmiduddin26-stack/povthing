--!strict
-- What the camera does with the hero, on top of CameraRig's usual picture: it sinks and comes closer on a climb, banks on a swing, runs ahead
-- on a rail, looks down for a slam, steps back for who runs towards it. It turns after the hero, or by hand: right mouse button, a finger on the right side, the right stick.
-- Without SCREEN SHAKE, or with reduced motion, it only turns.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local T = require(ReplicatedStorage.Shared.GameConfig).Flow.Camera.Turn
local Bus = require(script.Parent.Parent.Bus)
local State = require(script.Parent.Parent.State)
local Vfx = require(script.Parent.Parent.Vfx)
local ArenaView = require(script.Parent.ArenaView)
local CameraRig = require(script.Parent.CameraRig)
local Movement = require(script.Parent.Movement)
local Parkour = require(script.Parent.Parkour)

local CameraMoves = {}

-- pitch: degrees steeper, far: times the distance, fov: degrees wider, rate: how fast it gets there (per second)
type Look = { pitch: number, far: number, fov: number, rate: number }
local REST: Look = { pitch = 0, far = 1, fov = 0, rate = 3 }
local LOOKS = {
	Scale = { pitch = -8, far = 0.8, fov = 0, rate = 5 },
	Climb = { pitch = -8, far = 0.8, fov = 0, rate = 5 },
	Ledge = { pitch = -5, far = 0.86, fov = 0, rate = 4 },
	Wall = { pitch = -8, far = 0.84, fov = 3, rate = 5 },
	Zip = { pitch = -7, far = 0.88, fov = 5, rate = 4 },
	Rail = { pitch = -8, far = 0.86, fov = 6, rate = 4 },
	Slide = { pitch = -6, far = 0.88, fov = 5, rate = 5 },
	Swing = { pitch = -7, far = 0.95, fov = 4, rate = 5 },
	Hook = { pitch = -5, far = 0.92, fov = 5, rate = 6 },
	Launch = { pitch = -5, far = 0.95, fov = 6, rate = 6 },
	Bar = { pitch = -6, far = 0.84, fov = 3, rate = 6 },
	Tube = { pitch = 0, far = 1.05, fov = 7, rate = 5 },
} :: { [string]: Look }
local SLAM: Look = { pitch = 17, far = 0.8, fov = 8, rate = 10 }
local ULT: Look = { pitch = -9, far = 0.8, fov = 3, rate = 7 }
local HIGH: Look = { pitch = -6, far = 0.8, fov = 4, rate = 2 } -- on the rocks: closer, over the shoulder
local NEARER: Look = { pitch = 7, far = 1.1, fov = 0, rate = 2 } -- running towards the camera: more of what is there
local HIGH_FROM, HIGH_OFF = 6, 4 -- studs over the floor the hero stands on: from there, and until there again
local NEAR_FROM, NEAR_OFF = 13, 5 -- studs per second towards the camera, the same
local DWELL = 0.35 -- seconds before a move's picture gives way to a calmer one, so hopping about does not pump the zoom
local EASE_IN = 10 -- per second: every change of picture starts softly
local ULT_TIME = 0.9
local BANK, ROPE_BANK = 1.3, 5 -- degrees at full speed to the side

local now = 0
local look: Look = table.clone(REST)
local goal: Look = table.clone(REST) -- on the way to the chosen look, `look` comes after it
local chosen: Look, waiting: Look?, waitingSince = REST, nil :: Look?, 0
local high, nearer = false, false
local spin = 0 -- degrees per second the camera turns by itself right now
local aimed = Vector3.zero -- where a standing hero has been shooting lately
local roll = 0
local rides = { Zip = true, Rail = true, Tube = true } :: { [string]: boolean } -- the stick does nothing there, so it may turn fast
local grips = { Scale = true, Climb = true, Ledge = true, Wall = true } :: { [string]: boolean } -- there it goes behind the way the hero looks
local handsAt, dragging, stick = -10, nil :: InputObject?, 0
local slamming, ultUntil = false, 0

-- the look, and whether it takes over at once
local function choose(velocity: Vector3, run: State.Run, standing: boolean): (Look, boolean)
	-- only where the hero stands counts: a jump on the floor is no visit to the rocks
	local feet = Movement.position.Y - ArenaView.origin.Y
	if feet < 2.5 then
		high = false
	elseif standing then
		high = feet > (if high then HIGH_OFF else HIGH_FROM)
	end
	nearer = run.boss == nil and velocity:Dot(CameraRig.back()) > (if nearer then NEAR_OFF else NEAR_FROM)
	local locked = Parkour.locked
	if slamming then
		return SLAM, true
	elseif locked and LOOKS[locked] then
		return LOOKS[locked], true
	elseif now < ultUntil then
		return ULT, true
	elseif nearer then
		return NEARER, false
	elseif high then
		return HIGH, false
	end
	return REST, false
end

local function settle(want: Look, atOnce: boolean): Look
	if not atOnce and want ~= chosen and want ~= waiting then
		waiting, waitingSince = want, now
	end
	if atOnce or want == chosen or now - waitingSince >= DWELL then
		chosen, waiting = want, nil
	end
	return chosen
end

-- how far the camera would have to turn to look that way, without the last `calm` degrees
local function offTo(way: Vector3, calm: number): number
	local off = (math.deg(math.atan2(-way.X, -way.Z)) - CameraRig.yaw + 180) % 360 - 180
	if math.abs(off) > 150 and math.abs(spin) > 2 and off * spin < 0 then -- right behind: go on the way it already turns
		off += math.sign(spin) * 360
	end
	return math.sign(off) * math.max(math.abs(off) - calm, 0)
end

-- by itself, so nobody has to steer it: the boss or the open gate stays in sight, otherwise it goes behind the hero,
-- or to what a standing hero shoots at.
-- Not for a moment after a hand turned it.
-- Says how fast it wants to turn (degrees per second), nil while a hand has it
local function follow(dt: number, velocity: Vector3): number?
	local locked = Parkour.locked
	local ride = locked ~= nil and rides[locked]
	local way = if locked and grips[locked] then Parkour.way else nil
	local speed = Vector2.new(velocity.X, velocity.Z).Magnitude
	-- averaged over time: monsters all around cancel each other out, only a side that stays gets the camera
	local shooting = not locked and speed < 3
	aimed = aimed:Lerp(if shooting then Movement.facing else Vector3.zero, 1 - math.exp(-T.Steady * dt))
	if dragging or now - handsAt < T.Hands then
		return nil
	elseif locked and not ride and not way then
		return 0
	end
	local thing = if ride then nil else CameraRig.showing()
	if thing then
		local to = (thing - Movement.position) * Vector3.new(1, 0, 1)
		local most = if speed < T.Running then T.Most else T.Seek -- it walking round a standing hero does not spin them
		local far = math.clamp((to.Magnitude - T.Close + 4) / 8, 0, 1)
		return math.clamp(offTo(to, T.Seen) * T.Follow * 1.6, -most, most) * far
	end
	local flat = way or Vector3.new(velocity.X, 0, velocity.Z)
	if not way and flat.Magnitude < T.Running then
		if shooting and aimed.Magnitude > 0.01 then -- standing and shooting: what the gun shoots at comes into the picture
			local sure = math.clamp((aimed.Magnitude - 0.45) / 0.3, 0, 1)
			return math.clamp(offTo(aimed, T.Aside) * T.Follow, -T.Most, T.Most) * sure
		end
		return 0
	end
	local off = offTo(flat, if ride then 0 else T.Calm)
	local fade = if ride then 1 else math.clamp((T.Back - math.abs(off)) / 30, 0, 1)
	if not ride and not way then -- running sideways should stay sideways, not become a circle
		fade *= 1 - (1 - T.Sideways) * math.clamp((math.abs(off) - 25) / 35, 0, 1)
	end
	local most = if ride then T.Ride else T.Most
	return math.clamp(off * T.Follow * (if ride then 2 else 1), -most, most) * fade
end

-- turning starts and stops softly, also when what it turns to changes
local function turn(dt: number, want: number?)
	if not want then -- the hand is direct, and afterwards it starts from standing
		spin = 0
		return
	end
	spin += (want - spin) * (1 - math.exp(-dt / T.Ease))
	CameraRig.yaw += spin * dt
end

function CameraMoves.reset()
	look, goal, roll = table.clone(REST), table.clone(REST), 0
	chosen, waiting, high, nearer = REST, nil, false, false
	spin, aimed = 0, Vector3.zero
	CameraRig.yaw = 0
	slamming, ultUntil = false, 0
	CameraRig.lean = nil
end

-- every frame of a run, before CameraRig.step
function CameraMoves.step(dt: number, run: State.Run)
	now += dt
	if math.abs(stick) > 0.18 then
		CameraRig.yaw -= stick * T.Stick * dt
		handsAt = now
	end
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if root and ArenaView.flow and not run.down then
		turn(dt, follow(dt, root.AssemblyLinearVelocity))
	else
		spin = 0
	end
	if not root or not ArenaView.flow or Vfx.steady() or run.down then
		if CameraRig.lean then
			local keep, turning = CameraRig.yaw, spin
			CameraMoves.reset()
			CameraRig.yaw, spin = keep, turning
		end
		return
	end
	local velocity = root.AssemblyLinearVelocity
	if slamming and velocity.Y > -20 then
		slamming = false
	end
	local humanoid = (character :: Model):FindFirstChildOfClass("Humanoid")
	local standing = humanoid ~= nil and humanoid.FloorMaterial ~= Enum.Material.Air
	local want = settle(choose(velocity, run, standing))
	local k, soften = 1 - math.exp(-want.rate * dt), 1 - math.exp(-EASE_IN * dt)
	goal.pitch += (want.pitch - goal.pitch) * k
	goal.far += (want.far - goal.far) * k
	goal.fov += (want.fov - goal.fov) * k
	look.pitch += (goal.pitch - look.pitch) * soften
	look.far += (goal.far - look.far) * soften
	look.fov += (goal.fov - look.fov) * soften
	local back = CameraRig.back()
	local side = math.clamp(velocity:Dot(Vector3.new(back.Z, 0, -back.X)) / 34, -1.4, 1.4)
	local soft = 1 - math.exp(-3 * dt)
	roll += (-side * (if Parkour.locked == "Swing" or Parkour.locked == "Wall" then ROPE_BANK else BANK) - roll) * soft
	CameraRig.lean = { pitch = look.pitch, far = look.far, fov = look.fov, roll = roll }
end

-- turning it by hand
local function listen()
	UserInputService.InputBegan:Connect(function(input, taken)
		if taken or not State.run or not ArenaView.flow then
			return
		elseif input.UserInputType == Enum.UserInputType.MouseButton2 then
			dragging = input
			UserInputService.MouseBehavior = Enum.MouseBehavior.LockCurrentPosition
		elseif input.UserInputType == Enum.UserInputType.Touch and not dragging then
			if input.Position.X > workspace.CurrentCamera.ViewportSize.X * 0.45 then -- the left side walks
				dragging = input
			end
		end
	end)
	UserInputService.InputChanged:Connect(function(input)
		if input.KeyCode == Enum.KeyCode.Thumbstick2 then
			stick = input.Position.X
		end
		local drag = dragging
		if not drag then
			return
		elseif drag.UserInputType == Enum.UserInputType.Touch then
			if input == drag then
				CameraRig.yaw -= input.Delta.X * T.Touch
				handsAt = now
			end
		elseif input.UserInputType == Enum.UserInputType.MouseMovement then
			CameraRig.yaw -= input.Delta.X * T.Mouse
			handsAt = now
		end
	end)
	UserInputService.InputEnded:Connect(function(input)
		if input.KeyCode == Enum.KeyCode.Thumbstick2 then
			stick = 0
		end
		local drag = dragging
		if drag and (input == drag or input.UserInputType == Enum.UserInputType.MouseButton2) then
			dragging = nil
			if input.UserInputType == Enum.UserInputType.MouseButton2 then
				UserInputService.MouseBehavior = Enum.MouseBehavior.Default
			end
		end
	end)
end

function CameraMoves.init()
	listen()
	Bus.on("SlamStart", function()
		slamming = true
	end)
	Bus.on("Slam", function()
		slamming = false
	end)
	Bus.on("Dash", function()
		Vfx.punch(-0.045, 0.35)
	end)
	Bus.on("Ult", function(d)
		if d.player == Players.LocalPlayer then
			ultUntil = now + ULT_TIME
		end
	end)
end

return CameraMoves
