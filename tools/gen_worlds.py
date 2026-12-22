"""Writes src/shared/Worlds.luau: 25 planets on 10 monster families. py -3 tools/gen_worlds.py"""
import os
F = {
 "gardens": (["Gloopling","Sprout","Thornback","Buzzer","Spitpod","Snagroot","Shroomer","Snailrod"],["MamaGloop","HedgeHulk"],"Chompzilla"),
 "sands": (["Bonelet","DuneDog","Headstone","Scarab","Wrapshot","Sandworm","Cactoid","Vulch"],["GoldenGuardian","Urnaconda"],"PharaohPinch"),
 "docks": (["Chilly","Skidder","Snowbrute","Frostfly","Icicler","Crabberg","Sharkle","Barnaclunk"],["FrostWrecker","Anchorfin"],"CaptainBrrr"),
 "neon": (["Glitchling","Scootron","Dumpstron","Dronee","Zapcan","Boombox","Stoplite","Cablecoil"],["ArcadeAce","Forkliftor"],"Vendzilla"),
 "molten": (["CinderImp","Scorchpup","ObsidianKnight","EmberBat","LavaLobber","Bombrat","Candlewick","Ashling"],["MagmaGolem","Anvilhead"],"Magmaw"),
 "hollow": (["Spookle","Pumpkrawl","Batbrat","Stitches","Eyegor","Crowbones","Cauldrab","Hexhat"],["Boltbrute","Grimgrave"],"CountGourdula"),
 "candy": (["GummyGrub","Donutty","Jawbreaker","Lollipunk","Cupquake","Cottonfang","Licorash","ChocoChunk"],["Gingerbrute","Popsicrush"],"KingCavity"),
 "reef": (["Pufferpop","Jellyzap","Anglerfright","Clampjaw","Eelectric","Starstomp","Spurchin","Kelpie"],["Krabkrush","Turtank"],"Krakhan"),
 "diner": (["Burgrrr","Fryclops","Hotdoggo","Pizzaptor","Fizzler","Nachomp","Meatballer","Eggsplode"],["Tacosaur","Ramenace"],"Grillgantua"),
 "cosmos": (["Blorbit","Saucerling","Astrobug","Meteormite","Voidling","Squidoid","Moonmunch","Crystalisk"],["Gravitron","Brainbeast"],"Nebulord"),
}
COLOR = {"gardens":"7BE05A","sands":"F2B24B","docks":"8FE3FF","neon":"FF4FD8","molten":"FF7A2E","hollow":"A77BFF","candy":"FF9BC8","reef":"36D6C3","diner":"FFC83D","cosmos":"7CF23F"}
# id (= kit prefix), title, family, colour, regulars in the order they join, mid elites, final, light (ambient, outdoor), space tint, ground under the tiles
P = [
 ("Gardens","GLOOP GARDENS","gardens","7BE05A","Gloopling Sprout Buzzer Thornback Snagroot",[ "MamaGloop"],"Chompzilla","8A9C86","B8C8A8","blue","2E7A38"),
 ("Sands","SCORCH SANDS","sands","F2B24B","Bonelet DuneDog Scarab Cactoid Wrapshot",["Urnaconda"],"PharaohPinch","A08A70","D8B890","blue","B57A3C"),
 ("Shroom","MUSHROOM MOON","gardens","E86BFF","Shroomer Snailrod Gloopling Spitpod Sprout",["HedgeHulk"],"MamaGloop","948AA8","C0B4D8","violet","5A3A8C"),
 ("Docks","FROSTBITE DOCKS","docks","8FE3FF","Chilly Skidder Frostfly Snowbrute Barnaclunk",["Anchorfin"],"CaptainBrrr","8494B0","B4C8E0","blue","6FA8CC"),
 ("Candy","CANDY CHAOS","candy","FF9BC8","GummyGrub Lollipunk Donutty Cottonfang Jawbreaker",["Gingerbrute"],"KingCavity","B090A4","E4C4D4","violet","E07AAE"),
 ("Neon","NEON UNDERCITY","neon","FF4FD8","Glitchling Scootron Dronee Zapcan Dumpstron",["Forkliftor"],"Vendzilla","7A6CB0","9A88D0","violet","2A2450"),
 ("Honey","HONEYCOMB HILLS","gardens","FFB52E","Buzzer Thornback Spitpod Snagroot Snailrod Shroomer",["MamaGloop"],"HedgeHulk","A8946C","E0C894","teal","C07818"),
 ("Hollow","HAUNTED HOLLOW","hollow","A77BFF","Spookle Pumpkrawl Batbrat Stitches Crowbones",["Grimgrave"],"CountGourdula","7A6EB0","A296D6","violet","3C2E66"),
 ("Lagoon","LAZY LAGOON","reef","36E0C8","Starstomp Clampjaw Pufferpop Spurchin Sharkle",["Krabkrush"],"Turtank","8CA89C","C0DCCC","teal","E2C07A"),
 ("Diner","JUNK FOOD JUNCTION","diner","FFC83D","Burgrrr Fryclops Hotdoggo Fizzler Pizzaptor",["Tacosaur"],"Grillgantua","A49A8C","DCD0BC","blue","B8503C"),
 ("Bone","BONE CANYON","sands","E8D8B0","Headstone Sandworm Vulch Bonelet Wrapshot DuneDog",["GoldenGuardian"],"Urnaconda","A49080","D8C4AC","teal","8C5A44"),
 ("Glacier","CRYSTAL GLACIER","docks","6FD0FF","Icicler Crabberg Frostfly Chilly Crystalisk",["FrostWrecker"],"FrostWrecker","8CA0C0","BCD4EC","blue","4C8CC8"),
 ("Molten","MOLTEN KEEP","molten","FF7A2E","CinderImp Scorchpup EmberBat ObsidianKnight Bombrat",["Anvilhead"],"Magmaw","9C7870","C89888","violet","4A2A30"),
 ("Cocoa","COCOA CANYON","candy","B8703C","ChocoChunk Cupquake Licorash GummyGrub Donutty",["Popsicrush"],"Gingerbrute","A89080","DCC0A8","teal","6A3A22"),
 ("Arcade","ARCADE ASTEROID","neon","4FE0FF","Boombox Stoplite Cablecoil Glitchling Dronee",["ArcadeAce"],"ArcadeAce","7880B8","A0A8DC","violet","2C2C68"),
 ("Reef","TIDAL TRENCH","reef","2FB8E0","Jellyzap Eelectric Anglerfright Kelpie Pufferpop",["Turtank"],"Krakhan","6C9CB0","98CCD8","teal","1C6484"),
 ("Picnic","PICNIC PLANET","diner","FF6B5A","Nachomp Meatballer Eggsplode Hotdoggo Burgrrr Buzzer",["Tacosaur"],"Ramenace","A0A08C","D4D8BC","blue","4E9A48"),
 ("Swamp","WITCHWOOD SWAMP","hollow","9BE04A","Cauldrab Hexhat Eyegor Crowbones Spookle Snagroot",["Grimgrave"],"Boltbrute","74906C","A0C094","teal","34503A"),
 ("Wreck","SHIPWRECK SHOALS","docks","E8904A","Sharkle Barnaclunk Crabberg Skidder Clampjaw Bonelet",["FrostWrecker"],"Anchorfin","8C98A0","C0CCD0","blue","B89A68"),
 ("Sundae","SUNDAE SUMMIT","candy","FFC8E0","Cottonfang Cupquake Jawbreaker Lollipunk Chilly",["Gingerbrute"],"Popsicrush","A89CB4","E0D0E4","violet","C88CB8"),
 ("Forge","OBSIDIAN FORGE","molten","FF4A3C","LavaLobber Candlewick Ashling ObsidianKnight Bombrat Scootron",["MagmaGolem"],"Anvilhead","9C747C","C8949C","violet","38283C"),
 ("Sunken","SUNKEN CITY","reef","3CA0FF","Kelpie Spurchin Eelectric Anglerfright Headstone Clampjaw",["Krabkrush"],"Krabkrush","6890B8","94BCDC","teal","285C94"),
 ("Jungle","ALIEN JUNGLE","cosmos","3CE08C","Blorbit Squidoid Moonmunch Astrobug Spitpod",["Brainbeast"],"Brainbeast","74A088","A4D0B4","violet","1E6A58"),
 ("Station","VOID STATION","cosmos","B0B8FF","Saucerling Voidling Astrobug Dronee Meteormite Zapcan",["Gravitron"],"Gravitron","8088B0","ACB4D8","blue","40486C"),
 ("Cosmos","COSMIC CRATER","cosmos","7CF23F","Meteormite Crystalisk Voidling Moonmunch Saucerling Squidoid",["Gravitron","Brainbeast"],"Nebulord","8078AC","A8A0D8","violet","4C3C80"),
]
bosses = {f[2] for f in F.values()}
allr = {r for f in F.values() for r in f[0]}; used = {r for p in P for r in p[4].split()}
assert used == allr, (allr - used, used - allr)
alle = {e for f in F.values() for e in f[1]}; usede = {e for p in P for e in p[5]+[p[6]]}
assert (alle | bosses) == usede, (alle | bosses) ^ usede
q = lambda l: "{ " + ", ".join(f'"{x}"' for x in l) + " }"
o = ['''--!strict
-- The galaxy: 25 planets, one run each. Beat one and you fly to the next.
-- 10 monster families live on them (Worlds.families, the Index is sorted by them).
-- Generated by tools/gen_worlds.py: change it there.

export type Family = { id: string, title: string, color: Color3, regulars: { string }, elites: { string }, boss: string }
export type World = {
	id: string, -- also the start of every model name of its kit (GardensTile...) and of its little planet (GlobeGardens)
	kit: string, -- the kit it is built from: its own, or its family's while its own is not uploaded yet
	title: string,
	family: string,
	color: Color3,
	regulars: { string }, -- in the order they join a run
	elites: { string },
	final: string,
	sky: { ambient: Color3, outdoor: Color3, space: string, ground: Color3 },
}
export type Level = {
	index: number,
	world: number, -- the same as index
	id: string,
	title: string,
	color: Color3,
	regulars: { string },
	elites: { string },
	final: string,
	finalIsBoss: boolean,
	power: number,
}

local Rigs = require(script.Parent.Rigs)

local Worlds = {}

local rgb = Color3.fromHex

Worlds.families = {''']
T = {"gardens":"GARDENS","sands":"SANDS","docks":"FROST","neon":"NEON","molten":"MOLTEN","hollow":"SPOOKY","candy":"CANDY","reef":"OCEAN","diner":"JUNK FOOD","cosmos":"COSMIC"}
for k,(r,e,b) in F.items():
    o.append(f'	{{ id = "{k}", title = "{T[k]}", color = rgb("{COLOR[k]}"), regulars = {q(r)}, elites = {q(e)}, boss = "{b}" }},')
o.append('} :: { Family }\n\nWorlds.list = {')
for i,t,f,c,r,e,b,a,d,s,g in P:
    o.append(f'	{{ id = "{i}", kit = "{i}", title = "{t}", family = "{f}", color = rgb("{c}"), regulars = {q(r.split())}, elites = {q(e)}, final = "{b}", sky = {{ ambient = rgb("{a}"), outdoor = rgb("{d}"), space = "{s}", ground = rgb("{g}") }} }},')
o.append('''} :: { World }

-- a planet whose own kit is not there yet borrows the look of its family
for _, world in Worlds.list do
	if not Rigs.models[`{world.id}Tile`] then
		world.kit = string.upper(string.sub(world.family, 1, 1)) .. string.sub(world.family, 2)
	end
end

Worlds.COUNT = #Worlds.list

local isBoss: { [string]: boolean } = {}
for _, family in Worlds.families do
	isBoss[family.boss] = true
end

-- index runs from 1 to Worlds.COUNT
function Worlds.level(index: number): Level
	index = math.clamp(math.floor(index), 1, Worlds.COUNT)
	local world = Worlds.list[index]
	return {
		index = index,
		world = index,
		id = tostring(index),
		title = world.title,
		color = world.color,
		regulars = world.regulars,
		elites = world.elites,
		final = world.final,
		finalIsBoss = isBoss[world.final] == true,
		power = 1.16 ^ (index - 1),
	}
end

return Worlds''')
open(os.path.join(os.path.dirname(__file__),"..","src/shared/Worlds.luau"),"w",encoding="utf-8",newline="\n").write("\n".join(o)+"\n")
print(len(P))
