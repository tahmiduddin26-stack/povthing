--!strict
-- How final monsters fight: three phases, and each has its own moves. server/BossMoves plays them, client/Game/Threats draws them.
-- Waves and beams run low over the floor: jump, or stand on something high. SMASH takes care of whoever stays up there.

local Bosses = {}

export type Move = "slam" | "charge" | "burst" | "spiral" | "summon" | "smash" | "wave" | "beam" | "leap" | "clones" | "rain"
export type Set = { { Move } } -- what every phase adds

Bosses.Size = 1.25 -- how much bigger than its model the final monster is
Bosses.Guardian = 1.35 -- and one of the big ones that ends a planet, on top of that
Bosses.Phases = { 0.66, 0.33 } -- phases 2 and 3 begin below this part of its health
Bosses.Rest = { 2.6, 2.1, 1.6 } -- seconds between two moves, by phase
Bosses.Roar = 1.3 -- it stands still while a phase begins
Bosses.High = 7 -- above this it wants to smash
Bosses.SmashAgain = 8 -- but not more often than this

-- numbers in lists are by phase, damage multiplies its own
Bosses.Wave = { Tell = 0.75, Count = { 1, 2, 3 }, Gap = 1.15, Speed = 27, Range = 75, Width = 2.6, Height = 1.8, Damage = 0.8 }
Bosses.Beam = { Tell = 1.1, Sweep = 3.6, Arc = 230, Count = { 1, 1, 2 }, Range = 64, Width = 4, Height = 2.2, Damage = 0.9 }
Bosses.Leap = { Hang = 1.25, High = 34, Radius = 13, Again = { 1, 1, 2 } }
Bosses.Clones = { Count = { 3, 4, 5 }, Hp = 5.5, Size = 0.44, Around = 13 }
Bosses.Rain = { Count = { 7, 10, 14 }, Radius = 8, Tell = 1.15, Over = 1.6, Spread = 34, Damage = 0.8 }
Bosses.Burst = { Count = { 14, 18, 22 }, Speed = 24 }
Bosses.Spiral = { Arms = 3, Shots = 13, Gap = 0.19, Turn = 17, Speed = 22 }

Bosses.sets = {
	Chompzilla = { { "charge", "summon", "slam" }, { "leap" }, { "wave" } },
	PharaohPinch = { { "rain", "burst", "summon" }, { "clones" }, { "beam" } },
	CaptainBrrr = { { "wave", "burst", "slam" }, { "rain" }, { "charge" } },
	Vendzilla = { { "burst", "smash", "summon" }, { "spiral" }, { "beam" } },
	Magmaw = { { "rain", "slam", "smash" }, { "wave" }, { "spiral" } },
	CountGourdula = { { "clones", "charge", "burst" }, { "leap" }, { "spiral" } },
	KingCavity = { { "leap", "summon", "slam" }, { "wave" }, { "clones" } },
	Krakhan = { { "wave", "smash", "burst" }, { "beam" }, { "rain" } },
	Grillgantua = { { "charge", "rain", "slam" }, { "beam" }, { "leap" } },
	Nebulord = { { "beam", "burst", "clones" }, { "rain" }, { "spiral", "leap" } },
} :: { [string]: Set }

-- the other planets end with one of the big ones, grown: it fights by its role
Bosses.guardians = {
	slammer = { { "slam", "leap" }, { "wave" }, { "rain" } },
	shooter = { { "burst", "rain" }, { "spiral" }, { "beam" } },
	charger = { { "charge", "slam" }, { "leap" }, { "clones" } },
	splitter = { { "summon", "leap" }, { "clones" }, { "wave" } },
} :: { [string]: Set }

function Bosses.setOf(model: string, role: string): Set
	return Bosses.sets[model] or Bosses.guardians[role] or Bosses.guardians.slammer
end

function Bosses.phaseOf(share: number): number
	return if share < Bosses.Phases[2] then 3 elseif share < Bosses.Phases[1] then 2 else 1
end

-- how far a beam has turned after `seconds`, in radians. Starts gently, so you see which way it goes
function Bosses.beamTurn(seconds: number): number
	local k = math.clamp(seconds / Bosses.Beam.Sweep, 0, 1)
	return math.rad(Bosses.Beam.Arc) * k ^ 1.35
end

return Bosses
