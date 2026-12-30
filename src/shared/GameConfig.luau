--!strict
-- Every tunable number that is not a list of monsters, weapons or levels.
-- Server and client both read it, so they can't drift apart.

local GameConfig = {
	GameName = "THE FLOOR IS MONSTERS!",
	DataStoreName = "FloorIsMonsters_v1",
	AdminIds = {} :: { number }, -- group owners and Studio are admins without being listed
	MaxParty = 4,

	-- Roblox badges by what earns them (server/Badges), 0 = not made yet
	Badges = {
		FirstRun = 3363697376796557,
		FirstWin = 1798951747725792,
		FirstBoss = 2492027458358234,
		Planet10 = 1925387203814197,
		SevenDays = 4394156962356984,
		Kills1000 = 1849461555810240,
		Kills10000 = 155798311443524,
		Planet5 = 1289171723431216,
		Planet25 = 2011884213843727,
		FiveGuns = 3850068289599985,
	} :: { [string]: number },

	-- INVITE FRIENDS (server/InviteService): this many new players, each this long in the game, pay for this hero
	Invite = { Friends = 5, Minutes = 10, Hero = "HeroVolt" },

	-- the notification about the next daily reward (server/Reminders). Empty MessageId = no notifications, no REMIND ME button
	Reminder = { MessageId = "", Secret = "NOTIFY_KEY" },

	-- what a planet asks for next to your power (needed / yours), see shared/Power. Up to Safe = ready, up to Tough = tough,
	-- up to Cap = not safe, over Cap = too dangerous: nobody can start it. A party counts its strongest member
	Danger = { Safe = 1, Tough = 2, Cap = 3 },

	-- Planets that play with the stick and JUMP only: big rocks that are climbed by running into them (shared/Layouts/Big),
	-- swings, HOOK and GADGET go off by themselves (client/Game/Autopilot), DASH/SLAM and ULT are pressed by hand, a lower camera (client/Game/CameraRig)
	Flow = {
		Planets = table.create(50, true) :: { [number]: boolean }, -- index in Worlds.list: all of them
		-- health of the regular monsters: with less they die before they are up a rock. The first two planets need more of it, there guns are
		-- strong for what comes
		Health = { First = 1.4, Later = 1.15 },
		Fade = 0.78, -- how clear a rock between the camera and the hero gets
		Chest = { Coins = 6, Level = 0.25, Near = 5, High = 4 }, -- on top of the rocks: for everybody, and this share of a level
		-- client/Game/Autopilot. Studs, seconds, studs per second, monsters
		Auto = {
			Think = 0.15,
			SwingUnder = 8, -- studs to the side of a swing: running under it is enough
			SwingAir = 13, -- the same in the air
			SwingLeast = 0.35,
			SwingRise = 16, -- lets go once it goes up this fast
			SwingMost = 2.6, -- well before the rope slips
			GadgetReach = 30,
			GadgetMany = 6,
			HookFew = 4, -- monsters near that make the pull worth it
			HookFall = -24,
			HookHigh = 22,
		},
		-- instead of the numbers in Camera. Lower for the gate and for the boss, and `Toward` them by this share of the way
		Camera = {
			-- low and close with a wide lens: rocks, monsters and the horizon stand up in the picture. It sees as far behind the hero as a high one
			Pitch = 26,
			Distance = 39,
			Fov = 62,
			Upright = 38,
			Across = 44, -- upright: studs from side to side
			-- it turns after the hero. Follow = share of the angle per second, Most = degrees per second,
			-- Running = studs per second from which on, Back = degrees: who runs towards the camera is not followed.
			-- Calm = degrees it may be off, so it does not swing with every step. The boss and the open gate go first: it keeps them in
			-- sight by itself, within Seen degrees of the middle, unless they are nearer than Close studs
			Turn = {
				Follow = 0.9,
				Most = 30,
				Sideways = 0.3, -- this share of it for who runs to the side
				Calm = 12,
				Seen = 26,
				Ease = 0.22, -- seconds it takes to get up to a turning speed, and to stop
				Steady = 1.2, -- per second: how fast a standing hero's shooting side counts
				Seek = 42,
				Close = 14,
				Aside = 40, -- a standing hero: degrees from the middle to what the gun shoots at
				Ride = 110,
				Running = 9,
				Back = 125,
				Hands = 1.6,
				Mouse = 0.32,
				Touch = 0.42,
				Stick = 140,
			},
			Flattest = 15, -- never lower than this, with everything added
			Blend = 1.8,
			Gate = { Pitch = 23, Upright = 35, Far = 1.1, Toward = 0.15, Most = 6 },
			Boss = { Pitch = 22, Upright = 33, Far = 1.05, Toward = 0.25, Most = 9 },
			-- when they are on this side of the hero, from `From` studs on and full after `Over` more: nearer to them, farther away, steeper by this share
			Near = { From = 12, Over = 40, Toward = 0.35, Most = 16, Far = 0.25, Steeper = 0.4 },
		},
	},

	-- Movement, for the hub and for runs
	Player = {
		WalkSpeed = 25,
		JumpHeight = 10,
		AirJumps = 1,
		AirJumpSpeed = 58,
		Gravity = 165,
		DashSpeed = 95,
		DashTime = 0.17,
		DashCooldown = 1.6,
		DashSafe = 0.8, -- seconds in which nothing hurts after a dash began
		DashSafeEvery = 1.4, -- and not more often than this, so dash after dash in overdrive is no shield
		SlamSpeed = 170,
		SlamMinHeight = 5, -- studs above the floor before the button turns from DASH into SLAM
		SlamKeepHeight = 1.5, -- and it stays SLAM until this low, so one jump leaves time to reach the button
		SlamCooldown = 1.2,
		SlamSafe = 0.8, -- seconds in which nothing hurts after a slam hit the ground
		SlamSafeEvery = 1.1, -- and not more often than this
		SlamLongest = 1, -- a slam that has not landed by then got caught on something
		-- the way out for a hero who is caught between things: pushes the stick, gets nowhere (client/Game/Movement)
		StuckMove = 1.5, -- studs, moving less than this is getting nowhere
		StuckHop = 0.7, -- seconds, then a hop towards the nearest free spot
		StuckPlace = 1.8, -- seconds, then put there
		StuckReach = 9, -- the farthest such a spot may be
		StuckRise = 14, -- and the highest above the feet
		MaxHp = 100,
		HurtCooldown = 0.75, -- seconds of safety after a hit
		-- a horde only gets so much of your health in one go (server/Guard)
		Guard = {
			Most = 0.3, -- part of your health, then you are safe for a moment
			Time = 2, -- seconds
			Forget = 4, -- seconds without a hit until it starts from nothing again
		},
		HighGround = 1.25, -- damage multiplier while standing 6+ studs up
		HighGroundHeight = 6,
		Magnet = 13,
		ReviveTime = 2, -- a teammate standing close
		ReviveFade = 0.25, -- nobody in the circle: what was done goes back this much slower than it came
		ReviveRange = 9,
		ReviveLate = 1.5, -- studs more on the server: it sees everybody a little late
		ReviveCalm = 0.2, -- while somebody helps, monsters walk and get ready for their next attack at this share of their speed
		ReviveCalmIn = 0.25, -- seconds until they are that slow, and as long until they are not any more
		ShelterSpeed = 40, -- studs per second: a bubble as wide as ReviveRange grows round who goes down and pushes every monster out
		ShelterTime = 0.5, -- seconds it gets for that before the world stops because nobody stands
		ReviveSafe = 2.5, -- seconds in which nothing hurts who got back up
		HelperSafe = 1, -- and who helped. While they help nothing hurts them either
		ReviveBlast = 18, -- studs: getting back up blows up the small monsters this close
	},

	Camera = {
		Pitch = 57, -- degrees down
		Distance = 74,
		Fov = 40,
		Lead = 5, -- looks a little ahead of the way you move
		Smooth = 9,
		Down = { Near = 0.5, Lift = 3 }, -- while my hero is down: how much of the usual distance is left, and studs up the picture, away from the revive card
		-- the hub is walked in third person, with Roblox's own camera. HubPitch and HubDistance stay for the shows up there
		Walk = { Distance = 30, Pitch = 16, Min = 14, Max = 50, Fov = 70 },
		HubPitch = 38,
		HubDistance = 52,
		Upright = { Across = 56, Pitch = 68, HubAcross = 40, HubPitch = 46 }, -- a phone held upright: studs from side to side
	},

	Arena = {
		Tiles = 8, -- 8 x 8 tiles of 32 studs
		TileSize = 32,
		BossTileSize = 26, -- the final monster fights in a smaller arena. The walls are 16 long, so 8 * this has to be a multiple of 16
		Spacing = 1500, -- between two arenas on the X axis
		OriginZ = 6000,
		OriginY = 200,
	},

	-- Platforms hold you for a moment, then they sink. That is the whole game.
	Platform = {
		HoldTime = 4.5, -- after the first touch
		SurgeHoldTime = 3.2,
		CrumbleHoldTime = 1.6,
		TowerHoldTime = 8,
		SinkTime = 0.55,
		DownTime = 5,
		RiseTime = 0.8,
		BounceSpeed = 105,
		CannonSpeed = 120,
		MoverTime = 7, -- seconds for one full trip there and back
		SlabHoldTime = 6, -- big slabs
		LiftTime = 8, -- seconds up and down again
		OrbitSpeed = 9, -- studs per second on the circle
		WheelSpeed = 7, -- the same on a ferris wheel
		BeatTime = 4.2, -- seconds a metronome swings there and back
	},

	-- between two sectors: a gate opens, the crew walks in and comes out somewhere else on the planet
	Gate = {
		Opens = 5.4, -- seconds after the last monster is gone: the heroes cheer (client/Cheer), the boss shows itself (client/Game/BossTease) and the gate has risen
		Time = 30, -- then everybody goes, wherever they stand
		Rest = 10, -- the same after the first one went in
		Reach = 7, -- studs from its middle
		TripTime = 18, -- longest wait for slow devices
		Room = 7, -- clear floor around both
		View = 28, -- and in front of them, where the camera looks from
		Exit = { x = 0, z = 12 }, -- in the new area, right behind the place where heroes land
	},
	-- joining a run that is going (server/Joins)
	Join = {
		Open = false, -- off: PLAY is always solo, a crew only starts from the friend pads. Nothing offers JOIN then
		StarShare = 0.5, -- of the planet: who came later wins no stars, the planet does not count as beaten and the win pays by this share
		Drop = 28, -- studs the newcomer falls in from
		Ahead = 7, -- studs in front of the crew
		Radius = 18, -- the landing throws monsters this far away
		Safe = 3, -- seconds nothing hurts after landing
		WaitingAfter = 2, -- seconds the crew waits before it hears who for
	},
	Run = {
		TickRate = 20, -- server enemy steps per second
		SnapshotRate = 10,
		MaxShots = 16, -- shots of monsters in the air at once, per player they are meant for. Final monsters have their own patterns
		MaxEnemies = 130, -- for each player
		MaxEnemiesSurge = 170, -- for each player
		MaxEnemiesEver = 340, -- what phones and the network can take, two players in a surge
		Length = 240, -- seconds until the final monster arrives
		FirstRunLength = 130, -- level 1-1 for a brand new player
		SurgeWarning = 3.5,
		SurgeTime = 15,
		SurgeSpawn = 2.6, -- spawn rate multiplier
		SpawnRing = { 58, 78 }, -- studs from a player, just off screen
		DamageScale = { 0.45, 0.6, 0.65, 1 }, -- damage taken alone: first run ever, then levels 1, 2 and 3. Later levels hit in full
		DamageScaleCrew = { 0.55, 0.85, 1, 1 }, -- the same with friends
		HpPerMinute = 0.3,
		HpPerExtraPlayer = 0.85, -- elites and bosses
		CrewHp = 0.25, -- everybody else, for each extra player
		CrewDamage = 0.12, -- monsters hit so much harder for each extra player
		SpawnPerExtraPlayer = 1, -- two players meet twice as many monsters
		CardTime = 10.5, -- seconds to choose, then a random one is picked for you
		CardGap = 10, -- seconds of fighting between two card breaks
		LevelsPerSector = 3, -- then the experience waits for the next sector. Never two levels at once
		CardCount = 3,
		MaxAbilities = 5,
		MaxPassives = 5,
		MaxGunCards = 3,
		MaxCardLevel = 5,
		Rerolls = 1,
		FreeRevives = 1,
		FallTime = 9, -- the whole crew is down: seconds to use a revive before the run is lost
		WipeTime = 1.6, -- the same when nobody has one left
		UltKills = 45, -- kills to fill the ultimate
	},

	-- The first planet is a show: far more monsters than anywhere else, and weak ones. One entry per sector, the final monster stays as it is.
	-- many: times as many, and they come that much faster. hp: part of their usual health. most: never more health than this
	-- (the first gun hits for 10, so below that every hit kills). hurt: part of the usual damage they do.
	-- shots: so many of theirs in the air at once, where it is not Run.MaxShots.
	-- floor: health never drops below this part of all of it, so nobody can go down there. 0 = they can
	Swarm = {
		{ many = 2.5, hp = 1, most = 8, hurt = 0.3, floor = 0.25, shots = 7 },
		{ many = 1.5, hp = 0.6, most = math.huge, hurt = 0.6, floor = 0.25 },
		{ many = 1.5, hp = 0.6, most = math.huge, hurt = 0.6, floor = 0 },
		{ many = 1.5, hp = 0.6, most = math.huge, hurt = 0.6, floor = 0 },
	} :: { { many: number, hp: number, most: number, hurt: number, floor: number, shots: number? } },
	ShortBoss = 0.8, -- health of the final monster on a short planet (Sectors.Short): they come with fewer cards

	-- the training before the very first fight (server/School, client/Coach)
	School = {
		Done = 6, -- profile.tutorial from then on
		Longest = 240, -- seconds, then the fight begins anyway
		Speed = 0.6, -- monsters are this slow
		Hp = 8, -- one hit of the first gun
		Row = 18, -- so many stand in one ring, the others in the next one behind it
		RowGap = 6, -- studs
		Steps = { "Film", "Move", "Shoot", "Jump", "Done" }, -- the funnel "Tutorial" in the statistics
		-- count: monsters that come at once, ring: studs around the hero, keep: never fewer than this while it is
		-- taught, spare: how many may come after the first ones, gems: how many of them drop a bigger crystal
		Lessons = {
			Shoot = { count = 45, ring = 26, keep = 0, spare = 0, gems = 3 },
			Slam = { count = 18, ring = 20, keep = 12, spare = 60, gems = 0 },
			Ult = { count = 45, ring = 26, keep = 25, spare = 60, gems = 0 },
		} :: { [string]: { count: number, ring: number, keep: number, spare: number, gems: number } },
	},

	-- what guns shoot at (client/Game/Arsenal): the closest monster, but a boss in range comes first
	Aim = {
		Beside = 5, -- studs between bodies: a monster this close is shot before the boss
	},

	-- who monsters run after when more than one player stands (server/Horde). Alone nothing of this matters
	Crowd = {
		Pull = 0.3, -- how much a player with many monsters behind them puts off the next one, 0 = only distance counts
		Most = 2.5, -- times their fair share, more does not count
		Stay = 0.8, -- the player it already runs after seems this much closer, so a horde does not flicker between two
		Close = 12, -- studs: right beside somebody it always bites them
		Turn = 7, -- seconds an elite or boss stays after one player, then it is the next one's turn
		Met = 30, -- studs: the turn begins this close
		Walk = 20, -- seconds at most to get there
		Clear = 46, -- studs no group appears within of ANY player
	},

	-- Hordes with a mind of their own (server/Lairs): asleep around a chest, marching past, or running off with the coins
	Lairs = {
		Dens = 2, -- at the same time, planet 1 has one
		FirstDen = 12, -- run clock
		DenGap = 6,
		DenEvery = 28, -- seconds after one was beaten
		DenSize = { 8, 16 },
		DenHp = 1.3,
		DenRadius = 9,
		WakeNear = 13, -- studs from a sleeper
		WakeTime = 0.6,
		AngrySpeed = 1.2,
		Away = 48, -- never appears closer than this to a player
		Apart = 60,
		PatrolFrom = 2, -- planet
		FirstPatrol = 35,
		PatrolEvery = 45,
		PatrolSize = { 8, 14 },
		PatrolSpeed = 9,
		PatrolSees = 17,
		ThiefFrom = 2,
		ThiefTimes = { 0.35, 0.72 }, -- part of the run
		ThiefTime = 18,
		ThiefAt = 30,
		ThiefSpeed = 21, -- you walk 25
		ThiefHp = 6,
		Coins = { den = 14, patrol = 6, thief = 25 } :: { [string]: number },
	},

	-- Monsters pile up against platforms and climb to you (server/Climb). Pairs = first planet, last planet.
	Climb = {
		StartDelay = { 2.6, 2.0 }, -- seconds you stay up before a pile starts
		LayersPerSecond = { 0.85, 2.1 }, -- how fast a pile grows, more with a big crowd
		Speed = { 6.5, 11 }, -- studs per second up the pile. Elites 0.45 of it, tanks 0.7
		Share = { 0.6, 0.85 }, -- part of the crowd that becomes the pile, the others go up over it
		ShareHot = 0.3, -- more of them the longer somebody stays up there
		MaxPile = { 40, 120 }, -- monsters in one pile
		SpillGap = { 0.8, 0.25 }, -- seconds between two monsters coming over the edge
		Curve = 0.7, -- below 1: gets harder early on
		Range = 48, -- monsters this close join
		SecondMound = 80, -- a crowd this big builds on two sides
		TopSpace = 14, -- square studs of platform per monster up there
		TopLeast = 4, -- but this many fit anywhere, on top of a wall too
		Layer = 1.9, -- height one monster adds
		Width = 2.7, -- room along the wall and away from it
		Depth = 2.3,
		Reach = 2.4, -- the last bit it pulls itself up
		VaultTime = 0.45,
		Forget = 0.9, -- seconds in the air before the pile falls apart
		Grip = 26, -- a harder push than this throws climbers off
		FallDamage = 0.35, -- part of its health for ten studs, never kills
		Setback = 0.35, -- layers a pile loses for every monster that falls because one below it died
		Stun = 0.7, -- seconds on its back
	},

	-- rocks that break, see shared/Brittle. Wear goes from 0 to 1
	Brittle = {
		Least = 3, -- on one map, but for the arena of the boss
		Most = 4,
		Tries = 200, -- to find room for one more
		Far = 100, -- studs from the middle
		Middle = 52, -- and no closer than this
		Gap = 6, -- room all round it
		Half = { 7, 11 },
		Top = { 6.5, 10.5 },
		Stages = 3, -- how often it cracks before it goes
		Stand = 13, -- seconds a hero can stand on it
		Rest = 0.6, -- seconds between two hits that count, whole packs land at once. A boss always counts
		Gentle = 1.6, -- and it takes this much more in the first two sectors of planet 1
		Mend = 0.02, -- wear forgotten per second while nobody is on it
		Bolt = 0.05, -- one shot
		Big = 0.1, -- a shot of an elite or a boss
		Blast = 0.05, -- a monster lands or slams next to it
		Boss = 0.34, -- a boss does
		Last = 1.3, -- seconds it shakes before it breaks
	},

	-- Staying on one high spot heats it up, from 0 to 1 (server/Camp). At 0 nothing changes.
	Camp = {
		Radius = 13, -- studs that still count as the same spot
		Height = 4, -- studs above the floor
		Grace = 3.5, -- seconds before it starts
		Full = 9, -- seconds until it is as bad as it gets
		Cool = 2.5, -- seconds forgotten per second on the floor
		Keep = 0.35, -- part that comes along to the next spot
		Climb = 1.6, -- piles grow and monsters climb this much faster on top, at heat 1
		Spawn = 0.7, -- extra monsters at heat 1
		PounceHeat = 0.4, -- from here on packs leap up
		PounceEvery = 2.6, -- seconds
		PouncePack = { 2, 5 },
		PounceRange = 46,
		PounceTime = 0.95, -- seconds in the air, its circle shows where it lands
		PounceRadius = 3.6,
		AmbushRing = { 13, 19 }, -- studs around the tower, when nobody is left to leap
	},

	-- Kills fill a meter with five tiers (server/Rampage). Over the top of the last one: OVERDRIVE.
	Rampage = {
		Names = { "HOT", "WILD", "RAMPAGE", "UNSTOPPABLE", "MONSTROUS" },
		Need = { 14, 28, 46, 66, 88, 110 }, -- points for tier 1 to 5, the last one for overdrive
		Points = { regular = 1, elite = 10, boss = 25 } :: { [string]: number },
		GoldenPoints = 30,
		MaxPerTick = 12, -- one ultimate into a crowd is not a whole overdrive
		Pause = 2.2, -- seconds without a kill before it drains
		Drain = 0.35, -- tiers per second
		HitCost = 0.6, -- part of a tier that a hit takes away
		CampLoss = 0.7, -- kills are worth this much less at full camp heat
		-- multiplies the player's numbers, one entry per tier. The sixth is overdrive
		Bonus = {
			{ fireRate = 1.06, damage = 1.04, speed = 1.03, magnet = 1.15 },
			{ fireRate = 1.12, damage = 1.08, speed = 1.06, magnet = 1.3 },
			{ fireRate = 1.18, damage = 1.12, speed = 1.09, magnet = 1.5 },
			{ fireRate = 1.25, damage = 1.17, speed = 1.12, magnet = 1.75 },
			{ fireRate = 1.32, damage = 1.22, speed = 1.15, magnet = 2 },
			{ fireRate = 2, damage = 1.25, speed = 1.2, magnet = 2.5 },
		} :: { { [string]: number } },
		OverdriveTime = 8,
		DashCooldown = 0.2, -- in overdrive. It is as long as the dash itself, so one follows the other
		After = 2, -- the tier that is left when it is over
		HoldCards = 12, -- a card break waits this long for the end of an overdrive
		SendEvery = 0.2,
	},

	-- Explosions and lightning that start from kills (server/Legends)
	Chain = {
		Every = 0.1, -- seconds between two links, so the eye can follow
		Booms = 5, -- per player and beat
		Bolts = 3,
		Queue = 24, -- waiting links per player, more are dropped
		BoomRadius = 8,
		BoomDamage = 1.1, -- in seconds of shooting
		BoomPush = 30,
		OverdriveDepth = 3, -- links after the first kill
		BigShare = 0.3, -- elites and bosses take this part of it
	},

	-- Many monsters beaten by one player at nearly the same time
	Massacre = {
		Kills = 45,
		Window = 1.5, -- seconds
		Count = 0.4, -- goes on counting this long before it is announced
		Every = 45, -- seconds between two of one player
		Coins = 0.4, -- per monster
		MaxCoins = 30,
		Xp = 0.4, -- per monster
		Points = 20, -- for the meter
	},

	-- One monster of gold a run (server/Golden)
	Golden = {
		When = { 0.3, 0.7 }, -- part of the run
		Hp = 10, -- times a chaser of this planet
		HpPerExtraPlayer = 0.5,
		Scale = 1.25,
		At = 30, -- studs from a player
		Sees = 30, -- runs from players this close
		Speed = 23, -- you walk 25
		Tired = 0.35, -- part of its speed while it catches its breath
		Run = 2.6, -- seconds
		Rest = 1.1,
		Time = 24, -- then it is gone
		Coins = 65, -- for everybody, times the planet's coin scale
	},

	-- Health packs and power-ups on the floor (server/Powerups). They lie away from everybody, so there is a reason to run
	Powerups = {
		MostHealth = 1, -- at the same time
		MostPowers = 2,
		FirstHealth = 14, -- seconds into a sector
		FirstPower = 6,
		HealthEvery = 22, -- seconds from one to the next
		LowEvery = 9, -- the same while somebody is below LowHealth
		LowHealth = 0.4,
		PowerEvery = 16,
		Stay = 25, -- then it is gone
		Blink = 4, -- its last seconds
		Away = { 40, 95 }, -- studs from every player who stands
		Apart = 25,
		FromDen = 22, -- not among sleeping monsters
		Room = 5, -- clear floor around it
		Reach = 5,
		ReachUp = 8, -- feet this high still touch it
		Heal = 0.35, -- part of the full health
		PullTime = 6, -- XP needs this long from the far end of the arena
		PointBelow = 0.6, -- own health: only then an arrow points to a health pack
		Bomb = { Radius = 26, Push = 50, BigSeconds = 5, BigShare = 0.08 }, -- big ones lose so many seconds of shooting, at most this part of their health
		-- seconds 0 = at once. bonus multiplies the player's numbers (shared/Stats)
		Kinds = {
			Health = { seconds = 0, color = "FF4F8B", icon = "heart", text = "HEALTH BACK!" },
			Rage = { seconds = 8, color = "FF5A1E", icon = "dumbbell", text = "DOUBLE DAMAGE!", bonus = { damage = 2 } },
			Speed = { seconds = 8, color = "FFD81E", icon = "wind", text = "SUPER SPEED!", bonus = { speed = 1.4 } },
			Shield = { seconds = 6, color = "3E9BFF", icon = "star", text = "NOTHING CAN HURT YOU!" },
			Magnet = { seconds = 0, color = "A436FF", icon = "gem", text = "ALL XP FLIES TO YOU!" },
			Bomb = { seconds = 0, color = "FF9A2E", icon = "flame", text = "BOOM!" },
		} :: { [string]: { seconds: number, color: string, icon: string, text: string, bonus: { [string]: number }? } },
	},

	-- Rare cards (Weapons.legendaries) in the draft
	Legendary = {
		From = 3, -- the first card break that can have one
		Chance = 0.025,
		Pity = 0.011, -- more for every break without one
		Sure = 10, -- at the latest
		Most = 2, -- a run
		StormTargets = 2,
		StormRange = 14,
		StormDamage = 0.6, -- seconds of shooting
		StormDepth = 1, -- its own kills zap this often again
		BoomEvery = 4, -- kills
		GhostKills = 6, -- kills for one ghost
		Ghosts = 6,
		GhostTime = 12,
		GhostRing = 9,
		GhostSpin = 2.4, -- radians per second
		GhostReach = 6,
		GhostDamage = 0.5,
		GhostEvery = 0.5,
		IceRange = 9,
		IceTime = 1.3,
		IceKills = 6, -- per beat
		Heal = 1, -- health per kill
		HealMost = 5, -- per second
		DashDamage = 1.6,
		DashEvery = 0.6,
		PartyTime = 4, -- more seconds of overdrive
		PartyAfter = 3, -- and the tier that is left
	},

	-- what is left of a hit on a monster that is coming up (states Climb and Leap) at this heat. Server and client agree on it.
	toughness = function(heat: number): number
		return 0.75 - 0.45 * heat
	end,

	-- team experience needed for the next level
	xpFor = function(level: number): number
		return if level <= 1 then 7 else 25 * level -- the first one is a lesson and comes at once
	end,

	Gems = {
		{ model = "LootGemSmall", xp = 1 },
		{ model = "LootGemMedium", xp = 4 },
		{ model = "LootGemLarge", xp = 12 },
		{ model = "LootGemBoss", xp = 45 },
	},

	-- The big effects (VFX.md): seconds until the hit, and how much a device may draw
	Effects = {
		BossFall = 1.2, -- a beaten boss swells this long before it bursts
		EliteFall = 0.16,
		BossLand = 0.9, -- its shadow grows on the floor, then it lands
		BossDrop = 70, -- studs it falls
		Share = { 0.3, 0.5, 1 }, -- pieces of a big effect at quality 1 (weak phone), 2 (normal), 3 (everything)
		FlashesPerSecond = 3, -- bright full screen flashes, never raise this
		SurgeWave = 0.9, -- seconds the red wave needs across the floor
	},

	Assets = {
		Glow = "rbxassetid://122141146976432",
		Sparkle = "rbxassetid://109750773328189",
		Streak = "rbxassetid://122606807464747",
		Shockwave = "rbxassetid://80212034327408",
		Burst = "rbxassetid://123536622292431", -- 4x4 flipbook
		Star = "rbxassetid://87619790344467",
		Coin = "rbxassetid://119631959961714",
		Ring = "rbxassetid://71043366466741",
		Flare = "rbxassetid://106048496795889",
		Smoke = "rbxassetid://104550347092168",
		Cloud = "rbxassetid://132980211263010",
		Rays = "rbxassetid://84284608560962",
		Lightning = "rbxassetid://136453031662148",
		Splat = "rbxassetid://103730554124687", -- 4x4 flipbook
		Heart = "rbxassetid://110100928566639",
		-- drawn by assets/ui/vfx/make_vfx.py, still to be uploaded. Empty = the effects use plain shapes instead
		GooRing = "rbxassetid://83154203419475", -- goo_ring.png
		FrostStar = "rbxassetid://83079770080710", -- frost_star.png
		SunSpikes = "rbxassetid://106937623557054", -- sun_spikes.png
		SoftDark = "rbxassetid://131853291454797", -- soft_dark.png
		-- the effects kit (client/FxKit): 4x4 flipbooks, made by assets/blender/fxbooks.py
		FxGoo = "rbxassetid://123470623227211",
		FxBoom = "rbxassetid://114937031900422",
		FxPuff = "rbxassetid://91220778925355",
		FxArc = "rbxassetid://101614798031002",
		FxFrost = "rbxassetid://81653517985027",
		FxFire = "rbxassetid://79263372762424",
		FxImpact = "rbxassetid://113728936286343",
		FxSwirl = "rbxassetid://117605268009325",
	},
}

return GameConfig
