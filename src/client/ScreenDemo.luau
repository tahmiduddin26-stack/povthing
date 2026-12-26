--!strict
-- A little fight that plays by itself, for the boxes of client/ScreenChoice: the real hero, monsters and floor, seen with the camera of the
-- real game for that shape of screen. One fight, drawn into as many boxes as are asked for.
--
-- ScreenDemo.new() -> Demo      demo.show(view, upright)      demo.step(dt)      demo.stop()

local ContentProvider = game:GetService("ContentProvider")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Models = require(ReplicatedStorage.Shared.Models)
local Rigs = require(ReplicatedStorage.Shared.Rigs)
local CameraRig = require(script.Parent.Game.CameraRig)
local Motion = require(script.Parent.Motion)
local UI = require(script.Parent.UI)

type Monster = { model: string, at: Vector3, yaw: number, speed: number, hp: number, phase: number, died: number }
type Shot = { from: Vector3, target: Monster, born: number, time: number }
type Drawn = {
	view: ViewportFrame,
	camera: Camera,
	upright: boolean,
	hero: { { part: BasePart, name: string, joint: Vector3, arm: Vector3 } },
	face: { { part: BasePart, at: Vector3 } },
	gun: BasePart?,
	monsters: { { parts: { BasePart }, frames: { CFrame } } },
	shots: { BasePart },
	pops: { BasePart },
}

local ScreenDemo = {}
local V = Vector3.new
local AWAY = CFrame.new(0, -500, 0)
local FLOOR = 0
local KINDS = { "Gloopling", "Shroomer", "Gloopling", "Batbrat" }
local COUNT = 26
local CLOSER = 0.8 -- than in the game: the boxes are small. The same for both
local RING = { 44, 66 } -- where they come from, studs from the hero
local SHOTS, FIRE, SHOT_SPEED, REACH = 6, 0.2, 90, 46
local POP = 0.28
local GOO = Color3.fromHex("63DE3A")
local SKIN, INK = Color3.fromHex("FFCF9E"), Color3.fromHex("170A26")
local TOWERS = { V(-34, 0, -18), V(33, 0, 14), V(-20, 0, 52), V(24, 0, -56) }

local function piece(model: string, name: string, parent: Instance): BasePart
	local part = Models.piece(model, name)
	part.Size = Rigs.models[model].pieces[name].size
	part.Anchored = true
	part.CFrame = AWAY
	part.Parent = parent
	return part
end

local function ball(color: Color3, parent: Instance): BasePart
	return UI.new("Part", {
		Shape = Enum.PartType.Ball,
		Size = Vector3.one,
		Color = color,
		Material = Enum.Material.Neon,
		Anchored = true,
		CFrame = AWAY,
		Parent = parent,
	})
end

function ScreenDemo.new()
	local demo = {}
	local rng = Random.new()
	local clock = 0
	local hero, heading = V(0, 0, 0), 0
	local nextShot = 0
	local monsters: { Monster } = {}
	local shots: { Shot } = {}
	local drawn: { Drawn } = {}

	local function comeBack(m: Monster, near: number)
		local a, d = rng:NextNumber(0, math.pi * 2), rng:NextNumber(near, RING[2])
		m.at = hero + V(math.cos(a) * d, 0, math.sin(a) * d)
		m.hp, m.died = rng:NextInteger(1, 2), -10
	end
	for i = 1, COUNT do
		local m: Monster = {
			model = KINDS[i % #KINDS + 1],
			at = Vector3.zero,
			yaw = 0,
			speed = rng:NextNumber(8, 12),
			hp = 1,
			phase = rng:NextNumber(0, 5),
			died = -10,
		}
		comeBack(m, 18)
		monsters[i] = m
	end

	local function path(t: number): Vector3
		return V(math.sin(t * 0.55) * 20, 0, math.sin(t * 0.83 + 0.6) * 20)
	end

	local function nearest(): Monster?
		local best, near = nil, REACH
		for _, m in monsters do
			local d = (m.at - hero).Magnitude
			if m.hp > 0 and d < near then
				best, near = m, d
			end
		end
		return best
	end

	local function play(dt: number)
		clock += dt
		local before = hero
		hero = path(clock)
		local target = nearest()
		local look = if target then target.at - hero else hero - before
		if look.Magnitude > 0.01 then
			local want = math.atan2(-look.X, -look.Z)
			heading += math.atan2(math.sin(want - heading), math.cos(want - heading)) * math.min(dt * 12, 1)
		end
		for _, m in monsters do
			if m.hp <= 0 then
				if clock - m.died > POP + 0.5 then
					comeBack(m, RING[1])
				end
				continue
			end
			local way = hero - m.at
			local push = Vector3.zero
			for _, other in monsters do -- they keep out of each other
				local gap = m.at - other.at
				if other ~= m and other.hp > 0 and gap.Magnitude < 6 and gap.Magnitude > 0.01 then
					push += gap.Unit * (6 - gap.Magnitude)
				end
			end
			if way.Magnitude > 7 then
				m.at += way.Unit * m.speed * dt
			end
			m.at += push * dt * 3
			m.yaw = math.atan2(-way.X, -way.Z)
		end
		if target and clock > nextShot and #shots < SHOTS then
			nextShot = clock + FIRE
			table.insert(shots, { from = hero, target = target, born = clock, time = math.max((target.at - hero).Magnitude / SHOT_SPEED, 0.05) })
		end
		for i = #shots, 1, -1 do
			local s = shots[i]
			if clock - s.born >= s.time then
				table.remove(shots, i)
				if s.target.hp > 0 then
					s.target.hp -= 1
					if s.target.hp <= 0 then
						s.target.died = clock
					end
				end
			end
		end
	end

	local function draw(d: Drawn)
		local size = d.view.AbsoluteSize
		if size.Y < 1 then
			return
		end
		local pitch, distance = CameraRig.restFor(true, size.X / size.Y, d.upright)
		d.camera.CFrame = CFrame.new(hero * 0.9) * CFrame.Angles(-math.rad(pitch), 0, 0) * CFrame.new(0, 0, distance * CLOSER)
		local root = CFrame.new(hero + V(0, math.abs(math.sin(clock * 9)) * 0.4, 0)) * CFrame.Angles(0, heading, 0)
		for _, limb in d.hero do
			local swing = CFrame.identity
			if limb.name == "LegL" or limb.name == "LegR" then
				swing = CFrame.Angles(math.sin(clock * 9) * (if limb.name == "LegL" then 0.8 else -0.8), 0, 0)
			elseif limb.name == "ArmR" or limb.name == "ArmL" then
				swing = CFrame.Angles(math.rad(80), 0, 0)
			end
			limb.part.CFrame = root * CFrame.new(limb.joint) * swing * CFrame.new(limb.arm)
		end
		for _, f in d.face do
			f.part.CFrame = root * CFrame.new(f.at)
		end
		if d.gun then
			d.gun.CFrame = root * CFrame.new(1, 3.6, -3)
		end
		for i, m in monsters do
			local mine = d.monsters[i]
			local dead = clock - m.died
			if m.hp > 0 then
				Motion.pose(m.model, CFrame.new(m.at) * CFrame.Angles(0, m.yaw, 0), 1, clock + m.phase, 1, 0, 0, mine.frames, 1, 0)
				for k, part in mine.parts do
					part.CFrame = mine.frames[k]
				end
				d.pops[i].CFrame = AWAY
			else
				for _, part in mine.parts do
					part.CFrame = AWAY
				end
				local pop = d.pops[i]
				if dead < POP then
					local wide = 3 + 7 * dead / POP
					pop.Size, pop.Transparency = V(wide, wide, wide), dead / POP
					pop.CFrame = CFrame.new(m.at + V(0, 2, 0))
				else
					pop.CFrame = AWAY
				end
			end
		end
		for i, part in d.shots do
			local s = shots[i]
			part.CFrame = if s then CFrame.new(s.from:Lerp(s.target.at, math.min((clock - s.born) / s.time, 1)) + V(0, 3, 0)) else AWAY
		end
	end

	-- builds the fight a second time for this box. Yields while the models load
	function demo.show(view: ViewportFrame, upright: boolean)
		local d: Drawn =
			{ view = view, camera = Instance.new("Camera"), upright = upright, hero = {}, face = {}, gun = nil, monsters = {}, shots = {}, pops = {} }
		d.camera.FieldOfView = GameConfig.Camera.Fov
		d.camera.Parent = view
		local tile = Rigs.models.GardensTile
		for x = -3, 3 do
			for z = -4, 3 do
				piece("GardensTile", "Body", view).CFrame = CFrame.new(x * 32, FLOOR - tile.height / 2, z * 32 + 16)
			end
		end
		for _, at in TOWERS do
			piece("GardensTower", "Body", view).CFrame = CFrame.new(at + V(0, Rigs.models.GardensTower.height / 2, 0))
		end
		for name, data in Rigs.models.HeroRookie.pieces do
			table.insert(d.hero, { part = piece("HeroRookie", name, view), name = name, joint = data.joint, arm = data.center - data.joint })
		end
		for _, f in
			{
				{ size = V(1.16, 1.16, 1.16), color = SKIN, at = V(0, 4.6, 0) },
				{ size = V(0.15, 0.3, 0.06), color = INK, at = V(-0.24, 4.68, -0.59) },
				{ size = V(0.15, 0.3, 0.06), color = INK, at = V(0.24, 4.68, -0.59) },
			}
		do
			table.insert(d.face, { part = UI.new("Part", { Size = f.size, Color = f.color, Anchored = true, CFrame = AWAY, Parent = view }), at = f.at })
		end
		d.gun = piece("GunPopper", "Body", view)
		for i, m in monsters do
			local parts = {}
			for k, name in Motion.pieces(m.model) do
				parts[k] = piece(m.model, name, view)
			end
			d.monsters[i] = { parts = parts, frames = table.create(#parts, CFrame.identity) }
			d.pops[i] = ball(GOO, view)
		end
		for i = 1, SHOTS do
			d.shots[i] = ball(UI.Colors.Yellow, view)
			d.shots[i].Size = V(1.5, 1.5, 1.5)
		end
		table.insert(drawn, d)
		draw(d)
		view.CurrentCamera = d.camera
	end

	function demo.step(dt: number)
		play(math.min(dt, 0.05))
		for _, d in drawn do
			draw(d)
		end
	end

	function demo.stop()
		table.clear(drawn)
	end

	return demo
end

-- the meshes it needs, at most `patience` seconds
function ScreenDemo.preload(patience: number)
	Models.waitReady()
	local folder = ReplicatedStorage:WaitForChild("Models")
	local wanted = { HeroRookie = true, GunPopper = true, GardensTile = true, GardensTower = true }
	for _, name in KINDS do
		wanted[name] = true
	end
	local list: { any } = {}
	for name in wanted do
		for part in Rigs.models[name].pieces do
			local mesh = folder:FindFirstChild(`{name}__{part}`)
			if mesh then
				table.insert(list, mesh)
			end
		end
	end
	local done = false
	task.spawn(function()
		pcall(ContentProvider.PreloadAsync, ContentProvider, list)
		done = true
	end)
	local from = os.clock()
	while not done and os.clock() - from < patience do
		task.wait()
	end
end

return ScreenDemo
