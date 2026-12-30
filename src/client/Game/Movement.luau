--!strict
-- The local player's moves in a run: speed, double jump, dash, ground slam, bounce pads, cannons, riding movers.
-- The moves that happen by themselves (ledges, walls, zips, rails, ...) live in Parkour, this module steps it and lends it the pushes.
-- Also gets a hero out who is caught between things, and out of the way of a platform that comes up again.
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

local UP = Vector3.yAxis
local BODY, TALL = 1.2, 5 -- half the width of a hero with a little room, and the height
local KNEES, CHEST = 2, 4.2 -- where the walls round a hero are felt for, lower things are walked over
local FEEL, SHUT = 3, 6 -- this far, and with this many of the eight ways shut a hero is closed in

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
local knocked = { ends = 0, face = Vector3.zAxis } -- thrown over: the stick and the buttons wait until then (os.clock())
local rayParams = RaycastParams.new()
rayParams.FilterType = Enum.RaycastFilterType.Exclude
-- how long the stick has been pushed without getting away from `at`
local stuck = { at = Vector3.zero, time = 0, hopped = false, hopUntil = 0 }
local walls = RaycastParams.new()
walls.FilterType = Enum.RaycastFilterType.Include
local insides = OverlapParams.new()
insides.FilterType = Enum.RaycastFilterType.Include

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

-- one button: on the ground a dash, in the air a slam
local function smart()
	local run = State.run
	local r = root
	if not active or not run or run.paused or run.down or not r or os.clock() < knocked.ends then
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

-- JUMP once more in the air is the double jump, on every planet, and a third time is the slam. JUMP never dashes
local function jumpRequest()
	local now = os.clock()
	local fresh = now - lastRequest > 0.12 -- holding the key repeats the request
	lastRequest = now
	local r = root
	local run = State.run
	if not active then
		if fresh then
			Parkour.jump() -- in the hub: off the rope
		end
		return
	elseif not fresh or not r or not run or run.down or run.paused or now < knocked.ends then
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
	elseif airJumps <= 0 and run.airborne and now - slamAt > P.SlamCooldown then
		smart() -- high enough for a slam: just above the floor the press does nothing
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

-- a rope takes the body: whatever pushed it so far is over
local function letGo()
	slamming = false
	Movement.dashing = false
	if thrust then
		thrust.Enabled = false
	end
end

-- the hook pulls: `hold` = where the feet go, in the world
function Movement.hook(hold: () -> Vector3?, up: number): boolean
	if not active then
		return false
	end
	letGo()
	return Parkour.hook(hold, up)
end

-- the rope sticks to an anchor, see client/Game/Swinger. Works in the hub too
function Movement.swing(at: Vector3, rope: number, held: () -> boolean, aim: (Vector3, Vector3) -> Vector3): boolean
	letGo()
	return Parkour.swing(at, rope, Movement.bearing(at), held, aim)
end

function Movement.launch(at: Vector3, aim: (Vector3, Vector3) -> Vector3): boolean
	letGo()
	return Parkour.launch(at, Movement.bearing(at), aim)
end

-- thrown away from `from`: `up` and `speed` in studs a second, no control for `seconds`. Costs no health
function Movement.knock(from: Vector3, speed: number, up: number, seconds: number)
	local r = root
	if not active or not r then
		return
	end
	Parkour.cancel()
	letGo()
	local way = (r.Position - from) * Vector3.new(1, 0, 1)
	way = if way.Magnitude > 0.5 then way.Unit else Vector3.zAxis
	knocked.ends, knocked.face = os.clock() + seconds, -way
	r.AssemblyLinearVelocity = Vector3.new(0, up, 0)
	push(way, speed, 2 * up / P.Gravity)
end

-- which way the stick points, else where the hero looks
function Movement.heading(): Vector3
	local h = humanoid
	local way = if h and h.MoveDirection.Magnitude > 0.1 then h.MoveDirection else Movement.facing
	local flat = Vector3.new(way.X, 0, way.Z)
	return if flat.Magnitude > 0.01 then flat.Unit else Vector3.new(0, 0, -1)
end

-- where the hero wants to go: the stick, else the way it flies, else towards `at`, else where it looks
function Movement.bearing(at: Vector3?): Vector3
	local h, r = humanoid, root
	if h and r and h.MoveDirection.Magnitude <= 0.1 then
		local v = r.AssemblyLinearVelocity
		local flat = Vector3.new(v.X, 0, v.Z)
		if flat.Magnitude > 12 then
			return flat.Unit
		end
		local there = if at then (at - r.Position) * Vector3.new(1, 0, 1) else Vector3.zero
		if there.Magnitude > 3 then
			return there.Unit
		end
	end
	return Movement.heading()
end

function Movement.steering(): boolean
	return body.steer.Magnitude > 0.3
end

-- in the air, or on a rope
function Movement.flying(): boolean
	return not body.grounded
end

function Movement.init()
	if player.Character then
		task.spawn(setup, player.Character)
	end
	player.CharacterAdded:Connect(setup)
	UserInputService.JumpRequest:Connect(jumpRequest)
	Bus.on("Smart", function()
		smart()
	end)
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
	stuck.time, stuck.hopped, stuck.hopUntil = 0, false, 0
	Parkour.start()
end

function Movement.stop()
	active = false
	knocked.ends = 0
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

-- upright, or hanging on a rope with the head towards it
local function posture(): CFrame
	local look = Movement.facing
	local lean = Parkour.lean
	if not lean then
		return CFrame.lookAlong(Vector3.zero, look)
	end
	local up = (Vector3.yAxis * 0.3 + lean * 0.7).Unit
	local right = look:Cross(up)
	return if right.Magnitude > 0.1 then CFrame.fromMatrix(Vector3.zero, right.Unit, up) else CFrame.lookAlong(Vector3.zero, look)
end

-- every frame in the hub: Roblox moves the hero there, only ropes and what follows them belong to us
function Movement.stroll(dt: number, floor: number)
	local h, r, a, t = humanoid, root, align, thrust
	if active or not h or not r or not a or not t or not r.Parent then
		return
	end
	local now = os.clock()
	local feet = r.Position.Y - r.Size.Y / 2 - h.HipHeight
	Movement.position = Vector3.new(r.Position.X, feet, r.Position.Z)
	body.grounded = Parkour.locked == nil and h.FloorMaterial ~= Enum.Material.Air
	body.above, body.steer, body.velocity = feet - floor, h.MoveDirection, r.AssemblyLinearVelocity
	if t.Enabled then
		if now > thrustEnds or body.grounded and now - fling.at > 0.15 then
			t.Enabled = false
		elseif fling.seconds > 0 then
			steerFling(h, t, now)
		end
	end
	Parkour.ride(dt, feet - floor, body)
	local v = if Parkour.locked then r.AssemblyLinearVelocity else r.CFrame.LookVector
	local flat = Vector3.new(v.X, 0, v.Z)
	if flat.Magnitude > 0.5 then
		Movement.facing = flat.Unit
	end
	if Parkour.locked then
		a.Enabled, h.AutoRotate = true, false
		a.CFrame = posture()
	elseif a.Enabled then
		a.Enabled, h.AutoRotate = false, true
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

-- CAUGHT ---------------------------------------------------------------------------------------------------------------

local function free(from: Vector3, to: Vector3): boolean
	return workspace:Raycast(from, to - from, walls) == nil
end

local function shut(feet: Vector3, way: Vector3): boolean
	local low, high = feet + UP * KNEES, feet + UP * CHEST
	return not (free(low, low + way * FEEL) and free(high, high + way * FEEL))
end

local function closedIn(feet: Vector3): boolean
	local count = 0
	for i = 0, 7 do
		if shut(feet, CFrame.Angles(0, i * math.pi / 4, 0).LookVector) then
			count += 1
		end
	end
	return count >= SHUT
end

-- room to stand at `spot`, not closed in there, and a way to it: straight up first, then across. Never through a wall
local function goodSpot(feet: Vector3, spot: Vector3): boolean
	local middle = spot + UP * (TALL / 2 + 0.2)
	if #workspace:GetPartBoundsInBox(CFrame.new(middle), Vector3.new(BODY * 2, TALL - 0.4, BODY * 2), insides) > 0 then
		return false
	end
	local height = math.max(feet.Y, spot.Y) + KNEES
	local above = Vector3.new(feet.X, height, feet.Z)
	return free(feet + UP * KNEES, above) and free(above, Vector3.new(spot.X, height, spot.Z)) and not closedIn(spot)
end

-- the nearest floor or top to get to, the way the stick points first
local function freeSpot(feet: Vector3, push_: Vector3): Vector3?
	local best: Vector3?, cost = nil, math.huge
	local reach = 2.5
	while reach <= P.StuckReach do
		for i = 0, 11 do
			local turn = math.ceil(i / 2) * (if i % 2 == 0 then 1 else -1) * math.pi / 6
			local at = feet + CFrame.Angles(0, turn, 0):VectorToWorldSpace(push_) * reach
			for _, from in { CHEST, P.StuckRise } do
				local hit = workspace:Raycast(at + UP * from, -UP * (from + feet.Y - ArenaView.origin.Y + 1), walls)
				if hit and hit.Normal.Y > 0.95 then
					local price = reach + math.abs(hit.Position.Y - feet.Y) + i * 0.1
					if price < cost and goodSpot(feet, hit.Position) then
						best, cost = hit.Position, price
					end
				end
			end
		end
		reach += 1.5
	end
	return best
end

local function hopTo(r: BasePart, feet: Vector3, spot: Vector3)
	local rise = math.max(spot.Y - feet.Y, 0)
	local up = math.sqrt(2 * P.Gravity * (rise + 3))
	local time = (up + math.sqrt(up * up - 2 * P.Gravity * rise)) / P.Gravity
	local way = (spot - feet) * Vector3.new(1, 0, 1)
	stuck.hopUntil = os.clock() + time
	r.AssemblyLinearVelocity = Vector3.new(0, up, 0)
	push(way.Unit, way.Magnitude / time, time)
end

-- the stick is pushed and the hero gets nowhere: first a hop out, then placed on the nearest free spot.
-- Running against a wall in the open changes nothing: the way it pushes is shut, most others are not
local function unstick(h: Humanoid, r: BasePart, dt: number)
	local feet = Movement.position
	local own = os.clock() < stuck.hopUntil
	if Parkour.locked or slamming or (thrust and thrust.Enabled and not own) then
		return -- something else moves the hero right now
	end
	if h.MoveDirection.Magnitude < 0.5 or ((feet - stuck.at) * Vector3.new(1, 0, 1)).Magnitude > P.StuckMove then
		stuck.at, stuck.time, stuck.hopped = feet, 0, false
		return
	end
	stuck.time += dt
	local place = stuck.time >= P.StuckPlace
	if not place and (stuck.hopped or stuck.time < P.StuckHop) then
		return
	end
	local arena = workspace:FindFirstChild("Arena")
	walls.FilterDescendantsInstances = { arena :: Instance }
	insides.FilterDescendantsInstances = { arena :: Instance }
	local way = h.MoveDirection.Unit
	local spot = if arena and (not shut(feet, way) or closedIn(feet)) then freeSpot(feet, way) else nil
	if place then
		stuck.time, stuck.hopped = 0, false
		if spot then
			if thrust then
				thrust.Enabled = false
			end
			r.CFrame += spot + UP * 0.1 - feet
			r.AssemblyLinearVelocity = Vector3.zero
		end
	else
		stuck.hopped = true
		if spot then
			hopTo(r, feet, spot)
		end
	end
end

-- a sunk platform comes up where the hero is: onto it, or out of its way. Never left inside
local function makeWay(r: BasePart, clock: number)
	local layout = ArenaView.layout
	if not layout then
		return
	end
	for _, p in layout.platforms do
		local part = ArenaView.rising(p.id, clock)
		if not part then
			continue
		end
		local half = part.Size / 2
		local at = Movement.position - part.Position
		local top = part.Position.Y + half.Y
		local under = Movement.position.Y + TALL <= top - part.Size.Y -- it floats and the head is below it
		local x, z = math.abs(at.X) - half.X, math.abs(at.Z) - half.Z
		if Movement.position.Y > top - 0.05 or under or math.max(x, z) >= BODY then
			continue
		end
		local shift
		if x < 0 and z < 0 then
			Parkour.cancel()
			shift = UP * (top + 0.1 - Movement.position.Y)
			local v = r.AssemblyLinearVelocity
			r.AssemblyLinearVelocity = Vector3.new(v.X, math.max(v.Y, 0), v.Z)
		elseif x > z then
			shift = Vector3.xAxis * math.sign(at.X) * (BODY - x)
		else
			shift = Vector3.zAxis * math.sign(at.Z) * (BODY - z)
		end
		r.CFrame += shift
		Movement.position += shift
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
	local thrown = now < knocked.ends
	if thrown then
		Movement.facing = knocked.face
	end
	r.Anchored = run.paused
	h.PlatformStand = run.down and not Animator.knows(character) -- client/Rescue sits them down, an old avatar falls over
	h.JumpHeight = if run.down or thrown then 0 else P.JumpHeight
	h.WalkSpeed = if held or thrown then 0 else P.WalkSpeed * speed * Parkour.speed()
	h.AutoRotate = false
	if align then
		align.Enabled = not h.PlatformStand
		if not run.down then
			align.CFrame = posture()
		end
	end
	if thrust and thrust.Enabled and now > thrustEnds then
		thrust.Enabled = false
		Movement.dashing = false
	elseif thrust and thrust.Enabled and fling.seconds > 0 then
		steerFling(h, thrust, now)
	end
	if not run.paused then
		makeWay(r, clock)
		feet = Movement.position.Y
	end
	if held then
		slamming = false
		if run.down then
			Parkour.cancel()
			Animator.setGrounded(character, true)
		end
		return
	end

	local hit = workspace:Raycast(r.Position, Vector3.new(0, -80, 0), rayParams)
	local above = if hit then feet - hit.Position.Y else 80
	local floor = feet - ArenaView.origin.Y
	body.above, body.steer, body.velocity = above, h.MoveDirection, r.AssemblyLinearVelocity
	run.dash = math.clamp((now - dashAt) / dashCooldown(), 0, 1)
	run.airborne = above > (if run.airborne then P.SlamKeepHeight else P.SlamMinHeight) and not slamming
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
	slamming = slamming and now - slamAt < P.SlamLongest
	if slamming then
		r.AssemblyLinearVelocity = Vector3.new(0, -P.SlamSpeed, 0)
	end
	usePlatforms(r, clock, dt)
	if Movement.pads and now - launchedAt > 0.35 and Movement.pads(Movement.position) then
		bounce(r)
	end
	if not slamming and not thrown then
		Parkour.step(dt, floor, body)
	end
	unstick(h, r, dt)
	-- fell out of the world somehow: back to the middle
	if r.Position.Y < ArenaView.origin.Y - 30 then
		r.CFrame = CFrame.new(ArenaView.origin + Vector3.new(0, 6, 26))
		r.AssemblyLinearVelocity = Vector3.zero
	end
end

return Movement
