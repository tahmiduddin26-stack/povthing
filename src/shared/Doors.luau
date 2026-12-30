--!strict
-- After every sector two gates open, and the crew picks where to go on. Each one shows a prize and what waits behind it: one time
-- something BIG, one time MANY. The prize is won by clearing that sector. Before the final monster it is given on the way in.
-- server/RunService makes the offer and pays, client/Game/Gates and the HUD show it.

local Monsters = require(script.Parent.Monsters)
local Sectors = require(script.Parent.Sectors)
local Worlds = require(script.Parent.Worlds)

export type Prize = { word: string, icon: string }
export type Door = { twist: string?, prize: string } -- no twist: the final monster
export type Placed = { x: number, z: number, twist: string?, prize: string }

local Doors = {}

Doors.Apart = 11 -- studs from the middle between the two to each of them
Doors.Coins = 12 -- about two chests (Sectors.Chest)
Doors.HurtBelow = 0.75 -- FULL HEALTH is only offered when somebody has less than this part of it

Doors.prizes = {
	Coins = { word = `+{Doors.Coins} COINS`, icon = "coin" },
	Power = { word = "BIG POWER-UP", icon = "star" }, -- one more card break, with a legendary card if they can still get one
	Heal = { word = "FULL HEALTH", icon = "heart" },
	Revive = { word = "+1 REVIVE", icon = "rebirth" },
} :: { [string]: Prize }

local function fitting(planet: number, regulars: { string }, kind: string, last: string?): { string }
	local list = {}
	for _, twist in Sectors.twists do
		if twist.door == kind and planet >= (twist.doorFrom or twist.from) and Sectors.fits(twist, regulars) then
			table.insert(list, twist.id)
		end
	end
	local again = table.find(list, last or "")
	if again and #list > 1 then -- not the same twice in a row
		table.remove(list, again)
	end
	return list
end

-- `last`: the twist they just had, `hurt`: somebody could use a doctor
function Doors.offer(level: Worlds.Level, sector: number, last: string?, hurt: boolean, rng: Random): { Door }
	local prizes = { "Coins", "Power", "Revive" }
	if hurt then
		table.insert(prizes, "Heal")
	end
	local first = table.remove(prizes, rng:NextInteger(1, #prizes)) :: string
	local second = table.remove(prizes, rng:NextInteger(1, #prizes)) :: string
	if sector >= Sectors.COUNT then
		return { { prize = first }, { prize = second } }
	end
	local big = fitting(level.index, level.regulars, "big", last)
	local many = fitting(level.index, level.regulars, "many", last)
	local doors: { Door } = {
		{ twist = big[rng:NextInteger(1, #big)], prize = first },
		{ twist = many[rng:NextInteger(1, #many)], prize = second },
	}
	if rng:NextInteger(1, 2) == 1 then -- left and right mean nothing
		doors[1], doors[2] = doors[2], doors[1]
	end
	return doors
end

-- what waits there, in a word or two
function Doors.danger(level: Worlds.Level, twist: string?): string
	local known = twist and Sectors.byId[twist]
	return if known then known.word or known.title else Monsters.byName[level.final].title
end

return Doors
