--!strict
-- The way to the next sector: the planet's gate rises out of the floor, opens and calls the crew. Only the look, the server
-- decides who is in. client/SectorTrip borrows the same model for the film (Gates.make).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Shows = require(Shared.Gates)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)

type Piece = { part: MeshPart, size: Vector3, center: Vector3, joint: Vector3, moves: boolean }
export type Gate = { pieces: { Piece }, facts: Shows.Facts, show: Shows.Show, at: CFrame, spin: number }

local Gates = {}
Gates.at = nil :: CFrame? -- of the gate that stands in the arena, front to the camera

local FRONT = CFrame.Angles(0, math.pi, 0) -- models look north, the camera stands in the south
local RISE = 0.9
local LIFT = 26 -- the pillar of light

local gate: Gate? = nil
local folder: Folder? = nil
local ring: Part? = nil
local pillar: Part? = nil
local sign: BillboardGui? = nil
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
	if sign then
		sign:Destroy()
	end
	folder, gate, ring, pillar, sign = nil, nil, nil, nil, nil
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

-- `wait`: seconds until one can go in
function Gates.open(id: string, floor: Vector3, wait: number)
	Gates.clear()
	local f = Instance.new("Folder")
	f.Name = "Gate"
	f.Parent = workspace
	folder = f
	local new = Gates.make(id, f)
	gate = new
	age, opens = 0, wait
	local at = Gates.turned(floor.X, floor.Y, floor.Z)
	Gates.at = at
	ring = light(Vector3.new(0.3, 21, 21), new.show.glow, 0.35, f)
	pillar = light(Vector3.new(LIFT, 5, 5), new.show.glow, 0.72, f)
	Gates.put(new, at * CFrame.new(0, -20, 0), 0)
	-- the ride waits under the floor: a texture loads only when its model stands near the camera, else it starts grey in the film
	local ride = Rigs.models[`Ride{id}`]
	if ride then
		local part = Models.piece(`Ride{id}`, "Body")
		part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
		part.Anchored = true
		part.CFrame = CFrame.new(floor - Vector3.new(0, ride.height + 2, 0))
		part.Parent = f
	end
	local top = 0
	for _, p in new.pieces do
		top = math.max(top, p.center.Y + p.size.Y / 2)
	end
	local board = UI.new("BillboardGui", {
		Name = "GateSign",
		Adornee = new.pieces[1].part,
		Size = UDim2.fromOffset(220, 50),
		StudsOffsetWorldSpace = Vector3.new(0, top * 0.5 + 3.5, 0),
		AlwaysOnTop = true,
		LightInfluence = 0,
		Enabled = false,
		Parent = f,
	})
	UI.label({ Text = "HOP IN!", TextSize = 34, Role = "title", Stroke = 5, Fit = false, Size = UDim2.fromScale(1, 1), Parent = board })
	sign = board
end

function Gates.step(dt: number)
	local g, at = gate, Gates.at
	if not g or not at then
		return
	end
	local before = age
	age += dt
	g.spin += dt * 1.6
	local rise = opens - RISE - 0.35
	if before < rise and age >= rise then
		Vfx.shake(0.5, 0.5)
		Vfx.ring(at.Position + Vector3.new(0, 0.4, 0), 13, g.show.glow, 0.5)
		UI.sound("GateRise")
	elseif before < opens and age >= opens then
		UI.sound("GateOpen")
		if sign then
			sign.Enabled = true
		end
	end
	local k = math.clamp((age - rise) / RISE, 0, 1)
	local up = 1 + 2.7 * (k - 1) ^ 3 + 1.7 * (k - 1) ^ 2 -- a little too high, then back
	local open = math.clamp((age - opens + 0.15) / 0.3, 0, 1)
	local breath = if age > opens then 1 + math.sin(age * 5) * 0.025 else 1
	Gates.put(g, at * CFrame.new(0, -20 * (1 - up), 0), open * (2 - open), breath)
	local lie = CFrame.new(at.Position) * CFrame.Angles(0, 0, math.rad(90))
	if ring then
		local wide = 21 * math.min(age / 0.35, 1) * (1 + math.sin(age * 5) * 0.03)
		ring.Size = Vector3.new(0.3, wide, wide)
		ring.CFrame = CFrame.new(0, 0.12, 0) * lie
	end
	if pillar then
		pillar.Transparency = if age > opens then 0.72 else 1
		pillar.CFrame = CFrame.new(0, LIFT / 2 + 12, 0) * lie
	end
end

return Gates
