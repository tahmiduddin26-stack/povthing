--!strict
-- What monsters throw at you: glowing shots, warning circles and lines. The server decides who gets hit.

local Vfx = require(script.Parent.Parent.Vfx)

type Bolt = { part: BasePart, x: number, y: number, z: number, dx: number, dy: number, dz: number, ends: number }

local Threats = {}
local AWAY = CFrame.new(0, -5000, 0)
local bolts: { Bolt } = {}
local pool: { BasePart } = {}
local folder: Folder? = nil
local origin = Vector3.zero

function Threats.start(at: Vector3)
	Threats.clear()
	origin = at
	local f = Instance.new("Folder")
	f.Name = "Threats"
	f.Parent = workspace
	folder = f
end

function Threats.clear()
	table.clear(bolts)
	table.clear(pool)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

function Threats.bolt(d: any, clock: number)
	if not folder then
		return
	end
	local part = table.remove(pool)
	if not part then
		local p = Instance.new("Part")
		p.Shape = Enum.PartType.Ball
		p.Material = Enum.Material.Neon
		p.Color = Color3.fromRGB(255, 70, 90)
		p.Anchored = true
		p.CanCollide = false
		p.CanTouch = false
		p.CanQuery = false
		p.CastShadow = false
		p.Parent = folder
		part = p
	end
	local size = d.size * 1.5
	(part :: BasePart).Size = Vector3.new(size, size, size)
	table.insert(bolts, { part = part :: BasePart, x = d.x, y = d.y, z = d.z, dx = d.dx, dy = d.dy, dz = d.dz, ends = clock + d.life })
end

function Threats.circle(d: any)
	Vfx.telegraphCircle(origin + Vector3.new(d.x, (d.y or 0) + 0.35, d.z), d.radius, d.time)
end

function Threats.line(d: any)
	Vfx.telegraphLine(origin + Vector3.new(d.x, (d.y or 0) + 0.35, d.z), origin + Vector3.new(d.x2, (d.y or 0) + 0.35, d.z2), d.width, d.time)
end

function Threats.step(clock: number, dt: number, player: Vector3)
	for i = #bolts, 1, -1 do
		local b = bolts[i]
		b.x += b.dx * dt
		b.y += b.dy * dt
		b.z += b.dz * dt
		local at = origin + Vector3.new(b.x, b.y, b.z)
		if clock > b.ends or b.y < 0 or (at - player - Vector3.new(0, 2.5, 0)).Magnitude < 2 then
			b.part.CFrame = AWAY
			table.insert(pool, b.part)
			bolts[i] = bolts[#bolts]
			bolts[#bolts] = nil
		else
			b.part.CFrame = CFrame.new(at)
		end
	end
end

return Threats
