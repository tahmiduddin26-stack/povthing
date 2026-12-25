--!strict
-- Layout shapes made of circles and curves. Every function draws one shape with a Builder.
-- Angles in degrees: 0 = east, 90 = south (towards the camera), 270 = north.

local Builder = require(script.Parent.Builder)
type Builder = Builder.Builder
type Platform = Builder.Platform

local Round = {}

local function spot(x: number, z: number, radius: number, degrees: number): (number, number)
	local a = math.rad(degrees)
	return x + math.cos(a) * radius, z + math.sin(a) * radius
end

-- flower beds: petals of low steps round the middle, stones in the gaps between them
function Round.flower(b: Builder, o: { z: number, petals: number, radius: number, petal: number, beds: number })
	local stones: { Platform? } = {}
	for i = 0, o.petals - 1 do
		local turn = i * 360 / o.petals
		local px, pz = spot(0, o.z, o.radius, turn)
		for k = 0, o.beds - 1 do
			local x, z = spot(px, pz, o.petal, turn + k * 360 / o.beds)
			b:step(x, z, if k % 2 == 0 then 6 else 7.5, 5)
		end
		if i % 2 == 1 then
			b:bouncer(px, pz)
		end
		local sx, sz = spot(0, o.z, o.radius, turn + 180 / o.petals)
		local north = sz < o.z - 10
		if math.abs(sx) > 5 then
			table.insert(stones, b:tower(sx, sz, if north then 12 else 7, 6))
		end
	end
	return stones
end

-- one long arm of steps that winds round the middle and climbs towards it
function Round.spiral(
	b: Builder,
	o: { z: number, from: number, start: number, turns: number, grow: number, gap: number, low: number, high: number, half: number }
)
	local angle, last = o.start, o.start + o.turns * 360
	while angle < last do
		local k = (angle - o.start) / (last - o.start)
		local radius = o.from + (angle - o.start) / 360 * o.grow
		local x, z = spot(0, o.z, radius, angle)
		b:step(x, z, o.high + (o.low - o.high) * k + b:random(-0.5, 0.5), o.half)
		angle += math.deg(o.gap / radius)
	end
end

-- spider web: spokes of small posts, rails as threads between them
function Round.web(b: Builder, o: { z: number, spokes: number, rings: { { radius: number, top: number } }, threads: number })
	local turn = 180 / o.spokes
	for r, ring in o.rings do
		local posts: { Platform? } = {}
		for i = 0, o.spokes - 1 do
			local x, z = spot(0, o.z, ring.radius, turn + i * 360 / o.spokes)
			if math.abs(x) > 26 or z < 8 or z > 44 then
				posts[i + 1] = b:add("Pillar", x, z, ring.top, 4.4)
			end
		end
		if r > #o.rings - o.threads then
			for i = 1, o.spokes do
				b:rail(posts[i], posts[i % o.spokes + 1])
			end
		end
		if r > 1 then
			local between = (ring.radius + o.rings[r - 1].radius) / 2
			for i = 0, o.spokes - 1 do
				local x, z = spot(0, o.z, between - 4, i * 360 / o.spokes)
				if math.abs(x) > 26 or z > 46 or z < 8 then
					b:step(x, z, ring.top - 3, 3.8)
				end
			end
		end
	end
end

-- a thick ring of pads of all sizes, open to the south
function Round.atoll(b: Builder, o: { z: number, near: number, far: number, opening: number, count: number })
	local tries, count = 0, 0
	while count < o.count and tries < 1500 do
		tries += 1
		local big = tries < 300
		local x, z = spot(0, o.z, b:random(o.near, o.far), 90 + b:random(o.opening, 360 - o.opening))
		local half = if big then b:random(7.5, 9.5) else b:random(3.6, 6)
		if b:step(x, z, if big then b:random(8, 10) else b:random(5.5, 7), half, true) then
			count += 1
		end
	end
end

-- a hill: a peak, a ring of high steps, a ring of low ones
function Round.hill(b: Builder, x: number, z: number, rings: { { radius: number, count: number, top: number, half: number } }, peak: number?)
	if peak then
		b:tower(x, z, peak, 7)
	end
	for r, ring in rings do
		for i = 0, ring.count - 1 do
			local px, pz = spot(x, z, ring.radius, (i + r / 2) * 360 / ring.count)
			b:step(px, pz, ring.top + b:random(-0.5, 0.5), ring.half, true)
		end
	end
end

-- clock face: twelve hours on the rim, hands sweeping round inside, a gearwheel in every corner
function Round.clock(b: Builder, o: { z: number, rim: number, hands: { { radius: number, count: number, top: number } }, gear: number })
	for i = 0, 11 do
		local x, z = spot(0, o.z, o.rim, i * 30)
		if i % 3 == 0 then
			b:tower(x, z, 15)
		else
			b:step(x, z, 9, 5.2)
		end
	end
	for i, hand in o.hands do
		b:orbit(0, o.z, hand.radius, hand.count, hand.top, 5, i % 2 == 1)
	end
	for _, x in { -94, 94 } do
		b:tower(x, 86, 13, 5.6)
		b:orbit(x, 86, o.gear, 3, 8, 4, x < 0)
	end
end

-- a star drawn with its outline, climbing from the inner corners to the tips. Returns inner corners and tips
function Round.star(b: Builder, o: { z: number, tips: number, inner: number, outer: number, low: number, high: number }): ({ Platform? }, { Platform? })
	local corners: { Platform? }, tips: { Platform? } = {}, {}
	local part = 180 / o.tips
	for i = 0, o.tips - 1 do
		local angle = 90 + i * part * 2
		local tx, tz = spot(0, o.z, o.outer, angle)
		table.insert(tips, b:tower(tx, tz, o.high, 6.4))
		for side = -1, 1, 2 do
			local ix, iz = spot(0, o.z, o.inner, angle + side * part)
			if side == 1 then
				table.insert(corners, b:step(ix, iz, o.low, 5))
			end
			for _, k in { 0.29, 0.58 } do
				b:step(ix + (tx - ix) * k, iz + (tz - iz) * k, o.low + (o.high - o.low) * k, 4.8)
			end
		end
	end
	return corners, tips
end

-- waves rolling out of the north-west corner, each a long arc of steps that swells and falls
function Round.waves(b: Builder, o: { arcs: { number }, gap: number, low: number, high: number })
	local at = -130
	for n, radius in o.arcs do
		local angle = math.deg(8 / radius) + (n % 2) * math.deg(o.gap / 2 / radius)
		while angle < 90 do
			local x, z = spot(at, at, radius, angle)
			if math.max(x, z) < 113 and math.min(x, z) > -113 then
				local swell = math.sin(math.rad(angle * 6 + n * 70))
				local thin = if b.scale < 1 then 1 else 0 -- keeps the lanes open
				b:step(x, z, o.low + (o.high - o.low) * swell * swell, if n % 2 == 0 then 5.6 - thin * 0.6 else 4.8 - thin * 0.4, true)
			end
			angle += math.deg(o.gap / radius)
		end
	end
end

-- a figure of eight made of little stones
function Round.eight(b: Builder, o: { z: number, wide: number, deep: number, gap: number, half: number, low: number, high: number })
	local lastX, lastZ = math.huge, math.huge
	for i = 0, 720 do
		local t = i / 720 * math.pi * 2
		local x, z = o.wide * math.cos(t), o.z + o.deep * math.sin(t * 2)
		if (x - lastX) ^ 2 + (z - lastZ) ^ 2 >= o.gap * o.gap then
			lastX, lastZ = x, z
			b:step(x, z, o.low + (o.high - o.low) * (0.5 + 0.5 * math.sin(t * 5)), o.half, true)
		end
	end
end

return Round
