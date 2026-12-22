--!strict
-- The rampage meter of every player in one run: kills fill it, breaks and hits empty it, each tier makes the hero stronger,
-- and over the top waits OVERDRIVE. Also counts massacres. Numbers: GameConfig.Rampage and GameConfig.Massacre.
-- What the bonuses do is in shared/Stats, the exploding kills of an overdrive are in server/Legends.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Horde = require(script.Parent.Horde)

export type Hero = { player: any, target: Horde.Target, cards: { [string]: number }, down: boolean, out: boolean }
export type World = {
	horde: Horde.Horde,
	host: Horde.Host,
	origin: Vector3,
	fighters: { any },
	tell: (hero: Hero, name: string, data: any) -> (), -- only this player
	apply: (hero: Hero, level: number) -> (), -- the bonus changed: 0 = none, 6 = overdrive
	reward: (coins: number, xp: number) -> (), -- a massacre, for everybody
}
type Meter = {
	tier: number,
	have: number, -- points towards the next tier
	fresh: number, -- points of this tick
	killAt: number,
	over: number?, -- an overdrive ends at this clock
	lasts: number,
	applied: number,
	toldAt: number,
	toldTier: number,
	toldFill: number,
	-- the last kills, in a ring
	times: { number },
	next: number,
	x: number, -- middle of the last kills
	y: number,
	z: number,
	count: number?, -- a massacre is being counted
	countEnds: number,
	massacreAt: number,
}

local C = GameConfig.Rampage
local M = GameConfig.Massacre
local TOP = #C.Names

local Rampage = {}
Rampage.__index = Rampage

function Rampage.new(world: World)
	return setmetatable({ world = world, meters = {} :: { [Hero]: Meter } }, Rampage)
end
export type Rampage = typeof(Rampage.new(nil :: any))

local function meterOf(self: Rampage, hero: Hero): Meter
	local m = self.meters[hero]
	if not m then
		m = {
			tier = 0,
			have = 0,
			fresh = 0,
			killAt = -100,
			over = nil,
			lasts = 0,
			applied = 0,
			toldAt = -100,
			toldTier = 0,
			toldFill = 0,
			times = table.create(M.Kills, -100),
			next = 1,
			x = 0,
			y = 0,
			z = 0,
			count = nil,
			countEnds = 0,
			massacreAt = -100,
		} :: Meter
		self.meters[hero] = m
	end
	return m
end

function Rampage.overdrive(self: Rampage, hero: Hero): boolean
	local m = self.meters[hero]
	return m ~= nil and m.over ~= nil
end

function Rampage.anyOverdrive(self: Rampage): boolean
	for hero, m in self.meters do
		if m.over and not hero.out then
			return true
		end
	end
	return false
end

-- TELLING ---------------------------------------------------------------------------------------------------------------

-- the bonus and the picture of it change together. `now`: an overdrive began or ended, that does not wait
local function tell(self: Rampage, hero: Hero, m: Meter, now: boolean)
	local clock = self.world.host.clock
	local early = clock - m.toldAt < C.SendEvery - 0.001
	if early and not now then
		return
	end
	local level = if m.over then TOP + 1 else m.tier
	if level ~= m.applied then
		m.applied = level
		self.world.apply(hero, level)
	end
	if early then
		return -- the next step tells it
	end
	local fill = if m.over then (m.over - clock) / m.lasts else m.have / C.Need[m.tier + 1]
	fill = math.clamp(fill, 0, 1)
	if m.tier ~= m.toldTier or math.abs(fill - m.toldFill) > 0.01 or (fill == 0 and m.toldFill ~= 0) then
		m.toldAt, m.toldTier, m.toldFill = clock, m.tier, fill
		self.world.tell(hero, "Rampage", { tier = m.tier, fill = fill })
	end
end

-- THE METER -------------------------------------------------------------------------------------------------------------

local function start(self: Rampage, hero: Hero, m: Meter)
	m.lasts = C.OverdriveTime + (if hero.cards.EndlessParty then GameConfig.Legendary.PartyTime else 0)
	m.over = self.world.host.clock + m.lasts
	m.tier, m.have = TOP, 0
	self.world.tell(hero, "Overdrive", { on = true, seconds = m.lasts })
	tell(self, hero, m, true)
end

local function stop(self: Rampage, hero: Hero, m: Meter, tier: number)
	m.over = nil
	m.tier, m.have, m.killAt = tier, 0, self.world.host.clock
	self.world.tell(hero, "Overdrive", { on = false, seconds = 0 })
	tell(self, hero, m, true)
end

local function gain(self: Rampage, hero: Hero, m: Meter, points: number)
	if m.over then
		return
	end
	points = math.min(points, C.MaxPerTick - m.fresh)
	if points <= 0 then
		return
	end
	m.fresh += points
	m.have += points
	while m.have >= C.Need[m.tier + 1] do
		if m.tier == TOP then
			start(self, hero, m)
			return
		end
		m.have -= C.Need[m.tier + 1]
		m.tier += 1
	end
end

-- `part` in tiers, below 1
local function lose(m: Meter, part: number)
	local fill = m.have / C.Need[m.tier + 1] - part
	if fill < 0 and m.tier > 0 then
		m.tier -= 1
		fill += 1
	end
	m.have = math.max(fill, 0) * C.Need[m.tier + 1]
end

function Rampage.hurt(self: Rampage, hero: Hero, fell: boolean)
	local m = meterOf(self, hero)
	if fell then
		m.count = nil
		if m.over then
			stop(self, hero, m, 0)
		else
			m.tier, m.have = 0, 0
			tell(self, hero, m, false)
		end
	elseif not m.over then
		lose(m, C.HitCost)
	end
end

-- KILLS -----------------------------------------------------------------------------------------------------------------

local function massacre(m: Meter, e: Horde.Enemy, clock: number)
	m.x += (e.x - m.x) * 0.2
	m.y += (e.y - m.y) * 0.2
	m.z += (e.z - m.z) * 0.2
	if m.count then
		m.count += 1
		return
	end
	m.times[m.next] = clock
	m.next = m.next % M.Kills + 1
	local oldest = m.times[m.next] -- as many kills ago as a massacre needs
	if clock - oldest <= M.Window and clock - m.massacreAt >= M.Every then
		m.count, m.countEnds, m.massacreAt = M.Kills, clock + M.Count, clock
	end
end

function Rampage.killed(self: Rampage, hero: Hero, e: Horde.Enemy)
	local m = meterOf(self, hero)
	local world = self.world
	local clock = world.host.clock
	m.killAt = clock
	massacre(m, e, clock)
	-- the crowd does not grow as fast as the crew, so everybody's kills count a bit more
	local crew = 0
	for _, f in world.fighters do
		crew += if f.out then 0 else 1
	end
	local share = crew / (1 + (crew - 1) * GameConfig.Run.SpawnPerExtraPlayer)
	local calm = 1 - C.CampLoss * world.horde.camp:heat(hero.target)
	gain(self, hero, m, (if e.golden then C.GoldenPoints else C.Points[e.monster.tier]) * math.max(share, 1) * calm)
end

local function announce(self: Rampage, hero: Hero, m: Meter, count: number)
	m.count = nil
	table.clear(m.times)
	for i = 1, M.Kills do
		m.times[i] = -100
	end
	self.world.host.send("Massacre", { count = count, at = self.world.origin + Vector3.new(m.x, m.y, m.z) })
	self.world.reward(math.min(math.floor(count * M.Coins), M.MaxCoins), count * M.Xp)
	m.fresh = 0
	gain(self, hero, m, M.Points)
end

function Rampage.step(self: Rampage, dt: number)
	local clock = self.world.host.clock
	for hero, m in self.meters do
		if hero.out then
			self.meters[hero] = nil
			continue
		end
		m.fresh = 0
		if m.count and clock >= m.countEnds then
			announce(self, hero, m, m.count)
		end
		if m.over and clock >= m.over then
			stop(self, hero, m, if hero.cards.EndlessParty then GameConfig.Legendary.PartyAfter else C.After)
		elseif not m.over and clock - m.killAt > C.Pause then
			lose(m, C.Drain * dt)
		end
		tell(self, hero, m, false)
	end
end

-- the last monster fell, or everybody lost
function Rampage.clear(self: Rampage)
	for hero, m in self.meters do
		if m.over and not hero.out then
			stop(self, hero, m, 0)
		end
		self.meters[hero] = nil
	end
end

return Rampage
