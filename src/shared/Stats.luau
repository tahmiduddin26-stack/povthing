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
	gun: Weapons.Gun, -- the gun in your hands with its gun cards, see Stats.gun
	shotSize: number,
}

local Stats = {}

-- the hidden card that carries the rampage bonus: level = tier, 6 = overdrive
Stats.RAMPAGE = "~Rampage"

-- the hidden card of a power-up that is running, there or not
function Stats.powerCard(kind: string): string
	return "~" .. kind
end
local POWERS: { [string]: { [string]: number } } = {} -- card -> what it multiplies
for kind, info in GameConfig.Powerups.Kinds do
	if info.bonus then
		POWERS[Stats.powerCard(kind)] = info.bonus
	end
end

-- the gun as its cards made it, and how big its shots are
function Stats.gun(id: string, cards: Cards): (Weapons.Gun, number)
	local gun = table.clone(Weapons.gunById[id] or Weapons.guns[1])
	local big, drill = cards.GunBig or 0, cards.GunDrill or 0
	local size = 1 + 0.16 * big
	local deeper = math.ceil(drill / 2) -- 1, 1, 2, 2, 3 more monsters
	gun.damage *= (1 + 0.07 * big) * (1 + 0.05 * drill)
	gun.radius *= 1 + 0.06 * big
	if gun.kind == "rocket" then
		gun.radius *= 1 + 0.07 * drill
	elseif gun.kind == "chain" then
		gun.count += deeper
	else
		gun.pierce += deeper
	end
	local e = if cards[Weapons.GUN_EVOLVED] then Weapons.gunEvolutions[gun.id] else nil
	if e then
		gun.damage *= e.damage or 1
		gun.rate *= e.rate or 1
		gun.radius *= e.radius or 1
		gun.count += e.count or 0
		gun.pierce += e.pierce or 0
		gun.spread = if gun.spread > 0 then gun.spread * (e.spread or 1) else e.spread or 0
		size *= e.size or 1
	end
	return gun, size
end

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
	for card, bonus in POWERS do
		if cards[card] then
			for stat, times in bonus do
				s[stat] *= times
			end
		end
	end
	local out = s :: any
	out.gun, out.shotSize = Stats.gun(loadout.gun, cards)
	return out
end

-- the little shots of a gun card at this level: how many, and what part of the gun's damage each one does
function Stats.little(card: Weapons.GunCard, cards: Cards): (number, number)
	local level = cards[card.id] or 0
	if level == 0 or not card.count or not card.share then
		return 0, 0
	end
	return card.count[level], card.share[level]
end

-- damage of one shot of the gun, before the cards for everything
local function gunDamage(loadout: Loadout, stats: Stats): number
	return stats.gun.damage * (1 + (loadout.gunLevel - 1) * Weapons.GUN_DAMAGE_PER_LEVEL)
end

-- damage of one hit, before critical hits and high ground
function Stats.hitDamage(source: number, loadout: Loadout, cards: Cards, stats: Stats): number
	local little = Weapons.gunCardBySource[source]
	if little then
		local _, share = Stats.little(little, cards)
		local gun = stats.gun
		local volley = if little.id == "GunExtra" and gun.kind ~= "chain" then gun.count else 1
		return gunDamage(loadout, stats) * stats.damage * share * volley
	end
	local w = Weapons.bySource[source]
	if not w then
		return 0
	end
	if source < 20 then
		if w.id ~= loadout.gun then
			return 0
		end
		return gunDamage(loadout, stats) * stats.damage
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
function Stats.hitBudget(source: number, stats: Stats, cards: Cards): number
	if source < 20 then
		local gun = stats.gun
		local shots = gun.rate * stats.fireRate
		local crowd = if gun.radius > 0 then math.max(14, gun.radius * 1.4) else 1
		local little = Weapons.gunCardBySource[source]
		if little then
			local count = Stats.little(little, cards)
			-- extra rockets explode too. The others start once per shot and hit one monster each
			return shots * count * (if little.id == "GunExtra" then crowd else gun.count)
		end
		return shots * gun.count * (gun.pierce + 1) * crowd
	end
	local w = Weapons.bySource[source]
	return w.hits * 40 * stats.fireRate
end

return Stats
