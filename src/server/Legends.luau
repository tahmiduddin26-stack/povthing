--!strict
-- What kills set off: the explosions of an overdrive and everything the legendary cards do (Weapons.legendaries).
-- Links of a chain wait in a queue per player and go off every GameConfig.Chain.Every seconds, a few at a time. A link knows how deep
-- it is, so every chain ends. Numbers: GameConfig.Chain and GameConfig.Legendary.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Protocol = require(ReplicatedStorage.Shared.Protocol)
local Horde = require(script.Parent.Horde)

type Enemy = Horde.Enemy
export type Hero = { player: any, target: Horde.Target, cards: { [string]: number }, hp: number, down: boolean, out: boolean }
export type World = {
	horde: Horde.Horde,
	host: Horde.Host,
	origin: Vector3,
	fighters: { any },
	damage: (e: Enemy, seconds: number, hero: any) -> (), -- in seconds of shooting. Ignores who is gone already
	push: (e: Enemy, fromX: number, fromZ: number, force: number) -> (),
	heal: (hero: any, amount: number) -> (),
}
type Link = { x: number, y: number, z: number, depth: number, damage: number }
type Ghost = { ends: number, strikeAt: number }
type Slot = {
	booms: { Link },
	bolts: { Link },
	kills: number, -- for POP PARTY
	souls: number, -- for GHOST PARADE
	ghosts: { Ghost },
	shown: number,
	ice: number, -- freezes in this beat
	heal: number, -- waiting health
	dashAt: number,
}

local C = GameConfig.Chain
local L = GameConfig.Legendary
local SLEEP = Protocol.STATE.Sleep

local Legends = {}
Legends.__index = Legends

function Legends.new(world: World)
	return setmetatable({
		world = world,
		slots = {} :: { [Hero]: Slot },
		depth = 0, -- of the link that is going off right now, 0 = an ordinary shot
		beatAt = 0,
	}, Legends)
end
export type Legends = typeof(Legends.new(nil :: any))

local function slotOf(self: Legends, hero: Hero): Slot
	local slot = self.slots[hero]
	if not slot then
		slot = { booms = {}, bolts = {}, kills = 0, souls = 0, ghosts = {}, shown = 0, ice = 0, heal = 0, dashAt = 0 }
		self.slots[hero] = slot
	end
	return slot
end

local function queue(list: { Link }, e: Enemy, depth: number, damage: number)
	if #list < C.Queue then
		table.insert(list, { x = e.x, y = e.y, z = e.z, depth = depth, damage = damage })
	end
end

local function place(self: Legends, x: number, y: number, z: number): Vector3
	return self.world.origin + Vector3.new(x, y, z)
end

-- monsters around a spot, collected first: hurting them changes the horde's list
local function around(self: Legends, x: number, y: number, z: number, radius: number): { Enemy }
	local found = {}
	for _, e in self.world.horde.list do
		local reach = radius + math.min(e.radius, 3)
		if e.hp > 0 and math.abs(e.y - y) < radius + 2 and (e.x - x) ^ 2 + (e.z - z) ^ 2 < reach * reach then
			table.insert(found, e)
		end
	end
	return found
end

local function hit(self: Legends, hero: Hero, e: Enemy, seconds: number)
	self.world.damage(e, seconds * (if e.monster.tier == "regular" then 1 else C.BigShare), hero)
end

-- KILLS -----------------------------------------------------------------------------------------------------------------

-- monsters next to a kill freeze. Big ones only get slower, or they would never move again
local function freeze(self: Legends, e: Enemy)
	local clock = self.world.host.clock
	for _, other in around(self, e.x, e.y, e.z, L.IceRange) do
		if other ~= e and other.state ~= SLEEP and not other.golden then
			if other.monster.tier == "regular" then
				other.frozenUntil = math.max(other.frozenUntil, clock + L.IceTime)
			else
				other.slow, other.slowUntil = 0.3, clock + L.IceTime
			end
		end
	end
end

function Legends.killed(self: Legends, hero: Hero, e: Enemy, overdrive: boolean)
	local slot, cards, depth = slotOf(self, hero), hero.cards, self.depth
	if overdrive and depth < C.OverdriveDepth then
		queue(slot.booms, e, depth + 1, C.BoomDamage)
	end
	if cards.PopParty and depth == 0 then
		slot.kills += 1
		if slot.kills >= L.BoomEvery then
			slot.kills = 0
			if not overdrive then
				queue(slot.booms, e, C.OverdriveDepth, C.BoomDamage)
			end
		end
	end
	if cards.StormHeart and depth <= L.StormDepth then
		queue(slot.bolts, e, depth + 1, L.StormDamage)
	end
	if cards.GhostParade then
		slot.souls += 1
		if slot.souls >= L.GhostKills then
			slot.souls = 0
			local clock = self.world.host.clock
			if #slot.ghosts >= L.Ghosts then
				table.remove(slot.ghosts, 1)
			end
			table.insert(slot.ghosts, { ends = clock + L.GhostTime, strikeAt = clock + 0.3 })
		end
	end
	if cards.IceAge and slot.ice < L.IceKills then
		slot.ice += 1
		freeze(self, e)
	end
	if cards.MonsterMunch then
		slot.heal = math.min(slot.heal + L.Heal, L.HealMost)
	end
end

-- the dash of this player touched a monster
function Legends.dashed(self: Legends, hero: Hero, e: Enemy)
	local clock = self.world.host.clock
	if not hero.cards.WreckingBall then
		return
	end
	local slot = slotOf(self, hero)
	if clock >= slot.dashAt then
		slot.dashAt = clock + L.DashEvery
		queue(slot.booms, e, C.OverdriveDepth, L.DashDamage)
	end
end

-- LINKS -----------------------------------------------------------------------------------------------------------------

local function boom(self: Legends, hero: Hero, slot: Slot)
	local count = math.min(#slot.booms, C.Booms)
	if count == 0 then
		return
	end
	local now = table.move(slot.booms, 1, count, 1, {})
	table.move(slot.booms, count + 1, #slot.booms + count, 1)
	local points: { Vector3 } = {}
	for _, link in now do
		table.insert(points, place(self, link.x, link.y + 1, link.z))
		self.depth = link.depth
		for _, e in around(self, link.x, link.y, link.z, C.BoomRadius) do
			self.world.push(e, link.x, link.z, C.BoomPush)
			hit(self, hero, e, link.damage)
		end
	end
	self.depth = 0
	local from = table.remove(points, 1)
	self.world.host.send("Chain", { from = from, to = points, kind = "boom" })
end

-- the nearest few get zapped
local function zap(self: Legends, hero: Hero, link: Link)
	local targets = around(self, link.x, link.y, link.z, L.StormRange)
	table.sort(targets, function(a, b)
		return (a.x - link.x) ^ 2 + (a.z - link.z) ^ 2 < (b.x - link.x) ^ 2 + (b.z - link.z) ^ 2
	end)
	local to = {}
	for i = 1, math.min(#targets, L.StormTargets) do
		table.insert(to, place(self, targets[i].x, targets[i].y + targets[i].height * 0.5, targets[i].z))
	end
	if #to == 0 then
		return
	end
	self.world.host.send("Chain", { from = place(self, link.x, link.y + 2, link.z), to = to, kind = "bolt" })
	self.depth = link.depth
	for i = 1, #to do
		hit(self, hero, targets[i], link.damage)
	end
	self.depth = 0
end

local function bolt(self: Legends, hero: Hero, slot: Slot)
	for _ = 1, math.min(#slot.bolts, C.Bolts) do
		local link = table.remove(slot.bolts, 1)
		if link then
			zap(self, hero, link)
		end
	end
end

local function haunt(self: Legends, hero: Hero, slot: Slot)
	local clock = self.world.host.clock
	while slot.ghosts[1] and clock >= slot.ghosts[1].ends do
		table.remove(slot.ghosts, 1)
	end
	local n = #slot.ghosts
	if n ~= slot.shown then
		slot.shown = n
		hero.player:SetAttribute("Ghosts", if n > 0 then n else nil)
	end
	local t = hero.target
	self.depth = L.StormDepth + C.OverdriveDepth -- a ghost's kill starts nothing
	for i, ghost in slot.ghosts do
		if clock >= ghost.strikeAt then
			local a = clock * L.GhostSpin + i / n * math.pi * 2
			local x, z = t.x + math.cos(a) * L.GhostRing, t.z + math.sin(a) * L.GhostRing
			local best, bestD = nil, math.huge
			for _, e in around(self, x, t.y, z, L.GhostReach) do
				local d = (e.x - x) ^ 2 + (e.z - z) ^ 2
				if e.state ~= SLEEP and d < bestD then
					best, bestD = e, d
				end
			end
			if best then
				ghost.strikeAt = clock + L.GhostEvery
				local at = place(self, best.x, best.y + best.height * 0.5, best.z)
				self.world.host.send("Chain", { from = place(self, x, t.y + 3, z), to = { at }, kind = "bolt" })
				hit(self, hero, best, L.GhostDamage)
			end
		end
	end
	self.depth = 0
end

local function drop(self: Legends, hero: Hero, slot: Slot)
	table.clear(slot.booms)
	table.clear(slot.bolts)
	table.clear(slot.ghosts)
	if slot.shown > 0 then
		slot.shown = 0
		hero.player:SetAttribute("Ghosts", nil)
	end
	self.slots[hero] = nil
end

function Legends.step(self: Legends)
	local clock = self.world.host.clock
	if clock < self.beatAt - 0.001 then
		return
	end
	self.beatAt = clock + C.Every
	for hero, slot in self.slots do
		if hero.out or hero.down then
			drop(self, hero, slot)
			continue
		end
		slot.ice = 0
		if slot.heal > 0 then
			local part = math.min(slot.heal, L.HealMost * C.Every)
			slot.heal -= part
			self.world.heal(hero, part)
		end
		boom(self, hero, slot)
		bolt(self, hero, slot)
		haunt(self, hero, slot)
	end
end

-- the last monster fell, or everybody lost
function Legends.clear(self: Legends)
	for hero, slot in self.slots do
		drop(self, hero, slot)
	end
end

return Legends
