--!strict
-- The two skill buttons, HOOK and GADGET: every number, the list of gadgets, and the plain geometry that picks targets.
-- No instances in here, so it can be tested anywhere. server/Skills decides what they do, client/Game/Skills shows them.

local Arena = require(script.Parent.Arena)
local Protocol = require(script.Parent.Protocol)

export type Gadget = {
	id: string, -- also the name of its model
	title: string,
	short: string, -- on the button
	blurb: string,
	color: Color3,
	planet: number, -- free from the moment this planet is unlocked
	coins: number, -- the price before that
	cooldown: number,
	radius: number,
	time: number, -- seconds it works after landing
	damage: number, -- of the last pop, in seconds of shooting with the own gun
	facts: { string }, -- for the menu
}

local rgb = Color3.fromHex
local Skills = {}

Skills.HOOK_PLANET = 2 -- the buttons appear once this planet is unlocked
Skills.GADGET_PLANET = 3
Skills.RANGE = 42 -- studs a gadget is thrown
Skills.FLIGHT = 0.45 -- seconds it flies
Skills.LEAN = 12 -- gadgets reach this far up and down
-- how long elites and bosses are held, compared to the rest
Skills.HOLD = { regular = 1, elite = 0.55, boss = 0.3 } :: { [string]: number }

Skills.Hook = {
	Range = 45,
	Slack = 14, -- what the server allows on top, for the way run meanwhile
	Cone = 0.62, -- cosine of half the cone
	Cooldown = 6,
	Miss = 1, -- cooldown when nothing was in reach
	Out = 0.09, -- seconds until the hook sticks
	Time = 0.35, -- seconds of the pull
	Pace = 105, -- studs per second, for the far ones
	Inset = 2.5, -- lands this far behind the edge
	Higher = 2.5, -- an edge this far above the feet counts as higher
	Up = 22, -- speed when it lets go
	Forward = 17,
	BounceUp = 52, -- off an elite or a boss
	JumpUp = 62,
	Damage = 3, -- gun-seconds, for elites and bosses
	Yank = 1, -- for the small one that is pulled in
	Bonk = 0.6, -- for everybody it bumps into
	BonkRadius = 3.5,
	Stun = 0.7, -- for the elite that was hit
	Safe = 0.8, -- nobody can hurt the hero for this long after the throw
}

Skills.Goo = { Pull = 16 } -- studs around the bomb that are sucked in
Skills.Decoy = { Lure = 44 }
Skills.Bubble = { Rise = 10, Most = 26, Up = 0.5 } -- studs, monsters, seconds until they are up there
Skills.Spring = { Every = 0.55, First = 8, Radius = 5, Out = 34, Up = 52, Pad = 3.4, Height = 3.6 } -- Pad and Height: where players bounce

Skills.gadgets = {
	{
		id = "GadgetGooBomb",
		title = "GOO BOMB",
		short = "BOMB",
		blurb = "SUCKS THEM IN AND BURSTS",
		color = rgb("7CF23F"),
		planet = 1,
		coins = 0,
		cooldown = 10,
		radius = 12,
		time = 0.8,
		damage = 5,
		facts = { "STICKS TO THE CROWD", "PULLS MONSTERS IN", "BIG GOO BURST" },
	},
	{
		id = "GadgetDecoy",
		title = "DECOY",
		short = "DECOY",
		blurb = "THEY CHASE IT, NOT YOU",
		color = rgb("FF9A3C"),
		planet = 4,
		coins = 2500,
		cooldown = 14,
		radius = 10,
		time = 4,
		damage = 4,
		facts = { "WAVES AT MONSTERS", "THEY PILE ON FOR 4 S", "THEN IT POPS" },
	},
	{
		id = "GadgetBubbleTrap",
		title = "BUBBLE TRAP",
		short = "BUBBLE",
		blurb = "LIFTS A WHOLE CROWD",
		color = rgb("6FD8FF"),
		planet = 8,
		coins = 5000,
		cooldown = 13,
		radius = 13,
		time = 3,
		damage = 2.5,
		facts = { "LIFTS THEM FOR 3 S", "THEY CAN NOT HIT YOU", "THEN THEY DROP" },
	},
	{
		id = "GadgetSpringBox",
		title = "SPRING BOX",
		short = "SPRING",
		blurb = "BOING! MONSTERS FLY OFF",
		color = rgb("B06BFF"),
		planet = 13,
		coins = 8000,
		cooldown = 12,
		radius = 8,
		time = 6,
		damage = 1,
		facts = { "LAUNCHES MONSTERS", "WORKS FOR 6 S", "A JUMP PAD FOR YOU" },
	},
	{
		id = "GadgetPartyBall",
		title = "PARTY BALL",
		short = "PARTY",
		blurb = "EVERYBODY HAS TO DANCE",
		color = rgb("FF6FD0"),
		planet = 18,
		coins = 12000,
		cooldown = 14,
		radius = 15,
		time = 3,
		damage = 3,
		facts = { "MONSTERS DANCE FOR 3 S", "DANCERS CAN NOT HIT", "ENDS WITH A POP" },
	},
} :: { Gadget }

Skills.byId = {} :: { [string]: Gadget }
for _, gadget in Skills.gadgets do
	Skills.byId[gadget.id] = gadget
end
Skills.FIRST = Skills.gadgets[1].id

-- `profile` needs the fields unlocked and gadgets
function Skills.owns(profile: any, id: string): boolean
	local gadget = Skills.byId[id]
	return gadget ~= nil and (profile.unlocked >= gadget.planet or profile.gadgets[id] == true)
end

-- HOOK: WHAT IT STICKS TO ----------------------------------------------------------------------------------------------

export type Found = { kind: "edge" | "big" | "small", id: number, x: number, y: number, z: number } -- y = where the feet go

-- the place to land on a platform, seen from (x, z). Behind the edge that is closest
function Skills.landing(p: Arena.Platform, clock: number, drop: number, x: number, z: number): (number, number, number)
	local px, lift, pz = Arena.place(p, clock)
	local w, d = math.max(p.half - Skills.Hook.Inset, 0), math.max(p.halfZ - Skills.Hook.Inset, 0)
	return math.clamp(x, px - w, px + w), p.top + lift - drop, math.clamp(z, pz - d, pz + d)
end

-- how good a point is for somebody at x, y, z who looks along (wx, wz): small is good, nil is out of reach
local function rate(x: number, y: number, z: number, wx: number, wz: number, tx: number, ty: number, tz: number, near: number): number?
	local H = Skills.Hook
	local dx, dy, dz = tx - x, ty - y, tz - z
	local flat = math.sqrt(dx * dx + dz * dz)
	if flat < near or flat * flat + dy * dy > H.Range * H.Range then
		return nil
	end
	local along = (dx * wx + dz * wz) / flat
	return if along >= H.Cone then flat * (1.7 - along) else nil
end

-- Higher edges first, then other platforms, elites and bosses, small monsters. Sleepers never. `clear` says whether nothing solid is in the way,
-- it is only asked for points that would win and also gets the platform's id. `monsters`: tables with id, x, y, z, height, monster (and deadAt when popped).
function Skills.findHook(
	x: number,
	y: number,
	z: number,
	wx: number,
	wz: number,
	platforms: { Arena.Platform },
	clock: number,
	dropOf: (number) -> number,
	monsters: { any },
	clear: (number, number, number, number?) -> boolean
): Found?
	local bestRank, best = 9, math.huge
	local kind, id, fx, fy, fz = "", 0, 0, 0, 0
	for i, p in platforms do
		if p.kind == "Cannon" or p.top < 2 then
			continue
		end
		local drop = dropOf(i)
		if drop > 1 then
			continue -- on its way down
		end
		local tx, ty, tz = Skills.landing(p, clock, drop, x, z)
		local rank = if ty > y + Skills.Hook.Higher then 1 else 2
		-- right beside it only a high one is worth a hook
		local value = rate(x, y, z, wx, wz, tx, ty, tz, if ty - y > 5 then 4 else 8)
		if value and (rank < bestRank or (rank == bestRank and value < best)) and clear(tx, ty, tz, i) then
			bestRank, best, kind, id, fx, fy, fz = rank, value, "edge", i, tx, ty, tz
		end
	end
	if bestRank > 2 then
		for _, e in monsters do
			local rank = if e.monster.tier == "regular" then 4 else 3
			if e.deadAt or e.state == Protocol.STATE.Sleep or rank > bestRank then
				continue
			end
			local value = rate(x, y, z, wx, wz, e.x, e.y, e.z, if rank == 4 then 9 else 5)
			if value and (rank < bestRank or value < best) and clear(e.x, e.y + e.height * 0.5, e.z) then
				bestRank, best, kind, id, fx, fy, fz = rank, value, if rank == 4 then "small" else "big", e.id, e.x, e.y, e.z
			end
		end
	end
	return if kind ~= "" then { kind = kind :: any, id = id, x = fx, y = fy, z = fz } else nil
end

-- seconds of the pull
function Skills.pullTime(distance: number): number
	return math.max(Skills.Hook.Time, distance / Skills.Hook.Pace)
end

-- The way through the air, k from 0 to 1: up first, then over the edge. Never below the edge when it gets there.
function Skills.pullPoint(from: Vector3, to: Vector3, k: number): Vector3
	local left = 1 - k
	local rise = 1 - left * left * left
	local over = k * (0.35 + 0.65 * k)
	return Vector3.new(from.X + (to.X - from.X) * over, from.Y + (to.Y - from.Y) * rise + math.sin(k * math.pi) * 2.5, from.Z + (to.Z - from.Z) * over)
end

-- GADGETS: WHERE THEY GO -----------------------------------------------------------------------------------------------

local WORTH = { regular = 1, elite = 3, boss = 4 } :: { [string]: number }

-- the middle of the thickest crowd in range, sleepers left alone. Nil when nobody is there
function Skills.thickest(monsters: { any }, x: number, z: number, range: number, radius: number): (number?, number, number)
	local near = {}
	for _, e in monsters do
		if e.state ~= Protocol.STATE.Sleep and (e.x - x) ^ 2 + (e.z - z) ^ 2 < range * range then
			table.insert(near, e)
		end
	end
	local reach = radius * radius
	local best, middle = 0, nil :: any
	for _, e in near do
		local sum = 0
		for _, o in near do
			if (o.x - e.x) ^ 2 + (o.z - e.z) ^ 2 < reach then
				sum += WORTH[o.monster.tier]
			end
		end
		if sum > best then
			best, middle = sum, e
		end
	end
	if not middle then
		return nil, 0, 0
	end
	local sx, sz, n = 0, 0, 0
	for _, o in near do
		if (o.x - middle.x) ^ 2 + (o.z - middle.z) ^ 2 < reach then
			sx += o.x
			sz += o.z
			n += 1
		end
	end
	return sx / n, middle.y, sz / n
end

return Skills
