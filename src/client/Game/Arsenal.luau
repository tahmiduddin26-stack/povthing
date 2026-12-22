--!strict
--!native
-- Guns and abilities of every player in the run. Aiming and shooting happen by themselves.
-- For the local player hits are real: they are shown at once and reported to the server in small batches.
-- For teammates the same code runs just for show.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Protocol = require(Shared.Protocol)
local Remotes = require(Shared.Remotes)
local Stats = require(Shared.Stats)
local Weapons = require(Shared.Weapons)
local Bus = require(script.Parent.Parent.Bus)
local Heat = require(script.Parent.Parent.Heat)
local Outfit = require(script.Parent.Parent.Outfit)
local State = require(script.Parent.Parent.State)
local Vfx = require(script.Parent.Parent.Vfx)
local MonsterView = require(script.Parent.MonsterView)

type Entry = MonsterView.Entry
export type Owner = {
	player: Player,
	mine: boolean,
	loadout: Stats.Loadout,
	cards: Stats.Cards,
	stats: Stats.Stats,
	x: number,
	y: number,
	z: number, -- feet, arena space
	aim: Vector3, -- flat direction
	target: Entry?,
	gunAt: number,
	timers: { [string]: number },
	saws: { BasePart },
	drones: { Model },
	totem: Model?,
	totemX: number,
	totemZ: number,
	boost: number, -- ultimates that speed you up end at this clock
	rampage: boolean,
}
type Shot = {
	owner: Owner,
	source: number,
	part: BasePart,
	x: number,
	y: number,
	z: number,
	dx: number,
	dy: number,
	dz: number,
	speed: number,
	left: number,
	pierce: number,
	blast: number,
	touched: { [Entry]: boolean },
}
type Thing = { owner: Owner, step: (t: Thing, dt: number) -> boolean, part: BasePart | Model | nil, model: string?, data: any }

local Arsenal = {}
Arsenal.owners = {} :: { Owner }

local AWAY = CFrame.new(0, -5000, 0)
local HIGH = GameConfig.Player

local origin = Vector3.zero
local clock = 0
local folder: Folder? = nil
local shots: { Shot } = {}
local shotPool: { BasePart } = {}
local things: { Thing } = {}
local modelPool: { [string]: { BasePart | Model } } = {}
local report: { Protocol.Hit } = {}
local reportAt = 0
local seq = 0
local comboOf: () -> number = function()
	return 0
end

-- POOLS -------------------------------------------------------------------------------------------------------

local function takeShot(color: Color3, size: Vector3): BasePart
	local p = table.remove(shotPool)
	if not p then
		local new = Instance.new("Part")
		new.Material = Enum.Material.Neon
		new.Anchored = true
		new.CanCollide = false
		new.CanTouch = false
		new.CanQuery = false
		new.CastShadow = false
		new.Parent = folder
		p = new
	end
	local part = p :: BasePart
	part.Color = color
	part.Size = size
	return part
end

local function takeModel(name: string): BasePart | Model
	local pool = modelPool[name]
	if pool and #pool > 0 then
		return table.remove(pool) :: any
	end
	local m = Models.build(name, 1.35)
	m.Parent = folder
	return m
end

local function giveModel(name: string, m: any)
	modelPool[name] = modelPool[name] or {}
	m:PivotTo(AWAY)
	table.insert(modelPool[name], m)
end

local function add(owner: Owner, model: string?, data: any, step: (Thing, number) -> boolean): Thing
	local t: Thing = { owner = owner, step = step, part = if model then takeModel(model) else nil, model = model, data = data }
	table.insert(things, t)
	return t
end

local function world(x: number, y: number, z: number): Vector3
	return Vector3.new(origin.X + x, origin.Y + y, origin.Z + z)
end

-- HITS ----------------------------------------------------------------------------------------------------------

local function hit(o: Owner, source: number, e: Entry, wait: number?)
	if e.deadAt then
		return
	end
	if not o.mine then
		e.hurt = math.max(e.hurt, 0.6)
		return
	end
	if wait then
		if (e.cool[source] or 0) > clock then
			return
		end
		e.cool[source] = clock + wait
	end
	seq = (seq + 1) % 65536
	local crit = Protocol.isCrit(seq, e.id, o.stats.crit)
	local heat = if State.run then State.run.camp or 0 else 0
	local amount = Stats.hitDamage(source, o.loadout, o.cards, o.stats)
		* (if crit then o.stats.critDamage else 1)
		* (if o.y >= HIGH.HighGroundHeight then 1 + (HIGH.HighGround - 1) * (1 - heat) else 1)
		* (if e.state == Protocol.STATE.Climb or e.state == Protocol.STATE.Leap then GameConfig.toughness(heat) else 1)
	table.insert(report, { source = source, seq = seq, id = e.id })
	Bus.fire("Hit", { position = world(e.x, e.y + e.height * 0.8, e.z), amount = amount, crit = crit, monster = e.monster })
	MonsterView.hit(e, amount, comboOf)
end

-- everything in a ball around a point
local function area(o: Owner, source: number, x: number, y: number, z: number, radius: number, wait: number?): number
	local n = 0
	for _, e in MonsterView.list do
		if not e.deadAt then
			local dx, dz = e.x - x, e.z - z
			local reach = radius + e.radius
			if dx * dx + dz * dz < reach * reach and y < e.y + e.height + radius and y + radius > e.y then
				hit(o, source, e, wait)
				n += 1
			end
		end
	end
	return n
end

local function blast(o: Owner, source: number, x: number, y: number, z: number, radius: number, color: Color3)
	Vfx.explosion(world(x, y, z), radius, color)
	area(o, source, x, y, z, radius)
end

-- the thickest crowd nearby: tries a few monsters and counts their neighbours
local function crowd(o: Owner, range: number): Entry?
	local best, most = nil, -1
	for _ = 1, 6 do
		local e = MonsterView.random(o.x, o.z, range)
		if not e then
			return nil
		end
		local n = 0
		for _, other in MonsterView.list do
			if (other.x - e.x) ^ 2 + (other.z - e.z) ^ 2 < 90 then
				n += 1
			end
		end
		if n > most then
			best, most = e, n
		end
	end
	return best
end

-- SHOTS ---------------------------------------------------------------------------------------------------------

local function shoot(
	o: Owner,
	source: number,
	from: Vector3,
	to: Vector3,
	speed: number,
	range: number,
	pierce: number,
	blastRadius: number,
	color: Color3,
	size: Vector3
)
	if #shots > 150 then
		return
	end
	local d = to - from
	local dir = if d.Magnitude > 0.1 then d.Unit else o.aim
	local power = if o.mine then Heat.power() else 0
	if power > 0 then -- longer, thicker and in the colour of the streak. Only looks, hits stay the same
		local wide = 1 + power * 0.08
		color, size = Heat.warm(color, 0.75), Vector3.new(size.X * wide, size.Y * wide, size.Z * (1 + power * 0.22))
	end
	table.insert(shots, {
		owner = o,
		source = source,
		part = takeShot(color, size),
		x = from.X - origin.X,
		y = from.Y - origin.Y,
		z = from.Z - origin.Z,
		dx = dir.X,
		dy = dir.Y,
		dz = dir.Z,
		speed = speed,
		left = range,
		pierce = pierce,
		blast = blastRadius,
		touched = {},
	})
end

local shotParts: { BasePart } = {}
local shotFrames: { CFrame } = {}

local function endShot(i: number)
	local s = shots[i]
	s.part.CFrame = AWAY
	table.insert(shotPool, s.part)
	shots[i] = shots[#shots]
	shots[#shots] = nil
end

local function stepShots(dt: number)
	table.clear(shotParts)
	table.clear(shotFrames)
	for i = #shots, 1, -1 do
		local s = shots[i]
		local move = s.speed * dt
		local steps = math.ceil(move / 2.5)
		local part = move / steps
		local done = false
		for _ = 1, steps do
			s.x += s.dx * part
			s.y += s.dy * part
			s.z += s.dz * part
			s.left -= part
			for _, e in MonsterView.list do
				if not e.deadAt and not s.touched[e] then
					local dx, dz = e.x - s.x, e.z - s.z
					local reach = e.radius + 0.9
					if dx * dx + dz * dz < reach * reach and s.y > e.y - 1.5 and s.y < e.y + e.height + 1.5 then
						if s.blast > 0 then
							blast(s.owner, s.source, s.x, s.y, s.z, s.blast, s.part.Color)
							done = true
							break
						end
						s.touched[e] = true
						hit(s.owner, s.source, e)
						s.pierce -= 1
						if s.pierce < 0 then
							done = true
							break
						end
					end
				end
			end
			if done then
				break
			end
			if s.left <= 0 or s.y < 0.2 then
				if s.blast > 0 then
					blast(s.owner, s.source, s.x, math.max(s.y, 0.5), s.z, s.blast, s.part.Color)
				end
				done = true
				break
			end
		end
		if done then
			endShot(i)
		else
			table.insert(shotParts, s.part)
			table.insert(shotFrames, CFrame.lookAlong(world(s.x, s.y, s.z), Vector3.new(s.dx, s.dy, s.dz)))
		end
	end
	if #shotParts > 0 then
		workspace:BulkMoveTo(shotParts, shotFrames, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

local function chest(e: Entry): Vector3
	return world(e.x, e.y + e.height * 0.5, e.z)
end

local function turn(v: Vector3, degrees: number): Vector3
	local a = math.rad(degrees)
	local c, s = math.cos(a), math.sin(a)
	return Vector3.new(v.X * c - v.Z * s, v.Y, v.X * s + v.Z * c)
end

local function fireGun(o: Owner, gun: Weapons.Gun, target: Entry)
	local from = Outfit.muzzle(o.player) or world(o.x, o.y + 2.5, o.z) + o.aim * 2
	local to = chest(target)
	local power = if o.mine then Heat.power() else 0
	local color = if o.mine then Heat.warm(gun.color, 0.75) else gun.color
	Vfx.muzzle(from, o.aim, color, power)
	Outfit.recoil(o.player, math.min(gun.damage / 14, 1.6))
	Bus.fire("Shot", { gun = gun.id, position = from, mine = o.mine })
	if gun.kind == "chain" then
		local seen: { [Entry]: boolean } = {}
		local at, e = from, target
		for _ = 1, gun.count do
			Vfx.lightning(at, chest(e), color)
			hit(o, gun.source, e)
			seen[e] = true
			at = chest(e)
			local nextOne = MonsterView.nearest(e.x, e.y, e.z, gun.radius * o.stats.area, seen)
			if not nextOne then
				break
			end
			e = nextOne
		end
	elseif gun.kind == "beam" then
		local d = to - from
		local dir = d.Unit
		local reach = math.min(d.Magnitude + 6, gun.range)
		Vfx.beam(from, from + dir * reach, color, 1.3 * (1 + power * 0.08))
		local left = gun.pierce + 1
		for _, e in MonsterView.list do
			if left > 0 and not e.deadAt then
				local rel = chest(e) - from
				local along = rel:Dot(dir)
				if along > 0 and along < reach and (rel - dir * along).Magnitude < e.radius + gun.radius then
					hit(o, gun.source, e)
					left -= 1
				end
			end
		end
	else
		for i = 1, gun.count do
			local angle = if gun.count > 1 then (i - (gun.count + 1) / 2) * gun.spread / (gun.count - 1) else (math.random() - 0.5) * gun.spread
			local dir = turn(to - from, angle)
			local range = gun.range + 8
			if gun.kind == "rocket" then
				range = math.min(range, dir.Magnitude + 2)
			end
			shoot(o, gun.source, from, from + dir, gun.speed, range, gun.pierce, gun.radius * o.stats.area, gun.color, gun.bullet)
		end
	end
end

-- ABILITIES -------------------------------------------------------------------------------------------------------

local function ready(o: Owner, id: string, seconds: number): boolean
	if clock >= (o.timers[id] or 0) then
		o.timers[id] = clock + seconds
		return true
	end
	return false
end

local function place(t: Thing, cf: CFrame)
	(t.part :: any):PivotTo(cf)
end

local use: { [string]: (o: Owner, a: Weapons.Ability, level: number, evolved: boolean, dt: number) -> () } = {}

function use.OrbitSaw(o, a, level, evolved)
	local rings = if evolved then 2 else 1
	local count = a.count[level]
	while #o.saws < count * rings do
		local saw = Models.piece("ArmOrbitSaw", "Body")
		saw.Size *= 1.2
		saw.Parent = folder
		table.insert(o.saws, saw)
	end
	for i, saw in o.saws do
		local ring = if i > count then 2 else 1
		local r = a.radius[level] * o.stats.area * (if ring == 2 then 1.7 else 1)
		local spin = clock * (if ring == 2 then -2.4 else 3.4) + i / count * math.pi * 2
		local x, z = o.x + math.cos(spin) * r, o.z + math.sin(spin) * r
		saw.CFrame = CFrame.new(world(x, o.y + 1.6, z)) * CFrame.Angles(0, clock * 16, 0)
		area(o, a.source, x, o.y + 1, z, 2.2, 0.3)
	end
end

function use.Turret(o, a, level, evolved)
	if not ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		return
	end
	for i = 1, a.count[level] do
		local spin = i / a.count[level] * math.pi * 2 + clock
		local x, z = o.x + math.cos(spin) * 5, o.z + math.sin(spin) * 5
		local ends = clock + a.duration[level] * o.stats.duration
		local rate = 3.2 * o.stats.fireRate * (if evolved then 2 else 1)
		local floor = if o.y > 5 then o.y else 0
		add(o, "ArmTurret", { at = 0, yaw = 0, born = clock }, function(t)
			local e = MonsterView.nearest(x, floor, z, a.radius[level])
			if e then
				t.data.yaw = math.atan2(x - e.x, z - e.z)
				if clock >= t.data.at then
					t.data.at = clock + 1 / rate
					local from = world(x, floor + 2.6, z)
					shoot(o, a.source, from, chest(e), 130, a.radius[level] + 6, 0, 0, a.color, Vector3.new(0.6, 0.6, 1.8))
				end
			end
			local grow = math.min((clock - t.data.born) * 5, 1)
			place(t, CFrame.new(world(x, floor - (1 - grow) * 3, z)) * CFrame.Angles(0, t.data.yaw, 0))
			return clock >= ends
		end)
	end
end

function use.Rockets(o, a, level, evolved)
	if not ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		return
	end
	for i = 1, a.count[level] * (if evolved then 2 else 1) do
		local e = if i % 2 == 1 then crowd(o, 50) else MonsterView.random(o.x, o.z, 50)
		if e then
			local x, y, z = e.x, if e.y > 3 then e.y else 1, e.z -- monsters up on a platform or a pile are hit up there
			local lands = clock + 0.55 + i * 0.12
			local radius = a.radius[level] * o.stats.area
			add(o, "ArmStrikeRocket", nil, function(t)
				local left = lands - clock
				if left <= 0 then
					blast(o, a.source, x, y, z, radius, a.color)
					return true
				end
				place(t, CFrame.new(world(x + left * 10, y + left * 85, z)) * CFrame.Angles(0, clock * 6, 0))
				return false
			end)
		end
	end
end

function use.SpikeTrap(o, a, level, evolved)
	if not ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		return
	end
	for i = 1, a.count[level] do
		local x = o.x + (if i == 1 then 0 else math.random(-9, 9))
		local z = o.z + (if i == 1 then 0 else math.random(-9, 9))
		local ends = clock + a.duration[level] * o.stats.duration
		local born = clock
		local radius = a.radius[level] * o.stats.area
		add(o, "ArmSpikeTrap", nil, function(t)
			local grow = math.min((clock - born) * 6, 1)
			place(t, CFrame.new(world(x, (grow - 1) * 2.5, z)))
			area(o, a.source, x, 0.5, z, radius, 0.5)
			if clock >= ends then
				if evolved then
					blast(o, a.source, x, 1, z, radius * 1.7, a.color)
				end
				return true
			end
			return false
		end)
	end
end

function use.Boomerang(o, a, level, evolved)
	if not ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		return
	end
	local count = if evolved then 8 else a.count[level]
	for i = 1, count do
		local dir = turn(o.aim, if evolved then i * 45 else (i - (count + 1) / 2) * 32)
		local born = clock
		local life = a.duration[level]
		local x0, y0, z0 = o.x, o.y, o.z
		add(o, "ArmBoomerang", nil, function(t)
			local k = (clock - born) / life
			local out = math.sin(math.min(k, 1) * math.pi) * 34
			-- flies out in a curve and returns to wherever you are by then
			local bx, bz = x0 + (o.x - x0) * k, z0 + (o.z - z0) * k
			local side = math.sin(k * math.pi * 2) * 7
			local x = bx + dir.X * out - dir.Z * side
			local z = bz + dir.Z * out + dir.X * side
			local y = y0 + (o.y - y0) * k + 2
			place(t, CFrame.new(world(x, y, z)) * CFrame.Angles(0, clock * 22, 0))
			area(o, a.source, x, y, z, a.radius[level] * o.stats.area, 0.35)
			return k >= 1
		end)
	end
end

function use.GooGrenade(o, a, level, evolved)
	if not ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		return
	end
	for _ = 1, a.count[level] do
		local e = crowd(o, 40)
		if e then
			local x0, y0, z0, x1, z1 = o.x, o.y + 3, o.z, e.x, e.z
			local y1 = if e.state == Protocol.STATE.Climb then 0 else e.y -- into the foot of a pile
			local born = clock
			local radius = a.radius[level] * o.stats.area * (if evolved then 1.5 else 1)
			local seconds = a.duration[level] * o.stats.duration
			add(o, "ArmGooGrenade", nil, function(t)
				local k = (clock - born) / 0.6
				if k < 1 then
					place(
						t,
						CFrame.new(world(x0 + (x1 - x0) * k, y0 + (y1 - y0) * k + math.sin(k * math.pi) * 12, z0 + (z1 - z0) * k))
							* CFrame.Angles(clock * 9, 0, 0)
					)
					return false
				end
				Vfx.puddle(world(x1, y1 + 0.3, z1), radius, a.color, seconds)
				local ends = clock + seconds
				add(o, nil, nil, function()
					area(o, a.source, x1, y1, z1, radius, 0.4)
					return clock >= ends
				end)
				return true
			end)
		end
	end
end

function use.Drone(o, a, level, evolved)
	local count = a.count[level] + (if evolved then 2 else 0)
	while #o.drones < count do
		local d = Models.build("ArmDrone", 1.1)
		d.Parent = folder
		table.insert(o.drones, d)
	end
	local fire = ready(o, a.id, a.cooldown[level] / o.stats.fireRate)
	for i, d in o.drones do
		local spin = clock * 1.1 + i / count * math.pi * 2
		local x, z = o.x + math.cos(spin) * 6, o.z + math.sin(spin) * 6
		local y = o.y + 7 + math.sin(clock * 3 + i) * 0.6
		local e = MonsterView.nearest(x, y, z, a.radius[level])
		d:PivotTo(CFrame.new(world(x, y, z)) * CFrame.Angles(0, if e then math.atan2(x - e.x, z - e.z) else -spin, 0))
		if fire and e then
			shoot(o, a.source, world(x, y, z), chest(e), 150, a.radius[level] + 8, 0, 0, a.color, Vector3.new(0.5, 0.5, 1.6))
		end
	end
end

function use.Totem(o, a, level, evolved)
	local range = a.radius[level] * o.stats.area
	if not o.totem or (o.totemX - o.x) ^ 2 + (o.totemZ - o.z) ^ 2 > 26 * 26 then
		local m = o.totem or Models.build("ArmTotem", 1.2)
		m.Parent = folder
		o.totem = m
		o.totemX, o.totemZ = o.x + 3, o.z + 3
		m:PivotTo(CFrame.new(world(o.totemX, 0, o.totemZ)))
		Vfx.ring(world(o.totemX, 0.4, o.totemZ), 8, a.color, 0.4)
	end
	if ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		for _ = 1, a.count[level] do
			local e = MonsterView.random(o.totemX, o.totemZ, range)
			if e then
				Vfx.lightning(world(o.totemX, 6.5, o.totemZ), chest(e), a.color)
				hit(o, a.source, e)
				if evolved then
					area(o, a.source, e.x, e.y, e.z, 7)
				end
			end
		end
	end
end

function use.FrostOrb(o, a, level, evolved)
	if not ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		return
	end
	for i = 1, a.count[level] do
		local dir = turn(o.aim, (i - 1) * 180)
		local born = clock
		local life = a.duration[level] * o.stats.duration
		local x0, z0 = o.x, o.z
		local radius = a.radius[level] * o.stats.area
		add(o, "ArmFrostOrb", nil, function(t)
			local far = (clock - born) * 19
			local x, z = x0 + dir.X * far, z0 + dir.Z * far
			place(t, CFrame.new(world(x, 0.6, z)) * CFrame.Angles(0, math.atan2(-dir.X, -dir.Z), 0))
			area(o, a.source, x, 0, z, radius, 0.35)
			if clock - born >= life then
				if evolved then
					Vfx.iceBurst(world(x, 1, z), radius * 2)
					area(o, a.source, x, 0, z, radius * 2)
				end
				return true
			end
			return false
		end)
	end
end

function use.BlackHole(o, a, level, evolved)
	if not ready(o, a.id, a.cooldown[level] / o.stats.fireRate) then
		return
	end
	for _ = 1, a.count[level] do
		local e = crowd(o, 36)
		if e then
			local x, z = e.x, e.z
			local radius = a.radius[level] * o.stats.area
			local ends = clock + a.duration[level] * o.stats.duration
			if o.mine then
				Remotes.event("RunAction"):FireServer("Hole", { x = x, z = z })
			end
			add(o, "ArmBlackHole", nil, function(t)
				place(t, CFrame.new(world(x, 1.5, z)) * CFrame.Angles(0, clock * -9, 0))
				area(o, a.source, x, 0, z, radius * 0.55, 0.25)
				if clock >= ends then
					if evolved then
						blast(o, a.source, x, 1, z, radius * 1.2, a.color)
					end
					return true
				end
				return false
			end)
		end
	end
end

local function stepThings(dt: number)
	for i = #things, 1, -1 do
		local t = things[i]
		if t.step(t, dt) then
			if t.part and t.model then
				giveModel(t.model, t.part)
			end
			local at = table.find(things, t) :: number -- the step may have added new things
			things[at] = things[#things]
			things[#things] = nil
		end
	end
end

-- PUBLIC -------------------------------------------------------------------------------------------------------------

function Arsenal.start(at: Vector3, combo: () -> number)
	Arsenal.clear()
	origin = at
	comboOf = combo
	local f = Instance.new("Folder")
	f.Name = "Arsenal"
	f.Parent = workspace
	folder = f
end

function Arsenal.clear()
	table.clear(shots)
	table.clear(shotPool)
	table.clear(things)
	table.clear(modelPool)
	table.clear(report)
	table.clear(Arsenal.owners)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

function Arsenal.addOwner(player: Player, loadout: Stats.Loadout, cards: Stats.Cards): Owner
	local o: Owner = {
		player = player,
		mine = player == Players.LocalPlayer,
		loadout = loadout,
		cards = cards,
		stats = Stats.compute(loadout, cards),
		x = 0,
		y = 0,
		z = 0,
		aim = Vector3.new(0, 0, -1),
		target = nil,
		gunAt = 0,
		timers = {},
		saws = {},
		drones = {},
		totem = nil,
		totemX = 0,
		totemZ = 0,
		boost = 0,
		rampage = false,
	}
	table.insert(Arsenal.owners, o)
	return o
end

function Arsenal.setCards(userId: number, cards: Stats.Cards)
	for _, o in Arsenal.owners do
		if o.player.UserId == userId then
			o.cards = cards
			o.stats = Stats.compute(o.loadout, cards)
		end
	end
end

-- a slam or another one-off blast of the local player
function Arsenal.moveHit(o: Owner, source: number, at: Vector3, radius: number)
	local p = at - origin
	area(o, source, p.X, p.Y, p.Z, radius, 0.25)
end

function Arsenal.step(now: number, dt: number)
	clock = now
	for _, o in Arsenal.owners do
		local character = o.player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if not root or o.player:GetAttribute("Down") or not o.player:GetAttribute("RunId") then
			o.target = nil
			continue
		end
		local p = root.Position - origin
		o.x, o.y, o.z = p.X, math.max(p.Y - 3, 0), p.Z
		local gun = Weapons.gunById[o.loadout.gun]
		local target = MonsterView.nearest(o.x, o.y, o.z, gun.range)
		o.target = target
		if target then
			local flat = Vector3.new(target.x - o.x, 0, target.z - o.z)
			if flat.Magnitude > 0.5 then
				o.aim = flat.Unit
			end
			if clock >= o.gunAt then
				local fast = if clock < o.boost then 2 else 1
				o.gunAt = clock + 1 / (gun.rate * o.stats.fireRate * fast)
				fireGun(o, gun, target)
			end
		elseif o.mine then
			local v = root.AssemblyLinearVelocity
			local flat = Vector3.new(v.X, 0, v.Z)
			if flat.Magnitude > 4 then
				o.aim = flat.Unit
			end
		end
		for _, a in Weapons.abilities do
			local level = o.cards[a.id]
			if level and level > 0 then
				use[a.id](o, a, level, o.cards[a.id .. "!"] ~= nil, dt)
			end
		end
		if o.rampage and clock < o.boost then
			area(o, Weapons.moves.Rampage.source, o.x, o.y, o.z, Weapons.moves.Rampage.radius, 0.3)
		end
	end
	stepShots(dt)
	stepThings(dt)
	if #report > 0 and os.clock() > reportAt then
		reportAt = os.clock() + 0.1
		Remotes.event("Hits"):FireServer(Protocol.packHits(report))
		table.clear(report)
	end
end

return Arsenal
