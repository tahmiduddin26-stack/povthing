--!strict
-- What belongs to the special hordes on this screen: the chest and the goo patch of a den, the sack a thief carries.
-- The server (server/Lairs) decides who sleeps, wakes and wins; it tells us with RunEvent "Lair".

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Models = require(ReplicatedStorage.Shared.Models)
local Rigs = require(ReplicatedStorage.Shared.Rigs)
local Bus = require(script.Parent.Parent.Bus)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)
local MonsterView = require(script.Parent.MonsterView)

type Lair = {
	kind: string,
	at: Vector3,
	enemy: number?,
	model: Model?,
	patch: BasePart?,
	radius: number,
	state: "calm" | "awake" | "open",
	since: number,
}

local Lairs = {}

local GOLD = Color3.fromHex("FFD23F")
local ANGRY = Color3.fromHex("FF5A3C")
local CHEST = "LootChestGold"
local CHEST_SCALE = 1.9
local LID = Rigs.models[CHEST].pieces.Head
local OPEN_TIME, STAY = 0.25, 1.4
local SEEN = 48 -- studs

local list: { [number]: Lair } = {}
local origin = Vector3.zero
local color = GOLD
local folder: Folder? = nil
local told: { [string]: boolean } = {} -- hints only once each time the game is played

local function hint(id: string, text: string, mood: string)
	if not told[id] then
		told[id] = true
		UI.toast(text, mood)
	end
end

function Lairs.start(at: Vector3, tint: Color3)
	Lairs.clear()
	origin, color = at, tint
	local f = Instance.new("Folder")
	f.Name = "Lairs"
	f.Parent = workspace
	folder = f
end

function Lairs.clear()
	table.clear(list)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

local function remove(id: number)
	local lair = list[id]
	if lair then
		if lair.model then
			lair.model:Destroy()
		end
		if lair.patch then
			lair.patch:Destroy()
		end
		list[id] = nil
	end
end

local function patchOf(at: Vector3, radius: number): BasePart
	local p = Instance.new("Part")
	p.Shape = Enum.PartType.Cylinder
	p.Material = Enum.Material.SmoothPlastic
	p.Color = color:Lerp(Color3.new(0, 0, 0), 0.45)
	p.Transparency = 0.35
	p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery, p.CastShadow = true, false, false, false, false
	p.Size = Vector3.new(0.1, radius * 2, radius * 2)
	p.CFrame = CFrame.new(at + Vector3.new(0, 0.12, 0)) * CFrame.Angles(0, 0, math.pi / 2)
	p.Parent = folder
	return p
end

function Lairs.heard(d: any)
	if not folder then
		return
	end
	if d.what == "open" then
		local at = origin + Vector3.new(d.x or 0, 0, d.z or 0)
		local lair: Lair = { kind = d.kind, at = at, enemy = d.enemy, radius = d.radius or 0, state = "calm", since = 0, model = nil, patch = nil }
		local model = if d.kind == "den" then Models.build(CHEST, CHEST_SCALE) else Models.build("LootCoinPile", 1.8)
		model:PivotTo(CFrame.new(at))
		model.Parent = folder
		lair.model = model
		if d.kind == "den" then
			lair.patch = patchOf(at, d.radius * 1.25)
		else
			UI.toast("TREASURE THIEF! CATCH IT!", "good")
			Bus.fire("LairThief")
		end
		list[d.id] = lair
		return
	end
	local lair = list[d.id]
	if d.what == "wake" then
		local at = origin + Vector3.new(d.x, 1, d.z)
		Vfx.ring(at, if lair then lair.radius * 1.5 else 14, ANGRY, 0.45)
		Vfx.shake(0.35, 0.3)
		Bus.fire("LairWake", at)
		hint(`wake{d.kind}`, if d.kind == "den" then "THEY WOKE UP! BEAT THEM ALL!" else "THE PATROL SAW YOU!", "bad")
		if lair then
			lair.state = "awake"
			if lair.patch then
				lair.patch.Color = ANGRY
			end
		end
	elseif d.what == "clear" then
		local at = if lair and lair.kind == "den" then lair.at else origin + Vector3.new(d.x, 0, d.z)
		Vfx.explosion(at + Vector3.new(0, 2, 0), 9, GOLD)
		Bus.fire("LairClear", at)
		UI.toast(`{if d.kind == "den" then "TREASURE" elseif d.kind == "thief" then "GOT THE THIEF" else "PATROL BEATEN"}! +{d.coins} COINS`, "good")
		if lair and lair.kind == "den" then
			lair.state, lair.since = "open", 0
			if lair.patch then
				lair.patch:Destroy()
				lair.patch = nil
			end
		else
			remove(d.id)
		end
	elseif d.what == "gone" then
		remove(d.id)
		UI.toast("THE THIEF GOT AWAY!", "bad")
	end
end

function Lairs.step(clock: number, dt: number, player: Vector3)
	for id, lair in list do
		local model = lair.model
		if not model then
			continue
		end
		if lair.kind == "thief" then
			local e = lair.enemy and MonsterView.byId[lair.enemy]
			if e and not e.deadAt then
				local bounce = math.abs(math.sin(clock * 9)) * 0.5
				model:PivotTo(CFrame.new(origin + Vector3.new(e.x, e.y + e.height * 0.92 + bounce, e.z)) * CFrame.Angles(0, e.yaw, 0))
			end
		elseif lair.state == "open" then
			lair.since += dt
			local k = math.min(lair.since / OPEN_TIME, 1)
			local lid = model:FindFirstChild("Head") :: BasePart?
			if lid then
				local hinge = LID.joint * CHEST_SCALE
				lid.CFrame = model:GetPivot() * CFrame.new(hinge) * CFrame.Angles(math.rad(105) * k, 0, 0) * CFrame.new(LID.center * CHEST_SCALE - hinge)
			end
			if lair.since > STAY then
				Vfx.ring(lair.at, 6, GOLD, 0.3)
				remove(id)
			end
		else
			-- the chest shivers a little: there is something in it
			local shiver = math.max(math.sin(clock * 2.2 + id), 0) ^ 8 * 0.06
			model:PivotTo(CFrame.new(lair.at) * CFrame.Angles(0, 0, math.sin(clock * 45) * shiver))
			if lair.state == "calm" and (lair.at - player).Magnitude < SEEN then
				hint("den", "SHH! A HORDE SLEEPS AROUND THAT CHEST", "good")
			end
		end
	end
end

return Lairs
