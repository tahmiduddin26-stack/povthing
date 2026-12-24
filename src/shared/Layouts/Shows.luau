--!strict
-- Layout shapes of the second galaxy (planets 26 and up): fairground, tea table, laboratory, mirrored rooms, keyboards.
-- Every function draws one shape with a Builder.

local Builder = require(script.Parent.Builder)
type Builder = Builder.Builder
type Platform = Builder.Platform

local Shows = {}

-- a roller coaster: posts all round the edge of the map, high and low in turns, rails from one to the next
function Shows.coaster(b: Builder, o: { side: number, tops: { number }, half: number })
	local s = o.side
	local track: { { number } } = {
		{ -s, -s },
		{ -s / 3, -s },
		{ s / 3, -s },
		{ s, -s },
		{ s, -s / 3 },
		{ s, s / 3 },
		{ s, s },
		{ s / 3, s },
		{ -s / 3, s },
		{ -s, s },
		{ -s, s / 3 },
		{ -s, -s / 3 },
	}
	local posts: { Platform? } = {}
	for i, at in track do
		posts[i] = b:tower(at[1], at[2], o.tops[(i - 1) % #o.tops + 1], o.half)
	end
	for i = 1, #track do
		b:rail(posts[i], posts[i % #track + 1])
	end
end

-- a place at the table: a tall cup on a saucer, biscuits all round it
function Shows.setting(b: Builder, x: number, z: number, cup: number, biscuits: number): Platform?
	local middle = b:tower(x, z, cup, 6.8)
	for i = 0, biscuits - 1 do
		local a = math.pi * 2 * (i + 0.5) / biscuits
		b:step(x + math.cos(a) * 20, z + math.sin(a) * 20, if i % 2 == 0 then 6 else 8.5, 4.8, true)
	end
	return middle
end

-- long benches in rows with aisles between them, every second row shifted
function Shows.benches(b: Builder, o: { rows: { number }, every: number, half: number, deep: number, tops: { number } }): { Platform? }
	local list: { Platform? } = {}
	for n, z in o.rows do
		local shift = if n % 2 == 0 then o.every / 2 else 0
		for x = -o.every * 2 + shift, o.every * 2, o.every do
			table.insert(list, b:slab(x, z, o.tops[(#list + n) % #o.tops + 1], o.half, o.deep, true))
		end
	end
	return list
end

-- a pinwheel: four long arms round a small middle, each climbing the other way
function Shows.pinwheel(b: Builder, x: number, z: number, low: number, high: number, turn: boolean): Platform?
	local s = if turn then -1 else 1
	b:slab(x + 13, z + s * 6, low, 9.5, 5.5, true)
	b:slab(x - 13, z - s * 6, low + (high - low) * 0.66, 9.5, 5.5, true)
	b:slab(x - s * 6, z + 17, low + (high - low) * 0.33, 5.5, 9.5, true)
	return b:slab(x + s * 6, z - 17, high, 5.5, 9.5, true)
end

-- a keyboard: white keys side by side that climb like a scale, black keys behind them
function Shows.keys(b: Builder, o: { z: number, behind: number, count: number, every: number, low: number, up: number, black: number, from: number? })
	local first = o.from or -(o.count - 1) / 2 * o.every
	for i = 0, o.count - 1 do
		local x = first + i * o.every
		b:slab(x, o.z, o.low + o.up * i, o.every / 2 - 2, 13, true)
		if i % 7 ~= 2 and i % 7 ~= 6 and i < o.count - 1 then
			b:add("Pillar", x + o.every / 2, o.z + o.behind, o.black + o.up * i, 4.4, 7, true)
		end
	end
end

-- the bars of an equaliser: lifts in a row that dance up and down
function Shows.equaliser(b: Builder, o: { x: number, z: number, count: number, every: number, low: number, highs: { number } })
	for i = 0, o.count - 1 do
		b:lift(o.x + (i - (o.count - 1) / 2) * o.every, o.z, o.low, o.highs[i % #o.highs + 1], 5)
	end
end

return Shows
