--!strict
-- What is heard on the ride between two sectors: the way in, the tunnel, the way out. client/SectorTrip calls it with its own clock,
-- so every sound sits on its picture. Wind and pull go on by themselves until TripSound.over, and every end of the film calls that.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shows = require(ReplicatedStorage.Shared.Gates)
local Sound = require(script.Parent.Sound)

type Cue = { at: number, name: string, loud: number, pitch: number }

local TripSound = {}

local RUSH = 0.1 -- of the way in: the tunnel's whoosh starts so long before the screen is closed, and is loudest when it opens
local PULL = 1.4 -- seconds until the gate's pull is strongest, as recorded
local MATE = 0.55 -- how loud the others are
local HURRY = 1.3 -- the wind of a skipped ride is higher

local function cue(at: number, name: string, loud: number?, pitch: number?): Cue
	return { at = at, name = name, loud = loud or 1, pitch = pitch or 1 }
end

-- the hero in front of the gate. `at` is the same 0..1 as in SectorTrip's ENTERS
local INTO: { [string]: { Cue } } = {
	gulp = { cue(0.08, "Jump"), cue(0.45, "SpringBox", 0.6), cue(0.62, "Swing") },
	step = { cue(0.05, "Step", 1.6), cue(0.18, "Step", 1.6, 0.9), cue(0.31, "Step", 1.6), cue(0.44, "Step", 1.6, 0.9), cue(0.57, "Step", 1.6) },
	bounce = { cue(0, "Jump"), cue(0.3, "SpringBox", 0.9), cue(0.48, "Swing"), cue(0.68, "SpringBox", 1, 1.2) },
	dive = { cue(0.05, "Step", 1.6), cue(0.16, "Step", 1.6), cue(0.25, "DoubleJump"), cue(0.5, "Swing", 1, 0.85) },
	run = { cue(0.1, "Step", 1.6), cue(0.21, "Step", 1.6), cue(0.31, "Step", 1.6), cue(0.4, "Step", 1.6), cue(0.48, "Dash", 0.8) },
	whirl = {
		cue(0, "Jump"),
		cue(0.25, "Draft"),
		cue(0.46, "Swing", 0.8, 0.85),
		cue(0.58, "Swing", 0.9),
		cue(0.68, "Swing", 1, 1.15),
		cue(0.76, "Swing", 1, 1.3),
	},
	slide = { cue(0.05, "Step", 1.6), cue(0.18, "Step", 1.6), cue(0.32, "Tumble", 0.8) },
	press = { cue(0.06, "Step", 1.6), cue(0.2, "Step", 1.6), cue(0.36, "PackStrain", 0.6), cue(0.64, "Dash", 0.8) },
	fuse = {
		cue(0, "Jump"),
		cue(0.3, "PackThump", 0.6),
		cue(0.4, "UiTick", 1.6), -- the fuse burns, faster and faster
		cue(0.48, "UiTick", 1.6, 1.12),
		cue(0.55, "UiTick", 1.6, 1.25),
		cue(0.6, "UiTick", 1.6, 1.4),
		cue(0.64, "UiTick", 1.6, 1.55),
	},
	sink = {
		cue(0, "Jump"),
		cue(0.35, "Goo"),
		cue(0.5, "PopGoo", 0.4, 0.9),
		cue(0.6, "PopGoo", 0.4),
		cue(0.69, "PopGoo", 0.4, 1.12),
		cue(0.77, "PopGoo", 0.4, 1.25),
	},
	beam = { cue(0.1, "PackGunRise", 0.8), cue(0.45, "Shimmer"), cue(0.6, "Dash", 0.8, 0.85) },
}

-- the gate has the hero
local GONE: { [string]: Cue } = {
	gulp = cue(0, "Gulp"),
	step = cue(0, "PackThump", 1, 0.85),
	bounce = cue(0, "BubbleTrap"),
	dive = cue(0, "GooBig"),
	run = cue(0, "TripZip"),
	whirl = cue(0, "Gulp", 1, 1.15),
	slide = cue(0, "Gulp", 1, 0.85),
	press = cue(0, "BubbleTrap", 1, 0.85),
	fuse = cue(0, "Cannon", 0.8),
	sink = cue(0, "Goo", 1.2, 0.85),
	beam = cue(0, "Portal"),
}

-- the gate lets the hero go, then the way down. `at` as in SectorTrip's LEAVES
local BURST: { [string]: Cue } = {
	spit = cue(0, "GooBombBurst", 0.8),
	hatch = cue(0, "PackThump"),
	drift = cue(0, "BubbleTrap"),
	fountain = cue(0, "GooBig"),
	surf = cue(0, "TripZip"),
	pop = cue(0, "DecoyPop"),
	unfold = cue(0, "BubbleTrap", 1, 1.1),
	beam = cue(0, "Portal"),
}
local OUT: { [string]: { Cue } } = {
	spit = { cue(0.3, "Swing", 1, 1.2), cue(0.45, "Swing"), cue(0.6, "Swing", 0.9, 0.85) },
	hatch = { cue(0.25, "TripRing", 0.7, Sound.note(3)), cue(0.36, "TripRing", 0.7, Sound.note(5)), cue(0.45, "Jump"), cue(0.6, "Swing") },
	drift = {
		cue(0.18, "Draft"),
		cue(0.4, "TripRing", 0.7, Sound.note(6)),
		cue(0.55, "TripRing", 0.7, Sound.note(5)),
		cue(0.7, "TripRing", 0.7, Sound.note(4)),
		cue(0.82, "TripRing", 0.7, Sound.note(3)),
	},
	fountain = { cue(0.3, "Goo", 0.7, 1.2), cue(0.5, "DoubleJump"), cue(0.62, "Swing") },
	surf = { cue(0.2, "Tumble", 0.6), cue(0.42, "Swing", 1, 0.85), cue(0.62, "Jump") },
	pop = { cue(0.2, "Swing", 1, 1.2), cue(0.42, "PackWhistle", 0.6) }, -- a falling whistle, over when the hero lands
	unfold = { cue(0.24, "Swing", 1, 1.3), cue(0.34, "Swing", 1, 1.15), cue(0.47, "Swing", 0.9), cue(0.64, "Swing", 0.8, 0.85) },
	beam = {
		cue(0.35, "Shimmer"),
		cue(0.5, "TripRing", 0.7, Sound.note(5)),
		cue(0.65, "TripRing", 0.7, Sound.note(4)),
		cue(0.8, "TripRing", 0.7, Sound.note(3)),
	},
}

-- the tunnel plays a tune of its own: one note (a step of the scale) for every ring of light the crew flies through
local TUNES: { [Shows.Path]: { number } } = {
	drop = { 8, 7, 6, 5, 4, 3 },
	twist = { 1, 3, 2, 4, 3, 5, 4, 6 },
	waves = { 1, 3, 5, 6, 5, 3 },
	warp = { 1, 2, 3, 4, 5, 6, 7, 8 },
	bends = { 1, 4, 2, 5, 3, 6 },
	bumps = { 1, 5, 2, 6, 3, 7 },
}
local WINDS: { [Shows.Path]: number } = { drop = 1.3, twist = 1.15, waves = 1.1, warp = 1.6, bends = 1.15, bumps = 1.1 }

local score: { Cue } = {}
local heard = 0 -- cues of the score that were played
local windFrom, windTo, windEnds = 0, 0, 1
local rushAt = math.huge
local hurried = false

local function wind(loud: number, pitch: number)
	Sound.bed("TripWind", loud, pitch * (if hurried then HURRY else 1))
end

local function one(c: Cue, number: number)
	Sound.cue(c.name, c.loud * (if number == 1 then 1 else MATE), c.pitch * (1 + 0.1 * (number - 1)))
end

-- The film goes to the gate. `gone` = when it has my hero, `long` = when the scene ends, `seconds` = how long 0..1 takes
function TripSound.into(way: Shows.Way, gone: number, long: number, seconds: number)
	score, heard = INTO[way], 0
	windFrom, windTo, windEnds = 0.2, 0.7, long
	rushAt = long - RUSH
	Sound.cue("Shimmer", 0.8, 0.9)
	Sound.bed("TripPull", 1, PULL / (gone * seconds))
end

-- every frame of the way in and the way out
function TripSound.at(k: number)
	while heard < #score and score[heard + 1].at <= k do
		heard += 1
		one(score[heard], 1)
	end
	if k >= rushAt then
		rushAt = math.huge
		Sound.cue("SkyRush", 0.8)
	end
	wind(windFrom + (windTo - windFrom) * math.min(k / windEnds, 1), 0.9)
end

-- hero 1 is mine
function TripSound.gone(way: Shows.Way, number: number)
	Sound.bed("TripPull", 0)
	one(GONE[way], number)
end

function TripSound.tunnel(path: Shows.Path)
	wind(1, WINDS[path])
end

-- the crew flies through a ring of light
function TripSound.ring(path: Shows.Path, number: number)
	local tune = TUNES[path]
	Sound.cue("TripRing", 1, Sound.note(tune[(number - 1) % #tune + 1]))
end

-- something flies past, side = -1 to 1
function TripSound.pass(side: number)
	Sound.cue("TripPass", 1, 1, side)
end

-- the tunnel ends: rises until the gate bursts open
function TripSound.rise()
	Sound.cue("PackGunRise", 0.8, if hurried then 1.8 else 1)
end

function TripSound.out(way: Shows.Exit, lands: number)
	score, heard = OUT[way], 0
	windFrom, windTo, windEnds = 0.9, 0.55, lands
end

function TripSound.burst(way: Shows.Exit)
	one(BURST[way], 1)
end

-- low and bright together, and the tune comes home
function TripSound.landed(number: number)
	if number > 1 then
		Sound.cue("Land", 1, 1 + 0.1 * number)
		return
	end
	windFrom, windTo = 0, 0
	Sound.cue("TripLand")
	Sound.cue("TripRing", 1, Sound.note(1))
	Sound.cue("TripRing", 0.8, Sound.note(6))
end

-- the gate sinks into the floor
function TripSound.closed()
	Sound.cue("PlatformSink", 0.7)
end

function TripSound.hurry()
	hurried = true
	Sound.cue("Dash", 0.8)
end

function TripSound.over()
	score, heard, rushAt, hurried = {}, 0, math.huge, false
	Sound.bed("TripWind", 0)
	Sound.bed("TripPull", 0)
end

return TripSound
