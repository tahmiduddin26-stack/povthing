--!strict
-- What monsters throw at you: glowing shots, warning circles and lines, rings that run over the floor and sweeping beams.
-- The server decides who gets hit. Rings and beams are drawn exactly as wide and as high as they hit (shared/Bosses).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Bosses = require(ReplicatedStorage.Shared.Bosses)
local Vfx = require(script.Parent.Parent.Vfx)

type Bolt = { part: BasePart, x: number, y: number, z: number, dx: number, dy: number, dz: number, ends: number }

type Wave = { parts: { BasePart }, x: number, z: number, at: number }
type Beam = { parts: { BasePart }, x: number, z: number, at: number, start: number, turn: number, count: number }

local Threats = {}
local SEGMENTS = 28
local HOT, CORE = Color3.fromHex("FF3D5A"), Color3.fromHex("FFF1C4")
local AWAY = CFrame.new(0, -5000, 0)
local bolts: { Bolt } = {}
local pool: { BasePart } = {}
local waves: { Wave } = {}
local beams: { Beam } = {}
local spare: { BasePart } = {} -- blocks for rings and beams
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
	table.clear(waves)
	table.clear(beams)
	table.clear(spare)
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

-- a rock was in its way: the one closest to this spot ends here
function Threats.stop(x: number, y: number, z: number)
	local best, near = nil, 6
	for _, b in bolts do
		local d = (Vector3.new(b.x, b.y, b.z) - Vector3.new(x, y, z)).Magnitude
		if d < near then
			best, near = b, d
		end
	end
	if best then
		best.ends = 0
	end
end

function Threats.circle(d: any)
	Vfx.telegraphCircle(origin + Vector3.new(d.x, (d.y or 0) + 0.35, d.z), d.radius, d.time)
end

function Threats.line(d: any)
	Vfx.telegraphLine(origin + Vector3.new(d.x, (d.y or 0) + 0.35, d.z), origin + Vector3.new(d.x2, (d.y or 0) + 0.35, d.z2), d.width, d.time)
end

local function block(color: Color3): BasePart
	local part = table.remove(spare)
	if not part then
		local p = Instance.new("Part")
		p.Material = Enum.Material.Neon
		p.Anchored = true
		p.CanCollide = false
		p.CanTouch = false
		p.CanQuery = false
		p.CastShadow = false
		p.CFrame = AWAY
		p.Parent = folder
		part = p
	end
	(part :: BasePart).Color = color
	return part :: BasePart
end

local function giveBack(parts: { BasePart })
	for _, part in parts do
		part.CFrame = AWAY
		table.insert(spare, part)
	end
end

-- a ring to jump over
function Threats.wave(d: any)
	if folder then
		local parts = {}
		for i = 1, SEGMENTS do
			parts[i] = block(if i % 2 == 0 then HOT else HOT:Lerp(CORE, 0.35))
		end
		table.insert(waves, { parts = parts, x = d.x, z = d.z, at = d.at })
	end
end

-- a warning lane where it starts, a thin one on the side it turns to, then the beam
function Threats.beam(d: any, clock: number)
	if not folder then
		return
	end
	local parts = {}
	local from = origin + Vector3.new(d.x, 0.35, d.z)
	for i = 1, d.count do
		table.insert(parts, block(HOT))
		table.insert(parts, block(CORE))
		local a = d.start + (i - 1) / d.count * math.pi * 2
		local tell = math.max(d.at - clock, 0.1)
		Vfx.telegraphLine(from, from + Vector3.new(math.sin(a), 0, math.cos(a)) * Bosses.Beam.Range, Bosses.Beam.Width, tell)
		local b = a + d.turn * math.rad(16)
		Vfx.telegraphLine(from, from + Vector3.new(math.sin(b), 0, math.cos(b)) * Bosses.Beam.Range * 0.7, 1, tell)
	end
	table.insert(beams, { parts = parts, x = d.x, z = d.z, at = d.at, start = d.start, turn = d.turn, count = d.count })
end

-- the boss is gone, and what it had set going goes with it
function Threats.calm()
	for _, w in waves do
		giveBack(w.parts)
	end
	for _, b in beams do
		giveBack(b.parts)
	end
	table.clear(waves)
	table.clear(beams)
end

local function stepWaves(clock: number)
	local W = Bosses.Wave
	for i = #waves, 1, -1 do
		local w = waves[i]
		local r = (clock - w.at) * W.Speed
		if r > W.Range then
			giveBack(w.parts)
			table.remove(waves, i)
		elseif r > 1 then
			-- the last bit sinks into the floor
			local tall = W.Height * math.clamp((W.Range - r) / 8, 0.1, 1)
			local size = Vector3.new(2 * r * math.tan(math.pi / SEGMENTS) + 0.2, tall, W.Width * 0.6)
			for n, part in w.parts do
				local a = n / SEGMENTS * math.pi * 2
				part.Size = size
				part.CFrame = CFrame.new(origin + Vector3.new(w.x + math.sin(a) * r, tall / 2, w.z + math.cos(a) * r)) * CFrame.Angles(0, a, 0)
			end
		end
	end
end

local function stepBeams(clock: number)
	local B = Bosses.Beam
	for i = #beams, 1, -1 do
		local b = beams[i]
		local t = clock - b.at
		if t > B.Sweep then
			giveBack(b.parts)
			table.remove(beams, i)
		elseif t > 0 then
			local swell = math.min(t / 0.12, (B.Sweep - t) / 0.2, 1) -- opens and closes, never just there
			for n = 1, b.count do
				local a = b.start + b.turn * Bosses.beamTurn(t) + (n - 1) / b.count * math.pi * 2
				local cf = CFrame.new(origin + Vector3.new(b.x, B.Height / 2, b.z)) * CFrame.Angles(0, a, 0) * CFrame.new(0, 0, B.Range / 2)
				local body, core = b.parts[n * 2 - 1], b.parts[n * 2]
				body.Size = Vector3.new(B.Width * swell, B.Height * 0.8, B.Range)
				core.Size = Vector3.new(B.Width * 0.4 * swell, B.Height, B.Range)
				body.CFrame, core.CFrame = cf, cf
			end
		end
	end
end

function Threats.step(clock: number, dt: number, player: Vector3)
	stepWaves(clock)
	stepBeams(clock)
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
