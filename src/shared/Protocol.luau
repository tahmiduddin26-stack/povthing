--!strict
--!native
-- Packs enemies, kills, hits and pickups into small buffers, so hundreds of monsters fit on a phone connection.
-- Positions are relative to the arena centre, in 1/64 stud steps, heights in 1/32.

local Protocol = {}

local STEP = 64
local HEIGHT = 32
local HIGHEST = 2047 -- eleven bits: eight in a byte of their own, three next to the state
Protocol.SNAPSHOT_MAX = 105 -- enemies per packet: 9 bytes each, unreliable packets must stay under 1000 bytes

export type Moved = { id: number, x: number, y: number, z: number, hp: number, state: number }
export type Spawned = { id: number, kind: number, hp: number, x: number, z: number, scale: number }
export type Killed = { id: number, killer: number, gem: number, coins: number }
export type Hit = { source: number, seq: number, id: number }

-- enemy states, sent with each position in three bits: 7 is the last one there is room for
Protocol.STATE = { Walk = 0, Attack = 1, Frozen = 2, Charge = 3, Climb = 4, Tumble = 5, Leap = 6, Sleep = 7 }

local function clamp16(v: number): number
	return math.clamp(math.round(v * STEP), -32768, 32767)
end

-- time is the server clock wrapped to a u32 of milliseconds
function Protocol.packSnapshot(time: number, list: { any }, from: number, to: number): buffer
	local b = buffer.create(4 + (to - from + 1) * 9)
	buffer.writeu32(b, 0, math.floor(time * 1000) % 4294967296)
	local o = 4
	for i = from, to do
		local e = list[i]
		local y = math.clamp(math.round(e.y * HEIGHT), 0, HIGHEST)
		buffer.writeu16(b, o, e.id)
		buffer.writei16(b, o + 2, clamp16(e.x))
		buffer.writei16(b, o + 4, clamp16(e.z))
		buffer.writeu8(b, o + 6, y // 8)
		buffer.writeu8(b, o + 7, math.clamp(math.ceil(e.hp / e.maxHp * 255), 0, 255))
		buffer.writeu8(b, o + 8, y % 8 * 8 + e.state)
		o += 9
	end
	return b
end

function Protocol.readSnapshot(b: buffer, each: (id: number, x: number, y: number, z: number, hp: number, state: number) -> ()): number
	for o = 4, buffer.len(b) - 9, 9 do
		local last = buffer.readu8(b, o + 8)
		each(
			buffer.readu16(b, o),
			buffer.readi16(b, o + 2) / STEP,
			(buffer.readu8(b, o + 6) * 8 + last // 8) / HEIGHT,
			buffer.readi16(b, o + 4) / STEP,
			buffer.readu8(b, o + 7) / 255,
			last % 8
		)
	end
	return buffer.readu32(b, 0) / 1000
end

function Protocol.packSpawns(list: { Spawned }): buffer
	local b = buffer.create(#list * 12)
	for i, e in list do
		local o = (i - 1) * 12
		buffer.writeu16(b, o, e.id)
		buffer.writeu8(b, o + 2, e.kind)
		buffer.writeu8(b, o + 3, math.clamp(math.round(e.scale * 50), 1, 255))
		buffer.writef32(b, o + 4, e.hp)
		buffer.writei16(b, o + 8, clamp16(e.x))
		buffer.writei16(b, o + 10, clamp16(e.z))
	end
	return b
end

function Protocol.readSpawns(b: buffer): { Spawned }
	local out = {}
	for o = 0, buffer.len(b) - 12, 12 do
		table.insert(out, {
			id = buffer.readu16(b, o),
			kind = buffer.readu8(b, o + 2),
			scale = buffer.readu8(b, o + 3) / 50,
			hp = buffer.readf32(b, o + 4),
			x = buffer.readi16(b, o + 8) / STEP,
			z = buffer.readi16(b, o + 10) / STEP,
		})
	end
	return out
end

function Protocol.packKills(list: { Killed }): buffer
	local b = buffer.create(#list * 5)
	for i, k in list do
		local o = (i - 1) * 5
		buffer.writeu16(b, o, k.id)
		buffer.writeu8(b, o + 2, k.killer)
		buffer.writeu8(b, o + 3, k.gem)
		buffer.writeu8(b, o + 4, k.coins)
	end
	return b
end

function Protocol.readKills(b: buffer): { Killed }
	local out = {}
	for o = 0, buffer.len(b) - 5, 5 do
		table.insert(out, {
			id = buffer.readu16(b, o),
			killer = buffer.readu8(b, o + 2),
			gem = buffer.readu8(b, o + 3),
			coins = buffer.readu8(b, o + 4),
		})
	end
	return out
end

function Protocol.packHits(list: { Hit }): buffer
	local b = buffer.create(#list * 5)
	for i, h in list do
		local o = (i - 1) * 5
		buffer.writeu8(b, o, h.source)
		buffer.writeu16(b, o + 1, h.seq % 65536)
		buffer.writeu16(b, o + 3, h.id)
	end
	return b
end

function Protocol.readHits(b: buffer): { Hit }
	local out = {}
	for o = 0, math.min(buffer.len(b), 5 * 400) - 5, 5 do
		table.insert(out, { source = buffer.readu8(b, o), seq = buffer.readu16(b, o + 1), id = buffer.readu16(b, o + 3) })
	end
	return out
end

function Protocol.packIds(ids: { number }): buffer
	local b = buffer.create(#ids * 2)
	for i, id in ids do
		buffer.writeu16(b, (i - 1) * 2, id)
	end
	return b
end

function Protocol.readIds(b: buffer): { number }
	local out = {}
	for o = 0, math.min(buffer.len(b), 2 * 400) - 2, 2 do
		table.insert(out, buffer.readu16(b, o))
	end
	return out
end

-- Client and server roll the same critical hits without talking about them.
function Protocol.isCrit(seq: number, id: number, chance: number): boolean
	return (seq * 7919 + id * 104729) % 1000 < chance * 1000
end

return Protocol
