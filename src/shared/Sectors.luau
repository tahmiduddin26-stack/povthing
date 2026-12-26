--!strict
-- A planet is played in 5 sectors. 1 to 4 each have so many monsters to clear, 5 is the final monster itself.
-- Sector 1 is the plain start. 2 to 4 each have a twist, and every planet has its own three. The surge is the end of a sector.
-- RunService plays them, the HUD shows them.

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
}

local Sectors = {}

Sectors.GIANT = 1.5 -- one size for all of them, so the client can get their bodies ready

Sectors.COUNT = 5
Sectors.FIGHTS = 4 -- the ones before the final monster
Sectors.Focus = 0.7 -- part of the groups that follow the twist
Sectors.RingSize = 16
Sectors.RingRadius = 46
Sectors.Quota = 0.5 -- monsters to clear: this part of all that would come in the planned time
Sectors.SurgeLeft = 0.4 -- the surge begins when this part of them is left
Sectors.Stragglers = 3 -- so few may be out of reach at the end,
Sectors.Patience = 14 -- they give up after so many seconds without a kill
Sectors.Coins = 6 -- for everybody, at the end of each
Sectors.Heal = 0.15 -- of the full health
Sectors.SurgeShare = 0.32 -- a surge never fills more of a sector than this
Sectors.Elites = { [2] = 0.25, [4] = 0.25 } :: { [number]: number } -- when in the sector a big one comes
Sectors.HuntAt = 0.05

Sectors.plain = { id = "Plain", title = "", from = 1, spawn = 1, hp = 1, speed = 1, size = 1, gem = 0 } :: Twist

Sectors.twists = {
	{
		id = "Stampede",
		title = "STAMPEDE! THEY ARE FAST",
		roles = { runner = true, charger = true },
		from = 1,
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
		spawn = 0.42,
		hp = 2.4,
		speed = 0.92,
		size = Sectors.GIANT,
		gem = 1,
	},
	{ id = "Ring", title = "SURROUNDED! BREAK OUT", from = 1, spawn = 0.75, hp = 1, speed = 1, size = 1, gem = 0, ring = 9 },
	{
		id = "Sky",
		title = "LOOK UP! THEY FLY AND JUMP",
		roles = { flyer = true, leaper = true },
		needs = { flyer = true, leaper = true },
		from = 2,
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
		spawn = 0.8,
		hp = 1,
		speed = 1,
		size = 1,
		gem = 0,
	},
	{ id = "Hunt", title = "BIG GAME HUNT", from = 3, spawn = 0.8, hp = 1, speed = 1, size = 1, gem = 0, elite = true },
} :: { Twist }

-- the twists of a planet's sectors 1 to 4, always the same for the same planet
function Sectors.plan(planet: number, regulars: { string }): { Twist }
	local open = {}
	for _, twist in Sectors.twists do
		local fits = twist.needs == nil
		for _, model in regulars do
			local needs = twist.needs
			fits = fits or (needs ~= nil and needs[Monsters.byName[model].role] == true)
		end
		if fits and planet >= twist.from then
			table.insert(open, twist)
		end
	end
	local rng = Random.new(planet * 7919)
	for i = #open, 2, -1 do
		local j = rng:NextInteger(1, i)
		open[i], open[j] = open[j], open[i]
	end
	return { Sectors.plain, open[1], open[2], open[3] }
end

return Sectors
