R="""gardens|Gloop Gardens|7BE05A
Gloopling:chaser:hop Sprout:runner Thornback:charger:trot Buzzer:flyer:fly Spitpod:shooter Snagroot:tank Shroomer:chaser Snailrod:runner:glide
MamaGloop:splitter:glide HedgeHulk:slammer / Chompzilla
sands|Scorch Sands|F2B24B
Bonelet:runner DuneDog:charger:trot Headstone:tank Scarab:chaser:scuttle Wrapshot:chaser Sandworm:shooter:glide Cactoid:leaper Vulch:flyer:fly
GoldenGuardian:slammer Urnaconda:shooter:hop / PharaohPinch
docks|Frostbite Docks|8FE3FF
Chilly:chaser Skidder:charger:glide Snowbrute:tank Frostfly:flyer:fly Icicler:leaper:hop Crabberg:chaser:scuttle Sharkle:runner Barnaclunk:shooter
FrostWrecker:charger:pace Anchorfin:slammer / CaptainBrrr
neon|Neon Undercity|FF4FD8
Glitchling:chaser Scootron:runner:glide Dumpstron:tank Dronee:flyer:fly Zapcan:shooter Boombox:chaser Stoplite:charger Cablecoil:leaper:glide
ArcadeAce:shooter Forkliftor:charger:wheels / Vendzilla
molten|Molten Keep|FF7A2E
CinderImp:runner Scorchpup:charger:pace ObsidianKnight:tank EmberBat:flyer:fly LavaLobber:shooter:hop Bombrat:exploder Candlewick:chaser:hop Ashling:chaser
MagmaGolem:slammer Anvilhead:slammer / Magmaw
hollow|Haunted Hollow|A77BFF
Spookle:runner:float Pumpkrawl:chaser:scuttle Batbrat:flyer:fly Stitches:chaser Eyegor:leaper Crowbones:flyer:fly Cauldrab:shooter:scuttle Hexhat:exploder
Boltbrute:slammer Grimgrave:charger:float / CountGourdula
candy|Candy Chaos|FF9BC8
GummyGrub:runner:hop Donutty:chaser Jawbreaker:charger Lollipunk:chaser Cupquake:shooter Cottonfang:tank:trot Licorash:leaper:scuttle ChocoChunk:tank
Gingerbrute:slammer Popsicrush:slammer / KingCavity
reef|Tidal Trench|36D6C3
Pufferpop:exploder:float Jellyzap:flyer:float Anglerfright:chaser Clampjaw:leaper:hop Eelectric:runner:glide Starstomp:chaser Spurchin:charger Kelpie:shooter:float
Krabkrush:slammer:scuttle Turtank:shooter / Krakhan
diner|Junk Food Junction|FFC83D
Burgrrr:tank Fryclops:shooter Hotdoggo:runner:trot Pizzaptor:flyer:fly Fizzler:exploder Nachomp:leaper Meatballer:chaser Eggsplode:exploder
Tacosaur:charger Ramenace:shooter / Grillgantua
cosmos|Cosmic Crater|7CF23F
Blorbit:chaser:glide Saucerling:flyer:fly Astrobug:runner:scuttle Meteormite:exploder Voidling:charger:float Squidoid:shooter Moonmunch:leaper Crystalisk:tank:scuttle
Gravitron:slammer Brainbeast:shooter:trot / Nebulord"""
import re
L=R.split("\n"); out=[]; kinds=[]
print_=out.append
sets=[]
for i in range(0,len(L),3):
    s,title,col=L[i].split("|")
    reg=[x.split(":") for x in L[i+1].split()]
    el,boss=L[i+2].split(" / "); el=[x.split(":") for x in el.split()]
    sets.append((s,title,col,[r[0] for r in reg],[e[0] for e in el],boss))
    for r in reg: kinds.append((r[0],s,"regular",r[1],r[2] if len(r)>2 else "walk"))
    for r in el: kinds.append((r[0],s,"elite",r[1],r[2] if len(r)>2 else "walk"))
    g={"Magmaw":"glide","PharaohPinch":"scuttle","Krakhan":"scuttle","Grillgantua":"wheels"}.get(boss,"walk")
    kinds.append((boss,s,"boss","boss",g))
def nice(n): 
    n={"DuneDog":"Dune Dog","CinderImp":"Cinder Imp"}.get(n,re.sub(r"(?<!^)(?=[A-Z])"," ",n)); return n.upper()
assert len(kinds)==110
print_('''--!strict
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

Monsters.list = {''')
for i,(n,s,t,r,g) in enumerate(kinds,1):
    print_(f'\t{{ kind = {i}, model = "{n}", title = "{nice(n)}", set = "{s}", tier = "{t}", role = "{r}", gait = "{g}" }},')
print_('''} :: { Monster }

Monsters.byName = {} :: { [string]: Monster }
for _, m in Monsters.list do
	Monsters.byName[m.model] = m
end

-- health, speed and damage of a monster in a level. `power` comes from Worlds.level().
function Monsters.stats(m: Monster, power: number): RoleStats
	local base = Monsters.roles[m.role]
	local hp, damage, gem = base.hp, base.damage, base.gem
	if m.tier == "elite" then
		hp *= Monsters.eliteHp
		damage *= Monsters.eliteDamage
		gem = 3
	end
	return { hp = hp * power, speed = base.speed, damage = damage * (1 + (power - 1) * 0.35), gem = gem }
end

return Monsters''')
open("Monsters.luau","w",newline="\n").write("\n".join(out)+"\n")
o=['''--!strict
-- The 10 worlds and their 3 levels each. Every level brings its own mix of monsters.
-- Level 1: four regulars, ends with an elite. Level 2: six regulars, other elite. Level 3: all eight, both elites, the boss.

export type World = {
	id: string, title: string, prefix: string, color: Color3,
	regulars: { string }, elites: { string }, boss: string,
	sky: { ambient: Color3, outdoor: Color3, fog: Color3, clock: number },
}
export type Level = {
	index: number, world: number, stage: number, id: string, title: string,
	regulars: { string }, elites: { string }, final: string, finalIsBoss: boolean, power: number,
}

local Worlds = {}

local rgb = Color3.fromHex

Worlds.list = {''']
sky={"gardens":("8A9C86","B8C8A8","BFF0C8",13),"sands":("A08A70","D8B890","FFD9A0",15.5),"docks":("8494B0","B4C8E0","D4F0FF",11),"neon":("6A5AA0","8A78C8","3A2470",19),"molten":("94706A","C09080","5A2A28",17.5),"hollow":("7468A8","9C90D0","4A3C84",19),"candy":("B090A4","E4C4D4","FFD8EC",13),"reef":("6494A4","8CC4CC","1F7C92",12),"diner":("A49A8C","DCD0BC","FFE9C0",14),"cosmos":("7C74A8","A49CD4","1C1640",19)}
for s,t,c,reg,el,boss in sets:
    q=lambda l:"{ "+", ".join(f'"{x}"' for x in l)+" }"
    a,b,f,k=sky[s]
    o.append(f'''	{{
		id = "{s}", title = "{t.upper()}", prefix = "{s.capitalize()}", color = rgb("{c}"),
		regulars = {q(reg)},
		elites = {q(el)}, boss = "{boss}",
		sky = {{ ambient = rgb("{a}"), outdoor = rgb("{b}"), fog = rgb("{f}"), clock = {k} }},
	}},''')
o.append('''} :: { World }

Worlds.STAGES = 3
Worlds.COUNT = #Worlds.list * Worlds.STAGES

-- which regulars show up, in the order they join in
local MIX = { { 1, 2, 4, 3 }, { 5, 7, 2, 6, 4, 8 }, { 1, 8, 3, 5, 7, 6, 4, 2 } }

-- index runs from 1 (world 1 level 1) to Worlds.COUNT
function Worlds.level(index: number): Level
	index = math.clamp(math.floor(index), 1, Worlds.COUNT)
	local w = math.ceil(index / Worlds.STAGES)
	local stage = (index - 1) % Worlds.STAGES + 1
	local world = Worlds.list[w]
	local regulars = {}
	for _, i in MIX[stage] do
		table.insert(regulars, world.regulars[i])
	end
	local boss = stage == Worlds.STAGES
	return {
		index = index, world = w, stage = stage, id = `{w}-{stage}`, title = `{world.title} {stage}`,
		regulars = regulars,
		elites = if boss then world.elites else { world.elites[stage] },
		final = if boss then world.boss else world.elites[stage],
		finalIsBoss = boss,
		power = 1.13 ^ (index - 1),
	}
end

return Worlds''')
pass  # worlds: see gen_worlds.py
