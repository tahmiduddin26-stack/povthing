--!strict
-- The goo rope of the hook, for the whole team, in the hub and in runs. Also the few helpers for loose parts and models that skills are drawn with.
-- One rope per player, reused. Ropes.step moves them on whatever clock its caller runs on.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local H = require(Shared.Skills).Hook
local Sound = require(script.Parent.Parent.Sound)
local Vfx = require(script.Parent.Parent.Vfx)

export type Spot = () -> Vector3? -- where something is right now, in the world. Nil = gone
export type Prop = { name: string, model: Model, parts: { BasePart }, sizes: { Vector3 }, centers: { Vector3 }, joints: { Vector3 } }
type Rope = {
	a: Attachment,
	b: Attachment,
	beams: { Beam },
	head: Prop,
	who: Player?,
	mine: boolean,
	goal: Spot,
	at: Vector3, -- the last known goal
	time: number,
	hold: number, -- seconds it stays stuck
	stuck: boolean,
	live: boolean,
}

local UP, WHITE = Vector3.yAxis, Color3.new(1, 1, 1)
local GOO, GOO_DARK = Color3.fromHex("7CF23F"), Color3.fromHex("1C6B2E")
local HEAD_SCALE = 1.4
local BACK = 0.14 -- seconds the rope needs to come back
local AWAY = CFrame.new(0, -500, 0)

local Ropes = {}
Ropes.AWAY = AWAY

local player = Players.LocalPlayer
local ropes: { Rope } = {}
local folder: Folder? = nil

-- PIECES --------------------------------------------------------------------------------------------------------------------

function Ropes.plain(shape: Enum.PartType, color: Color3): Part
	local part = Instance.new("Part")
	part.Shape = shape
	part.Color = color
	part.Material = Enum.Material.SmoothPlastic
	part.Anchored = true
	part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
	part.CFrame = AWAY
	return part
end

-- an attachment in the world, on a part of its own
function Ropes.seat(parent: Instance): (Part, Attachment)
	local part = Ropes.plain(Enum.PartType.Block, WHITE)
	part.Transparency = 1
	part.CFrame = CFrame.identity
	part.Parent = parent
	local spot = Instance.new("Attachment")
	spot.Parent = part
	return part, spot
end

-- a model from Blender, or a coloured ball while there is none
function Ropes.newProp(name: string, color: Color3, parent: Instance): Prop
	local rig = Rigs.models[name]
	local prop: Prop = { name = name, model = Instance.new("Model"), parts = {}, sizes = {}, centers = {}, joints = {} }
	if rig then
		prop.model = Models.build(name)
		for piece, data in rig.pieces do
			table.insert(prop.parts, prop.model:FindFirstChild(piece) :: BasePart)
			table.insert(prop.sizes, data.size)
			table.insert(prop.centers, data.center)
			table.insert(prop.joints, data.joint)
		end
	else
		local part = Ropes.plain(Enum.PartType.Ball, color)
		part.Name = "Body"
		part.Parent = prop.model
		prop.parts, prop.sizes = { part }, { Vector3.one * 3 }
		prop.centers, prop.joints = { UP * 1.5 }, { Vector3.zero }
	end
	prop.model.Parent = parent
	return prop
end

-- stands it at `base`, `scale` big. turns: piece -> its turn round its joint, grows: piece -> its own size
function Ropes.place(prop: Prop, base: CFrame, scale: number, turns: { [string]: CFrame }?, grows: { [string]: number }?)
	for i, part in prop.parts do
		local k = scale * (if grows then grows[part.Name] or 1 else 1)
		local turn = if turns then turns[part.Name] or CFrame.identity else CFrame.identity
		local size = prop.sizes[i] * math.max(k, 0.02)
		if part.Size ~= size then
			part.Size = size
		end
		part.CFrame = base * CFrame.new(prop.joints[i] * scale) * turn * CFrame.new((prop.centers[i] - prop.joints[i]) * k)
	end
end

function Ropes.hand(who: Player?): Vector3?
	local character = who and who.Character
	local part = character and (character:FindFirstChild("LeftHand") or character.PrimaryPart)
	return if part and part:IsA("BasePart") then part.Position else nil
end

-- ROPE ------------------------------------------------------------------------------------------------------------------------

-- dark rim, full colour, bright core
local ROPE = {
	{ color = GOO_DARK, width = 0.95, z = -0.1 },
	{ color = GOO, width = 0.62, z = 0 },
	{ color = GOO:Lerp(WHITE, 0.75), width = 0.2, z = 0.1 },
}

local function newRope(goal: Spot): Rope
	local home = folder or Instance.new("Folder")
	home.Name, home.Parent = "Ropes", workspace
	folder = home
	local part, a = Ropes.seat(home)
	local b = Instance.new("Attachment")
	b.Parent = part
	local beams = {}
	for _, layer in ROPE do
		local beam = Instance.new("Beam")
		beam.Attachment0, beam.Attachment1 = a, b
		beam.Color = ColorSequence.new(layer.color)
		beam.Width0, beam.Width1 = layer.width, layer.width * 0.7
		beam.ZOffset = layer.z
		beam.FaceCamera = true
		beam.LightInfluence = 0
		beam.Segments = 1
		beam.Transparency = NumberSequence.new(0)
		beam.Parent = part
		table.insert(beams, beam)
	end
	return {
		a = a,
		b = b,
		beams = beams,
		head = Ropes.newProp("GadgetHook", GOO, home),
		who = nil,
		mine = false,
		goal = goal,
		at = Vector3.zero,
		time = 0,
		hold = 0,
		stuck = false,
		live = false,
	}
end

-- `hold` = seconds it stays tight, math.huge until Ropes.free
function Ropes.throw(who: Player?, goal: Spot, hold: number)
	local at = goal()
	if not who or not at then
		return
	end
	local rope: Rope? = nil
	for _, r in ropes do
		if r.who == who then
			rope = r
			break
		elseif not r.live then
			rope = r
		end
	end
	if not rope then
		rope = newRope(goal)
		table.insert(ropes, rope :: Rope)
	end
	local r = rope :: Rope
	r.who, r.mine, r.goal, r.at, r.time, r.hold, r.stuck, r.live = who, who == player, goal, at, 0, hold, false, true
	for _, beam in r.beams do
		beam.Enabled = true
	end
	Sound.play("HookThrow", Ropes.hand(who))
end

-- lets go: the rope comes back to the hand
function Ropes.free(who: Player?)
	for _, r in ropes do
		if r.live and r.who == who then
			r.hold = math.min(r.hold, math.max(r.time - H.Out, 0))
		end
	end
end

local function endRope(rope: Rope)
	rope.live = false
	for _, beam in rope.beams do
		beam.Enabled = false
	end
	Ropes.place(rope.head, AWAY, 1)
end

local function stick(rope: Rope)
	rope.stuck = true
	if rope.hold > 0 then
		Sound.play("HookStick", rope.at)
		Vfx.emit("Goo", rope.at, GOO, 5, 1)
		Vfx.emit("Glow", rope.at, WHITE, 4, 1)
		Vfx.ring(rope.at, 5, GOO, 0.25)
	end
end

local function stepRope(rope: Rope, dt: number)
	rope.time += dt
	local from = Ropes.hand(rope.who)
	local t = rope.time
	if not from or t > H.Out + rope.hold + BACK then
		endRope(rope)
		return
	end
	rope.at = rope.goal() or rope.at
	local k = if t < H.Out then t / H.Out elseif t < H.Out + rope.hold then 1 else 1 - (t - H.Out - rope.hold) / BACK
	local tip = from:Lerp(rope.at, k)
	local way = tip - from
	local far = way.Magnitude
	local along = if far > 0.5 then way.Unit else Vector3.zAxis
	rope.a.WorldPosition, rope.b.WorldPosition = from, tip - along * math.min(far, 2.4)
	Ropes.place(rope.head, CFrame.lookAlong(tip - along * math.min(far, 2.6), along), HEAD_SCALE)
	if t >= H.Out and not rope.stuck then
		stick(rope)
	end
	-- goo drips off while it is tight
	if far > 5 and Vfx.quality(rope.mine) > 1 and math.floor(t * 20) ~= math.floor((t - dt) * 20) then
		Vfx.emit("Drops", from + way * math.random(), GOO, 1.6, 1)
	end
end

function Ropes.step(dt: number)
	for _, rope in ropes do
		if rope.live then
			stepRope(rope, dt)
		end
	end
end

function Ropes.clear()
	for _, rope in ropes do
		endRope(rope)
	end
end

return Ropes
