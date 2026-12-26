--!strict
-- Health packs and power-ups on the floor of this screen: the floating models with their ring, the little pop when somebody takes one,
-- and the bubble round a hero with a shield. The server (server/Powerups) decides everything, it tells us with RunEvent "Power".
-- The arrows and the running times are in client/PowerHud, which reads `items` and `active`.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Bus = require(script.Parent.Parent.Bus)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)
local Pickups = require(script.Parent.Pickups)

type Look = { body: PVInstance, ring: Part }
export type Item = { kind: string, at: Vector3, born: number, ends: number, look: Look }
type Effect = { ends: number, seconds: number }
type Bubble = { part: Part, player: Player?, ends: number, rescue: boolean? }

local Powerups = {}

local P = GameConfig.Powerups
local SIZE = 5 -- studs, a hero is that tall
local BALL = 3.2
local RING = 9
local HIGH, BOB = 1.3, 0.45
local DROP, DROP_TIME = 14, 0.35 -- it falls in from a little above
local SPIN = 1.9 -- radians per second
local BLINKS = 2.5 -- per second, off for a third of it
local BUBBLE, BUBBLE_BLINK = 9, 1.5
local AWAY = CFrame.new(0, -5000, 0)

Powerups.items = {} :: { [number]: Item }
Powerups.active = {} :: { [string]: Effect } -- my own ones that are running
Powerups.colors = {} :: { [string]: Color3 }
for kind, info in P.Kinds do
	Powerups.colors[kind] = Color3.fromHex(info.color)
end

local player = Players.LocalPlayer
local origin = Vector3.zero
local folder: Folder? = nil
local pools: { [string]: { Look } } = {}
local bubbles: { [number]: Bubble } = {} -- by user id
local spareBubbles: { Part } = {}

local function plainPart(shape: Enum.PartType, size: Vector3): Part
	local p = Instance.new("Part")
	p.Shape = shape
	p.Size = size
	p.Material = Enum.Material.SmoothPlastic
	p.Anchored, p.CanCollide, p.CanTouch, p.CanQuery, p.CastShadow = true, false, false, false, false
	p.CFrame = AWAY
	return p
end

-- the model, or a coloured ball while its mesh is not there
local function makeBody(kind: string): PVInstance
	local name = `Power{kind}`
	local rig, store = Rigs.models[name], ReplicatedStorage:FindFirstChild("Models")
	local complete = rig ~= nil and store ~= nil
	if rig and store then
		for piece in rig.pieces do
			complete = complete and store:FindFirstChild(`{name}__{piece}`) ~= nil
		end
	end
	if complete then
		return Models.build(name, SIZE / math.max(rig.height, rig.radius * 2))
	end
	local ball = plainPart(Enum.PartType.Ball, Vector3.one * BALL)
	ball.Color = Powerups.colors[kind]
	ball.PivotOffset = CFrame.new(0, -BALL / 2, 0) -- like the models: the pivot is at the bottom
	return ball
end

local function makeRing(kind: string): Part
	local ring = plainPart(Enum.PartType.Block, Vector3.new(RING, 0.05, RING))
	ring.Transparency = 1
	local picture = Instance.new("Decal")
	picture.Texture = GameConfig.Assets.Ring
	picture.Face = Enum.NormalId.Top
	picture.Color3 = Powerups.colors[kind]
	picture.Transparency = 0.15
	picture.Parent = ring
	return ring
end

local function lookFor(kind: string): Look
	pools[kind] = pools[kind] or {}
	local look = table.remove(pools[kind])
	if not look then
		local fresh: Look = { body = makeBody(kind), ring = makeRing(kind) }
		fresh.body.Parent, fresh.ring.Parent = folder, folder
		look = fresh
	end
	return look :: Look
end

local function remove(id: number)
	local item = Powerups.items[id]
	if item then
		Powerups.items[id] = nil
		item.look.body:PivotTo(AWAY)
		item.look.ring.CFrame = AWAY
		table.insert(pools[item.kind], item.look)
	end
end

local function dropBubble(userId: number)
	local bubble = bubbles[userId]
	if bubble then
		bubbles[userId] = nil
		bubble.part.CFrame = AWAY
		table.insert(spareBubbles, bubble.part)
	end
end

local function blowBubble(userId: number, ends: number)
	dropBubble(userId)
	local part = table.remove(spareBubbles)
	if not part then
		local fresh = plainPart(Enum.PartType.Ball, Vector3.one * BUBBLE)
		fresh.Color = Powerups.colors.Shield
		fresh.Transparency = 0.7
		fresh.Parent = folder
		part = fresh
	end
	bubbles[userId] = { part = part :: Part, player = Players:GetPlayerByUserId(userId), ends = ends }
end

local guardEnds: number? = nil

-- the server lets nothing hurt us for so many seconds (server/Guard): the same bubble as the power-up, only shorter
function Powerups.guard(seconds: number, clock: number)
	if not folder or Powerups.active.Shield then
		return
	end
	blowBubble(player.UserId, clock + seconds)
	guardEnds = clock + seconds
	Bus.fire("Guard", true)
end

-- the same round somebody who helps a friend up, or was just helped. 0 seconds: they walked away
function Powerups.rescue(userId: number, seconds: number, clock: number)
	local bubble = bubbles[userId]
	if not folder or (bubble and not bubble.rescue) then -- a shield stays
		return
	elseif seconds <= 0 then
		dropBubble(userId)
	else
		blowBubble(userId, clock + seconds)
		bubbles[userId].rescue = true
	end
end

function Powerups.start(at: Vector3)
	Powerups.clear()
	origin = at
	local f = Instance.new("Folder")
	f.Name = "Powerups"
	f.Parent = workspace
	folder = f
end

function Powerups.clear()
	if guardEnds then
		guardEnds = nil
		Bus.fire("Guard", false)
	end
	for kind in Powerups.active do
		Bus.fire("PowerEnd", { kind = kind })
	end
	table.clear(Powerups.active)
	table.clear(Powerups.items)
	table.clear(pools)
	table.clear(bubbles)
	table.clear(spareBubbles)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

local function taken(d: any, clock: number)
	local item, mine = Powerups.items[d.id], d.userId == player.UserId
	local info, color = P.Kinds[d.kind], Powerups.colors[d.kind]
	if item then
		Vfx.ring(item.at, 6, color, 0.3)
		Vfx.emit(
			if d.kind == "Health" then "Hearts" else "Spark",
			item.at + Vector3.new(0, 3, 0),
			if d.kind == "Health" then Color3.new(1, 1, 1) else color,
			3,
			6
		)
		if d.kind == "Bomb" then
			Vfx.explosion(item.at, 9, color)
			Vfx.ring(item.at, P.Bomb.Radius, color, 0.4) -- how far it reaches
		end
		Bus.fire("PowerTaken", { kind = d.kind, position = item.at, mine = mine })
		remove(d.id)
	end
	if d.kind == "Shield" then
		blowBubble(d.userId, clock + d.seconds)
	end
	if mine then
		if d.seconds > 0 then
			Powerups.active[d.kind] = { ends = clock + d.seconds, seconds = d.seconds }
		elseif d.kind == "Magnet" then
			Pickups.pullAll()
		end
		UI.toast(info.text, "good")
	end
end

function Powerups.heard(d: any, clock: number)
	if not folder then
		return
	elseif d.what == "spawn" then
		local at = origin + Vector3.new(d.x, 0, d.z)
		local look = lookFor(d.kind)
		look.ring.CFrame = CFrame.new(at + Vector3.new(0, 0.14, 0))
		Powerups.items[d.id] = { kind = d.kind, at = at, born = clock, ends = clock + d.seconds, look = look }
		Bus.fire("PowerSpawn", { kind = d.kind, position = at })
	elseif d.what == "gone" then
		remove(d.id)
	elseif d.what == "taken" then
		taken(d, clock)
	elseif d.what == "end" then
		if d.kind == "Shield" then
			dropBubble(d.userId)
		end
		if d.userId == player.UserId and Powerups.active[d.kind] then
			Powerups.active[d.kind] = nil
			Bus.fire("PowerEnd", { kind = d.kind })
		end
	end
end

-- hidden for a moment, again and again, in its last seconds
local function blinks(left: number, last: number): boolean
	return left < last and left * BLINKS % 1 < 0.33
end

function Powerups.step(clock: number)
	if guardEnds and clock >= guardEnds then
		guardEnds = nil
		local bubble = bubbles[player.UserId]
		if not Powerups.active.Shield and bubble and not bubble.rescue then -- picked up meanwhile: that one stays
			dropBubble(player.UserId)
		end
		Bus.fire("Guard", false)
	end
	for id, item in Powerups.items do
		if blinks(item.ends - clock, P.Blink) then
			item.look.body:PivotTo(AWAY)
		else
			local fall = 1 - math.clamp((clock - item.born) / DROP_TIME, 0, 1)
			local y = HIGH + math.sin(clock * 2.4 + id) * BOB + DROP * fall * fall
			item.look.body:PivotTo(CFrame.new(item.at.X, item.at.Y + y, item.at.Z) * CFrame.Angles(0, clock * SPIN + id, 0))
		end
	end
	for userId, bubble in bubbles do
		if bubble.rescue and clock >= bubble.ends then
			dropBubble(userId)
			continue
		end
		local character = bubble.player and bubble.player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		bubble.part.CFrame = if root and not blinks(bubble.ends - clock, BUBBLE_BLINK) then CFrame.new(root.Position) else AWAY
	end
end

return Powerups
