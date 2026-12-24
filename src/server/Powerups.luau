--!strict
-- Health packs and power-ups on the floor: where and when they appear, who takes one, and what it does for how long.
-- They lie far from everybody on purpose, so there is always a reason to run. One object per run, on the run clock.
-- Rage and Speed are hidden cards that shared/Stats turns into numbers. Numbers: GameConfig.Powerups.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local GameConfig = require(Shared.GameConfig)
local Horde = require(script.Parent.Horde)
local Lairs = require(script.Parent.Lairs)

export type World = {
	horde: Horde.Horde,
	host: Horde.Host,
	lairs: Lairs.Lairs,
	fighters: { any },
	heal: (hero: any, amount: number) -> (),
	bonus: (hero: any, kind: string, on: boolean) -> (), -- the hidden card of a power-up that changes the hero's numbers
	gunPerSecond: (hero: any) -> number,
	damage: (e: Horde.Enemy, amount: number, hero: any) -> (),
	push: (e: Horde.Enemy, fromX: number, fromZ: number, force: number) -> (),
}
type Item = { id: number, kind: string, x: number, z: number, ends: number }

local P = GameConfig.Powerups
local KINDS = P.Kinds
local LIMIT = Arena.PLAY_HALF - P.Room
local TRIES = 60
local RETRY = 2 -- seconds, when there was no free spot

local Powerups = {}
Powerups.__index = Powerups

function Powerups.new(world: World)
	return setmetatable({
		world = world,
		items = {} :: { Item },
		effects = {} :: { [any]: { [string]: number } }, -- hero -> kind -> clock when it ends
		pulls = {} :: { [any]: number }, -- magnets: until then gems from far away count
		nextId = 0,
		healthAt = nil :: number?, -- nil = the sector has just begun
		powerAt = nil :: number?,
		healthBorn = 0,
		last = "",
	}, Powerups)
end
export type Powerups = typeof(Powerups.new(nil :: any))

-- WHERE -----------------------------------------------------------------------------------------------------------------

-- open floor: nothing solid, nothing that swings over it, no other pickup and no sleeping horde
local function isFree(self: Powerups, x: number, z: number): boolean
	if math.abs(x) > LIMIT or math.abs(z) > LIMIT then
		return false
	end
	local layout = self.world.host.layout
	for _, p in layout.platforms do
		local wide = P.Room + (if p.kind == "Lift" then 0 else p.travel)
		if math.abs(p.x - x) < p.half + wide and math.abs(p.z - z) < p.halfZ + wide then
			return false
		end
	end
	for _, s in layout.scenery do
		if math.abs(s.x - x) < s.half + P.Room and math.abs(s.z - z) < s.halfZ + P.Room then
			return false
		end
	end
	for _, feature in layout.features do -- geysers, ramps, tubes: from one end to the other
		local a, b = feature.a, feature.b or feature.a
		local dx, dz = b.X - a.X, b.Z - a.Z
		local k = math.clamp(((x - a.X) * dx + (z - a.Z) * dz) / math.max(dx * dx + dz * dz, 0.01), 0, 1)
		if (a.X + dx * k - x) ^ 2 + (a.Z + dz * k - z) ^ 2 < P.Room ^ 2 then
			return false
		end
	end
	for _, anchor in layout.anchors do
		if (anchor.x - x) ^ 2 + (anchor.z - z) ^ 2 < P.Room ^ 2 then
			return false
		end
	end
	for _, item in self.items do
		if (item.x - x) ^ 2 + (item.z - z) ^ 2 < P.Apart ^ 2 then
			return false
		end
	end
	for _, lair in self.world.lairs.list do
		if lair.kind == "den" and (lair.x - x) ^ 2 + (lair.z - z) ^ 2 < P.FromDen ^ 2 then
			return false
		end
	end
	return true
end

-- the free spot that is best for everybody: not next to anybody, not out of reach for anybody
local function findSpot(self: Powerups): (number?, number?)
	local alive = {}
	for _, t in self.world.host.targets do
		if t.alive then
			table.insert(alive, t)
		end
	end
	if #alive == 0 then
		return nil, nil
	end
	local near, far = P.Away[1], P.Away[2]
	local bestX: number?, bestZ: number?, least = nil, nil, math.huge
	for _ = 1, TRIES do
		local from = alive[math.random(1, #alive)]
		local a, d = math.random() * math.pi * 2, near + math.random() * (far - near)
		local x, z = from.x + math.cos(a) * d, from.z + math.sin(a) * d
		if isFree(self, x, z) then
			local wrong = 0
			for _, t in alive do
				local away = math.sqrt((t.x - x) ^ 2 + (t.z - z) ^ 2)
				wrong += math.max(near - away, 0) * 2 + math.max(away - far, 0)
			end
			if wrong < least then
				bestX, bestZ, least = x, z, wrong
			end
			if wrong == 0 then
				break
			end
		end
	end
	return bestX, bestZ
end

-- also for the admin command
function Powerups.put(self: Powerups, kind: string, x: number, z: number)
	self.nextId += 1
	table.insert(self.items, { id = self.nextId, kind = kind, x = x, z = z, ends = self.world.host.clock + P.Stay })
	self.world.host.send("Power", { what = "spawn", id = self.nextId, kind = kind, x = x, z = z, seconds = P.Stay })
end

-- WHEN ------------------------------------------------------------------------------------------------------------------

local function count(self: Powerups): (number, number)
	local health = 0
	for _, item in self.items do
		health += if item.kind == "Health" then 1 else 0
	end
	return health, #self.items - health
end

local function somebodyIsLow(self: Powerups): boolean
	for _, f in self.world.fighters do
		if not f.out and not f.down and f.hp < f.stats.maxHp * P.LowHealth then
			return true
		end
	end
	return false
end

-- none that lies there already, and not the same one twice in a row
local function nextKind(self: Powerups): string
	local open = {}
	for kind in KINDS do
		local fresh = kind ~= "Health" and kind ~= self.last
		for _, item in self.items do
			fresh = fresh and item.kind ~= kind
		end
		if fresh then
			table.insert(open, kind)
		end
	end
	return open[math.random(1, #open)]
end

local function appear(self: Powerups)
	local clock = self.world.host.clock
	local healthAt, powerAt = self.healthAt or clock + P.FirstHealth, self.powerAt or clock + P.FirstPower
	if not self.healthAt then
		self.healthBorn = clock
	end
	self.healthAt, self.powerAt = healthAt, powerAt
	local health, powers = count(self)
	if health < P.MostHealth and (clock >= healthAt or clock >= self.healthBorn + P.LowEvery and somebodyIsLow(self)) then
		local x, z = findSpot(self)
		if x and z then
			self.healthAt, self.healthBorn = clock + P.HealthEvery, clock
			self:put("Health", x, z)
		else
			self.healthAt, self.healthBorn = clock + RETRY, clock + RETRY - P.LowEvery
		end
	end
	if powers < P.MostPowers and clock >= powerAt then
		local x, z = findSpot(self)
		self.powerAt = clock + (if x then P.PowerEvery else RETRY)
		if x and z then
			self.last = nextKind(self)
			self:put(self.last, x, z)
		end
	end
end

-- WHAT ------------------------------------------------------------------------------------------------------------------

-- kills the small ones around a hero and hurts the big ones. The bomb on the floor, and a hero who gets back up
function Powerups.blast(self: Powerups, hero: any, radius: number)
	local B, world = P.Bomb, self.world
	local x, z = hero.target.x, hero.target.z
	local most = world.gunPerSecond(hero) * B.BigSeconds
	for _, e in table.clone(world.horde.list) do
		if (e.x - x) ^ 2 + (e.z - z) ^ 2 < (radius + e.radius) ^ 2 then
			world.push(e, x, z, B.Push)
			local small = e.monster.tier == "regular" and not e.golden and not e.final
			world.damage(e, if small then e.hp else math.min(most, e.maxHp * B.BigShare), hero)
		end
	end
end

local function stop(self: Powerups, hero: any, kind: string)
	self.effects[hero][kind] = nil
	if KINDS[kind].bonus and not hero.out then
		self.world.bonus(hero, kind, false)
	end
	self.world.host.send("Power", { what = "end", kind = kind, userId = hero.player.UserId })
end

-- everything this hero has on ends
local function strip(self: Powerups, hero: any)
	for kind in self.effects[hero] or {} do
		stop(self, hero, kind)
	end
	self.effects[hero], self.pulls[hero] = nil, nil
end

local function take(self: Powerups, hero: any, item: Item)
	local clock, kind = self.world.host.clock, item.kind
	local seconds = KINDS[kind].seconds
	self.world.host.send("Power", { what = "taken", id = item.id, kind = kind, userId = hero.player.UserId, seconds = seconds })
	if seconds > 0 then
		local on = self.effects[hero] or {}
		local running = on[kind] ~= nil
		on[kind] = clock + seconds -- a second one starts the time again
		self.effects[hero] = on
		if KINDS[kind].bonus and not running then
			self.world.bonus(hero, kind, true)
		end
	elseif kind == "Health" then
		self.world.heal(hero, hero.stats.maxHp * P.Heal)
	elseif kind == "Magnet" then
		self.pulls[hero] = clock + P.PullTime
	elseif kind == "Bomb" then
		self:blast(hero, P.Bomb.Radius)
	end
end

-- first come, first served. Whoever is healthy leaves the health pack to the others
local function taker(self: Powerups, item: Item): any
	local best, bestD = nil, P.Reach ^ 2
	for _, f in self.world.fighters do
		local t = f.target
		if f.out or f.down or not f.loaded or t.y > P.ReachUp or (item.kind == "Health" and f.hp >= f.stats.maxHp) then
			continue
		end
		local d = (t.x - item.x) ^ 2 + (t.z - item.z) ^ 2
		if d < bestD then
			best, bestD = f, d
		end
	end
	return best
end

function Powerups.shielded(self: Powerups, hero: any): boolean
	local on = self.effects[hero]
	return on ~= nil and on.Shield ~= nil
end

function Powerups.pulling(self: Powerups, hero: any): boolean
	return (self.pulls[hero] or -1) > self.world.host.clock
end

function Powerups.step(self: Powerups)
	local clock = self.world.host.clock
	for hero, on in self.effects do
		if hero.down then
			strip(self, hero)
			continue
		end
		for kind, ends in on do
			if clock >= ends then
				stop(self, hero, kind)
			end
		end
	end
	for i = #self.items, 1, -1 do
		local item = self.items[i]
		local hero = taker(self, item)
		if hero then
			table.remove(self.items, i)
			take(self, hero, item)
		elseif clock >= item.ends then
			table.remove(self.items, i)
			self.world.host.send("Power", { what = "gone", id = item.id })
		end
	end
	appear(self)
end

function Powerups.leave(self: Powerups, hero: any)
	strip(self, hero)
end

-- the sector or the run is over
function Powerups.clear(self: Powerups)
	for hero in self.effects do
		strip(self, hero)
	end
	table.clear(self.pulls)
	for _, item in self.items do
		self.world.host.send("Power", { what = "gone", id = item.id })
	end
	table.clear(self.items)
	self.healthAt, self.powerAt = nil, nil
end

return Powerups
