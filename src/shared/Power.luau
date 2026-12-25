--!strict
-- POWER: one number for how strong a player is, and the same number for what a planet asks for. A new player has 100.
-- Cards of a run do not count. A planet that asks for more than GameConfig.Danger.Cap times somebody's power cannot be started:
-- the server enforces it and the client shows it, both with the functions here.
-- tools/balance.py uses the same formula: change them together.

local GameConfig = require(script.Parent.GameConfig)
local Monsters = require(script.Parent.Monsters)
local Planets = require(script.Parent.Planets)
local Stats = require(script.Parent.Stats)
local Weapons = require(script.Parent.Weapons)
local Worlds = require(script.Parent.Worlds)

export type Band = "ready" | "tough" | "unsafe" | "danger"
export type Look = { title: string, color: Color3, dark: boolean } -- dark = dark words on this colour

local Power = {}

-- never the colour alone: every band has its own words
Power.looks = {
	ready = { title = "YOU ARE READY", color = Color3.fromHex("3FDB62"), dark = true },
	tough = { title = "TOUGH", color = Color3.fromHex("FFD23F"), dark = true },
	unsafe = { title = "NOT SAFE", color = Color3.fromHex("E5343F"), dark = false },
	danger = { title = "TOO DANGEROUS", color = Color3.fromHex("7A0F2B"), dark = false },
} :: { [Band]: Look }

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

function Power.band(have: number, need: number): Band
	local D = GameConfig.Danger
	if need <= have * D.Safe then
		return "ready"
	elseif need <= have * D.Tough then
		return "tough"
	end
	return if need <= have * D.Cap then "unsafe" else "danger"
end

-- exactly Cap times is still allowed
function Power.allowed(have: number, planet: number): boolean
	return Power.band(have, Power.need(planet)) ~= "danger"
end

-- how much more power opens this planet, 0 if it is open
function Power.missing(have: number, planet: number): number
	return math.max(math.ceil(Power.need(planet) / GameConfig.Danger.Cap) - have, 0)
end

function Power.refusal(have: number, planet: number): string
	return `TOO DANGEROUS! GET {Power.missing(have, planet)} MORE POWER`
end

-- a planet that was left halfway can always be gone on with
function Power.saved(profile: any, planet: number): boolean
	local save = profile.saves and profile.saves[tostring(planet)]
	return save ~= nil and save.sector > 1
end

-- the newest planet up to `wanted` that may be started. Planet 1 always may
function Power.pick(have: number, wanted: number, exempt: ((number) -> boolean)?): number
	for planet = wanted, 2, -1 do
		if Power.allowed(have, planet) or exempt ~= nil and exempt(planet) then
			return planet
		end
	end
	return 1
end

-- where PLAY goes: the newest planet up to `wanted` that is TOUGH at most. Nobody is sent to a planet that is NOT SAFE for
-- them, they have to choose it themselves. A run that was left halfway on `wanted` goes on
function Power.safest(have: number, wanted: number, saved: (number) -> boolean): number
	if saved(wanted) then
		return wanted
	end
	for planet = wanted, 2, -1 do
		local band = Power.band(have, Power.need(planet))
		if band == "ready" or band == "tough" then
			return planet
		end
	end
	return 1
end

-- the same for the profile the client knows
function Power.play(profile: any): number
	return Power.safest(Power.ofProfile(profile), Planets.next(profile), function(planet)
		return Power.saved(profile, planet)
	end)
end

return Power
