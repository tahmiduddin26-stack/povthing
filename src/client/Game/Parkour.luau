--!strict
-- The moves the hero does by itself: grabbing ledges, vaulting, running along walls, climbing nets, riding zips and rails, swinging, sliding, tricks.
-- Movement steps it every frame. While a move holds the body (locked), a LinearVelocity carries it along a path and the Humanoid rests.
-- Every such move ends by itself, by a jump, by running into something, or after its longest time. Numbers and geometry: shared/Moves.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local GameConfig = require(Shared.GameConfig)
local Moves = require(Shared.Moves)
local Remotes = require(Shared.Remotes)
local Skills = require(Shared.Skills)
local Animator = require(script.Parent.Parent.Animator)
local ArenaView = require(script.Parent.ArenaView)
local Bus = require(script.Parent.Parent.Bus)

type Move = {
	kind: string,
	clip: string,
	heading: number, -- world yaw the body shows
	time: number,
	longest: number,
	target: Vector3, -- where the body should be, and how far off it was at the start
	offset: Vector3,
	pace: number,
	feature: Arena.Feature?,
	a: Vector3, -- the path, in the world
	b: Vector3,
	way: Vector3, -- flat direction of travel
	normal: Vector3,
	along: number, -- studs along the path
	from: Vector3,
	part: BasePart?, -- ledges: what we climb, it may be moving
	spot: Vector3, -- the place to stand, seen from that part
	away: number, -- seconds of steering away from it
	leaveUp: number,
	hold: (() -> Vector3?)?, -- hook: where the feet go, asked every frame because it may move. nil = it is gone
}

-- what Movement knows about this frame
export type Body = {
	grounded: boolean,
	above: number, -- feet over whatever is below
	steer: Vector3, -- flat, 0 to 1 long
	velocity: Vector3,
}

local Parkour = {}
Parkour.locked = nil :: string? -- the kind of move that holds the body
-- Movement fills these in
Parkour.fling = (function() end) :: (velocity: Vector3, seconds: number, hold: number) -> ()
Parkour.refresh = (function() end) :: () -> () -- the air jump is back

local UP = Vector3.yAxis
local FLOW_COLORS = {
	Color3.fromHex("FFFFFF"),
	Color3.fromHex("8FE3FF"),
	Color3.fromHex("50DC78"),
	Color3.fromHex("FFD23F"),
	Color3.fromHex("FF6FD0"),
}

local character: Model? = nil
local humanoid: Humanoid? = nil
local root: BasePart? = nil
local carry: LinearVelocity? = nil
local trail: Trail? = nil
local half = 3 -- from the feet to the middle of the body

local move: Move? = nil
local flow = Moves.newFlow()
local now = 0 -- stands still while the run is paused
local restUntil = 0 -- no new move before this
local lastWall = 0 -- a wall can't be run twice in a row without touching something else
local ringAt = -10
local fanAt = -10
local tickAt = 0
local sent = ""
local sentAt = 0
local skidAt = 0
local heading = Vector3.zero -- smoothed way of running, for skids
local rays = RaycastParams.new()
rays.FilterType = Enum.RaycastFilterType.Include

function Parkour.bind(c: Model, h: Humanoid, r: BasePart, attachment: Attachment)
	character, humanoid, root = c, h, r
	h:SetStateEnabled(Enum.HumanoidStateType.Climbing, false) -- the game climbs, not Roblox
	local v = Instance.new("LinearVelocity")
	v.Name = "Carry"
	v.Attachment0 = attachment
	v.VelocityConstraintMode = Enum.VelocityConstraintMode.Vector
	v.RelativeTo = Enum.ActuatorRelativeTo.World
	v.MaxForce = 1e6
	v.Enabled = false
	v.Parent = r
	carry = v
	local top, bottom = Instance.new("Attachment"), Instance.new("Attachment")
	top.Position, bottom.Position = Vector3.new(0, 0.7, 0), Vector3.new(0, -1.1, 0)
	top.Parent, bottom.Parent = r, r
	local t = Instance.new("Trail")
	t.Attachment0, t.Attachment1 = top, bottom
	t.Lifetime = 0.32
	t.LightEmission = 0.6
	t.LightInfluence = 0
	t.FaceCamera = true
	t.Texture = GameConfig.Assets.Streak
	t.Transparency = NumberSequence.new(0.35, 1)
	t.WidthScale = NumberSequence.new(1, 0)
	t.Enabled = false
	t.Parent = r
	trail = t
end

-- SHOWING IT -----------------------------------------------------------------------------------------------------------

local function send(clip: string, yaw: number)
	sent, sentAt = clip, now
	local id = Moves.idOf[clip] or 0
	Remotes.event("Move"):FireServer(id, math.floor((yaw % (2 * math.pi)) / (2 * math.pi) * 255))
end

local function showFlow()
	local t = trail
	if t then
		t.Enabled = flow.level >= 2
		t.Color = ColorSequence.new(FLOW_COLORS[math.max(flow.level, 1)])
	end
end

-- plays a clip on the hero, tells the team, feeds the flow and lets effects and sounds know
local function perform(clip: string, direction: Vector3, speed: number?)
	local yaw = Animator.yawOf(if direction.Magnitude > 0.1 then direction else heading)
	Animator.play(character, clip, yaw, speed)
	send(clip, yaw)
	local position = (root :: BasePart).Position - UP * half
	if Moves.feed(flow, clip, now) then
		showFlow()
		Bus.fire("Flow", { level = flow.level, position = position })
	end
	if Moves.counts[clip] then
		Bus.fire("Move", { name = clip, position = position, direction = direction, flow = flow.level })
	end
end

local function hush(clip: string?)
	Animator.stop(character, clip)
	if sent ~= "" and (clip == nil or sent == clip) then
		send("", 0)
	end
end

-- running speed multiplier
function Parkour.speed(): number
	return 1 + flow.level * Moves.Flow.Speed
end

-- HOLDING AND LETTING GO -----------------------------------------------------------------------------------------------

local function hold(m: Move)
	local r, h, c = root, humanoid, carry
	if not r or not h or not c then
		return
	end
	m.offset = r.Position - m.target
	if m.kind ~= "Wall" and m.kind ~= "Climb" then
		lastWall = 0
	end
	move = m
	Parkour.locked = m.kind
	h:ChangeState(Enum.HumanoidStateType.Physics)
	c.VectorVelocity = r.AssemblyLinearVelocity
	c.Enabled = true
	Parkour.refresh()
	perform(m.clip, -Vector3.new(math.sin(m.heading), 0, math.cos(m.heading)), if m.kind == "Ledge" then Animator.length(m.clip) / m.longest else 1)
end

-- the body is free again and keeps this speed. `seconds` = how long the push lasts, `keep` = how much of it can't be steered (0 to 1)
local function release(velocity: Vector3, seconds: number, keep: number, rest: number)
	local r, h, c, m = root, humanoid, carry, move
	if not r or not h or not c or not m then
		return
	end
	move = nil
	Parkour.locked = nil
	c.Enabled = false
	h:ChangeState(Enum.HumanoidStateType.Freefall)
	r.AssemblyLinearVelocity = velocity
	Parkour.fling(velocity, seconds, keep)
	restUntil = now + rest
	if m.kind ~= "Ledge" and m.kind ~= "Bar" then
		hush(m.clip) -- short clips play to their end
	end
end

-- something stronger takes over: a slam, a cannon, a bounce pad, falling down
function Parkour.cancel()
	local r = root
	if move and r then
		release(r.AssemblyLinearVelocity, 0, 0, 0.2)
	end
end

local function blank(kind: string, clip: string, way: Vector3, target: Vector3, longest: number): Move
	return {
		kind = kind,
		clip = clip,
		heading = Animator.yawOf(way),
		time = 0,
		longest = longest,
		target = target,
		offset = Vector3.zero,
		pace = 0,
		feature = nil,
		a = Vector3.zero,
		b = Vector3.zero,
		way = way,
		normal = Vector3.zero,
		along = 0,
		from = target,
		part = nil,
		spot = Vector3.zero,
		away = 0,
		leaveUp = 0,
		hold = nil,
	}
end

-- steers the body to `target`. The distance it had at the start melts away. False = something is in the way
local function follow(m: Move, target: Vector3, dt: number, fastest: number?): boolean
	local r, c = root :: BasePart, carry :: LinearVelocity
	local before = m.offset
	m.offset *= math.exp(-dt * 11)
	local path = (target + m.offset - m.target - before) / dt
	m.target = target
	local miss = target + m.offset - r.Position
	local v = path + miss * 14
	local limit = fastest or 130
	c.VectorVelocity = if v.Magnitude > limit then v.Unit * limit else v
	return miss.Magnitude < Moves.Blocked
end

-- THE MOVES, ONE STEP ---------------------------------------------------------------------------------------------------
-- each returns false when it is over and has let go

local update: { [string]: (Move, number, Body) -> boolean } = {}

function update.Zip(m, dt, _)
	local axis = m.b - m.a
	local length = axis.Magnitude
	m.pace = math.min(m.pace + Moves.Zip.Gain * dt, Moves.Zip.Top)
	m.pace = Moves.ease(m.pace, length - Moves.Zip.Stop - m.along, Moves.Zip.Ease)
	m.along += m.pace * dt
	local at = m.a + axis * math.min(m.along / length, 1)
	local free = follow(m, at - UP * (Moves.Zip.Hands * half / 3), dt)
	if m.along >= length - Moves.Zip.Stop or not free then
		release(m.way * Moves.Zip.EndSpeed + UP * Moves.Zip.Up, 0.2, 0.2, 0.3)
		return false
	end
	return true
end

function update.Rail(m, dt, _)
	local axis = m.b - m.a
	local length = axis.Magnitude
	local top = Moves.Rail.Top - axis.Unit.Y * Moves.Rail.Slope
	m.pace += math.clamp(top - m.pace, -Moves.Rail.Gain * dt, Moves.Rail.Gain * dt)
	m.pace = Moves.ease(m.pace, length - m.along, Moves.Rail.Ease)
	m.along += m.pace * dt
	local at = m.a + axis * math.min(m.along / length, 1)
	local free = follow(m, at + UP * (half + 0.1), dt)
	if m.along >= length or not free then
		release(m.way * Moves.Rail.EndSpeed + UP * Moves.Rail.Up, 0.2, 0.2, 0.3)
		return false
	end
	return true
end

local function swingPoint(pivot: Vector3, way: Vector3, k: number): Vector3
	local a = math.rad(Moves.swing(k))
	return pivot + (way * math.sin(a) - UP * math.cos(a)) * (Moves.Bar.Hands * half / 3)
end

function update.Bar(m, dt, _)
	local k = m.time / Moves.Bar.Time
	local free = follow(m, swingPoint(m.a, m.way, k), dt)
	if k >= 1 or not free then
		release(m.way * Moves.Bar.Speed + UP * Moves.Bar.Up, 0.35, 0.4, 0.2)
		return false
	end
	return true
end

local function steeredAway(m: Move, dt: number, steer: Vector3): boolean
	m.away = if steer:Dot(m.normal) > 0.6 then m.away + dt else 0
	return m.away > 0.14
end

function update.Wall(m, dt, body)
	local f = m.feature :: Arena.Feature
	local r, c = root :: BasePart, carry :: LinearVelocity
	local origin = ArenaView.origin
	local side = Moves.beside(f, r.Position - origin, Moves.Wall.Snap + 1.5)
	local W = Moves.Wall
	if not side or m.time > W.Time or side.height < half + 0.4 or steeredAway(m, dt, body.steer) then
		release(m.way * W.Speed + m.normal * 5 + UP * W.Up, 0.35, 0.3, 0.12)
		return false
	end
	local gap = W.Gap * math.max(half / 3, 0.8)
	c.VectorVelocity = m.way * W.Speed + m.normal * ((gap - side.distance) * 12) + UP * (W.Rise - W.Sink * m.time)
	return true
end

-- straight up: a net all the way, a plain wall only a short run
function update.Climb(m, dt, body)
	local f = m.feature :: Arena.Feature
	local r, c = root :: BasePart, carry :: LinearVelocity
	local C = Moves.Climb
	local net = f.kind == "Net"
	local side = Moves.beside(f, r.Position - ArenaView.origin, C.Snap + 1.5)
	if steeredAway(m, dt, body.steer) then
		release(m.normal * 14, 0.2, 0.2, 0.3)
		return false
	elseif not side or side.height > f.height + 0.6 then -- over the top
		release(-m.normal * C.OverSpeed + UP * C.OverUp, 0.35, 0.3, 0.1)
		return false
	elseif not net and m.time > Moves.Wall.ScaleTime then
		release(UP * 16, 0, 0, 0)
		return false
	end
	local along = side.along * (body.steer:Dot(side.along) * C.Side)
	-- the hands reach over the top before the body does
	c.VectorVelocity = along + m.normal * ((C.Gap - side.distance) * 12) + UP * (if net then C.Speed else Moves.Wall.ScaleSpeed)
	return true
end

function update.Slide(m, dt, body)
	local f = m.feature :: Arena.Feature
	local r, c = root :: BasePart, carry :: LinearVelocity
	local S = Moves.Slide
	m.pace = math.min(m.pace + S.Gain * dt, S.Top)
	local at, _, surface = Moves.onRamp(f, r.Position - ArenaView.origin - UP * half)
	if not at or at < 0.06 or steeredAway(m, dt, body.steer) then
		release(m.way * m.pace, S.Fling, 0.3, 0.15)
		return false
	end
	local down = (m.a - m.b).Unit
	local height = ArenaView.origin.Y + surface + half + 0.05
	local side = Vector3.new(-m.way.Z, 0, m.way.X)
	c.VectorVelocity = down * m.pace + side * (body.steer:Dot(side) * S.Side) + UP * ((height - r.Position.Y) * 14)
	return true
end

-- up first, then over the edge. The edge may be on a platform that moves or sinks
function update.Ledge(m, dt, body)
	local part = m.part
	if not part or not part.Parent then
		release(Vector3.zero, 0, 0, 0.1)
		return false
	end
	local k = math.clamp(m.time / m.longest, 0, 1)
	local stand = part.CFrame * m.spot + UP * (half + 0.15)
	local rise = math.clamp(k / 0.62, 0, 1)
	rise = rise * (2 - rise)
	local over = math.clamp((k - 0.3) / 0.7, 0, 1)
	over = over * over * (3 - 2 * over)
	local arc = if m.clip == "Vault" then math.sin(k * math.pi) * 0.9 else 0
	local x, z = m.from.X + (stand.X - m.from.X) * over, m.from.Z + (stand.Z - m.from.Z) * over
	follow(m, Vector3.new(x, m.from.Y + (stand.Y - m.from.Y) * rise + arc, z), dt)
	if k >= 1 then
		local steering = body.steer.Magnitude > 0.2
		local speed = if m.clip == "Vault" then Moves.Ledge.VaultSpeed else GameConfig.Player.WalkSpeed
		release(if steering then m.way * speed else Vector3.zero, if steering then 0.18 else 0, 0.2, 0.08)
		return false
	end
	return true
end

-- on the goo rope: `pace` = seconds of the whole pull
function update.Hook(m, dt, _)
	m.b = m.hold and m.hold() or m.b
	local k = math.min(m.time / m.pace, 1)
	local free = follow(m, Skills.pullPoint(m.from, m.b + UP * (half + 0.3), k), dt, 260)
	if k >= 1 or not free then
		release(m.way * Skills.Hook.Forward + UP * m.leaveUp, 0.22, 0.2, 0.05)
		return false
	end
	return true
end

-- STARTING A MOVE --------------------------------------------------------------------------------------------------------

local function startPath(f: Arena.Feature, kind: string, a: Vector3, b: Vector3, share: number, pace: number, lift: number, longest: number)
	local axis = b - a
	local along = share * axis.Magnitude
	local m = blank(kind, kind, Moves.flatUnit(axis), a + axis * share + UP * lift, longest)
	m.feature, m.a, m.b, m.along, m.pace = f, a, b, along, pace
	hold(m)
end

local function tryWall(f: Arena.Feature, at: Vector3, body: Body): boolean
	if body.grounded or f.id == lastWall or body.velocity.Y < -70 then
		return false
	end
	local side = Moves.beside(f, at, Moves.Wall.Snap)
	if not side or side.height < half + 1 or side.height > f.height then
		return false
	end
	local wish = if body.steer.Magnitude > 0.2 then body.steer.Unit else Moves.flatUnit(body.velocity)
	local along, into = wish:Dot(side.along), -wish:Dot(side.normal)
	if into < -0.25 then
		return false -- on the way out
	end
	if math.abs(along) < 0.35 then
		if into < 0.8 then
			return false
		end
		local up = blank("Climb", "Climb", -side.normal, at, Moves.Wall.ScaleTime + 0.2)
		up.feature, up.normal, lastWall = f, side.normal, f.id
		hold(up)
		return true
	end
	local way = if along > 0 then side.along else -side.along
	local left = (if along > 0 then 1 - side.t else side.t) * side.length
	if left < 4 or math.abs(body.velocity:Dot(side.along)) < Moves.Wall.MinSpeed then
		return false
	end
	-- the wall is on the left when the way out points to the right
	local clip = if way:Cross(UP):Dot(side.normal) > 0 then "WallLeft" else "WallRight"
	local m = blank("Wall", clip, way, at, Moves.Wall.Time + 0.2)
	m.feature, m.normal, lastWall = f, side.normal, f.id
	hold(m)
	return true
end

local function tryNet(f: Arena.Feature, at: Vector3, body: Body): boolean
	local side = Moves.beside(f, at, Moves.Climb.Snap)
	if not side or side.height > f.height - 1 then
		return false
	end
	local into = -body.steer:Dot(side.normal)
	if into < (if body.grounded then 0.5 else 0.2) then
		return false
	end
	local m = blank("Climb", "Climb", -side.normal, at, Moves.Climb.Time)
	m.feature, m.normal = f, side.normal
	hold(m)
	return true
end

local function trySlide(f: Arena.Feature, feet: Vector3, body: Body): boolean
	local at, _, surface = Moves.onRamp(f, feet)
	if not at or at < 0.2 or math.abs(feet.Y - surface) > 1.5 or body.velocity.Y > 8 then
		return false
	end
	local down = Moves.flatUnit(f.a - f.b)
	if body.steer:Dot(down) < 0.35 and (body.steer.Magnitude > 0.2 or body.velocity:Dot(down) < 10) then
		return false
	end
	local origin = ArenaView.origin
	local m = blank("Slide", "Slide", down, feet, Moves.Slide.Time)
	m.feature, m.a, m.b, m.normal = f, origin + f.a, origin + f.b, -down
	m.pace = math.max(Moves.Slide.Speed, body.velocity:Dot(down))
	hold(m)
	return true
end

-- hoops and updrafts push the body without holding it
local function tryRing(f: Arena.Feature, at: Vector3): boolean
	if now - ringAt < Moves.Ring.Rest or (at - f.a).Magnitude > math.max(f.half, 3) + 1 then
		return false
	end
	ringAt = now
	local R = Moves.Ring
	local velocity, time = Moves.throw(at, f.b + UP * half, workspace.Gravity, R.Speed, R.MinTime, R.MaxTime)
	local r = root :: BasePart
	r.AssemblyLinearVelocity = velocity
	Parkour.fling(velocity, time * 0.92, 0.75)
	Parkour.refresh()
	restUntil = now + 0.3
	perform("Twist", Moves.flatUnit(velocity))
	return true
end

local function rideFan(f: Arena.Feature, feet: Vector3, body: Body, dt: number)
	local reach = Vector3.new(feet.X - f.a.X, 0, feet.Z - f.a.Z).Magnitude
	if reach > f.half or feet.Y < f.a.Y - 1 or feet.Y > f.a.Y + f.height then
		return
	end
	local r = root :: BasePart
	local v = r.AssemblyLinearVelocity
	-- slower towards the top, so you float there instead of bouncing
	local top = Moves.Fan.Speed * math.clamp((f.a.Y + f.height - feet.Y) / Moves.Fan.Calm, 0.12, 1)
	r.AssemblyLinearVelocity = Vector3.new(v.X, math.min(math.max(v.Y, -20) + Moves.Fan.Gain * dt, top), v.Z)
	if now - fanAt > 0.25 then
		Parkour.refresh()
		perform("Updraft", if body.steer.Magnitude > 0.2 then body.steer else heading)
	end
	fanAt = now
end

-- looks for something to do with the arena's features. True when a move holds the body now
local function tryFeatures(body: Body, dt: number): boolean
	local layout = ArenaView.layout
	local r = root :: BasePart
	if not layout then
		return false
	end
	local origin = ArenaView.origin
	local at = r.Position - origin
	local feet = at - UP * half
	local hands = at + UP * (Moves.Zip.Hands * half / 3)
	for _, f in layout.features do
		local kind = f.kind
		if kind == "Fan" then
			rideFan(f, feet, body, dt)
		elseif kind == "Ring" then
			tryRing(f, at)
		elseif now < restUntil then
			continue
		elseif kind == "Zip" then
			local share = Moves.zipStart(f, hands, body.velocity, body.steer, body.grounded)
			if share then
				local a, b = origin + f.a, origin + f.b
				local pace = math.max(Moves.Zip.Speed, body.velocity:Dot((b - a).Unit))
				startPath(f, "Zip", a, b, share, pace, -Moves.Zip.Hands * half / 3, Moves.Zip.Time)
				return true
			end
		elseif kind == "Rail" then
			local share, way = Moves.railStart(f, feet, body.velocity, body.steer, body.grounded)
			if share then
				local a, b = origin + f.a, origin + f.b
				if way < 0 then
					a, b, share = b, a, 1 - share
				end
				local pace = math.max(Moves.Rail.Speed, math.min(body.velocity:Dot((b - a).Unit), Moves.Rail.Top))
				startPath(f, "Rail", a, b, share, pace, half + 0.1, Moves.Rail.Time)
				return true
			end
		elseif kind == "Bar" then
			local pivot, way
			if not body.grounded then
				pivot, way = Moves.barStart(f, feet, hands, body.velocity, body.steer)
			end
			if pivot and way then
				local m = blank("Bar", "Bar", way, swingPoint(origin + pivot, way, 0), Moves.Bar.Time + 0.2)
				m.a = origin + pivot
				hold(m)
				return true
			end
		elseif kind == "Wall" then
			if tryWall(f, at, body) then
				return true
			end
		elseif kind == "Net" then
			if tryNet(f, at, body) then
				return true
			end
		elseif kind == "Ramp" then
			if trySlide(f, feet, body) then
				return true
			end
		end
	end
	return false
end

-- an edge to stand on, `ahead` studs in front of us
local function edge(way: Vector3, ahead: number, low: number, high: number): (BasePart?, Vector3)
	local r = root :: BasePart
	local feet = r.Position - UP * half
	local from = feet + way * ahead + UP * (high + 0.4)
	local hit = workspace:Raycast(from, -UP * (high - low + 0.4), rays)
	if hit and hit.Normal.Y > 0.95 and hit.Instance:IsA("BasePart") then
		return hit.Instance, hit.Position
	end
	return nil, Vector3.zero
end

local function startLedge(part: BasePart, spot: Vector3, way: Vector3, clip: string, time: number)
	local r = root :: BasePart
	local m = blank("Ledge", clip, way, r.Position, time)
	m.part = part
	m.spot = part.CFrame:PointToObjectSpace(spot + way * 0.7)
	hold(m)
end

local function tryLedge(body: Body): boolean
	if body.steer.Magnitude < 0.3 or now < restUntil then
		return false
	end
	local way = body.steer.Unit
	local L = Moves.Ledge
	if body.grounded then
		if body.velocity:Dot(way) > 9 then
			local part, spot = edge(way, L.VaultAhead, L.VaultMin, L.VaultMax)
			if part then
				startLedge(part, spot, way, "Vault", L.VaultTime)
				return true
			end
		end
		return false
	elseif body.velocity.Y > L.MaxRise then
		return false
	end
	for _, ahead in { L.Near, L.Far } do
		-- falling just past an edge counts as well, that is the jump that was a little short
		local part, spot = edge(way, ahead, if body.velocity.Y < -8 then -0.4 else 0.4, L.Reach)
		if part then
			local height = spot.Y - ((root :: BasePart).Position.Y - half)
			local quick = height < L.Quick
			startLedge(part, spot, way, if quick then "Vault" else "Mantle", if quick then L.VaultTime * 0.8 else L.Time)
			return true
		end
	end
	return false
end

-- CALLED BY MOVEMENT ------------------------------------------------------------------------------------------------------

function Parkour.start()
	local arena = workspace:FindFirstChild("Arena")
	rays.FilterDescendantsInstances = if arena then { arena } else {}
	flow = Moves.newFlow()
	now, restUntil, lastWall, ringAt, fanAt, tickAt, sentAt, skidAt = 0, 0, 0, -10, -10, 0, 0, 0
	sent = ""
	heading = Vector3.zero
	showFlow()
end

function Parkour.stop()
	Parkour.cancel()
	Animator.stop(character)
	flow = Moves.newFlow()
	showFlow()
end

-- the jump button while a move holds the body: always leaves, always with a good push. False = nothing to leave
function Parkour.jump(): boolean
	local m = move
	if not m then
		return false
	end
	local velocity = m.way * GameConfig.Player.WalkSpeed + UP * GameConfig.Player.AirJumpSpeed
	local seconds, keep, trick = 0.35, 0.25, "Flip"
	if m.kind == "Wall" then
		velocity = m.normal * Moves.Wall.KickOut + m.way * Moves.Wall.KickAlong + UP * Moves.Wall.KickUp
		seconds, keep, trick = 0.4, 0.45, "WallKick"
	elseif m.kind == "Climb" then
		velocity = m.normal * Moves.Climb.KickOut + UP * Moves.Climb.KickUp
		seconds, keep, trick = 0.4, 0.45, "WallKick"
	elseif m.kind == "Zip" then
		velocity = m.way * m.pace + UP * Moves.Zip.JumpUp
		seconds = 0.5
	elseif m.kind == "Rail" then
		velocity = m.way * m.pace + UP * Moves.Rail.JumpUp
		seconds = 0.5
	elseif m.kind == "Slide" then
		velocity = m.way * m.pace + UP * Moves.Slide.JumpUp
		seconds = 0.5
	elseif m.kind == "Hook" then
		velocity = m.way * GameConfig.Player.WalkSpeed * 1.3 + UP * Skills.Hook.JumpUp
	elseif m.kind == "Bar" then
		velocity = m.way * Moves.Bar.JumpSpeed + UP * Moves.Bar.JumpUp
		seconds = 0.5
	end
	release(velocity, seconds, keep, 0.22)
	perform(trick, Moves.flatUnit(velocity))
	return true
end

-- the hook sticks: off to where `hold` says. Works out of every other move. False = the body is not there
function Parkour.hook(hold_: () -> Vector3?, up: number): boolean
	local r = root
	local goal = hold_()
	if not r or not goal then
		return false
	end
	Parkour.cancel()
	local way = goal - r.Position
	local time = Skills.pullTime(way.Magnitude)
	local m = blank("Hook", "Hook", Moves.flatUnit(way), r.Position, time + 0.15)
	m.hold, m.b, m.pace, m.leaveUp = hold_, goal, time, up
	hold(m)
	return true
end

-- one-off tricks: Movement says what just happened
function Parkour.trick(clip: string, direction: Vector3?)
	perform(clip, direction or heading)
end

-- something else than the legs is lifting us right now
function Parkour.floating(): boolean
	return now - fanAt < 0.3 or now - ringAt < 0.3
end

function Parkour.land(fall: number, body: Body)
	lastWall = 0
	if fall > Moves.Roll.Fall and body.steer.Magnitude > 0.3 then
		local way = body.steer.Unit
		Parkour.fling(way * Moves.Roll.Speed, Moves.Roll.Time, 0.2)
		perform("Roll", way, 1.15)
	end
end

local function skid(body: Body, dt: number)
	local flat = Vector3.new(body.velocity.X, 0, body.velocity.Z)
	if body.grounded and flat.Magnitude > Moves.Skid.Speed * 0.6 and body.steer.Magnitude > 0.5 then
		if heading:Dot(body.steer.Unit) < -0.45 and now - skidAt > 0.6 then
			skidAt = now
			perform("Skid", heading)
			Bus.fire("Skid", (root :: BasePart).Position - UP * half)
		end
	end
	if flat.Magnitude > 6 then
		heading = Moves.flatUnit(heading:Lerp(flat.Unit, 1 - math.exp(-dt * 9)))
		if heading.Magnitude < 0.5 then
			heading = flat.Unit
		end
	end
end

-- sparks and dust along the way, and the news for the team that a long move still goes on
local function keepAlive(clip: string, yaw: number)
	if now - tickAt > 0.09 then
		tickAt = now
		Bus.fire("Grind", { kind = clip, position = (root :: BasePart).Position - UP * half })
	end
	if now - sentAt > Moves.Net.Refresh then
		send(clip, yaw)
	end
end

-- true while a move holds the body. `floor` = feet above the monsters' floor
function Parkour.step(dt: number, floor: number, body: Body): boolean
	local r, h = root, humanoid
	if not r or not h then
		return false
	end
	now += dt
	half = r.Size.Y / 2 + h.HipHeight
	local before = flow.level
	Moves.settle(flow, now, move == nil and body.grounded and floor < Moves.Flow.Floor)
	if move then
		flow.at = math.max(flow.at, now - Moves.Flow.Hold) -- never fades in the middle of a ride
	end
	if flow.level ~= before then
		showFlow()
	end

	local m = move
	if m then
		m.time += dt
		if m.time > m.longest + 0.1 then
			release(r.AssemblyLinearVelocity * 0.6, 0.2, 0, 0.3)
		elseif update[m.kind](m, dt, body) and m.kind ~= "Ledge" and m.kind ~= "Bar" then
			keepAlive(m.clip, m.heading)
		end
		return move ~= nil
	end

	skid(body, dt)
	if tryFeatures(body, dt) or tryLedge(body) then
		return true
	end
	if fanAt > 0 then
		if now - fanAt > 0.3 then
			fanAt = -10
			hush("Updraft")
		else
			keepAlive("Updraft", Animator.yawOf(heading))
		end
	end
	if sent == "Superman" then -- out of a cannon: fly until it goes down
		if now - sentAt > 0.15 and (body.grounded or body.velocity.Y < -12) then
			hush("Superman")
		elseif now - sentAt > Moves.Net.Refresh then
			send("Superman", Animator.yawOf(heading))
		end
	end
	return false
end

-- team mates' moves
function Parkour.init()
	Remotes.event("Move").OnClientEvent:Connect(function(mate: Player, id: number, yaw: number)
		if mate and mate ~= Players.LocalPlayer then
			Animator.hear(mate.Character, id, yaw)
		end
	end)
end

return Parkour
