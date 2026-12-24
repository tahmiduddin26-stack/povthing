--!strict
-- Shows the kill streak and the rare moments without earning them. Studio only, nothing is sent to the server.
-- In a playtest, in the command bar of the CLIENT: workspace:SetAttribute("Fx", "Overdrive")
-- Ultimates: Bubble, Quake, Storm, Feast, Freeze, Meteor, Shadow, Dance, Rampage, Nova, or Ults for all of them (auras need a run).
-- Guns: Popper, Scatter, Buzz, Ranger, Frostray, Boomtube, Zapcoil, Starcannon, or Guns for all of them.
-- Abilities: Saws, Turret, Rockets, Spikes, Boomerang, Goo, Drone, Totem, Orb, Hole. "Saws 3" = level 3, 6 = evolved, no number = 1, 3, 5 and 6 in turn.
-- Arms = all ten at level 5, Load = the worst case: the fastest gun and all abilities evolved at once. In the hub they shoot at four toy targets.
-- Words: Tier 1 .. Tier 5, Overdrive, Exit, Golden, Jackpot, Away, Massacre, Legendary, Card, Boom, Bolt, Kills, Elite, Boss, All.
-- (An attribute, because the command bar gets its own copies of the modules. Inside the game Bus.fire("Preview", word) does the same.)

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Arsenal = require(script.Parent.Game.Arsenal)
local Bus = require(script.Parent.Bus)
local MonsterView = require(script.Parent.Game.MonsterView)
local Pieces = require(script.Parent.Pieces)
local State = require(script.Parent.State)
local Vfx = require(script.Parent.Vfx)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local FxPreview = {}
local rng = Random.new()

local function feet(): Vector3
	return Vfx.feetOf() or Vector3.zero
end

local function around(from: number, to: number): Vector3
	local angle, out = rng:NextNumber(0, math.pi * 2), rng:NextNumber(from, to)
	return feet() + Vector3.new(math.cos(angle) * out, 0, math.sin(angle) * out)
end

local function points(count: number, from: number, to: number): { Vector3 }
	local list = {}
	for _ = 1, count do
		table.insert(list, around(from, to) + Vector3.new(0, 1.5, 0))
	end
	return list
end

local function kill(hold: number, radius: number, combo: number)
	local at = around(8, 24)
	Bus.fire("Kill", {
		position = at + Vector3.new(0, 2, 0),
		push = (at - feet()).Unit,
		color = Vfx.PARTY[rng:NextInteger(1, #Vfx.PARTY)],
		mine = true,
		combo = combo,
		hold = hold,
		radius = radius,
	})
end

local function legendary(): any
	return Weapons.legendaries[rng:NextInteger(1, #Weapons.legendaries)]
end

local SHOWS: { [string]: (number?) -> () } = {}
local ULTS: { string } = {}

function SHOWS.Tier(n)
	for tier = 0, n or 5 do
		Bus.fire("Rampage", { tier = tier, fill = 0.3 })
		if tier == (n or 5) - 1 then
			task.wait(0.2)
		end
	end
end

function SHOWS.Overdrive(n)
	local seconds = n or GameConfig.Rampage.OverdriveTime
	Bus.fire("Overdrive", { on = true, seconds = seconds })
	Bus.fire("Rampage", { tier = 5, fill = 1 })
	task.wait(seconds)
	SHOWS.Exit()
end

function SHOWS.Exit()
	Bus.fire("Overdrive", { on = false, seconds = 0 })
	Bus.fire("Rampage", { tier = GameConfig.Rampage.After, fill = 0 })
end

function SHOWS.Golden()
	local at = around(14, 18)
	Bus.fire("Golden", { state = "spawn", at = at, coins = 0, gems = 0 })
	task.wait(5)
	Bus.fire("Golden", { state = "dead", at = at, coins = 120, gems = 5 })
end

function SHOWS.Jackpot()
	Bus.fire("Golden", { state = "dead", at = around(8, 12), coins = 120, gems = 5 })
end

function SHOWS.Away()
	Bus.fire("Golden", { state = "dead", at = around(8, 12), coins = 0, gems = 0 })
end

function SHOWS.Massacre()
	for _ = 1, 26 do
		kill(0, 2, 30)
	end
	task.wait(0.3)
	Bus.fire("Massacre", { count = 26, at = around(6, 10) })
end

function SHOWS.Legendary()
	local card = legendary()
	Bus.fire("Legendary", { id = card.id, title = card.title, blurb = card.blurb })
end

-- the draft with a legendary in it. Only inside a run, taking one does nothing
function SHOWS.Card()
	if not State.run then
		warn("[FxPreview] Card needs a run")
		return
	end
	local card = legendary()
	local ability, passive = Weapons.abilities[1], Weapons.passives[1]
	Bus.fire("Cards", {
		rerolls = 0,
		ends = os.clock() + 8,
		choices = {
			{ id = ability.id, kind = "ability", level = 1, title = ability.title, blurb = ability.blurb },
			{ id = card.id, kind = "legendary", level = 1, title = card.title, blurb = card.blurb, legendary = true },
			{ id = passive.id, kind = "passive", level = 2, title = passive.title, blurb = passive.blurb },
		},
	})
	task.delay(8, Bus.fire, "Cards", nil)
end

function SHOWS.Boom()
	for _ = 1, 4 do
		Bus.fire("Chain", { from = around(6, 20), to = points(3, 8, 26), kind = "boom" })
		task.wait(0.1)
	end
end

function SHOWS.Bolt()
	for _ = 1, 6 do
		Bus.fire("Chain", { from = around(4, 14) + Vector3.new(0, 1.5, 0), to = points(2, 10, 24), kind = "bolt" })
		task.wait(0.1)
	end
end

function SHOWS.Kills(n)
	for i = 1, n or 60 do
		kill(0, 2, i)
		task.wait(0.05)
	end
end

function SHOWS.Elite()
	kill(GameConfig.Effects.EliteFall, 4, 0)
end

function SHOWS.Boss()
	kill(GameConfig.Effects.BossFall, 9, 0)
end

for _, hero in Weapons.heroes do
	local word = string.upper(string.sub(hero.ult, 1, 1)) .. string.sub(hero.ult, 2)
	SHOWS[word] = function()
		Bus.fire("Ult", { player = Players.LocalPlayer, hero = hero.id, position = feet(), seconds = 3 })
	end
	table.insert(ULTS, word)
end

function SHOWS.Ults()
	for _, word in ULTS do
		SHOWS[word]()
		task.wait(3.2)
	end
end

-- GUNS AND ABILITIES: the real code of Game/Arsenal with a second owner whose hits do not count ------------------------------

type Demo = { owner: Arsenal.Owner, folder: Folder?, targets: { any }, set: Pieces.Set?, stepper: RBXScriptConnection? }
local demo: Demo? = nil

local function endDemo()
	local d = demo
	demo = nil
	if not d then
		return
	end
	if d.stepper then
		d.stepper:Disconnect()
	end
	if d.set then
		Pieces.close(d.set)
	end
	for _, target in d.targets do
		local i = table.find(MonsterView.list, target)
		if i then
			table.remove(MonsterView.list, i)
		end
	end
	if Arsenal.uses() == d.folder then
		Arsenal.dropOwner(d.owner)
		if d.stepper then -- it was only there for this
			Arsenal.clear()
		end
	end
end

-- there is no fight in the hub: the arsenal runs here for a while, against four blobs that stand still
local function hubRange(targets: { any }): (Folder?, Pieces.Set, RBXScriptConnection)
	local floor = feet()
	Arsenal.start(floor, function()
		return 0
	end)
	local folder = Arsenal.uses()
	local set = Pieces.open(floor, floor)
	for i, spot in { Vector3.new(12, 0, -14), Vector3.new(16, 0, -9), Vector3.new(-13, 0, -17), Vector3.new(4, 0, -26) } do
		Pieces.take(set, "Blob", Vfx.PARTY[i], CFrame.new(spot + Vector3.new(0, 2, 0)), Vector3.new(4, 4, 4), { dull = true })
		local target = {
			id = -i,
			x = spot.X,
			y = 0,
			z = spot.Z,
			radius = 2,
			height = 4,
			born = 1,
			state = -1,
			hurt = 0,
			cool = {},
			monster = { tier = "regular" },
		}
		table.insert(targets, target)
		table.insert(MonsterView.list, target :: any)
	end
	local clock = 0
	local stepper = RunService.Heartbeat:Connect(function(dt)
		if State.run or Arsenal.uses() ~= folder then
			endDemo()
			return
		end
		clock += dt
		Arsenal.step(clock, math.min(dt, 0.1))
	end)
	return folder, set, stepper
end

-- cards nil = the gun shoots, else only the abilities
local function arm(gun: string, cards: { [string]: number }?, shoots: boolean)
	endDemo()
	local targets: { any } = {}
	local folder, set, stepper = Arsenal.uses(), nil :: Pieces.Set?, nil :: RBXScriptConnection?
	if not State.run then
		folder, set, stepper = hubRange(targets)
	end
	local owner = Arsenal.addOwner(Players.LocalPlayer, { gun = gun, gunLevel = 1, hero = "", perks = {} }, cards or {}, true)
	if not shoots then
		owner.gunAt = math.huge
	end
	demo = { owner = owner, folder = folder, targets = targets, set = set, stepper = stepper }
end

local GUNS: { string } = {}
for _, gun in Weapons.guns do
	local word = string.upper(string.sub(gun.id, 4, 4)) .. string.sub(gun.id, 5)
	SHOWS[word] = function(n)
		arm(gun.id, nil, true)
		task.wait(n or 5)
		endDemo()
	end
	table.insert(GUNS, word)
end

function SHOWS.Guns()
	for _, word in GUNS do
		SHOWS[word](4)
	end
end

local ARMS = {
	Saws = "OrbitSaw",
	Turret = "Turret",
	Rockets = "Rockets",
	Spikes = "SpikeTrap",
	Boomerang = "Boomerang",
	Goo = "GooGrenade",
	Drone = "Drone",
	Totem = "Totem",
	Orb = "FrostOrb",
	Hole = "BlackHole",
}

local function ability(id: string, level: number)
	local cards = { [id] = math.clamp(level, 1, 5) }
	if level > 5 then
		cards[`{id}!`] = 1
	end
	arm(Weapons.guns[1].id, cards, false)
	task.wait(7)
	endDemo()
end

for word, id in ARMS do
	SHOWS[word] = function(n)
		for _, level in if n then { n } else { 1, 3, 5, 6 } do
			ability(id, level)
		end
	end
end

function SHOWS.Arms(n)
	for _, a in Weapons.abilities do
		ability(a.id, n or 5)
	end
end

function SHOWS.Load(n)
	local cards = { FireRate = 5 }
	for _, a in Weapons.abilities do
		cards[a.id], cards[`{a.id}!`] = 5, 1
	end
	arm("GunBuzz", cards, true)
	task.wait(n or 20)
	endDemo()
end

local ORDER = { "Kills", "Elite", "Tier", "Overdrive", "Massacre", "Golden", "Boom", "Bolt", "Legendary" }
function SHOWS.All()
	for _, name in ORDER do
		if name == "Tier" then
			for tier = 1, 5 do
				Bus.fire("Rampage", { tier = tier, fill = 0.5 })
				task.wait(2)
			end
		else
			SHOWS[name]()
			task.wait(2.5)
		end
	end
	Bus.fire("Rampage", { tier = 0, fill = 0 })
end

local show: thread? = nil
local function play(word: any)
	if type(word) ~= "string" or word == "" then
		return
	end
	local name, number = string.match(word, "^(%a+)%s*(%d*)")
	local fn = name and SHOWS[name]
	if not fn then
		warn(`[FxPreview] no {word}`)
		return
	end
	local old = show
	if old and coroutine.status(old) == "suspended" then
		pcall(task.cancel, old)
	end
	endDemo()
	show = task.spawn(fn, tonumber(number))
end

function FxPreview.init()
	if not RunService:IsStudio() then
		return
	end
	Bus.on("Preview", play)
	workspace:GetAttributeChangedSignal("Fx"):Connect(function()
		local word = workspace:GetAttribute("Fx")
		if word ~= nil then
			workspace:SetAttribute("Fx", nil) -- so the same word works again
			play(word)
		end
	end)
end

return FxPreview
