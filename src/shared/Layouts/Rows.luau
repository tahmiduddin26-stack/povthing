--!strict
-- Layout shapes made of straight lines, rows and blocks. Every function draws one shape with a Builder.

local Builder = require(script.Parent.Builder)
type Builder = Builder.Builder
type Platform = Builder.Platform

local Rows = {}

-- a processional way between two rows of obelisks, broad stairs of stone rising on both sides
function Rows.avenue(b: Builder, o: { obelisks: { number }, stairs: { { x: number, half: number, top: number } }, rows: { number }, deep: number })
	for _, side in { -1, 1 } do
		for i, z in o.obelisks do
			b:tower(side * 32, z, if i % 2 == 0 then 13 else 16)
		end
		for _, stair in o.stairs do
			for _, z in o.rows do
				b:slab(side * stair.x, z, stair.top, stair.half, o.deep)
			end
		end
	end
end

-- long piers from both shores, reaching in between each other like the teeth of a comb
function Rows.piers(b: Builder, o: { west: { number }, east: { number }, ferries: { number } })
	for side, list in { o.west, o.east } do
		local sx = if side == 1 then -1 else 1
		for i, z in list do
			local top = if i % 2 == 0 then 9 else 6
			b:slab(sx * 98, z, top, 18, 6)
			local head = b:slab(sx * 57, z, top + 1, 17, 6)
			b:tower(sx * 77.5 + sx * 34, z + 14, 13, 4, true)
			if head and i < #list then
				b:step(sx * 57, z + 24, 6.5, 3.6, true)
			end
		end
	end
	for _, z in o.ferries do
		b:mover(0, z, 7, 16, true, nil, 7, 4.5)
	end
end

-- city blocks: roofs of all heights with streets between them and one broad avenue in the middle
function Rows.blocks(b: Builder, o: { columns: { number }, rows: { number }, half: { number }, tops: { number } })
	local start = b.rng:NextInteger(0, 3)
	for _, side in { -1, 1 } do
		for i, x in o.columns do
			for k, z in o.rows do
				local top = o.tops[(i * 3 + k * 2 + side + start) % #o.tops + 1]
				b:slab(side * x, z, top, b:random(o.half[1], o.half[2]), b:random(o.half[1], o.half[2]))
			end
		end
	end
end

-- a busy road to cross: counters that stand still, belts that never do
function Rows.lanes(b: Builder, o: { counters: { { z: number, top: number } }, belts: { { z: number, top: number } }, half: number })
	for n, row in o.counters do
		local shift = if n % 2 == 0 then 0 else 24
		for x = -96 + shift, 96, 48 do
			b:slab(x, row.z, row.top, o.half, 6, true)
		end
	end
	for _, row in o.belts do
		local phase = b.rng:NextNumber()
		for x = -95, 95, 38 do
			b:mover(x, row.z, row.top, 10, true, phase, 6.5, 4.5)
		end
	end
end

-- a backbone of big blocks from west to east, pairs of ribs bending away from it
function Rows.ribs(
	b: Builder,
	o: { z: number, from: number, every: number, count: number, north: { number }, south: { number }, tops: { number }, lean: number }
)
	for i = 0, o.count - 1 do
		local x = o.from + i * o.every
		b:add("Pillar", x, o.z, if i % 2 == 0 then 14 else 11, if b.scale < 1 then 5 else 5.4, if b.scale < 1 then 5.8 else 6.5) -- keeps the lanes open
		if i % 2 == 0 then
			for side, list in { o.north, o.south } do
				for k, z in list do
					b:slab(x + o.lean * k * k, z, o.tops[k], 4.4, 13, side == 2)
				end
			end
		end
	end
end

-- a winding river, its banks climbing away from the water in steps
function Rows.river(b: Builder, o: { swing: number, bend: number, bank: { number }, tops: { number }, rows: number, half: number })
	for n = 0, o.rows - 1 do
		local z = -108 + n * 216 / (o.rows - 1)
		local middle = o.swing * math.sin((z - 26) / o.bend)
		for _, side in { -1, 1 } do
			for i, away in o.bank do
				b:step(middle + side * away, z, o.tops[i] + b:random(-0.6, 0.6), o.half, true)
			end
		end
	end
end

-- the squares of a picnic blanket
function Rows.squares(b: Builder, o: { cell: number, half: number, tops: { number } })
	local n = math.floor((Builder.LIMIT - o.half) / o.cell)
	for i = -n, n do
		for k = -n, n do
			if (i + k) % 2 == 0 then
				b:slab(i * o.cell, k * o.cell, o.tops[(k + n) % #o.tops + 1], o.half, o.half, true)
			end
		end
	end
end

-- space station: four arms out of a hub, solar panels between them, a loop of rails round it all
function Rows.cross(b: Builder, o: { z: number, arm: { number }, loop: number, panel: number })
	local ends: { Platform? } = {}
	for i, dir in { { 1, 0 }, { 0, 1 }, { -1, 0 }, { 0, -1 } } do
		local dx, dz = dir[1], dir[2]
		local last: Platform? = nil
		for k, along in o.arm do
			local long, wide = 9, 6
			if dz > 0 and along < 70 then
				continue -- players land here
			end
			last = b:slab(dx * along, o.z + dz * along, 7 + k * 2, if dx ~= 0 then long else wide, if dx ~= 0 then wide else long) or last
		end
		ends[i * 2 - 1] = last
		local px, pz = dx - dz, dz + dx
		ends[i * 2] = b:tower(px * o.loop, o.z + pz * o.loop, 14, 6)
		b:slab(px * o.panel, o.z + pz * o.panel, 6, 10, 10)
	end
	for i = 1, 8 do
		b:rail(ends[i], ends[i % 8 + 1])
	end
end

return Rows
