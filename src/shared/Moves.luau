--!strict
-- The parkour moves: every number, and the plain geometry that decides when a move starts. No instances in here, so it can be tested anywhere.
-- client/Game/Parkour runs the moves, client/Animator shows them, server/MoveRelay tells the team mates.

local Arena = require(script.Parent.Arena)

local Moves = {}

-- Clips of shared/AnimData that travel over the network, the place in the list is the id. Only add at the end.
Moves.clips = {
	"Hop",
	"Flip",
	"Twist",
	"Star",
	"Updraft",
	"Superman",
	"Vault",
	"Mantle",
	"WallLeft",
	"WallRight",
	"WallKick",
	"Climb",
	"Zip",
	"Rail",
	"Bar",
	"Roll",
	"Slide",
	"Skid",
	"Dash",
	"Slam",
	"HookThrow",
	"Hook",
	"GadgetThrow",
	"Swing", -- the clip is Zip
	"Tube", -- the clip is Superman
	"Portal", -- the clip is Twist
	"Geyser", -- the clip is Star
	-- the looks of a jump from platform to platform
	"HopFlip",
	"HopSpin",
	"HopDive",
	"Leap", -- the clip is HopFlip
	"Tumble", -- the clip is Roll
}
Moves.idOf = {} :: { [string]: number }
for i, name in Moves.clips do
	Moves.idOf[name] = i
end

-- which clips feed the FLOW, and which of them count as the same move
Moves.counts = {
	Hop = "Hop",
	Flip = "Flip",
	Twist = "Ring",
	Star = "Bounce",
	Updraft = "Updraft",
	Superman = "Cannon",
	Vault = "Vault",
	Mantle = "Mantle",
	WallLeft = "Wall",
	WallRight = "Wall",
	WallKick = "WallKick",
	Climb = "Climb",
	Zip = "Zip",
	Rail = "Rail",
	Bar = "Bar",
	Roll = "Roll",
	Slide = "Slide",
	Hook = "Hook",
	Swing = "Swing",
	Tube = "Tube",
	Portal = "Portal",
	Geyser = "Geyser",
	-- only other looks of the hop
	HopFlip = "Hop",
	HopSpin = "Hop",
	HopDive = "Hop",
} :: { [string]: string }

Moves.Flow = {
	Max = 5,
	Speed = 0.05, -- running speed per step
	Damage = 0.02, -- damage per step, given by the server
	Hold = 2.4, -- seconds of standing around before it fades
	Fade = 0.7, -- seconds per lost step
	Floor = 1, -- feet lower than this touch the monsters' floor: everything is gone
}

Moves.Net = { Rate = 12, Burst = 16, Refresh = 0.4, Expire = 1.1 } -- messages per second, and how long a loop lives without news

-- Studs, seconds, studs per second. `up` is the speed upwards when a move lets go
Moves.Ledge = {
	Near = 1.7, -- the two spots ahead that are looked at
	Far = 3.4,
	Reach = 4.8, -- edges this far above the feet are caught
	Quick = 2.2, -- lower than this: vault instead of grab
	MaxRise = 18, -- not while still shooting up
	Head = 4.6, -- room there has to be over the edge
	Time = 0.36,
	VaultTime = 0.3,
	VaultMin = 1.2,
	VaultMax = 3.8,
	VaultAhead = 2.4,
	VaultSpeed = 32,
}
Moves.Wall = {
	Snap = 3, -- distance to the middle of the wall that counts as touching it
	Gap = 2.15, -- distance while running
	MinSpeed = 7,
	Speed = 34,
	Time = 1.05,
	Rise = 13, -- speed upwards at the start, and how fast that is lost
	Sink = 27,
	KickOut = 30,
	KickAlong = 24,
	KickUp = 66,
	Up = 26,
	ScaleTime = 0.42, -- running straight up when you hit it head on
	ScaleSpeed = 31,
}
-- cables and rails end behind or at the edge of the platform they lead to: Stop = let go this far before the end, and arrive slowly enough to land on it
Moves.Climb = { Snap = 2.6, Gap = 1.75, Speed = 21, Side = 10, Time = 4, OverUp = 44, OverSpeed = 22, KickOut = 26, KickUp = 58 }
-- up a rock, only by running into it (planets of GameConfig.Flow). Into = how straight, After = seconds of pushing on the ground,
-- Least = lower than this is a vault
Moves.Scale = { Snap = 2.3, Gap = 1.75, Into = 0.75, After = 0.09, Least = 3.8, Speed = 23, Side = 10, Time = 3, Stuck = 0.25 }
Moves.Zip = { Snap = 3.6, Speed = 36, Top = 64, Gain = 48, Time = 9, Up = 20, JumpUp = 60, Hands = 3.6, Stop = 7, Ease = 20, EndSpeed = 20 }
Moves.Rail =
	{ Snap = 2.4, Below = 1.6, Above = 2.2, Speed = 38, Top = 46, Gain = 40, Slope = 26, Time = 8, Up = 24, JumpUp = 62, Stop = 0, Ease = 26, EndSpeed = 24 }
-- the rail round the hub never ends: Lap = how much faster every time round
Moves.Track = { Speed = 34, Top = 52, Lap = 6, Fastest = 82, Gain = 34, Slope = 34, JumpIn = 30, JumpUp = 60 }
Moves.Bar = { Snap = 3.8, Hands = 3.9, Time = 17 / 30, From = -62, To = 72, Speed = 24, Up = 28, JumpSpeed = 36, JumpUp = 62 }
Moves.Slide = { Speed = 34, Top = 50, Gain = 60, Side = 13, Time = 4, Fling = 0.4, JumpUp = 62 }
Moves.Fan = { Speed = 42, Gain = 420, Calm = 7 }
Moves.Ring = { Speed = 62, MinTime = 0.4, MaxTime = 1.25, Rest = 0.6 }
Moves.Tube = { Snap = 3.4, Speed = 40, Top = 78, Gain = 90, Time = 4, Up = 20, EndSpeed = 24 }
-- Side, Up = size of the doorway, Deep = this close to it you are through, Out = where you come out, seen from the other door
Moves.Portal = { Side = 3.6, Up = 9, Deep = 1.3, Out = 2.8, Speed = 34, Time = 0.35, Again = 7 }
-- a burst every Beat seconds, it lasts Burst and is announced Tell seconds before
Moves.Geyser = { Beat = 3.6, Burst = 0.8, Tell = 0.9, Reach = 7, Speed = 42, MinTime = 0.9, MaxTime = 1.3 }
Moves.Roll = { Fall = 13, Speed = 36, Time = 0.3 }
Moves.Skid = { Speed = 17, Time = 0.3 }
Moves.Blocked = 6 -- farther than this off its path: something is in the way, let go

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

-- speed on a cable or rail: `left` = studs until it lets go. Brakes at the end
function Moves.ease(pace: number, left: number, ending: number): number
	return math.min(pace, ending + math.max(left, 0) * 3.2)
end

-- place on the line a to b that is closest to p, as a share (0 to 1), and the point itself
function Moves.nearest(a: Vector3, b: Vector3, p: Vector3): (number, Vector3)
	local d = b - a
	local square = d:Dot(d)
	if square < 0.01 then
		return 0, a
	end
	local t = math.clamp((p - a):Dot(d) / square, 0, 1)
	return t, a + d * t
end

function Moves.flatUnit(v: Vector3): Vector3
	local f = flat(v)
	return if f.Magnitude > 0.01 then f.Unit else Vector3.zero
end

-- ZIP: `hands` = where the hands are when stretched up. Gives the share of the cable where the ride starts, nil = no ride
function Moves.zipStart(f: Arena.Feature, hands: Vector3, velocity: Vector3, steer: Vector3, grounded: boolean): number?
	local t, at = Moves.nearest(f.a, f.b, hands)
	local gap = hands - at
	-- cables run over the whole platform they start from: on foot you have to stand under it and mean it
	if flat(gap).Magnitude > (if grounded then 1.8 else Moves.Zip.Snap) or math.abs(gap.Y) > Moves.Zip.Snap then
		return nil
	end
	local axis = f.b - f.a
	if (1 - t) * axis.Magnitude < Moves.Zip.Stop + 5 then
		return nil -- the ride would be over at once
	end
	local wish = if steer.Magnitude > 0.2 then steer else Moves.flatUnit(velocity)
	local along = wish:Dot(Moves.flatUnit(axis))
	return if along > (if grounded then 0.75 else -0.35) then t else nil
end

-- RAIL: share of the rail and which way (1 = a to b, -1 = back)
function Moves.railStart(f: Arena.Feature, feet: Vector3, velocity: Vector3, steer: Vector3, grounded: boolean): (number?, number)
	local t, at = Moves.nearest(f.a, f.b, feet)
	local gap = feet - at
	local width = if grounded then Moves.Rail.Snap * 0.6 else Moves.Rail.Snap
	if flat(gap).Magnitude > width or gap.Y > Moves.Rail.Above or gap.Y < -Moves.Rail.Below or velocity.Y > 8 then
		return nil, 0
	end
	local axis = f.b - f.a
	local way = Moves.flatUnit(axis)
	local along = Moves.flatUnit(velocity):Dot(way)
	if steer.Magnitude > 0.2 then
		along = along * 0.5 + steer:Dot(way)
	end
	if grounded and math.abs(along) < 0.6 then
		return nil, 0 -- walking across it
	end
	local direction = if along >= 0 then 1 else -1
	local left = (if direction > 0 then 1 - t else t) * axis.Magnitude
	if left < 5 then
		return nil, 0
	end
	return t, direction
end

-- BAR: the point to swing around and the way the swing goes
function Moves.barStart(f: Arena.Feature, feet: Vector3, hands: Vector3, velocity: Vector3, steer: Vector3): (Vector3?, Vector3)
	local _, at = Moves.nearest(f.a, f.b, hands)
	-- a normal jump flies over the bar, so everything from the feet up may touch it
	if flat(hands - at).Magnitude > Moves.Bar.Snap or at.Y < feet.Y - 1 or at.Y > hands.Y + Moves.Bar.Snap then
		return nil, Vector3.zero
	end
	local axis = Moves.flatUnit(f.b - f.a)
	local across = Vector3.new(axis.Z, 0, -axis.X)
	local wish = if steer.Magnitude > 0.2 then steer else Moves.flatUnit(velocity)
	local along = wish:Dot(across)
	if math.abs(along) < 0.25 then
		return nil, Vector3.zero
	end
	return at, if along > 0 then across else -across
end

-- angle of the swing, degrees, 0 = hanging straight down. Slow, fast, slow
function Moves.swing(k: number): number
	local x = math.clamp(k, 0, 1)
	local eased = x * 0.45 + x * x * (3 - 2 * x) * 0.55
	return Moves.Bar.From + (Moves.Bar.To - Moves.Bar.From) * eased
end

export type Side = { t: number, normal: Vector3, distance: number, along: Vector3, length: number, height: number }

-- WALL and NET: how the body stands to it. nil = not beside it. normal points from the wall to the body, height = body above the bottom edge
function Moves.beside(f: Arena.Feature, body: Vector3, snap: number): Side?
	local along = Moves.flatUnit(f.b - f.a)
	local length = flat(f.b - f.a).Magnitude
	local offset = flat(body - f.a)
	local s = offset:Dot(along)
	local out = offset - along * s
	local height = body.Y - f.a.Y
	if s < 0 or s > length or out.Magnitude > snap or height < 0 or height > f.height + 1 then
		return nil
	end
	local across = Vector3.new(along.Z, 0, -along.X)
	return {
		t = s / math.max(length, 0.01),
		normal = if out:Dot(across) >= 0 then across else -across,
		distance = out.Magnitude,
		along = along,
		length = length,
		height = height,
	}
end

-- RAMP: how far up (0 at a, 1 at b), how far to the side, and the height of the surface there. nil = not on it
function Moves.onRamp(f: Arena.Feature, feet: Vector3): (number?, number, number)
	local axis = flat(f.b - f.a)
	local way = axis.Unit
	local offset = flat(feet - f.a)
	local s = offset:Dot(way) / axis.Magnitude
	local side = offset:Dot(Vector3.new(-way.Z, 0, way.X))
	if s < 0 or s > 1 or math.abs(side) > f.half + 0.6 then
		return nil, 0, 0
	end
	return s, side, f.a.Y + (f.b.Y - f.a.Y) * s
end

-- TUBE: which way through it (1 = a to b, -1 = back), nil = not at a mouth or not on the way in
function Moves.tubeStart(f: Arena.Feature, body: Vector3, velocity: Vector3, steer: Vector3): number?
	local way = Moves.flatUnit(f.b - f.a)
	local wish = if steer.Magnitude > 0.2 then steer.Unit else Moves.flatUnit(velocity)
	for _, direction in { 1, -1 } do
		local mouth = if direction == 1 then f.a else f.b
		if (body - mouth).Magnitude < Moves.Tube.Snap and wish:Dot(way) * direction > 0.35 then
			return direction
		end
	end
	return nil
end

-- the flat way out of a door, degrees as in the layout
function Moves.facing(degrees: number): Vector3
	return Vector3.new(math.sin(math.rad(degrees)), 0, math.cos(math.rad(degrees)))
end

-- PORTAL: is the body in the doorway at `sill`?
function Moves.inDoor(sill: Vector3, degrees: number, feet: Vector3): boolean
	local out = Moves.facing(degrees)
	local gap = feet - sill
	local side = gap.X * out.Z - gap.Z * out.X
	return math.abs(gap:Dot(out)) < Moves.Portal.Deep and math.abs(side) < Moves.Portal.Side and gap.Y > -1.5 and gap.Y < Moves.Portal.Up
end

-- GEYSER: seconds since its last burst began
function Moves.geyser(f: Arena.Feature, clock: number): number
	return (clock / Moves.Geyser.Beat + f.height) % 1 * Moves.Geyser.Beat
end

-- the throw that carries a body from one point to another: velocity and flight time
function Moves.throw(from: Vector3, to: Vector3, gravity: number, speed: number, shortest: number, longest: number): (Vector3, number)
	local way = to - from
	local time = math.clamp(flat(way).Magnitude / speed, shortest, longest)
	return Vector3.new(way.X / time, way.Y / time + gravity * time / 2, way.Z / time), time
end

-- FLOW: a different move than the last two feeds it
export type Flow = { level: number, last: string, before: string, at: number }

function Moves.newFlow(): Flow
	return { level = 0, last = "", before = "", at = 0 }
end

-- true when the level went up
function Moves.feed(flow: Flow, clip: string, now: number): boolean
	local name = Moves.counts[clip]
	if not name or name == flow.last then
		return false
	end
	flow.at = now
	if name == flow.before then
		flow.last, flow.before = name, flow.last
		return false
	end
	flow.before, flow.last = flow.last, name
	if flow.level < Moves.Flow.Max then
		flow.level += 1
		return true
	end
	return false
end

-- fades while you stand around, ends on the monsters' floor
function Moves.settle(flow: Flow, now: number, onFloor: boolean)
	if onFloor then
		flow.level, flow.last, flow.before = 0, "", ""
	elseif flow.level > 0 and now - flow.at > Moves.Flow.Hold then
		flow.level -= 1
		flow.at = now - Moves.Flow.Hold + Moves.Flow.Fade
		if flow.level == 0 then
			flow.last, flow.before = "", ""
		end
	end
end

return Moves
