--!strict
-- What the hook anchors look like, in arenas and in the hub. SWING = green core in a white hoop, LAUNCH = orange core with chevrons.
-- They hang in the air, look at the camera and never block anything. A disc on the floor shows how high they are. The one in reach grows and spins.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Swings = require(Shared.Swings)

type Look = { core: BasePart, color: Color3, hoop: BasePart?, hoopHome: CFrame, lit: number, spin: number, parts: { BasePart }, veil: number }
export type View = { looks: { [number]: Look }, group: Folder, hidden: boolean }

local Anchors = {}

local WHITE, INK = Color3.new(1, 1, 1), Color3.fromHex("141A3C")
Anchors.COLORS = { Swing = Color3.fromHex("7CF23F"), Launch = Color3.fromHex("FF7A1F") } :: { [string]: Color3 }

local faced = 0 -- the yaw of the camera they were last turned to, degrees
local FACE = CFrame.Angles(-math.rad(GameConfig.Flow.Camera.Pitch), 0, 0) -- its +Z looks into the camera
local CORE = 2.4
local VEIL, VEIL_NEAR, VEIL_SPEED = 0.82, 5.5, 8 -- how clear one gets, studs beside the line of sight, per second
local HOOP = 0.5 -- of the parkour hoop, which is 11.8 studs wide

local function part(shape: Enum.PartType, size: Vector3, cf: CFrame, color: Color3, material: Enum.Material, parent: Instance): Part
	local p = Instance.new("Part")
	p.Shape = shape
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.Material = material
	p.Color = color
	p.Size = size
	p.CFrame = cf
	p.Parent = parent
	return p
end

-- a standing cylinder has its axis along X
local function disc(radius: number, thick: number, cf: CFrame, color: Color3, material: Enum.Material, parent: Instance): Part
	return part(Enum.PartType.Cylinder, Vector3.new(thick, radius * 2, radius * 2), cf, color, material, parent)
end

local FLAT, ROUND = CFrame.Angles(0, 0, math.pi / 2), CFrame.Angles(0, math.pi / 2, 0)

local function build(a: Swings.Anchor, origin: Vector3, group: Instance): Look
	local parent = Instance.new("Folder") -- all that hangs up there, the disc on the floor is not in the way
	parent.Name = "Up"
	parent.Parent = group
	local color = Anchors.COLORS[a.kind]
	local at = CFrame.new(origin + Vector3.new(a.x, a.y, a.z)) * FACE
	disc(2.7, 0.3, at * CFrame.new(0, 0, -1) * ROUND, INK, Enum.Material.SmoothPlastic, parent)
	local core = part(Enum.PartType.Ball, Vector3.one * CORE, at, color, Enum.Material.Neon, parent)
	local hoop: BasePart? = nil
	local home = at
	local rig = Rigs.models.ParkRing
	if rig then
		local mesh = Models.piece("ParkRing", "Body")
		mesh.Size = rig.pieces.Body.size * HOOP
		home = at * CFrame.Angles(0, math.pi, 0) -- its arrows point at the camera
		mesh.CFrame = home * CFrame.new((rig.pieces.Body.center - Vector3.new(0, 6, 0)) * HOOP)
		mesh.Color = WHITE
		mesh.CastShadow = false
		mesh.Parent = parent
		hoop = mesh
	else
		disc(3.2, 0.2, at * CFrame.new(0, 0, -1.1) * ROUND, WHITE, Enum.Material.SmoothPlastic, parent)
	end
	if a.kind == "Launch" then -- two chevrons that point up on the screen
		for i = 0, 1 do
			for side = -1, 1, 2 do
				local bar = CFrame.new(side * 1.15, 3.9 + i * 1.5, 0) * CFrame.Angles(0, 0, -side * math.rad(38))
				part(Enum.PartType.Block, Vector3.new(3, 0.9, 0.6), at * bar, color, Enum.Material.Neon, parent)
				part(Enum.PartType.Block, Vector3.new(3.5, 1.4, 0.4), at * bar * CFrame.new(0, 0, -0.3), INK, Enum.Material.SmoothPlastic, parent)
			end
		end
	end
	local floor = CFrame.new(origin + Vector3.new(a.x, 0, a.z))
	disc(2.4, 0.16, floor * CFrame.new(0, 0.1, 0) * FLAT, INK, Enum.Material.SmoothPlastic, group)
	disc(1.9, 0.2, floor * CFrame.new(0, 0.12, 0) * FLAT, color, Enum.Material.SmoothPlastic, group)
	local parts: { BasePart } = {}
	for _, p in parent:GetChildren() do
		if p:IsA("BasePart") then
			table.insert(parts, p)
		end
	end
	return { core = core, color = color, hoop = hoop, hoopHome = home, lit = 0, spin = 0, parts = parts, veil = 0 }
end

-- they look at the camera, which turns. Not every frame: a few degrees do not show
function Anchors.face(view: View, yaw: number)
	if math.abs(yaw - faced) < 6 then
		return
	end
	local turn = CFrame.Angles(0, math.rad(yaw - faced), 0)
	faced = yaw
	for _, look in view.looks do
		local middle = look.core.Position
		local to = CFrame.new(middle) * turn * CFrame.new(-middle)
		for _, p in look.parts do
			p.CFrame = to * p.CFrame
		end
		look.hoopHome = to * look.hoopHome
	end
end

-- origin = the point the anchors are measured from
function Anchors.build(list: { Swings.Anchor }, origin: Vector3, parent: Instance): View
	local group = Instance.new("Folder")
	group.Name = "Anchors"
	group.Parent = parent
	faced = 0
	local view: View = { looks = {}, group = group, hidden = false }
	for _, a in list do
		view.looks[a.id] = build(a, origin, group)
	end
	return view
end

-- out of the way while the camera is close to a hero
function Anchors.hide(view: View, hidden: boolean)
	view.hidden = hidden
	for _, p in view.group:GetDescendants() do
		if p:IsA("BasePart") then
			p.LocalTransparencyModifier = if hidden then 1 else 0
		end
	end
	for _, look in view.looks do
		look.veil = 0
	end
end

-- one that hangs between the camera and something worth seeing gets clear
function Anchors.veil(view: View, eye: Vector3, seen: { Vector3 }, dt: number)
	if view.hidden then
		return
	end
	for _, look in view.looks do
		local at = look.core.Position - eye
		local want = 0
		for _, target in seen do
			local line = target - eye
			local k = at:Dot(line) / line:Dot(line)
			if k > 0 and k < 0.95 and (at - line * k).Magnitude < VEIL_NEAR then
				want = 1
				break
			end
		end
		if want ~= look.veil then
			look.veil += math.clamp(want - look.veil, -dt * VEIL_SPEED, dt * VEIL_SPEED)
			for _, p in look.parts do
				p.LocalTransparencyModifier = look.veil * VEIL
			end
		end
	end
end

local OFFSET = if Rigs.models.ParkRing then (Rigs.models.ParkRing.pieces.Body.center - Vector3.new(0, 6, 0)) * HOOP else Vector3.zero

-- `lit` = the one the hook would take, or hangs on. Only anchors that change are touched
function Anchors.step(view: View, lit: number?, dt: number)
	for id, look in view.looks do
		local want = if id == lit then 1 else 0
		if want == 0 and look.lit == 0 then
			continue
		end
		look.lit += math.clamp(want - look.lit, -dt * 6, dt * 9)
		look.spin = if look.lit == 0 then 0 else look.spin + dt * 5 * look.lit
		local k = look.lit
		look.core.Size = Vector3.one * CORE * (1 + k * (0.45 + 0.12 * math.sin(look.spin * 3)))
		look.core.Color = look.color:Lerp(WHITE, k * 0.55)
		local hoop = look.hoop
		if hoop then
			hoop.CFrame = look.hoopHome * CFrame.Angles(0, 0, look.spin) * CFrame.new(OFFSET)
		end
	end
end

return Anchors
