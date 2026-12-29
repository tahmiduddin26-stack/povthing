--!strict
-- The rooftop hub on the server: builds it, spawns players there, runs the party pads and the countdown of everybody who flies alone.
-- Flying alone: standing in the portal or HubAction PlaySolo starts it, walking out or PlayStop calls it off. The player carries the
-- attributes FlyAt (server time of the start), FlyLevel and FlyPortal (true = it ends when they walk out). FlyAt is nil when they stay.
-- Pad state is broadcast as attributes on workspace.Hub.Pads.Pad1..n: Leader (UserId), Level, Best (the planet that suits everybody),
-- Players and Guests (csv of UserIds, guests have not reached Level yet), EndsAt (server time, 0 while a player waits alone). 0 or "" when empty.
-- Power = the strongest on the pad. Nothing starts a planet that is too dangerous for them (RunService.canStart).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SocialService = game:GetService("SocialService")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local HubLayout = require(Shared.HubLayout)
local Models = require(Shared.Models)
local Planets = require(Shared.Planets)
local Power = require(Shared.Power)
local Remotes = require(Shared.Remotes)
local Rigs = require(Shared.Rigs)
local Worlds = require(Shared.Worlds)

type Pad = {
	model: Model,
	center: Vector3,
	members: { Player }, -- the first one leads
	picked: number?, -- the planet the leader chose. Nil = the best one for everybody
	level: number,
	best: number,
	endsAt: number, -- 0 = nobody to play with yet
}

type Trip = { level: number, endsAt: number, portal: boolean, solo: boolean? }

local COUNTDOWN = 10 -- from the second player on
local COUNTDOWN_FULL = 5
local COUNTDOWN_SOLO = 5
local MIN_PARTY = 2
local TICK = 0.2
local PULL_COOLDOWN = 20 -- a party member who walked off is left alone this long
local START_GUARD = 6 -- seconds in which a starting player can't be started again
local PAD_FRONT = 4 -- studs in front of a pad where PLAY WITH FRIENDS puts you
local FALL = 40 -- studs under the floor before we fetch somebody back

local HubService = {}

local hub: Folder
local spawnPart: SpawnLocation
local pads: { Pad } = {}
local padOf: { [Player]: Pad } = {}
local ignored: { [Player]: boolean } = {} -- must step off before a pad takes them again
local trips: { [Player]: Trip } = {}
local staying: { [Player]: boolean } = {} -- called it off inside the portal, must walk out before it counts again
local pulledAt: { [Player]: number } = {}
local startedAt: { [Player]: number } = {}

-- required late: both modules may need HubService themselves
local function runService(): any
	return require(script.Parent:WaitForChild("RunService")) :: any
end

local function joins(): any
	return require(script.Parent:WaitForChild("Joins")) :: any
end

local function journal(): any
	return require(script.Parent:WaitForChild("Journal")) :: any
end

local function dataService(): any
	return require(script.Parent:WaitForChild("DataService")) :: any
end

-- in the hub, not on the way anywhere (server/Joins asks before it lets somebody wait)

---------------------------------------------------------------- building

local function collider(size: Vector3, cframe: CFrame, round: boolean?, parent: Instance): Part
	local part = Instance.new("Part")
	part.Name = "Collider"
	part.Anchored = true
	part.CanTouch = false
	part.Transparency = 1
	part.CastShadow = false
	if round then -- cylinders lie along X, stand them up
		part.Shape = Enum.PartType.Cylinder
		part.Size = Vector3.new(size.Y, size.X, size.Z)
		part.CFrame = cframe * CFrame.Angles(0, 0, math.pi / 2)
	else
		part.Size = size
		part.CFrame = cframe
	end
	part.Parent = parent
	return part
end

local function addColliders(kind: string, at: CFrame, parent: Instance)
	for _, box in HubLayout.colliders[kind] or {} do
		collider(box.size, at * CFrame.new(box.at), box.round, parent)
	end
end

local function buildFloor(parent: Instance)
	local half, top = HubLayout.HALF, HubLayout.FLOOR
	collider(Vector3.new(half.X * 2, 6, half.Y * 2), CFrame.new(0, top - 3, 0), false, parent).Name = "Floor"
	for _, hill in HubLayout.hills() do
		local ball = collider(Vector3.one * hill.across, CFrame.new(hill.at), false, parent)
		ball.Shape = Enum.PartType.Ball
		ball.Name = "Hill"
	end
	local h, inset = HubLayout.WALL_HEIGHT, HubLayout.RAIL_DEPTH
	for side = -1, 1, 2 do
		local a = collider(Vector3.new(half.X * 2, h, 4), CFrame.new(0, top + h / 2, side * (half.Y - inset + 2)), false, parent)
		local b = collider(Vector3.new(4, h, half.Y * 2), CFrame.new(side * (half.X - inset + 2), top + h / 2, 0), false, parent)
		a.Name, b.Name = "EdgeWall", "EdgeWall" -- riders of the edge rail pass through them (client/HubRail)
		a.CanQuery = false
		b.CanQuery = false
	end
end

local function buildSpawn()
	local at = HubLayout.spawn
	local part = Instance.new("SpawnLocation")
	part.Name = "HubSpawn"
	part.Anchored = true
	part.Size = Vector3.new(at.width, 1, 6)
	part.CFrame = CFrame.new(at.x, HubLayout.FLOOR - 0.5, at.z)
	part.Transparency = 1
	part.CastShadow = false
	part.Neutral = true
	part.Duration = 0
	part.Parent = hub
	spawnPart = part
end

local function buildPads()
	local folder = Instance.new("Folder")
	folder.Name = "Pads"
	for i, at in HubLayout.pads do
		local model = Instance.new("Model")
		model.Name = `Pad{i}`
		model.ModelStreamingMode = Enum.ModelStreamingMode.Persistent
		local cframe = HubLayout.cframe(at.x, at.z, 0)
		addColliders("HubDropPad", cframe, model)
		model.Parent = folder
		table.insert(pads, { model = model, center = cframe.Position, members = {}, picked = nil, level = 1, best = 1, endsAt = 0 })
	end
	folder.Parent = hub
end

local function place(item: HubLayout.Item, parent: Instance)
	if not Rigs.models[item.model] then
		warn(`[Hub] {item.model} is not uploaded yet`)
		return
	end
	local model = Models.build(item.model, item.scale)
	if item.length then
		for _, part in model:GetChildren() do
			if part:IsA("MeshPart") then
				part.Size = Vector3.new(item.length, part.Size.Y, part.Size.Z)
			end
		end
	end
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	model:PivotTo(HubLayout.cframe(item.x, item.z, item.yaw, item.y))
	model.Parent = parent
end

-- all standing things that need to be solid, meshes or not
local function solids(): { HubLayout.Item }
	local list = table.clone(HubLayout.props)
	local portal = HubLayout.portal
	table.insert(list, { model = "HubPortal", x = portal.x, z = portal.z, yaw = 0 })
	for _, board in HubLayout.boards do
		table.insert(list, { model = board.model, x = board.x, z = board.z, yaw = board.yaw })
	end
	for _, shop in HubLayout.shops do
		table.insert(list, { model = shop.model, x = shop.x, z = shop.z, yaw = shop.yaw })
	end
	return list
end

local function buildColliders(parent: Instance)
	buildFloor(parent)
	for _, item in solids() do
		addColliders(item.model, HubLayout.cframe(item.x, item.z, item.yaw), parent)
	end
	for _, item in HubLayout.dummies do -- the client draws and wobbles them
		addColliders(item.model, HubLayout.cframe(item.x, item.z, item.yaw), parent)
	end
	for _, npc in HubLayout.npcs do
		if not npc.shop then
			addColliders("Npc", HubLayout.npcCFrame(npc), parent)
		end
	end
end

local function buildMeshes()
	Models.waitReady()
	local folder = Instance.new("Folder")
	folder.Name = "Static"
	folder.Parent = hub
	for _, item in HubLayout.tiles() do
		place(item, folder)
	end
	for _, item in HubLayout.rails() do
		place(item, folder)
	end
	for _, item in solids() do
		place(item, folder)
	end
	for _, at in HubLayout.trampolines do
		place({ model = "HubTrampoline", x = at.x, z = at.z, yaw = 0 }, folder)
	end
	for i, at in HubLayout.pads do
		place({ model = "HubDropPad", x = at.x, z = at.z, yaw = 0 }, pads[i].model)
	end
end

---------------------------------------------------------------- pads

local function openPlanet(player: Player): number
	local profile = dataService().get(player)
	return if profile then Planets.open(profile) else 1
end

local function nextPlanet(player: Player): number
	local profile = dataService().get(player)
	return if profile then Planets.next(profile) else 1
end

local function publish(pad: Pad)
	local ids, guests = {}, {}
	for _, player in pad.members do
		table.insert(ids, tostring(player.UserId))
		if openPlanet(player) < pad.level then
			table.insert(guests, tostring(player.UserId))
		end
	end
	local leader = pad.members[1]
	pad.model:SetAttribute("Leader", if leader then leader.UserId else 0)
	pad.model:SetAttribute("Level", if leader then pad.level else 0)
	pad.model:SetAttribute("Best", if leader then pad.best else 0)
	pad.model:SetAttribute("Guests", table.concat(guests, ","))
	pad.model:SetAttribute("Players", table.concat(ids, ","))
	pad.model:SetAttribute("Power", if leader then runService().strongest(pad.members) else 0)
	pad.model:SetAttribute("EndsAt", if leader then pad.endsAt else 0)
end

-- planet and clock after somebody came, left or picked. Alone the clock stands still
local function settle(pad: Pad)
	local leader = pad.members[1]
	if leader then
		pad.best = Worlds.COUNT
		for _, player in pad.members do
			pad.best = math.min(pad.best, nextPlanet(player))
		end
		pad.best = runService().safest(pad.members, pad.best)
		pad.level = runService().pick(pad.members, math.min(pad.picked or pad.best, openPlanet(leader)))
	end
	local now = workspace:GetServerTimeNow()
	if #pad.members < MIN_PARTY then
		pad.endsAt = 0
	elseif pad.endsAt == 0 then
		pad.endsAt = now + COUNTDOWN
	end
	if #pad.members == GameConfig.MaxParty then
		pad.endsAt = math.min(pad.endsAt, now + COUNTDOWN_FULL)
	end
	publish(pad)
end

local function toast(player: Player, text: string)
	Remotes.event("Toast"):FireClient(player, text, "bad")
end

-- in the hub and not on the way into a run
local function isFree(player: Player): boolean
	local started = startedAt[player]
	if player:GetAttribute("JoinRun") ~= nil then -- waiting for a run (server/Joins): no pad or portal takes them
		return false
	end
	return player.Parent == Players and player:GetAttribute("RunId") == nil and (not started or os.clock() - started > START_GUARD)
end

-- server/Joins: not waiting for a run is asked there
function HubService.isFree(player: Player): boolean
	local started = startedAt[player]
	return player.Parent == Players and player:GetAttribute("RunId") == nil and (not started or os.clock() - started > START_GUARD)
end

local function rootOf(player: Player): BasePart?
	local character = player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not character or not humanoid or humanoid.Health <= 0 then
		return nil
	end
	return character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function padUnder(position: Vector3): Pad?
	for _, pad in pads do
		local d = position - pad.center
		if d.Y > -2 and d.Y < 16 and Vector2.new(d.X, d.Z).Magnitude < HubLayout.PAD_RADIUS then
			return pad
		end
	end
	return nil
end

local function leave(player: Player)
	local pad = padOf[player]
	if not pad then
		return
	end
	padOf[player] = nil
	local index = table.find(pad.members, player)
	if index then
		table.remove(pad.members, index)
	end
	if index == 1 then
		pad.picked = nil -- a new leader, a new choice
	end
	settle(pad)
end

local function join(player: Player, pad: Pad): boolean
	if #pad.members >= GameConfig.MaxParty or padOf[player] then
		return false
	end
	table.insert(pad.members, player)
	padOf[player] = pad
	settle(pad)
	journal().countdown(player)
	return true
end

-- friends in the same Roblox party hop onto the pad together
local function pullParty(player: Player, pad: Pad)
	local party = player.PartyId
	if party == "" then
		return
	end
	local ok, mates = pcall(SocialService.GetPlayersByPartyId, SocialService, party)
	if not ok then
		return
	end
	for _, mate in mates :: { Player } do
		local root = rootOf(mate)
		local recent = pulledAt[mate]
		if mate ~= player and root and isFree(mate) and not trips[mate] and not padOf[mate] and not (recent and os.clock() - recent < PULL_COOLDOWN) then
			if not join(mate, pad) then
				break
			end
			pulledAt[mate] = os.clock()
			local feet = HubLayout.padPlaces[(#pad.members - 1) % #HubLayout.padPlaces + 1]
			local spot = pad.center + Vector3.new(-feet.X, 4.8, -feet.Y)
			local character = mate.Character :: Model
			character:PivotTo(CFrame.new(spot))
		end
	end
end

local function showTrip(player: Player, trip: Trip?)
	player:SetAttribute("FlyLevel", if trip then trip.level else nil)
	player:SetAttribute("FlyPortal", if trip then trip.portal else nil)
	player:SetAttribute("FlySolo", if trip then trip.solo else nil)
	player:SetAttribute("FlyAt", if trip then trip.endsAt else nil)
end

-- every start from the hub comes through here
local function launch(players: { Player }, level: number)
	if not runService().canStart(players, level) then
		for _, player in players do
			showTrip(player, nil)
			toast(player, Power.refusal(runService().strongest(players), level))
		end
		return
	end
	for _, player in players do
		leave(player)
		ignored[player] = true
		startedAt[player] = os.clock()
	end
	task.spawn(function()
		local ok, problem = pcall(function()
			runService().start(players, level, 0) -- 0 = they fly there from the hub
		end)
		if not ok then
			warn(`[Hub] could not start planet {level}: {problem}`)
			for _, player in players do
				startedAt[player] = nil
				if player.Parent == Players then
					toast(player, "COULD NOT START. TRY AGAIN!")
				end
			end
		end
		for _, player in players do
			showTrip(player, nil) -- not before RunId is set, so the hub's buttons do not flash up
		end
	end)
end

local function launchPad(pad: Pad)
	local planned = pad.level
	settle(pad) -- somebody may have changed their gun since they stepped on
	if pad.level < planned then
		for _, player in pad.members do
			toast(player, `{Worlds.level(planned).title} IS TOO DANGEROUS. FLYING TO {Worlds.level(pad.level).title}`)
		end
	end
	launch(table.clone(pad.members), pad.level)
end

---------------------------------------------------------------- flying alone

local function inPortal(position: Vector3, wide: boolean): boolean
	local spec = HubLayout.portal
	local at = HubLayout.cframe(spec.x, spec.z, 0):PointToObjectSpace(position)
	local more = if wide then spec.leave else 0
	return math.abs(at.X) < spec.inside.X + more and at.Z < 1 and at.Z > -spec.inside.Y - more
end

-- where PLAY and the portal go: the next planet, or the newest one before it that is safe enough
local function safePlanet(player: Player): number
	local wanted = nextPlanet(player)
	local level = runService().safest({ player }, wanted)
	if level < wanted then
		local toasts = Remotes.event("Toast")
		toasts:FireClient(player, `{Worlds.level(wanted).title} IS NOT SAFE YET`, "info")
		toasts:FireClient(player, `FLYING TO {Worlds.level(level).title} INSTEAD`, "info")
	end
	return level
end

local function startTrip(player: Player, level: number, portal: boolean)
	leave(player) -- pads do not take people who are about to fly
	local trip = { level = level, endsAt = workspace:GetServerTimeNow() + COUNTDOWN_SOLO, portal = portal }
	trips[player] = trip
	showTrip(player, trip)
	journal().countdown(player)
end

local function stopTrip(player: Player)
	if trips[player] then
		trips[player] = nil
		showTrip(player, nil)
	end
end

-- server/Joins: they are about to fly into a running game, so no pad and no countdown keeps them
function HubService.claim(player: Player)
	leave(player)
	stopTrip(player)
	staying[player] = true -- calling the join off inside the portal does not start a countdown
end

-- joining did not work: the countdown stands still until they press SOLO, JOIN or CANCEL
function HubService.holdTrip(player: Player)
	local trip = trips[player]
	if trip then
		trip.endsAt = math.huge
		showTrip(player, trip)
	end
end

-- the game they wanted could not take them: their own run, on the planet they asked for when they may
function HubService.flyAlone(player: Player, planet: number)
	if not HubService.isFree(player) or not dataService().get(player) then
		return
	end
	local level = if planet <= openPlanet(player) and runService().canStart({ player }, planet) then planet else safePlanet(player)
	startTrip(player, level, false)
	trips[player].solo = true
	showTrip(player, trips[player])
end

local function watchPortal(player: Player, position: Vector3)
	local trip = trips[player]
	if not inPortal(position, trip ~= nil or staying[player] == true) then
		staying[player] = nil
		if trip and trip.portal then
			stopTrip(player)
		end
	elseif not trip and not staying[player] and dataService().get(player) then
		startTrip(player, safePlanet(player), true)
	end
end

local function launchTrips()
	local now = workspace:GetServerTimeNow()
	for player, trip in table.clone(trips) do
		if now >= trip.endsAt then
			trips[player] = nil
			staying[player] = true -- if the start fails, they are not sent off again at once
			launch({ player }, trip.level)
		end
	end
end

local function watchPlayer(player: Player)
	local root = if isFree(player) then rootOf(player) else nil
	if not root then
		leave(player)
		stopTrip(player)
		return
	end
	if root.Position.Y < HubLayout.FLOOR - FALL then
		leave(player)
		root.AssemblyLinearVelocity = Vector3.zero;
		(player.Character :: Model):PivotTo(HubService.spawnCFrame(player))
		return
	end
	watchPortal(player, root.Position)
	local pad = padUnder(root.Position)
	if padOf[player] and padOf[player] ~= pad then
		leave(player)
	end
	if not pad then
		ignored[player] = nil
	elseif not padOf[player] and not ignored[player] and not trips[player] and join(player, pad) then
		pullParty(player, pad)
	end
end

local function watchPads()
	while true do
		task.wait(TICK)
		for _, player in Players:GetPlayers() do
			watchPlayer(player)
		end
		launchTrips()
		local now = workspace:GetServerTimeNow()
		for _, pad in pads do
			if pad.endsAt > 0 and now >= pad.endsAt then
				launchPad(pad)
			end
		end
	end
end

---------------------------------------------------------------- requests from the client

-- the planet a player asked for, or nil and why not
local function askedLevel(player: Player, data: any): (number?, string)
	local level = type(data) == "table" and data.level
	if type(level) ~= "number" or level % 1 ~= 0 or level < 1 or level > Worlds.COUNT then
		return nil, "UNKNOWN PLANET"
	end
	if level > openPlanet(player) then
		return nil, Planets.need(level, dataService().get(player))
	end
	return level, ""
end

local function ledPad(player: Player): Pad?
	local pad = padOf[player]
	return if pad and pad.members[1] == player then pad else nil
end

-- the nearest pad with room for one more
local function freePad(position: Vector3): Pad?
	local best: Pad? = nil
	local bestDistance = math.huge
	for _, pad in pads do
		local distance = (pad.center - position).Magnitude
		if #pad.members < GameConfig.MaxParty and distance < bestDistance then
			best, bestDistance = pad, distance
		end
	end
	return best
end

local function connectActions()
	local actions = require(script.Parent:WaitForChild("HubActions")) :: any
	actions.handle("PadLevel", function(player: Player, data: any): (boolean, any)
		local pad = ledPad(player)
		if not pad then
			return false, "ONLY THE LEADER PICKS"
		end
		local level, problem = askedLevel(player, data)
		if not level then
			return false, problem
		end
		if not runService().canStart(pad.members, level) then
			return false, Power.refusal(runService().strongest(pad.members), level)
		end
		pad.picked = level
		settle(pad)
		return true, level
	end)
	actions.handle("PadStart", function(player: Player): (boolean, any)
		local pad = ledPad(player)
		if not pad then
			return false, "ONLY THE LEADER STARTS"
		elseif #pad.members < MIN_PARTY then
			return false, "WAITING FOR FRIENDS"
		end
		launchPad(pad)
		return true, nil
	end)
	actions.handle("PadLeave", function(player: Player): (boolean, any)
		if padOf[player] then
			ignored[player] = true
			leave(player)
		end
		return true, nil
	end)
	-- a planet that was left halfway goes back to its first sector
	actions.handle("StartOver", function(player: Player, data: any): (boolean, any)
		local level, problem = askedLevel(player, data)
		if not level then
			return false, problem
		end
		local progress = require(script.Parent:WaitForChild("Progress")) :: any
		progress.forget(player, level)
		return true, nil
	end)
	actions.handle("PlaySolo", function(player: Player, data: any): (boolean, any)
		joins().cancel(player) -- flying on their own means they stop waiting
		if not isFree(player) then
			return false, "ALREADY PLAYING"
		end
		local root = rootOf(player)
		if not root then
			return false, ""
		end
		local level: number?, problem = nil, ""
		if data.level == nil then
			level = safePlanet(player)
		else
			level, problem = askedLevel(player, data)
			if level and not runService().canStart({ player }, level) then
				return false, Power.refusal(runService().strongest({ player }), level)
			end
		end
		if not level then
			return false, problem
		end
		startTrip(player, level, inPortal(root.Position, true))
		if data.solo == true then -- SOLO was picked in the planet picker: the countdown does not ask again
			trips[player].solo = true
			showTrip(player, trips[player])
		end
		return true, level
	end)
	-- SOLO on the countdown: no more waiting
	-- the opening film and the training once more (SETTINGS). Costs and pays nothing
	actions.handle("Training", function(player: Player): (boolean, any)
		joins().cancel(player)
		if not isFree(player) or not rootOf(player) then
			return false, "ALREADY PLAYING"
		end
		HubService.claim(player)
		staying[player] = nil
		runService().start({ player }, 1, nil, true)
		return true, ""
	end)
	actions.handle("PlayNow", function(player: Player): (boolean, any)
		local trip = trips[player]
		if not trip then
			return false, ""
		end
		trip.endsAt = workspace:GetServerTimeNow()
		return true, nil
	end)
	actions.handle("PlayStop", function(player: Player): (boolean, any)
		staying[player] = true
		stopTrip(player)
		return true, nil
	end)
	actions.handle("FindPad", function(player: Player): (boolean, any)
		local root = rootOf(player)
		if not root or not isFree(player) then
			return false, "ALREADY PLAYING"
		end
		local pad = freePad(root.Position)
		if not pad then
			return false, "THE PADS ARE FULL. WAIT A MOMENT!"
		end
		stopTrip(player)
		local spot = pad.center + Vector3.new(0, 3.5, HubLayout.PAD_RADIUS + PAD_FRONT)
		root.AssemblyLinearVelocity = Vector3.zero;
		(player.Character :: Model):PivotTo(CFrame.lookAt(spot, Vector3.new(pad.center.X, spot.Y, pad.center.Z)))
		return true, nil
	end)
end

---------------------------------------------------------------- players

function HubService.spawnCFrame(_player: Player): CFrame
	local at = HubLayout.spawn
	local x = at.x + (math.random() - 0.5) * at.width
	return CFrame.new(x, HubLayout.FLOOR + 3.5, at.z + (math.random() - 0.5) * 5)
end

-- back from a run: out of the run, on the feet, healthy
function HubService.returnPlayer(player: Player)
	if player.Parent ~= Players then
		return
	end
	startedAt[player] = nil
	player.RespawnLocation = spawnPart
	local target = HubService.spawnCFrame(player)
	pcall(player.RequestStreamAroundAsync, player, target.Position, 3)
	if not rootOf(player) then
		local ok, problem = pcall(player.LoadCharacterAsync, player)
		if not ok then
			warn(`[Hub] respawn failed for {player.Name}: {problem}`)
		end
	end
	local root = rootOf(player)
	if root then
		local character = player.Character :: Model
		local humanoid = character:FindFirstChildOfClass("Humanoid") :: Humanoid
		root.Anchored = false
		root.AssemblyLinearVelocity = Vector3.zero
		character:PivotTo(target)
		humanoid.Health = humanoid.MaxHealth
	end
	player:SetAttribute("RunId", nil)
	player:SetAttribute("RunPlanet", nil)
	journal().hub(player)
end

local function addPlayer(player: Player)
	player.RespawnLocation = spawnPart
	local character = player.Character
	if character and player:GetAttribute("RunId") == nil then -- joined before the hub stood
		character:PivotTo(HubService.spawnCFrame(player))
	end
end

function HubService.init()
	hub = Instance.new("Folder")
	hub.Name = "Hub"
	local solid = Instance.new("Folder")
	solid.Name = "Solid"
	buildColliders(solid)
	solid.Parent = hub
	buildSpawn()
	buildPads()
	for _, pad in pads do
		publish(pad)
	end
	hub.Parent = workspace

	Players.PlayerAdded:Connect(addPlayer)
	Players.PlayerRemoving:Connect(function(player)
		leave(player)
		trips[player] = nil
		staying[player] = nil
		ignored[player] = nil
		pulledAt[player] = nil
		startedAt[player] = nil
	end)
	for _, player in Players:GetPlayers() do
		addPlayer(player)
	end
	connectActions()
	task.spawn(buildMeshes)
	task.spawn(watchPads)
end

return HubService
