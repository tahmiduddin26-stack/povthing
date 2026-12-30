--!strict
-- A planet is played in 5 sectors. 1 to 4 each have so many monsters to clear, 5 is the final monster itself.
-- Sector 1 is the plain start. 2 to 4 each have a twist, and every planet has its own three. The surge is the end of a sector.
-- RunService plays them, the HUD shows them.
-- The first planet is short: sectors 1 and 2, then right away 5. The code always says 5 for the boss (its arena, light, music and
-- statistics hang on that number). What players read comes from `shown` and `count`.

local Monsters = require(script.Parent.Monsters)

export type Twist = {
	id: string,
	title: string, -- under "SECTOR 2 OF 5"
	roles: { [string]: boolean }?, -- these monsters come first
	needs: { [string]: boolean }?, -- only on planets that have one of these
	from: number, -- first planet that can have it
	spawn: number, -- all of these multiply
	hp: number,
	speed: number,
	size: number,
	gem: number, -- so many sizes bigger
	ring: number?, -- seconds between two rings that close in from all sides
	elite: boolean?, -- one more of the big ones
	ringAt: number?, -- one single ring, when this part of the sector is cleared
	eliteAt: number?, -- a big one comes at this part
	door: string?, -- "big" or "many": which of the two gates may lead here (shared/Doors),
	doorFrom: number?, -- from which planet, where it is not `from`
	word: string?, -- and what stands on it
}

local Sectors = {}

Sectors.GIANT = 1.5 -- one size for all of them, so the client can get their bodies ready

Sectors.COUNT = 5
Sectors.FIGHTS = 4 -- the ones before the final monster
Sectors.Short = { [1] = 2 } :: { [number]: number } -- planet = its fights, where it is not FIGHTS
Sectors.Focus = 0.7 -- part of the groups that follow the twist
Sectors.RingSize = 16
Sectors.RingRadius = 46
Sectors.Quota = 0.5 -- monsters to clear: this part of all that would come in the planned time
Sectors.SurgeLeft = 0.4 -- the surge begins when this part of them is left
Sectors.Stragglers = 3 -- so few may be out of reach at the end,
Sectors.Patience = 14 -- they give up after so many seconds without a kill
-- the chest at the end of each, everybody has their own (Progress.openChest). On average 6.3 coins: tools/balance.py counts on that
Sectors.Chest = {
	Small = { 3, 5 },
	Jackpot = 40,
	Chance = 0.05, -- of the jackpot
	Sure = 30, -- the chest after so many small ones less one is a jackpot for certain
}
Sectors.Heal = 0.15 -- of the full health
Sectors.SurgeShare = 0.32 -- a surge never fills more of a sector than this
Sectors.Elites = { [2] = 0.25, [4] = 0.25 } :: { [number]: number } -- when in the sector a big one comes
Sectors.HuntAt = 0.05

-- how many fights a planet has before its final monster
function Sectors.fights(planet: number): number
	return Sectors.Short[planet] or Sectors.FIGHTS
end

-- all sectors of a planet, the final monster too
function Sectors.count(planet: number): number
	return Sectors.fights(planet) + 1
end

-- the sector a planet really has for this number: what lies behind its last fight is the final monster
function Sectors.fit(planet: number, sector: number): number
	return if sector > Sectors.fights(planet) then Sectors.COUNT else math.max(sector, 1)
end

-- the number players read
function Sectors.shown(planet: number, sector: number): number
	return math.min(sector, Sectors.count(planet))
end

Sectors.plain = { id = "Plain", title = "", from = 1, spawn = 1, hp = 1, speed = 1, size = 1, gem = 0 } :: Twist

-- how the game begins: a bit of everything, so the first minute already looks like the game. The clock of it is in GameConfig.Swarm[1]
Sectors.opening = {
	id = "Opening",
	title = "",
	from = 1,
	spawn = 1,
	hp = 1,
	speed = 1,
	size = 1,
	gem = 0,
	ringAt = 0.3,
	eliteAt = 0.55,
} :: Twist

Sectors.twists = {
	{
		id = "Stampede",
		title = "STAMPEDE! THEY ARE FAST",
		roles = { runner = true, charger = true },
		from = 1,
		door = "many",
		word = "STAMPEDE",
		spawn = 1.3,
		hp = 0.7,
		speed = 1.25,
		size = 1,
		gem = 0,
	},
	{
		id = "Giants",
		title = "GIANTS! FEW BUT HUGE",
		roles = { tank = true, chaser = true },
		from = 1,
		door = "big",
		word = "GIANTS",
		spawn = 0.42,
		hp = 2.4,
		speed = 0.92,
		size = Sectors.GIANT,
		gem = 1,
	},
	{
		id = "Horde", -- only behind a gate
		title = "CRAZY HORDE! THEY ARE EVERYWHERE",
		from = math.huge,
		doorFrom = 1,
		door = "many",
		word = "CRAZY HORDE",
		spawn = 1.7,
		hp = 0.55,
		speed = 1.05,
		size = 1,
		gem = 0,
	},
	{
		id = "Ring",
		title = "SURROUNDED! BREAK OUT",
		from = 1,
		door = "many",
		word = "SURROUNDED",
		spawn = 0.75,
		hp = 1,
		speed = 1,
		size = 1,
		gem = 0,
		ring = 9,
	},
	{
		id = "Sky",
		title = "LOOK UP! THEY FLY AND JUMP",
		roles = { flyer = true, leaper = true },
		needs = { flyer = true, leaper = true },
		from = 2,
		door = "many",
		word = "FLYERS",
		spawn = 1,
		hp = 0.9,
		speed = 1.1,
		size = 1,
		gem = 0,
	},
	{
		id = "Spit",
		title = "INCOMING! DODGE THE SHOTS",
		roles = { shooter = true, exploder = true },
		needs = { shooter = true, exploder = true },
		from = 3,
		door = "many",
		word = "SHOOTERS",
		spawn = 0.8,
		hp = 1,
		speed = 1,
		size = 1,
		gem = 0,
	},
	{
		id = "Hunt",
		title = "BIG GAME HUNT",
		from = 3,
		doorFrom = 1,
		door = "big",
		word = "BIG MONSTER",
		spawn = 0.8,
		hp = 1,
		speed = 1,
		size = 1,
		gem = 0,
		elite = true,
	},
} :: { Twist }

Sectors.byId = {} :: { [string]: Twist }
for _, twist in Sectors.twists do
	Sectors.byId[twist.id] = twist
end

-- does the planet have the monsters for it?
function Sectors.fits(twist: Twist, regulars: { string }): boolean
	local needs = twist.needs
	if not needs then
		return true
	end
	for _, model in regulars do
		if needs[Monsters.byName[model].role] then
			return true
		end
	end
	return false
end

-- the big one of a hunt
function Sectors.hunted(elites: { string }, sector: number): string
	return elites[(sector // 2) % #elites + 1]
end

-- the twists of a planet's sectors 1 to 4, always the same for the same planet. From sector 2 on the gate the crew takes
-- puts another one in its place (shared/Doors)
function Sectors.plan(planet: number, regulars: { string }): { Twist }
	local open = {}
	for _, twist in Sectors.twists do
		if Sectors.fits(twist, regulars) and planet >= twist.from then
			table.insert(open, twist)
		end
	end
	local rng = Random.new(planet * 7919)
	for i = #open, 2, -1 do
		local j = rng:NextInteger(1, i)
		open[i], open[j] = open[j], open[i]
	end
	return { if planet == 1 then Sectors.opening else Sectors.plain, open[1], open[2], open[3] }
end

return Sectors
