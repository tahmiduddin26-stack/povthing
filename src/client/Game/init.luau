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
local Weapons = require(Shared.Weapons)
local Worlds = require(Shared.Worlds)

local Bus = require(script.Parent.Bus)
local Flight = require(script.Parent.Flight)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local Vfx = require(script.Parent.Vfx)
local ArenaView = require(script.ArenaView)
local Arsenal = require(script.Arsenal)
local CameraRig = require(script.CameraRig)
local Lairs = require(script.Lairs)
local MonsterView = require(script.MonsterView)
local Movement = require(script.Movement)
local Pickups = require(script.Pickups)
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

local function light(world: Worlds.World?)
	local atmosphere = Lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere")
	atmosphere.Parent = Lighting
	Lighting.Ambient = if world then world.sky.ambient else Color3.fromHex("A8A29C")
	Lighting.OutdoorAmbient = if world then world.sky.outdoor else Color3.fromHex("CCC6BE")
	Lighting.GeographicLatitude = 58 -- the sun stands behind the camera, so floors never glare
	Lighting.EnvironmentSpecularScale = 0.2
	Lighting.ClockTime = 13.2 -- dark worlds keep a readable light, their colour does the mood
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
local function clear()
	Movement.stop()
	Arsenal.clear()
	Pickups.clear()
	Threats.clear()
	Skills.clear()
	MonsterView.clear()
	Lairs.clear()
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
		time = 0,
		length = data.length,
		kills = 0,
		combo = 0,
		coins = 0,
		xp = 0,
		xpNeed = GameConfig.xpFor(1),
		playerLevel = 1,
		hp = owner.stats.maxHp,
		maxHp = owner.stats.maxHp,
		ult = 0,
		dash = 1,
		airborne = false,
		surge = nil,
		surgeEnds = 0,
		nextSurge = data.surgeIn,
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
			if child:IsA("MeshPart") and not seen[child.MeshId] then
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
				light(world)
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
		light(world)
	end
	stand(spot, true) -- nothing to stand on yet

	Models.waitReady()
	if not current() then
		return false
	end
	ArenaView.build(level.world, data.seed, data.origin)
	if not current() then
		return false
	end
	MonsterView.start(data.origin, level)
	Lairs.start(data.origin, level.color)
	Pickups.start(data.origin)
	Threats.start(data.origin)
	Arsenal.start(data.origin, combo)
	Skills.start()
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
	Flight.ready()
	while current() and Flight.active do
		task.wait()
	end
	if not current() then
		return false
	end
	light(world)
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
	clear()
	if wasBuilding then -- we held the character ourselves, so the server could not move it
		stand(Vector3.new(HubLayout.spawn.x, HubLayout.FLOOR + 3.5, HubLayout.spawn.z), false)
	end
	Bus.fire("RunClosed")
end

local function begin(data: any)
	token += 1
	local mine = token
	building = true
	table.clear(waiting)
	table.clear(missed)
	Flight.stop()
	Movement.stop()
	State.run = nil -- the HUD goes away, the old world stays until the flight or the curtain hides it
	clock, serverClock, heardAt, lastMilestone, ahead = 0, 0, os.clock(), 0, nil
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
	for _, message in waiting do
		message()
	end
	table.clear(waiting)
	Remotes.event("RunAction"):FireServer("Loaded")
	Bus.fire("RunStart", State.run)
end

-- SERVER MESSAGES -----------------------------------------------------------------------------------------------------

local HANDLERS: { [string]: (any, State.Run) -> () } = {
	Go = function(d)
		hear(d.clock)
	end,
	Sync = function(d, run)
		hear(d.clock)
		run.xp, run.xpNeed = d.xp, d.need
		if d.level > run.playerLevel then
			run.playerLevel = d.level
		end
		if not run.surge then
			run.nextSurge = d.surgeIn
		end
		if run.boss and d.boss then
			run.boss.hp = d.boss
		end
	end,
	Self = function(d, run)
		if d.coins > run.coins then
			Bus.fire("CoinGain", d.coins - run.coins)
		end
		run.coins, run.kills, run.revives = d.coins, d.kills, d.revives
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
	-- stayed on one spot for too long: monsters climb faster and leap up
	Camp = function(d, run)
		local before = run.camp or 0
		run.camp = d.heat
		if before == 0 and d.heat > 0 then
			UI.toast("THEY ARE CLIMBING UP! MOVE!", "bad")
			Bus.fire("CampWarning")
		end
	end,
	Hurt = function(d)
		Bus.fire("Hurt", d.amount)
	end,
	Surge = function(d, run)
		if d.phase == "off" then
			run.surge = nil
			run.nextSurge = d.seconds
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
		run.boss = { title = m.title, hp = 1, elite = m.tier ~= "boss" }
		if m.tier == "boss" then
			CameraRig.setZoom(1.16)
		end
		Bus.fire("Boss", { title = m.title })
	end,
	BossDown = function(_, run)
		run.boss = nil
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
	Revived = function(d, run)
		if d.userId == player.UserId then
			run.down = false
		end
		Bus.fire("Revived", Players:GetPlayerByUserId(d.userId))
	end,
	End = function(d, run)
		run.paused = true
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
	if building then
		return -- the flight holds the camera, or the curtain is down
	end
	local run = State.run
	if not run then
		CameraRig.step(dt, false)
		return
	end
	-- the clock runs on its own and is pulled gently towards the server. It waits when the server is silent.
	local silent = os.clock() - heardAt
	if not run.paused and silent < 0.7 then
		clock += dt
		local want = (ahead or serverClock - heardAt) + os.clock()
		clock += math.clamp((want - clock) * 1.5, -0.08, 0.08) * dt
		if math.abs(want - clock) > 0.3 then
			clock = want
		end
	else
		dt = 0
	end
	run.time = clock
	run.nextSurge = math.max(run.nextSurge - dt, 0)
	run.hp = player:GetAttribute("Hp") or run.hp
	run.maxHp = player:GetAttribute("MaxHp") or run.maxHp
	if run.combo > 0 and os.clock() - comboAt > 2.5 and not run.paused then
		run.combo = 0
		lastMilestone = 0
	end

	ArenaView.step(clock, dt)
	local owner = me
	if owner then
		Movement.facing = owner.aim
		Movement.step(clock, math.max(dt, 0.001), owner.stats.speed * (if clock < owner.boost then 1.5 else 1))
		MonsterView.step(clock, math.max(dt, 0.001), Movement.position)
		Lairs.step(clock, dt, Movement.position)
		if dt > 0 then
			if Movement.dashing then
				Arsenal.moveHit(owner, Weapons.moves.Dash.source, Movement.position, Weapons.moves.Dash.radius)
			end
			Arsenal.step(clock, dt)
			Pickups.step(dt, Movement.position + Vector3.new(0, 2.5, 0), GameConfig.Player.Magnet * owner.stats.magnet)
			Threats.step(clock, dt, Movement.position)
			Skills.step(clock, dt)
		end
	end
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
	Bus.on("UltPressed", function()
		local run = State.run
		if run and run.ult >= 1 and not run.paused and not run.down then
			action:FireServer("Ult")
		end
	end)
	Bus.on("RevivePressed", function()
		action:FireServer("Revive")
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
