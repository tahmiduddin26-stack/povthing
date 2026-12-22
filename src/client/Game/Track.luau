--!strict
--!native
-- The way of one monster between server snapshots: remembers the last few places and gives a smooth curve through them.
-- Late, lost or uneven packets only bend the curve a little, they never stop it. MonsterView asks where it is right now.

export type Track = { n: number, t: { number }, x: { number }, y: { number }, z: { number }, fresh: boolean }

local Track = {}

local KEEP = 6
local AHEAD = 0.12 -- seconds it runs on by itself when nothing new arrives
local STEP, FASTEST = 12, 85 -- further than this between two snapshots: it was put somewhere else

-- `t` is a guess until the first real snapshot arrives
function Track.new(t: number, x: number, y: number, z: number): Track
	return { n = 1, t = { t }, x = { x }, y = { y }, z = { z }, fresh = true }
end

-- Returns whether it jumped to a new place (no gliding there then)
function Track.push(k: Track, t: number, x: number, y: number, z: number): boolean
	local n = k.n
	if t <= k.t[n] then
		if not k.fresh then
			return false -- old or double
		end
		k.t[n] = t - 0.1
	end
	k.fresh = false
	local gap = t - k.t[n]
	local far = STEP + FASTEST * gap
	if (x - k.x[n]) ^ 2 + (z - k.z[n]) ^ 2 > far * far then
		k.n, k.t[1], k.x[1], k.y[1], k.z[1] = 1, t, x, y, z
		return true
	end
	if n == KEEP then
		for i = 1, KEEP - 1 do
			k.t[i], k.x[i], k.y[i], k.z[i] = k.t[i + 1], k.x[i + 1], k.y[i + 1], k.z[i + 1]
		end
	else
		n += 1
		k.n = n
	end
	k.t[n], k.x[n], k.y[n], k.z[n] = t, x, y, z
	return false
end

-- speed at a point from the speeds before and after it: never shoots past a stop or a turn
local function blend(a: number, b: number): number
	return if a * b > 0 then 2 * a * b / (a + b) else 0
end

local function along(v: { number }, t: { number }, i: number, n: number, k: number, span: number): number
	local a, b = v[i], v[i + 1]
	local slope = (b - a) / span
	local from = if i > 1 then blend((a - v[i - 1]) / (t[i] - t[i - 1]), slope) else slope
	local to = if i + 1 < n then blend(slope, (v[i + 2] - b) / (t[i + 2] - t[i + 1])) else slope
	local k2 = k * k
	local k3 = k2 * k
	return (2 * k3 - 3 * k2 + 1) * a + (k3 - 2 * k2 + k) * span * from + (3 * k2 - 2 * k3) * b + (k3 - k2) * span * to
end

function Track.at(k: Track, time: number): (number, number, number)
	local n, t = k.n, k.t
	if n == 1 or time <= t[1] then
		return k.x[1], k.y[1], k.z[1]
	end
	if time >= t[n] then
		local over = math.min(time - t[n], AHEAD) / (t[n] - t[n - 1])
		return k.x[n] + (k.x[n] - k.x[n - 1]) * over, k.y[n], k.z[n] + (k.z[n] - k.z[n - 1]) * over
	end
	local i = n - 1
	while t[i] > time do
		i -= 1
	end
	local span = t[i + 1] - t[i]
	local part = (time - t[i]) / span
	return along(k.x, t, i, n, part, span), along(k.y, t, i, n, part, span), along(k.z, t, i, n, part, span)
end

return Track
