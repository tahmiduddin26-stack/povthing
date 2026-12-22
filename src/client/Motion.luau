--!strict
--!native
--!optimize 2
-- How every monster moves: turns (model, clock, speed, attack, hurt) into one CFrame per rigid piece.
-- Runs for up to 170 monsters a frame, so everything about a model is worked out once, at first use, and kept in a Rig.
-- pose() keeps no memory between calls and makes no tables: the only garbage is the CFrames themselves.
--
-- A model's look = GAITS (how it travels) + TIERS (how heavy) + ATTACKS (by role) + SPECIAL (its own row, always wins).
-- Angles are degrees, distances are fractions of the model's height. Signs as in assets/blender/MOTION.md:
-- positive X swings a limb forward, leans a body back and lifts a snout, negative X opens a jaw.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage:WaitForChild("Shared")
local Monsters = require(Shared:WaitForChild("Monsters"))
local Rigs = require(Shared:WaitForChild("Rigs"))

type Style = { [string]: number }
type Part = {
	name: string,
	parent: number, -- index in the piece order, 0 for the Body
	offset: Vector3, -- own joint, seen from the parent's joint
	seat: Vector3, -- own joint, seen from the parent's centre
	arm: Vector3, -- centre of the piece, seen from its joint
	half: Vector3, -- half size, narrowed for the floor test because feet are rounded
	kind: number,
	side: number, -- -1 left, 1 right
	lag: number, -- where in the cycle this piece is
	attack: number, -- how much this piece joins an attack
	low: number, -- smallest and largest swing about X
	high: number,
	guard: boolean, -- hangs so low that it has to be kept above the floor
}
type Rig = {
	names: { string },
	parts: { Part },
	feet: { number }, -- pieces that may touch the floor
	rest: number, -- height of the lowest foot when standing still
	joint: Vector3, -- joint of the Body
	gait: number,
	locked: boolean, -- the Body never tilts or bobs
	sink: number, -- how far the Body can settle onto its legs
	height: number,
	speed: number, -- cycles in radians per second
	breath: number,
	style: any, -- the Style, in radians and studs (see UNITS)
	spin: Vector3,
}

local Motion = {}

-- ways to travel
local STEP, HOP, GLIDE, FLOAT, FLY, ROLL = 1, 2, 3, 4, 5, 6
local TRAVEL = { walk = STEP, trot = STEP, pace = STEP, scuttle = STEP, hop = HOP, glide = GLIDE, float = FLOAT, fly = FLY, wheels = ROLL }

-- ways a piece can move. Plain locals, because the compiler turns those into constants. Legs come first.
local BODY = 0
local SWING = 1 -- leg about X
local TURN = 2 -- several legs in one piece: about the up axis with a small lift
local WHEEL = 3
local KICK = 4 -- both legs trail behind in a hop
local DANGLE = 5 -- legs of something that floats
local ARM = 6
local WING = 7
local CAPE = 8
local TENTACLE = 9
local HEAD = 10
local JAW = 11
local TAIL = 12
local SPIN = 13
local STILL = 14
local SIDE_JAW = 15 -- opens about the up axis
local FIN = 16 -- flutters
local TONGUE = 17
local SWING_BALL = 18 -- hangs and lags behind
local BOBBLE = 19 -- sits loosely on top
local LAST_LEG = DANGLE
local KIND = {
	body = BODY,
	swing = SWING,
	turn = TURN,
	wheel = WHEEL,
	kick = KICK,
	dangle = DANGLE,
	arm = ARM,
	wing = WING,
	cape = CAPE,
	tentacle = TENTACLE,
	head = HEAD,
	jaw = JAW,
	tail = TAIL,
	spin = SPIN,
	still = STILL,
	sideJaw = SIDE_JAW,
	fin = FIN,
	tongue = TONGUE,
	swingBall = SWING_BALL,
	bobble = BOBBLE,
}

local DEFAULT_KIND = {
	Body = "body",
	LegL = "swing",
	LegR = "swing",
	LegBL = "swing",
	LegBR = "swing",
	ArmL = "arm",
	ArmR = "arm",
	WingL = "wing",
	WingR = "wing",
	Head = "head",
	Jaw = "jaw",
	Tail = "tail",
	Extra = "still",
}

-- every number a style can have, with its unit: angles become radians, sizes are multiplied by the model's height
local UNITS = {
	hz = "raw", -- cycles (two steps) per second
	legs = "angle", -- how far legs reach forward
	back = "raw", -- how far they swing back, as a part of that
	lift = "size", -- how high the moving foot is picked up
	roll = "angle", -- waddle
	sway = "size",
	lean = "angle", -- forward when moving
	nod = "angle",
	twist = "angle",
	bob = "size",
	hop = "size",
	hover = "size",
	crab = "angle", -- travels turned sideways by this much
	arms = "angle",
	armRest = "angle",
	armLow = "angle",
	armHigh = "angle",
	flare = "angle",
	wingHz = "raw",
	wingUp = "angle",
	wingDown = "angle",
	head = "angle", -- looks left and right
	headNod = "angle",
	headUp = "angle", -- wind up of an attack, then the strike
	headDown = "angle",
	jaw = "angle", -- chatter while moving
	jawOpen = "angle",
	jawClose = "angle",
	tail = "angle",
	tailNod = "angle",
	tailUp = "angle",
	tailDown = "angle",
	spinHz = "raw",
	rear = "angle", -- the attack: Body leans back, then dives
	dive = "angle",
	pull = "size",
	push = "size",
	crouch = "size",
	jump = "size",
	shake = "angle",
	armUp = "angle",
	armHit = "angle",
	punch = "raw", -- 1 = arms strike one after the other
	hurt = "angle",
}

-- stylua: ignore
local BASE: Style = {
	hz = 2, legs = 22, back = 0.65, lift = 0.05, roll = 8, sway = 0.035, lean = 6, nod = 2.5, twist = 6, bob = 0.055,
	arms = 22, armLow = -20, armHigh = 60, flare = 7, wingHz = 3.4, wingUp = 35, wingDown = 35, head = 9, headNod = 4, headUp = 12,
	headDown = 14, jaw = 8, jawOpen = 25, tail = 18, tailNod = 5, tailUp = -11, tailDown = -4, spinHz = 0.35, rear = 12, dive = 14,
	pull = 0.08, push = 0.22, crouch = 0.05, armUp = 35, armHit = 8, hurt = 17,
}

local GAITS: { [string]: Style } = {
	walk = {},
	trot = { hz = 2.3, legs = 22, roll = 4, sway = 0.015, nod = 6, twist = 4, bob = 0.06 },
	pace = { hz = 1.9, legs = 22, roll = 10, sway = 0.05, nod = 3, twist = 3 },
	scuttle = { hz = 3, legs = 14, lift = 0.03, roll = 4, sway = 0.03, nod = 2, twist = 7, bob = 0.03, lean = 3 },
	hop = { hz = 1.9, roll = 7, lean = 4, nod = 13, hop = 0.32, legs = 35, twist = 0, bob = 0.05 },
	glide = { hz = 1.3, roll = 6, sway = 0.07, nod = 3, twist = 13, lean = 5, bob = 0 },
	float = { hz = 0.8, roll = 8, sway = 0.07, nod = 5, twist = 9, lean = 13, hover = 0.14, bob = 0.05, legs = 16 },
	fly = { hz = 0.55, roll = 13, sway = 0.1, nod = 4, twist = 9, lean = 12, bob = 0.07 },
	wheels = { hz = 1.5, roll = 1.6, sway = 0, nod = 1.6, twist = 3, lean = 3, bob = 0.012, legs = 12 },
}

-- heavier = slower, less waddle, more follow-through
local TIERS: { [string]: Style } = {
	regular = {},
	elite = { hzScale = 0.62, swingScale = 0.8, hurtScale = 0.45 },
	boss = { hzScale = 0.42, swingScale = 0.6, hurtScale = 0.2 },
}

local ROLE_HZ: Style = { runner = 1.3, exploder = 1.2, tank = 0.78, slammer = 0.95 }

-- body language of an attack, by role. Arms, jaws, heads and tails join in when the model has them.
local ATTACKS: { [string]: Style } = {
	chaser = {},
	runner = { push = 0.28, crouch = 0.07 },
	splitter = { rear = 8, dive = 10 },
	tank = { rear = 14, dive = 16, armUp = 60, armHit = 5, push = 0.15 },
	slammer = { rear = 15, dive = 18, armUp = 100, armHit = 10, push = 0.12, jump = 0.07, crouch = 0.03 },
	charger = { rear = 9, dive = 17, pull = 0.16, push = 0.34, crouch = 0.09, headUp = 6, headDown = 16 },
	leaper = { rear = 8, dive = 12, crouch = 0.12, pull = 0.05, push = 0.12, jump = 0.16 },
	shooter = { rear = -9, dive = -17, pull = 0.05, push = -0.12, crouch = 0.05, headUp = 14, headDown = 5, armUp = 25, armHit = 30 },
	exploder = { rear = 6, dive = 0, pull = 0, push = 0, shake = 9, crouch = 0.03, armUp = 25, armHit = 30 },
	flyer = { rear = 22, dive = 28, pull = 0.12, push = 0.3 },
	boss = { rear = 7, dive = 9, pull = 0.03, push = 0.08, armUp = 60, armHit = 8, headUp = 10, headDown = 9, tailUp = -9, tailDown = -4 },
}

type Special = { set: Style?, kinds: { [string]: string }?, only: string?, locked: boolean?, axis: Vector3? }
local CRAB = { LegL = "turn", LegR = "turn", LegBL = "turn", LegBR = "turn" }
local FINS = { ArmL = "fin", ArmR = "fin", LegL = "dangle", LegR = "dangle" }

-- `only` = the arm that strikes. Limits come from MOTION.md.
local SPECIAL: { [string]: Special } = {
	-- gardens
	Gloopling = { set = { hop = 0.24, nod = 16 } },
	Sprout = { set = { roll = 11 } },
	Thornback = { set = { nod = 8, push = 0.4 } },
	Buzzer = { set = { wingHz = 8, wingUp = 35, wingDown = 30, tail = 8, tailUp = 14, tailDown = 22, bob = 0.03 } },
	Shroomer = { set = { roll = 11, bob = 0.07 } },
	Snailrod = { set = { nod = 4, twist = 8, headNod = 7, head = 14 } },
	MamaGloop = { set = { hz = 1.5, nod = 4, roll = 6, twist = 7, arms = 14 }, kinds = { Extra = "bobble" } },
	HedgeHulk = { set = { armRest = 12, armLow = 0, roll = 7 } },
	Chompzilla = { set = { legs = 15, head = 10, headNod = 2, headUp = 6, headDown = 8, jaw = -9, jawOpen = 4, jawClose = 35, arms = 12, roll = 8 } },
	-- sands
	Bonelet = { set = { tailUp = 8, tailDown = 8, hz = 2.6, tail = 28, tailNod = 0, bob = 0.07 } },
	DuneDog = { set = { legs = 22, push = 0.42, nod = 7 } },
	Headstone = { set = { legs = 24, roll = 11 } },
	Scarab = { set = { legs = 16, headUp = 6 }, kinds = CRAB },
	Wrapshot = { set = { legs = 14, arms = 7, armRest = 8, roll = 11, twist = 10 } },
	Sandworm = { set = { head = 20, headNod = 9, headUp = 20, headDown = 25, push = 0 }, locked = true },
	Cactoid = { set = { punch = 1, armUp = 45, armHit = -12, bob = 0.07 } },
	Vulch = { set = { wingHz = 2.3, jaw = 5 } },
	GoldenGuardian = { set = { roll = 9, head = 14, jawOpen = 25 } },
	Urnaconda = { set = { hop = 0.12, nod = 7, head = 14, headUp = 14, headDown = 15, headNod = 6 } },
	PharaohPinch = {
		set = {
			legs = 11,
			lift = 0.02,
			arms = 0,
			armUp = 22,
			armHit = 0,
			armLow = -4,
			tail = 14,
			tailNod = 5,
			tailUp = 20,
			tailDown = 14,
			head = 8,
			jawOpen = 18,
		},
		kinds = { LegL = "turn", LegR = "turn", LegBL = "turn", LegBR = "turn", ArmL = "tentacle", ArmR = "tentacle" },
	},
	-- docks
	Chilly = { set = { roll = 11 } },
	Skidder = { set = { roll = 9, twist = 11, hz = 1.8, nod = 3, tailNod = 20, tail = 0, jawOpen = 20 }, kinds = { ArmL = "fin", ArmR = "fin" } },
	Snowbrute = { set = { legs = 22, back = 0.6, arms = 26, armLow = -15, roll = 12 } },
	Frostfly = { set = { wingHz = 3 } },
	Icicler = { set = { nod = 10 } },
	Crabberg = { set = { legs = 13, crab = 35, arms = 5, armRest = 6, armLow = 0 }, kinds = CRAB },
	Sharkle = { set = { jaw = 10, tail = 22, legs = 20 } },
	Barnaclunk = { set = { legs = 15, roll = 10 }, kinds = { ArmL = "tentacle", ArmR = "tentacle" } },
	FrostWrecker = { set = { headUp = 9, headDown = 9, headNod = 3, head = 6, roll = 6 }, kinds = { Extra = "swingBall" } },
	Anchorfin = { set = { armLow = 0, arms = 10, armRest = 2, armUp = 85, armHit = 10, jawOpen = 22 }, only = "ArmR" },
	CaptainBrrr = { set = { legs = 15, armLow = -15, arms = 13, jawOpen = 25, roll = 9, tail = 10 } },
	-- neon
	Scootron = { set = { hz = 1.1, roll = 15, twist = 12, lean = 12, head = 20, headNod = 2 } },
	Dumpstron = { set = { head = 0, headNod = 10, headUp = 20, headDown = 30, roll = 11 } },
	Dronee = { set = { roll = 10, wingUp = 12, wingDown = 12, wingHz = 1.1, bob = 0.05 } },
	Zapcan = { set = { flare = 12, roll = 10 }, kinds = { ArmL = "fin", ArmR = "fin" } },
	Boombox = { set = { bob = 0.09, roll = 11, jaw = 14, jawOpen = 18 } },
	Stoplite = { set = { head = 14, headNod = 6, roll = 9 } },
	Cablecoil = { set = { hz = 1.7, twist = 16, head = 18, headNod = 7, headUp = 14, headDown = 18 } },
	ArcadeAce = { set = { legs = 24, roll = 10 } },
	Forkliftor = {
		set = { head = 0, headNod = 0, headUp = 0, headDown = 0, jaw = -6, jawOpen = 18, jawClose = 15, crouch = 0, rear = 4, dive = 5 },
		kinds = { LegL = "wheel", LegR = "wheel", LegBL = "wheel", LegBR = "wheel" },
	},
	Vendzilla = { set = { legs = 15, tail = 22, tailNod = 0, tailUp = 0, tailDown = 0, arms = 16, roll = 8 } },
	-- molten
	CinderImp = { set = { tailNod = 14, tailUp = 20, tailDown = 12, roll = 10 } },
	ObsidianKnight = { set = { armUp = 35, armHit = -5 }, only = "ArmR" },
	LavaLobber = { kinds = { LegL = "kick", LegR = "kick" }, set = { nod = 9 } },
	Candlewick = { set = { nod = 11 } },
	EmberBat = { set = { wingHz = 3.2 } },
	Ashling = { set = { roll = 10 } },
	MagmaGolem = { set = { head = 9, headUp = 8, headDown = 9 } },
	Anvilhead = { set = { jawOpen = 15, jaw = 5, headDown = 10 } },
	Magmaw = {
		set = { head = 11, headNod = 6, headUp = 10, headDown = 13, jaw = 9, jawOpen = 25, jawClose = 14, tail = 9, tailNod = 4, push = 0, pull = 0 },
		kinds = { ArmL = "sideJaw", ArmR = "sideJaw" },
		locked = true,
	},
	-- hollow
	Spookle = { set = { arms = 18, jaw = 14, jawOpen = 30 }, kinds = { Jaw = "tongue" } },
	Pumpkrawl = { set = { legs = 14, roll = 6 }, kinds = CRAB },
	Batbrat = { set = { wingHz = 6, bob = 0.06 } },
	Crowbones = { set = { wingHz = 2.8 } },
	Cauldrab = { set = { legs = 13, crab = 40, armUp = 40, armHit = -6, armLow = -8 }, kinds = CRAB },
	Eyegor = { set = { tailUp = 10, tailDown = 10 } },
	Hexhat = { set = { roll = 14, bob = 0.09, sway = 0.06, legs = 20 } },
	Boltbrute = { set = { roll = 9, arms = 20 } },
	Grimgrave = { set = { armUp = 45, armHit = -18, armLow = -20, arms = 9, roll = 7 }, only = "ArmR" },
	CountGourdula = { set = { legs = 14, jawOpen = 25, wingHz = 0.35, wingUp = 14, roll = 7, armUp = 50 }, kinds = { WingL = "cape", WingR = "cape" } },
	-- candy
	GummyGrub = { set = { tail = 24, tailNod = 0, nod = 10, hop = 0.25 } },
	Donutty = { set = { legs = 24, roll = 12 } },
	Jawbreaker = { set = { jaw = 7, jawOpen = 15 } },
	Lollipunk = { set = { roll = 11, nod = 4 } },
	Cupquake = { set = { legs = 24, roll = 11 } },
	Cottonfang = { set = { legs = 20 } },
	Licorash = { set = { legs = 12, lift = 0.03 }, kinds = CRAB },
	ChocoChunk = { set = { armUp = 110, armHit = 10 } },
	Gingerbrute = { set = { armUp = 125, roll = 9 } },
	Popsicrush = { set = { armUp = 120, roll = 9 } },
	KingCavity = {
		set = { legs = 15, jaw = 6, jawOpen = 12, headUp = 3, headDown = 4, head = 4, headNod = 2, armUp = 85, arms = 9, roll = 6 },
		kinds = { Extra = "bobble" },
	},
	-- reef
	Pufferpop = { set = { legs = 14 }, kinds = FINS },
	Jellyzap = {
		set = { legs = 14, bob = 0.09, arms = 14 },
		kinds = { ArmL = "tentacle", ArmR = "tentacle", LegL = "dangle", LegR = "dangle" },
	},
	Anglerfright = { set = { jaw = 12, jawOpen = 25, jawClose = 8, tail = 20 } },
	Clampjaw = { set = { hop = 0.4, jaw = -14, jawOpen = 0, jawClose = -30, nod = 9 } },
	Eelectric = { set = { hz = 1.8, twist = 16, roll = 9, tail = 14 }, kinds = { ArmL = "fin", ArmR = "fin" } },
	Starstomp = { set = { roll = 13, twist = 10, legs = 20 } },
	Spurchin = { set = { roll = 9 } },
	Kelpie = { set = { head = 10, tail = 14 }, kinds = FINS },
	Krabkrush = { set = { legs = 13, crab = 30, armUp = 35, armHit = -8, armLow = -10, roll = 5 }, kinds = CRAB, only = "ArmR" },
	Turtank = { set = { legs = 18, roll = 6, head = 12 }, kinds = { Extra = "bobble" } },
	Krakhan = {
		set = {
			arms = 13,
			armUp = 14,
			armHit = 33,
			armLow = -15,
			armHigh = 35,
			head = 9,
			headNod = 4,
			headUp = 8,
			headDown = 8,
			roll = 3,
			twist = 5,
			bob = 0,
			jawOpen = 20,
			crouch = 0,
		},
		kinds = {
			ArmL = "tentacle",
			ArmR = "tentacle",
			LegL = "tentacle",
			LegR = "tentacle",
			LegBL = "tentacle",
			LegBR = "tentacle",
			WingL = "tentacle",
			WingR = "tentacle",
		},
	},
	-- diner
	Burgrrr = { set = { jaw = -8, jawOpen = 10, jawClose = 20, roll = 11 } },
	Hotdoggo = { set = { nod = 8, hz = 2.5 } },
	Pizzaptor = { set = { wingUp = 20, wingDown = 45, jaw = -8, jawOpen = 0, jawClose = 20, wingHz = 2.8 } },
	Fizzler = { set = { hz = 3, legs = 17, roll = 9 } },
	Nachomp = { set = { jaw = -9, jawOpen = 9, jawClose = 20 } },
	Meatballer = { set = { roll = 11 } },
	Eggsplode = { set = { headUp = 14 }, kinds = { Head = "bobble" } },
	Tacosaur = { set = { jaw = 7, jawOpen = 20, jawClose = 10, tail = 20, roll = 9 } },
	Ramenace = { set = { legs = 12, headUp = 12, headDown = 12, head = 8, headNod = 5 }, kinds = { ArmL = "tentacle", ArmR = "tentacle" } },
	Grillgantua = { set = { legs = 11, head = 6, headNod = 3, headUp = 9, headDown = 33, armUp = 58, tail = 13, tailUp = 0, tailDown = 0, arms = 8, dive = 6 } },
	-- cosmos
	Blorbit = { set = { nod = 7, roll = 9 }, kinds = { Extra = "spin" }, axis = Vector3.new(0.15, 0.96, -0.24) },
	Saucerling = { set = { roll = 15, wingUp = 12, wingDown = 12, wingHz = 1.4 } },
	Astrobug = { set = { legs = 15 } },
	Meteormite = { set = { tail = 6, tailNod = 9, tailUp = 9, tailDown = 9 } },
	Voidling = { set = { arms = 16, tail = 22 } },
	Squidoid = { set = { legs = 14, roll = 11 }, kinds = { ArmL = "tentacle", ArmR = "tentacle" } },
	Crystalisk = { set = { legs = 15, twist = 10 } },
	Gravitron = { kinds = { Extra = "spin" }, axis = Vector3.new(0.27, 0.84, -0.47) },
	Brainbeast = { set = { legs = 14, nod = 4, jawOpen = 18 } },
	Nebulord = {
		set = { legs = 14, wingHz = 0.55, wingUp = 24, wingDown = 18, spinHz = 0.08, tail = 9, tailNod = 0, tailUp = 0, tailDown = 0, roll = 6 },
		kinds = { Extra = "spin" },
		axis = Vector3.new(0.10, 0.96, -0.28),
	},
}

local LAG = { LegL = 0, LegR = math.pi, LegBL = math.pi, LegBR = 0, ArmL = math.pi, ArmR = 0, WingL = 0.9, WingR = 2.2 }
local HEAVY = { "legs", "roll", "nod", "twist", "arms", "lean", "sway", "bob" }
local TAU = math.pi * 2

local rigs: { [string]: Rig } = {}

-- GETTING A MODEL READY (once)

local function styleOf(monster: Monsters.Monster, special: Special, height: number): any
	local mix: Style = {}
	for _, layer in { BASE, GAITS[monster.gait], ATTACKS[monster.role] } do
		for key, value in layer do
			mix[key] = value
		end
	end
	local tier = TIERS[monster.tier]
	mix.hz *= (tier.hzScale or 1) * (ROLE_HZ[monster.role] or 1)
	mix.hurt *= tier.hurtScale or 1
	for _, key in HEAVY do
		mix[key] *= tier.swingScale or 1
	end
	for key, value in special.set or {} do
		-- a special hz is for its own row alone, but heavy models stay heavy
		mix[key] = if key == "hz" then value * (tier.hzScale or 1) else value
	end
	local style: Style = {}
	for key, unit in UNITS do
		local value = mix[key] or 0
		style[key] = if unit == "angle" then math.rad(value) elseif unit == "size" then value * height else value
	end
	style.armHigh = math.max(style.armHigh, style.armUp)
	return style
end

-- parents always come before their children
local function orderOf(pieces: { [string]: Rigs.Piece }): { string }
	local names, placed = {}, {}
	local left = {}
	for name in pieces do
		table.insert(left, name)
	end
	table.sort(left)
	while #left > 0 do
		for i = #left, 1, -1 do
			local parent = pieces[left[i]].parent
			if not parent or placed[parent] then
				placed[left[i]] = true
				table.insert(names, left[i])
				table.remove(left, i)
			end
		end
	end
	return names
end

local function partOf(name: string, data: Rigs.Piece, from: Rigs.Piece?, kind: number, monster: Monsters.Monster, special: Special, style: any): Part
	local lag = (LAG :: any)[name] or 0
	if monster.gait == "pace" and (name == "LegBL" or name == "LegBR") then
		lag += math.pi
	elseif kind == TENTACLE then
		lag = lag * 0.7 + (if string.find(name, "Arm") then 0 elseif string.find(name, "Wing") then 1.3 else 2.6)
	end
	local isFoot = kind >= SWING and kind <= LAST_LEG
	local rounding = if isFoot then 0.8 elseif kind ~= BODY then 0.9 elseif monster.gait == "walk" or monster.gait == "trot" then 0.55 else 0.75
	return {
		name = name,
		parent = 0,
		offset = data.joint - (if from then from.joint else data.joint),
		seat = data.joint - (if from then from.center else data.center),
		arm = data.center - data.joint,
		half = data.size * 0.5 * Vector3.new(rounding, 1, rounding),
		kind = kind,
		side = if string.sub(name, -1) == "L" then -1 else 1,
		lag = lag,
		attack = if special.only and string.find(name, "Arm") and special.only ~= name then 0 else 1,
		low = style.armLow,
		high = style.armHigh,
		guard = false,
	}
end

local function prepare(model: string): Rig
	local data = Rigs.models[model]
	local monster = Monsters.byName[model]
	assert(data and monster, `no monster called {model}`)
	local special: Special = SPECIAL[model] or {}
	local style = styleOf(monster, special, data.height)
	local gait = (TRAVEL :: any)[monster.gait] :: number
	local names = orderOf(data.pieces)
	local parts: { Part } = {}
	local feet: { number } = {}
	local rest, clearance = math.huge, math.huge

	for i, name in names do
		local piece = data.pieces[name]
		local kindName = if special.kinds and special.kinds[name] then special.kinds[name] else (DEFAULT_KIND :: any)[name]
		local kind = (KIND :: any)[kindName] :: number
		local part = partOf(name, piece, if piece.parent then data.pieces[piece.parent] else nil, kind, monster, special, style)
		if piece.parent then
			part.parent = table.find(names, piece.parent) :: number
		end
		parts[i] = part
		local bottom = piece.center.Y - piece.size.Y / 2
		if kind >= SWING and kind <= LAST_LEG or (kind == BODY and bottom < 0.3) then
			table.insert(feet, i)
			rest = math.min(rest, bottom)
		elseif kind ~= ARM then
			clearance = math.min(clearance, bottom)
		end
		part.guard = i > 1 and monster.role ~= "flyer" and (kind > LAST_LEG or kind == DANGLE) and bottom < data.height * 0.3
	end
	if #feet == 0 then
		table.insert(feet, 1) -- stands on tentacles: keep the Body at its height
		rest = data.pieces.Body.center.Y - data.pieces.Body.size.Y / 2
	end
	rest = math.max(rest, 0)
	-- something without legs can only settle by pressing itself into the floor a little, like a slime does
	local hasLegs = #feet > 1 or parts[feet[1]].kind ~= BODY
	return {
		names = names,
		parts = parts,
		feet = feet,
		rest = rest,
		joint = data.pieces.Body.joint,
		gait = gait,
		locked = special.locked == true,
		sink = if hasLegs then math.max(0, math.min(clearance, data.height) * 0.7) else data.height * 0.015,
		height = data.height,
		speed = style.hz * TAU,
		breath = if monster.tier == "regular" then 3.2 else 1.7,
		style = style,
		spin = (special.axis or Vector3.yAxis).Unit,
	}
end

local function rigOf(model: string): Rig
	local rig = rigs[model]
	if not rig then
		rig = prepare(model)
		rigs[model] = rig
	end
	return rig
end

function Motion.pieces(model: string): { string }
	return rigOf(model).names
end

-- EVERY FRAME

-- scratch, reused by every call: the leg angles, worked out before the Body is placed
local legX: { number } = table.create(12, 0)
local legY: { number } = table.create(12, 0)
local legZ: { number } = table.create(12, 0)
local legUp: { number } = table.create(12, 0)

local sin, cos, clamp, min, max = math.sin, math.cos, math.clamp, math.min, math.max

-- an attack is two overlapping swings: wind up (0 to 0.38), strike (0.38 to 0.5), hold, recover (0.65 to 1)
local function windOf(a: number): number
	if a <= 0 or a >= 0.5 then
		return 0
	elseif a < 0.38 then
		local q = 1 - a / 0.38
		return 1 - q * q * q
	end
	return (0.5 - a) / 0.12
end

local function hitOf(a: number): number
	if a <= 0.38 or a >= 1 then
		return 0
	elseif a < 0.5 then
		local q = (a - 0.38) / 0.12
		return q * q
	elseif a < 0.65 then
		return 1
	end
	local q = (1 - a) / 0.35
	return q * q * (3 - 2 * q)
end

-- lowest point of a foot, measured from the Body joint, when the Body's up direction (in its own space) is `up`
local function lowest(part: Part, up: Vector3, rx: number, ry: number, rz: number, lift: number): number
	local x, y, z = up.X, up.Y, up.Z
	if ry ~= 0 then
		local s, c = sin(ry), cos(ry)
		x, z = x * c - z * s, x * s + z * c
	end
	if rx ~= 0 then
		local s, c = sin(rx), cos(rx)
		y, z = y * c + z * s, z * c - y * s
	end
	if rz ~= 0 then
		local s, c = sin(rz), cos(rz)
		x, y = x * c + y * s, y * c - x * s
	end
	local arm, half, offset = part.arm, part.half, part.offset
	return up.X * offset.X
		+ up.Y * (offset.Y + lift)
		+ up.Z * offset.Z
		+ (x * arm.X + y * arm.Y + z * arm.Z)
		- (math.abs(x) * half.X + math.abs(y) * half.Y + math.abs(z) * half.Z)
end

-- does it climb on its belly (long and low ones, slimes, crabs) or upright with its hands?
function Motion.crawls(model: string): boolean
	local gait = Monsters.byName[model].gait
	return gait == "trot" or gait == "pace" or gait == "scuttle" or gait == "glide" or gait == "hop"
end

-- `climb` 0..1: how much it claws its way up a wall instead of walking
function Motion.pose(
	model: string,
	root: CFrame,
	scale: number,
	phase: number,
	speed: number,
	attack: number,
	hurt: number,
	out: { CFrame },
	at: number,
	climb: number
)
	local rig = rigs[model] or rigOf(model)
	local st = rig.style
	local gait = rig.gait
	local parts = rig.parts
	local wind, hit = windOf(attack), hitOf(attack)
	local busy = min(wind + hit, 1)
	local move = min(speed, 1.2) * (1 - 0.7 * busy)
	local idle = max(1 - speed, 0)
	local c = phase * rig.speed
	local s1, c1 = sin(c), cos(c)
	local s2, c2 = 2 * s1 * c1, c1 * c1 - s1 * s1
	local breath = sin(phase * rig.breath)
	local ouch = hurt * hurt

	-- 1. the Body: tilt (pitch, yaw, roll), shift and height
	local pitch = -st.lean * move + breath * idle * 0.03
	local yaw, roll, sway, height, squash, air = 0, 0, 0, 0, 0, 0
	if gait == STEP then
		-- waddle: lean onto the standing foot while the other one is picked up, settle when both are down
		roll = -st.roll * c1 * move
		sway = st.sway * c1 * move
		pitch += st.nod * s2 * move
		yaw = st.twist * s1 * move
		squash = st.bob * s1 * s1 * move
	elseif gait == HOP then
		local u = (c / TAU) % 1
		if u < 0.3 then
			local q = u / 0.3
			squash = st.bob * sin(q * math.pi) * move
			pitch += st.nod * (2 * q - 1) * move
		else
			local q = (u - 0.3) / 0.7
			air = 4 * q * (1 - q) * min(move, 1)
			height = st.hop * air
			pitch += st.nod * cos(q * math.pi) * move
		end
		roll = st.roll * sin(c * 0.5) * move
	elseif gait == GLIDE then
		yaw = st.twist * s1 * move
		roll = -st.roll * c1 * move
		sway = st.sway * c1 * move
		pitch += st.nod * s2 * move
	elseif gait == FLOAT then
		local slow = sin(phase * 2.3)
		height = st.hover + st.bob * slow
		roll = st.roll * s1 * (0.4 + 0.6 * move)
		sway = st.sway * c1
		yaw = st.twist * c1 * 0.6
		pitch += st.nod * sin(phase * 2.3 - 0.8)
	elseif gait == FLY then
		-- falls a little on the up beat, is pushed up by the down beat; banks into slow curves
		local beat = phase * st.wingHz * TAU
		height = -st.bob * sin(beat - 0.7)
		roll = st.roll * s1 * (0.35 + 0.65 * move)
		yaw = st.twist * c1 * move
		sway = -st.sway * s1 * move
		pitch += st.nod * sin(beat * 0.5) * 0.5
	else
		-- engine rumble on wheels, plus a lazy rocking
		roll = st.roll * (s1 + 0.35 * sin(phase * 31)) * (0.25 + 0.75 * move)
		pitch += st.nod * (sin(c * 1.7) + 0.3 * sin(phase * 27)) * move
		yaw = st.twist * sin(c * 0.5) * move
	end
	roll += sin(phase * rig.breath * 0.5) * idle * 0.035
	squash += rig.sink * idle * (0.25 + 0.25 * breath)
	yaw += st.crab * min(move, 1)

	if busy > 0 then
		pitch += st.rear * wind - st.dive * hit
		squash += st.crouch * wind + st.crouch * 0.6 * hit
		if st.jump > 0 and attack > 0.2 and attack < 0.5 then
			height += st.jump * sin((attack - 0.2) / 0.3 * math.pi)
		end
		roll += st.shake * sin(attack * 48) * (0.4 + attack)
	end
	if hurt > 0 then
		pitch += st.hurt * ouch
		squash += rig.sink * 0.8 * ouch
		roll += sin(hurt * 11) * st.hurt * 0.5 * hurt
	end
	local slide = st.pull * wind - st.push * hit + rig.height * 0.06 * ouch
	if climb > 0 then
		-- wriggles, and pulls itself up hand over hand. The rhythms never line up, so a pile looks alive
		local reach = sin(phase * 5.3)
		yaw = yaw * (1 - 0.5 * climb) + 0.2 * reach * climb
		roll += (0.13 * sin(phase * 3.7) + 0.1 * c1) * climb
		pitch += 0.12 * sin(phase * 6.1) * climb
		sway += rig.height * 0.05 * s1 * climb
		height = height * (1 - 0.6 * climb) + rig.height * 0.05 * (1 + reach) * climb
	end
	if rig.locked then
		pitch, yaw, roll, sway, height, squash, slide = 0, 0, 0, 0, 0, 0, 0
	end
	squash = min(squash, rig.sink)

	-- 2. legs, then the height at which the lowest foot stands on the floor
	local cosPitch, sinPitch = cos(pitch), sin(pitch)
	local up = Vector3.new(cosPitch * sin(roll), cosPitch * cos(roll), -sinPitch)
	local low = math.huge
	local reach, back = st.legs * (1 + st.back) * 0.5, st.legs * (1 - st.back) * 0.5
	for _, i in rig.feet do
		local part = parts[i]
		local kind = part.kind
		local rx, ry, rz, lift = 0, 0, 0, 0
		if kind == SWING then
			-- feet stay flat while the Body leans, and are picked up on their way forward
			rx = clamp((reach * sin(c + part.lag) + back) * move - pitch * 0.85, -0.61, 0.61)
			lift = squash + max(cos(c + part.lag), 0) * st.lift * (move + 1.5 * climb)
			rx += 0.4 * sin(c * 1.5 + part.lag) * climb -- kicks for a foothold
		elseif kind == TURN then
			local forward = max(cos(c + part.lag), 0) * move
			ry = part.side * st.legs * sin(c + part.lag) * move
			rz = part.side * 0.12 * forward - roll
			rx = -pitch
			lift = squash + forward * st.lift
		elseif kind == WHEEL then
			lift = squash
		elseif kind == KICK then
			rx = -st.legs * air - pitch
			lift = squash
		elseif kind == DANGLE then
			rx = st.legs * sin(phase * 2.3 + part.lag * 0.6 - 1.2) - st.legs * 0.4 * move
			rz = part.side * st.legs * 0.4 * sin(phase * 1.9 + part.lag)
		end
		legX[i], legY[i], legZ[i], legUp[i] = rx, ry, rz, lift
		local foot = lowest(part, up, rx, ry, rz, lift)
		if foot < low then
			low = foot
		end
	end
	local jointHeight: number
	if gait == FLOAT or gait == FLY then
		jointHeight = rig.joint.Y + height
	elseif #rig.feet == 1 then
		jointHeight = rig.rest - low + height - squash
	else
		jointHeight = rig.rest - low + height
	end

	-- 3. every piece: turn about its joint, riding on its parent
	local body = root * (CFrame.fromEulerAnglesYXZ(pitch, yaw, roll) + Vector3.new(sway, jointHeight, rig.joint.Z + slide) * scale)
	local floor = root.Y
	out[at] = body + body:VectorToWorldSpace(parts[1].arm * scale)
	for i = 2, #parts do
		local part = parts[i]
		local kind, side = part.kind, part.side
		local rx, ry, rz, lift = 0, 0, 0, 0
		if kind <= LAST_LEG then
			rx, ry, rz, lift = legX[i], legY[i], legZ[i], legUp[i]
			if kind == WHEEL and speed > 0.05 then
				rx = -(c * 2) % TAU
			end
		elseif kind == ARM then
			local blow, raise = hit, wind
			if st.punch > 0 then
				-- left jab during the wind up, right cross on the strike
				raise = if side < 0 then wind else hit
				blow = if side < 0 then hit else wind
			end
			rx = st.armRest + (st.arms * sin(c + part.lag) + st.arms * 0.25 * s2) * move + breath * idle * 0.06
			rx = clamp(rx + (st.armUp * raise + st.armHit * blow) * part.attack, part.low, part.high)
			-- claws over its head, one hand after the other
			rx += (part.high + 0.35 + 0.55 * sin(c * 1.5 + part.lag) - rx) * climb
			rz = side * (st.flare * (0.5 + 0.5 * c2) * move + st.flare * 0.4 * (1 + breath) * idle + 0.35 * ouch)
		elseif kind == WING then
			local beat = phase * st.wingHz * TAU
			local mid, amp = (st.wingUp - st.wingDown) * 0.5, (st.wingUp + st.wingDown) * 0.5
			local flap = sin(beat) * (1 - 0.8 * busy) + 0.9 * wind - 0.75 * hit
			rz = side * (mid + amp * clamp(flap, -1, 1))
			ry = side * 0.12 * cos(beat) * min(amp * 2, 1)
		elseif kind == HEAD then
			-- arrives late, and keeps itself more level than the Body
			rx = st.headNod * sin(2 * c - 0.9) * move + breath * idle * 0.04 + st.headUp * wind - st.headDown * hit
			ry = (st.head * sin(c - 0.6) * move + st.head * sin(phase * 0.9) * idle) * (1 - busy)
			rz = -roll * 0.4
			rx += 0.25 * climb -- looks up
		elseif kind == JAW then
			rx = -st.jaw * (0.5 + 0.5 * sin(2 * c - 1.6)) * min(move + 0.25, 1) * (1 - busy) - st.jawOpen * wind + st.jawClose * hit
			rx -= st.jawOpen * (0.4 * ouch + 0.5 * climb * (0.5 + 0.5 * sin(phase * 7)))
		elseif kind == TAIL then
			ry = st.tail * sin(c - 0.9) * (0.4 + 0.6 * move)
			rx = st.tailNod * sin(2 * c - 1.4) * (0.3 + 0.7 * move) * (1 - busy) + st.tailUp * wind - st.tailDown * hit
		elseif kind == TENTACLE then
			local wave = phase * rig.breath + part.lag
			ry = side * st.arms * sin(wave) + side * 0.1 * wind
			rz = side * 0.08 * (1 + sin(wave * 1.3 + 1))
			if part.lag < 2.25 and st.armUp > 0 then -- only the arms strike, not the tentacles it stands on
				rx = clamp(0.05 + 0.05 * sin(wave - 1) + (st.armUp * wind + st.armHit * hit) * part.attack, part.low, part.high)
			end
		elseif kind == FIN then
			local flutter = sin(phase * 17 + part.lag)
			rz = side * (0.12 + 0.2 * flutter * (0.45 + 0.55 * move) + 0.3 * wind)
			ry = side * 0.15 * cos(phase * 17 + part.lag)
		elseif kind == CAPE then
			rz = side * st.wingUp * clamp(0.45 + 0.35 * sin(phase * st.wingHz * TAU + part.lag) + 0.5 * wind + 0.3 * hit, 0, 1)
			rx = 0.05 * s2 * move
		elseif kind == SIDE_JAW then
			ry = -side * (st.jaw * (0.5 + 0.5 * sin(phase * rig.breath)) * (1 - busy) + st.jawOpen * wind - st.jawClose * hit)
		elseif kind == TONGUE then
			rx = st.jaw * (1 + sin(phase * 5)) * (1 - busy) * 0.8 + st.jawOpen * hit
			ry = 0.2 * sin(phase * 3.1)
		elseif kind == SWING_BALL then
			rx = clamp(0.1 + 0.16 * sin(c * 2 - 1.8) * move - 0.17 * wind + 0.6 * hit + pitch * -0.5, -0.17, 0.6)
			rz = 0.14 * sin(c - 1.2) * move
		elseif kind == BOBBLE then
			rx = 0.05 * sin(2 * c - 1.5) * move + 0.07 * wind - 0.07 * hit
			rz = -roll * 0.5 + 0.04 * sin(c - 1.1) * move
			if part.name == "Head" then -- Eggsplode's loose shell pops up
				lift = rig.height * (0.03 * (1 + sin(2 * c - 1)) * move + 0.12 * busy)
				rz += 0.2 * s1 * move
			end
		end

		-- the turn as a quaternion, so that each piece costs one new CFrame and one multiplication
		local qx, qy, qz, qw
		if kind == SPIN then
			local half = (phase * st.spinHz * math.pi) % math.pi
			local axis = rig.spin * sin(half)
			qx, qy, qz, qw = axis.X, axis.Y, axis.Z, cos(half)
		else
			local sx, cx, sy, cy, sz, cz = sin(rx * 0.5), cos(rx * 0.5), sin(ry * 0.5), cos(ry * 0.5), sin(rz * 0.5), cos(rz * 0.5)
			qx, qy = sx * cy * cz + cx * sy * sz, cx * sy * cz - sx * cy * sz
			qz, qw = cx * cy * sz - sx * sy * cz, cx * cy * cz + sx * sy * sz
		end
		-- centre of the piece = its joint on the parent + the turned arm
		local seat, arm = part.seat, part.arm
		local ax, ay, az = arm.X, arm.Y, arm.Z
		local tx, ty, tz = 2 * (qy * az - qz * ay), 2 * (qz * ax - qx * az), 2 * (qx * ay - qy * ax)
		local x = seat.X + ax + qw * tx + qy * tz - qz * ty
		local y = seat.Y + ay + qw * ty + qz * tx - qx * tz + lift
		local z = seat.Z + az + qw * tz + qx * ty - qy * tx
		local frame = out[at + part.parent - 1] * CFrame.new(x * scale, y * scale, z * scale, qx, qy, qz, qw)
		if part.guard and climb < 0.2 then
			-- fists, tails and tentacles rest on the floor instead of sinking into it
			local half = part.half
			local down = math.abs(frame.RightVector.Y) * half.X + math.abs(frame.UpVector.Y) * half.Y + math.abs(frame.LookVector.Y) * half.Z
			local under = floor - frame.Y + down * scale
			if under > 0 then
				frame += Vector3.new(0, under, 0)
			end
		end
		out[at + i - 1] = frame
	end
end

-- pieces burst outwards, tumble, bounce once and lie on the floor. Same model, same burst.
function Motion.deathPose(model: string, root: CFrame, scale: number, t: number, out: { CFrame }, at: number)
	local rig = rigs[model] or rigOf(model)
	local size = rig.height
	local rush = 1 - (1 - t) * (1 - t)
	for i, part in rig.parts do
		local chance = (i * 0.618 + size) % 1
		local parent = rig.parts[part.parent]
		local rest = rig.joint + part.arm + (if parent then part.offset + parent.offset else Vector3.zero)
		-- away from the middle; pieces in the middle pick a direction of their own
		local angle = if math.abs(rest.X) + math.abs(rest.Z) > size * 0.12 then math.atan2(rest.Z, rest.X) + chance - 0.5 else chance * TAU
		local far = size * (0.35 + 0.45 * chance) * (if i == 1 then 0.35 else 1) * rush
		local lie = min(part.half.Y, part.half.X, part.half.Z)
		local jump = size * (0.55 + 0.5 * chance) * (if i == 1 then 0.6 else 1)
		local fall = rest.Y + 4 * jump * t - (4 * jump + rest.Y - lie) * t * t * 1.55
		if fall < lie then
			fall = lie + max(0, sin(t * 14 + i)) * size * 0.05 * (1 - t)
		end
		local spin = (3.5 + 4 * chance) * rush
		local axis = Vector3.new(sin(angle), 0.35 * (chance - 0.5), -cos(angle)).Unit
		out[at + i - 1] = root * (CFrame.fromAxisAngle(axis, spin) + Vector3.new(rest.X + cos(angle) * far, fall, rest.Z + sin(angle) * far) * scale)
	end
end

return Motion
