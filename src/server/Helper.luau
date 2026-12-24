--!strict
-- HELPER POWER: a guest rides along to a planet they have not reached yet. For that run their gun and perks are raised
-- to a share of what the planet expects, so they help instead of falling over. Never weaker than what they own.
-- The raised loadout goes out with the Start message, so server and client count with the same numbers.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Stats = require(ReplicatedStorage.Shared.Stats)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local Worlds = require(ReplicatedStorage.Shared.Worlds)

local SHARE = 0.8 -- of the power the planet expects
local PERKS = { "Damage", "FireRate", "MaxHp" }
local GUN_LIMIT = 90 -- gun level, far above what is for sale

local Helper = {}

local function gunPower(id: string): number
	local gun = Weapons.gunById[id]
	return gun.damage * gun.rate * gun.count
end

-- how often stronger than a brand new player this loadout shoots, without its gun level
local function shooting(loadout: Stats.Loadout): number
	local stats = Stats.compute(loadout, {})
	return gunPower(loadout.gun) / gunPower("GunPopper") * stats.damage * stats.fireRate
end

-- share: of what the planet expects, 1 for admins who try a planet out
function Helper.raise(own: Stats.Loadout, planet: number, share: number?): Stats.Loadout
	local much = share or SHARE
	local raised = table.clone(own)
	raised.perks = table.clone(own.perks)
	local part = much * (planet - 1) / math.max(Worlds.COUNT - 1, 1)
	for _, id in PERKS do
		raised.perks[id] = math.max(own.perks[id] or 0, math.floor(Weapons.perkById[id].max * part))
	end
	local missing = much * Worlds.level(planet).power / shooting(raised)
	local level = 1 + math.ceil((missing - 1) / Weapons.GUN_DAMAGE_PER_LEVEL)
	raised.gunLevel = math.clamp(level, own.gunLevel, math.max(GUN_LIMIT, own.gunLevel))
	return raised
end

return Helper
