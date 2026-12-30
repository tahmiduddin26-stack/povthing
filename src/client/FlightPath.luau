--!strict
-- The camera path of a flight, as pure maths: where the camera, the hero and the planets are at any moment.
-- Everything is measured in planet radii (`radius`), so the same picture can be shown with a planet of 600 studs under the
-- real arena and with one of 30 studs out in space. client/Flight swaps one for the other and nobody can see it.

export type Rest = { focus: Vector3, pitch: number, distance: number, fov: number? } -- how the camera stands on the ground
export type Shot = { at: CFrame, focus: Vector3, fov: number }

local FlightPath = {}

FlightPath.STEEP = 76 -- looking nearly straight down: only floor in sight, so the scenery can change unseen
FlightPath.GROUND_FOV = 40
FlightPath.SPACE_FOV = 52
FlightPath.PITCH, FlightPath.YAW = 21, 20 -- the view of a whole planet
FlightPath.WIDE = 3.7 -- its distance
local LIFT = 0.3 -- it looks a little above the middle, there the next planet hangs
local NEAR = 0.88 -- the crouch pulls the camera in a little

-- where the planets hang, seen from the one we leave: that one, the one we fly to, the one after it
FlightPath.SLOTS = { Vector3.zero, Vector3.new(-0.2, 1.15, -9.8), Vector3.new(-8, 4.6, -21) }
-- the hero in front of the camera, in studs
FlightPath.HERO = Vector3.new(6.5, -4, -34)
-- light from the upper left, a little from behind the camera: a day side, a night side and the line between them in sight
FlightPath.CLOCK, FlightPath.LATITUDE = 15.6, 45

local function ease(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end
FlightPath.ease = ease

local function mix(a: number, b: number, k: number): number
	return a + (b - a) * k
end
FlightPath.mix = mix

-- how far up the climb is after this share of its time: off at once, then slower and slower
function FlightPath.rise(t: number): number
	return 1 - (1 - t) ^ 2.2 * (1 + 1.7 * t)
end

local function orbit(focus: Vector3, pitch: number, yaw: number, distance: number, roll: number): CFrame
	return CFrame.new(focus)
		* CFrame.Angles(0, math.rad(yaw), 0)
		* CFrame.Angles(-math.rad(pitch), 0, 0)
		* CFrame.new(0, 0, distance)
		* CFrame.Angles(0, 0, math.rad(roll))
end

-- the direction the sun shines from (the same sum Roblox does for ClockTime and GeographicLatitude)
function FlightPath.sun(): Vector3
	local day, tilt = FlightPath.CLOCK / 12 * math.pi, math.rad(FlightPath.LATITUDE - 23.5)
	return Vector3.new(math.sin(day) * math.cos(tilt), -math.cos(day) * math.cos(tilt), math.sin(tilt))
end

-- the camera tips forward until it sees nothing but the floor. k: 0 standing, 1 ready to leave
function FlightPath.tip(rest: Rest, k: number): Shot
	k = ease(k)
	return {
		at = orbit(rest.focus, mix(rest.pitch, FlightPath.STEEP, k), 0, rest.distance * mix(1, NEAR, k), 0),
		focus = rest.focus,
		fov = rest.fov or FlightPath.GROUND_FOV,
	}
end

-- one long pull from the ground (k = 0) until the whole planet is in sight (k = 1). Backwards it is the dive.
-- The distance grows by the same factor every moment, so the speed looks even all the way.
function FlightPath.climb(rest: Rest, planet: Vector3, radius: number, yaw: number, k: number): Shot
	local near, far = rest.distance * NEAR, FlightPath.WIDE * radius
	local distance = near * (far / near) ^ k
	local share = ((distance - near) / (far - near)) ^ 1.1 -- the spot we left stays at the same place of the screen
	local focus = rest.focus:Lerp(planet + Vector3.yAxis * LIFT * radius, share)
	return {
		at = orbit(focus, mix(FlightPath.STEEP, FlightPath.PITCH, ease(k)), yaw * ease(k), distance, 5 * math.sin(k * math.pi)),
		focus = focus,
		fov = mix(rest.fov or FlightPath.GROUND_FOV, FlightPath.SPACE_FOV, ease(k)),
	}
end

-- the end of the climb and the start of the dive
function FlightPath.wide(planet: Vector3, radius: number, yaw: number): Shot
	local focus = planet + Vector3.yAxis * LIFT * radius
	return { at = orbit(focus, FlightPath.PITCH, yaw, FlightPath.WIDE * radius, 0), focus = focus, fov = FlightPath.SPACE_FOV }
end

local function bezier(a: Vector3, b: Vector3, c: Vector3, d: Vector3, t: number): Vector3
	local s = 1 - t
	return a * (s * s * s) + b * (3 * s * s * t) + c * (3 * s * t * t) + d * (t * t * t)
end

-- from one planet to the next: over the shoulder of the first one, in a long bend, to the same view of the second
function FlightPath.cross(from: Vector3, to: Vector3, radius: number, yaw: number, k: number): Shot
	local a, b = FlightPath.wide(from, radius, yaw).at, FlightPath.wide(to, radius, yaw).at
	local t = mix(k, ease(k), 0.8)
	local at = bezier(a.Position, a.Position + Vector3.new(1.6, 1.5, -2.6) * radius, b.Position + Vector3.new(3.2, 1.2, 4) * radius, b.Position, t)
	local bump = math.sin(k * math.pi)
	local swing = math.sin(k * math.pi * 2)
	local cframe = CFrame.new(at)
		* CFrame.Angles(0, math.rad(yaw + 6 * bump * bump), 0)
		* CFrame.Angles(-math.rad(FlightPath.PITCH - 11 * bump * bump), 0, 0)
		* CFrame.Angles(0, 0, math.rad(-8 * swing * bump))
	return { at = cframe, focus = at + cframe.LookVector * 3 * radius, fov = FlightPath.SPACE_FOV + 10 * bump * bump }
end

-- the hero in front of the camera during the crossing: swaying from side to side, closer in the middle
function FlightPath.sway(k: number): Vector3
	local bump = math.sin(k * math.pi)
	return FlightPath.HERO + Vector3.new(-9 * math.sin(k * math.pi * 2) * bump - 2 * bump, 4.5 * bump, 8 * bump)
end

-- the hero on the way between the spot on the ground (share = 1) and its place in front of the camera (share = 0)
function FlightPath.between(camera: CFrame, spot: Vector3, share: number): Vector3
	local to = camera:PointToObjectSpace(spot)
	local far, near = to.Magnitude, FlightPath.HERO.Magnitude
	return camera * (FlightPath.HERO.Unit:Lerp(to.Unit, share).Unit * near * (far / near) ^ share)
end

return FlightPath
