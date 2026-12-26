--!strict
-- What coins buy besides guns, heroes and gadgets: STYLES (trails and kill effects, only for looks, heroes stall)
-- and BOOSTS (used up in a run, perks stall). Prices, limits and the numbers of the effects.

export type Pop = { kind: string, size: number, count: number } -- kind = a particle of client/Vfx
export type Style = {
	id: string,
	kind: "trail" | "burst",
	title: string,
	blurb: string,
	coins: number,
	prize: number?, -- never for sale: the daily reward of this day, see Economy.dailyReward
	icon: string,
	color: Color3,
	colors: { Color3 }, -- a trail wears all of them from the hero to its end, a burst takes the next one for every kill
	texture: string, -- name in GameConfig.Assets, the bits that fly
	width: number?, -- trail: studs
	life: number?, -- trail: seconds the ribbon stays
	bits: number?, -- trail: particles a second while running
	bitSize: number?,
	fall: number?, -- trail: studs per second squared, below 0 they rise
	pops: { Pop }?, -- burst
	confetti: number?, -- burst: paper pieces
	wave: { kind: string, to: number, time: number }?, -- burst: a picture that grows on the floor
}
export type Boost = {
	id: string,
	title: string,
	blurb: string,
	when: string, -- when it is used up
	icon: string,
	color: Color3,
	coins: number, -- on the first planet, it grows with the player's planets (Economy.scaledCoins)
	gives: number, -- how many one purchase adds
	max: number, -- how many fit in the pocket
}

local hex = Color3.fromHex
local RAINBOW = { hex("FF5078"), hex("FFC828"), hex("50DC78"), hex("50B4FF"), hex("BE6EFF") }

local Extras = {}

Extras.trails = {
	{
		id = "TrailGoo",
		kind = "trail",
		title = "GOO DRIP",
		blurb = "YOU LEAVE A SLIMY MESS",
		coins = 2000,
		icon = "flask",
		color = hex("7CF23F"),
		colors = { hex("B6FF6A"), hex("3FC43A") },
		texture = "Glow",
		width = 1.5,
		life = 0.45,
		bits = 9,
		bitSize = 0.8,
		fall = 28,
	},
	{
		id = "TrailStars",
		kind = "trail",
		title = "STARDUST",
		blurb = "STARS FALL OFF YOUR HEELS",
		coins = 4000,
		icon = "star",
		color = hex("FFD23F"),
		colors = { hex("FFF3B0"), hex("FFC21F") },
		texture = "Star",
		width = 1.3,
		life = 0.45,
		bits = 9,
		bitSize = 1,
		fall = 6,
	},
	{
		id = "TrailHearts",
		kind = "trail",
		title = "HEART STREAM",
		blurb = "RUN WITH ALL YOUR HEART",
		coins = 6000,
		icon = "heart",
		color = hex("FF6FB0"),
		colors = { hex("FFC2DE"), hex("FF5CA8") },
		texture = "Heart",
		width = 1.4,
		life = 0.5,
		bits = 8,
		bitSize = 1.1,
		fall = -9,
	},
	{
		id = "TrailBlaze",
		kind = "trail",
		title = "BLAZE",
		blurb = "TOO FAST FOR YOUR SHOES",
		coins = 8000,
		icon = "flame",
		color = hex("FF8A1F"),
		colors = { hex("FFF0A0"), hex("FFB02E"), hex("FF6A1F") },
		texture = "Glow",
		width = 2,
		life = 0.5,
		bits = 13,
		bitSize = 1.2,
		fall = -20,
	},
	{
		id = "TrailRainbow",
		kind = "trail",
		title = "RAINBOW RUSH",
		blurb = "EVERY COLOR AT ONCE",
		coins = 12000,
		icon = "rebirth",
		color = hex("50B4FF"),
		colors = RAINBOW,
		texture = "Sparkle",
		width = 2.4,
		life = 0.75,
		bits = 9,
		bitSize = 1,
		fall = 0,
	},
	{
		id = "TrailGalaxy",
		kind = "trail",
		title = "GALAXY",
		blurb = "A PIECE OF SPACE FOLLOWS YOU",
		coins = 18000,
		icon = "crown",
		color = hex("A65CFF"),
		colors = { hex("FFFFFF"), hex("6FE8FF"), hex("A65CFF"), hex("4A2BD6") },
		texture = "Star",
		width = 2.8,
		life = 0.9,
		bits = 14,
		bitSize = 1.1,
		fall = 0,
	},
	{
		id = "TrailComet",
		kind = "trail",
		title = "MAGIC COMET",
		blurb = "ONLY FROM DAY 7. NOT FOR SALE",
		coins = 0,
		prize = 7,
		icon = "star",
		color = hex("3DF5B0"),
		colors = { hex("FFFFFF"), hex("3DF5B0"), hex("2EC7FF"), hex("7A6BFF"), hex("FF7AE0") },
		texture = "Star",
		width = 3.4,
		life = 1.1,
		bits = 15,
		bitSize = 1.3,
		fall = 5,
	},
} :: { Style }

Extras.bursts = {
	{
		id = "BurstParty",
		kind = "burst",
		title = "PARTY POPPER",
		blurb = "EVERY KILL IS A BIRTHDAY",
		coins = 2500,
		icon = "gift",
		color = hex("FF9F2E"),
		colors = RAINBOW,
		texture = "Glow",
		confetti = 7,
	},
	{
		id = "BurstRainbow",
		kind = "burst",
		title = "RAINBOW GOO",
		blurb = "THEY WERE PAINT ALL ALONG",
		coins = 5000,
		icon = "flask",
		color = hex("50DC78"),
		colors = RAINBOW,
		texture = "Glow",
		pops = { { kind = "Goo", size = 8.5, count = 1 }, { kind = "Drops", size = 4, count = 7 } },
	},
	{
		id = "BurstHearts",
		kind = "burst",
		title = "LOVE BOMB",
		blurb = "BEATEN WITH KINDNESS",
		coins = 7500,
		icon = "heart",
		color = hex("FF6FB0"),
		colors = { hex("FF5CA8"), hex("FF9FCB") },
		texture = "Heart",
		pops = { { kind = "Hearts", size = 4.5, count = 5 } },
		wave = { kind = "Ring", to = 5, time = 0.35 },
	},
	{
		id = "BurstStars",
		kind = "burst",
		title = "STAR SMASH",
		blurb = "THEY SEE STARS, SO DO YOU",
		coins = 11000,
		icon = "star",
		color = hex("FFD23F"),
		colors = { hex("FFD23F"), hex("FFF3B0") },
		texture = "Star",
		pops = { { kind = "Stars", size = 5, count = 6 }, { kind = "Flare", size = 8, count = 1 } },
	},
	{
		id = "BurstNova",
		kind = "burst",
		title = "SUPERNOVA",
		blurb = "A TINY SUN GOES BANG",
		coins = 18000,
		icon = "crown",
		color = hex("A65CFF"),
		colors = { hex("6FE8FF"), hex("C78CFF"), hex("FF8CE0") },
		texture = "Sparkle",
		pops = { { kind = "Rays", size = 10, count = 1 }, { kind = "Spark", size = 5, count = 8 } },
		wave = { kind = "Wave", to = 8, time = 0.32 },
	},
	{
		id = "BurstGold",
		kind = "burst",
		title = "GOLD RUSH",
		blurb = "ONLY FROM DAY 8. NOT FOR SALE",
		coins = 0,
		prize = 8,
		icon = "coin",
		color = hex("FFB81F"),
		colors = { hex("FFD23F"), hex("FFB000"), hex("FFF3B0") },
		texture = "Sparkle",
		pops = { { kind = "Rays", size = 8, count = 1 }, { kind = "Spark", size = 6, count = 7 }, { kind = "Stars", size = 3.5, count = 3 } },
		wave = { kind = "Ring", to = 6, time = 0.3 },
	},
	{
		id = "BurstFireworks",
		kind = "burst",
		title = "FIREWORKS",
		blurb = "ONLY FROM DAY 14. NOT FOR SALE",
		coins = 0,
		prize = 14,
		icon = "flame",
		color = hex("FF5DA2"),
		colors = { hex("FFD23F"), hex("FF5DA2"), hex("3DE8FF"), hex("8CFF5A") },
		texture = "Star",
		pops = { { kind = "Flare", size = 9, count = 1 }, { kind = "Stars", size = 4, count = 5 }, { kind = "Spark", size = 5, count = 5 } },
		wave = { kind = "Ring", to = 7, time = 0.35 },
	},
} :: { Style }

Extras.styles = {} :: { Style } -- both, in the order of the shop
Extras.styleById = {} :: { [string]: Style }
Extras.prizes = {} :: { [number]: Style } -- by the day that gives it
for _, shelf in { Extras.trails, Extras.bursts } do
	for _, style in shelf do
		table.insert(Extras.styles, style)
		Extras.styleById[style.id] = style
		if style.prize then
			Extras.prizes[style.prize] = style
		end
	end
end

Extras.TRAIL_FROM = 9 -- studs per second, slower than that leaves nothing behind
Extras.TRAIL_DASH = 45 -- faster than that counts as a dash
Extras.TRAIL_DASH_BITS = 3 -- times as many bits then
Extras.TRAIL_JUMP = 14 -- studs in one frame: was moved somewhere else, no line across the map
Extras.BURSTS_PER_TENTH = { 1, 2, 3 } -- by effect quality: more kills than that in a tenth of a second stay plain
Extras.BURST_BIG = 2.2 -- times the size for elites and bosses

Extras.boosts = {
	{
		id = "Revive",
		title = "EXTRA REVIVE",
		blurb = "GET UP AGAIN AFTER YOUR FREE REVIVE IS GONE",
		when = "USED WHEN YOU PRESS GET UP",
		icon = "heart",
		color = hex("FF6FB0"),
		coins = 800,
		gives = 1,
		max = 5,
	},
	{
		id = "Reroll",
		title = "REROLL PACK",
		blurb = "3 MORE CARD REROLLS AFTER THE FREE ONE",
		when = "USED WHEN YOU PRESS REROLL",
		icon = "clover",
		color = hex("2FD3C0"),
		coins = 600,
		gives = 3,
		max = 15,
	},
	{
		id = "Coins",
		title = "COIN DOUBLER",
		blurb = "YOUR RUN COINS ONE MORE TIME",
		when = "USED BY YOUR NEXT FULL RUN",
		icon = "coin",
		color = hex("FFD23F"),
		coins = 500,
		gives = 1,
		max = 5,
	},
} :: { Boost }
Extras.boostById = {} :: { [string]: Boost }
for _, boost in Extras.boosts do
	Extras.boostById[boost.id] = boost
end
Extras.COIN_TIMES = 2

return Extras
