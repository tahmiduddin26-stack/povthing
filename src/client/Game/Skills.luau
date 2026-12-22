--!strict
-- HOOK and GADGET on this client: picks the hook's target and shows it, starts the pull, throws the gadget, and draws ropes and gadgets of the whole team.
-- What they do to monsters is decided by server/Skills. Numbers: shared/Skills. Everything runs on the run clock, so it stands still during cards.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Arena = require(Shared.Arena)
local Models = require(Shared.Models)
local Remotes = require(Shared.Remotes)
local Rigs = require(Shared.Rigs)
local Rules = require(Shared.Skills)
local ArenaView = require(script.Parent.ArenaView)
local Bus = require(script.Parent.Parent.Bus)
local MonsterView = require(script.Parent.MonsterView)
local Movement = require(script.Parent.Movement)
local Parkour = require(script.Parent.Parkour)
local Sound = require(script.Parent.Parent.Sound)
local State = require(script.Parent.Parent.State)
local Vfx = require(script.Parent.Parent.Vfx)

type Spot = () -> Vector3? -- where something is right now, in the world. Nil = gone
type Prop = { name: string, model: Model, parts: { BasePart }, sizes: { Vector3 }, centers: { Vector3 }, joints: { Vector3 } }
type Rope = {
	a: Attachment,
	b: Attachment,
	beams: { Beam },
	head: Prop,
	who: Player?,
	mine: boolean,
	goal: Spot,
	at: Vector3, -- the last known goal
	time: number,
	hold: number, -- seconds it stays stuck
	stuck: boolean,
	live: boolean,
}
type Toy = {
	id: number,
	def: Rules.Gadget,
	mine: boolean,
	prop: Prop,
	from: Vector3,
	at: Vector3,
	born: number,
	landed: boolean,
	tick: number,
	bang: number, -- spring box: when it popped last
	ball: Part?,
}
type Look = { step: (Toy, number) -> (), land: (Toy) -> (), over: (Toy) -> () }

local H, FLIGHT = Rules.Hook, Rules.FLIGHT
local UP, WHITE = Vector3.yAxis, Color3.new(1, 1, 1)
local GOO, GOO_DARK = Color3.fromHex("7CF23F"), Color3.fromHex("1C6B2E")
local PREY = Color3.fromHex("FFB03C")
local FRONT = CFrame.Angles(0, math.pi, 0) -- gadgets look at the camera
local CLOSED = CFrame.Angles(-math.rad(110), 0, 0) -- the lid of the spring box is modelled open
local WAND = Vector3.new(0, 0.616, -0.788)
local HEAD_SCALE = 1.4
local BACK = 0.14 -- seconds the rope needs to come back
local AWAY = CFrame.new(0, -500, 0)

local player = Players.LocalPlayer
local Skills = {}

local folder: Folder? = nil
local clock = 0
local hookAt, gadgetAt = 0, 0 -- ready from this clock on
local pull: { at: number, goal: Spot, up: number, hit: boolean }? = nil
local impact: { at: number, goal: Spot }? = nil
local found: Spot? = nil
local lookAt = 0
local ropes: { Rope } = {}
local toys: { Toy } = {}
local spare: { [string]: { Prop } } = {}
local marker: BillboardGui? = nil
local markerSeat: Attachment? = nil
local markerRing: UIStroke? = nil
local rays = RaycastParams.new()
rays.FilterType = Enum.RaycastFilterType.Include

-- PIECES --------------------------------------------------------------------------------------------------------------------

local function plain(shape: Enum.PartType, color: Color3): Part
	local part = Instance.new("Part")
	part.Shape = shape
	part.Color = color
	part.Material = Enum.Material.SmoothPlastic
	part.Anchored = true
	part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false, false, false, false
	part.CFrame = AWAY
	return part
end

-- an attachment in the world, on a part of its own
local function seat(): (Part, Attachment)
	local part = plain(Enum.PartType.Block, WHITE)
	part.Transparency = 1
	part.CFrame = CFrame.identity
	part.Parent = folder
	local spot = Instance.new("Attachment")
	spot.Parent = part
	return part, spot
end

-- a model from Blender, or a coloured ball while there is none
local function newProp(name: string, color: Color3): Prop
	local rig = Rigs.models[name]
	local prop: Prop = { name = name, model = Instance.new("Model"), parts = {}, sizes = {}, centers = {}, joints = {} }
	if rig then
		prop.model = Models.build(name)
		for piece, data in rig.pieces do
			table.insert(prop.parts, prop.model:FindFirstChild(piece) :: BasePart)
			table.insert(prop.sizes, data.size)
			table.insert(prop.centers, data.center)
			table.insert(prop.joints, data.joint)
		end
	else
		local part = plain(Enum.PartType.Ball, color)
		part.Name = "Body"
		part.Parent = prop.model
		prop.parts, prop.sizes = { part }, { Vector3.one * 3 }
		prop.centers, prop.joints = { UP * 1.5 }, { Vector3.zero }
	end
	prop.model.Parent = folder
	return prop
end

local function take(name: string, color: Color3): Prop
	local list = spare[name]
	return if list and #list > 0 then table.remove(list) :: Prop else newProp(name, color)
end

local function giveBack(prop: Prop)
	for _, part in prop.parts do
		part.CFrame = AWAY
	end
	local list = spare[prop.name] or {}
	spare[prop.name] = list
	table.insert(list, prop)
end

-- stands it at `base`, `scale` big. turns: piece -> its turn round its joint, grows: piece -> its own size
local function place(prop: Prop, base: CFrame, scale: number, turns: { [string]: CFrame }?, grows: { [string]: number }?)
	for i, part in prop.parts do
		local k = scale * (if grows then grows[part.Name] or 1 else 1)
		local turn = if turns then turns[part.Name] or CFrame.identity else CFrame.identity
		local size = prop.sizes[i] * math.max(k, 0.02)
		if part.Size ~= size then
			part.Size = size
		end
		part.CFrame = base * CFrame.new(prop.joints[i] * scale) * turn * CFrame.new((prop.centers[i] - prop.joints[i]) * k)
	end
end

local function hand(who: Player?): Vector3?
	local character = who and who.Character
	local part = character and (character:FindFirstChild("LeftHand") or character.PrimaryPart)
	return if part and part:IsA("BasePart") then part.Position else nil
end

-- ROPE ------------------------------------------------------------------------------------------------------------------------

-- dark rim, full colour, bright core
local ROPE = {
	{ color = GOO_DARK, width = 0.95, z = -0.1 },
	{ color = GOO, width = 0.62, z = 0 },
	{ color = GOO:Lerp(WHITE, 0.75), width = 0.2, z = 0.1 },
}

local function newRope(goal: Spot): Rope
	local part, a = seat()
	local b = Instance.new("Attachment")
	b.Parent = part
	local beams = {}
	for _, layer in ROPE do
		local beam = Instance.new("Beam")
		beam.Attachment0, beam.Attachment1 = a, b
		beam.Color = ColorSequence.new(layer.color)
		beam.Width0, beam.Width1 = layer.width, layer.width * 0.7
		beam.ZOffset = layer.z
		beam.FaceCamera = true
		beam.LightInfluence = 0
		beam.Segments = 1
		beam.Transparency = NumberSequence.new(0)
		beam.Parent = part
		table.insert(beams, beam)
	end
	return {
		a = a,
		b = b,
		beams = beams,
		head = newProp("GadgetHook", GOO),
		who = nil,
		mine = false,
		goal = goal,
		at = Vector3.zero,
		time = 0,
		hold = 0,
		stuck = false,
		live = false,
	}
end

local function throwRope(who: Player?, goal: Spot, hold: number)
	local at = goal()
	if not who or not at then
		return
	end
	local rope: Rope? = nil
	for _, r in ropes do
		if r.who == who or not r.live then
			rope = r
			break
		end
	end
	if not rope then
		rope = newRope(goal)
		table.insert(ropes, rope :: Rope)
	end
	local r = rope :: Rope
	r.who, r.mine, r.goal, r.at, r.time, r.hold, r.stuck, r.live = who, who == player, goal, at, 0, hold, false, true
	for _, beam in r.beams do
		beam.Enabled = true
	end
	Sound.play("HookThrow", hand(who))
end

local function endRope(rope: Rope)
	rope.live = false
	for _, beam in rope.beams do
		beam.Enabled = false
	end
	place(rope.head, AWAY, 1)
end

local function stick(rope: Rope)
	rope.stuck = true
	if rope.hold > 0 then
		Sound.play("HookStick", rope.at)
		Vfx.emit("Goo", rope.at, GOO, 5, 1)
		Vfx.emit("Glow", rope.at, WHITE, 4, 1)
		Vfx.ring(rope.at, 5, GOO, 0.25)
	end
end

local function stepRope(rope: Rope, dt: number)
	rope.time += dt
	local from = hand(rope.who)
	local t = rope.time
	if not from or t > H.Out + rope.hold + BACK then
		endRope(rope)
		return
	end
	rope.at = rope.goal() or rope.at
	local k = if t < H.Out then t / H.Out elseif t < H.Out + rope.hold then 1 else 1 - (t - H.Out - rope.hold) / BACK
	local tip = from:Lerp(rope.at, k)
	local way = tip - from
	local far = way.Magnitude
	local along = if far > 0.5 then way.Unit else Vector3.zAxis
	rope.a.WorldPosition, rope.b.WorldPosition = from, tip - along * math.min(far, 2.4)
	place(rope.head, CFrame.lookAlong(tip - along * math.min(far, 2.6), along), HEAD_SCALE)
	if t >= H.Out and not rope.stuck then
		stick(rope)
	end
	-- goo drips off while it is tight
	if far > 5 and Vfx.quality(rope.mine) > 1 and math.floor(t * 20) ~= math.floor((t - dt) * 20) then
		Vfx.emit("Drops", from + way * math.random(), GOO, 1.6, 1)
	end
end

-- AIMING ------------------------------------------------------------------------------------------------------------------------

local function dropOf(id: number): number
	return ArenaView.dropOf(id, clock)
end

-- is the way to a point (arena space) free? An edge may of course be behind its own platform's rim
local function clear(x: number, y: number, z: number, platform: number?): boolean
	local from = Movement.position + UP * 3.5
	local to = ArenaView.origin + Vector3.new(x, y + (if platform then 3 else 0), z)
	local hit = workspace:Raycast(from, to - from, rays)
	return hit == nil or (platform ~= nil and hit.Instance:GetAttribute("Platform") == platform)
end

local function aim(): Rules.Found?
	local layout = ArenaView.layout
	if not layout then
		return nil
	end
	local at, way = Movement.position - ArenaView.origin, Movement.heading()
	return Rules.findHook(at.X, at.Y, at.Z, way.X, way.Z, layout.platforms, clock, dropOf, MonsterView.list, clear)
end

local function entryOf(id: number): MonsterView.Entry?
	for _, e in MonsterView.list do
		if e.id == id then
			return if e.deadAt then nil else e
		end
	end
	return nil
end

-- the point the hook holds on to, wherever it moves
local function spotOf(target: { kind: string, id: number, x: number, y: number, z: number }): Spot
	local origin, layout = ArenaView.origin, ArenaView.layout
	local p = if target.kind == "edge" and layout then layout.platforms[target.id] else nil
	if p then
		local px, _, pz = Arena.place(p, clock)
		local off = origin + Vector3.new(target.x - px, p.top, target.z - pz)
		return function()
			local x, lift, z = Arena.place(p, clock)
			return off + Vector3.new(x, lift - dropOf(p.id), z)
		end
	elseif target.kind == "big" or target.kind == "small" then
		local e = entryOf(target.id)
		local part = if target.kind == "big" then 0.75 else 0.5
		return function()
			return if e and not e.deadAt then origin + Vector3.new(e.x, e.y + e.height * part, e.z) else nil
		end
	end
	local fixed = origin + Vector3.new(target.x, target.y, target.z)
	return function()
		return fixed
	end
end

-- the side of a big one that looks at the hero: nobody is pulled into its belly
local function surfaceOf(middle: Spot, id: number): Spot
	local e = entryOf(id)
	local out = if e then e.radius * 0.9 else 0
	return function()
		local at = middle()
		local way = if at then (Movement.position - at) * Vector3.new(1, 0, 1) else Vector3.zero
		return if at and way.Magnitude > 0.5 then at + way.Unit * math.min(out, way.Magnitude) else at
	end
end

local function circle(gui: BillboardGui, size: number, width: number, color: Color3, clearness: number): UIStroke
	local frame = Instance.new("Frame")
	frame.AnchorPoint = Vector2.new(0.5, 0.5)
	frame.Position = UDim2.fromScale(0.5, 0.5)
	frame.Size = UDim2.fromScale(size, size)
	frame.BackgroundColor3 = WHITE
	frame.BackgroundTransparency = clearness
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(1, 0)
	corner.Parent = frame
	local stroke = Instance.new("UIStroke")
	stroke.Thickness = width
	stroke.Color = color
	stroke.Parent = frame
	frame.Parent = gui
	return stroke
end

-- the ring on whatever the hook would take
local function buildMarker()
	local part, spot = seat()
	local gui = Instance.new("BillboardGui")
	gui.Name = "HookAim"
	gui.Size = UDim2.fromOffset(36, 36)
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.Enabled = false
	gui.Adornee = spot
	circle(gui, 0.7, 6, GOO_DARK, 1)
	markerRing = circle(gui, 0.7, 3, GOO, 1)
	circle(gui, 0.16, 2, GOO_DARK, 0)
	gui.Parent = part
	marker, markerSeat = gui, spot
end

local function stepMarker(run: State.Run, dt: number)
	local gui, spot, ring = marker, markerSeat, markerRing
	if not gui or not spot or not ring then
		return
	elseif not run.skills.hook or clock < hookAt or run.down or pull or Parkour.locked == "Hook" then
		gui.Enabled = false
		found = nil
		return
	end
	if clock >= lookAt then
		lookAt = clock + 0.1
		local target = aim()
		found = if target then spotOf(target) else nil
		if target then
			ring.Color = if target.kind == "edge" then GOO else PREY
		end
	end
	local at = found and found()
	if at then
		spot.WorldPosition = if gui.Enabled then spot.WorldPosition:Lerp(at, math.min(dt * 18, 1)) else at
	end
	gui.Enabled = at ~= nil
end

-- BUTTONS --------------------------------------------------------------------------------------------------------------------------

local function free(): State.Run?
	local run = State.run
	return if run and folder and not run.paused and not run.down then run else nil
end

-- the throw is only shown when no other move holds the body
local function pose(clip: string, way: Vector3)
	if not Parkour.locked then
		Parkour.trick(clip, way)
	end
end

local function pressHook()
	local run = free()
	local slot = run and run.skills.hook
	if not slot or clock < hookAt or pull then
		return
	end
	local way = Movement.heading()
	local target = aim()
	slot.total = if target then H.Cooldown else H.Miss
	hookAt = clock + slot.total
	pose("HookThrow", way)
	Remotes.event("RunAction")
		:FireServer("Hook", { kind = if target then target.kind else "miss", id = if target then target.id else 0, dx = way.X, dz = way.Z })
	Bus.fire("HookThrown")
	if not target then
		local tip = Movement.position + way * H.Range * 0.7 + UP * 3
		throwRope(player, function()
			return tip
		end, 0)
		return
	end
	local big = target.kind == "big"
	local goal = if big then surfaceOf(spotOf(target), target.id) else spotOf(target)
	local first = goal() or Movement.position
	throwRope(player, goal, Rules.pullTime((first - Movement.position).Magnitude))
	if target.kind ~= "small" then
		pull = { at = clock + H.Out, goal = goal, up = if big then H.BounceUp else H.Up, hit = big }
	end
end

local function pressGadget()
	local run = free()
	if not run or not run.skills.gadget or clock < gadgetAt then
		return
	end
	local way = Movement.heading()
	gadgetAt = clock + 1 -- until the server answers with the real one
	pose("GadgetThrow", way)
	Remotes.event("RunAction"):FireServer("Gadget", { dx = way.X, dz = way.Z })
	Bus.fire("GadgetThrown")
end

local function stepPull(run: State.Run)
	if run.down then
		pull, impact = nil, nil
		return
	end
	local p = pull
	if p and clock >= p.at then
		pull = nil
		if Movement.hook(p.goal, p.up) then
			Sound.play("HookYank", Movement.position)
			Vfx.emit("Smoke", Movement.position, WHITE, 3, 3)
			impact = if p.hit then { at = clock + H.Time, goal = p.goal } else nil
		end
	end
	local i = impact
	if i and clock >= i.at then
		impact = nil
		local at = i.goal()
		if at then
			Vfx.emit("Glow", at, WHITE, 9, 1)
			Vfx.emit("Burst", at, GOO, 9, 1)
			Vfx.emit("Stars", at, Color3.fromHex("FFD23F"), 4, 6)
			Vfx.shake(0.4, 0.25)
			Sound.play("Slam", at)
		end
	end
end

-- GADGETS --------------------------------------------------------------------------------------------------------------------------

-- 0 to 1 with a bounce over the edge
local function back(k: number): number
	local x = math.clamp(k, 0, 1) - 1
	return 1 + 2.7 * x * x * x + 1.7 * x * x
end

-- true about every `seconds`
local function every(toy: Toy, t: number, seconds: number): boolean
	if t < toy.tick then
		return false
	end
	toy.tick = t + seconds
	return true
end

local function stand(toy: Toy): CFrame
	return CFrame.new(toy.at) * FRONT
end

-- the pop at the end: a white moment, then the colour
local function flash(toy: Toy, height: number, size: number)
	Vfx.emit("Glow", toy.at + UP * height, WHITE, size, 1)
end

-- the area it works in, on the floor for as long as it works
local function mat(toy: Toy)
	Vfx.puddle(toy.at, toy.def.radius, toy.def.color, toy.def.time)
end

local function partyBeam(toy: Toy, top: Vector3)
	local a, out = math.random() * math.pi * 2, toy.def.radius * (0.4 + math.random() * 0.5)
	local color = Vfx.PARTY[math.random(1, #Vfx.PARTY)]
	local spot = toy.at + Vector3.new(math.cos(a) * out, 0, math.sin(a) * out)
	Vfx.streak("Soft", top, spot, color, 3, 0.35)
	Vfx.wave("Shine", spot, color, 2, 4, 0.35)
end

local LOOKS: { [string]: Look } = {
	GadgetGooBomb = {
		land = function(toy)
			Sound.play("GooBombSuck", toy.at)
			mat(toy)
		end,
		step = function(toy, t)
			local k = t / toy.def.time
			place(toy.prop, stand(toy) * CFrame.new(math.sin(t * 60) * 0.12 * k, 0, 0), 1 + 0.35 * k * k)
			if every(toy, t, 0.16) then -- rings run inwards
				Vfx.wave("Wave", toy.at, GOO:Lerp(WHITE, k * 0.6), Rules.Goo.Pull, 2, 0.3)
			end
		end,
		over = function(toy)
			Sound.play("GooBombBurst", toy.at)
			flash(toy, 2, toy.def.radius * 1.4)
			Vfx.explosion(toy.at, toy.def.radius, GOO)
			Vfx.splat(toy.at, GOO_DARK:Lerp(GOO, 0.45), toy.def.radius * 0.8)
			Vfx.emit("Drops", toy.at + UP * 2, GOO, 7, 8)
		end,
	},
	GadgetDecoy = {
		land = function(toy)
			Sound.play("DecoyInflate", toy.at)
			Vfx.emit("Smoke", toy.at + UP, WHITE, 5, 4)
		end,
		step = function(toy, t)
			local left = toy.def.time - t
			local wild = if left < 0.6 then 3 else 1 -- about to burst
			local wave = math.sin(t * 13) * 0.6
			local swell = if left < 0.6 then 1.24 - left * 0.4 else 1
			place(toy.prop, stand(toy) * CFrame.Angles(math.sin(t * 5 * wild) * 0.12, 0, math.sin(t * 3.7 * wild) * 0.16), 1.15 * back(t / 0.3) * swell, {
				ArmL = CFrame.Angles(0, 0, wave - 0.3),
				ArmR = CFrame.Angles(0, 0, wave + 0.3),
				Head = CFrame.Angles(math.sin(t * 7) * 0.2, 0, math.cos(t * 5) * 0.22),
			})
			if every(toy, t, 0.6) then
				Vfx.ring(toy.at, 9, toy.def.color, 0.5)
			end
		end,
		over = function(toy)
			Sound.play("DecoyPop", toy.at)
			flash(toy, 3, 14)
			Vfx.explosion(toy.at, toy.def.radius, toy.def.color)
			Vfx.confetti(toy.at, 12, 26)
		end,
	},
	GadgetBubbleTrap = {
		land = function(toy)
			Sound.play("BubbleTrap", toy.at)
			mat(toy)
			local ball = plain(Enum.PartType.Ball, toy.def.color)
			ball.Transparency = 0.72
			ball.Reflectance = 0.15
			ball.Parent = folder
			toy.ball = ball
		end,
		step = function(toy, t)
			place(toy.prop, stand(toy), 1, { Extra = CFrame.fromAxisAngle(WAND, t * 7) })
			local ball = toy.ball
			if ball then
				ball.Size = Vector3.one * (toy.def.radius * 1.7 * back(t / 0.45) * (1 + math.sin(t * 9) * 0.025) + 0.1)
				ball.CFrame = CFrame.new(toy.at + UP * (Rules.Bubble.Rise * math.min(t / Rules.Bubble.Up, 1) + 2))
			end
		end,
		over = function(toy)
			local middle = toy.at + UP * (Rules.Bubble.Rise + 2)
			Sound.play("PopRound", middle, 0.8)
			flash(toy, Rules.Bubble.Rise + 2, 16)
			Vfx.emit("Drops", middle, toy.def.color, 9, 8)
			Vfx.ring(toy.at, toy.def.radius * 1.1, toy.def.color, 0.35)
		end,
	},
	GadgetSpringBox = {
		land = function(toy)
			Vfx.emit("Smoke", toy.at + UP, WHITE, 4, 3)
		end,
		step = function(toy, _)
			local t = clock - toy.bang
			local open = if t < 0.4 then back(t / 0.14) + math.sin(t * 40) * 0.12 * (1 - t / 0.4) else math.max(1 - (t - 0.4) / 0.12, 0)
			place(toy.prop, stand(toy), 1, { Extra = CLOSED:Lerp(CFrame.identity, open) }, { Head = open })
		end,
		over = function(toy)
			Vfx.emit("Smoke", toy.at + UP * 2, toy.def.color:Lerp(WHITE, 0.5), 6, 6)
			Vfx.emit("Stars", toy.at + UP * 2, toy.def.color, 3, 5)
		end,
	},
	GadgetPartyBall = {
		land = function(toy)
			Sound.play("PartyBall", toy.at)
			mat(toy)
			local at = toy.at - ArenaView.origin
			for _, e in MonsterView.list do
				if (e.x - at.X) ^ 2 + (e.z - at.Z) ^ 2 < (toy.def.radius + 3) ^ 2 then
					e.dance = toy.born + toy.def.time + 0.3
				end
			end
		end,
		step = function(toy, t)
			local lift = UP * (3.2 * back(t / 0.35))
			place(toy.prop, stand(toy) + lift, 1.35, { Head = CFrame.Angles(0, t * 4, 0) })
			if every(toy, t, (if Vfx.calm() then 0.5 else 0.2) * (4 - Vfx.quality(toy.mine))) then
				partyBeam(toy, toy.at + lift + UP * 3.4)
			end
		end,
		over = function(toy)
			Sound.play("PopRound", toy.at, 1.2)
			flash(toy, 4, 12)
			Vfx.ring(toy.at, toy.def.radius, toy.def.color, 0.4)
			Vfx.confetti(toy.at, 16, 26)
		end,
	},
}

local function endToy(i: number, show: boolean)
	local toy = table.remove(toys, i) :: Toy
	if show then
		LOOKS[toy.def.id].over(toy)
	end
	if toy.ball then
		toy.ball:Destroy()
	end
	giveBack(toy.prop)
end

local SHUT = { Extra = CLOSED }
local HIDDEN = { Head = 0 }

local function stepToy(i: number)
	local toy = toys[i]
	local t = clock - toy.born
	if t < 0 then -- on its way
		local k = math.clamp(1 + t / FLIGHT, 0, 1)
		local at = toy.from:Lerp(toy.at, k) + UP * math.sin(k * math.pi) * 8
		local box = toy.def.id == "GadgetSpringBox"
		place(toy.prop, CFrame.new(at) * CFrame.Angles(-k * math.pi * 2, math.pi, 0), 0.45 + 0.55 * k, if box then SHUT else nil, if box then HIDDEN else nil)
		return
	end
	local look = LOOKS[toy.def.id]
	if not toy.landed then
		toy.landed = true
		look.land(toy)
	end
	if t >= toy.def.time then
		endToy(i, true)
	else
		look.step(toy, t)
	end
end

local function pop(toy: Toy)
	toy.bang = clock
	Sound.play("SpringBox", toy.at)
	flash(toy, 3, 7)
	Vfx.ring(toy.at, Rules.Spring.First, toy.def.color, 0.3)
end

-- Movement asks this: does a spring box throw these feet up?
local function pads(feet: Vector3): boolean
	local S = Rules.Spring
	for _, toy in toys do
		if toy.landed and toy.def.id == "GadgetSpringBox" then
			local gap = feet - toy.at
			if gap.X * gap.X + gap.Z * gap.Z < S.Pad * S.Pad and gap.Y > -1 and gap.Y < S.Height then
				pop(toy)
				return true
			end
		end
	end
	return false
end

-- CALLED BY THE RUN --------------------------------------------------------------------------------------------------------------------

-- `mine` = { hook, gadget } from the server
function Skills.forRun(mine: any): { hook: State.Skill?, gadget: State.Skill? }
	local gadget = mine and mine.gadget and Rules.byId[mine.gadget]
	return {
		hook = if mine and mine.hook then { title = "HOOK", left = 0, total = H.Cooldown } else nil,
		gadget = if gadget then { title = gadget.short, left = 0, total = gadget.cooldown } else nil,
	}
end

function Skills.start()
	Skills.clear()
	local f = Instance.new("Folder")
	f.Name = "Skills"
	f.Parent = workspace
	folder = f
	local arena = workspace:FindFirstChild("Arena")
	rays.FilterDescendantsInstances = if arena then { arena } else {}
	buildMarker()
end

function Skills.clear()
	if folder then
		folder:Destroy()
	end
	folder, marker, markerSeat, markerRing = nil, nil, nil, nil
	pull, impact, found = nil, nil, nil
	clock, hookAt, gadgetAt, lookAt = 0, 0, 0, 0
	table.clear(ropes)
	table.clear(toys)
	table.clear(spare)
end

function Skills.step(time: number, dt: number)
	local run = State.run
	if not folder or not run then
		return
	end
	clock = time
	stepPull(run)
	stepMarker(run, dt)
	for _, rope in ropes do
		if rope.live then
			stepRope(rope, dt)
		end
	end
	for i = #toys, 1, -1 do
		stepToy(i)
	end
	local hook, gadget = run.skills.hook, run.skills.gadget
	if hook then
		hook.left = math.max(hookAt - clock, 0)
	end
	if gadget then
		gadget.left = math.max(gadgetAt - clock, 0)
	end
end

-- server messages, by name
Skills.handlers = {
	HookUsed = function(d, run)
		if not folder then
			return
		elseif d.userId ~= player.UserId then
			throwRope(Players:GetPlayerByUserId(d.userId), spotOf(d), if d.kind == "miss" then 0 else H.Time)
			return
		end
		hookAt = clock + d.wait
		if run.skills.hook then
			run.skills.hook.total = d.wait
		end
	end,
	GadgetUsed = function(d, run)
		local def = Rules.byId[d.gadget]
		if not folder or not def then
			return
		end
		local who = Players:GetPlayerByUserId(d.userId)
		local at = ArenaView.origin + Vector3.new(d.x, d.y, d.z)
		local from = hand(who) or at
		if who == player and run.skills.gadget then
			gadgetAt = d.born - FLIGHT + d.wait
			run.skills.gadget.total = d.wait
		end
		Sound.play("GadgetThrow", from)
		table.insert(toys, {
			id = d.id,
			def = def,
			mine = who == player,
			prop = take(def.id, def.color),
			from = from,
			at = at,
			born = d.born,
			landed = false,
			tick = 0,
			bang = -10,
			ball = nil,
		})
	end,
	GadgetBang = function(d)
		for _, toy in toys do
			if toy.id == d.id then
				pop(toy)
			end
		end
	end,
	GadgetOver = function(d)
		for i = #toys, 1, -1 do
			if toys[i].id == d.id then
				endToy(i, false)
			end
		end
	end,
} :: { [string]: (any, State.Run) -> () }

function Skills.init()
	Movement.pads = pads
	Bus.on("HookPressed", pressHook)
	Bus.on("GadgetPressed", pressGadget)
end

return Skills
