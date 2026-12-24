--!strict
-- The 110 monsters: which set they belong to, how they fight (role) and how they move (gait).
-- `kind` is the number sent over the network. Never reorder the list, only add to the end.
-- Numbers here are for level 1. Monsters.stats() scales them for a level.

export type Role = "chaser" | "runner" | "tank" | "flyer" | "leaper" | "shooter" | "exploder" | "charger" | "splitter" | "slammer" | "boss"
export type Tier = "regular" | "elite" | "boss"
export type Gait = "walk" | "hop" | "glide" | "fly" | "float" | "scuttle" | "trot" | "pace" | "wheels"
export type Monster = { kind: number, model: string, title: string, set: string, tier: Tier, role: Role, gait: Gait }
export type RoleStats = { hp: number, speed: number, damage: number, gem: number }

local Monsters = {}

-- hp, speed (studs per second, players run at 25), contact damage, gem dropped (index in GameConfig.Gems)
Monsters.roles = {
	chaser = { hp = 20, speed = 13, damage = 9, gem = 1 },
	runner = { hp = 12, speed = 19, damage = 7, gem = 1 },
	tank = { hp = 58, speed = 9, damage = 15, gem = 2 },
	flyer = { hp = 15, speed = 14.5, damage = 8, gem = 1 }, -- rises to you on platforms
	leaper = { hp = 20, speed = 12, damage = 10, gem = 1 }, -- jumps onto platforms
	shooter = { hp = 18, speed = 10, damage = 10, gem = 2 }, -- keeps away and spits slow shots
	exploder = { hp = 16, speed = 17, damage = 20, gem = 1 }, -- stops, swells, bursts
	charger = { hp = 26, speed = 11, damage = 13, gem = 2 }, -- winds up, then dashes in a line
	splitter = { hp = 26, speed = 10, damage = 12, gem = 2 }, -- bursts into two small ones
	slammer = { hp = 40, speed = 10, damage = 20, gem = 2 }, -- ground slam with a warning circle
	boss = { hp = 5200, speed = 9, damage = 24, gem = 4 },
} :: { [string]: RoleStats }

Monsters.eliteHp = 24 -- elites multiply their role's hp by this
Monsters.eliteDamage = 1.5

Monsters.list = {
	{ kind = 1, model = "Gloopling", title = "GLOOPLING", set = "gardens", tier = "regular", role = "chaser", gait = "hop" },
	{ kind = 2, model = "Sprout", title = "SPROUT", set = "gardens", tier = "regular", role = "runner", gait = "walk" },
	{ kind = 3, model = "Thornback", title = "THORNBACK", set = "gardens", tier = "regular", role = "charger", gait = "trot" },
	{ kind = 4, model = "Buzzer", title = "BUZZER", set = "gardens", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 5, model = "Spitpod", title = "SPITPOD", set = "gardens", tier = "regular", role = "shooter", gait = "walk" },
	{ kind = 6, model = "Snagroot", title = "SNAGROOT", set = "gardens", tier = "regular", role = "tank", gait = "walk" },
	{ kind = 7, model = "Shroomer", title = "SHROOMER", set = "gardens", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 8, model = "Snailrod", title = "SNAILROD", set = "gardens", tier = "regular", role = "runner", gait = "glide" },
	{ kind = 9, model = "MamaGloop", title = "MAMA GLOOP", set = "gardens", tier = "elite", role = "splitter", gait = "glide" },
	{ kind = 10, model = "HedgeHulk", title = "HEDGE HULK", set = "gardens", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 11, model = "Chompzilla", title = "CHOMPZILLA", set = "gardens", tier = "boss", role = "boss", gait = "walk" },
	{ kind = 12, model = "Bonelet", title = "BONELET", set = "sands", tier = "regular", role = "runner", gait = "walk" },
	{ kind = 13, model = "DuneDog", title = "DUNE DOG", set = "sands", tier = "regular", role = "charger", gait = "trot" },
	{ kind = 14, model = "Headstone", title = "HEADSTONE", set = "sands", tier = "regular", role = "tank", gait = "walk" },
	{ kind = 15, model = "Scarab", title = "SCARAB", set = "sands", tier = "regular", role = "chaser", gait = "scuttle" },
	{ kind = 16, model = "Wrapshot", title = "WRAPSHOT", set = "sands", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 17, model = "Sandworm", title = "SANDWORM", set = "sands", tier = "regular", role = "shooter", gait = "glide" },
	{ kind = 18, model = "Cactoid", title = "CACTOID", set = "sands", tier = "regular", role = "leaper", gait = "walk" },
	{ kind = 19, model = "Vulch", title = "VULCH", set = "sands", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 20, model = "GoldenGuardian", title = "GOLDEN GUARDIAN", set = "sands", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 21, model = "Urnaconda", title = "URNACONDA", set = "sands", tier = "elite", role = "shooter", gait = "hop" },
	{ kind = 22, model = "PharaohPinch", title = "PHARAOH PINCH", set = "sands", tier = "boss", role = "boss", gait = "scuttle" },
	{ kind = 23, model = "Chilly", title = "CHILLY", set = "docks", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 24, model = "Skidder", title = "SKIDDER", set = "docks", tier = "regular", role = "charger", gait = "glide" },
	{ kind = 25, model = "Snowbrute", title = "SNOWBRUTE", set = "docks", tier = "regular", role = "tank", gait = "walk" },
	{ kind = 26, model = "Frostfly", title = "FROSTFLY", set = "docks", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 27, model = "Icicler", title = "ICICLER", set = "docks", tier = "regular", role = "leaper", gait = "hop" },
	{ kind = 28, model = "Crabberg", title = "CRABBERG", set = "docks", tier = "regular", role = "chaser", gait = "scuttle" },
	{ kind = 29, model = "Sharkle", title = "SHARKLE", set = "docks", tier = "regular", role = "runner", gait = "walk" },
	{ kind = 30, model = "Barnaclunk", title = "BARNACLUNK", set = "docks", tier = "regular", role = "shooter", gait = "walk" },
	{ kind = 31, model = "FrostWrecker", title = "FROST WRECKER", set = "docks", tier = "elite", role = "charger", gait = "pace" },
	{ kind = 32, model = "Anchorfin", title = "ANCHORFIN", set = "docks", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 33, model = "CaptainBrrr", title = "CAPTAIN BRRR", set = "docks", tier = "boss", role = "boss", gait = "walk" },
	{ kind = 34, model = "Glitchling", title = "GLITCHLING", set = "neon", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 35, model = "Scootron", title = "SCOOTRON", set = "neon", tier = "regular", role = "runner", gait = "glide" },
	{ kind = 36, model = "Dumpstron", title = "DUMPSTRON", set = "neon", tier = "regular", role = "tank", gait = "walk" },
	{ kind = 37, model = "Dronee", title = "DRONEE", set = "neon", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 38, model = "Zapcan", title = "ZAPCAN", set = "neon", tier = "regular", role = "shooter", gait = "walk" },
	{ kind = 39, model = "Boombox", title = "BOOMBOX", set = "neon", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 40, model = "Stoplite", title = "STOPLITE", set = "neon", tier = "regular", role = "charger", gait = "walk" },
	{ kind = 41, model = "Cablecoil", title = "CABLECOIL", set = "neon", tier = "regular", role = "leaper", gait = "glide" },
	{ kind = 42, model = "ArcadeAce", title = "ARCADE ACE", set = "neon", tier = "elite", role = "shooter", gait = "walk" },
	{ kind = 43, model = "Forkliftor", title = "FORKLIFTOR", set = "neon", tier = "elite", role = "charger", gait = "wheels" },
	{ kind = 44, model = "Vendzilla", title = "VENDZILLA", set = "neon", tier = "boss", role = "boss", gait = "walk" },
	{ kind = 45, model = "CinderImp", title = "CINDER IMP", set = "molten", tier = "regular", role = "runner", gait = "walk" },
	{ kind = 46, model = "Scorchpup", title = "SCORCHPUP", set = "molten", tier = "regular", role = "charger", gait = "pace" },
	{ kind = 47, model = "ObsidianKnight", title = "OBSIDIAN KNIGHT", set = "molten", tier = "regular", role = "tank", gait = "walk" },
	{ kind = 48, model = "EmberBat", title = "EMBER BAT", set = "molten", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 49, model = "LavaLobber", title = "LAVA LOBBER", set = "molten", tier = "regular", role = "shooter", gait = "hop" },
	{ kind = 50, model = "Bombrat", title = "BOMBRAT", set = "molten", tier = "regular", role = "exploder", gait = "walk" },
	{ kind = 51, model = "Candlewick", title = "CANDLEWICK", set = "molten", tier = "regular", role = "chaser", gait = "hop" },
	{ kind = 52, model = "Ashling", title = "ASHLING", set = "molten", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 53, model = "MagmaGolem", title = "MAGMA GOLEM", set = "molten", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 54, model = "Anvilhead", title = "ANVILHEAD", set = "molten", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 55, model = "Magmaw", title = "MAGMAW", set = "molten", tier = "boss", role = "boss", gait = "glide" },
	{ kind = 56, model = "Spookle", title = "SPOOKLE", set = "hollow", tier = "regular", role = "runner", gait = "float" },
	{ kind = 57, model = "Pumpkrawl", title = "PUMPKRAWL", set = "hollow", tier = "regular", role = "chaser", gait = "scuttle" },
	{ kind = 58, model = "Batbrat", title = "BATBRAT", set = "hollow", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 59, model = "Stitches", title = "STITCHES", set = "hollow", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 60, model = "Eyegor", title = "EYEGOR", set = "hollow", tier = "regular", role = "leaper", gait = "walk" },
	{ kind = 61, model = "Crowbones", title = "CROWBONES", set = "hollow", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 62, model = "Cauldrab", title = "CAULDRAB", set = "hollow", tier = "regular", role = "shooter", gait = "scuttle" },
	{ kind = 63, model = "Hexhat", title = "HEXHAT", set = "hollow", tier = "regular", role = "exploder", gait = "walk" },
	{ kind = 64, model = "Boltbrute", title = "BOLTBRUTE", set = "hollow", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 65, model = "Grimgrave", title = "GRIMGRAVE", set = "hollow", tier = "elite", role = "charger", gait = "float" },
	{ kind = 66, model = "CountGourdula", title = "COUNT GOURDULA", set = "hollow", tier = "boss", role = "boss", gait = "walk" },
	{ kind = 67, model = "GummyGrub", title = "GUMMY GRUB", set = "candy", tier = "regular", role = "runner", gait = "hop" },
	{ kind = 68, model = "Donutty", title = "DONUTTY", set = "candy", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 69, model = "Jawbreaker", title = "JAWBREAKER", set = "candy", tier = "regular", role = "charger", gait = "walk" },
	{ kind = 70, model = "Lollipunk", title = "LOLLIPUNK", set = "candy", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 71, model = "Cupquake", title = "CUPQUAKE", set = "candy", tier = "regular", role = "shooter", gait = "walk" },
	{ kind = 72, model = "Cottonfang", title = "COTTONFANG", set = "candy", tier = "regular", role = "tank", gait = "trot" },
	{ kind = 73, model = "Licorash", title = "LICORASH", set = "candy", tier = "regular", role = "leaper", gait = "scuttle" },
	{ kind = 74, model = "ChocoChunk", title = "CHOCO CHUNK", set = "candy", tier = "regular", role = "tank", gait = "walk" },
	{ kind = 75, model = "Gingerbrute", title = "GINGERBRUTE", set = "candy", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 76, model = "Popsicrush", title = "POPSICRUSH", set = "candy", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 77, model = "KingCavity", title = "KING CAVITY", set = "candy", tier = "boss", role = "boss", gait = "walk" },
	{ kind = 78, model = "Pufferpop", title = "PUFFERPOP", set = "reef", tier = "regular", role = "exploder", gait = "float" },
	{ kind = 79, model = "Jellyzap", title = "JELLYZAP", set = "reef", tier = "regular", role = "flyer", gait = "float" },
	{ kind = 80, model = "Anglerfright", title = "ANGLERFRIGHT", set = "reef", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 81, model = "Clampjaw", title = "CLAMPJAW", set = "reef", tier = "regular", role = "leaper", gait = "hop" },
	{ kind = 82, model = "Eelectric", title = "EELECTRIC", set = "reef", tier = "regular", role = "runner", gait = "glide" },
	{ kind = 83, model = "Starstomp", title = "STARSTOMP", set = "reef", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 84, model = "Spurchin", title = "SPURCHIN", set = "reef", tier = "regular", role = "charger", gait = "walk" },
	{ kind = 85, model = "Kelpie", title = "KELPIE", set = "reef", tier = "regular", role = "shooter", gait = "float" },
	{ kind = 86, model = "Krabkrush", title = "KRABKRUSH", set = "reef", tier = "elite", role = "slammer", gait = "scuttle" },
	{ kind = 87, model = "Turtank", title = "TURTANK", set = "reef", tier = "elite", role = "shooter", gait = "walk" },
	{ kind = 88, model = "Krakhan", title = "KRAKHAN", set = "reef", tier = "boss", role = "boss", gait = "scuttle" },
	{ kind = 89, model = "Burgrrr", title = "BURGRRR", set = "diner", tier = "regular", role = "tank", gait = "walk" },
	{ kind = 90, model = "Fryclops", title = "FRYCLOPS", set = "diner", tier = "regular", role = "shooter", gait = "walk" },
	{ kind = 91, model = "Hotdoggo", title = "HOTDOGGO", set = "diner", tier = "regular", role = "runner", gait = "trot" },
	{ kind = 92, model = "Pizzaptor", title = "PIZZAPTOR", set = "diner", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 93, model = "Fizzler", title = "FIZZLER", set = "diner", tier = "regular", role = "exploder", gait = "walk" },
	{ kind = 94, model = "Nachomp", title = "NACHOMP", set = "diner", tier = "regular", role = "leaper", gait = "walk" },
	{ kind = 95, model = "Meatballer", title = "MEATBALLER", set = "diner", tier = "regular", role = "chaser", gait = "walk" },
	{ kind = 96, model = "Eggsplode", title = "EGGSPLODE", set = "diner", tier = "regular", role = "exploder", gait = "walk" },
	{ kind = 97, model = "Tacosaur", title = "TACOSAUR", set = "diner", tier = "elite", role = "charger", gait = "walk" },
	{ kind = 98, model = "Ramenace", title = "RAMENACE", set = "diner", tier = "elite", role = "shooter", gait = "walk" },
	{ kind = 99, model = "Grillgantua", title = "GRILLGANTUA", set = "diner", tier = "boss", role = "boss", gait = "wheels" },
	{ kind = 100, model = "Blorbit", title = "BLORBIT", set = "cosmos", tier = "regular", role = "chaser", gait = "glide" },
	{ kind = 101, model = "Saucerling", title = "SAUCERLING", set = "cosmos", tier = "regular", role = "flyer", gait = "fly" },
	{ kind = 102, model = "Astrobug", title = "ASTROBUG", set = "cosmos", tier = "regular", role = "runner", gait = "scuttle" },
	{ kind = 103, model = "Meteormite", title = "METEORMITE", set = "cosmos", tier = "regular", role = "exploder", gait = "walk" },
	{ kind = 104, model = "Voidling", title = "VOIDLING", set = "cosmos", tier = "regular", role = "charger", gait = "float" },
	{ kind = 105, model = "Squidoid", title = "SQUIDOID", set = "cosmos", tier = "regular", role = "shooter", gait = "walk" },
	{ kind = 106, model = "Moonmunch", title = "MOONMUNCH", set = "cosmos", tier = "regular", role = "leaper", gait = "walk" },
	{ kind = 107, model = "Crystalisk", title = "CRYSTALISK", set = "cosmos", tier = "regular", role = "tank", gait = "scuttle" },
	{ kind = 108, model = "Gravitron", title = "GRAVITRON", set = "cosmos", tier = "elite", role = "slammer", gait = "walk" },
	{ kind = 109, model = "Brainbeast", title = "BRAINBEAST", set = "cosmos", tier = "elite", role = "shooter", gait = "trot" },
	{ kind = 110, model = "Nebulord", title = "NEBULORD", set = "cosmos", tier = "boss", role = "boss", gait = "walk" },
} :: { Monster }

Monsters.byName = {} :: { [string]: Monster }
for _, m in Monsters.list do
	Monsters.byName[m.model] = m
end

-- A boss that splits itself: the small ones look like it and fight like anybody. Both sides know them by their size.
Monsters.COPY = 0.9
local copies: { [string]: Monster } = {}
function Monsters.copyOf(m: Monster): Monster
	local copy = copies[m.model]
	if not copy then
		copy = table.clone(m)
		copy.tier, copy.role = "regular", "chaser"
		copies[m.model] = copy
	end
	return copy
end

-- health, speed and damage of a monster in a level. `power` comes from Worlds.level().
-- how much harder monsters hit on a planet whose monsters have `power` times the health
function Monsters.hurt(power: number): number
	return 1 + (power - 1) * 0.18
end

function Monsters.stats(m: Monster, power: number): RoleStats
	local base = Monsters.roles[m.role]
	local hp, damage, gem = base.hp, base.damage, base.gem
	if m.tier == "elite" then
		hp *= Monsters.eliteHp
		damage *= Monsters.eliteDamage
		gem = 3
	end
	return { hp = hp * power, speed = base.speed, damage = damage * Monsters.hurt(power), gem = gem }
end

return Monsters
