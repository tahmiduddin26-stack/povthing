--!strict
-- What the hook anchors look like, in arenas and in the hub. SWING = green core in a white hoop, LAUNCH = orange core with chevrons.
-- They hang in the air, look at the camera and never block anything. A disc on the floor shows how high they are. The one in reach grows and spins.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)
local Swings = require(Shared.Swings)

type Look = { core: BasePart, color: Color3, hoop: BasePart?, hoopHome: CFrame, lit: number, spin: number }
export type View = { looks: { [number]: Look }, group: Folder }

local Anchors = {}

local WHITE, INK = Color3.new(1, 1, 1), Color3.fromHex("141A3C")
Anchors.COLORS = { Swing = Color3.fromHex("7CF23F"), Launch = Color3.fromHex("FF7A1F") } :: { [string]: Color3 }

local FACE = CFrame.Angles(-math.rad(GameConfig.Camera.Pitch), 0, 0) -- its +Z looks into the camera
local CORE = 2.4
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

local function build(a: Swings.Anchor, origin: Vector3, parent: Instance): Look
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
	disc(2.4, 0.16, floor * CFrame.new(0, 0.1, 0) * FLAT, INK, Enum.Material.SmoothPlastic, parent)
	disc(1.9, 0.2, floor * CFrame.new(0, 0.12, 0) * FLAT, color, Enum.Material.SmoothPlastic, parent)
	return { core = core, color = color, hoop = hoop, hoopHome = home, lit = 0, spin = 0 }
end

-- origin = the point the anchors are measured from
function Anchors.build(list: { Swings.Anchor }, origin: Vector3, parent: Instance): View
	local group = Instance.new("Folder")
	group.Name = "Anchors"
	group.Parent = parent
	local view: View = { looks = {}, group = group }
	for _, a in list do
		view.looks[a.id] = build(a, origin, group)
	end
	return view
end

-- out of the way while the camera is close to a hero
function Anchors.hide(view: View, hidden: boolean)
	for _, p in view.group:GetChildren() do
		if p:IsA("BasePart") then
			p.LocalTransparencyModifier = if hidden then 1 else 0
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
