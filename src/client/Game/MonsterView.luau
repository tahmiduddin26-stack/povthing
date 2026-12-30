--!strict
--!native
-- Every monster on this client: smooth positions between server snapshots, animation, health guesses and pops.
-- Meshes are pooled per model, nothing is created while fighting unless a pool runs dry.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Bosses = require(Shared.Bosses)
local Effects = require(Shared.GameConfig).Effects
local Models = require(Shared.Models)
local Monsters = require(Shared.Monsters)
local Protocol = require(Shared.Protocol)
local Rigs = require(Shared.Rigs)
local Sectors = require(Shared.Sectors)
local Worlds = require(Shared.Worlds)
local Bus = require(script.Parent.Parent.Bus)
local Heat = require(script.Parent.Parent.Heat)
local Motion = require(script.Parent.Parent.Motion)
local ArenaView = require(script.Parent.ArenaView)
local Sight = require(script.Parent.Sight)
local Slices = require(script.Parent.Slices)
local Track = require(script.Parent.Track)

export type Body = { parts: { BasePart }, sizes: { Vector3 }, shadow: BasePart, gold: Model? } -- gold: holds the parts while they shine
export type Entry = {
	id: number,
	monster: Monsters.Monster,
	body: Body?,
	x: number, -- shown position, relative to the arena
	y: number,
	z: number,
	track: Track.Track, -- where the server had it lately
	pace: number, -- studs per second, for the legs
	yaw: number,
	hp: number,
	maxHp: number,
	scale: number,
	radius: number,
	height: number,
	state: number,
	attack: number, -- 0..1
	phase: number,
	hurt: number,
	hitAt: number, -- last own hit
	dance: number, -- a party ball makes it hop on the spot until this run clock
	arrives: boolean, -- a boss: falls out of the sky
	deadAt: number?, -- popped here, waiting for the server to agree
	born: number,
	cool: { [number]: number }, -- source -> earliest next hit
	color: Color3,
	climb: number, -- 0..1, how much it hangs on a wall
	crawls: boolean,
	wall: number, -- the way to the wall it climbs
	spin: number, -- tumbling
	ground: number, -- height of what is under it
	look: number, -- frames until it looks for the wall and the ground again
}

local MonsterView = {}
MonsterView.list = {} :: { Entry }
MonsterView.byId = {} :: { [number]: Entry }
MonsterView.calm = 1 -- how fast they move their limbs, see client/Rescue

-- monsters are shown a moment late, so the next snapshot is already here when it is needed. Bad connections get more
local DELAY_LEAST, DELAY_MOST = 0.15, 0.36
local delay = 0.17
local lateness = 0 -- how late the latest packets came, slowly forgotten
local AWAY = CFrame.new(0, -5000, 0)
-- outside of the picture a monster still walks and aims every frame, but its body is only moved every few frames
local UNSEEN_EVERY = 4
local SPARE = 10 -- studs around the picture that count as seen
local SHADOW_FROM = 3.4 -- radius in studs: bosses and elites throw a real shadow, the horde only has the round spot below it
local GIANTS = 8 -- bodies of each kind that wait in a sector where everybody is big
local round = 0 -- counts frames up to UNSEEN_EVERY
local STATE = Protocol.STATE

local folder: Folder? = nil
local pools: { [string]: { Body } } = {}
-- hold: seconds it still swells before it bursts
-- push: how far the blow throws its pieces
type Dying = { body: Body, entry: Entry, root: CFrame, t: number, hold: number, held: number, push: Vector3 }
local dying: { Dying } = {}
local steppedAt = 0
local origin = CFrame.identity
local originPos = Vector3.zero
local hero = Vector3.zero -- where the player was in the last step
local GOLD = Color3.fromHex("FFD23F")
local moveParts: { BasePart } = {}
local moveFrames: { CFrame } = {}
local colors: { [string]: Color3 } = {}
for _, family in Worlds.families do
	colors[family.id] = family.color
end

local function newBody(model: string, scale: number): Body
	local parts, sizes = {}, {}
	local casts = Rigs.models[model].radius * scale > SHADOW_FROM
	for _, piece in Motion.pieces(model) do
		local part = Models.piece(model, piece)
		if scale ~= 1 then
			part.Size *= scale
		end
		part.CastShadow = casts
		part.CFrame = AWAY
		part.Parent = folder
		table.insert(parts, part)
		table.insert(sizes, part.Size)
	end
	local shadow = Instance.new("Part")
	shadow.Shape = Enum.PartType.Cylinder
	shadow.Material = Enum.Material.SmoothPlastic
	shadow.Color = Color3.new(0, 0, 0)
	shadow.Transparency = 0.76
	shadow.Anchored = true
	shadow.CanCollide = false
	shadow.CanTouch = false
	shadow.CanQuery = false
	shadow.CastShadow = false
	local d = Rigs.models[model].radius * 1.3 * scale
	shadow.Size = Vector3.new(0.06, d, d)
	shadow.CFrame = AWAY
	shadow.Parent = folder
	return { parts = parts, sizes = sizes, shadow = shadow }
end

local function poolKey(model: string, scale: number): string
	return if scale == 1 then model else `{model}@{math.round(scale * 50)}`
end

local function take(model: string, scale: number): Body
	local pool = pools[poolKey(model, scale)]
	if pool and #pool > 0 then
		return table.remove(pool) :: Body
	end
	return newBody(model, scale)
end

-- a big one swells before it bursts, so its pieces change size for a moment
local function swellBody(body: Body, swell: number)
	for i, part in body.parts do
		part.Size = body.sizes[i] * swell
	end
end

local function giveBack(model: string, scale: number, body: Body)
	local key = poolKey(model, scale)
	pools[key] = pools[key] or {}
	table.insert(pools[key], body)
	for _, p in body.parts do
		p.CFrame = AWAY
	end
	local gold = body.gold
	if gold then
		body.gold = nil
		for _, p in body.parts do
			p.Parent = folder
		end
		gold:Destroy()
	end
	body.shadow.CFrame = AWAY
end

-- makes bodies while the loading curtain is still closed, a few per frame. False when clear() was called meanwhile
local function fill(model: string, scale: number, count: number): boolean
	local mine = folder
	local key = poolKey(model, scale)
	local pool = pools[key] or {}
	pools[key] = pool
	while #pool < count do
		if Slices.rest() and folder ~= mine then
			return false
		end
		table.insert(pool, newBody(model, scale))
	end
	return true
end

function MonsterView.start(at: Vector3, level: Worlds.Level, twistId: string?)
	MonsterView.clear()
	local f = Instance.new("Folder")
	f.Name = "Monsters"
	f.Parent = workspace
	folder = f
	origin = CFrame.new(at)
	originPos = at
	local twist: Sectors.Twist? = if twistId then Sectors.byId[twistId] else nil -- none in the last sector
	local size = if twist then twist.size else 1
	for i, model in level.regulars do
		if not fill(model, 1, if i <= 4 then 20 else 12) or (size ~= 1 and not fill(model, size, GIANTS)) then
			return
		end
	end
	for _, model in level.elites do
		if not fill(model, 1, 1) then
			return
		end
	end
	fill(level.final, Bosses.Size * (if level.finalIsBoss then 1 else Bosses.Guardian), 1)
end

function MonsterView.clear()
	table.clear(MonsterView.list)
	table.clear(MonsterView.byId)
	table.clear(dying)
	table.clear(pools)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

function MonsterView.spawn(s: Protocol.Spawned, clock: number)
	local m = Monsters.list[s.kind]
	if m.tier ~= "regular" and s.scale < Monsters.COPY then
		m = Monsters.copyOf(m) -- a boss that split itself
	end
	local rig = Rigs.models[m.model]
	local e: Entry = {
		id = s.id,
		monster = m,
		body = take(m.model, s.scale),
		x = s.x,
		y = 0,
		z = s.z,
		track = Track.new(clock - 0.1, s.x, 0, s.z),
		pace = 0,
		yaw = math.random() * 6,
		hp = s.hp,
		maxHp = s.hp,
		scale = s.scale,
		radius = math.min(rig.radius * 0.8, 9) * s.scale,
		height = rig.height * s.scale,
		state = STATE.Walk,
		attack = 0,
		phase = (s.id * 0.37) % 5,
		hurt = 0,
		hitAt = 0,
		arrives = m.tier == "boss" or (m.tier == "elite" and s.scale > 1.2),
		deadAt = nil,
		born = 0,
		cool = {},
		color = colors[m.set],
		climb = 0,
		crawls = Motion.crawls(m.model),
		dance = 0,
		wall = 0,
		spin = 0,
		ground = 0,
		look = 0,
	}
	local old = MonsterView.byId[s.id]
	if old then
		MonsterView.drop(old)
	end
	table.insert(MonsterView.list, e)
	MonsterView.byId[s.id] = e
	if e.arrives then
		Bus.fire("Arrive", {
			time = Effects.BossLand,
			radius = e.radius,
			color = e.color,
			where = function(): Vector3 -- it walks a little while it falls
				return originPos + Vector3.new(e.x, 0, e.z)
			end,
		})
	end
end

function MonsterView.drop(e: Entry)
	local i = table.find(MonsterView.list, e)
	if i then
		MonsterView.list[i] = MonsterView.list[#MonsterView.list]
		MonsterView.list[#MonsterView.list] = nil
	end
	if MonsterView.byId[e.id] == e then
		MonsterView.byId[e.id] = nil
	end
	if e.body then
		giveBack(e.monster.model, e.scale, e.body)
		e.body = nil
	end
end

local function rootOf(e: Entry): CFrame
	return origin * CFrame.new(e.x, e.y, e.z) * CFrame.Angles(0, e.yaw, 0)
end

-- Turns a monster into gold. Answers whether it is there and shines.
function MonsterView.gild(id: number): boolean
	local e = MonsterView.byId[id]
	local body = e and e.body
	if not body then
		return false
	elseif not body.gold then
		local gold = Instance.new("Model")
		gold.Name = "Gold"
		for _, p in body.parts do
			p.Parent = gold
		end
		local shine = Instance.new("Highlight")
		shine.FillColor, shine.FillTransparency = GOLD, 0.4
		shine.OutlineColor, shine.OutlineTransparency = Color3.fromHex("FFF6C8"), 0
		shine.DepthMode = Enum.HighlightDepthMode.Occluded
		shine.Parent = gold
		gold.Parent = folder
		body.gold = gold
	end
	return true
end

-- away from the hero, one long
local function awayFromHero(e: Entry): Vector3
	local away = Vector3.new(originPos.X + e.x - hero.X, 0, originPos.Z + e.z - hero.Z)
	return if away.Magnitude > 0.5 then away.Unit else Vector3.zero
end

-- bursts the monster on screen
local function pop(e: Entry, mine: boolean, combo: number)
	-- the final monster gets the big ending, elites a short breath
	local hold = if e.arrives then Effects.BossFall elseif e.monster.tier == "elite" and e.scale >= 1 then Effects.EliteFall else 0
	local push = if mine and hold == 0 then awayFromHero(e) else Vector3.zero
	local gold = e.body ~= nil and e.body.gold ~= nil
	if e.body then
		local far = (3 + Heat.power() * 0.7) * math.min(1, 2.5 / math.max(e.radius, 0.5)) -- small ones fly further
		table.insert(dying, { body = e.body, entry = e, root = rootOf(e), t = 0, hold = hold, held = 0, push = push * far })
		e.body.shadow.CFrame = AWAY
		e.body = nil
	end
	Bus.fire("Kill", {
		monster = e.monster,
		position = originPos + Vector3.new(e.x, e.y + e.height / 2, e.z),
		combo = combo,
		mine = mine,
		color = if gold then GOLD else e.color,
		push = push,
		hold = hold,
		radius = e.radius,
	})
end

-- own weapons touched it. Shows the damage at once, the server confirms later.
function MonsterView.hit(e: Entry, amount: number, combo: () -> number)
	e.hp -= amount
	e.hurt = 1
	e.hitAt = os.clock()
	if e.arrives then
		e.hp = math.max(e.hp, 1) -- the big ending waits for the server's word
	elseif e.hp <= 0 and not e.deadAt then
		e.deadAt = os.clock()
		pop(e, true, combo())
	end
end

-- the server says it is gone. Returns the place it died, for the gem.
function MonsterView.killed(id: number, mine: boolean, combo: () -> number): (Vector3?, Entry?)
	local e = MonsterView.byId[id]
	if not e then
		return nil, nil
	end
	if not e.deadAt then
		pop(e, mine, if mine then combo() else 0)
	end
	local at = Vector3.new(e.x, e.y, e.z)
	MonsterView.drop(e)
	return at, e
end

function MonsterView.snapshot(data: buffer, clock: number)
	local time = buffer.readu32(data, 0) / 1000
	if math.abs(clock - time) < 0.5 then
		lateness = math.max(lateness, clock - time)
	end
	Protocol.readSnapshot(data, function(id, x, y, z, hp, state)
		local e = MonsterView.byId[id]
		if not e or (time <= e.track.t[e.track.n] and not e.track.fresh) then
			return
		end
		if Track.push(e.track, time, x, y, z) then
			e.x, e.y, e.z = x, y, z -- put somewhere else
		end
		if state ~= e.state then
			e.attack = 0
		end
		e.state = state
		local real = hp * e.maxHp
		if real < e.hp or os.clock() - e.hitAt > 0.6 then
			e.hp = real
		end
	end)
	return time
end

local function angleTo(from: number, to: number, k: number): number
	local d = (to - from + math.pi) % (math.pi * 2) - math.pi
	return from + d * k
end

-- the closest wall it could be climbing, and the top it flies or falls over
local function lookAround(e: Entry, clock: number)
	local layout = ArenaView.layout
	if not layout then
		return
	end
	local climbing = e.state == STATE.Climb
	local bestD, ground = 1e9, 0
	for i = 1, 2 do
		for _, p in if i == 1 then layout.platforms else layout.perches do
			local dx, dz = p.x - e.x, p.z - e.z
			if dx * dx + dz * dz < 2500 then -- movers and orbits stay this close to their middle
				local x, y, z = Arena.place(p, clock)
				local top = p.top + y
				local lx, lz = e.x - x, e.z - z
				if climbing then
					if top > e.y + 0.8 then
						local ox, oz = math.clamp(lx, -p.half, p.half) - lx, math.clamp(lz, -p.halfZ, p.halfZ) - lz
						local d = ox * ox + oz * oz
						if d < bestD then
							bestD = d
							e.wall = if d > 0.05 then math.atan2(-ox, -oz) else math.atan2(lx, lz)
						end
					end
				elseif top > ground and top < e.y + 0.6 and math.abs(lx) < p.half and math.abs(lz) < p.halfZ then
					ground = top
				end
			end
		end
	end
	e.ground = ground
end

local TAU = math.pi * 2
local LYING = 1.5 -- radians, on its back

-- head over heels in the air, on its back when it lands, up again when it recovers
local function tumble(e: Entry, fell: number, dt: number)
	if e.state == STATE.Tumble then
		if fell > 3 then
			e.spin = (e.spin + dt * (9 + e.id % 5)) % TAU
		else
			e.spin = angleTo(e.spin, LYING, math.min(dt * 14, 1))
		end
	elseif e.spin ~= 0 then
		e.spin = angleTo(e.spin, 0, math.min(dt * 10, 1))
		if math.abs(math.sin(e.spin / 2)) < 0.01 then
			e.spin = 0
		end
	end
end

function MonsterView.step(clock: number, dt: number, player: Vector3)
	hero = player
	table.clear(moveParts)
	table.clear(moveFrames)
	local wanted = math.clamp(0.12 + lateness, DELAY_LEAST, DELAY_MOST)
	delay += math.clamp(wanted - delay, -0.03 * dt, 0.12 * dt)
	lateness = math.max(lateness - 0.01 * dt, 0)
	local show = clock - delay
	local follow = 1 - math.exp(-28 * dt)
	local n = 0
	local now = os.clock()
	local real = math.min(now - steppedAt, 0.1) -- bursts go on while the cards are open
	steppedAt = now
	round = (round + 1) % UNSEEN_EVERY
	Sight.look()
	for _, e in MonsterView.list do
		if e.deadAt then
			if now - e.deadAt > 1.5 then
				-- the server never agreed: it is still alive
				e.deadAt = nil
				e.body = take(e.monster.model, e.scale)
				e.hp = e.maxHp * 0.1
			end
			continue
		end
		local body = e.body
		if not body then
			continue
		end
		local ox, oy, oz = e.x, e.y, e.z
		local nx, ny, nz = Track.at(e.track, show)
		e.x += (nx - ox) * follow
		e.y = math.max(oy + (ny - oy) * follow, 0)
		e.z += (nz - oz) * follow
		local vx, vz = e.x - ox, e.z - oz
		e.pace += (math.sqrt(vx * vx + vz * vz) / math.max(dt, 0.001) - e.pace) * math.min(dt * 12, 1)
		local moved = e.pace
		local frozen = e.state == STATE.Frozen
		local climbing = e.state == STATE.Climb
		if climbing or e.y > 1 then
			e.look -= 1
			if e.look <= 0 then
				lookAround(e, show)
				e.look = 8 + e.id % 5
			end
		else
			e.look, e.ground = 0, 0
		end
		e.climb += ((if climbing then 1 else 0) - e.climb) * math.min(dt * 8, 1)
		if e.climb < 0.01 then
			e.climb = 0
		end
		tumble(e, math.abs(e.y - oy) / math.max(dt, 0.001), dt)
		if climbing and not frozen then
			e.yaw = angleTo(e.yaw, e.wall + math.sin(e.id) * 0.35, math.min(dt * 9, 1))
			e.phase += dt * MonsterView.calm * (1.1 + e.id % 4 * 0.15)
		elseif e.state == STATE.Tumble then
			e.phase += dt * 1.6 -- limbs flail
		elseif e.state == STATE.Sleep then
			e.phase += dt * 0.45 -- breathes slowly, and does not look at you
		elseif not frozen then
			local tx, tz = player.X - originPos.X - e.x, player.Z - originPos.Z - e.z
			if moved > 3 and e.state ~= STATE.Attack then
				tx, tz = vx, vz
			end
			e.yaw = angleTo(e.yaw, math.atan2(-tx, -tz), math.min(dt * 9, 1))
			e.phase += dt * MonsterView.calm
		end
		if e.state == STATE.Attack then
			e.attack = math.min(e.attack + dt / 0.8, 0.95)
		elseif e.state == STATE.Charge or e.state == STATE.Leap then
			e.attack = 0.6
		else
			e.attack = if e.attack > 0 and e.attack < 1 then e.attack + dt * 2.5 else 0
			if e.attack >= 1 then
				e.attack = 0
			end
		end
		e.hurt = math.max(e.hurt - dt * 6, 0)
		e.born = math.min(e.born + dt * (if e.arrives then 1 / Effects.BossLand else 3), 1)

		local rise = if e.arrives then (1 - e.born * e.born) * Effects.BossDrop else (e.born - 1) * e.height
		if frozen and clock < e.dance then
			e.phase += dt * 1.5
			e.yaw += math.sin(clock * 6 + e.id) * dt * 7
			rise += math.abs(math.sin(clock * 7 + e.id % 2 * 0.4)) * 1.1
		end
		if
			(e.id + round) % UNSEEN_EVERY ~= 0
			and not e.arrives
			and not Sight.sees(originPos.X + e.x, originPos.Y + e.y, originPos.Z + e.z, SPARE + e.y + e.height + e.radius) -- e.y: its shadow lies below
		then
			continue
		end
		local root = origin * CFrame.new(e.x, e.y + rise, e.z) * CFrame.Angles(0, e.yaw, 0)
		if e.state == STATE.Sleep then
			root *= CFrame.Angles(-0.16, 0, math.sin(now * 1.3 + e.id) * 0.05 + (if e.id % 2 == 0 then 0.2 else -0.2)) -- slumped to one side
		end
		if e.climb > 0 or e.spin ~= 0 then
			-- turns about its belly: crawlers lift their nose up the wall, the others lean against it. Nobody hangs straight
			local belly = e.height * 0.45
			local up = if e.crawls then (if e.y > 1 then 0.95 else 0.55) else -0.22
			root *= CFrame.new(0, belly, 0) * CFrame.Angles(e.spin + (up + math.sin(e.id * 1.7) * 0.18) * e.climb, 0, math.cos(e.id * 2.3) * 0.25 * e.climb) * CFrame.new(
				0,
				-belly,
				0
			)
		end
		Motion.pose(e.monster.model, root, e.scale, e.phase, math.min(moved / 14, 1.5), e.attack, e.hurt, moveFrames, n + 1, e.climb)
		for _, part in body.parts do
			n += 1
			moveParts[n] = part
		end
		n += 1
		moveParts[n] = body.shadow
		local ground = if climbing then e.y elseif e.y > 1 then e.ground else 0
		moveFrames[n] = origin * CFrame.new(e.x, ground + 0.32, e.z) * CFrame.Angles(0, 0, math.pi / 2)
	end
	for i = #dying, 1, -1 do
		local d = dying[i]
		if d.held < d.hold then
			-- shivers and swells, then stands still for the last quarter
			d.held += real
			local k = math.min(d.held / d.hold, 1)
			local build = math.min(k / 0.78, 1)
			local shake = if k < 0.78 then math.sin(now * 55) * 0.05 * build else 0
			local swell = 1 + 0.32 * build * build + (if k < 0.78 then math.sin(now * 30) * 0.02 else 0)
			local model, scale = d.entry.monster.model, d.entry.scale
			swellBody(d.body, if d.held < d.hold then swell else 1)
			Motion.pose(model, d.root * CFrame.Angles(0, 0, shake), scale * swell, d.entry.phase, 0, 0, build, moveFrames, n + 1, 0)
			for _, part in d.body.parts do
				n += 1
				moveParts[n] = part
			end
			continue
		end
		d.t += real / (if d.entry.monster.tier == "boss" then 1.4 elseif d.entry.monster.tier == "elite" then 0.8 else 0.45)
		if d.t >= 1 then
			giveBack(d.entry.monster.model, d.entry.scale, d.body)
			dying[i] = dying[#dying]
			dying[#dying] = nil
		else
			local slid = 1 - (1 - d.t) ^ 3
			Motion.deathPose(d.entry.monster.model, d.root + d.push * slid, d.entry.scale, d.t, moveFrames, n + 1)
			for _, part in d.body.parts do
				n += 1
				moveParts[n] = part
			end
		end
	end
	if n > 0 then
		workspace:BulkMoveTo(moveParts, moveFrames, Enum.BulkMoveMode.FireCFrameChanged)
	end
end

-- closest living monster to a point (arena space), nil when none is in range
function MonsterView.nearest(x: number, y: number, z: number, range: number, skip: { [Entry]: boolean }?): Entry?
	local best, bestD = nil, range * range
	for _, e in MonsterView.list do
		if not e.deadAt and e.born > 0.5 and e.state ~= STATE.Sleep and not (skip and skip[e]) then -- sleepers are left alone
			local dx, dy, dz = e.x - x, (e.y - y) * 0.6, e.z - z
			local d = dx * dx + dy * dy + dz * dz - e.radius * e.radius
			if d < bestD then
				best, bestD = e, d
			end
		end
	end
	return best
end

-- the boss (or the big last monster of a planet) when a gun reaches it
function MonsterView.boss(x: number, z: number, range: number): Entry?
	for _, e in MonsterView.list do
		if e.arrives and not e.deadAt and e.born > 0.5 then
			local reach = range + e.radius
			if (e.x - x) ^ 2 + (e.z - z) ^ 2 < reach * reach then
				return e
			end
		end
	end
	return nil
end

function MonsterView.random(x: number, z: number, range: number): Entry?
	local pick, seen = nil, 0
	for _, e in MonsterView.list do
		if not e.deadAt and e.state ~= STATE.Sleep and (e.x - x) ^ 2 + (e.z - z) ^ 2 < range * range then
			seen += 1
			if math.random(1, seen) == 1 then
				pick = e
			end
		end
	end
	return pick
end

return MonsterView
