--!strict
-- The ways to the next sector: two of the planet's gates rise out of the floor side by side, open, and each shows its prize and
-- what waits behind it (shared/Doors). Only the look, the server
-- decides who is in. client/SectorTrip borrows the same model for the film (Gates.make).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Doors = require(Shared.Doors)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Shows = require(Shared.Gates)
local Worlds = require(Shared.Worlds)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)

type Piece = { part: MeshPart, size: Vector3, center: Vector3, joint: Vector3, moves: boolean }
export type Gate = { pieces: { Piece }, facts: Shows.Facts, show: Shows.Show, at: CFrame, spin: number }

local Gates = {}
type Standing = { gate: Gate, at: CFrame, ring: Part, pillar: Part, sign: BillboardGui, scale: UIScale }

Gates.at = nil :: CFrame? -- the middle between the gates in the arena, front to the south. After Gates.choose the chosen one
-- the colour of every prize, on the gate and on its button
Gates.colors = {
	Coins = UI.Colors.Yellow,
	Power = UI.Colors.Teal,
	Heal = UI.Colors.Pink,
	Revive = UI.Colors.Green,
} :: { [string]: Color3 }

local FRONT = CFrame.Angles(0, math.pi, 0) -- models look north, the camera stands in the south
local RISE = 0.9
local LIFT = 26 -- the pillar of light

local standing: { Standing } = {}
local folder: Folder? = nil
local SIGN = Vector2.new(320, 204) -- pixels, shown SIGN_WIDE studs wide
local PILLAR = 0.86 -- how clear the light over a gate is
local SIGN_WIDE = 12
local age, opens = 0, 0

function Gates.turned(x: number, y: number, z: number): CFrame
	return CFrame.new(x, y, z) * FRONT
end

-- a planet's gate, not placed yet
function Gates.make(id: string, parent: Instance): Gate
	local name = if Rigs.models[`Gate{id}`] then `Gate{id}` else "ParkPortal" -- its mesh is not there yet
	local new: Gate = { pieces = {}, facts = Shows.facts(id), show = Shows.show(id), at = CFrame.identity, spin = 0 }
	for piece, data in Rigs.models[name].pieces do
		local part = Models.piece(name, piece)
		part.CanCollide, part.CanQuery, part.CanTouch = false, false, false
		part.Parent = parent
		table.insert(new.pieces, { part = part, size = data.size, center = data.center, joint = data.joint, moves = piece ~= "Body" })
	end
	return new
end

-- open = 0 to 1, swell: wider (or thinner) while it swallows or spits
function Gates.put(g: Gate, at: CFrame, open: number, swell: number?)
	local f = g.facts
	local fat = swell or 1
	local scale = Vector3.new(fat, 2 - fat, fat)
	g.at = at
	for _, p in g.pieces do
		local turn = CFrame.identity
		if p.moves then
			if f.mover == "hinge" then
				turn = CFrame.fromAxisAngle(f.axis, math.rad(f.open) * open)
			elseif f.mover == "slide" then
				turn = CFrame.new(f.by * open)
			elseif f.mover == "spin" then
				turn = CFrame.fromAxisAngle(f.axis, g.spin)
			end
		end
		p.part.Size = p.size * scale
		p.part.CFrame = at * CFrame.new(p.joint * scale) * turn * CFrame.new((p.center - p.joint) * scale)
	end
end

function Gates.clear()
	if folder then
		folder:Destroy()
	end
	folder = nil
	table.clear(standing)
	Gates.at = nil
end

local function light(size: Vector3, color: Color3, clear: number, parent: Instance): Part
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Cylinder
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Transparency = clear
	part.Size = size
	part.Anchored = true
	part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
	part.Parent = parent
	return part
end

-- what one wins, and what stands in the way
local function buildSign(level: Worlds.Level, door: Doors.Placed, over: Vector3, parent: Instance): (BillboardGui, UIScale)
	local prize = Doors.prizes[door.prize]
	local post = Instance.new("Part")
	post.Anchored, post.CanCollide, post.CanQuery, post.CanTouch, post.CastShadow = true, false, false, false, false
	post.Transparency = 1
	post.Size = Vector3.one
	post.Position = over
	post.Parent = parent
	local board = UI.new("BillboardGui", {
		Name = "GateSign",
		Adornee = post,
		Size = UDim2.fromScale(SIGN_WIDE, SIGN_WIDE * SIGN.Y / SIGN.X),
		AlwaysOnTop = true,
		LightInfluence = 0,
		Enabled = false,
		Parent = parent,
	})
	local scale = UI.new("UIScale")
	local box = UI.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(SIGN.X, SIGN.Y),
		BackgroundTransparency = 1,
		Parent = board,
	}, { scale })
	local badge = UI.new("Frame", {
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 4),
		Size = UDim2.fromOffset(136, 136),
		BackgroundColor3 = Gates.colors[door.prize],
		Parent = box,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(0.5, 0) }), UI.stroke(7) })
	UI.icon(prize.icon, 104, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5), Parent = badge })
	UI.label({
		Text = Doors.danger(level, door.twist),
		TextSize = 50,
		Role = "title",
		Stroke = 6,
		Fit = false,
		Position = UDim2.fromOffset(0, 142),
		Size = UDim2.new(1, 0, 0, 56),
		Parent = box,
	})
	return board, scale
end

-- `origin`: of the arena, `wait`: seconds until one can go in
function Gates.open(level: Worlds.Level, doors: { Doors.Placed }, origin: Vector3, wait: number)
	Gates.clear()
	local id = Worlds.list[level.world].id
	local f = Instance.new("Folder")
	f.Name = "Gate"
	f.Parent = workspace
	folder = f
	age, opens = 0, wait
	local middle = Vector3.zero
	for _, door in doors do
		local new = Gates.make(id, f)
		local floor = origin + Vector3.new(door.x, 0, door.z)
		middle += floor / #doors
		local at = Gates.turned(floor.X, floor.Y, floor.Z)
		Gates.put(new, at * CFrame.new(0, -20, 0), 0)
		local top = 0
		for _, p in new.pieces do
			top = math.max(top, p.center.Y + p.size.Y / 2)
		end
		local color = Gates.colors[door.prize]
		local sign, scale = buildSign(level, door, floor + Vector3.new(0, top * 0.62 + 1, 10), f)
		table.insert(standing, {
			gate = new,
			at = at,
			ring = light(Vector3.new(0.3, 17, 17), color, 0.6, f),
			pillar = light(Vector3.new(LIFT, 3, 3), color, PILLAR, f),
			sign = sign,
			scale = scale,
		})
	end
	Gates.at = Gates.turned(middle.X, middle.Y, middle.Z)
	-- the ride waits under the floor: a texture loads only when its model stands near the camera, else it starts grey in the film
	local ride = Rigs.models[`Ride{id}`]
	if ride then
		local part = Models.piece(`Ride{id}`, "Body")
		part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
		part.Anchored = true
		part.CFrame = CFrame.new(middle - Vector3.new(0, ride.height + 2, 0))
		part.Parent = f
	end
end

-- the crew goes through this one: the film begins there
function Gates.choose(index: number?)
	local one = standing[index or 0]
	if one then
		Gates.at = one.at
	end
end

function Gates.step(dt: number)
	if #standing == 0 then
		return
	end
	local before = age
	age += dt
	local rise = opens - RISE - 0.35
	if before < rise and age >= rise then
		Vfx.shake(0.5, 0.5)
		UI.sound("GateRise")
	elseif before < opens and age >= opens then
		UI.sound("GateOpen")
	end
	local k = math.clamp((age - rise) / RISE, 0, 1)
	local up = 1 + 2.7 * (k - 1) ^ 3 + 1.7 * (k - 1) ^ 2 -- a little too high, then back
	local open = math.clamp((age - opens + 0.15) / 0.3, 0, 1)
	local breath = if age > opens then 1 + math.sin(age * 5) * 0.025 else 1
	for _, one in standing do
		local at = one.at
		if before < rise and age >= rise then
			Vfx.ring(at.Position + Vector3.new(0, 0.4, 0), 13, one.ring.Color, 0.5)
		end
		one.gate.spin += dt * 1.6
		Gates.put(one.gate, at * CFrame.new(0, -20 * (1 - up), 0), open * (2 - open), breath)
		one.sign.Enabled = age >= opens
		one.scale.Scale = math.max(one.sign.AbsoluteSize.X / SIGN.X, 0.05)
		local lie = CFrame.new(at.Position) * CFrame.Angles(0, 0, math.rad(90))
		local wide = 17 * math.min(age / 0.35, 1) * (1 + math.sin(age * 5) * 0.03)
		one.ring.Size = Vector3.new(0.3, wide, wide)
		one.ring.CFrame = CFrame.new(0, 0.12, 0) * lie
		one.pillar.Transparency = if age > opens then PILLAR else 1
		one.pillar.CFrame = CFrame.new(0, LIFT / 2 + 12, 0) * lie
	end
end

return Gates
