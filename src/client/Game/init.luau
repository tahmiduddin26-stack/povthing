--!strict
-- The run on this client: listens to the server, keeps State.run up to date and steps every part of the game in order.

local ContentProvider = game:GetService("ContentProvider")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunSvc = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local HubLayout = require(Shared.HubLayout)
local Models = require(Shared.Models)
local Monsters = require(Shared.Monsters)
local Protocol = require(Shared.Protocol)
local Remotes = require(Shared.Remotes)
local Sectors = require(Shared.Sectors)
local Weapons = require(Shared.Weapons)
local Worlds = require(Shared.Worlds)
local Sea = require(game:GetService("ReplicatedFirst"):WaitForChild("First"):WaitForChild("Sea")) :: any

local Bus = require(script.Parent.Bus)
local Autopilot = require(script.Autopilot)
local Cheer = require(script.Parent.Cheer)
local Flight = require(script.Parent.Flight)
local Intro = require(script.Parent.Intro)
local Rescue = require(script.Parent.Rescue)
local ScreenChoice = require(script.Parent.ScreenChoice)
local SectorTrip = require(script.Parent.SectorTrip)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local Vfx = require(script.Parent.Vfx)
local Anchors = require(script.Anchors)
local ArenaView = require(script.ArenaView)
local Arsenal = require(script.Arsenal)
local BossChest = require(script.BossChest)
local BossTease = require(script.BossTease)
local CameraRig = require(script.CameraRig)
local Gates = require(script.Gates)
local Lairs = require(script.Lairs)
local MonsterView = require(script.MonsterView)
local Movement = require(script.Movement)
local Pickups = require(script.Pickups)
local Powerups = require(script.Powerups)
local Chests = require(script.Chests)
local Skills = require(script.Skills)
local Threats = require(script.Threats)

local Game = {}
local player = Players.LocalPlayer

local clock = 0 -- the run clock, follows the server
local heardAt = 0 -- os.clock() of the last server clock
local serverClock = 0
local ahead: number? = nil -- server clock minus os.clock(), averaged: one late packet must not move the world
local comboAt = 0
local lastMilestone = 0
local me: Arsenal.Owner? = nil
local myIndex = 1
local building = false
local waiting: { () -> () } = {} -- messages that arrive while the arena is still being built
local missed: { [number]: boolean } = {} -- monsters that died before we landed
local token = 0 -- goes up with every start and every end, so an old start notices that it is over
local place = { origin = Vector3.zero, spot = Vector3.zero } -- of this run
local MILESTONES = { 10, 25, 50, 100, 150, 200, 300, 400, 500, 750, 1000 }

local function hear(time: number)
	heardAt = os.clock()
	local gap = time - heardAt
	local known = ahead
	if not known or math.abs(gap - known) > 0.3 then
		ahead = gap -- the start, or after a pause
	else
		ahead = known + (gap - known) * 0.06
	end
	serverClock = time
end

local function combo(): number
	local run = State.run
	if not run then
		return 0
	end
	run.combo += 1
	comboAt = os.clock()
	for _, m in MILESTONES do
		if run.combo == m and m > lastMilestone then
			lastMilestone = m
			Bus.fire("ComboMilestone", m)
		end
	end
	return run.combo
end

-- LIGHT ------------------------------------------------------------------------------------------------------------

local HOURS = { 13.2, 14.8, 11.4, 15.6, 13.2 } -- other parts of a planet have another time of day

local function light(world: Worlds.World?, sector: number?)
	local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere")
	atmosphere.Parent = Lighting
	Lighting.Ambient = if world then world.sky.ambient else Color3.fromHex("A8A29C")
	Lighting.OutdoorAmbient = if world then world.sky.outdoor else Color3.fromHex("CCC6BE")
	Lighting.GeographicLatitude = 58 -- the sun stands behind the camera, so floors never glare
	Lighting.EnvironmentSpecularScale = 0.2
	Lighting.ClockTime = HOURS[sector or 1] or 13.2 -- dark worlds keep a readable light, their colour does the mood
	Lighting.Brightness = 1.9
	atmosphere.Density = 0.08 -- more washes the colours out from this far up
	atmosphere.Color = if world then world.color:Lerp(Color3.new(1, 1, 1), 0.45) else Color3.fromHex("9FC4FF")
	atmosphere.Decay = if world then world.sky.ground:Lerp(world.color, 0.5) else Color3.fromHex("9FC4FF")
	atmosphere.Haze = 0.6
	for _, effect in Lighting:GetChildren() do
		if effect:IsA("DepthOfFieldEffect") or effect:IsA("SunRaysEffect") then
			effect.Enabled = false
		elseif effect:IsA("BloomEffect") then
			effect.Intensity = 0.35
			effect.Size = 18
			effect.Threshold = 1.1
		end
	end
end

-- START AND END ------------------------------------------------------------------------------------------------------

-- takes everything of a run away, whatever state it is in
local closeUp = 0 -- seconds the camera stays with the cheering hero

-- somebody joining the running game: their hero stays unseen until they drop in
local coming: { [number]: any } = {}

local function veil(userId: number, on: boolean)
	local who = Players:GetPlayerByUserId(userId)
	local character = who and who.Character
	if character then
		for _, part in character:GetDescendants() do
			if part:IsA("BasePart") then
				part.LocalTransparencyModifier = if on then 1 else 0
			end
		end
	end
end

local function clear()
	for userId in coming do
		veil(userId, false)
	end
	table.clear(coming)
	Cheer.stop()
	BossChest.stop()
	BossTease.stop()
	Rescue.stop()
	closeUp = 0
	Movement.stop()
	Arsenal.clear()
	Pickups.clear()
	Powerups.clear()
	Threats.clear()
	Skills.clear()
	MonsterView.clear()
	Lairs.clear()
	Chests.clear()
	Gates.clear()
	ArenaView.clear()
	me = nil
	State.run = nil
	light(nil)
	CameraRig.setZoom(1)
	CameraRig.jump()
end

local function newRun(data: any, level: Worlds.Level, owner: Arsenal.Owner, skills: any): State.Run
	return {
		level = level,
		time = data.clock,
		length = data.length,
		lead = data.lead,
		school = data.school,
		kills = 0,
		combo = 0,
		coins = 0,
		xp = 0,
		xpNeed = GameConfig.xpFor(data.playerLevel),
		playerLevel = data.playerLevel,
		hp = owner.stats.maxHp,
		maxHp = owner.stats.maxHp,
		ult = 0,
		dash = 1,
		airborne = false,
		surge = nil,
		surgeEnds = 0,
		sector = data.sector,
		gate = nil,
		boss = nil,
		cards = owner.cards,
		down = false,
		paused = false,
		revives = GameConfig.Run.FreeRevives,
		skills = Skills.forRun(skills),
	}
end

-- waits for the first textures, but never long
local function preload()
	local meshes: { Instance } = {}
	local seen: { [string]: boolean } = {} -- one of each is enough
	for _, folder in { workspace:FindFirstChild("Arena"), workspace:FindFirstChild("Monsters") } do
		for _, child in folder:GetDescendants() do
			if (child:IsA("MeshPart") or child:IsA("SpecialMesh")) and child.MeshId ~= "" and not seen[child.MeshId] then
				seen[child.MeshId] = true
				table.insert(meshes, child)
			end
		end
	end
	local loaded = false
	task.spawn(function()
		ContentProvider:PreloadAsync(meshes)
		loaded = true
	end)
	local began = os.clock()
	while not loaded and os.clock() - began < 8 do
		task.wait()
	end
end

-- puts the character somewhere, whatever the flight did with it. `still`: it must not fall yet
local function stand(at: Vector3, still: boolean)
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if root then
		root.CFrame = CFrame.new(at)
		root.AssemblyLinearVelocity = Vector3.zero
		root.Anchored = still
	end
end

-- the flight (or the curtain) hides that the old world goes and the new one comes.
-- `current()` turns false when the run is called off meanwhile. True when the run stands.
local function build(data: any, current: () -> boolean): boolean
	local level = Worlds.level(data.level)
	local world = Worlds.list[level.world]
	local spot = data.origin + Vector3.new(0, 3.5, 26)
	local crew: { Player } = {}
	for _, mate in data.team do
		local who = Players:GetPlayerByUserId(mate.userId)
		if who == player then
			myIndex = mate.index
			spot += Vector3.new((mate.index - 1) * 5, 0, 0)
		elseif who then
			table.insert(crew, who)
		end
	end

	if data.from then
		local left = false
		Flight.begin({
			from = data.from,
			level = level,
			spot = spot,
			crew = crew,
			leave = function()
				clear()
				left = true
			end,
			arrive = function()
				light(world, data.sector)
			end,
			failed = function()
				Bus.fire("Loading", level) -- the curtain instead
			end,
		})
		while current() and not left and Flight.active do
			task.wait()
		end
		if not current() then
			return false
		elseif not left then
			clear()
		end
	else
		Bus.fire("Loading", level)
		clear()
		light(world, data.sector)
	end
	place.origin, place.spot = data.origin, spot
	stand(spot, true) -- nothing to stand on yet

	Models.waitReady()
	if not current() then
		return false
	end
	ArenaView.build(level.world, data.seed, data.origin, data.sector)
	if not current() then
		return false
	end
	MonsterView.start(data.origin, level)
	if not current() then
		return false
	end
	Lairs.start(data.origin, level.color)
	Pickups.start(data.origin)
	Powerups.start(data.origin)
	Threats.start(data.origin)
	Arsenal.start(data.origin, combo)
	Skills.start()
	Autopilot.start()
	Chests.start()
	local skills = nil
	for _, mate in data.team do
		local who = Players:GetPlayerByUserId(mate.userId)
		if who then
			local owner = Arsenal.addOwner(who, mate.loadout, mate.cards)
			if owner.mine then
				me = owner
				skills = mate.skills
			end
		end
	end
	preload()
	SectorTrip.fetch(level.world) -- the first gate must not come up grey
	Flight.ready()
	while current() and Flight.active do
		task.wait()
	end
	if not current() then
		return false
	end
	light(world, data.sector)
	ScreenChoice.wait() -- a new player's first fight begins right away: the question comes before the film
	if not current() then
		return false
	end
	if data.school and not data.from then
		Intro.play({ origin = data.origin, spot = spot, level = level })
		if not current() then
			return false
		end
	end
	stand(spot, false)
	State.run = newRun(data, level, me :: Arsenal.Owner, skills)
	return true
end

-- back to the hub, from any state
local function abort()
	token += 1
	local wasBuilding = building
	building = false
	table.clear(waiting)
	Flight.stop()
	SectorTrip.stop()
	Intro.stop()
	clear()
	if wasBuilding then -- we held the character ourselves, so the server could not move it
		stand(Vector3.new(HubLayout.spawn.x, HubLayout.FLOOR + 3.5, HubLayout.spawn.z), false)
	end
	Bus.fire("RunClosed")
end

-- what came in while an arena was being built, in the order it came. A step may itself build (a gate passed
-- meanwhile): the rest then waits until that stands
local function catchUp()
	while not building and #waiting > 0 do
		(table.remove(waiting, 1) :: () -> ())()
	end
end

local function begin(data: any)
	token += 1
	local mine = token
	building = true
	table.clear(waiting)
	table.clear(missed)
	Flight.stop()
	SectorTrip.stop()
	Intro.stop()
	Movement.stop()
	State.run = nil -- the HUD goes away, the old world stays until the flight or the curtain hides it
	clock, serverClock, heardAt, lastMilestone, ahead = data.clock, data.clock, os.clock(), 0, nil
	local ok, result = pcall(build, data, function()
		return token == mine
	end)
	if token ~= mine then
		return
	elseif not ok or not result then
		warn(`[Run] could not start: {result}`)
		abort()
		Remotes.event("RunAction"):FireServer("Leave")
		return
	end
	CameraRig.jump()
	Movement.start()
	building = false
	catchUp()
	Remotes.event("RunAction"):FireServer("Loaded")
	if State.run then
		Bus.fire("RunStart", State.run)
	end
end

-- a team mate who left the run is still on the server, back in the hub
local function stillHere(who: Player): boolean
	return who.Parent ~= nil and (who == player or who:GetAttribute("RunId") == player:GetAttribute("RunId"))
end

-- the arena of the next sector, while the crew rides through the gate. True when it stands
local function rebuild(data: any, run: State.Run, current: () -> boolean): boolean
	local level, origin = run.level, place.origin
	local world = Worlds.list[level.world]
	local left = false
	local crew: { Player } = {}
	for _, o in Arsenal.owners do
		if o.player ~= player and stillHere(o.player) then
			table.insert(crew, o.player)
		end
	end
	SectorTrip.begin({
		world = level.world,
		origin = origin,
		spot = place.spot,
		crew = crew,
		sector = data.sector,
		level = level,
		need = data.need or 0,
		prize = run.prize,
		leave = function()
			left = true
		end,
		arrive = function()
			light(world, data.sector)
		end,
	})
	while current() and not left do
		task.wait()
	end
	if not current() then
		return false
	end
	local owners = table.clone(Arsenal.owners)
	Threats.clear()
	Lairs.clear()
	Pickups.clear()
	Powerups.clear()
	MonsterView.clear()
	ArenaView.build(level.world, data.seed, origin, data.sector)
	if not current() then
		return false
	end
	MonsterView.start(origin, level)
	if not current() then
		return false
	end
	Lairs.start(origin, level.color)
	Pickups.start(origin)
	Powerups.start(origin)
	Threats.start(origin)
	Arsenal.start(origin, combo)
	Skills.start()
	Autopilot.start()
	Chests.start()
	for _, o in owners do
		if stillHere(o.player) and not o.preview then
			local owner = Arsenal.addOwner(o.player, o.loadout, o.cards)
			if owner.mine then
				me = owner
			end
		end
	end
	preload()
	SectorTrip.ready()
	while current() and SectorTrip.active do
		task.wait()
	end
	return current()
end

local function travel(data: any, late: boolean?)
	local run = State.run
	if not run then
		return
	end
	token += 1
	local mine = token
	building = true
	if not late then
		table.clear(missed) -- after a late one, what already died in the new arena stays dead
	end
	Cheer.stop()
	BossChest.leave()
	BossTease.stop()
	Rescue.stop()
	closeUp = 0
	Movement.stop()
	State.run = nil -- the HUD goes away
	local ok, result = pcall(rebuild, data, run, function()
		return token == mine
	end)
	if token ~= mine then
		return
	elseif not ok or not result then
		warn(`[Run] could not travel: {result}`)
		abort()
		Remotes.event("RunAction"):FireServer("Leave")
		return
	end
	run.gate, run.camp, run.boss, run.surge = nil, nil, nil, nil
	run.sector = data.sector
	clock = serverClock
	run.time = clock
	run.paused = false
	light(Worlds.list[run.level.world], data.sector)
	stand(place.spot, false)
	State.run = run
	CameraRig.setZoom(1)
	CameraRig.jump()
	Movement.start()
	building = false
	catchUp()
	Remotes.event("RunAction"):FireServer("Loaded")
end

local upFor = 0 -- seconds the camera stays close after getting back up, to see the jump

-- SERVER MESSAGES -----------------------------------------------------------------------------------------------------

-- the sector is won: everybody throws the gun up and catches it, and my hero looks into the camera
local function cheer()
	local players = {}
	for _, o in Arsenal.owners do
		if not o.preview and stillHere(o.player) then
			table.insert(players, if o.mine then 1 else #players + 1, o.player)
		end
	end
	Cheer.start(players)
	if me then
		me.aim = Vector3.zAxis
	end
	closeUp = Cheer.length()
	CameraRig.setZoom(1)
	CameraRig.hero(closeUp, Cheer.CATCH)
	if ArenaView.anchors then
		Anchors.hide(ArenaView.anchors, true)
	end
end

local HANDLERS: { [string]: (any, State.Run) -> () } = {
	Joined = function(d)
		coming[d.userId] = d
		veil(d.userId, true)
	end,
	Left = function(d)
		coming[d.userId] = nil
		veil(d.userId, false)
		for _, o in table.clone(Arsenal.owners) do -- their saws and drones go with them
			if o.player.UserId == d.userId and not o.preview then
				Arsenal.dropOwner(o)
			end
		end
	end,
	-- a small ring where they land, and their gun
	Arrived = function(d)
		if State.run then
			State.run.fallen = nil -- help is here
		end
		local entry, who = coming[d.userId], Players:GetPlayerByUserId(d.userId)
		coming[d.userId] = nil
		veil(d.userId, false)
		if entry and who then
			for _, o in table.clone(Arsenal.owners) do
				if o.player == who and not o.preview then
					Arsenal.dropOwner(o)
				end
			end
			Arsenal.addOwner(who, entry.loadout, entry.cards)
		end
		task.delay(d.fall, function()
			if State.run then
				Vfx.ring(d.at + Vector3.new(0, 0.5, 0), GameConfig.Join.Radius, Color3.fromHex("FFB02E"), 0.4)
				UI.sound("Cheer")
			end
		end)
	end,
	Go = function(d)
		hear(d.clock)
	end,
	-- the training is over, the first sector begins
	SchoolOver = function(d, run)
		run.school, run.lead = nil, d.lead
		Bus.fire("SchoolOver")
	end,
	Sync = function(d, run)
		hear(d.clock)
		run.xp, run.xpNeed, run.levelFull = d.xp, d.need, d.full == true
		if d.level > run.playerLevel then
			run.playerLevel = d.level
		end
		run.sector = d.sector
		run.left, run.need = d.left, d.all
		if run.boss and d.boss then
			run.boss.hp = d.boss
		end
	end,
	Self = function(d, run)
		local coins = d.coins - (run.hidden or 0)
		if coins > run.coins then
			Bus.fire("CoinGain", coins - run.coins)
		end
		run.coins, run.kills, run.revives = coins, d.kills, d.revives
	end,
	Platform = function(d)
		ArenaView.touch(d.id, d.at, d.hold)
	end,
	Bolt = function(d)
		Threats.bolt(d, clock)
	end,
	Circle = function(d)
		Threats.circle(d)
		if math.abs(d.radius - GameConfig.Camp.PounceRadius) < 0.01 then -- only a pack that leaps up uses this size
			Bus.fire("Pounce", ArenaView.origin + Vector3.new(d.x, d.y or 0, d.z))
		end
	end,
	Line = function(d)
		Threats.line(d)
	end,
	Boom = function(d)
		Vfx.explosion(ArenaView.origin + Vector3.new(d.x, (d.y or 0) + 1, d.z), d.radius, Color3.fromRGB(255, 96, 72))
	end,
	-- monsters start to pile up against a platform
	Siege = function(d)
		Bus.fire("Siege", ArenaView.origin + Vector3.new(d.x, d.y, d.z))
	end,
	-- a sleeping horde, a patrol or a thief
	Lair = function(d)
		Lairs.heard(d)
	end,
	-- treasure on a rock was found
	Chest = function(d)
		Chests.heard(d)
	end,
	-- health packs and power-ups on the floor
	Power = function(d)
		Powerups.heard(d, clock)
	end,
	-- stayed on one spot for too long: monsters climb faster and leap up
	Camp = function(d, run)
		local before = run.camp or 0
		run.camp = d.heat
		if before == 0 and d.heat > 0 and not run.school and not run.gate then
			UI.toast("THEY ARE CLIMBING UP! MOVE!", "bad")
			Bus.fire("CampWarning")
		end
	end,
	Hurt = function(d)
		Bus.fire("Hurt", d.amount)
		if d.guard then -- the horde had its share: nothing hurts for a moment
			Powerups.guard(d.guard, clock)
		end
	end,
	Surge = function(d, run)
		if d.phase == "off" then
			run.surge = nil
			Bus.fire("SurgeEnd")
		else
			run.surge = d.phase
			run.surgeEnds = os.clock() + d.seconds
			Bus.fire(if d.phase == "on" then "SurgeStart" else "SurgeWarning")
		end
	end,
	Elite = function(d)
		Bus.fire("Elite", { title = Monsters.list[d.kind].title })
	end,
	Boss = function(d, run)
		local m = Monsters.list[d.kind]
		run.boss = { title = m.title, hp = 1, elite = m.tier ~= "boss", phase = 1 }
		if m.tier == "boss" then
			CameraRig.setZoom(1.16)
			CameraRig.setShow("Boss", function()
				local e = MonsterView.byId[d.id]
				return if e and not e.deadAt then ArenaView.origin + Vector3.new(e.x, 0, e.z) else nil
			end)
		end
		Bus.fire("Boss", { title = m.title })
	end,
	-- a sector is done: everything that lies about comes along, and the way out opens
	Gate = function(d, run)
		run.surge, run.camp = nil, nil
		run.sector = d.n -- the finished one is full
		run.left = nil
		run.prize = d.prize
		run.gate = { ends = os.clock() + d.seconds, through = false }
		Pickups.pullAll()
		Threats.calm()
		cheer()
		SectorTrip.fetch(run.level.world)
		Gates.open(Worlds.list[run.level.world].id, ArenaView.origin + Vector3.new(d.x, 0, d.z), d.opens)
		local gateAt = ArenaView.origin + Vector3.new(d.x, 0, d.z)
		CameraRig.setShow("Gate", function()
			return gateAt
		end)
		BossTease.start(run.level, gateAt, d.opens, d.n == Sectors.COUNT)
		run.hidden = d.chest.coins
		BossChest.start(d.chest, gateAt, d.opens - BossTease.FLEE, function()
			run.coins += run.hidden or 0
			run.hidden = nil
		end)
		Bus.fire("Gate", d)
	end,
	Through = function(d, run)
		local gate = run.gate
		if gate then
			gate.ends = os.clock() + d.seconds
			gate.through = gate.through or d.userId == player.UserId
			Bus.fire("GateThrough", Players:GetPlayerByUserId(d.userId))
		end
	end,
	Sector = function(d, run)
		run.sector = d.n
		Bus.fire("Sector", d)
	end,
	-- a wounded boss roars and fights on with more moves
	BossPhase = function(d, run)
		if run.boss then
			run.boss.phase = d.phase
			Bus.fire("BossPhase", { title = run.boss.title, phase = d.phase, position = ArenaView.origin + Vector3.new(d.x, 0, d.z) })
		end
	end,
	Wave = function(d)
		Threats.wave(d)
		Bus.fire("BossMove", { move = "wave", position = ArenaView.origin + Vector3.new(d.x, 0, d.z) })
	end,
	Beam = function(d)
		Threats.beam(d, clock)
		Bus.fire("BossMove", { move = "beam", position = ArenaView.origin + Vector3.new(d.x, 0, d.z) })
	end,
	BossMove = function(d)
		Bus.fire("BossMove", { move = d.move, position = ArenaView.origin + Vector3.new(d.x, 0, d.z) })
	end,
	BossDown = function(_, run)
		run.boss = nil
		CameraRig.setShow(nil)
		Threats.calm()
		Pickups.pullAll()
		Bus.fire("BossDown")
	end,
	Pause = function(d, run)
		run.paused = true
		run.playerLevel = d.level
		Bus.fire("LevelUp", d.level)
	end,
	Cards = function(d)
		Bus.fire("Cards", { choices = d.choices, rerolls = d.rerolls, packed = d.packed, ends = os.clock() + d.seconds })
	end,
	Picked = function(d)
		Bus.fire("CardPicked", d.i)
	end,
	Build = function(d, run)
		if coming[d.userId] then
			coming[d.userId].cards = d.cards
		end
		Arsenal.setCards(d.userId, d.cards)
		if d.userId == player.UserId then
			run.cards = d.cards
			Bus.fire("BuildChanged", d.cards)
		end
	end,
	Resume = function(d, run)
		hear(d.clock)
		run.paused = false
		Bus.fire("Cards", nil)
	end,
	Ult = function(value, run)
		if value >= 1 and run.ult < 1 then
			Bus.fire("UltReady")
		end
		run.ult = value
	end,
	UltUsed = function(d)
		local who = Players:GetPlayerByUserId(d.userId)
		Bus.fire("Ult", { player = who, hero = d.hero, position = ArenaView.origin + Vector3.new(d.x, d.y, d.z), seconds = d.seconds, at = d.at })
		for _, o in Arsenal.owners do
			if o.player == who and (d.hero == "HeroShade" or d.hero == "HeroFang") then
				local late = math.max(workspace:GetServerTimeNow() - d.at, 0)
				task.delay(math.max(Weapons.ULT_IMPACT - late, 0), function() -- it starts with the hit, like on the server
					o.boost = clock + d.seconds
					o.rampage = d.hero == "HeroFang"
				end)
			end
		end
	end,
	Down = function(d, run)
		if d.userId == player.UserId then
			run.down = true
		end
		Bus.fire("Down", Players:GetPlayerByUserId(d.userId))
	end,
	-- nobody stands any more
	Fallen = function(d, run)
		run.fallen = { ends = os.clock() + d.seconds, seconds = d.seconds, hope = d.hope, help = d.help }
	end,
	Revived = function(d, run)
		run.fallen = nil
		if d.userId == player.UserId then
			run.down = false
			upFor = GameConfig.Player.HelperSafe
		end
		local who = Players:GetPlayerByUserId(d.userId)
		if who then
			Rescue.up(who)
		end
		local root = who and who.Character and who.Character.PrimaryPart
		if root then -- the little bomb of getting back up, as far as it reaches
			local color = Color3.fromHex("FFB02E")
			Vfx.ring(root.Position - Vector3.new(0, 2.5, 0), GameConfig.Player.ReviveBlast, color, 0.4)
			UI.sound("PowerBomb")
		end
		Bus.fire("Revived", who)
	end,
	-- nothing hurts them for so long
	Safe = function(d)
		Powerups.rescue(d.userId, d.seconds, clock)
	end,
	End = function(d, run)
		run.paused = true
		UI.dropToasts()
		Bus.fire("Cards", nil)
		Bus.fire("RunEnd", d)
	end,
}

-- the streak and the rare moments: client/Frenzy and client/Rare show them
for _, name in { "Rampage", "Overdrive", "Golden", "Massacre", "Legendary", "Chain" } do
	HANDLERS[name] = function(d)
		Bus.fire(name, d)
	end
end

for name, handler in Skills.handlers do
	HANDLERS[name] = handler
end

local function onRunEvent(name: string, data: any)
	if name == "Start" then
		begin(data)
		return
	elseif name == "Travel" then
		if building then
			table.insert(waiting, function()
				travel(data, true)
			end)
		else
			travel(data)
		end
		return
	end
	local function handle()
		local run, handler = State.run, HANDLERS[name]
		if run and handler then
			handler(data, run)
		end
	end
	if building then
		table.insert(waiting, handle)
	else
		handle()
	end
end

-- EVERY FRAME ------------------------------------------------------------------------------------------------------------

local function step(dt: number)
	if building or Sea.world then
		return -- the flight or the loading picture holds the camera, or the curtain is down
	end
	local run = State.run
	if not run then
		CameraRig.step(dt, false)
		return
	end
	-- the clock runs on its own and is pulled gently towards the server. It waits when the server is silent.
	local silent = os.clock() - heardAt
	if run.gate and not run.paused then
		clock += dt -- the server's clock stands still, but heroes still run about
	elseif not run.paused and silent < 0.7 then
		clock += dt
		local want = (ahead or serverClock - heardAt) + os.clock()
		clock += math.clamp((want - clock) * 1.5, -0.08, 0.08) * dt
		if math.abs(want - clock) > 0.3 then
			clock = want
		end
	else
		dt = 0
	end
	if not run.gate then
		run.time = clock
	end
	run.hp = player:GetAttribute("Hp") or run.hp
	run.maxHp = player:GetAttribute("MaxHp") or run.maxHp
	if run.combo > 0 and os.clock() - comboAt > 2.5 and not run.paused then
		run.combo = 0
		lastMilestone = 0
	end

	ArenaView.step(clock, dt)
	Gates.step(dt)
	BossTease.step(dt)
	BossChest.step(dt)
	Cheer.step(dt)
	Rescue.step(dt)
	MonsterView.calm = Rescue.calm
	if closeUp > 0 then
		closeUp -= dt
		if closeUp <= 0 then
			if ArenaView.anchors then
				Anchors.hide(ArenaView.anchors, false)
			end
		end
	end
	local owner = me
	if owner then
		Movement.facing = owner.aim
		Movement.step(clock, math.max(dt, 0.001), owner.stats.speed * (if clock < owner.boost then 1.5 else 1))
		MonsterView.step(clock, math.max(dt, 0.001), Movement.position)
		Lairs.step(clock, dt, Movement.position)
		Powerups.step(clock)
		if dt > 0 then
			if Movement.dashing then
				Arsenal.moveHit(owner, Weapons.moves.Dash.source, Movement.position, Weapons.moves.Dash.radius)
			end
			Arsenal.step(clock, dt)
			Pickups.step(dt, Movement.position + Vector3.new(0, 2.5, 0), GameConfig.Player.Magnet * owner.stats.magnet)
			Threats.step(clock, dt, Movement.position)
			Skills.step(clock, dt)
			Autopilot.step(run, dt)
			Chests.step(dt)
		end
	end
	upFor = math.max(upFor - dt, 0)
	CameraRig.setClose(run.down or upFor > 0)
	CameraRig.step(math.max(dt, 1 / 120), true)
end

function Game.init()
	light(nil)
	Movement.init()
	Skills.init()
	Movement.slammed = function(at, fall)
		local owner = me
		if owner then
			local power = 1 + math.min(fall / 28, 1)
			Arsenal.moveHit(owner, Weapons.moves.Slam.source, at, Weapons.moves.Slam.radius * owner.stats.slam * power)
			Bus.fire("Slam", at)
		end
	end

	Remotes.event("RunEvent").OnClientEvent:Connect(onRunEvent)
	Remotes.event("RunFx").OnClientEvent:Connect(onRunEvent)
	Remotes.event("Snapshot").OnClientEvent:Connect(function(data: buffer)
		if State.run and not building then
			hear(MonsterView.snapshot(data, clock))
		end
	end)
	Remotes.event("Spawns").OnClientEvent:Connect(function(data: buffer)
		local function spawnAll()
			for _, s in Protocol.readSpawns(data) do
				if not missed[s.id] then
					MonsterView.spawn(s, clock)
				end
			end
		end
		if building then
			table.insert(waiting, spawnAll)
		elseif State.run then
			spawnAll()
		end
	end)
	Remotes.event("Kills").OnClientEvent:Connect(function(data: buffer)
		if building then
			for _, k in Protocol.readKills(data) do
				missed[k.id] = true
			end
			return
		elseif not State.run then
			return
		end
		for _, k in Protocol.readKills(data) do
			local at = MonsterView.killed(k.id, k.killer == myIndex, combo)
			if at and k.gem > 0 then
				Pickups.drop(k.id, k.gem, at.X, at.Y, at.Z)
			end
		end
	end)

	local action = Remotes.event("RunAction")
	Bus.on("PickCard", function(i)
		action:FireServer("PickCard", i)
	end)
	Bus.on("Reroll", function()
		action:FireServer("Reroll")
	end)
	Bus.on("Dash", function()
		if State.run then
			action:FireServer("Dash")
		end
	end)
	Bus.on("Slam", function()
		if State.run then
			action:FireServer("Slammed")
		end
	end)
	Bus.on("UltPressed", function()
		local run = State.run
		if run and run.ult >= 1 and not run.paused and not run.down then
			action:FireServer("Ult")
		end
	end)
	Bus.on("RevivePressed", function()
		action:FireServer("Revive")
	end)
	Bus.on("OnwardPressed", function()
		action:FireServer("Onward")
	end)
	Bus.on("GiveUpPressed", function()
		action:FireServer("GiveUp")
	end)
	local function leave()
		action:FireServer("Leave")
		if building then
			abort() -- the crew took off in the same moment
		else
			token += 1
			clear()
		end
	end
	-- the server took us home on its own (results left open, character reset, also in the middle of a flight)
	player:GetAttributeChangedSignal("RunId"):Connect(function()
		if player:GetAttribute("RunId") == nil and (State.run or building) then
			abort()
		end
	end)
	-- the first press takes everybody who is still there: on after a win, again after a loss
	Bus.on("FlyPressed", function()
		action:FireServer("FlyNext")
	end)
	Bus.on("LeavePressed", leave)
	Bus.on("ResultsClosed", leave)
	RunSvc.PreRender:Connect(step)
end

return Game
