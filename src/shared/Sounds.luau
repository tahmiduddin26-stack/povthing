--!strict
-- Every sound of the game. CLIPS are the uploaded files with the part worth hearing cut out,
-- SLOTS are what the game asks for by name: one clip or several takes of it, pitched and layered.
-- To swap a sound, upload it, add a clip and name it in the slot. No other file changes.

export type Clip = { id: string, from: number, to: number, gain: number } -- seconds, gain evens out how loud the files are
export type Slot = {
	clips: { string }, -- takes, played in turn
	volume: number,
	pitch: { number }, -- lowest, highest
	voices: number, -- most copies at once
	gap: number, -- shortest time between two, in seconds
	layers: { string }?, -- other slots played with it
	flat: boolean?, -- always in the middle (stings and menus)
	length: number?, -- cut the clip after this many seconds of it
}

local function owned(id: number, from: number, to: number, gain: number): Clip
	return { id = `rbxassetid://{id}`, from = from, to = to, gain = gain }
end

local function shipped(file: string, from: number, to: number, gain: number): Clip
	return { id = `rbxasset://sounds/{file}`, from = from, to = to, gain = gain }
end

local Sounds = {}

Sounds.clips = {
	Thud = owned(128433556712956, 0.07, 0.28, 0.95),
	Flight = owned(103741053502132, 0, 2.35, 1.05),
	Note = owned(135225323661459, 0, 0.45, 0.9), -- recorded on G, so climbs stay in tune
	Grow = owned(70624354915786, 0.045, 1.1, 1.3),
	Payoff = owned(96862922459718, 0.03, 2.6, 0.75),
	Streak = owned(129114626631548, 0.2, 0.8, 1.15),
	Frenzy = owned(78309689908216, 0, 3, 0.9),
	Fanfare = owned(105717869752679, 0.09, 1.1, 0.75),
	Upgrade = owned(132086071602338, 0.05, 1, 0.85),
	Sparkle = owned(88876491733278, 0.01, 0.75, 2.2),
	Cheer = owned(127545457765902, 0.01, 1.4, 1.1),
	CoinA = owned(121911827174518, 0.02, 0.28, 1.7),
	CoinB = owned(76884338878717, 0.015, 0.3, 3),
	Slide = owned(132234078755287, 0.4, 0.62, 2.8),
	ClickA = owned(97748890908728, 0, 0.2, 2.8),
	ClickB = owned(122710775713223, 0.055, 0.25, 3.2),
	Water = shipped("impact_water.mp3", 0.06, 1.5, 0.75),
	Wind = shipped("action_falling.ogg", 0, 10, 12), -- ten even seconds, but recorded very low
	Boom = shipped("impact_explosion_03.mp3", 0.04, 1.6, 0.45),
	-- ElevenLabs pack: cut, softened and set to one loudness in assets/sfx/cut, so the gain stays 1
	PopRound = owned(81697377449869, 0, 0.1, 1),
	PopSnap = owned(111157105316760, 0, 0.08, 1),
	PopBite = owned(89668206024654, 0, 0.14, 1),
	PopGoo = owned(76729119906717, 0, 0.12, 1),
	PopCork = owned(110320190064390, 0, 0.1, 1),
	PopJelly = owned(114797974661280, 0, 0.12, 1),
	PopElite = owned(95157917510953, 0, 0.38, 1),
	PopBoss = owned(118297007285566, 0, 1.59, 1),
	GunPopper = owned(114805700932810, 0, 0.12, 1),
	GunScatter = owned(120660167063240, 0, 0.28, 1),
	GunBuzz = owned(92443481860303, 0, 0.2, 1),
	GunRanger = owned(117935740718705, 0, 0.42, 1),
	GunFrostray = owned(96086449892059, 0, 0.38, 1),
	GunBoomtube = owned(91161130688046, 0, 0.48, 1),
	GunZapcoil = owned(82230484889946, 0, 0.36, 1),
	GunStarcannon = owned(94987646300582, 0, 0.42, 1),
	HitA = owned(135503494951672, 0, 0.1, 1),
	HitB = owned(131143994160434, 0, 0.09, 1),
	Crit = owned(121473273510625, 0, 0.12, 1),
	Climbers = owned(128147131321374, 0, 2.62, 1),
	Pounce = owned(126956491928791, 0, 1.15, 1),
	CampWarning = owned(75524835989910, 0, 0.53, 1),
	HookThrow = owned(109728785122262, 0, 0.44, 1),
	HookStick = owned(104340152316523, 0, 0.19, 1),
	HookYank = owned(81274072144713, 0, 0.6, 1),
	GadgetThrow = owned(104261974148663, 0, 0.14, 1),
	GooBombSuck = owned(110458688734842, 0, 1.55, 1),
	Gulp = owned(110458688734842, 1.27, 1.55, 1), -- the end of GooBombSuck, which gathers for a second first
	GooBombBurst = owned(116018023522725, 0, 0.78, 1),
	DecoyInflate = owned(128597623227302, 0, 1.33, 1),
	DecoyPop = owned(120401313077513, 0, 0.23, 1),
	BubbleTrap = owned(79895119467461, 0, 0.27, 1),
	SpringBox = owned(93776618371179, 0, 0.62, 1),
	PartyBall = owned(74498540004665, 0, 1.09, 1),
	RoarElite = owned(107401837268770, 0, 1.25, 1),
	RoarBoss = owned(107647884032352, 0, 2.35, 1),
	Dash = owned(94106828316118, 0, 0.39, 1),
	Jump = owned(129182532413682, 0, 0.4, 1),
	DoubleJump = owned(70548482476748, 0, 0.16, 1),
	Slam = owned(101765624697180, 0, 0.73, 1),
	Cannon = owned(80348834441655, 0, 0.95, 1),
	PlatformCrack = owned(126700526201566, 0, 0.1, 1),
	PlatformSink = owned(88062189930394, 0, 0.8, 1),
	Grab = owned(75102353398096, 0, 0.09, 1),
	Vault = owned(70735848625580, 0, 0.29, 1),
	Step = owned(124089778495981, 0, 0.11, 1),
	WallKick = owned(71410124327008, 0, 0.27, 1),
	Zip = owned(127914222610291, 0, 1.15, 1),
	ZipEnd = owned(127914222610291, 0.8, 1.15, 1), -- only the rush at its end
	Swing = owned(99745230079871, 0, 0.28, 1),
	Hoop = owned(118671560791773, 0, 0.37, 1),
	Draft = owned(139983455040674, 0, 1.33, 1),
	Tumble = owned(134726534592716, 0, 0.66, 1),
	GrindLoop = owned(103630398913776, 0, 0.8, 1),
	Gem = owned(97615815403574, 0, 0.42, 1),
	Coin = owned(120454191492500, 0, 0.5, 1),
	LevelUp = owned(99444487360503, 0, 0.95, 1),
	CardDeal = owned(92146421713673, 0, 0.12, 1),
	CardPick = owned(77987744920407, 0, 0.3, 1),
	Evolve = owned(107884524972320, 0, 0.92, 1),
	SurgeSiren = owned(81684460174726, 0, 2.3, 1),
	SurgeRiser = owned(93886072657755, 0, 3.1, 1),
	Hurt = owned(85872586579845, 0, 0.36, 1),
	LowHealth = owned(109627931636593, 0, 0.41, 1),
	Down = owned(124569729246523, 0, 1.2, 1),
	Revive = owned(129523421493037, 0, 1.09, 1),
	Ultimate = owned(98068945477625, 0, 1.2, 1),
	Victory = owned(114445856139054, 0, 1.6, 1),
	Defeat = owned(135146296861265, 0, 2.4, 1),
	Ice = owned(83416555101991, 0, 0.67, 1),
	Zap = owned(82886293356180, 0, 0.7, 1),
	RocketLaunch = owned(89272248790241, 0, 0.52, 1),
	Explosion = owned(100426972558401, 0, 0.85, 1),
	Goo = owned(115582436052618, 0, 0.43, 1),
	Saw = owned(112208259212799, 0, 0.8, 1),
	BlackHole = owned(98819976507577, 0, 2.35, 1),
	Combo25 = owned(124136982202150, 0, 0.83, 1),
	Combo50 = owned(121435006726587, 0, 1, 1),
	Combo100 = owned(120310316429451, 0, 0.79, 1),
	SkyRush = owned(131820235284489, 0, 1.33, 1),
	PlanetLand = owned(105804965066379, 0, 1.25, 1),
	Portal = owned(102914945042099, 0, 0.56, 1),
	Reveal = owned(122119617621465, 0, 1, 1),
	UiPurchase = owned(117898083271565, 0, 1.05, 1),
	UiOpen = owned(87303815292322, 0, 0.23, 1),
	UiClose = owned(110042084963748, 0, 0.12, 1),
	UiStar = owned(75410406353018, 0, 0.62, 1),
	UiError = owned(107810658631253, 0, 0.6, 1),
	UiTick = owned(93108276506206, 0, 0.11, 1),
	PackWhistle = owned(115656425274251, 0, 0.7, 1),
	PackLand = owned(75869316721381, 0, 0.8, 1),
	PackThump = owned(93335080887601, 0, 0.25, 1),
	PackStrain = owned(125918035128516, 0, 0.5, 1),
	PackBurst = owned(126168048988970, 0, 1.5, 1),
	PackGunRise = owned(119465502671088, 0, 0.8, 1),
	PackFirework = owned(118499009187337, 0, 0.4, 1),
	PackCatch = owned(140554455719242, 0, 0.3, 1),
	PackFanfare = owned(139677897959237, 0, 1.5, 1),
	CountBeat = owned(87902195133003, 0, 0.36, 1), -- drum and marimba on C, so the countdown climbs in tune
	CountGo = owned(81618311954168, 0, 1.05, 1),
	CountCancel = owned(86436388529024, 0, 0.49, 1), -- the beat twice, G down to C
	PowerHealth = owned(70996842745384, 0, 0.62, 1),
	PowerRage = owned(86070176565983, 0, 0.62, 1),
	PowerSpeed = owned(84074491248224, 0, 0.46, 1),
	PowerShield = owned(86356826007871, 0, 0.6, 1),
	PowerMagnet = owned(79106324421998, 0, 0.62, 1),
	PowerBomb = owned(116359471543666, 0, 0.95, 1),
	PowerEnd = owned(81172079181286, 0, 0.5, 1),
} :: { [string]: Clip }

local function slot(
	clips: { string },
	volume: number,
	low: number,
	high: number,
	voices: number,
	gap: number,
	extra: { layers: { string }?, flat: boolean?, length: number? }?
): Slot
	return {
		clips = clips,
		volume = volume,
		pitch = { low, high },
		voices = voices,
		gap = gap,
		layers = extra and extra.layers,
		flat = extra and extra.flat,
		length = extra and extra.length,
	}
end

Sounds.slots = {
	-- guns
	GunPopper = slot({ "GunPopper" }, 0.3, 0.97, 1.05, 3, 0.05),
	GunScatter = slot({ "GunScatter" }, 0.36, 0.96, 1.04, 2, 0.08),
	GunBuzz = slot({ "GunBuzz" }, 0.17, 0.97, 1.06, 4, 0.07, { length = 0.12 }),
	GunRanger = slot({ "GunRanger" }, 0.38, 0.97, 1.04, 2, 0.1),
	GunFrostray = slot({ "GunFrostray" }, 0.18, 0.96, 1.05, 3, 0.09, { length = 0.26 }),
	GunBoomtube = slot({ "GunBoomtube" }, 0.44, 0.96, 1.03, 2, 0.1),
	GunZapcoil = slot({ "GunZapcoil" }, 0.28, 0.96, 1.06, 3, 0.08),
	GunStarcannon = slot({ "GunStarcannon" }, 0.32, 0.97, 1.05, 3, 0.08),

	-- hits and pops
	Hit = slot({ "HitA", "HitB" }, 0.13, 0.95, 1.1, 4, 0.045),
	Crit = slot({ "Crit" }, 0.3, 0.98, 1.05, 3, 0.06),
	CritTing = slot({ "CoinA" }, 0.14, 1.9, 2.1, 2, 0.08, { length = 0.16 }),
	PopRound = slot({ "PopRound", "PopJelly" }, 0.56, 0.97, 1.05, 6, 0.03),
	PopSnap = slot({ "PopSnap", "PopCork" }, 0.5, 0.96, 1.05, 6, 0.03),
	PopBite = slot({ "PopBite" }, 0.5, 0.96, 1.06, 4, 0.03),
	PopGoo = slot({ "PopGoo" }, 0.54, 0.97, 1.06, 4, 0.03),
	PopNote = slot({ "Note" }, 0.17, 1, 1, 6, 0.045, { length = 0.38 }),
	PopElite = slot({ "PopElite" }, 0.75, 0.97, 1.02, 2, 0.1, { layers = { "Fanfare" } }),
	PopBoss = slot({ "PopBoss" }, 0.88, 1, 1, 1, 0.5, { layers = { "BossPayoff" }, flat = true }),
	BossPayoff = slot({ "Payoff" }, 0.7, 1, 1, 1, 0.5, { flat = true }),
	Fanfare = slot({ "Streak" }, 0.4, 1, 1, 1, 0.3, { flat = true }),
	GooBig = slot({ "Water" }, 0.6, 0.72, 0.8, 2, 0.1, { length = 0.8 }),
	BoomBig = slot({ "Boom" }, 0.65, 0.8, 0.85, 1, 0.2),
	RoarElite = slot({ "RoarElite" }, 0.55, 0.97, 1.03, 1, 0.5, { flat = true }),
	RoarBoss = slot({ "RoarBoss" }, 0.8, 1, 1, 1, 0.5, { flat = true }),

	-- monsters coming up at you
	Climbers = slot({ "Climbers" }, 0.5, 0.97, 1.05, 2, 0.6),
	Pounce = slot({ "Pounce" }, 0.55, 0.97, 1.05, 1, 1),
	CampWarning = slot({ "CampWarning" }, 0.6, 1, 1, 1, 1, { flat = true }),

	-- moving
	Dash = slot({ "Dash" }, 0.4, 0.97, 1.05, 2, 0.1),
	Jump = slot({ "Jump" }, 0.3, 0.97, 1.05, 2, 0.08),
	DoubleJump = slot({ "DoubleJump" }, 0.38, 0.98, 1.05, 2, 0.08),
	Land = slot({ "Thud" }, 0.2, 0.8, 0.95, 2, 0.12),
	Slam = slot({ "Slam" }, 0.8, 0.96, 1.02, 2, 0.12),
	Bounce = slot({ "Grow" }, 0.5, 1.75, 1.95, 2, 0.12, { length = 0.6 }),
	Cannon = slot({ "Cannon" }, 0.72, 0.98, 1.02, 2, 0.15),
	SkyRush = slot({ "SkyRush" }, 0.55, 1, 1, 1, 0.5, { flat = true }),
	PlanetLand = slot({ "PlanetLand" }, 0.85, 1, 1, 1, 0.5),
	Portal = slot({ "Portal" }, 0.55, 1, 1, 1, 1, { flat = true }),
	PlatformCrack = slot({ "PlatformCrack" }, 0.32, 0.9, 1.05, 4, 0.06),
	PlatformSink = slot({ "PlatformSink" }, 0.38, 0.95, 1.05, 3, 0.12),

	-- parkour
	Grab = slot({ "Grab" }, 0.34, 0.95, 1.05, 2, 0.08),
	Step = slot({ "Step" }, 0.2, 0.95, 1.1, 3, 0.06),
	WallKick = slot({ "WallKick" }, 0.45, 0.97, 1.05, 2, 0.08),
	Swing = slot({ "Swing" }, 0.36, 0.96, 1.04, 2, 0.1),
	Hoop = slot({ "Hoop" }, 0.42, 1, 1, 2, 0.1),
	Draft = slot({ "Draft" }, 0.28, 0.97, 1.03, 1, 0.5),
	GeyserBurst = slot({ "Cannon" }, 0.3, 1.25, 1.4, 2, 0.2),
	Tumble = slot({ "Tumble" }, 0.36, 0.97, 1.05, 2, 0.1),
	Vault = slot({ "Vault" }, 0.32, 0.96, 1.06, 2, 0.08),
	Zip = slot({ "Zip" }, 0.36, 0.98, 1.02, 1, 0.3),
	RailOn = slot({ "Grab" }, 0.36, 1.1, 1.2, 2, 0.1),
	GrindLoop = slot({ "GrindLoop" }, 0.2, 1, 1, 1, 0, { flat = true }), -- runs as long as you slide, see ride() in client/Sound
	Skid = slot({ "Slide" }, 0.2, 0.7, 0.8, 1, 0.2),
	Flow = slot({ "Note" }, 0.3, 1, 1, 3, 0.05, { flat = true }),

	-- loot and progress
	Gem = slot({ "Gem" }, 0.2, 0.72, 0.72, 5, 0.045, { flat = true }),
	Coin = slot({ "Coin" }, 0.28, 0.98, 1.04, 4, 0.05, { flat = true }),
	LevelUp = slot({ "LevelUp" }, 0.62, 1, 1, 1, 0.4, { flat = true }),
	CardDeal = slot({ "CardDeal" }, 0.38, 1, 1.08, 3, 0.05, { flat = true }),
	CardPick = slot({ "CardPick" }, 0.5, 1, 1, 1, 0.2, { flat = true }),
	Evolve = slot({ "Evolve" }, 0.78, 1, 1, 1, 0.5, { flat = true }),
	Shimmer = slot({ "Sparkle" }, 0.35, 0.95, 1.05, 2, 0.1, { flat = true }),
	Milestone = slot({ "Combo50" }, 0.55, 1, 1, 2, 0.3, { flat = true }),
	Combo25 = slot({ "Combo25" }, 0.5, 1, 1, 1, 0.3, { flat = true }),
	Combo50 = slot({ "Combo50" }, 0.6, 1, 1, 1, 0.3, { flat = true }),
	Combo100 = slot({ "Combo100" }, 0.72, 1, 1, 1, 0.3, { flat = true }),
	Reveal = slot({ "Reveal" }, 0.68, 1, 1, 1, 0.3, { flat = true }),
	Heal = slot({ "Sparkle" }, 0.24, 1.25, 1.35, 1, 0.4, { flat = true }),

	-- what lies around on the map: Power + its kind, from Bus "PowerTaken"
	PowerSpawn = slot({ "Sparkle" }, 0.14, 1.1, 1.2, 2, 0.15, { length = 0.5 }),
	PowerHealth = slot({ "PowerHealth" }, 0.55, 0.84, 0.86, 2, 0.1), -- lower than recorded: warmer
	PowerRage = slot({ "PowerRage" }, 0.58, 0.98, 1.02, 2, 0.1),
	PowerSpeed = slot({ "PowerSpeed" }, 0.52, 0.98, 1.04, 2, 0.1),
	PowerShield = slot({ "PowerShield" }, 0.52, 0.98, 1.02, 2, 0.1),
	PowerMagnet = slot({ "PowerMagnet" }, 0.52, 0.98, 1.02, 2, 0.1),
	PowerBomb = slot({ "PowerBomb" }, 0.8, 0.97, 1.02, 2, 0.1),
	PowerEnd = slot({ "PowerEnd" }, 0.34, 1, 1, 2, 0.15, { flat = true }),

	-- the ride between two sectors (client/TripSound), with many of the others
	TripWind = slot({ "Wind" }, 0.55, 1, 1, 1, 0, { flat = true }), -- both go on, see Sound.bed
	TripPull = slot({ "BlackHole" }, 0.26, 1, 1, 1, 0, { flat = true }),
	TripRing = slot({ "Note" }, 0.34, 1, 1, 5, 0, { flat = true }),
	TripPass = slot({ "Swing" }, 0.3, 0.8, 0.95, 3, 0.08),
	TripZip = slot({ "ZipEnd" }, 0.6, 0.98, 1.02, 2, 0.1, { flat = true }),
	Gulp = slot({ "Gulp" }, 0.7, 0.97, 1.03, 2, 0.1, { flat = true }),
	TripLand = slot({ "PlanetLand" }, 0.5, 1.05, 1.05, 1, 0.3, { layers = { "Shimmer" }, flat = true }),

	-- the countdown to a flight (Sounds.count), and the last seconds of an open gate
	CountBeat = slot({ "CountBeat" }, 0.62, 1, 1, 3, 0.05, { flat = true }),
	CountGo = slot({ "CountGo" }, 0.85, 1, 1, 1, 0.5, { flat = true }),
	CountCancel = slot({ "CountCancel" }, 0.42, 1, 1, 1, 0.3, { flat = true }),
	GateTick = slot({ "UiTick" }, 0.24, 1, 1, 1, 0.3, { flat = true }),

	-- alarms and big moments
	SurgeSiren = slot({ "SurgeSiren" }, 0.42, 1, 1, 1, 2, { flat = true }),
	SurgeRiser = slot({ "SurgeRiser" }, 0.62, 0.89, 0.89, 1, 2, { flat = true }),
	SurgeStart = slot({ "Frenzy" }, 0.6, 1, 1, 1, 2, { layers = { "BoomBig" }, flat = true }),
	SurgeEnd = slot({ "Fanfare" }, 0.5, 1, 1, 1, 2, { flat = true }),
	Hurt = slot({ "Hurt" }, 0.58, 0.96, 1.04, 2, 0.15, { flat = true }),
	LowHealth = slot({ "LowHealth" }, 0.42, 1, 1, 2, 0.2, { flat = true }),
	Down = slot({ "Down" }, 0.6, 1, 1, 1, 0.5, { flat = true }),
	Revive = slot({ "Revive" }, 0.58, 1, 1, 1, 0.5, { flat = true }),
	UltReady = slot({ "Upgrade" }, 0.4, 1.2, 1.2, 1, 1, { flat = true }),
	Ultimate = slot({ "Ultimate" }, 0.85, 1, 1, 2, 0.3, { layers = { "BoomBig" } }),
	BigTell = slot({ "CoinB" }, 0.3, 1.9, 1.9, 2, 0.1),
	UltGather = slot({ "Grow" }, 0.55, 1.7, 1.7, 2, 0.1, { length = 0.5 }), -- rises, and is over before the hold
	DinnerBell = slot({ "Note" }, 0.75, 1.5, 1.5, 2, 0.1, { layers = { "CritTing" } }),
	Claw = slot({ "Flight" }, 0.6, 1.1, 1.2, 2, 0.1, { layers = { "RoarElite" }, length = 0.5 }),
	BossGather = slot({ "Grow" }, 0.7, 1.05, 1.05, 1, 0.5, { flat = true, length = 0.92 }),
	BossPop = slot({ "PopRound" }, 0.5, 1, 1, 4, 0.03, { layers = { "PopGoo" } }),
	BossFalling = slot({ "Flight" }, 0.5, 0.95, 0.95, 1, 0.5, { flat = true, length = 0.8 }),
	BossLand = slot({ "PlanetLand" }, 0.9, 0.86, 0.88, 1, 0.3, { layers = { "BoomBig" } }),
	Victory = slot({ "Victory" }, 0.82, 1, 1, 1, 2, { layers = { "Cheer" }, flat = true }),
	Cheer = slot({ "Cheer" }, 0.45, 1, 1, 1, 1, { flat = true }),

	-- the pack show (client/PackShow), hooked to its beats in client/Sound
	PackWhistle = slot({ "PackWhistle" }, 0.45, 1, 1, 1, 0.3, { flat = true }),
	PackLand = slot({ "PackLand" }, 0.85, 1, 1, 1, 0.3, { layers = { "BoomBig" }, flat = true }),
	PackThump = slot({ "PackThump" }, 0.6, 1, 1, 3, 0.05, { flat = true }),
	PackStrain = slot({ "PackStrain" }, 0.6, 1, 1, 1, 0.3, { flat = true }), -- over exactly when the hold begins
	PackBurst = slot({ "PackBurst" }, 0.9, 1, 1, 1, 0.3, { layers = { "BoomBig" }, flat = true }),
	PackGunRise = slot({ "PackGunRise" }, 0.45, 1, 1, 1, 0.3, { flat = true }),
	PackFirework = slot({ "PackFirework" }, 0.42, 1, 1, 5, 0.03, { flat = true }),
	PackCatch = slot({ "PackCatch" }, 0.6, 1, 1, 1, 0.3, { flat = true }),
	PackFanfare = slot({ "PackFanfare" }, 0.75, 1, 1, 1, 0.5, { flat = true }),
	Defeat = slot({ "Defeat" }, 0.65, 1, 1, 1, 2, { flat = true }),

	-- abilities, asked for by the run code
	Ice = slot({ "Ice" }, 0.36, 0.96, 1.05, 3, 0.08),
	Zap = slot({ "Zap" }, 0.38, 0.96, 1.06, 4, 0.06, { length = 0.5 }),
	RocketLaunch = slot({ "RocketLaunch" }, 0.3, 0.97, 1.06, 3, 0.07),
	Explosion = slot({ "Explosion" }, 0.45, 0.95, 1.06, 4, 0.06),
	Goo = slot({ "Goo" }, 0.38, 0.96, 1.06, 3, 0.08),
	Saw = slot({ "Saw" }, 0.14, 0.97, 1.04, 2, 0.12, { length = 0.5 }),
	BlackHole = slot({ "BlackHole" }, 0.48, 1, 1, 2, 0.3),

	-- skill buttons

	-- hook and gadgets
	HookThrow = slot({ "HookThrow" }, 0.5, 0.97, 1.04, 2, 0.1),
	HookStick = slot({ "HookStick" }, 0.5, 0.97, 1.04, 2, 0.1),
	HookYank = slot({ "HookYank" }, 0.5, 0.97, 1.04, 2, 0.1),
	GadgetThrow = slot({ "GadgetThrow" }, 0.42, 0.97, 1.05, 3, 0.08),
	GooBombSuck = slot({ "GooBombSuck" }, 0.5, 1, 1, 2, 0.2),
	GooBombBurst = slot({ "GooBombBurst" }, 0.78, 0.97, 1.03, 2, 0.12),
	DecoyInflate = slot({ "DecoyInflate" }, 0.42, 1, 1, 2, 0.2),
	DecoyPop = slot({ "DecoyPop" }, 0.62, 0.97, 1.04, 2, 0.1),
	BubbleTrap = slot({ "BubbleTrap" }, 0.5, 0.96, 1.06, 3, 0.08),
	SpringBox = slot({ "SpringBox" }, 0.55, 0.97, 1.04, 2, 0.1),
	PartyBall = slot({ "PartyBall" }, 0.62, 1, 1, 2, 0.2),

	-- menus (UiSound names map here)
	UiClick = slot({ "ClickA" }, 0.3, 1, 1.05, 3, 0.03, { flat = true }),
	UiHover = slot({ "ClickB" }, 0.09, 1.5, 1.6, 2, 0.05, { flat = true }),
	UiError = slot({ "UiError" }, 0.42, 1, 1, 1, 0.15, { flat = true }),
	UiOpen = slot({ "UiOpen" }, 0.36, 1, 1.04, 2, 0.06, { flat = true }),
	UiClose = slot({ "UiClose" }, 0.34, 1, 1.04, 2, 0.06, { flat = true }),
	UiTab = slot({ "ClickB" }, 0.28, 1.1, 1.15, 2, 0.04, { flat = true }),
	UiPurchase = slot({ "UiPurchase" }, 0.58, 1, 1, 1, 0.15, { flat = true }),
	UiStar = slot({ "UiStar" }, 0.42, 1, 1, 3, 0.08, { flat = true }),
	UiTick = slot({ "UiTick" }, 0.18, 1, 1.05, 3, 0.03, { flat = true }),
} :: { [string]: Slot }

-- names used by Bus "UiSound"
Sounds.ui = {
	Click = "UiClick",
	Hover = "UiHover",
	Error = "UiError",
	Open = "UiOpen",
	Close = "UiClose",
	Tab = "UiTab",
	Card = "CardDeal",
	CardPick = "CardPick",
	Purchase = "UiPurchase",
	Coins = "Coin",
	LevelUp = "LevelUp",
	Star = "UiStar",
	Tick = "UiTick",
	GateRise = "PackThump",
	GateOpen = "Reveal",
} :: { [string]: string }

-- 5, 4, 3, 2, 1 before a flight, by the seconds left. Longer countdowns are silent until then
Sounds.count = {
	steps = { 12, 9, 7, 4, 0 }, -- semitones above the first beat
	loud = { 1, 0.92, 0.84, 0.77, 0.7 },
	double = 2, -- from here on a light hit follows every beat
	doubleAfter = 0.5,
	doubleLoud = 0.4,
	duckFrom = 3, -- the music steps back from here on
	gate = 3, -- so many seconds tick before a gate closes
}

Sounds.powerFar = 0.4 -- how loud a power-up is that somebody else took

-- client/Music plays them. Files and ids: assets/music
Sounds.music = {
	volume = 0.2, -- in the hub
	hubSpeed = 0.9, -- the hub is for strolling: its tracks play a little slower, and lower, than recorded
	fightVolume = 0.17, -- the fight tracks are dense, so they sit a little lower under the effects
	hub = { "rbxassetid://79222705141789", "rbxassetid://138726365241906" },
	battle = {
		"rbxassetid://109340218059820", -- breakbeat
		"rbxassetid://125614298958399", -- rock and brass
		"rbxassetid://72971100873421", -- drum and bass
		"rbxassetid://106262947232595", -- chiptune hardcore
		"rbxassetid://132332613298928", -- taiko
		"rbxassetid://86523174433549", -- funk chase
	},
	boss = {
		"rbxassetid://123316773537554", -- metal and orchestra
		"rbxassetid://89263153794552", -- heavy bass
	},
	overdrive = "rbxassetid://93792723406560",
}

return Sounds
