--!strict
-- Hook anchors: every number, which one the hook takes, and the physics of swinging on a rope. No instances in here, so it can be tested anywhere.
-- shared/Layouts/Anchors decides where they hang, client/Game/Swinger lets the hero use them, server/Swings knocks monsters over and pays for chains.

local Anchors = require(script.Parent.Layouts.Anchors)

export type Anchor = Anchors.Anchor

local Swings = {}

Swings.Range = 48 -- studs from the hero to an anchor
Swings.Near = 5
Swings.Cone = 0.7 -- on foot: cosine of half the cone. Inside it an anchor comes before edges and monsters
Swings.AirCone = 0.1 -- in the air nearly everything ahead counts
Swings.Rest = 1.1 -- seconds until the same anchor takes the hook again

-- SWING: hold to swing, let go or jump to fly
Swings.Swing = {
	Time = 5, -- longest swing, then the rope slips
	Tired = 5, -- seconds without a swing after it slipped. Letting go in time costs nothing
	Least = 0.28, -- a short tap still swings this long
	Shortest = 9, -- of the rope
	Reel = 60, -- studs per second the rope gets shorter
	Kick = 34, -- speed every swing starts with, at least
	KickUp = 6,
	Pump = 52, -- studs per second squared, with the stick along the swing
	Push = 6, -- the same without a stick
	Turn = 70, -- with the stick across it: this bends the swing into a circle
	Drag = 0.15, -- share of the speed lost per second
	Top = 78,
	Bump = 18, -- so far off the wanted speed means something is in the way
	Stuck = 0.3, -- seconds of that until it lets go
}
-- letting go of a swing
Swings.Fling = { Boost = 1.12, Up = 26, JumpUp = 44, Least = 30, Most = 82, MostUp = 84, Time = 0.75, Keep = 0.5 }
-- LAUNCH: pulls in and shoots
Swings.Launch = { Time = 0.26, Pace = 125, Under = 5.5, Speed = 58, Up = 74, Fling = 0.8, Keep = 0.45 } -- Under: the feet stop this far below it

-- anchor to anchor. Feet on the monsters' floor or too long without a new one end a chain
Swings.Chain = {
	Keep = 4, -- seconds after letting go
	Rewards = { -- ult = part of the ultimate that is filled up
		{ at = 3, coins = 4, ult = 0.08 },
		{ at = 5, coins = 8, ult = 0.12 },
		{ at = 8, coins = 15, ult = 0.2 },
		{ at = 12, coins = 25, ult = 0.3 },
	},
	Paid = 2, -- each reward pays coins this often in a run
}

-- what the server allows and does
Swings.Server = {
	Slack = 24, -- studs on top of the range: at full speed the server sees the hero a good way behind
	Late = 0.8, -- seconds on top of the longest swing
	Every = 0.2, -- seconds between two hooks
	Way = 12, -- studs the hero has to fly before the next anchor counts for a chain
	Speed = 20, -- studs per second that knock monsters over
	Radius = 5,
	Lean = 8, -- and this far up and down
	Again = 0.8, -- seconds until the same monster is hit once more
	PerTick = 5,
	Most = 18, -- monsters per hook
	Damage = 1.2, -- gun-seconds
	Out = 40, -- speeds of a monster that is knocked over
	Up = 34,
	Shove = 120, -- for elites and bosses
	After = 0.8, -- seconds the flight afterwards still knocks over
	Safe = 0.35, -- a fast swing cannot be hit
}

Swings.Camera = 1.14 -- the picture pulls out this much
Swings.HubCamera = 1.4 -- the hub looks from closer by and less steeply
Swings.Lines = 34 -- speed lines from this speed on

local UP = Vector3.new(0, 1, 0)

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

-- The best anchor for feet at x, y, z looking along (wx, wz). `skip` = the one that is resting.
-- `clear` says whether nothing solid is in the way, it is only asked for anchors that would win.
function Swings.find(
	x: number,
	y: number,
	z: number,
	wx: number,
	wz: number,
	cone: number,
	range: number,
	anchors: { Anchor },
	skip: number?,
	clear: (number, number, number) -> boolean
): Anchor?
	local best, bestValue = nil :: Anchor?, math.huge
	for _, a in anchors do
		if a.id == skip then
			continue
		end
		local dx, dy, dz = a.x - x, a.y - y - 3, a.z - z
		local far = math.sqrt(dx * dx + dy * dy + dz * dz)
		if far > range or far < Swings.Near then
			continue
		end
		local level = math.sqrt(dx * dx + dz * dz)
		-- right overhead it is ahead of everybody
		local along = if level < 6 then 1 else (dx * wx + dz * wz) / level
		local value = far * (1.8 - along)
		if along >= cone and value < bestValue and clear(a.x, a.y, a.z) then
			best, bestValue = a, value
		end
	end
	return best
end

-- the speed a swing starts with. `offset` = from the anchor to the body, `way` = flat direction that is wanted
function Swings.start(velocity: Vector3, offset: Vector3, way: Vector3): Vector3
	local S = Swings.Swing
	local forward = velocity:Dot(way)
	local v = velocity
	if forward < S.Kick then
		v += way * (S.Kick - forward)
	end
	-- a deep fall turns into swing speed, it does not tear at the rope
	v = Vector3.new(v.X, math.max(v.Y, if offset.Y > -S.Shortest then -40 else S.KickUp), v.Z)
	return if v.Magnitude > S.Top then v.Unit * S.Top else v
end

-- One step on the rope. Gives the new speed and the speed the body should be moved with, which also takes it back onto the rope.
function Swings.step(velocity: Vector3, offset: Vector3, rope: number, steer: Vector3, dt: number, gravity: number): (Vector3, Vector3)
	local S = Swings.Swing
	local far = math.max(offset.Magnitude, 0.1)
	local out = offset / far
	local tight = far > rope - 0.15
	local v = velocity
	if tight and v:Dot(out) > 0 then
		-- the rope only turns the speed, it takes nothing away, unless it is torn straight
		local along = v - out * v:Dot(out)
		local size = along.Magnitude
		v = if size > v:Dot(out) * 0.4 then along * (v.Magnitude / size) else along
	end
	local pull = -UP * gravity
	-- with the stick: faster along the swing, and round across it. Against it hardly brakes
	local going = flat(v)
	local pace = going.Magnitude
	if pace > 4 then
		local ahead = going / pace
		local along = steer:Dot(ahead)
		pull += ahead * (S.Push + (if along > 0 then S.Pump * along else S.Pump * 0.25 * along))
		pull += (steer - ahead * along) * S.Turn
	else
		pull += steer * S.Pump
	end
	if tight then
		pull -= out * math.max(pull:Dot(out), 0)
	end
	v = (v + pull * dt) * (1 - S.Drag * dt)
	if v.Magnitude > S.Top then
		v = v.Unit * S.Top
	end
	-- the rope never gets longer, not even for one frame
	local ahead = offset + v * dt
	if ahead.Magnitude > rope then
		return v, (ahead.Unit * rope - offset) / dt
	end
	return v, v
end

-- Slows a flight that would end in the arena's wall. at = where it starts, seen from the middle, half = as far out as it may land
function Swings.inside(at: Vector3, velocity: Vector3, gravity: number, halfX: number, halfZ: number): Vector3
	local time = (velocity.Y + math.sqrt(velocity.Y * velocity.Y + 2 * gravity * math.max(at.Y, 0))) / gravity
	local function axis(from: number, speed: number, half: number): number
		return math.clamp(speed, math.min((-half - from) / time, 0), math.max((half - from) / time, 0))
	end
	return Vector3.new(axis(at.X, velocity.X, halfX), velocity.Y, axis(at.Z, velocity.Z, halfZ))
end

-- the speed after letting go of a swing
function Swings.fling(velocity: Vector3, way: Vector3, jump: boolean): Vector3
	local F = Swings.Fling
	local level = flat(velocity)
	local pace = math.clamp(level.Magnitude * F.Boost, F.Least, F.Most)
	local ahead = if level.Magnitude > 3 then level.Unit else way
	return ahead * pace + UP * math.min(math.max(velocity.Y, 0) + (if jump then F.JumpUp else F.Up), F.MostUp)
end

-- seconds of the pull to a LAUNCH anchor
function Swings.launchTime(distance: number): number
	return math.max(Swings.Launch.Time, distance / Swings.Launch.Pace)
end

return Swings
