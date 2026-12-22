--!strict
-- The local player's moves in a run: speed, double jump, dash, ground slam, bounce pads, cannons, riding movers.
-- The moves that happen by themselves (ledges, walls, zips, rails, ...) live in Parkour, this module steps it and lends it the pushes.
-- Everything here is local for zero lag. The server only ever trusts positions, not moves.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Arena = require(ReplicatedStorage.Shared.Arena)
local Animator = require(script.Parent.Parent.Animator)
local ArenaView = require(script.Parent.ArenaView)
local Bus = require(script.Parent.Parent.Bus)
local Heat = require(script.Parent.Parent.Heat)
local Parkour = require(script.Parent.Parkour)
local State = require(script.Parent.Parent.State)

local P = GameConfig.Player
local player = Players.LocalPlayer

local Movement = {}
Movement.position = Vector3.zero -- of the feet, in the world
Movement.facing = Vector3.new(0, 0, -1)
Movement.slammed = nil :: ((at: Vector3, fall: number) -> ())?
Movement.dashing = false
Movement.pads = nil :: ((feet: Vector3) -> boolean)? -- is a spring box under these feet?

local character: Model? = nil
local humanoid: Humanoid? = nil
local root: BasePart? = nil
local align: AlignOrientation? = nil
local thrust: LinearVelocity? = nil
local thrustEnds = 0
local fling = { velocity = Vector2.zero, at = 0, seconds = 0, keep = 0 } -- a push that slowly hands over to the stick
local peak = 0 -- highest point since the feet left the ground
local body: Parkour.Body = { grounded = true, above = 0, steer = Vector3.zero, velocity = Vector3.zero }
local airJumps = 0
local leftGround = 0
local lastRequest = 0
local dashAt = -10
local slamAt = -10
local slamming = false
local slamFrom = 0
local grounded = true
local launchedAt = -10
local active = false
local rayParams = RaycastParams.new()
rayParams.FilterType = Enum.RaycastFilterType.Exclude

local function setup(c: Model)
	local h = c:WaitForChild("Humanoid", 10) :: Humanoid?
	local r = c:WaitForChild("HumanoidRootPart", 10) :: BasePart?
	local attachment = r and r:WaitForChild("RootAttachment", 10) :: Attachment?
	if not h or not r or not attachment then
		return
	end
	character, humanoid, root = c, h, r
	rayParams.FilterDescendantsInstances = { c }
	local a = Instance.new("AlignOrientation")
	a.Mode = Enum.OrientationAlignmentMode.OneAttachment
	a.Attachment0 = attachment
	a.MaxTorque = 1e7
	a.Responsiveness = 60
	a.Enabled = false
	a.Parent = r
	align = a
	local t = Instance.new("LinearVelocity")
	t.Attachment0 = attachment
	t.VelocityConstraintMode = Enum.VelocityConstraintMode.Plane
	t.PrimaryTangentAxis = Vector3.xAxis
	t.SecondaryTangentAxis = Vector3.zAxis
	t.RelativeTo = Enum.ActuatorRelativeTo.World
	t.MaxForce = 1e6
	t.Enabled = false
	t.Parent = r
	thrust = t
	Parkour.bind(c, h, r, attachment)
	h.UseJumpPower = false
	h.JumpHeight = P.JumpHeight
	h.WalkSpeed = P.WalkSpeed
end

local function push(direction: Vector3, speed: number, seconds: number)
	local t = thrust
	if t then
		t.PlaneVelocity = Vector2.new(direction.X * speed, direction.Z * speed)
		t.Enabled = true
		thrustEnds = os.clock() + seconds
		fling.seconds = 0
	end
end

-- keeps the speed of a move after it let go. `keep` = share of the time in which the stick changes nothing yet
local function flingOff(velocity: Vector3, seconds: number, keep: number)
	if thrust and seconds <= 0 then
		thrust.Enabled = false
		fling.seconds = 0
		return
	end
	push(velocity, 1, seconds)
	fling.velocity, fling.at, fling.seconds, fling.keep = Vector2.new(velocity.X, velocity.Z), os.clock(), seconds, keep
end

local function steerFling(h: Humanoid, t: LinearVelocity, now: number)
	local k = (now - fling.at) / fling.seconds
	local give = math.clamp((k - fling.keep) / (1 - fling.keep), 0, 1)
	local steer = h.MoveDirection * h.WalkSpeed
	-- without a stick it just runs out
	local want = if steer.Magnitude > 1 then Vector2.new(steer.X, steer.Z) else fling.velocity * 0.6
	t.PlaneVelocity = fling.velocity:Lerp(want, give * give)
end

-- shorter while OVERDRIVE lasts, the server counts the same way
local function dashCooldown(): number
	return if Heat.over then GameConfig.Rampage.DashCooldown else P.DashCooldown
end

local function dash()
	local h, r = humanoid, root
	if not h or not r or os.clock() - dashAt < dashCooldown() then
		return
	end
	dashAt = os.clock()
	Parkour.cancel()
	local direction = if h.MoveDirection.Magnitude > 0.1 then h.MoveDirection.Unit else Movement.facing
	push(direction, P.DashSpeed, P.DashTime)
	r.AssemblyLinearVelocity = Vector3.new(0, math.max(r.AssemblyLinearVelocity.Y, 12), 0)
	Movement.dashing = true
	Parkour.trick("Dash", direction)
	Bus.fire("Dash", Movement.position)
end

local function smart()
	local run = State.run
	local r = root
	if not active or not run or run.paused or run.down or not r then
		return
	end
	if run.airborne and os.clock() - slamAt > P.SlamCooldown then
		slamAt = os.clock()
		slamming = true
		slamFrom = r.Position.Y
		Parkour.cancel()
		Parkour.trick("Slam")
		Bus.fire("SlamStart", Movement.position)
		if thrust then
			thrust.Enabled = false
		end
	else
		dash()
	end
end

local function jumpRequest()
	local now = os.clock()
	local fresh = now - lastRequest > 0.12 -- holding the key repeats the request
	lastRequest = now
	local r = root
	local run = State.run
	if not active or not fresh or not r or not run or run.down or run.paused then
		return
	elseif Parkour.jump() or grounded then
		return
	end
	if airJumps > 0 and now - leftGround > 0.12 and not slamming then
		airJumps -= 1
		local v = r.AssemblyLinearVelocity
		r.AssemblyLinearVelocity = Vector3.new(v.X, P.AirJumpSpeed, v.Z)
		Parkour.trick("Flip", if body.steer.Magnitude > 0.2 then body.steer else nil)
		Bus.fire("DoubleJump", Movement.position)
	end
end

-- up in the air like from a bounce pad
local function bounce(r: BasePart)
	launchedAt = os.clock()
	slamming = false
	airJumps = P.AirJumps
	r.AssemblyLinearVelocity = Vector3.new(r.AssemblyLinearVelocity.X, GameConfig.Platform.BounceSpeed, r.AssemblyLinearVelocity.Z)
	Parkour.trick("Star")
	Bus.fire("Bounce", Movement.position)
end

-- the hook pulls: `hold` = where the feet go, in the world
function Movement.hook(hold: () -> Vector3?, up: number): boolean
	if not active then
		return false
	end
	slamming = false
	Movement.dashing = false
	if thrust then
		thrust.Enabled = false
	end
	return Parkour.hook(hold, up)
end

-- which way the stick points, else where the hero looks
function Movement.heading(): Vector3
	local h = humanoid
	local way = if h and h.MoveDirection.Magnitude > 0.1 then h.MoveDirection else Movement.facing
	local flat = Vector3.new(way.X, 0, way.Z)
	return if flat.Magnitude > 0.01 then flat.Unit else Vector3.new(0, 0, -1)
end

function Movement.init()
	if player.Character then
		task.spawn(setup, player.Character)
	end
	player.CharacterAdded:Connect(setup)
	UserInputService.JumpRequest:Connect(jumpRequest)
	Bus.on("Smart", smart)
	Parkour.fling = flingOff
	Parkour.refresh = function()
		airJumps = P.AirJumps
	end
	Parkour.init()
end

function Movement.start()
	active = true
	airJumps = P.AirJumps
	dashAt, slamAt = -10, -10
	slamming = false
	peak = 0
	Parkour.start()
end

function Movement.stop()
	active = false
	Parkour.stop()
	Movement.dashing = false
	if align then
		align.Enabled = false
	end
	if thrust then
		thrust.Enabled = false
	end
	local h, r = humanoid, root
	if h then
		h.AutoRotate = true
		h.PlatformStand = false
		h.WalkSpeed = P.WalkSpeed
	end
	if r then
		r.Anchored = false
	end
end

-- bounce pads, cannons and moving platforms, by position: no Touched events
local function usePlatforms(r: BasePart, clock: number, dt: number)
	local layout = ArenaView.layout
	if not layout then
		return
	end
	local at = Movement.position - ArenaView.origin
	local now = os.clock()
	for _, p in layout.platforms do
		local x, lift, z = Arena.place(p, clock)
		if math.abs(at.X - x) < p.half + 0.6 and math.abs(at.Z - z) < p.halfZ + 0.6 then
			if p.kind == "Bouncer" then
				if at.Y < p.top + 0.9 and now - launchedAt > 0.35 then
					bounce(r)
					ArenaView.kick(p.id)
				end
			elseif p.kind == "Cannon" then
				if at.Y > 4 and at.Y < 6.5 and now - launchedAt > 0.6 then
					launchedAt = now
					airJumps = P.AirJumps
					local a = math.rad(p.angle)
					local direction = Vector3.new(math.sin(a), 0, math.cos(a))
					r.AssemblyLinearVelocity = Vector3.new(0, GameConfig.Platform.CannonSpeed * 0.78, 0)
					push(direction, GameConfig.Platform.CannonSpeed * 0.62, 0.85)
					Parkour.trick("Superman", direction)
					Bus.fire("Cannon", Movement.position)
				end
			elseif grounded and math.abs(at.Y - p.top - lift) < 1 then
				local x0, _, z0 = Arena.place(p, clock - dt)
				if x0 ~= x or z0 ~= z then
					r.CFrame += Vector3.new(x - x0, 0, z - z0)
				end
			end
		end
	end
end

function Movement.step(clock: number, dt: number, speed: number)
	local h, r, run = humanoid, root, State.run
	if not h or not r or not run or not character or not character.Parent then
		return
	end
	local feet = r.Position.Y - r.Size.Y / 2 - h.HipHeight
	Movement.position = Vector3.new(r.Position.X, feet, r.Position.Z)
	local now = os.clock()
	local held = run.paused or run.down
	r.Anchored = run.paused
	h.PlatformStand = run.down
	h.WalkSpeed = if held then 0 else P.WalkSpeed * speed * Parkour.speed()
	h.AutoRotate = false
	if align then
		align.Enabled = not run.down
		align.CFrame = CFrame.lookAlong(Vector3.zero, Movement.facing)
	end
	if thrust and thrust.Enabled and now > thrustEnds then
		thrust.Enabled = false
		Movement.dashing = false
	elseif thrust and thrust.Enabled and fling.seconds > 0 then
		steerFling(h, thrust, now)
	end
	if held then
		slamming = false
		if run.down then
			Parkour.cancel()
		end
		return
	end

	local hit = workspace:Raycast(r.Position, Vector3.new(0, -80, 0), rayParams)
	local above = if hit then feet - hit.Position.Y else 80
	local floor = feet - ArenaView.origin.Y
	body.above, body.steer, body.velocity = above, h.MoveDirection, r.AssemblyLinearVelocity
	run.dash = math.clamp((now - dashAt) / dashCooldown(), 0, 1)
	run.airborne = above > P.SlamMinHeight and not slamming
	if Parkour.locked then
		grounded, leftGround, peak = false, now, feet
		body.grounded = false
		Animator.setGrounded(character, false)
		Parkour.step(dt, floor, body)
		return
	end
	local wasGrounded = grounded
	grounded = h.FloorMaterial ~= Enum.Material.Air or above < 0.25
	if wasGrounded and not grounded then
		leftGround = now
		peak = feet
		if r.AssemblyLinearVelocity.Y > 20 and now - launchedAt > 0.3 and not Parkour.floating() then
			Bus.fire("Jump", Movement.position)
			if floor > 3 and body.steer.Magnitude > 0.3 then
				Parkour.trick("Hop", body.steer) -- from one platform to the next
			end
		end
	elseif grounded and not wasGrounded then
		airJumps = P.AirJumps
		if slamming then
			slamming = false
			if Movement.slammed then
				Movement.slammed(Movement.position, math.max(slamFrom - r.Position.Y, 0))
			end
		elseif peak - feet > 1 then
			Parkour.land(peak - feet, body)
			Bus.fire("Land", Movement.position)
		end
	end
	peak = if grounded then feet else math.max(peak, feet)
	body.grounded = grounded
	Animator.setGrounded(character, grounded)
	if slamming then
		r.AssemblyLinearVelocity = Vector3.new(0, -P.SlamSpeed, 0)
	end
	usePlatforms(r, clock, dt)
	if Movement.pads and now - launchedAt > 0.35 and Movement.pads(Movement.position) then
		bounce(r)
	end
	if not slamming then
		Parkour.step(dt, floor, body)
	end
	-- fell out of the world somehow: back to the middle
	if r.Position.Y < ArenaView.origin.Y - 30 then
		r.CFrame = CFrame.new(ArenaView.origin + Vector3.new(0, 6, 26))
		r.AssemblyLinearVelocity = Vector3.zero
	end
end

return Movement
