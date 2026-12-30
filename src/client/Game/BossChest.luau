--!strict
-- The chest the boss loses when it flees (client/Game/BossTease): it drops, rattles and springs open. The server has rolled what is
-- in it and paid it already (Progress.openChest), the counter only shows it once the lid is up.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Bus = require(script.Parent.Parent.Bus)
local Sound = require(script.Parent.Parent.Sound)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)
local ArenaView = require(script.Parent.ArenaView)
local Movement = require(script.Parent.Movement)

export type Find = { coins: number, jackpot: boolean }

local BossChest = {}

local MODEL = "LootChestCosmic"
local SCALE = 1.9
local LID = Rigs.models[MODEL].pieces.Head
local GOLD = Color3.fromHex("FFD23F")
-- seconds after the boss lost it: on the floor, the lid flies up, gone
local LANDS, OPENS, GONE = 0.6, 2, 3.6
local LID_TIME = 0.22
local RATTLES = { 0.85, 1.25, 1.6 } -- each one harder than the one before
local RATTLE = 0.26
local FROM = 9 -- studs over the floor, where the boss holds it
local HIGH = 7
local BESIDE = 12 -- studs from the gate, towards my hero if there is room
local TURNS = { 0, 40, -40, 80, -80, 120, -120, 180 } -- degrees, otherwise further round it
local ROOM = 4.5 -- half of the chest and a bit

type Show = { find: Find, model: Model, floor: Vector3, at: Vector3?, wait: number, time: number, opened: () -> () }
local show: Show? = nil

local function span(t: number, from: number, to: number): number
	return math.clamp((t - from) / (to - from), 0, 1)
end

-- free floor beside the gate, not in a rock and not on my hero
local function place(floor: Vector3): Vector3
	local hero = (Movement.position - floor) * Vector3.new(1, 0, 1)
	local way = if hero.Magnitude > 1 then hero.Unit else Vector3.zAxis
	local layout = ArenaView.layout
	local function free(at: Vector3): boolean
		if ((at - Movement.position) * Vector3.new(1, 0, 1)).Magnitude < ROOM + 1 then
			return false
		elseif not layout then
			return true
		end
		local x, z = at.X - ArenaView.origin.X, at.Z - ArenaView.origin.Z
		if math.max(math.abs(x), math.abs(z)) > layout.play - ROOM then
			return false
		end
		for _, p in layout.platforms do
			if math.abs(p.x - x) < p.half + ROOM and math.abs(p.z - z) < p.halfZ + ROOM then
				return false
			end
		end
		for _, s in layout.scenery do
			if math.abs(s.x - x) < s.half + ROOM and math.abs(s.z - z) < s.halfZ + ROOM then
				return false
			end
		end
		return true
	end
	for _, turn in TURNS do
		local at = floor + CFrame.Angles(0, math.rad(turn), 0) * way * BESIDE
		if free(at) then
			return at
		end
	end
	return floor + way * (BESIDE - 3) -- no room anywhere: close to the gate
end

-- `floor`: where the gate stands, `wait`: seconds until the boss loses it, `opened`: now the coins may be counted
function BossChest.start(find: Find, floor: Vector3, wait: number, opened: () -> ())
	BossChest.stop()
	local model = Models.build(MODEL, SCALE)
	model:PivotTo(CFrame.new(floor + Vector3.new(0, 500, 0)))
	model.Parent = workspace
	show = { find = find, model = model, floor = floor, at = nil, wait = wait, time = 0, opened = opened }
end

local function reveal(s: Show, at: Vector3)
	s.opened()
	if s.find.jackpot then
		Bus.fire("ChestJackpot", { at = at, coins = s.find.coins })
	else
		Vfx.explosion(at + Vector3.new(0, 2, 0), 7, GOLD)
		Bus.fire("LairClear", at)
		UI.toast(`BOSS CHEST! +{s.find.coins} COINS`, "good")
	end
end

-- whoever is through the gate before the lid is up still hears what was in it
function BossChest.stop()
	local s = show
	if s then
		show = nil
		s.model:Destroy()
		if s.time < OPENS then
			s.opened()
		end
	end
end

function BossChest.leave()
	local s = show
	if s and s.time < OPENS then
		UI.toast(if s.find.jackpot then `JACKPOT! +{s.find.coins} COINS` else `BOSS CHEST! +{s.find.coins} COINS`, "good")
	end
	BossChest.stop()
end

function BossChest.step(dt: number)
	local s = show
	if not s then
		return
	elseif s.wait > 0 then
		s.wait -= dt
		return
	end
	local before = s.time
	s.time += dt
	local t = s.time
	local function passed(at: number): boolean
		return before < at and t >= at
	end
	local at = s.at
	if not at then
		at = place(s.floor)
		s.at = at
	end
	local spot = at :: Vector3
	if t >= GONE then
		Vfx.ring(spot, 6, GOLD, 0.3)
		BossChest.stop()
		return
	end
	if passed(LANDS) then
		Vfx.ring(spot + Vector3.new(0, 0.3, 0), 7, GOLD, 0.35)
		Sound.play("PackThump", spot)
	elseif passed(OPENS) then
		reveal(s, spot)
	end
	local fall = span(t, 0, LANDS)
	local high = Vector3.new(0, FROM * (1 - fall) + 4 * HIGH * fall * (1 - fall), 0)
	local tilt = 0
	for i, begins in RATTLES do
		if passed(begins) then
			Vfx.emit("Stars", spot + Vector3.new(0, 4, 0), GOLD, 2, 2 + 2 * i)
			Sound.play("PackStrain", spot, 0.9 + 0.15 * i)
		end
		local k = span(t, begins, begins + RATTLE)
		if k > 0 and k < 1 then
			tilt = math.sin(k * math.pi * 4) * (1 - k) * 0.1 * i
			high += Vector3.new(0, math.sin(math.pi * k) * 0.35 * i, 0)
		end
	end
	local pivot = CFrame.new(s.floor:Lerp(spot, fall) + high) * CFrame.Angles(2 * math.pi * (1 - fall), 0, tilt)
	s.model:PivotTo(pivot * CFrame.Angles(0, math.pi, 0)) -- its front to the camera
	local lid = s.model:FindFirstChild("Head") :: BasePart?
	if lid and t > OPENS then
		local hinge = LID.joint * SCALE
		local k = span(t, OPENS, OPENS + LID_TIME)
		lid.CFrame = s.model:GetPivot() * CFrame.new(hinge) * CFrame.Angles(math.rad(105) * k, 0, 0) * CFrame.new(LID.center * SCALE - hinge)
	end
end

return BossChest
