--!strict
-- Hook anchors on the server: who hangs on which one, monsters that are knocked over on the way, and chains from anchor to anchor.
-- The client moves its own hero. Nothing here ever moves it back: a hook out of reach is simply no hook, it knocks nobody over and pays nothing.
-- Speed is measured from the places the hero really was, so standing still next to an anchor does nothing either. Numbers: shared/Swings.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Protocol = require(Shared.Protocol)
local Rules = require(Shared.Swings)
local Horde = require(script.Parent.Horde)
local Skills = require(script.Parent.Skills)

type Hero = Skills.Hero
export type World = Skills.World & {
	tell: (hero: Hero, name: string, data: any) -> (),
	reward: (hero: Hero, coins: number, ult: number) -> (),
}
type Swing = {
	anchor: Rules.Anchor?, -- hangs on it right now
	since: number,
	force: number, -- until then the flight still knocks monsters over
	hits: { [Horde.Enemy]: number },
	count: number, -- monsters knocked over by this hook
	chain: number,
	last: number, -- the two anchors before, they do not count again at once
	before: number,
	freeAt: number, -- when the last one was let go
	paid: { [number]: number },
	way: number, -- studs flown since the last anchor counted
	x: number,
	y: number,
	z: number,
	speed: number,
}

local S = Rules.Server
local STATE = Protocol.STATE

local Swings = {}
Swings.__index = Swings

function Swings.new(world: World)
	return setmetatable({ world = world, list = {} :: { [Hero]: Swing } }, Swings)
end
export type Swings = typeof(Swings.new(nil :: any))

local function swingOf(self: Swings, hero: Hero): Swing
	local swing = self.list[hero]
	if not swing then
		local t = hero.target
		swing = {
			anchor = nil,
			since = -10,
			force = 0,
			hits = {},
			count = 0,
			chain = 0,
			last = 0,
			before = 0,
			freeAt = 0,
			paid = {},
			way = 0,
			x = t.x,
			y = t.y,
			z = t.z,
			speed = 0,
		} :: Swing
		self.list[hero] = swing
	end
	return swing
end

local function letGo(self: Swings, hero: Hero, swing: Swing)
	if swing.anchor then
		local clock = self.world.host.clock
		swing.anchor = nil
		swing.freeAt, swing.force = clock, clock + S.After
		self.world.host.send("Swing", { userId = hero.player.UserId, id = 0 })
	end
end

local function endChain(self: Swings, hero: Hero, swing: Swing)
	if swing.chain > 0 then
		swing.chain, swing.last, swing.before = 0, 0, 0
		self.world.tell(hero, "SwingChain", { count = 0, coins = 0 })
	end
end

local function grow(self: Swings, hero: Hero, swing: Swing, id: number)
	if id == swing.last or id == swing.before or (swing.chain > 0 and swing.way < S.Way) then
		return
	end
	swing.way = 0
	swing.before, swing.last = swing.last, id
	swing.chain += 1
	local coins = 0
	for i, reward in Rules.Chain.Rewards do
		if swing.chain == reward.at then
			local paid = swing.paid[i] or 0
			swing.paid[i] = paid + 1
			coins = if paid < Rules.Chain.Paid then reward.coins else 0
			self.world.reward(hero, coins, reward.ult)
		end
	end
	self.world.tell(hero, "SwingChain", { count = swing.chain, coins = coins })
end

-- `data.id` = the anchor, 0 = let go
function Swings.use(self: Swings, hero: Hero, data: any)
	if type(data) ~= "table" or type(data.id) ~= "number" then
		return
	end
	local swing = swingOf(self, hero)
	local host = self.world.host
	if data.id == 0 then
		letGo(self, hero, swing)
		return
	end
	local a = host.layout.anchors[data.id]
	if not a or hero.down or hero.out or host.clock - swing.since < S.Every then
		return
	end
	local t = hero.target
	local reach = Rules.Range + S.Slack
	if (a.x - t.x) ^ 2 + (a.y - t.y) ^ 2 + (a.z - t.z) ^ 2 > reach * reach then
		return
	end
	swing.anchor, swing.since = a, host.clock
	swing.count = 0
	table.clear(swing.hits)
	host.send("Swing", { userId = hero.player.UserId, id = a.id })
	grow(self, hero, swing, a.id)
end

local function knock(self: Swings, hero: Hero, e: Horde.Enemy, wayX: number, wayZ: number)
	local world = self.world
	if e.state == STATE.Sleep then
		world.wake(e)
	end
	if e.monster.tier == "regular" then
		world.horde.climb:tumble(e, 0, 0, 0)
		e.vx, e.vy, e.vz = wayX * S.Out, S.Up * (0.8 + math.random() * 0.4), wayZ * S.Out
	elseif not e.action then
		e.kx += wayX * S.Shove * e.weight
		e.kz += wayZ * S.Shove * e.weight
	end
	world.damage(e, S.Damage, hero)
end

-- everybody on the way from the last place to this one
local function sweep(self: Swings, hero: Hero, swing: Swing, fromX: number, fromZ: number)
	local t, horde, clock = hero.target, self.world.horde, self.world.host.clock
	local dx, dz = t.x - fromX, t.z - fromZ
	local square = math.max(dx * dx + dz * dz, 0.01)
	local long = math.sqrt(square)
	local hit = 0
	for _, e in table.clone(horde.list) do
		if hit >= S.PerTick or swing.count >= S.Most then
			return
		end
		local k = math.clamp(((e.x - fromX) * dx + (e.z - fromZ) * dz) / square, 0, 1)
		local ox, oz = e.x - fromX - dx * k, e.z - fromZ - dz * k
		local reach = S.Radius + e.radius
		if
			horde.byId[e.id] == e
			and e.state ~= STATE.Tumble
			and ox * ox + oz * oz < reach * reach
			and math.abs(e.y - t.y) < S.Lean
			and (swing.hits[e] or -10) < clock - S.Again
		then
			swing.hits[e] = clock
			swing.count += 1
			hit += 1
			knock(self, hero, e, dx / long, dz / long)
		end
	end
end

-- once per tick, after the monsters moved
function Swings.step(self: Swings, dt: number)
	local clock = self.world.host.clock
	for hero, swing in self.list do
		local t = hero.target
		local fromX, fromY, fromZ = swing.x, swing.y, swing.z
		local moved = math.sqrt((t.x - fromX) ^ 2 + (t.y - fromY) ^ 2 + (t.z - fromZ) ^ 2)
		swing.x, swing.y, swing.z = t.x, t.y, t.z
		swing.way += moved
		-- positions arrive unevenly: some ticks see no step, the next one two. Farther than any swing in one tick is a teleport
		swing.speed += (moved / dt - swing.speed) * 0.4
		if hero.down or hero.out then
			letGo(self, hero, swing)
			swing.force = 0
			endChain(self, hero, swing)
			continue
		end
		local a = swing.anchor
		if a then
			local longest = if a.kind == "Launch" then 1 else Rules.Swing.Time + S.Late
			local reach = Rules.Range + S.Slack
			if clock - swing.since > longest or (a.x - t.x) ^ 2 + (a.y - t.y) ^ 2 + (a.z - t.z) ^ 2 > reach * reach then
				letGo(self, hero, swing)
			end
		elseif swing.chain > 0 and ((t.y < 0.7 and clock - swing.freeAt > 0.3) or clock - swing.freeAt > Rules.Chain.Keep) then
			swing.force = 0
			endChain(self, hero, swing)
		end
		if (swing.anchor or clock < swing.force) and swing.speed > S.Speed and moved > 0.2 and moved < 14 then
			hero.safeUntil = math.max(hero.safeUntil, clock + S.Safe)
			sweep(self, hero, swing, fromX, fromZ)
		end
	end
end

function Swings.leave(self: Swings, hero: Hero)
	local swing = self.list[hero]
	if swing then
		letGo(self, hero, swing)
		self.list[hero] = nil
	end
end

-- the run is over: nothing falls over any more
function Swings.clear(self: Swings)
	for hero, swing in self.list do
		letGo(self, hero, swing)
	end
	table.clear(self.list)
end

return Swings
