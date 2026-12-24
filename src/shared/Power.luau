--!strict
-- POWER: one number for how strong a player is, and the same number for what a planet asks for. A new player has 100.
-- It never locks anything: it only tells players when to shop first. Cards of a run do not count.
-- tools/balance.py uses the same formula: change them together.

local Monsters = require(script.Parent.Monsters)
local Stats = require(script.Parent.Stats)
local Weapons = require(script.Parent.Weapons)
local Worlds = require(script.Parent.Worlds)

export type Verdict = "ready" | "risky" | "weak"

local Power = {}

-- how good a gun is in a real fight next to the POPPER at the same level
local GUNS: { [string]: number } = {
	GunPopper = 1,
	GunScatter = 1.15,
	GunBuzz = 1.28,
	GunRanger = 1.45,
	GunFrostray = 1.6,
	GunBoomtube = 1.8,
	GunZapcoil = 1.9,
	GunStarcannon = 1.95,
}
-- the same for heroes
local HEROES: { [string]: number } = {
	HeroRookie = 1,
	HeroSlammer = 1.08,
	HeroVolt = 1.14,
	HeroChomp = 1.18,
	HeroFrostine = 1.22,
	HeroKaboom = 1.28,
	HeroShade = 1.32,
	HeroDisco = 1.36,
	HeroFang = 1.45,
	HeroNova = 1.45,
}

local function mix(attack: number, life: number): number
	return math.floor(100 * attack ^ 0.7 * life ^ 0.3 + 0.5)
end

function Power.of(loadout: Stats.Loadout): number
	local function perk(id: string): number
		return 1 + (loadout.perks[id] or 0) * Weapons.perkById[id].per
	end
	local attack = (GUNS[loadout.gun] or 1) * (1 + (loadout.gunLevel - 1) * Weapons.GUN_DAMAGE_PER_LEVEL) * (HEROES[loadout.hero] or 1)
	attack *= perk("Damage") * perk("FireRate") * perk("Crit") * perk("Xp") ^ 0.25
	return mix(attack, perk("MaxHp"))
end

-- of the profile the client knows
function Power.ofProfile(profile: any): number
	return Power.of({ gun = profile.gun, gunLevel = profile.guns[profile.gun] or 1, hero = profile.hero, perks = profile.perks })
end

-- what a planet asks for
function Power.need(planet: number): number
	local tough = Worlds.level(planet).power
	return mix(tough, Monsters.hurt(tough))
end

function Power.verdict(have: number, need: number): Verdict
	return if have >= need then "ready" elseif have >= need * 0.75 then "risky" else "weak"
end

return Power
