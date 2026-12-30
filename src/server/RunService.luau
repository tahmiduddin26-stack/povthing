--!strict
-- Runs a level for 1 to 4 players: waves, surges, level-ups, damage in both directions, revives and the ending.
-- One Heartbeat steps every run. Clients send what they touched, this module decides what it is worth.

local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunSvc = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Doors = require(Shared.Doors)
local Draft = require(Shared.Draft)
local GameConfig = require(Shared.GameConfig)
local Monsters = require(Shared.Monsters)
local Planets = require(Shared.Planets)
local Power = require(Shared.Power)
local Protocol = require(Shared.Protocol)
local Remotes = require(Shared.Remotes)
local Sectors = require(Shared.Sectors)
local Stats = require(Shared.Stats)
local Weapons = require(Shared.Weapons)
local Worlds = require(Shared.Worlds)
local DataService = require(script.Parent.DataService)
local Golden = require(script.Parent.Golden)
local Horde = require(script.Parent.Horde)
local Joins = require(script.Parent.Joins)
local Journal = require(script.Parent.Journal)
local Breaking = require(script.Parent.Breaking)
local Chests = require(script.Parent.Chests)
local Lairs = require(script.Parent.Lairs)
local Legends = require(script.Parent.Legends)
local MonetizationService = require(script.Parent.MonetizationService)
local MoveRelay = require(script.Parent.MoveRelay)
local Powerups = require(script.Parent.Powerups)
local Guard = require(script.Parent.Guard)
local Helper = require(script.Parent.Helper)
local Progress = require(script.Parent.Progress)
local Rampage = require(script.Parent.Rampage)
local School = require(script.Parent.School)
local Skills = require(script.Parent.Skills)
local Swings = require(script.Parent.Swings)
local Geysers = require(script.Parent.Geysers)

local FLY_AFTER = 20 -- seconds on the results before a winning crew flies on by itself
local CHOOSE_AFTER = 45 -- after a short planet they choose, CONTINUE or HUB. Nobody did: to the hub
local HOME_AFTER = 25 -- and before anybody else is taken home
local LOAD_TIME = 20 -- longest wait for slow devices
local TRIP_TIME = 28 -- the same, with a flight on top
local FILM_TIME = 20 -- and with the opening film, which waits for a press of SMASH

local R = GameConfig.Run
local P = GameConfig.Player

type Fighter = {
	player: Player,
	index: number,
	target: Horde.Target,
	loadout: Stats.Loadout,
	cards: Stats.Cards,
	stats: Stats.Stats,
	calm: Stats.Stats, -- the same without the rampage bonus, for everything that is not a shot
	hp: number,
	hurtAt: number,
	guard: Guard.Guard,
	dashAt: number, -- os.clock() of the last dash that kept them safe: the run clock stands still during cards
	landedAt: number, -- and of the last slam
	safeUntil: number,
	down: boolean,
	out: boolean, -- left the run
	loaded: boolean,
	through: boolean, -- went into a gate,
	door: number?, -- this one
	outside: boolean?, -- was in none of the gates since they opened
	onward: number?, -- pressed the button of this one: goes in from wherever they stand
	revives: number,
	startRevives: number,
	reviveAt: number, -- progress of a teammate's revive
	helping: boolean, -- stands in the circle of somebody who is down: nothing hurts them
	gaveUp: boolean, -- does not want to get up again
	ult: number,
	ultTold: number, -- what its player heard last
	ultAt: number?, -- the ultimate was pressed and lands at this run clock
	kills: number,
	coins: number,
	jackpot: number, -- coins from the golden monster
	bosses: number,
	byMonster: { [string]: number },
	budget: { [number]: { left: number, at: number } },
	claimed: { [number]: boolean },
	offer: { Draft.Card }?,
	rerolls: number,
	dry: number, -- card breaks without a legendary one
	pending: number,
	slamAt: number,
	skills: { hook: boolean, gadget: string? }, -- which skill buttons this player has
	joinedAt: number?, -- run clock, only for who came later (server/Joins)
	trail: string?, -- this run in the statistics, only for who began it in sector 1 (server/Journal)
	arriving: number?, -- still on the way in: os.clock() by which they are put down anyway
}
type Run = {
	id: number,
	level: Worlds.Level,
	origin: Vector3,
	floor: Folder,
	fighters: { Fighter },
	horde: Horde.Horde,
	lairs: Lairs.Lairs,
	chests: Chests.Chests,
	host: Horde.Host,
	skills: Skills.Skills,
	swings: Swings.Swings,
	wake: (Horde.Enemy) -> (),
	rampage: Rampage.Rampage,
	legends: Legends.Legends,
	golden: Golden.Golden,
	powerups: Powerups.Powerups,
	state: "loading" | "playing" | "cards" | "gate" | "ending",
	startedAt: number, -- clock at the start, more than 0 when a saved planet goes on
	lead: number, -- seconds of training before the first sector: its plan begins there
	school: School.School?, -- the training is on
	gate: { doors: { Doors.Placed }, opens: number, ends: number }?, -- real time, the run clock stands still
	door: Doors.Door?, -- the one they took: its prize is still to be won
	clock: number,
	length: number, -- seconds of the plan. It goes on with every monster cleared, not with the clock
	need: number, -- monsters of this sector, and how many of them are still to be cleared
	left: number,
	crew: number, -- players these numbers were made for
	clearedAt: number, -- clock of the last one
	accumulator: number,
	slot: number, -- its place in the world, also its turn within a tick
	snapshotAt: number,
	syncAt: number,
	spawnDebt: number,
	sector: number, -- 1 to 5, the last one is the final monster
	twists: { Sectors.Twist }, -- of sectors 1 to 4
	bigs: { { at: number, model: string } }, -- clock when the big ones come
	ringAt: number,
	ringed: boolean, -- the single ring of this sector has come
	surge: string?,
	surgeAt: number,
	bossCalled: boolean,
	bossId: number?,
	platforms: { [number]: { at: number, hold: number } },
	breaking: Breaking.Breaking, -- the rocks that wear out
	kills: { Protocol.Killed },
	gems: { [number]: { x: number, z: number, xp: number, left: number } },
	totalKills: number,
	xp: number,
	playerLevel: number,
	pendingLevels: number,
	gained: number, -- levels of this sector, see R.LevelsPerSector
	cardsEnd: number,
	cardsAt: number, -- clock of the last card break
	loadBy: number,
	helpComing: boolean?, -- all are down, but somebody is flying in
	downSince: number?,
	settled: number, -- seconds the world went on since nobody stands
	won: boolean?, -- nil until the results are up
	next: number?, -- where a winning crew goes
	leaving: boolean, -- the crew is on its way to the next planet
	hurtScale: number, -- alone
	hurtScaleCrew: number,
	rng: Random,
	seed: number, -- of the arena that stands
	waitSince: number?, -- loading: somebody is missing since then, and whether the crew was told
	waitTold: boolean?,
}

local RunService = {}
local runs: { [number]: Run } = {}
local runOf: { [Player]: Run } = {}
local tagAlong: { [Player]: number } = {} -- joined this planet late: without a save of their own they hold nobody back
local nextRun = 0
local TICK = 1 / R.TickRate
local beat = 0 -- seconds of all frames so far

local SnapshotEvent, SpawnEvent, KillEvent, RunEvent, FxEvent

local function fighterOf(run: Run, player: Player): Fighter?
	for _, f in run.fighters do
		if f.player == player and not f.out then
			return f
		end
	end
	return nil
end

local function send(run: Run, name: string, data: any)
	local event = if name == "Chain" then FxEvent else RunEvent -- only for looks: may get lost, holds nothing up
	for _, f in run.fighters do
		if not f.out then
			event:FireClient(f.player, name, data)
		end
	end
end

local function sendRaw(run: Run, event: any, data: buffer)
	for _, f in run.fighters do
		if not f.out then
			event:FireClient(f.player, data)
		end
	end
end

local function present(run: Run): number
	local n = 0
	for _, f in run.fighters do
		if not f.out then
			n += 1
		end
	end
	return n
end

-- monsters at the same time
local function mostEnemies(run: Run): number
	return math.min(R.MaxEnemiesSurge * math.max(present(run), 1), R.MaxEnemiesEver)
end

-- the first planet: more of them, and weaker (GameConfig.Swarm)
local function swarm(run: Run): { many: number, hp: number, most: number, hurt: number, floor: number, shots: number? }?
	return if run.level.index == 1 then GameConfig.Swarm[run.sector] else nil
end

-- PLAYERS -----------------------------------------------------------------------------------------------------

local function setHp(f: Fighter, hp: number)
	f.hp = math.clamp(hp, 0, f.stats.maxHp)
	f.player:SetAttribute("Hp", math.ceil(f.hp))
	f.player:SetAttribute("MaxHp", f.stats.maxHp)
end

local function refreshStats(f: Fighter)
	local before = f.stats.maxHp
	f.stats = Stats.compute(f.loadout, f.cards)
	local calm = table.clone(f.cards)
	calm[Stats.RAMPAGE] = nil
	f.calm = Stats.compute(f.loadout, calm)
	if f.stats.maxHp > before then
		setHp(f, f.hp + f.stats.maxHp - before)
	end
end

local function revive(run: Run, f: Fighter, part: number)
	f.down = false
	f.target.alive = true
	f.reviveAt = 0
	f.gaveUp = false
	f.safeUntil = run.clock + P.ReviveSafe
	f.guard = Guard.new()
	f.player:SetAttribute("Down", false)
	setHp(f, f.stats.maxHp * part)
	send(run, "Revived", { userId = f.player.UserId })
	send(run, "Safe", { userId = f.player.UserId, seconds = P.ReviveSafe })
	-- a clean start: the crowd around them is thrown back
	for _, e in run.horde.list do
		local dx, dz = e.x - f.target.x, e.z - f.target.z
		local d = math.sqrt(dx * dx + dz * dz) + 0.1
		if d < 26 and e.weight > 0 then
			e.kx, e.kz = dx / d * 95, dz / d * 95
		end
	end
	run.powerups:blast(f, P.ReviveBlast) -- and the ones right next to them blow up
end

local function hurt(run: Run, target: Horde.Target, amount: number, boss: boolean?)
	local f: Fighter = target.key
	if
		run.state ~= "playing"
		or run.school
		or (not f.loaded and os.clock() < run.loadBy + 15) -- who never says so is no longer spared
		or f.down
		or f.out
		or f.arriving
		or run.clock < f.safeUntil
		or run.powerups:shielded(f)
		or run.clock - f.hurtAt < P.HurtCooldown
		or f.player:GetAttribute("Unhurt")
	then
		return
	end
	-- "Unhurt" is only ever set by hand while testing
	local crew = present(run)
	local scale = if crew > 1 then run.hurtScaleCrew else run.hurtScale
	local weak = swarm(run)
	if weak and not boss then
		scale *= weak.hurt
	end
	local dealt = amount * scale * (1 + (crew - 1) * R.CrewDamage) * (1 - f.stats.armor)
	local taken, full = Guard.take(f.guard, run.clock, dealt, f.stats.maxHp, boss)
	if weak and weak.floor > 0 then
		taken = math.min(taken, f.hp - f.stats.maxHp * weak.floor)
	end
	if taken <= 0 then
		return
	end
	f.hurtAt = run.clock
	setHp(f, f.hp - taken)
	RunEvent:FireClient(f.player, "Hurt", { amount = math.ceil(taken), guard = if full and f.hp > 0 then P.Guard.Time else nil })
	run.rampage:hurt(f, f.hp <= 0)
	if f.hp <= 0 then
		f.down = true
		f.target.alive = false
		f.player:SetAttribute("Down", true)
		send(run, "Down", { userId = f.player.UserId })
	end
end

-- KILLING -----------------------------------------------------------------------------------------------------

local function kill(run: Run, e: Horde.Enemy, f: Fighter?)
	run.lairs:killed(e)
	run.golden:killed(e)
	run.horde:remove(e)
	if not e.small and not e.final then
		run.left, run.clearedAt = math.max(run.left - 1, 0), run.clock
	end
	local tier = e.monster.tier
	local coins = if tier == "boss" then 60 elseif tier == "elite" then 18 elseif run.rng:NextNumber() < 0.16 then 1 else 0
	if e.gem > 0 then
		run.gems[e.id] = { x = e.x, z = e.z, xp = GameConfig.Gems[e.gem].xp, left = present(run) }
		for _, other in run.fighters do
			other.claimed[e.id] = nil
		end
	end
	table.insert(run.kills, { id = e.id, killer = if f then f.index else 0, gem = e.gem, coins = coins })
	if f then
		run.totalKills += 1
		f.kills += 1
		if e.monster ~= Monsters.copyOf(e.monster) then -- the copies of a boss are not the boss
			f.byMonster[e.monster.model] = (f.byMonster[e.monster.model] or 0) + 1
		end
		if tier ~= "regular" then
			f.bosses += if tier == "boss" then 1 else 0
		end
		if f.ult < 1 and not f.ultAt then
			f.ult = math.min(f.ult + (if tier == "regular" then 1 else 8) / R.UltKills, 1)
		end
		if not e.final and not run.school then
			run.rampage:killed(f, e)
			run.legends:killed(f, e, run.rampage:overdrive(f))
		end
	end
	if coins > 0 then
		for _, other in run.fighters do
			other.coins += coins
		end
	end
	if e.monster.role == "splitter" and not e.small then
		for i = 1, if tier == "elite" then 6 else 2 do
			local model = if tier == "elite" then run.level.regulars[1] else e.monster.model
			run.horde:spawn(model, e.x + math.cos(i) * 4, e.z + math.sin(i) * 4, { small = true })
		end
	end
	if e.final then
		for _, other in run.fighters do -- a boss is beaten by the whole crew, whoever hit last
			if other ~= f and not other.out then
				other.byMonster[e.monster.model] = (other.byMonster[e.monster.model] or 0) + 1
				other.bosses += if tier == "boss" then 1 else 0
			end
		end
		run.bossId = nil
		run.state = "ending"
		send(run, "BossDown", { x = e.x, z = e.z })
		-- everything else pops with it
		for _, other in table.clone(run.horde.list) do
			run.horde:remove(other)
			table.insert(run.kills, { id = other.id, killer = if f then f.index else 0, gem = 0, coins = 0 })
		end
		task.delay(2.6, function()
			RunService.finish(run, true)
		end)
	end
end

local function damage(run: Run, e: Horde.Enemy, amount: number, f: Fighter?)
	if e.hp <= 0 then
		return
	end
	e.hp -= amount
	run.lairs:wake(e)
	if e.hp <= 0 then
		kill(run, e, f)
	end
end

local function push(e: Horde.Enemy, fromX: number, fromZ: number, force: number)
	if e.weight > 0 and not e.action then
		local dx, dz = e.x - fromX, e.z - fromZ
		local d = math.sqrt(dx * dx + dz * dz) + 0.1
		e.kx += dx / d * force * e.weight
		e.kz += dz / d * force * e.weight
	end
end

-- how much force and slowness each source carries
local PUSH = { [2] = 16, [4] = 14, [6] = 30, [8] = 20, [20] = 22, [22] = 30, [60] = 60, [61] = 45, [62] = 40 }
local DASH = Weapons.moves.Dash.source
local CLIMB, LEAP = Protocol.STATE.Climb, Protocol.STATE.Leap
local SLOW = { [5] = { 0.45, 0.6 }, [25] = { 0.5, 0.5 }, [28] = { 0.6, 1.2 } }

local function onHits(player: Player, data: any)
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	if not run or not f or f.down or run.state == "loading" or typeof(data) ~= "buffer" then
		return
	end
	local heat = run.horde.camp:heat(f.target)
	local tough = GameConfig.toughness(heat)
	local high = (if f.target.y >= P.HighGroundHeight then 1 + (P.HighGround - 1) * (1 - heat) else 1) * MoveRelay.bonus(player, f.target.y)
	for _, h in Protocol.readHits(data) do
		local e = run.horde.byId[h.id]
		local base = Stats.hitDamage(h.source, f.loadout, f.cards, f.stats)
		if not e or base <= 0 then
			continue
		end
		-- an honest client can only touch so much per second
		local rate = Stats.hitBudget(h.source, f.stats, f.cards)
		local b = f.budget[h.source]
		if not b then
			b = { left = rate * 2, at = run.clock }
			f.budget[h.source] = b
		end
		b.left = math.min(b.left + (run.clock - b.at) * rate * 1.25, rate * 2)
		b.at = run.clock
		if b.left < 1 or math.abs(e.x - f.target.x) + math.abs(e.z - f.target.z) > 150 then
			continue
		end
		b.left -= 1
		if h.source == DASH then
			run.legends:dashed(f, e)
		end
		local crit = Protocol.isCrit(h.seq, h.id, f.stats.crit)
		push(e, f.target.x, f.target.z, PUSH[h.source] or 7)
		local slow = SLOW[h.source]
		if slow then
			e.slow, e.slowUntil = slow[1] * (if e.weight < 0.2 then 0.4 else 1), run.clock + slow[2]
		end
		damage(run, e, base * high * (if crit then f.stats.critDamage else 1) * (if e.state == CLIMB or e.state == LEAP then tough else 1), f)
	end
end

-- EXPERIENCE AND CARDS --------------------------------------------------------------------------------------------

local function cardCount(player: Player): number
	local ok, has = pcall(function()
		return MonetizationService.has(player, "FOURTH_CARD")
	end)
	return R.CardCount + (if ok and has then 1 else 0)
end

local function sendOffer(run: Run, f: Fighter)
	local profile = DataService.get(f.player)
	RunEvent:FireClient(f.player, "Cards", {
		choices = f.offer,
		rerolls = f.rerolls,
		packed = profile and profile.boosts.Reroll or 0, -- bought ones, used after the free ones
		seconds = math.max(run.cardsEnd - os.clock(), 0),
	})
end

-- fills f.offer. A reroll never takes a legendary card away
local function deal(run: Run, f: Fighter, again: boolean)
	local rare: Draft.Card? = nil
	if again then
		for _, card in f.offer or {} do
			rare = if card.legendary then card else rare
		end
	else
		if run.rng:NextNumber() < Draft.legendaryChance(f.cards, run.playerLevel - 1, f.dry) then
			rare = Draft.legendary(f.cards, run.rng)
		end
		f.dry = if rare then 0 else f.dry + 1
	end
	f.offer = Draft.offer(f.cards, cardCount(f.player), run.rng, f.loadout.gun, rare)
	sendOffer(run, f)
end

local function openCards(run: Run)
	run.state = "cards"
	run.pendingLevels -= 1
	run.playerLevel += 1
	run.cardsEnd = os.clock() + R.CardTime
	run.cardsAt = run.clock
	send(run, "Pause", { level = run.playerLevel })
	for _, f in run.fighters do
		if f.arriving and not f.out then -- they can not see cards yet
			Joins.catchUp(f.cards, 1, R.CardCount, f.loadout.gun, run.rng)
			refreshStats(f)
			send(run, "Build", { userId = f.player.UserId, cards = f.cards })
		elseif not f.out then
			deal(run, f, false)
		end
	end
end

local function pick(run: Run, f: Fighter, i: number)
	local offer = f.offer
	local card = offer and offer[i]
	if not card then
		return
	end
	f.offer = nil
	if card.kind == "heal" then
		setHp(f, f.hp + f.stats.maxHp / 2)
	else
		f.cards[card.id] = card.level
		refreshStats(f)
	end
	send(run, "Build", { userId = f.player.UserId, cards = f.cards })
	RunEvent:FireClient(f.player, "Picked", { i = i })
	if card.legendary then
		RunEvent:FireClient(f.player, "Legendary", { id = card.id, title = card.title, blurb = card.blurb })
	end
end

-- time is up: any of them
local function pickFor(run: Run, f: Fighter)
	pick(run, f, run.rng:NextInteger(1, math.max(#(f.offer or {}), 1)))
end

local function resume(run: Run)
	run.state = "playing"
	for _, f in run.fighters do
		f.safeUntil = math.max(f.safeUntil, run.clock + 0.8)
	end
	send(run, "Resume", { clock = run.clock })
end

local function stepCards(run: Run)
	local waiting = false
	for _, f in run.fighters do
		if f.offer and not f.out then
			waiting = true
		end
	end
	if waiting and os.clock() > run.cardsEnd then
		for _, f in run.fighters do
			if f.offer and not f.out then
				pickFor(run, f)
			end
		end
		waiting = false
	end
	if not waiting then
		if run.pendingLevels > 0 then
			openCards(run)
		else
			resume(run)
		end
	end
end

-- somebody lies on the floor: nobody gains experience and no cards come until they are up again
local function anyDown(run: Run): boolean
	for _, f in run.fighters do
		if f.down and not f.out then
			return true
		end
	end
	return false
end

-- one level at a time and only so many in a sector: the bar stays almost full until the next one may come
local function addXp(run: Run, amount: number)
	if anyDown(run) then
		return
	end
	local need = GameConfig.xpFor(run.playerLevel + run.pendingLevels)
	run.xp += amount / (1 + (present(run) - 1) * R.SpawnPerExtraPlayer) -- a crew meets more monsters, not more levels
	if run.xp < need then
		return
	elseif run.pendingLevels > 0 or run.gained >= R.LevelsPerSector then
		run.xp = need - 1
		return
	end
	run.xp = math.min(run.xp - need, GameConfig.xpFor(run.playerLevel + 1) * 0.5)
	run.pendingLevels += 1
	run.gained += 1
end

local function onPickups(player: Player, data: any)
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	if not run or not f or typeof(data) ~= "buffer" then
		return
	end
	local n = 0 -- a team mate on the floor collects nothing, so they take no share either
	for _, other in run.fighters do
		if not other.out and not other.down and not other.arriving then
			n += 1
		end
	end
	n = math.max(n, 1)
	for _, id in Protocol.readIds(data) do
		local gem = run.gems[id]
		if not gem or f.claimed[id] then
			continue
		end
		if (gem.x - f.target.x) ^ 2 + (gem.z - f.target.z) ^ 2 < 90 ^ 2 or run.powerups:pulling(f) then
			f.claimed[id] = true
			gem.left -= 1
			addXp(run, gem.xp * f.stats.xp / n)
			if gem.left <= 0 then
				run.gems[id] = nil
			end
		end
	end
end

-- WAVES -----------------------------------------------------------------------------------------------------------

-- the players monsters can go for, or everybody while the whole crew is down
local function upright(run: Run): { Horde.Target }
	local up, all = {}, {}
	for _, f in run.fighters do
		if not f.out then
			table.insert(all, f.target)
			if not f.down and not f.arriving then
				table.insert(up, f.target)
			end
		end
	end
	return if #up > 0 then up else all
end

-- just off the screen of whoever has the least to do, and never on top of somebody else. Also says who that is
local function spawnSpot(run: Run): (number, number, Horde.Target?)
	local crew = upright(run)
	local meant = run.horde:idlest(crew)
	local t = meant or { x = 0, z = 0 }
	local limit = run.host.layout.play
	for _ = 1, 8 * math.max(#crew, 1) do
		local a = run.rng:NextNumber() * math.pi * 2
		local d = run.rng:NextNumber(R.SpawnRing[1], R.SpawnRing[2])
		local x, z = t.x + math.cos(a) * d, t.z + math.sin(a) * d
		local mark = run.host.layout.landmark -- not inside the centrepiece
		local inside = mark and math.abs(x - mark.x) < 24 and math.abs(z - mark.z) < 24
		if not inside and not Arena.inRock(run.host.layout, x, z, 3) and math.abs(x) < limit and math.abs(z) < limit then
			local clear = true
			for _, other in crew do
				clear = clear and (other.x - x) ^ 2 + (other.z - z) ^ 2 > GameConfig.Crowd.Clear ^ 2
			end
			if clear then
				return x, z, meant
			end
		end
	end
	local x, z = Arena.beside(run.host.layout, if t.x > 0 then t.x - 65 else t.x + 65, math.clamp(t.z, -limit, limit), 3)
	return x, z, meant
end

local function pickModel(run: Run, twist: Sectors.Twist): string
	local regulars = run.level.regulars
	if twist.roles and run.rng:NextNumber() < Sectors.Focus then
		local wanted = {}
		for _, model in regulars do
			if twist.roles[Monsters.byName[model].role] then
				table.insert(wanted, model)
			end
		end
		if #wanted > 0 then
			return wanted[run.rng:NextInteger(1, #wanted)]
		end
	end
	if swarm(run) then
		return regulars[run.rng:NextInteger(1, #regulars)] -- the first planet shows all it has from the start
	end
	local open = math.clamp(2 + math.floor(run.host.plan / run.length * #regulars * 1.3), 2, #regulars)
	return regulars[run.rng:NextInteger(1, open)]
end

-- a regular monster the way the sector wants it
local function spawnFor(run: Run, twist: Sectors.Twist, model: string, x: number, z: number)
	local hp = (1 + run.host.plan / 60 * R.HpPerMinute) * (1 + (present(run) - 1) * R.CrewHp) * twist.hp
	if GameConfig.Flow.Planets[run.level.world] then
		hp *= if run.level.index <= 2 then GameConfig.Flow.Health.First else GameConfig.Flow.Health.Later
	end
	local weak = swarm(run)
	if weak then
		hp *= weak.hp
	end
	local e = run.horde:spawn(model, x, z, { hpScale = hp, most = if weak then weak.most else nil, scale = if twist.size ~= 1 then twist.size else nil })
	e.speed *= twist.speed
	e.gem = math.min(e.gem + twist.gem, 3)
end

local function group(run: Run, count: number, near: number?, kind: string?)
	local twist = run.twists[run.sector] or Sectors.plain
	local model = kind or pickModel(run, twist)
	local x, z, t = spawnSpot(run)
	if near and t then
		local d = math.sqrt((x - t.x) ^ 2 + (z - t.z) ^ 2)
		local nx, nz = t.x + (x - t.x) / d * near, t.z + (z - t.z) / d * near
		-- pulled in only where that does not set it down on a teammate
		local clear = true
		for _, other in upright(run) do
			clear = clear and (other == t or (other.x - nx) ^ 2 + (other.z - nz) ^ 2 >= near ^ 2)
		end
		if clear and not Arena.inRock(run.host.layout, nx, nz, 3) then
			x, z = nx, nz
		end
	end
	for _ = 1, count do
		spawnFor(run, twist, model, x + run.rng:NextNumber(-7, 7), z + run.rng:NextNumber(-7, 7))
	end
end

-- closes in from all sides, on everybody who stands
local function closeRing(run: Run, twist: Sectors.Twist)
	for _, t in upright(run) do
		local model = pickModel(run, twist)
		for i = 1, Sectors.RingSize do
			local a = i / Sectors.RingSize * math.pi * 2
			spawnFor(run, twist, model, t.x + math.sin(a) * Sectors.RingRadius, t.z + math.cos(a) * Sectors.RingRadius)
		end
	end
end

local function callBig(run: Run, model: string, final: boolean)
	local x, z = spawnSpot(run)
	local hp = (1 + (present(run) - 1) * R.HpPerExtraPlayer) * (1 + run.host.plan / 60 * R.HpPerMinute * 0.5)
	if final and Sectors.Short[run.level.index] then
		hp *= GameConfig.ShortBoss
	end
	local e = run.horde:spawn(model, x, z, { final = final, hpScale = hp })
	local boss = e.monster.tier == "boss"
	if final then
		run.bossId = e.id
	end
	send(run, if boss or final then "Boss" else "Elite", { id = e.id, kind = e.kind, final = final })
end

-- in seconds of the plan
local function sectorEnd(run: Run, n: number): number
	local fights = Sectors.fights(run.level.index)
	return run.length * math.min(n, fights) / fights
end

-- how many monsters one player has to clear in a sector: a share of all that would come in its time
local function quota(run: Run): number
	local twist = run.twists[run.sector]
	if not twist then
		return 0
	end
	local long = run.length / Sectors.fights(run.level.index)
	local minutes = (sectorEnd(run, run.sector) - long / 2) / 60
	local surge = math.min(R.SurgeTime, long * Sectors.SurgeShare) * (R.SurgeSpawn - 1)
	local count = (2.6 + minutes * 1.45) * twist.spawn * (long + surge) + (if twist.ring then Sectors.RingSize * long / twist.ring else 0)
	local weak = swarm(run)
	if weak then
		count *= weak.many
	end
	return math.max(math.round(count * Sectors.Quota / 5) * 5, 20)
end

-- those who come after somebody. Sleepers, runaways and the little ones out of a splitter do not count
local function alive(run: Run): number
	local n = 0
	for _, e in run.horde.list do
		if not e.mind and not e.small then
			n += 1
		end
	end
	return n
end

-- somebody left or came: the rest of the work is shared out anew
local function reshare(run: Run)
	local crew = math.max(present(run), 1)
	if crew ~= run.crew then
		run.left = math.ceil(run.left * crew / run.crew)
		run.need = math.max(math.ceil(run.need * crew / run.crew), run.left, 1)
		run.crew = crew
	end
end

-- when the big ones of a sector come, and its surge: that one always ends together with the sector
local function planSector(run: Run)
	local n = run.sector
	local begins, long = sectorEnd(run, n - 1), run.length / Sectors.fights(run.level.index)
	local elites = run.level.elites
	table.clear(run.bigs)
	if Sectors.Elites[n] then
		table.insert(run.bigs, { at = begins + long * Sectors.Elites[n], model = elites[(n // 2 - 1) % #elites + 1] })
	end
	if run.twists[n].elite then
		table.insert(run.bigs, { at = begins + long * Sectors.HuntAt, model = Sectors.hunted(elites, n) })
	end
	local eliteAt = run.twists[n].eliteAt
	if eliteAt then
		table.insert(run.bigs, { at = begins + long * eliteAt, model = elites[1] })
	end
	local weak = swarm(run)
	run.host.shots = if weak then weak.shots else nil
	run.ringAt, run.ringed = run.clock + 3, false
	run.surge = nil
	run.crew = math.max(present(run), 1)
	run.need = quota(run) * run.crew
	run.left, run.clearedAt = run.need, run.clock
	run.host.plan = begins
end

-- GATES -----------------------------------------------------------------------------------------------------------

local function saveSector(run: Run)
	for _, f in run.fighters do
		if not f.out then
			pcall(Progress.saveSector, f.player, run.level.index, run.sector, run.playerLevel + run.pendingLevels, run.xp, f.cards, run.door)
		end
	end
end

-- everything that belongs to the arena is taken away. Heroes keep what they have
local function sweep(run: Run)
	for _, e in run.horde.list do
		table.insert(run.kills, { id = e.id, killer = 0, gem = 0, coins = 0 })
	end
	run.horde:reset()
	run.lairs:reset()
	run.chests:reset()
	run.golden:reset()
	run.powerups:clear()
	run.skills:clear()
	run.swings:clear()
	table.clear(run.platforms)
	run.spawnDebt = 0
end

local newRocks: (Run) -> Breaking.Breaking -- the rocks that break of a new arena, further down
local board: (Run, { Player }) -> () -- puts players who waited into the run, further down

-- the prize of the gate they took. Returns which one, for the clients
local function payDoor(run: Run): string?
	local door = run.door
	run.door = nil
	if not door then
		return nil
	end
	for _, f in run.fighters do
		if f.out then
			continue
		elseif door.prize == "Coins" then
			f.jackpot += Doors.Coins -- the pickup limit does not touch it
		elseif door.prize == "Heal" then
			setHp(f, f.stats.maxHp)
		elseif door.prize == "Revive" then
			f.revives += 1
			f.startRevives += 1 -- it costs no star
		elseif door.prize == "Power" then
			f.dry = GameConfig.Legendary.Sure -- the next card break has a legendary one
		end
	end
	if door.prize == "Power" then
		run.pendingLevels += 1
	end
	return door.prize
end

-- they went into different ones: chance decides between those. Nobody went in: between all
local function chosenDoor(run: Run, gate: any): number
	local picked = {}
	for _, f in run.fighters do
		if not f.out and f.door and not table.find(picked, f.door) then
			table.insert(picked, f.door)
		end
	end
	return if #picked > 0 then picked[run.rng:NextInteger(1, #picked)] else run.rng:NextInteger(1, #gate.doors)
end

-- everybody who is still here goes to another part of the planet
local function travel(run: Run)
	local seed = math.random(1, 1000000)
	local index = nil
	if run.gate then
		index = chosenDoor(run, run.gate)
		local door = run.gate.doors[index]
		if door.twist then
			run.twists[run.sector] = Sectors.byId[door.twist]
			run.door = { twist = door.twist, prize = door.prize }
		end
	end
	saveSector(run) -- once more, with the gems that were still flying
	sweep(run)
	table.clear(run.gems)
	table.clear(run.kills)
	if index and run.gate and not run.gate.doors[index].twist then -- after saving, or going home and back would pay it twice
		run.door = { prize = run.gate.doors[index].prize }
	end
	run.seed = seed
	run.host.layout = Arena.make(seed, run.level.world, run.sector)
	run.breaking = newRocks(run)
	run.horde:reset() -- once more: monsters survey the ground they climb on, and `sweep` did that on the old arena
	run.gate = nil
	run.state = "loading"
	run.loadBy = os.clock() + GameConfig.Gate.TripTime
	for _, f in run.fighters do
		f.loaded = false
		f.target.x, f.target.y, f.target.z = (f.index - 1) * 5, 0, 26
	end
	local twist = run.twists[run.sector]
	send(run, "Travel", {
		seed = seed,
		sector = run.sector,
		need = quota(run) * math.max(present(run), 1),
		door = index,
		twist = twist and twist.id,
		prize = run.door and run.door.prize,
	})
	board(run, Joins.take(run.id)) -- who was held at the gate
	Joins.refresh(run.id)
end

-- the clock of the run stands still, so nothing gets harder while somebody looks for the gate
local function stepGate(run: Run)
	local G, gate = GameConfig.Gate, run.gate
	if not gate then
		return
	end
	local now, missing = os.clock(), false
	for _, f in run.fighters do
		if f.out or f.through or f.arriving then
			continue
		end
		local at = nil
		for i, d in gate.doors do
			if (f.target.x - d.x) ^ 2 + (f.target.z - d.z) ^ 2 < G.Reach ^ 2 then
				at = i
			end
		end
		if not at then
			f.outside = true
		elseif now < gate.opens - 1.3 then -- it comes up around them: that is no choice, they have to step out first
			f.outside = false
		end
		local door = f.onward or (if f.outside then at else nil)
		if now >= gate.opens and door then
			f.through, f.door = true, door
			gate.ends = math.min(gate.ends, now + G.Rest)
			send(run, "Through", { userId = f.player.UserId, seconds = gate.ends - now })
		else
			missing = true
		end
	end
	if not missing or now > gate.ends then
		travel(run)
	end
end

-- one sector is done: a small thank you, it is saved, and the way to the next one opens. After the last fight comes the final monster
local function nextSector(run: Run)
	for _, f in run.fighters do
		if f.down and not f.out then
			revive(run, f, 0.5) -- nobody stays behind
		elseif not f.out then
			setHp(f, f.hp + f.stats.maxHp * Sectors.Heal)
		end
		f.through, f.door, f.onward = false, nil, nil
	end
	if run.surge then
		run.surge = nil
		send(run, "Surge", { phase = "off", seconds = 0 })
	end
	sweep(run)
	local last = run.twists[run.sector]
	run.sector = Sectors.fit(run.level.index, run.sector + 1)
	run.gained = run.pendingLevels
	local won = payDoor(run) -- a level won here is one more, it does not use up one of the next sector
	saveSector(run)
	local G, now = GameConfig.Gate, os.clock()
	-- in the open middle of the arena: from anywhere one sees both
	local x, z = Arena.open(run.host.layout, Doors.Apart + G.Room, G.Room, G.View)
	local weak = false
	for _, f in run.fighters do
		weak = weak or not f.out and f.hp < f.stats.maxHp * Doors.HurtBelow
	end
	local doors: { Doors.Placed } = {}
	for i, door in Doors.offer(run.level, run.sector, last and last.id, weak, run.rng) do
		table.insert(doors, { x = x + (i * 2 - 3) * Doors.Apart, z = z, twist = door.twist, prize = door.prize })
	end
	run.gate = { doors = doors, opens = now + G.Opens, ends = now + G.Opens + G.Time }
	run.state = "gate"
	for _, f in run.fighters do
		if not f.out then
			local chest = Progress.openChest(f.player, run.rng)
			if chest.jackpot then
				f.jackpot += chest.coins -- the pickup limit does not touch it
			else
				f.coins += chest.coins
			end
			RunEvent:FireClient(f.player, "Gate", {
				n = run.sector,
				x = x,
				z = z,
				doors = doors,
				won = won,
				chest = chest,
				opens = G.Opens,
				seconds = G.Opens + G.Time,
				prize = Progress.prize(f.player, run.level.index),
			})
		end
	end
	Joins.refresh(run.id)
end

-- the crew stands in the arena of its sector
local function beginSector(run: Run)
	run.state = "playing"
	run.waitSince, run.waitTold = nil, nil
	send(run, "Go", { clock = run.clock })
	if run.school then
		return -- the first monsters come with the lessons
	end
	for _, f in run.fighters do
		if not f.out then
			if run.sector == 1 and not f.joinedAt then
				f.trail = HttpService:GenerateGUID(false)
			end
			Journal.sector(f.player, run.level.index, run.sector, f.trail)
		end
	end
	local twist = run.twists[run.sector]
	if run.sector > 1 then
		send(run, "Sector", { n = run.sector, title = if twist then twist.title else nil })
	end
	if twist then
		planSector(run)
		local weak = swarm(run)
		for i = 1, math.round(3 * (if weak then weak.many else 1)) do
			local kinds = run.level.regulars -- the first planet opens with some of each
			group(run, if weak then 5 else 3, 30 + (i - 1) % 3 * 5 + 5, if weak and run.sector == 1 then kinds[(i - 1) % #kinds + 1] else nil)
		end
	else
		run.host.shots = nil
		run.bossCalled = true
		local prize = payDoor(run)
		if prize then
			send(run, "Prize", { kind = prize })
		end
		callBig(run, run.level.final, true)
	end
end

-- the training is over: from here on it is the first sector, as if the clock began now
local function endSchool(run: Run)
	run.school = nil
	run.lead, run.startedAt = run.clock, run.clock
	run.host.plan = 0
	run.lairs:reset()
	for _, f in run.fighters do
		f.kills, f.coins = 0, 0
		f.byMonster = {}
		f.safeUntil = run.clock + 3
		local profile = DataService.get(f.player)
		if profile then
			profile.tutorial = math.max(profile.tutorial, GameConfig.School.Done)
			DataService.changed(f.player)
		end
	end
	send(run, "SchoolOver", { lead = run.lead })
	beginSector(run)
end

local function stepWaves(run: Run, dt: number)
	local minutes = run.host.plan / 60
	-- sleepers do not count, but there are never more than in a surge
	local crew = math.max(present(run), 1)
	local most = mostEnemies(run)
	local cap = if run.surge == "on" then most else math.min(R.MaxEnemies * crew + run.lairs.asleep, most)

	local room = most -- how many more may come: never more than are still to be cleared
	if run.bossCalled then
		run.host.plan += dt
	else
		reshare(run)
		local begins = sectorEnd(run, run.sector - 1)
		run.host.plan = math.max(run.host.plan, begins + run.length / Sectors.fights(run.level.index) * math.clamp(1 - run.left / run.need, 0, 1))
		for i = #run.bigs, 1, -1 do
			if run.host.plan >= run.bigs[i].at then
				callBig(run, run.bigs[i].model, false)
				table.remove(run.bigs, i)
			end
		end
		local standing = alive(run)
		room = run.left - standing
		-- the floor is empty, or the last few cannot be reached
		local stuck = run.left <= Sectors.Stragglers and run.clock - run.clearedAt > Sectors.Patience
		if stuck or run.left <= 0 and standing == 0 then
			nextSector(run)
			return
		end
		-- the surge: a warning, then the floor fills up from every side
		if not run.surge and run.left <= run.need * Sectors.SurgeLeft then
			run.surge = "warning"
			run.surgeAt = run.clock + R.SurgeWarning
			send(run, "Surge", { phase = "warning", seconds = R.SurgeWarning })
		elseif run.surge == "warning" and run.clock >= run.surgeAt then
			run.surge = "on"
			send(run, "Surge", { phase = "on", seconds = 0 })
			for _ = 1, 6 * crew do
				local count = math.min(6, room)
				if count > 0 then
					group(run, count)
					room -= count
				end
			end
		end
	end
	local twist = run.twists[run.sector] or Sectors.plain
	local ring = Sectors.RingSize * #upright(run)
	if twist.ring and run.clock >= run.ringAt and #run.horde.list + ring <= cap and ring <= room then
		run.ringAt = run.clock + twist.ring
		closeRing(run, twist)
		room -= ring
	end

	local once = twist.ringAt
	if once and not run.ringed and not run.bossCalled and run.left <= run.need * (1 - once) and #run.horde.list + ring <= cap and ring <= room then
		run.ringed = true
		closeRing(run, twist)
		room -= ring
	end

	local rate = (2.6 + minutes * 1.45) * (1 + run.horde.camp.hottest * GameConfig.Camp.Spawn) * (1 + (crew - 1) * R.SpawnPerExtraPlayer)
	rate *= twist.spawn
	local weak = swarm(run)
	if weak then
		rate *= weak.many
	end
	if run.surge == "on" then
		rate *= R.SurgeSpawn
	elseif run.bossCalled then
		rate *= 0.55
	end
	run.spawnDebt = math.min(run.spawnDebt + rate * dt, 30)
	local size = math.min(math.random(3, 6), room)
	if size > 0 and run.spawnDebt >= size and #run.horde.list + size <= cap then
		run.spawnDebt -= size
		group(run, size)
	end
end

-- monsters left far behind come back in on the edge of the screen
local function recycle(run: Run)
	for _, e in run.horde.list do
		if not e.action and not e.mind then
			local near = false
			for _, t in run.host.targets do
				if (t.x - e.x) ^ 2 + (t.z - e.z) ^ 2 < 105 ^ 2 then
					near = true
					break
				end
			end
			if not near then
				local x, z = spawnSpot(run)
				run.horde:move(e, x, z)
			end
		end
	end
end

-- PLATFORMS ---------------------------------------------------------------------------------------------------------

local function dropOf(run: Run, id: number): number
	local s = run.platforms[id]
	if not s then
		return 0
	end
	return (Arena.drop(run.host.layout.platforms[id], s.at, s.hold, run.clock))
end

local function crack(run: Run, p: Arena.Platform, hold: number)
	run.platforms[p.id] = { at = run.clock, hold = hold }
	send(run, "Platform", { id = p.id, at = run.clock, hold = hold })
end

-- for every new arena
function newRocks(run: Run): Breaking.Breaking
	local B = GameConfig.Brittle
	return Breaking.new(run.host.layout, if run.level.index == 1 and run.sector <= 2 then B.Gentle else 1, function(p, wear, x, y, z)
		send(run, "Chip", { id = p.id, wear = wear, x = x, y = y, z = z })
	end, function(p)
		crack(run, p, B.Last)
	end)
end

-- nothing breaks in the tutorial and while the gates are open
local function rocksHold(run: Run): boolean
	return run.school ~= nil or run.gate ~= nil
end

local function stepPlatforms(run: Run, dt: number)
	for id, s in run.platforms do
		local _, over = Arena.drop(run.host.layout.platforms[id], s.at, s.hold, run.clock)
		if over then
			run.platforms[id] = nil
		end
	end
	if not rocksHold(run) then
		run.breaking:step(run.host.targets, dt)
	end
	for _, f in run.fighters do
		local t = f.target
		if not f.out and t.y > 4 then
			for _, p in run.host.layout.platforms do
				if p.hold > 0 and not run.platforms[p.id] then
					local x, lift, z = Arena.place(p, run.clock)
					if math.abs(t.x - x) < p.half + 0.8 and math.abs(t.z - z) < p.halfZ + 0.8 and math.abs(t.y - p.top - lift) < 1.2 then
						local surge = run.surge == "on" and p.hold == GameConfig.Platform.HoldTime
						crack(run, p, if surge then GameConfig.Platform.SurgeHoldTime else p.hold)
						break
					end
				end
			end
		end
	end
end

-- ULTIMATES -----------------------------------------------------------------------------------------------------------

-- damage in gun-seconds (a boss loses that many percent of its health instead, see landUlt), freeze seconds, heal part, team heal, safe seconds. The radius is Weapons.ULT_RADIUS
local ULTS = {
	bubble = { damage = 9, push = 120, heal = 0.4 },
	quake = { damage = 16, push = 70 },
	storm = { damage = 18 },
	feast = { damage = 6, push = 60, heal = 1, team = true },
	freeze = { damage = 7, freeze = 4.5 },
	meteor = { damage = 20, push = 40 },
	shadow = { damage = 8, safe = 6, boost = 6 },
	dance = { damage = 5, freeze = 6 },
	rampage = { damage = 6, safe = 6, boost = 6 },
	nova = { damage = 26, push = 90 },
} :: { [string]: { damage: number, push: number?, heal: number?, team: boolean?, freeze: number?, safe: number?, boost: number? } }

-- the press: everybody sees it start, the hero is safe until it lands
local function useUlt(run: Run, f: Fighter)
	if f.ult < 1 or f.ultAt or f.down or run.state ~= "playing" then
		return
	end
	local hero = Weapons.heroById[f.loadout.hero]
	local u = ULTS[hero.ult]
	f.ult = 0
	f.ultAt = run.clock + Weapons.ULT_IMPACT
	f.safeUntil = math.max(f.safeUntil, run.clock + Weapons.ULT_IMPACT + 0.15) -- a tick or two more than it takes
	RunEvent:FireClient(f.player, "Ult", 0)
	send(run, "UltUsed", {
		userId = f.player.UserId,
		hero = hero.id,
		x = f.target.x,
		y = f.target.y,
		z = f.target.z,
		seconds = u.boost or u.freeze or 0,
		at = workspace:GetServerTimeNow(),
	})
end

-- damage of one second of shooting. Without the rampage bonus and the gun cards: ultimates, gadgets and chains stay what they are
local function gunPerSecond(f: Fighter): number
	local gun = Weapons.gunById[f.loadout.gun]
	local level = 1 + (f.loadout.gunLevel - 1) * Weapons.GUN_DAMAGE_PER_LEVEL
	return gun.damage * level * f.calm.damage * gun.rate * gun.count * f.calm.fireRate
end

-- the hit, where the hero stands by now
local function landUlt(run: Run, f: Fighter)
	local hero = Weapons.heroById[f.loadout.hero]
	local u, radius = ULTS[hero.ult], Weapons.ULT_RADIUS[hero.ult]
	local amount = gunPerSecond(f) * u.damage
	-- bosses: a share of their health, whatever the gun, so no ultimate beats one alone. Of the health it has for one player:
	-- a crew brings more ultimates
	local bossShare = u.damage / 100 / (1 + (present(run) - 1) * R.HpPerExtraPlayer)
	for _, e in table.clone(run.horde.list) do
		local dx, dz = e.x - f.target.x, e.z - f.target.z
		if dx * dx + dz * dz < (radius * f.stats.area) ^ 2 then
			if u.freeze and e.weight > 0 then
				e.frozenUntil = run.clock + u.freeze * (if e.weight < 0.2 then 0.4 else 1)
			end
			if u.push then
				push(e, f.target.x, f.target.z, u.push)
			end
			damage(run, e, if e.monster.tier == "boss" or e.final then e.maxHp * bossShare else amount, f)
		end
	end
	if u.safe then
		f.safeUntil = run.clock + u.safe
	end
	if u.heal then
		for _, other in run.fighters do
			if not other.out and (other == f or u.team) then
				if other.down then
					revive(run, other, 0.6)
				else
					setHp(other, other.hp + other.stats.maxHp * u.heal)
				end
			end
		end
	end
end

-- Returns whether one is still on its way: the cards wait for it, so it always lands when the clients show it.
local function stepUlts(run: Run): boolean
	local coming = false
	for _, f in run.fighters do
		if f.ultAt then
			if f.out or f.down then
				f.ultAt = nil
			elseif run.clock >= f.ultAt then
				f.ultAt = nil
				landUlt(run, f)
			else
				coming = true
			end
		end
	end
	return coming
end

-- ENDING --------------------------------------------------------------------------------------------------------------

local function close(run: Run)
	runs[run.id] = nil
	Joins.closed(run.id)
	if run.floor then -- a run that failed to start has none
		run.floor:Destroy()
	end
end

local function goHome(player: Player)
	tagAlong[player] = nil
	for _, name in { "Hp", "MaxHp", "Down", "Armed", "RunId", "RunPlanet", "Ghosts" } do
		player:SetAttribute(name, nil)
	end
	if player.Parent then
		require(script.Parent.HubService).returnPlayer(player)
	end
end

local function detach(f: Fighter)
	if f.out then
		return
	end
	f.out = true
	f.target.alive = false
	runOf[f.player] = nil
	task.spawn(goHome, f.player) -- it waits for the hub to stream in: nobody else has to wait along
end

local function resultFor(run: Run, f: Fighter, win: boolean): any
	local stars = 0
	if win then
		stars = 1 + (if f.revives == f.startRevives and run.startedAt == run.lead then 1 else 0) + (if f.hp >= f.stats.maxHp * 0.5 then 1 else 0)
	end
	local joined = f.joinedAt -- who came later is paid from then on
	return {
		level = run.level.index,
		win = win,
		share = if joined then math.clamp((run.clock - joined) / math.max(run.clock, 1), 0, 1) else nil,
		time = math.floor(run.clock - (joined or run.startedAt)),
		kills = f.kills,
		bosses = f.bosses,
		byMonster = f.byMonster,
		coins = math.floor(f.coins * f.stats.coins),
		jackpot = f.jackpot,
		stars = stars,
	}
end

-- the newest planet anybody who is still here may go to. The others ride along as guests
local function newestOpen(run: Run): number
	local newest = 1
	for _, f in run.fighters do
		local profile = not f.out and DataService.get(f.player)
		newest = math.max(newest, if profile then Planets.open(profile) else 1)
	end
	return newest
end

-- the planet after a win, for all who are still here
local function planetAfter(run: Run): number?
	return if run.level.index < Worlds.COUNT then math.min(run.level.index + 1, newestOpen(run)) else nil
end

local function stillHere(run: Run): { Player }
	local players = {}
	for _, f in run.fighters do
		if not f.out and f.player.Parent == Players then
			table.insert(players, f.player)
		end
	end
	return players
end

-- the planet the crew goes on to: the next one after a win, once more this one after a loss
local function onwardPlanet(run: Run): number?
	local newest = newestOpen(run) -- the leader who had it open may be gone
	return if run.won then run.next and math.min(run.next, newest) else math.min(run.level.index, newest)
end

-- Everybody still here goes on. The first call that may start decides, all later ones find the run closed.
-- False = the planet is too dangerous for the crew, they were told and stay where they are
local function flyOn(run: Run): boolean
	local won, from = run.won, run.level.index
	local to = onwardPlanet(run)
	if not to or won == nil or run.leaving or not runs[run.id] then
		return false
	end
	local here = stillHere(run)
	if #here > 0 and not RunService.canStart(here, to) then
		for _, player in here do
			Remotes.event("Toast"):FireClient(player, Power.refusal(RunService.strongest(here), to), "bad")
		end
		return false
	end
	run.leaving = true
	local late = Joins.take(run.id) -- they come along to the next planet
	local crew: { Player } = {}
	for _, f in run.fighters do
		if not f.out then
			f.out = true
			f.target.alive = false
			runOf[f.player] = nil
			if f.player.Parent == Players then
				table.insert(crew, f.player) -- keeps RunId, so nobody's screen thinks they are home
			end
		end
	end
	close(run)
	if #crew == 0 then
		Joins.drop(late, "THAT GAME ENDED. FLYING ON YOUR OWN!")
		return true
	end
	local ok, problem = pcall(RunService.start, crew, to, if won then from else nil)
	if not ok then
		warn("[Run] could not fly on:", problem)
		for _, player in crew do
			local stuck = runOf[player]
			local f = stuck and fighterOf(stuck, player)
			if stuck and f then
				detach(f)
				if present(stuck) == 0 then
					close(stuck)
				end
			else
				goHome(player)
			end
		end
		Joins.drop(late, "THAT GAME ENDED. FLYING ON YOUR OWN!")
		return true
	end
	local onward = runOf[crew[1]]
	if onward then
		board(onward, late)
	end
	return true
end

-- a crew goes on where the one who got least far has to
local function savedSector(crew: { { player: Player } }, planet: number): number
	local first, counted = Sectors.COUNT, false
	for _, f in crew do
		if not (f :: any).out then
			local save = Progress.saved(f.player, planet)
			if save or tagAlong[f.player] ~= planet then
				first, counted = math.min(first, if save then save.sector else 1), true
			end
		end
	end
	return if counted or #crew == 0 then first else 1
end

-- THE DANGER CAP (shared/Power). A crew counts its strongest member, so a strong friend takes a weak one along.
-- The admin's TEST POWER fits every planet
function RunService.strongest(players: { Player }): number
	local best = 0
	for _, player in players do
		if player:GetAttribute("TestPower") == true then
			return math.huge
		end
		best = math.max(best, Power.of(Progress.loadout(player)))
	end
	return best
end

local function resumes(players: { Player }, planet: number): boolean
	local crew = {}
	for _, player in players do
		table.insert(crew, { player = player })
	end
	return savedSector(crew, planet) > 1
end

-- may this crew start the planet? Going on with a saved one always may
function RunService.canStart(players: { Player }, planet: number): boolean
	return Power.allowed(RunService.strongest(players), planet) or resumes(players, planet)
end

-- the newest planet up to `wanted` that this crew may start
function RunService.pick(players: { Player }, wanted: number): number
	return Power.pick(RunService.strongest(players), wanted, function(planet)
		return resumes(players, planet)
	end)
end

-- where PLAY takes them, never to a planet that is NOT SAFE
function RunService.safest(players: { Player }, wanted: number): number
	return Power.safest(RunService.strongest(players), wanted, function(planet)
		return resumes(players, planet)
	end)
end

-- for the statistics
local function report(run: Run, f: Fighter, how: string, coins: number)
	Progress.runEnded(f.player, run.level.index, run.sector, how, run.clock - run.startedAt)
	Journal.ended(f.player, run.level.index, run.sector, how, coins, f.trail)
end

function RunService.finish(run: Run, win: boolean)
	if not runs[run.id] or run.won ~= nil then
		return
	end
	run.state = "ending"
	run.won = win
	local results = {} -- everybody is paid first: the wins decide where the crew may go
	for _, f in run.fighters do
		if not f.out then
			local ok, rewards = pcall(Progress.finishRun, f.player, resultFor(run, f, win))
			report(run, f, if win then "Won" else "Died", if ok then rewards.coins else 0)
			if ok then
				results[f] = rewards
			else
				warn("[Run] rewards failed:", rewards)
			end
		end
	end
	run.next = if win then planetAfter(run) else nil
	if win and not run.next then
		Joins.drop(Joins.take(run.id), "THEY FINISHED THE LAST PLANET. FLYING ON YOUR OWN!")
	end
	Joins.refresh(run.id)
	local here = stillHere(run)
	local power = RunService.strongest(here)
	local to = onwardPlanet(run)
	local locked = to ~= nil and #here > 0 and not RunService.canStart(here, to)
	local onward = run.next ~= nil and not locked
	local choose = onward and Sectors.Short[run.level.index] ~= nil
	local seconds = if choose then CHOOSE_AFTER elseif onward then FLY_AFTER else HOME_AFTER
	local team = {}
	for _, f in run.fighters do
		table.insert(team, { name = f.player.DisplayName, userId = f.player.UserId, kills = f.kills })
	end
	for _, f in table.clone(run.fighters) do
		if not f.out then
			RunEvent:FireClient(f.player, "End", {
				win = win,
				time = math.floor(run.clock - run.startedAt),
				kills = f.kills,
				team = team,
				level = run.level.index,
				rewards = results[f],
				next = run.next,
				locked = locked, -- the planet FLY or TRY AGAIN goes to is too dangerous for this crew
				power = power,
				sector = if win then nil else savedSector(run.fighters, run.level.index), -- where TRY AGAIN goes on
				choose = choose, -- CONTINUE or HUB, nobody flies on by themself
				seconds = seconds,
			})
		end
	end
	-- whoever does not press anything flies on after a win and goes home otherwise
	task.delay(seconds, function()
		if onward and not choose and flyOn(run) then
			return
		end
		if runs[run.id] then
			for _, f in run.fighters do
				detach(f)
			end
			close(run)
		end
	end)
end

-- the big ones are as tough as the crew is large
local function rescale(run: Run, before: number, after: number)
	local share = (1 + (after - 1) * R.HpPerExtraPlayer) / (1 + (before - 1) * R.HpPerExtraPlayer)
	for _, e in run.horde.list do
		if e.monster.tier ~= "regular" then
			e.hp *= share
			e.maxHp *= share
		end
	end
end

local function leave(run: Run, f: Fighter, _: any?)
	if not run.school and run.won == nil and (run.state ~= "loading" or run.clock > run.startedAt) then
		-- leaving early still pays for what was done, and a beaten boss stays beaten
		local ok, rewards = pcall(Progress.finishRun, f.player, resultFor(run, f, run.state == "ending"))
		report(run, f, if run.state == "ending" then "Won" elseif f.down then "Died" else "Left", if ok then rewards.coins else 0)
	end
	local before = present(run)
	run.skills:leave(f)
	run.swings:leave(f)
	run.powerups:leave(f)
	detach(f)
	local left = present(run)
	send(run, "Left", { userId = f.player.UserId, name = f.player.DisplayName })
	if left == 0 then
		close(run)
	elseif left < before then
		rescale(run, before, left)
	end
end

-- could anybody of a crew that is down still use a revive?
local function hope(run: Run): boolean
	for _, f in run.fighters do
		if not f.out and not f.arriving and not f.gaveUp and (f.revives > 0 or Progress.hasBoost(f.player, "Revive")) then
			return true
		end
	end
	return false
end

-- somebody is flying in to help. Nobody waits for them once the whole crew gave up
local function rescuer(run: Run): Fighter?
	local wanted, others, coming = false, false, nil
	for _, f in run.fighters do
		if not f.out then
			if f.arriving then
				coming = f
			else
				others = true
				wanted = wanted or not f.gaveUp
			end
		end
	end
	return if wanted or not others then coming else nil -- the crew may have left meanwhile: then the run is theirs
end

-- the monsters slow down for a rescue, and wake up again after it
local function calm(run: Run, dt: number, helping: boolean)
	local now, step = run.host.calm or 1, (1 - P.ReviveCalm) * dt / P.ReviveCalmIn
	run.host.calm = if helping then math.max(now - step, P.ReviveCalm) else math.min(now + step, 1)
end

local function stepFallen(run: Run, dt: number)
	local standing = false
	for _, f in run.fighters do
		if not f.out and not f.down and not f.arriving then
			standing = true
		end
	end
	if standing then
		run.downSince, run.helpComing = nil, nil
		run.settled = 0
		local helpers: { [Fighter]: number } = {} -- and how long it still takes
		for _, f in run.fighters do
			if f.down and not f.out then
				local helped = false
				local near: { Fighter } = {}
				for _, other in run.fighters do
					if other ~= f and not other.out and not other.down and not other.arriving then
						if (other.target.x - f.target.x) ^ 2 + (other.target.z - f.target.z) ^ 2 < (P.ReviveRange + P.ReviveLate) ^ 2 then
							helped = true
							table.insert(near, other)
						end
					end
				end
				f.reviveAt = math.max(f.reviveAt + (if helped then dt else -dt * P.ReviveFade), 0)
				f.player:SetAttribute("Reviving", if helped then math.floor(f.reviveAt / P.ReviveTime * 15) / 15 else 0) -- in steps: everybody on the server gets it
				if f.reviveAt >= P.ReviveTime then
					revive(run, f, 0.5)
					for _, other in near do -- a moment to get away
						other.safeUntil = math.max(other.safeUntil, run.clock + P.HelperSafe)
						other.helping = false
						send(run, "Safe", { userId = other.player.UserId, seconds = P.HelperSafe })
					end
				else
					for _, other in near do
						helpers[other] = math.max(helpers[other] or 0, P.ReviveTime - f.reviveAt)
					end
				end
			end
		end
		calm(run, dt, next(helpers) ~= nil)
		for _, f in run.fighters do
			local left = helpers[f]
			if left then
				f.safeUntil = math.max(f.safeUntil, run.clock + 0.2) -- only as long as they stay
			end
			if f.helping ~= (left ~= nil) then
				f.helping = left ~= nil
				if left or run.clock > f.safeUntil - 0.3 then
					send(run, "Safe", { userId = f.player.UserId, seconds = if left then left + P.HelperSafe else 0 })
				end
			end
		end
	else
		local now, helper = os.clock(), rescuer(run)
		if helper then -- the count begins when nobody is on the way any more
			if not run.helpComing then
				run.helpComing, run.downSince = true, now
				send(run, "Fallen", { seconds = math.max((helper.arriving :: number) - now, 1), hope = true, help = helper.player.DisplayName })
			end
			return false
		elseif run.helpComing then
			run.helpComing, run.downSince = nil, nil
		end
		local chance = hope(run)
		if not run.downSince then
			run.downSince = now
			send(run, "Fallen", { seconds = if chance then R.FallTime else R.WipeTime, hope = chance })
		end
		if now - run.downSince :: number > (if chance then R.FallTime else R.WipeTime) then
			RunService.finish(run, false)
		end
	end
	return standing
end

-- STEP ------------------------------------------------------------------------------------------------------------------

local function readPositions(run: Run)
	for _, f in run.fighters do
		if not f.out then
			local character = f.player.Character
			local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
			if root then
				local at = root.Position - run.origin
				f.target.x, f.target.y, f.target.z = at.X, math.max(at.Y - 3, 0), at.Z
			end
		end
	end
end

local function sync(run: Run)
	local boss = run.bossId and run.horde.byId[run.bossId]
	send(run, "Sync", {
		clock = run.clock,
		kills = run.totalKills,
		xp = run.xp,
		need = GameConfig.xpFor(run.playerLevel + run.pendingLevels),
		level = run.playerLevel,
		full = run.gained >= R.LevelsPerSector and run.pendingLevels == 0,
		surge = run.surge,
		sector = run.sector,
		left = if run.bossCalled or run.school then nil else math.max(run.left, alive(run)),
		all = if run.bossCalled or run.school then nil else run.need,
		boss = if boss then boss.hp / boss.maxHp else nil,
	})
	for _, f in run.fighters do
		if not f.out then
			RunEvent:FireClient(f.player, "Self", { coins = f.coins + f.jackpot, kills = f.kills, revives = f.revives })
		end
	end
end

local function flush(run: Run)
	if #run.horde.spawned > 0 then
		sendRaw(run, SpawnEvent, Protocol.packSpawns(run.horde.spawned))
		table.clear(run.horde.spawned)
	end
	if #run.kills > 0 then
		sendRaw(run, KillEvent, Protocol.packKills(run.kills))
		table.clear(run.kills)
	end
	run.golden:announce()
	for _, f in run.fighters do
		if not f.out and f.ult ~= f.ultTold then -- once a tick, however many monsters fell
			f.ultTold = f.ult
			RunEvent:FireClient(f.player, "Ult", f.ult)
		end
	end
end

local function snapshot(run: Run)
	if run.clock >= run.snapshotAt - 0.001 then -- the clock is a sum of small steps and never quite even
		run.snapshotAt = math.max(run.snapshotAt, run.clock - 0.05) + 1 / R.SnapshotRate
		local list = run.horde.list
		for from = 1, #list, Protocol.SNAPSHOT_MAX do
			sendRaw(run, SnapshotEvent, Protocol.packSnapshot(run.clock, list, from, math.min(from + Protocol.SNAPSHOT_MAX - 1, #list)))
		end
	end
end

-- the clock, the monsters and the platforms
local function stepWorld(run: Run, dt: number)
	run.clock += dt
	run.host.clock = run.clock
	run.horde:step(dt)
	for _, e in table.clone(run.horde.list) do
		if e.hp <= 0 then
			kill(run, e, nil) -- blew itself up
		end
	end
	stepPlatforms(run, dt)
end

local function step(run: Run, dt: number)
	readPositions(run)
	for _, f in run.fighters do
		f.target.shelter = if f.down and not f.out then f.target.shelter or 0 else nil
	end
	if run.state == "loading" then
		local all = true
		for _, f in run.fighters do
			all = all and (f.loaded or f.out or (f.arriving ~= nil and run.clock > run.startedAt))
		end
		if all or os.clock() > run.loadBy then
			beginSector(run)
		else
			Joins.note(run)
		end
		return
	elseif run.state == "gate" then
		flush(run)
		Joins.land(run)
		stepGate(run)
		return
	elseif run.state == "cards" then
		Joins.land(run)
		stepCards(run)
		return
	end

	local fighting = run.state == "playing"
	if fighting then
		if Joins.count(run.id) > 0 then -- held while the crew picked cards
			board(run, Joins.take(run.id))
		end
		Joins.land(run)
		if not stepFallen(run, dt) then
			if run.state == "playing" and run.settled < P.ShelterTime then -- the last one down gets their bubble too
				run.settled += dt
				stepWorld(run, dt)
				snapshot(run)
			end
			flush(run)
			return -- everyone is down: the world waits for a revive
		end
		local school = run.school
		if not school then
			stepWaves(run, dt)
		elseif school:step() and not school.again then
			endSchool(run)
		end
		if run.gate then -- the sector ended in this very step
			flush(run)
			return
		end
		if not run.school then
			run.lairs:step(dt, not run.bossCalled and run.left > run.need * Sectors.SurgeLeft)
			run.chests:step()
		end
	end
	stepWorld(run, dt)
	local ultComing = run.state == "playing" and stepUlts(run)
	if run.state == "playing" then
		run.skills:step(dt)
		run.swings:step(dt)
		Geysers.step(run.horde, run.host, dt, run.wake)
		if not run.school then
			run.golden:step(run.bossCalled)
			run.powerups:step()
		end
		run.legends:step()
		run.rampage:step(dt)
	else
		run.skills:clear()
		run.swings:clear()
		run.legends:clear()
		run.rampage:clear()
		run.powerups:clear()
	end
	for _, f in run.fighters do
		if not f.out and not f.down and f.stats.regen > 0 and f.hp < f.stats.maxHp then
			setHp(f, f.hp + f.stats.regen * dt)
		end
	end
	flush(run)
	snapshot(run)
	if run.clock >= run.syncAt then
		run.syncAt = run.clock + 0.5
		sync(run)
		recycle(run)
	end
	local wait = R.CardGap + (if run.rampage:anyOverdrive() then GameConfig.Rampage.HoldCards else 0)
	local allowed = not run.school or run.playerLevel == 1 -- one card break is a lesson, the next ones wait
	if fighting and allowed and not ultComing and not anyDown(run) and run.pendingLevels > 0 and run.clock - run.cardsAt > wait then
		openCards(run)
	end
end

-- STARTING ----------------------------------------------------------------------------------------------------------------

local function buildFloor(run: Run): Folder
	local folder = Instance.new("Folder")
	folder.Name = `Run_{run.id}`
	local part = Instance.new("Part")
	part.Name = "Floor"
	part.Anchored = true
	part.Transparency = 1
	part.Size = Vector3.new(Arena.HALF * 2 + 160, 4, Arena.HALF * 2 + 160)
	part.CFrame = CFrame.new(run.origin - Vector3.new(0, 2, 0))
	part.Parent = folder
	folder.Parent = workspace.Runs
	return folder
end

-- a player becomes a hero of this run: loadout (with helper power on a planet they have not reached), health, revives
local function enlist(run: Run, player: Player, index: number): Fighter
	Joins.forget(player)
	local level = run.level
	local profile = DataService.get(player)
	local loadout: Stats.Loadout = Progress.loadout(player)
	if profile and Planets.open(profile) < level.index then
		loadout = Helper.raise(loadout, level.index)
	elseif player:GetAttribute("TestPower") == true then -- admin menu
		loadout = Helper.raise(loadout, level.index, 1)
	end
	local revives = R.FreeRevives + (if MonetizationService.has(player, "EXTRA_REVIVE") then 1 else 0)
	local cards = {}
	local hero = Weapons.heroById[loadout.hero]
	if hero and hero.ability then
		cards[hero.ability] = 1
	end
	local target = { x = (index - 1) * 5, y = 0, z = 26, alive = true, key = nil :: any }
	local f = {
		player = player,
		index = index,
		target = target,
		loadout = loadout,
		cards = cards,
		stats = Stats.compute(loadout, cards),
		calm = Stats.compute(loadout, cards),
		hp = 0,
		hurtAt = -10,
		guard = Guard.new(),
		dashAt = -100,
		landedAt = -100,
		safeUntil = 2,
		down = false,
		out = false,
		loaded = false,
		through = false,
		onward = false,
		revives = revives,
		startRevives = revives,
		reviveAt = 0,
		helping = false,
		gaveUp = false,
		ult = 0,
		ultTold = 0,
		kills = 0,
		coins = 0,
		jackpot = 0,
		bosses = 0,
		byMonster = {},
		budget = {},
		claimed = {},
		rerolls = R.Rerolls,
		dry = 0,
		pending = 0,
		slamAt = -10,
	} :: any
	target.key = f
	f.skills = run.skills:join(f, profile)
	table.insert(run.fighters, f)
	table.insert(run.host.targets, target)
	runOf[player] = run
	player:SetAttribute("RunId", run.id)
	player:SetAttribute("RunPlanet", level.index)
	player:SetAttribute("Down", false)
	player:SetAttribute("Ghosts", nil)
	player:SetAttribute("Armed", true)
	setHp(f, f.stats.maxHp)
	return f
end

local function crewEntry(f: Fighter): { [string]: any }
	return { userId = f.player.UserId, name = f.player.DisplayName, index = f.index, loadout = f.loadout, cards = f.cards, skills = f.skills }
end

local function startData(run: Run, from: number?): { [string]: any }
	local team = {}
	for _, f in run.fighters do
		if not f.out then
			table.insert(team, crewEntry(f))
		end
	end
	return {
		id = run.id,
		level = run.level.index,
		seed = run.seed,
		origin = run.origin,
		length = run.length,
		team = team,
		from = from,
		sector = run.sector,
		twist = run.twists[run.sector] and run.twists[run.sector].id,
		clock = run.clock,
		playerLevel = run.playerLevel,
		lead = run.lead,
		school = if run.school then (if run.school.again then "again" else "first") else nil,
	}
end

local function place(run: Run, f: Fighter)
	task.spawn(function()
		local spot = run.origin + Vector3.new(f.target.x, 3.5, f.target.z)
		pcall(f.player.RequestStreamAroundAsync, f.player, spot, 4)
		local character = f.player.Character
		if character and runOf[f.player] == run then
			character:PivotTo(CFrame.new(spot))
		end
	end)
end

-- the lowest place of 1 to 4 that nobody has. Whoever left is cleared away when the list is full
local function freeIndex(run: Run, player: Player): number?
	for i = #run.fighters, 1, -1 do
		local f = run.fighters[i]
		if f.out and (f.player == player or #run.fighters >= GameConfig.MaxParty) then
			table.remove(run.fighters, i)
			local at = table.find(run.host.targets, f.target)
			if at then
				table.remove(run.host.targets, at)
			end
		end
	end
	for index = 1, GameConfig.MaxParty do
		local taken = false
		for _, f in run.fighters do
			taken = taken or (not f.out and f.index == index)
		end
		if not taken then
			return index
		end
	end
	return nil
end

-- everything that happened before a newcomer came: what lies and walks about right now. Their client keeps these until
-- its arena stands, and everything that follows after them
local function replay(run: Run, player: Player)
	local function tell(name: string, data: any)
		RunEvent:FireClient(player, name, data)
	end
	local monsters = {}
	for _, e in run.horde.list do
		table.insert(monsters, { id = e.id, kind = e.kind, hp = e.maxHp, x = e.x, z = e.z, scale = e.scale })
	end
	if #monsters > 0 then
		SpawnEvent:FireClient(player, Protocol.packSpawns(monsters))
	end
	for id, wear in run.breaking.wear do
		tell("Chip", { id = id, wear = wear })
	end
	for id, p in run.platforms do
		tell("Platform", { id = id, at = p.at, hold = p.hold })
	end
	local boss = run.bossId and run.horde.byId[run.bossId]
	if boss then
		tell("Boss", { id = boss.id, kind = boss.kind, final = true })
		local phase = if boss.hp > boss.maxHp * 0.66 then 1 elseif boss.hp > boss.maxHp * 0.33 then 2 else 3
		if phase > 1 and boss.monster.tier == "boss" then
			tell("BossPhase", { phase = phase, x = boss.x, z = boss.z })
		end
	end
	for _, lair in run.lairs.list do
		local member = next(lair.members)
		if lair.kind == "den" then
			tell("Lair", { what = "open", id = lair.id, kind = lair.kind, x = lair.x, z = lair.z, radius = GameConfig.Lairs.DenRadius })
			if lair.awake then
				tell("Lair", { what = "wake", id = lair.id, kind = lair.kind, x = lair.x, z = lair.z })
			end
		elseif lair.kind == "thief" and member then
			tell("Lair", { what = "open", id = lair.id, kind = lair.kind, enemy = member.id })
		end
	end
	for id in run.chests.open do
		tell("Chest", { id = id, quiet = true })
	end
	for _, item in run.powerups.items do
		tell("Power", { what = "spawn", id = item.id, kind = item.kind, x = item.x, z = item.z, seconds = math.max(item.ends - run.clock, 0) })
	end
	local golden = run.golden.enemy
	if golden and not run.golden.fresh then
		tell("Golden", { state = "spawn", id = golden.id, at = run.origin + Vector3.new(golden.x, golden.y, golden.z), coins = 0 })
	end
	if run.surge then
		tell("Surge", { phase = run.surge, seconds = if run.surge == "on" then 0 else math.max(run.surgeAt - run.clock, 0) })
	end
end

function board(run: Run, players: { Player })
	for _, player in players do
		local index = freeIndex(run, player)
		if not index or runOf[player] then
			Joins.drop({ player }, "THAT GAME FILLED UP. FLYING ON YOUR OWN!")
			continue
		end
		if run.state == "playing" then
			flush(run) -- what is new goes out first, so the newcomer does not get it twice
		end
		local before = present(run)
		local f = enlist(run, player, index)
		rescale(run, before, present(run))
		tagAlong[player] = run.level.index
		f.joinedAt = run.clock
		f.arriving = os.clock() + TRIP_TIME + 15
		f.target.alive = false
		f.safeUntil = run.clock + 2
		Joins.catchUp(f.cards, run.playerLevel - 1, cardCount(player), f.loadout.gun, run.rng)
		refreshStats(f)
		run.loadBy = math.max(run.loadBy, os.clock() + TRIP_TIME)
		Journal.started(player, run.level.index, "Joined", present(run))
		RunEvent:FireClient(player, "Start", startData(run, 0)) -- they fly there from the hub
		replay(run, player)
		for _, other in run.fighters do
			if other ~= f and not other.out then
				RunEvent:FireClient(other.player, "Incoming", { userId = player.UserId, name = player.DisplayName })
				RunEvent:FireClient(other.player, "Joined", crewEntry(f))
			end
		end
		place(run, f)
	end
end

function RunService.isPlaying(player: Player): boolean
	return runOf[player] ~= nil
end

-- `from` = the planet they stand on (0 = the hub): the clients play the flight while the arena builds. Nil = no trip.
-- `again` = one player wants to see the film and the training once more
function RunService.start(players: { Player }, levelIndex: number, from: number?, again: boolean?)
	nextRun += 1
	local slot = 1
	local used = {}
	for _, r in runs do
		used[(r :: any).slot] = true
	end
	while used[slot] do
		slot += 1
	end
	local A = GameConfig.Arena
	local level = Worlds.level(levelIndex)
	local seed = math.random(1, 1000000)
	local crew = {}
	for _, player in players do
		table.insert(crew, { player = player })
	end
	local sector = if again then 1 else savedSector(crew, levelIndex)
	local run = {
		id = nextRun,
		slot = slot,
		level = level,
		origin = Vector3.new((slot - 1) * A.Spacing, A.OriginY, A.OriginZ),
		fighters = {},
		state = "loading",
		clock = 0,
		length = R.Length * Sectors.fights(level.index) / Sectors.FIGHTS,
		need = 1,
		left = 1,
		crew = 1,
		clearedAt = 0,
		accumulator = (beat + slot % 3 * TICK / 3) % TICK, -- runs take turns, they do not all step in the same frame
		snapshotAt = 0,
		settled = 0,
		syncAt = 0,
		spawnDebt = 0,
		startedAt = 0,
		lead = 0,
		sector = sector,
		twists = Sectors.plan(level.index, level.regulars),
		bigs = {},
		ringAt = 0,
		ringed = false,
		surgeAt = 0,
		bossCalled = false,
		platforms = {},
		breaking = nil :: any,
		kills = {},
		gems = {},
		totalKills = 0,
		xp = 0,
		playerLevel = 1,
		pendingLevels = 0,
		gained = 0,
		cardsEnd = 0,
		cardsAt = -100,
		loadBy = os.clock() + (if from then TRIP_TIME else LOAD_TIME),
		leaving = false,
		rng = Random.new(),
		seed = seed,
	} :: any
	if sector < Sectors.COUNT and sector > 1 then -- they took a gate and went home: it is still that sector, and still its prize
		for _, f in crew do
			local save = Progress.saved(f.player, levelIndex)
			local door = if save and save.sector == sector then save.door else nil
			if door and door.twist then
				run.twists[sector], run.door = Sectors.byId[door.twist], door
				break
			end
		end
	end
	local host = {
		layout = Arena.make(seed, level.world, sector),
		planet = level.index,
		power = level.power,
		clock = 0,
		plan = 0,
		targets = {},
		send = function(name, data)
			send(run, name, data)
		end,
		hurt = function(target, amount, boss)
			hurt(run, target, amount, boss)
		end,
		dropOf = function(id)
			return dropOf(run, id)
		end,
		ambush = function(x, z)
			if #run.horde.list >= mostEnemies(run) or not run.bossCalled and not run.school and alive(run) >= run.left then
				return nil
			end
			local regulars = run.level.regulars
			for _ = 1, 6 do
				local model = regulars[run.rng:NextInteger(1, #regulars)]
				local role = Monsters.byName[model].role
				if role ~= "flyer" and role ~= "leaper" and role ~= "shooter" then
					local weak = swarm(run)
					return run.horde:spawn(model, x, z, {
						hpScale = (1 + run.host.plan / 60 * R.HpPerMinute) * (if weak then weak.hp else 1),
						most = if weak then weak.most else nil,
					})
				end
			end
			return nil
		end,
		camped = function(target, heat)
			for _, f in run.fighters do
				if f.target == target and not f.out then
					RunEvent:FireClient(f.player, "Camp", { heat = heat })
				end
			end
		end,
		shot = function(x, y, z, big)
			return not rocksHold(run) and run.breaking:shot(x, y, z, big)
		end,
		jolt = function(x, z, radius, low, high, boss)
			if not rocksHold(run) then
				run.breaking:blast(x, z, radius, low, high, boss)
			end
		end,
		smash = function(x, z, radius)
			for _, p in run.host.layout.platforms do
				local px, _, pz = Arena.place(p, run.clock)
				if p.hold > 0 and not run.platforms[p.id] and (px - x) ^ 2 + (pz - z) ^ 2 < (radius + 4) ^ 2 then
					crack(run, p, 0.2)
				end
			end
		end,
		summon = function(count, x, z)
			for _ = 1, count * math.max(present(run), 1) do
				local model = level.regulars[math.random(1, #level.regulars)]
				run.horde:spawn(model, x + math.random(-12, 12), z + math.random(-12, 12), { hpScale = 1 + run.host.plan / 60 * R.HpPerMinute })
			end
		end,
	} :: Horde.Host
	run.host = host
	run.breaking = newRocks(run)
	run.horde = Horde.new(host)
	run.lairs = Lairs.new({
		horde = run.horde,
		host = host,
		regulars = level.regulars,
		length = run.length,
		crew = function()
			return math.max(present(run), 1)
		end,
		pay = function(coins)
			for _, f in run.fighters do
				if not f.out then
					f.coins += coins
				end
			end
		end,
		gone = function(e)
			run.horde:remove(e)
			table.insert(run.kills, { id = e.id, killer = 0, gem = 0, coins = 0 })
		end,
	})
	local function seconds(e: Horde.Enemy, amount: number, f: any)
		if run.state == "playing" and run.horde.byId[e.id] == e then
			damage(run, e, gunPerSecond(f) * amount, if f.out then nil else f)
		end
	end
	local function tell(f: any, name: string, data: any)
		if not f.out then
			RunEvent:FireClient(f.player, name, data)
		end
	end
	run.legends = Legends.new({
		horde = run.horde,
		host = host,
		origin = run.origin,
		fighters = run.fighters,
		damage = seconds,
		push = push,
		heal = function(f, amount)
			setHp(f, f.hp + amount)
		end,
	})
	run.rampage = Rampage.new({
		horde = run.horde,
		host = host,
		origin = run.origin,
		fighters = run.fighters,
		tell = tell,
		apply = function(f, bonus)
			f.cards[Stats.RAMPAGE] = if bonus > 0 then bonus else nil
			refreshStats(f)
			send(run, "Build", { userId = f.player.UserId, cards = f.cards })
		end,
		reward = function(coins, xp)
			run.lairs.world.pay(coins)
			addXp(run, xp)
		end,
	})
	run.chests = Chests.new({
		host = host,
		pay = run.lairs.world.pay,
		grow = function(share)
			addXp(run, GameConfig.xpFor(run.playerLevel) * share * (1 + (present(run) - 1) * R.SpawnPerExtraPlayer))
		end,
		tell = function(d)
			send(run, "Chest", d)
		end,
	})
	run.golden = Golden.new({
		horde = run.horde,
		host = host,
		origin = run.origin,
		regulars = level.regulars,
		length = run.length,
		crew = function()
			return present(run)
		end,
		pay = function(coins)
			for _, f in run.fighters do
				if not f.out then
					f.jackpot += coins
				end
			end
		end,
		gone = run.lairs.world.gone,
	})
	run.powerups = Powerups.new({
		horde = run.horde,
		host = host,
		lairs = run.lairs,
		fighters = run.fighters,
		heal = function(f, amount)
			setHp(f, f.hp + amount)
		end,
		bonus = function(f, kind, on)
			f.cards[Stats.powerCard(kind)] = if on then 1 else nil
			refreshStats(f)
			send(run, "Build", { userId = f.player.UserId, cards = f.cards })
		end,
		gunPerSecond = gunPerSecond,
		damage = function(e, amount, f)
			if run.state == "playing" and run.horde.byId[e.id] == e then
				damage(run, e, amount, f)
			end
		end,
		push = push,
	})
	local function wakeUp(e: Horde.Enemy)
		if run.lairs then
			run.lairs:wake(e)
		end
	end
	run.wake = wakeUp
	run.skills = Skills.new({ horde = run.horde, host = host, wake = wakeUp, damage = seconds })
	run.swings = Swings.new({
		horde = run.horde,
		host = host,
		wake = wakeUp,
		damage = seconds,
		tell = tell,
		reward = function(f, coins, ult)
			f.coins += coins
			if f.ult < 1 and not f.ultAt then
				f.ult = math.min(f.ult + ult, 1)
			end
		end,
	})

	local firstTime = #players == 1
	local guests: { Fighter } = {} -- joined this planet late and have no cards of their own for this sector
	for i, player in players do
		if runOf[player] then
			continue
		end
		local profile = DataService.get(player)
		local f = enlist(run, player, i)
		local save = if sector > 1 then Progress.saved(player, level.index) else nil
		if save then
			for id, count in save.cards do
				f.cards[id] = count
			end
			refreshStats(f)
			if run.playerLevel == 1 or save.level < run.playerLevel then
				run.playerLevel, run.xp = save.level, save.xp
			end
		elseif sector > 1 and tagAlong[player] == level.index then
			table.insert(guests, f)
		end
		if not profile or profile.stats.runs > 0 then
			firstTime = false
		end
	end
	for _, f in guests do
		f.joinedAt = sectorEnd(run, sector - 1)
		Joins.catchUp(f.cards, run.playerLevel - 1, cardCount(f.player), f.loadout.gun, run.rng)
		refreshStats(f)
	end
	if #run.fighters == 0 then
		return -- everybody was busy already
	end
	run.floor = buildFloor(run)
	runs[run.id] = run
	local gentle = if firstTime then 1 else level.index + 1
	run.hurtScale, run.hurtScaleCrew = R.DamageScale[gentle] or 1, R.DamageScaleCrew[gentle] or 1
	if firstTime then
		run.length = R.FirstRunLength * Sectors.fights(level.index) / Sectors.FIGHTS
		run.lairs.world.length = run.length
		run.golden.world.length = run.length
	end
	if sector > 1 then -- a saved planet: everything that counts seconds starts later
		local at = sectorEnd(run, sector - 1)
		run.startedAt, run.clock, host.clock, host.plan = at, at, at, at
		run.snapshotAt, run.syncAt, run.cardsAt = at, at, at - 100
		run.golden.done = at >= run.golden.part * run.length
		for _, f in run.fighters do
			f.safeUntil = at + 2
		end
	end

	local pupil = DataService.get(run.fighters[1].player)
	if again or (firstTime and level.index == 1 and sector == 1 and pupil and pupil.tutorial < GameConfig.School.Done) then
		run.school = School.new({ horde = run.horde, host = host, regulars = level.regulars }, again == true)
		run.loadBy += FILM_TIME
		if not again then
			Progress.tutorial(run.fighters[1].player, run.school.id, 1)
		end
	end

	for _, f in run.fighters do
		if run.school then
			Journal.training(f.player)
		else
			Journal.started(f.player, level.index, if sector > 1 then "Resumed" else "New", #run.fighters)
		end
	end
	send(run, "Start", startData(run, from))
	for _, f in run.fighters do
		place(run, f)
	end
end

-- MESSAGES -------------------------------------------------------------------------------------------------------------------

local ACTIONS: { [string]: (Run, Fighter, any) -> () } = {
	-- the arena stands and the hero has landed in it. Until then nothing can hurt them
	Loaded = function(run, f)
		if not f.loaded then
			f.loaded = true
			f.safeUntil = math.max(f.safeUntil, run.clock + 2)
		end
	end,
	PickCard = function(run, f, i)
		if run.state == "cards" and type(i) == "number" then
			pick(run, f, i)
		end
	end,
	Reroll = function(run, f)
		if run.state == "cards" and f.offer and (f.rerolls > 0 or Progress.useBoost(f.player, "Reroll")) then
			f.rerolls = math.max(f.rerolls - 1, 0)
			deal(run, f, true)
		end
	end,
	Ult = useUlt,
	-- client/Coach begins a lesson, or says that the training is over
	Lesson = function(run, f, name)
		local school = run.school
		if not school or run.state ~= "playing" then
			return
		elseif name == "Over" then
			if not school.again then -- the other way it ends is Leave
				endSchool(run)
			end
		elseif school:teach(name) and name == "Ult" and not f.ultAt then
			f.ult = 1
		end
	end,
	-- how far the first training is: 1 = the film, 2 = the first lesson ... the last = all of it was done, nothing skipped
	Taught = function(run, f, at)
		local school = run.school
		if school and not school.again and at == school.reached + 1 and GameConfig.School.Steps[at] then
			school.reached = at
			Progress.tutorial(f.player, school.id, at)
		end
	end,
	Dash = function(run, f)
		if run.state == "playing" and not f.down and os.clock() - f.dashAt >= P.DashSafeEvery then
			f.dashAt = os.clock()
			f.safeUntil = math.max(f.safeUntil, run.clock + P.DashSafe)
		end
	end,
	-- a slam hit the ground
	Slammed = function(run, f)
		if run.state == "playing" and not f.down and os.clock() - f.landedAt >= P.SlamSafeEvery then
			f.landedAt = os.clock()
			f.safeUntil = math.max(f.safeUntil, run.clock + P.SlamSafe)
		end
	end,
	Hook = function(run, f, data)
		if run.state == "playing" then
			run.skills:hook(f, data)
		end
	end,
	-- a hook anchor. Letting go counts at any time, also during cards
	Swing = function(run, f, data)
		if run.state == "playing" or (type(data) == "table" and data.id == 0) then
			run.swings:use(f, data)
		end
	end,
	Gadget = function(run, f, data)
		if run.state == "playing" then
			run.skills:gadget(f, data)
		end
	end,
	Hole = function(run, f, data)
		-- a black hole was opened: monsters are dragged on the server
		local level = f.cards.BlackHole
		if level and type(data) == "table" and type(data.x) == "number" and type(data.z) == "number" and #run.horde.holes < 8 then
			local a = Weapons.abilityById.BlackHole
			run.horde:addHole(data.x, data.z, a.radius[level] * f.stats.area, a.duration[level] * f.stats.duration)
		end
	end,
	Revive = function(run, f)
		if f.down and run.state == "playing" and (f.revives > 0 or Progress.useBoost(f.player, "Revive")) then
			f.revives = math.max(f.revives - 1, 0)
			revive(run, f, 0.7)
		end
	end,
	Onward = function(run, f, data)
		if run.gate and run.gate.doors[data] then
			f.onward = data
		end
	end,
	GiveUp = function(run, f)
		if f.down and run.downSince then
			f.gaveUp = true
		end
	end,
	FlyNext = function(run)
		flyOn(run)
	end,
	Leave = leave,
}

local function onAction(player: Player, name: any, data: any)
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	local action = ACTIONS[name]
	if run and f and action then
		action(run, f, data)
	end
end

-- a bought revive (MonetizationService calls this)
function RunService.paidRevive(player: Player)
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	if run and f and f.down and run.state == "playing" then
		revive(run, f, 1)
	end
end

-- for admins: the run counts as beaten right now
function RunService.win(player: Player): boolean
	local run = runOf[player]
	if not run or run.won ~= nil then
		return false
	end
	RunService.finish(run, true)
	return true
end

-- for the admin menu only: on to the next sector, or to the next phase of the final monster
function RunService.skip(player: Player): boolean
	local run = runOf[player]
	if run and run.gate then
		run.gate.ends = 0
		return true
	elseif not run or run.state ~= "playing" then
		return false
	end
	local boss = run.bossId and run.horde.byId[run.bossId]
	if boss then
		boss.hp = math.min(boss.hp, boss.maxHp * (if boss.hp > boss.maxHp * 0.66 then 0.65 elseif boss.hp > boss.maxHp * 0.33 then 0.32 else 0.02))
	elseif not run.bossCalled then
		run.left = 0
		sweep(run)
	end
	return true
end

-- for the admin menu only
function RunService.giveCard(player: Player, id: string, level: number): boolean
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	local base = string.gsub(id, "!$", "")
	local known = Weapons.abilityById[base] or Weapons.passiveById[id] or Weapons.gunCardById[id] or id == Weapons.GUN_EVOLVED
	if not run or not f or not known then
		return false
	end
	f.cards[id] = level
	refreshStats(f)
	send(run, "Build", { userId = player.UserId, cards = f.cards })
	return true
end

-- for the admin menu only: puts a power-up on the floor in front of the player
function RunService.power(player: Player, kind: string): boolean
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	if not run or not f or run.state ~= "playing" or not GameConfig.Powerups.Kinds[kind] then
		return false
	end
	run.powerups:put(kind, f.target.x, f.target.z + (if f.target.z > 0 then -14 else 14)) -- towards the middle, never into the wall
	return true
end

-- the character was reset or destroyed
function RunService.leave(player: Player)
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	if run and f then
		leave(run, f)
	end
end

-- the runs as server/Joins sees them
local function rooms(): { Joins.Room }
	local list = {}
	for _, run in runs do
		local members: { Player } = {}
		for _, f in run.fighters do
			if not f.out then
				table.insert(members, f.player)
			end
		end
		table.insert(list, {
			id = run.id,
			planet = run.level.index,
			sector = run.sector,
			state = run.state,
			won = run.won,
			next = run.next,
			members = members,
		})
	end
	return list
end

function RunService.init()
	MonetizationService.onRevive(RunService.paidRevive)
	local function hub(): any
		return require(script.Parent.HubService)
	end
	Joins.init({
		rooms = rooms,
		enter = function(id)
			local run = runs[id]
			if run then
				board(run, Joins.take(id))
			end
		end,
		refusal = function(player, planet)
			local profile = DataService.get(player)
			if not profile or planet > Planets.open(profile) then
				return "YOU CANNOT GO THERE YET"
			elseif not RunService.canStart({ player }, planet) then
				return Power.refusal(RunService.strongest({ player }), planet)
			end
			return nil
		end,
		claim = function(player)
			hub().claim(player)
		end,
		hold = function(player)
			hub().holdTrip(player)
		end,
		alone = function(player, planet)
			hub().flyAlone(player, planet)
		end,
	})
	SnapshotEvent = Remotes.event("Snapshot")
	SpawnEvent = Remotes.event("Spawns")
	KillEvent = Remotes.event("Kills")
	RunEvent = Remotes.event("RunEvent")
	FxEvent = Remotes.event("RunFx")
	Instance.new("Folder", workspace).Name = "Runs"
	Remotes.event("Hits").OnServerEvent:Connect(onHits)
	Remotes.event("Pickups").OnServerEvent:Connect(onPickups)
	Remotes.event("RunAction").OnServerEvent:Connect(onAction)
	Players.PlayerRemoving:Connect(RunService.leave)

	RunSvc.Heartbeat:Connect(function(dt)
		beat += dt
		local most = if dt > TICK * 0.9 then 2 else 1 -- a hitch is made up for over the next frames, not in one
		for _, run in runs do
			run.accumulator = math.min(run.accumulator + dt, TICK * (3 + run.slot % 3 / 3)) -- keeps their turns apart
			for _ = 1, most do
				if run.accumulator < TICK or not runs[run.id] then
					break
				end
				run.accumulator -= TICK
				step(run, TICK)
			end
		end
	end)
end

return RunService
