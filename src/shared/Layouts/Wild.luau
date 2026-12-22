--!strict
-- Layout shapes that follow no ruler: fields, forts, ships, mazes. Every function draws one shape with a Builder.

local Builder = require(script.Parent.Builder)
type Builder = Builder.Builder
type Platform = Builder.Platform

local Wild = {}

-- thrown about at random: `sorts` from big to small, bouncers in between
function Wild.scatter(b: Builder, o: { sorts: { { count: number, half: { number }, top: { number }, long: number? } }, bouncers: number })
	local function drop(count: number, put: (x: number, z: number) -> any)
		for _ = 1, 700 do
			if count == 0 then
				return
			end
			if put(b:random(-114, 114), b:random(-114, 114)) then
				count -= 1
			end
		end
	end
	for _, sort in o.sorts do
		drop(sort.count, function(x, z)
			local long = sort.long
			local half = b:random(sort.half[1], sort.half[2])
			local top = b:random(sort.top[1], sort.top[2])
			if not b:near(x, z, top, half * (long or 1), if long then 22 else 17) then
				return nil -- nothing stands alone
			end
			if long then
				local other = half * b:random(long, 1)
				if b.rng:NextNumber() < 0.5 then
					return b:slab(x, z, top, half, other, true)
				end
				return b:slab(x, z, top, other, half, true)
			end
			return b:step(x, z, top, half, true)
		end)
	end
	drop(o.bouncers, function(x, z)
		return b:bouncer(x, z, true)
	end)
end

-- honeycomb: open six-sided cells with walls of small steps. `cells` = columns and rows of the comb
function Wild.hive(b: Builder, o: { z: number, size: number, cells: { { number } }, half: number, tops: { number } })
	local seen: { [number]: boolean } = {}
	local tall = o.size * math.sqrt(3)
	for _, cell in o.cells do
		local cx, cz = cell[1] * o.size * 1.5, o.z + (cell[2] + (cell[1] % 2) / 2) * tall
		for i = 0, 11 do
			local a = math.rad(i * 30)
			local radius = if i % 2 == 0 then o.size else tall / 2
			local x, z = cx + math.cos(a) * radius, cz + math.sin(a) * radius
			local key = math.round(x) * 1000 + math.round(z)
			if not (seen[key] or seen[key + 1] or seen[key - 1] or seen[key + 1000] or seen[key - 1000]) then
				seen[key] = true
				b:step(x, z, if i % 2 == 0 then o.tops[1] else o.tops[2], o.half)
			end
		end
	end
end

-- a square castle: four towers, walls between them, a keep, open towards `gate` (-1 west, 1 east)
function Wild.fort(b: Builder, x: number, z: number, size: number, gate: number): { Platform? }
	local towers: { Platform? } = {}
	for i, corner in { { gate, -1 }, { gate, 1 }, { -gate, -1 }, { -gate, 1 } } do
		towers[i] = b:tower(x + corner[1] * size, z + corner[2] * size, if i <= 2 then 17 else 15)
	end
	local long = size - 6.4 - 4.5
	b:slab(x, z - size, 10, long, 4.5)
	b:slab(x, z + size, 10, long, 4.5)
	b:slab(x - gate * size, z, 10, 4.5, long)
	towers[5] = b:tower(x, z, 20, 6)
	return towers
end

-- pinball table: flippers and a drain in the south, bumpers in the middle, an arc of rails over the top
function Wild.pinball(b: Builder, o: { z: number, arc: number, posts: number })
	local last: Platform? = nil
	for i = 0, o.posts - 1 do
		local a = math.rad(180 + i * 180 / (o.posts - 1))
		local post = b:add("Pillar", math.cos(a) * o.arc, o.z + math.sin(a) * o.arc, 11, 4.6)
		b:rail(last, post)
		last = post
	end
	for _, side in { -1, 1 } do
		b:slab(side * 24, 98, 6, 13, 4) -- flippers
		b:wall(side * 84, 52, side * 48, 88, 12) -- the way down to them
		b:wall(side * 84, 4, side * 84, 44, 12)
		b:slab(side * 60, 44, 9, 6, 9) -- slingshots
		b:step(side * 40, 66, 7, 4.5)
		for i, bumper in { { 62, -26 }, { 40, 2 }, { 66, 14 } } do
			b:bouncer(side * bumper[1], bumper[2])
			if i == 1 then
				b:step(side * (bumper[1] - 14), bumper[2] + 14, 8, 4.5, true)
			end
		end
		for i = 0, 3 do
			b:add("Crumble", side * 104, 8 + i * 14, 6 + i % 2 * 2, 4) -- drop targets
		end
		b:cannon(side * 104, 106, side * 90, -60) -- plunger
		b:tower(side * 36, -84, 15, 5)
		b:step(side * 54, -62, 8, 5)
		b:step(side * 84, -20, 8, 4.5)
	end
	b:bouncer(0, 74)
end

-- a ship seen from above: high stern, low middle, mast, bow. `dir` = where the bow points on its long axis
function Wild.ship(b: Builder, x: number, z: number, alongX: boolean, dir: number): (Platform?, { Platform? })
	local gap = b.gap
	b.gap = 0.5
	local mast: Platform? = nil
	local decks: { Platform? } = {}
	local at = -52
	for i, deck in { { 8, 8, 17 }, { 10, 10, 11 }, { 8, 10, 7 }, { 3.5, 10, 22 }, { 8, 10, 7 }, { 8, 7.5, 10 }, { 5.5, 4.5, 14 } } do
		local along = at + deck[1]
		at += deck[1] * 2 + 0.5
		local hx, hz = if alongX then deck[1] else deck[2], if alongX then deck[2] else deck[1]
		local px, pz = if alongX then x + dir * along else x, if alongX then z else z + dir * along
		local p = b:add(if i == 4 then "Tower" else "Slab", px, pz, deck[3], hx, hz)
		if i == 4 then
			mast = p
		else
			table.insert(decks, p)
		end
	end
	b.gap = gap
	return mast, decks
end

-- square labyrinth: walls inside walls with doors in them, steps in the corridors
function Wild.maze(b: Builder, o: { z: number, inner: number, outer: number, height: number })
	local function side(turn: number, along: number, out: number): (number, number)
		if turn == 0 then
			return along, o.z - out
		elseif turn == 1 then
			return out, o.z + along
		elseif turn == 2 then
			return -along, o.z + out
		end
		return -out, o.z - along
	end
	local middle = (o.inner + o.outer) / 2
	for turn = 0, 3 do
		local shift = b:random(-6, 6)
		for _, part in { { -o.inner + 6, shift - 9 }, { shift + 9, o.inner - 6 } } do
			local x1, z1 = side(turn, part[1], o.inner)
			local x2, z2 = side(turn, part[2], o.inner)
			b:wall(x1, z1, x2, z2, o.height)
		end
		local third = o.outer / 3
		for i = -1, 1 do
			local x1, z1 = side(turn, (i * 2 - 1) * third + 8, o.outer)
			local x2, z2 = side(turn, (i * 2 + 1) * third - 8, o.outer)
			b:wall(x1, z1, x2, z2, o.height)
		end
		for i = 0, 4 do
			local along = -middle + i * middle * 0.4
			local x, z = side(turn, along, middle)
			if i == 0 then
				b:tower(x, z, 16, 6)
			else
				b:step(x, z, if i % 2 == 0 then 12 else 8, 5)
			end
		end
	end
end

-- a tree: a tall trunk and four leaves winding up round it
function Wild.tree(b: Builder, x: number, z: number, top: number, turn: number): Platform?
	local trunk = b:tower(x, z, top, 5.6)
	for i = 0, 3 do
		local a = (i + turn) % 4
		local dx, dz = if a == 0 then 1 elseif a == 2 then -1 else 0, if a == 1 then 1 elseif a == 3 then -1 else 0
		b:step(x + dx * 15, z + dz * 15, 5.5 + i * (top - 7) / 4, 4.4, true)
	end
	return trunk
end

return Wild
