--!strict
-- Runs a level for 1 to 4 players: waves, surges, level-ups, damage in both directions, revives and the ending.
-- One Heartbeat steps every run. Clients send what they touched, this module decides what it is worth.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunSvc = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Draft = require(Shared.Draft)
local GameConfig = require(Shared.GameConfig)
local Monsters = require(Shared.Monsters)
local Planets = require(Shared.Planets)
local Protocol = require(Shared.Protocol)
local Remotes = require(Shared.Remotes)
local Sectors = require(Shared.Sectors)
local Stats = require(Shared.Stats)
local Weapons = require(Shared.Weapons)
local Worlds = require(Shared.Worlds)
local DataService = require(script.Parent.DataService)
local Golden = require(script.Parent.Golden)
local Horde = require(script.Parent.Horde)
local Lairs = require(script.Parent.Lairs)
local Legends = require(script.Parent.Legends)
local MonetizationService = require(script.Parent.MonetizationService)
local MoveRelay = require(script.Parent.MoveRelay)
local Powerups = require(script.Parent.Powerups)
local Helper = require(script.Parent.Helper)
local Progress = require(script.Parent.Progress)
local Rampage = require(script.Parent.Rampage)
local Skills = require(script.Parent.Skills)
local Swings = require(script.Parent.Swings)
local Geysers = require(script.Parent.Geysers)

local FLY_AFTER = 20 -- seconds on the results before a winning crew flies on by itself
local HOME_AFTER = 25 -- and before anybody else is taken home
local LOAD_TIME = 20 -- longest wait for slow devices
local TRIP_TIME = 28 -- the same, with a flight on top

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
	safeUntil: number,
	down: boolean,
	out: boolean, -- left the run
	loaded: boolean,
	through: boolean, -- went into the gate
	revives: number,
	startRevives: number,
	reviveAt: number, -- progress of a teammate's revive
	gaveUp: boolean, -- does not want to get up again
	ult: number,
	ultTold: number, -- what its player heard last
	ultAt: number?, -- the ultimate was pressed and lands at this run clock
	kills: number,
	coins: number,
	jackpot: number, -- from the golden monster: coins and gems
	gems: number,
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
}
type Run = {
	id: number,
	level: Worlds.Level,
	origin: Vector3,
	floor: Folder,
	fighters: { Fighter },
	horde: Horde.Horde,
	lairs: Lairs.Lairs,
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
	gate: { x: number, z: number, opens: number, ends: number }?, -- real time, the run clock stands still
	clock: number,
	length: number,
	accumulator: number,
	slot: number, -- its place in the world, also its turn within a tick
	snapshotAt: number,
	syncAt: number,
	spawnDebt: number,
	sector: number, -- 1 to 5, the last one is the final monster
	twists: { Sectors.Twist }, -- of sectors 1 to 4
	bigs: { { at: number, model: string } }, -- clock when the big ones come
	ringAt: number,
	surge: string?,
	surgeAt: number,
	bossCalled: boolean,
	bossId: number?,
	platforms: { [number]: { at: number, hold: number } },
	kills: { Protocol.Killed },
	gems: { [number]: { x: number, z: number, xp: number, left: number } },
	totalKills: number,
	xp: number,
	playerLevel: number,
	pendingLevels: number,
	cardsEnd: number,
	cardsAt: number, -- clock of the last card break
	loadBy: number,
	downSince: number?,
	won: boolean?, -- nil until the results are up
	next: number?, -- where a winning crew goes
	leaving: boolean, -- the crew is on its way to the next planet
	hurtScale: number,
	rng: Random,
}

local RunService = {}
local runs: { [number]: Run } = {}
local runOf: { [Player]: Run } = {}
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
	f.safeUntil = run.clock + 2.5
	f.player:SetAttribute("Down", false)
	setHp(f, f.stats.maxHp * part)
	send(run, "Revived", { userId = f.player.UserId })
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

local function hurt(run: Run, target: Horde.Target, amount: number)
	local f: Fighter = target.key
	if
		run.state ~= "playing"
		or not f.loaded
		or f.down
		or f.out
		or run.clock < f.safeUntil
		or run.powerups:shielded(f)
		or run.clock - f.hurtAt < P.HurtCooldown
		or f.player:GetAttribute("Unhurt")
	then
		return
	end
	f.hurtAt = run.clock -- "Unhurt" is only ever set by hand while testing
	local dealt = amount * run.hurtScale * (1 - f.stats.armor)
	setHp(f, f.hp - dealt)
	RunEvent:FireClient(f.player, "Hurt", { amount = math.ceil(dealt) })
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
		if not e.final then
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
		if not f.out then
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

-- time is up: the first card, or the legendary one
local function pickFor(run: Run, f: Fighter)
	local best = 1
	for i, card in f.offer or {} do
		best = if card.legendary then i else best
	end
	pick(run, f, best)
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
			if f.offer then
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

local function addXp(run: Run, amount: number)
	run.xp += amount
	while run.xp >= GameConfig.xpFor(run.playerLevel + run.pendingLevels) do
		run.xp -= GameConfig.xpFor(run.playerLevel + run.pendingLevels)
		run.pendingLevels += 1
	end
end

local function onPickups(player: Player, data: any)
	local run = runOf[player]
	local f = run and fighterOf(run, player)
	if not run or not f or typeof(data) ~= "buffer" then
		return
	end
	local n = present(run)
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

local function spawnSpot(run: Run): (number, number)
	local alive = {}
	for _, f in run.fighters do
		if not f.out then
			table.insert(alive, f.target)
		end
	end
	local t = alive[run.rng:NextInteger(1, math.max(#alive, 1))] or { x = 0, z = 0 }
	local limit = Arena.PLAY_HALF
	for _ = 1, 8 do
		local a = run.rng:NextNumber() * math.pi * 2
		local d = run.rng:NextNumber(R.SpawnRing[1], R.SpawnRing[2])
		local x, z = t.x + math.cos(a) * d, t.z + math.sin(a) * d
		local mark = run.host.layout.landmark -- not inside the centrepiece
		local inside = mark and math.abs(x - mark.x) < 24 and math.abs(z - mark.z) < 24
		if not inside and math.abs(x) < limit and math.abs(z) < limit then
			return x, z
		end
	end
	return if t.x > 0 then t.x - 65 else t.x + 65, math.clamp(t.z, -limit, limit)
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
	local open = math.clamp(2 + math.floor(run.clock / run.length * #regulars * 1.3), 2, #regulars)
	return regulars[run.rng:NextInteger(1, open)]
end

-- a regular monster the way the sector wants it
local function spawnFor(run: Run, twist: Sectors.Twist, model: string, x: number, z: number)
	local hp = (1 + run.clock / 60 * R.HpPerMinute) * twist.hp
	local e = run.horde:spawn(model, x, z, { hpScale = hp, scale = if twist.size ~= 1 then twist.size else nil })
	e.speed *= twist.speed
	e.gem = math.min(e.gem + twist.gem, 3)
end

local function group(run: Run, count: number, near: number?)
	local twist = run.twists[run.sector] or Sectors.plain
	local model = pickModel(run, twist)
	local x, z = spawnSpot(run)
	if near then
		local t = run.fighters[1].target
		local d = math.sqrt((x - t.x) ^ 2 + (z - t.z) ^ 2)
		x, z = t.x + (x - t.x) / d * near, t.z + (z - t.z) / d * near
	end
	for _ = 1, count do
		spawnFor(run, twist, model, x + run.rng:NextNumber(-7, 7), z + run.rng:NextNumber(-7, 7))
	end
end

-- closes in on somebody from all sides
local function closeRing(run: Run, twist: Sectors.Twist)
	local alive = {}
	for _, f in run.fighters do
		if not f.out and not f.down then
			table.insert(alive, f.target)
		end
	end
	local t = alive[run.rng:NextInteger(1, math.max(#alive, 1))]
	if t then
		local model = pickModel(run, twist)
		for i = 1, Sectors.RingSize do
			local a = i / Sectors.RingSize * math.pi * 2
			spawnFor(run, twist, model, t.x + math.sin(a) * Sectors.RingRadius, t.z + math.cos(a) * Sectors.RingRadius)
		end
	end
end

local function callBig(run: Run, model: string, final: boolean)
	local x, z = spawnSpot(run)
	local hp = (1 + (present(run) - 1) * R.HpPerExtraPlayer) * (1 + run.clock / 60 * R.HpPerMinute * 0.5)
	local e = run.horde:spawn(model, x, z, { final = final, hpScale = hp })
	local boss = e.monster.tier == "boss"
	if final then
		run.bossId = e.id
	end
	send(run, if boss or final then "Boss" else "Elite", { id = e.id, kind = e.kind, final = final })
end

local function sectorEnd(run: Run, n: number): number
	return run.length * n / Sectors.FIGHTS
end

-- when the big ones of a sector come, and its surge: that one always ends together with the sector
local function planSector(run: Run)
	local n = run.sector
	local begins, long = sectorEnd(run, n - 1), run.length / Sectors.FIGHTS
	local elites = run.level.elites
	table.clear(run.bigs)
	if Sectors.Elites[n] then
		table.insert(run.bigs, { at = begins + long * Sectors.Elites[n], model = elites[(n // 2 - 1) % #elites + 1] })
	end
	if run.twists[n].elite then
		table.insert(run.bigs, { at = begins + long * Sectors.HuntAt, model = elites[(n // 2) % #elites + 1] })
	end
	run.ringAt = begins + 3
	run.surge = nil
	run.surgeAt = begins + long - math.min(R.SurgeTime, long * Sectors.SurgeShare) - R.SurgeWarning
end

-- GATES -----------------------------------------------------------------------------------------------------------

-- open floor not far from the crew
local function gateSpot(run: Run): (number, number)
	local G = GameConfig.Gate
	local layout = run.host.layout
	local cx, cz, n = 0, 0, 0
	for _, f in run.fighters do
		if not f.out then
			cx, cz, n = cx + f.target.x, cz + f.target.z, n + 1
		end
	end
	cx, cz = cx / math.max(n, 1), cz / math.max(n, 1)
	local limit = Arena.PLAY_HALF - G.Room
	local function free(x: number, z: number): boolean
		if math.abs(x) > limit or math.abs(z) > limit then
			return false
		end
		for _, p in layout.platforms do
			local wide = G.Room + (if p.kind == "Lift" then 0 else p.travel)
			if math.abs(p.x - x) < p.half + wide and math.abs(p.z - z) < p.halfZ + wide then
				return false
			end
		end
		for _, s in layout.scenery do
			if math.abs(s.x - x) < s.half + G.Room and math.abs(s.z - z) < s.halfZ + G.Room then
				return false
			end
		end
		for _, feature in layout.features do
			local a, b = feature.a, feature.b or feature.a
			local dx, dz = b.X - a.X, b.Z - a.Z
			local k = math.clamp(((x - a.X) * dx + (z - a.Z) * dz) / math.max(dx * dx + dz * dz, 0.01), 0, 1)
			if (a.X + dx * k - x) ^ 2 + (a.Z + dz * k - z) ^ 2 < G.Room ^ 2 then
				return false
			end
		end
		return true
	end
	for try = 1, 160 do
		local a = run.rng:NextNumber() * math.pi * (if try <= 110 then -1 else 2) -- up the screen, where one sees furthest
		local d = run.rng:NextNumber(G.Near[1], G.Near[2] + try * 0.6) -- further and further away
		local x, z = cx + math.cos(a) * d, cz + math.sin(a) * d
		if free(x, z) then
			return x, z
		end
	end
	return G.Exit.x, G.Exit.z + 14 -- where players land is always free
end

local function saveSector(run: Run)
	for _, f in run.fighters do
		if not f.out then
			pcall(Progress.saveSector, f.player, run.level.index, run.sector, run.playerLevel + run.pendingLevels, run.xp, f.cards)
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
	run.golden:reset()
	run.powerups:clear()
	run.skills:clear()
	run.swings:clear()
	table.clear(run.platforms)
	run.spawnDebt = 0
end

-- everybody who is still here goes to another part of the planet
local function travel(run: Run)
	local seed = math.random(1, 1000000)
	saveSector(run) -- once more, with the gems that were still flying
	sweep(run)
	table.clear(run.gems)
	table.clear(run.kills)
	run.host.layout = Arena.make(seed, run.level.world, run.sector)
	run.gate = nil
	run.state = "loading"
	run.loadBy = os.clock() + GameConfig.Gate.TripTime
	for _, f in run.fighters do
		f.loaded = false
		f.target.x, f.target.y, f.target.z = (f.index - 1) * 5, 0, 26
	end
	send(run, "Travel", { seed = seed, sector = run.sector })
end

-- the clock of the run stands still, so nothing gets harder while somebody looks for the gate
local function stepGate(run: Run)
	local G, gate = GameConfig.Gate, run.gate
	if not gate then
		return
	end
	local now, missing = os.clock(), false
	for _, f in run.fighters do
		if f.out or f.through then
			continue
		end
		if now >= gate.opens and (f.target.x - gate.x) ^ 2 + (f.target.z - gate.z) ^ 2 < G.Reach ^ 2 then
			f.through = true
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

-- one sector is done: a small thank you, it is saved, and the way to the next one opens. After the fourth comes the final monster
local function nextSector(run: Run)
	run.lairs.world.pay(Sectors.Coins)
	for _, f in run.fighters do
		if f.down and not f.out then
			revive(run, f, 0.5) -- nobody stays behind
		elseif not f.out then
			setHp(f, f.hp + f.stats.maxHp * Sectors.Heal)
		end
		f.through = false
	end
	if run.surge then
		run.surge = nil
		send(run, "Surge", { phase = "off", seconds = 0 })
	end
	sweep(run)
	run.sector += 1
	saveSector(run)
	local G, now = GameConfig.Gate, os.clock()
	local x, z = gateSpot(run)
	run.gate = { x = x, z = z, opens = now + G.Opens, ends = now + G.Opens + G.Time }
	run.state = "gate"
	send(run, "Gate", { n = run.sector, x = x, z = z, coins = Sectors.Coins, opens = G.Opens, seconds = G.Opens + G.Time })
end

-- the crew stands in the arena of its sector
local function beginSector(run: Run)
	run.state = "playing"
	send(run, "Go", { clock = run.clock })
	local twist = run.twists[run.sector]
	if run.sector > 1 then
		send(run, "Sector", { n = run.sector, title = if twist then twist.title else nil })
	end
	if twist then
		planSector(run)
		for i = 1, 3 do
			group(run, 3, 30 + i * 5)
		end
	else
		run.bossCalled = true
		callBig(run, run.level.final, true)
	end
end

local function stepWaves(run: Run, dt: number)
	local minutes = run.clock / 60
	-- sleepers do not count, but there are never more than in a surge
	local cap = if run.surge == "on" then R.MaxEnemiesSurge else math.min(R.MaxEnemies + run.lairs.asleep, R.MaxEnemiesSurge)

	if not run.bossCalled then
		-- the surge: a warning, then the floor fills up from every side
		if not run.surge and run.clock >= run.surgeAt then
			run.surge = "warning"
			run.surgeAt = run.clock + R.SurgeWarning
			send(run, "Surge", { phase = "warning", seconds = R.SurgeWarning })
		elseif run.surge == "warning" and run.clock >= run.surgeAt then
			run.surge = "on"
			run.surgeAt = sectorEnd(run, run.sector)
			send(run, "Surge", { phase = "on", seconds = run.surgeAt - run.clock })
			for _ = 1, 6 do
				group(run, 6)
			end
		end
		for i = #run.bigs, 1, -1 do
			if run.clock >= run.bigs[i].at then
				callBig(run, run.bigs[i].model, false)
				table.remove(run.bigs, i)
			end
		end
		if run.clock >= sectorEnd(run, run.sector) then
			nextSector(run)
			return
		end
	end
	local twist = run.twists[run.sector] or Sectors.plain
	if twist.ring and run.clock >= run.ringAt and #run.horde.list + Sectors.RingSize <= cap then
		run.ringAt = run.clock + twist.ring
		closeRing(run, twist)
	end

	local rate = (2.6 + minutes * 1.45) * (1 + run.horde.camp.hottest * GameConfig.Camp.Spawn) * (1 + (present(run) - 1) * R.SpawnPerExtraPlayer)
	rate *= twist.spawn
	if run.surge == "on" then
		rate *= R.SurgeSpawn
	elseif run.bossCalled then
		rate *= 0.55
	end
	run.spawnDebt = math.min(run.spawnDebt + rate * dt, 30)
	local size = math.random(3, 6)
	if run.spawnDebt >= size and #run.horde.list + size <= cap then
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

local function stepPlatforms(run: Run)
	for id, s in run.platforms do
		local _, over = Arena.drop(run.host.layout.platforms[id], s.at, s.hold, run.clock)
		if over then
			run.platforms[id] = nil
		end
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

-- damage in gun-seconds, freeze seconds, heal part, team heal, safe seconds. The radius is Weapons.ULT_RADIUS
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
	for _, e in table.clone(run.horde.list) do
		local dx, dz = e.x - f.target.x, e.z - f.target.z
		if dx * dx + dz * dz < (radius * f.stats.area) ^ 2 then
			if u.freeze and e.weight > 0 then
				e.frozenUntil = run.clock + u.freeze * (if e.weight < 0.2 then 0.4 else 1)
			end
			if u.push then
				push(e, f.target.x, f.target.z, u.push)
			end
			damage(run, e, amount, f)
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
	if run.floor then -- a run that failed to start has none
		run.floor:Destroy()
	end
end

local function goHome(player: Player)
	for _, name in { "Hp", "MaxHp", "Down", "Armed", "RunId", "Ghosts" } do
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
	goHome(f.player)
end

local function resultFor(run: Run, f: Fighter, win: boolean): any
	local stars = 0
	if win then
		stars = 1 + (if f.revives == f.startRevives and run.startedAt == 0 then 1 else 0) + (if f.hp >= f.stats.maxHp * 0.5 then 1 else 0)
	end
	return {
		level = run.level.index,
		win = win,
		time = math.floor(run.clock - run.startedAt),
		kills = f.kills,
		bosses = f.bosses,
		byMonster = f.byMonster,
		coins = math.floor(f.coins * f.stats.coins),
		jackpot = f.jackpot,
		gems = f.gems,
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

-- Everybody still here goes on: to the next planet after a win, once more to this one after a loss.
-- The first call decides, all later ones find the run closed.
local function flyOn(run: Run)
	local won, from = run.won, run.level.index
	local to = if won then run.next else math.min(from, newestOpen(run)) -- the leader who had it open may be gone
	if not to or won == nil or run.leaving or not runs[run.id] then
		return
	end
	run.leaving = true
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
		return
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
	end
end

-- a crew goes on where the one who got least far has to
local function savedSector(crew: { { player: Player } }, planet: number): number
	local first = Sectors.COUNT
	for _, f in crew do
		if not (f :: any).out then
			local save = Progress.saved(f.player, planet)
			first = math.min(first, if save then save.sector else 1)
		end
	end
	return first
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
			if ok then
				results[f] = rewards
			else
				warn("[Run] rewards failed:", rewards)
			end
		end
	end
	run.next = if win then planetAfter(run) else nil
	local onward = run.next ~= nil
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
				sector = if win then nil else savedSector(run.fighters, run.level.index), -- where TRY AGAIN goes on
				seconds = if onward then FLY_AFTER else HOME_AFTER,
			})
		end
	end
	-- whoever does not press anything flies on after a win and goes home otherwise
	task.delay(if onward then FLY_AFTER else HOME_AFTER, function()
		if onward then
			flyOn(run)
		elseif runs[run.id] then
			for _, f in run.fighters do
				detach(f)
			end
			close(run)
		end
	end)
end

local function leave(run: Run, f: Fighter, _: any?)
	if run.state ~= "ending" and (run.state ~= "loading" or run.clock > run.startedAt) then
		-- leaving early still pays for what was done
		pcall(Progress.finishRun, f.player, resultFor(run, f, false))
	end
	run.skills:leave(f)
	run.swings:leave(f)
	run.powerups:leave(f)
	detach(f)
	if present(run) == 0 then
		close(run)
	end
end

-- could anybody of a crew that is down still use a revive?
local function hope(run: Run): boolean
	for _, f in run.fighters do
		if not f.out and not f.gaveUp and (f.revives > 0 or Progress.hasBoost(f.player, "Revive")) then
			return true
		end
	end
	return false
end

local function stepFallen(run: Run, dt: number)
	local standing = false
	for _, f in run.fighters do
		if not f.out and not f.down then
			standing = true
		end
	end
	if standing then
		run.downSince = nil
		for _, f in run.fighters do
			if f.down and not f.out then
				local helped = false
				for _, other in run.fighters do
					if other ~= f and not other.out and not other.down then
						if (other.target.x - f.target.x) ^ 2 + (other.target.z - f.target.z) ^ 2 < P.ReviveRange ^ 2 then
							helped = true
						end
					end
				end
				f.reviveAt = math.max(f.reviveAt + (if helped then dt else -dt), 0)
				f.player:SetAttribute("Reviving", if helped then math.floor(f.reviveAt / P.ReviveTime * 15) / 15 else 0) -- in steps: everybody on the server gets it
				if f.reviveAt >= P.ReviveTime then
					revive(run, f, 0.5)
				end
			end
		end
	else
		local now, chance = os.clock(), hope(run)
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
		surge = run.surge,
		sector = run.sector,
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

local function step(run: Run, dt: number)
	readPositions(run)
	if run.state == "loading" then
		local all = true
		for _, f in run.fighters do
			all = all and (f.loaded or f.out)
		end
		if all or os.clock() > run.loadBy then
			beginSector(run)
		end
		return
	elseif run.state == "gate" then
		flush(run)
		stepGate(run)
		return
	elseif run.state == "cards" then
		stepCards(run)
		return
	end

	local fighting = run.state == "playing"
	if fighting then
		if not stepFallen(run, dt) then
			flush(run)
			return -- everyone is down: the world waits for a revive
		end
		stepWaves(run, dt)
		if run.gate then -- the sector ended in this very step
			flush(run)
			return
		end
		run.lairs:step(dt, not run.bossCalled)
	end
	run.clock += dt
	run.host.clock = run.clock
	run.horde:step(dt)
	for _, e in table.clone(run.horde.list) do
		if e.hp <= 0 then
			kill(run, e, nil) -- blew itself up
		end
	end
	stepPlatforms(run)
	local ultComing = run.state == "playing" and stepUlts(run)
	if run.state == "playing" then
		run.skills:step(dt)
		run.swings:step(dt)
		Geysers.step(run.horde, run.host, dt, run.wake)
		run.golden:step(run.bossCalled)
		run.legends:step()
		run.rampage:step(dt)
		run.powerups:step()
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

	if run.clock >= run.snapshotAt - 0.001 then -- the clock is a sum of small steps and never quite even
		run.snapshotAt = math.max(run.snapshotAt, run.clock - 0.05) + 1 / R.SnapshotRate
		local list = run.horde.list
		for from = 1, #list, Protocol.SNAPSHOT_MAX do
			sendRaw(run, SnapshotEvent, Protocol.packSnapshot(run.clock, list, from, math.min(from + Protocol.SNAPSHOT_MAX - 1, #list)))
		end
	end
	if run.clock >= run.syncAt then
		run.syncAt = run.clock + 0.5
		sync(run)
		recycle(run)
	end
	local wait = R.CardGap + (if run.rampage:anyOverdrive() then GameConfig.Rampage.HoldCards else 0)
	if fighting and not ultComing and run.pendingLevels > 0 and run.clock - run.cardsAt > wait then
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

function RunService.isPlaying(player: Player): boolean
	return runOf[player] ~= nil
end

-- `from` = the planet they stand on (0 = the hub): the clients play the flight while the arena builds. Nil = no trip.
function RunService.start(players: { Player }, levelIndex: number, from: number?)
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
	local sector = savedSector(crew, levelIndex)
	local run = {
		id = nextRun,
		slot = slot,
		level = level,
		origin = Vector3.new((slot - 1) * A.Spacing, A.OriginY, A.OriginZ),
		fighters = {},
		state = "loading",
		clock = 0,
		length = R.Length,
		accumulator = (beat + slot % 3 * TICK / 3) % TICK, -- runs take turns, they do not all step in the same frame
		snapshotAt = 0,
		syncAt = 0,
		spawnDebt = 0,
		startedAt = 0,
		sector = sector,
		twists = Sectors.plan(level.index, level.regulars),
		bigs = {},
		ringAt = 0,
		surgeAt = 0,
		bossCalled = false,
		platforms = {},
		kills = {},
		gems = {},
		totalKills = 0,
		xp = 0,
		playerLevel = 1,
		pendingLevels = 0,
		cardsEnd = 0,
		cardsAt = -100,
		loadBy = os.clock() + (if from then TRIP_TIME else LOAD_TIME),
		leaving = false,
		rng = Random.new(),
	} :: any
	local host = {
		layout = Arena.make(seed, level.world, sector),
		planet = level.index,
		power = level.power,
		clock = 0,
		targets = {},
		send = function(name, data)
			send(run, name, data)
		end,
		hurt = function(target, amount)
			hurt(run, target, amount)
		end,
		dropOf = function(id)
			return dropOf(run, id)
		end,
		ambush = function(x, z)
			if #run.horde.list >= R.MaxEnemiesSurge then
				return nil
			end
			local regulars = run.level.regulars
			for _ = 1, 6 do
				local model = regulars[run.rng:NextInteger(1, #regulars)]
				local role = Monsters.byName[model].role
				if role ~= "flyer" and role ~= "leaper" and role ~= "shooter" then
					return run.horde:spawn(model, x, z, { hpScale = 1 + run.clock / 60 * R.HpPerMinute })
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
		smash = function(x, z, radius)
			for _, p in run.host.layout.platforms do
				local px, _, pz = Arena.place(p, run.clock)
				if p.hold > 0 and not run.platforms[p.id] and (px - x) ^ 2 + (pz - z) ^ 2 < (radius + 4) ^ 2 then
					crack(run, p, 0.2)
				end
			end
		end,
		summon = function(count, x, z)
			for _ = 1, count do
				local model = level.regulars[math.random(1, #level.regulars)]
				run.horde:spawn(model, x + math.random(-12, 12), z + math.random(-12, 12), { hpScale = 1 + run.clock / 60 * R.HpPerMinute })
			end
		end,
	} :: Horde.Host
	run.host = host
	run.horde = Horde.new(host)
	run.lairs = Lairs.new({
		horde = run.horde,
		host = host,
		regulars = level.regulars,
		length = run.length,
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
	run.golden = Golden.new({
		horde = run.horde,
		host = host,
		origin = run.origin,
		regulars = level.regulars,
		length = run.length,
		crew = function()
			return present(run)
		end,
		pay = function(coins, gems)
			for _, f in run.fighters do
				if not f.out then
					f.jackpot += coins
					f.gems += gems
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
	for i, player in players do
		if runOf[player] then
			continue
		end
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
		local save = if sector > 1 then Progress.saved(player, level.index) else nil
		if save then
			for id, count in save.cards do
				cards[id] = count
			end
			if run.playerLevel == 1 or save.level < run.playerLevel then
				run.playerLevel, run.xp = save.level, save.xp
			end
		end
		local target = { x = (i - 1) * 5, y = 0, z = 26, alive = true, key = nil :: any }
		local f = {
			player = player,
			index = i,
			target = target,
			loadout = loadout,
			cards = cards,
			stats = Stats.compute(loadout, cards),
			calm = Stats.compute(loadout, cards),
			hp = 0,
			hurtAt = -10,
			safeUntil = 2,
			down = false,
			out = false,
			loaded = false,
			through = false,
			revives = revives,
			startRevives = revives,
			reviveAt = 0,
			gaveUp = false,
			ult = 0,
			ultTold = 0,
			kills = 0,
			coins = 0,
			jackpot = 0,
			gems = 0,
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
		if not profile or profile.stats.runs > 0 then
			firstTime = false
		end
		f.skills = run.skills:join(f, profile)
		table.insert(run.fighters, f)
		table.insert(host.targets, target)
		runOf[player] = run
		player:SetAttribute("RunId", run.id)
		player:SetAttribute("Down", false)
		player:SetAttribute("Ghosts", nil)
		player:SetAttribute("Armed", true)
		setHp(f, f.stats.maxHp)
	end
	if #run.fighters == 0 then
		return -- everybody was busy already
	end
	run.floor = buildFloor(run)
	runs[run.id] = run
	run.hurtScale = if firstTime then R.DamageScale[1] else R.DamageScale[level.index + 1] or 1
	if firstTime then
		run.length = R.FirstRunLength
		run.lairs.world.length = run.length
		run.golden.world.length = run.length
	end
	if sector > 1 then -- a saved planet: everything that counts seconds starts later
		local at = sectorEnd(run, sector - 1)
		run.startedAt, run.clock, host.clock = at, at, at
		run.snapshotAt, run.syncAt, run.cardsAt = at, at, at - 100
		run.golden.done = at >= run.golden.part * run.length
		for _, f in run.fighters do
			f.safeUntil = at + 2
		end
	end

	local team = {}
	for _, f in run.fighters do
		table.insert(team, { userId = f.player.UserId, name = f.player.DisplayName, index = f.index, loadout = f.loadout, cards = f.cards, skills = f.skills })
	end
	send(run, "Start", {
		id = run.id,
		level = level.index,
		seed = seed,
		origin = run.origin,
		length = run.length,
		team = team,
		from = from,
		sector = sector,
		clock = run.clock,
		playerLevel = run.playerLevel,
	})
	for _, f in run.fighters do
		task.spawn(function()
			local spot = run.origin + Vector3.new(f.target.x, 3.5, f.target.z)
			pcall(f.player.RequestStreamAroundAsync, f.player, spot, 4)
			local character = f.player.Character
			if character and runOf[f.player] == run then
				character:PivotTo(CFrame.new(spot))
			end
		end)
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
		run.clock = sectorEnd(run, run.sector)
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

function RunService.init()
	MonetizationService.onRevive(RunService.paidRevive)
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
