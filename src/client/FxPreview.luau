--!strict
-- Shows the kill streak and the rare moments without earning them. Studio only, nothing is sent to the server.
-- In a playtest, in the command bar of the CLIENT: workspace:SetAttribute("Fx", "Overdrive")
-- Words: Tier 1 .. Tier 5, Overdrive, Exit, Golden, Jackpot, Away, Massacre, Legendary, Card, Boom, Bolt, Kills, Elite, Boss, All.
-- (An attribute, because the command bar gets its own copies of the modules. Inside the game Bus.fire("Preview", word) does the same.)

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Bus = require(script.Parent.Bus)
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
