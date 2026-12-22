--!strict
-- Turns "who you are" (loadout) and "what you picked" (cards) into the numbers used in a run.
-- The client uses it to simulate its own shots, the server to decide how much they hurt. Same input, same result.

local GameConfig = require(script.Parent.GameConfig)
local Weapons = require(script.Parent.Weapons)

export type Loadout = { gun: string, gunLevel: number, hero: string, perks: { [string]: number }, boost: number? }
export type Cards = { [string]: number } -- card id -> level, abilities and passives. "OrbitSaw!" = 1 means evolved
export type Stats = {
	damage: number,
	fireRate: number,
	crit: number,
	critDamage: number,
	speed: number,
	maxHp: number,
	regen: number,
	magnet: number,
	area: number,
	armor: number,
	duration: number,
	slam: number,
	xp: number,
	coins: number,
}

local Stats = {}

-- the hidden card that carries the rampage bonus: level = tier, 6 = overdrive
Stats.RAMPAGE = "~Rampage"

function Stats.compute(loadout: Loadout, cards: Cards): Stats
	local s = {
		damage = 1,
		fireRate = 1,
		crit = 0.05,
		critDamage = 2,
		speed = 1,
		maxHp = 1,
		regen = 0,
		magnet = 1,
		area = 1,
		armor = 0,
		duration = 1,
		slam = 1,
		xp = 1,
		coins = 1,
	} :: { [string]: number }
	local hero = Weapons.heroById[loadout.hero]
	if hero then
		s[hero.stat] += hero.amount
	end
	for id, level in loadout.perks do
		local p = Weapons.perkById[id]
		if p then
			s[p.stat] += p.per * level
		end
	end
	for _, p in Weapons.passives do
		s[p.stat] += p.per * (cards[p.id] or 0)
	end
	s.armor = math.min(s.armor, 0.6)
	s.crit = math.min(s.crit, 0.8)
	s.maxHp = math.floor(GameConfig.Player.MaxHp * s.maxHp)
	local rampage = GameConfig.Rampage.Bonus[cards[Stats.RAMPAGE] or 0]
	if rampage then
		for stat, times in rampage do
			s[stat] *= times
		end
	end
	return s :: any
end

-- damage of one hit, before critical hits and high ground
function Stats.hitDamage(source: number, loadout: Loadout, cards: Cards, stats: Stats): number
	local w = Weapons.bySource[source]
	if not w then
		return 0
	end
	if source < 20 then
		if w.id ~= loadout.gun then
			return 0
		end
		return w.damage * stats.damage * (1 + (loadout.gunLevel - 1) * Weapons.GUN_DAMAGE_PER_LEVEL)
	elseif source < 60 then
		local level = cards[w.id] or 0
		if level == 0 then
			return 0
		end
		return w.damage[level] * stats.damage * (if cards[w.id .. "!"] then 1.6 else 1)
	end
	return w.damage * stats.damage
end

-- the most hits per second a source can honestly make, over all enemies
function Stats.hitBudget(source: number, stats: Stats): number
	local w = Weapons.bySource[source]
	if source < 20 then
		local spread = if w.radius > 0 then 14 else 1
		return w.rate * stats.fireRate * w.count * (w.pierce + 1) * spread
	end
	return w.hits * 40 * stats.fireRate
end

return Stats
