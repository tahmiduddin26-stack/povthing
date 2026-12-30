--!strict
-- Lets the own hero use hook anchors, in runs (opened by client/Game/Skills) and in the hub (client/HubSwing): finds the best one in reach,
-- lights it up (the button on the HUD pulses, there is no mark on the screen to tap by mistake), throws the rope, starts the swing or the launch, and shows speed, chain and camera. The body itself is moved by Parkour.
-- Anchors never use the hook's cooldown. Holding the button keeps the rope, letting go or jumping flies on.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local H = require(Shared.Skills).Hook
local Swings = require(Shared.Swings)
local Anchors = require(script.Parent.Anchors)
local Bus = require(script.Parent.Parent.Bus)
local CameraRig = require(script.Parent.CameraRig)
local Input = require(script.Parent.Parent.Input)
local Movement = require(script.Parent.Movement)
local Parkour = require(script.Parent.Parkour)
local Ropes = require(script.Parent.Ropes)
local Sound = require(script.Parent.Parent.Sound)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)

type Anchor = Swings.Anchor
export type Site = {
	action: string?, -- the input that is held, nil = only client/Game/Autopilot swings
	anchors: { Anchor },
	origin: Vector3,
	limit: Vector2, -- how far out a flight may end, X and Z
	solid: Instance?, -- what can be in the way of the rope
	view: Anchors.View?,
	range: number,
	zoom: number, -- how far the camera pulls out
	early: boolean, -- it does so as soon as an anchor is in reach
	grabbed: ((id: number) -> ())?,
	released: (() -> ())?,
}

local UP, WHITE = Vector3.yAxis, Color3.new(1, 1, 1)
local LOOK_EVERY = 0.08
local LINE_EVERY = 0.045
local WORDS = { Swing = "SWING", Launch = "LAUNCH" } :: { [string]: string }

local Swinger = {}
Swinger.target = nil :: Anchor? -- what the hook would take right now
Swinger.auto = nil :: boolean? -- set: this holds the rope instead of a button (client/Game/Autopilot)
Swinger.wait = nil :: number? -- a swing is in reach, but it comes back only after so many seconds: the last one was held too long

local site: Site? = nil
local time = 0
local lookAt, lineAt = 0, 0
local pending: { at: number, anchor: Anchor }? = nil -- the hook is on its way
local on: Anchor? = nil
local rest: number? = nil -- the last anchor does not take the hook again at once
local restUntil = 0
local tiredUntil = 0 -- no swings before that, launches still work
local flyUntil = 0 -- speed lines after a launch
local rays = RaycastParams.new()
rays.FilterType = Enum.RaycastFilterType.Include

local counter: BillboardGui? = nil
local counterText: TextLabel? = nil
local counterUntil = 0

-- SIGNS ---------------------------------------------------------------------------------------------------------------------

local function billboard(name: string, size: UDim2): BillboardGui
	local gui = Instance.new("BillboardGui")
	gui.Name = name
	gui.Size = size
	gui.AlwaysOnTop = true
	gui.LightInfluence = 0
	gui.ResetOnSpawn = false
	gui.Enabled = false
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	return gui
end

-- made once, used in the hub and in every run
local function buildSigns()
	if counter then
		return
	end
	local count = billboard("SwingChain", UDim2.fromOffset(200, 50))
	count.StudsOffsetWorldSpace = Vector3.new(0, 6.5, 0)
	counterText = UI.label({ TextSize = 38, Role = "title", Stroke = 4, Fit = false, Color = Color3.fromHex("FFD23F"), Parent = count })
	counter = count
end

-- the number over the hero. coins > 0: this one paid
function Swinger.chain(count: number, coins: number)
	local gui, text = counter, counterText
	if not gui or not text then
		return
	elseif count < 2 then
		counterUntil = math.min(counterUntil, time)
		return
	end
	local character = Players.LocalPlayer.Character
	gui.Adornee = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	text.Text = `SWING x{count}`
	gui.Enabled = true
	counterUntil = time + Swings.Chain.Keep
	UI.pop(text, 1.35)
	Bus.fire("SwingChain", count)
	if coins > 0 then
		UI.toast(`SWING CHAIN x{count}! +{coins} COINS`, "good")
		Sound.play("Milestone")
		local feet = Movement.position
		Vfx.emit("Stars", feet + UP * 3, Color3.fromHex("FFD23F"), 4, 8)
		Vfx.ring(feet, 12, Color3.fromHex("FFD23F"), 0.4)
	end
end

-- AIMING ----------------------------------------------------------------------------------------------------------------------

local function worldOf(s: Site, a: Anchor): Vector3
	return s.origin + Vector3.new(a.x, a.y, a.z)
end

local function ofKind(s: Site, kind: string): { Anchor }
	local list = {}
	for _, a in s.anchors do
		if a.kind == kind then
			table.insert(list, a)
		end
	end
	return list
end

local function look(s: Site, kind: string?): Anchor?
	local at = Movement.position - s.origin
	local flying = Movement.flying()
	local way = if flying then Movement.bearing() else Movement.heading()
	local from = Movement.position + UP * 3.5
	return Swings.find(
		at.X,
		at.Y,
		at.Z,
		way.X,
		way.Z,
		if flying then Swings.AirCone else Swings.Cone,
		s.range,
		if kind then ofKind(s, kind) else s.anchors,
		if time < restUntil then rest else nil,
		function(x, y, z)
			return workspace:Raycast(from, s.origin + Vector3.new(x, y, z) - from, rays) == nil
		end
	)
end

-- what the hook may take now, and whether a swing in reach has to wait
local function choose(s: Site): (Anchor?, boolean)
	if time >= tiredUntil then
		return look(s), false
	end
	local a = look(s, "Launch")
	return a, a == nil and look(s, "Swing") ~= nil
end

-- "SWING", "LAUNCH" or nil: what the button would do
function Swinger.word(): string?
	local a = on or Swinger.target
	return if a then WORDS[a.kind] else nil
end

function Swinger.busy(): boolean
	return on ~= nil
end

-- USING IT ---------------------------------------------------------------------------------------------------------------------

-- the button went down. True = an anchor takes the hook
function Swinger.press(): boolean
	local s = site
	if not s then
		return false
	elseif on then
		return true
	end
	local a, waits = choose(s) -- the mark may be a moment old
	if waits then
		UI.sound("Error")
		return true
	elseif not a then
		return false
	end
	Swinger.wait = nil
	on, pending = a, { at = time + H.Out, anchor = a }
	Swinger.target = nil
	local at = worldOf(s, a)
	if not Parkour.locked then
		Parkour.trick("HookThrow", Movement.bearing(at))
	end
	Ropes.throw(Players.LocalPlayer, function()
		return at
	end, math.huge)
	if s.grabbed then
		s.grabbed(a.id)
	end
	Bus.fire("HookThrown")
	Bus.fire("SwingStarted")
	return true
end

local function finish(s: Site)
	local a = on
	if not a then
		return
	end
	on, pending = nil, nil
	rest, restUntil = a.id, time + Swings.Rest
	flyUntil = time + 0.6
	if a.kind == "Swing" and Parkour.slipped then
		Parkour.slipped = false
		tiredUntil = time + Swings.Swing.Tired
	end
	lookAt = 0
	Ropes.free(Players.LocalPlayer)
	if s.released then
		s.released()
	end
end

local function grab(s: Site, a: Anchor)
	local at = worldOf(s, a)
	local function aim(feet: Vector3, velocity: Vector3): Vector3
		return Swings.inside(feet - s.origin, velocity, GameConfig.Player.Gravity, s.limit.X, s.limit.Y)
	end
	local started
	if a.kind == "Launch" then
		started = Movement.launch(at, aim)
		Sound.play("HookYank", Movement.position)
	else
		started = Movement.swing(at, a.rope, function()
			local auto = Swinger.auto
			if auto ~= nil then
				return auto
			end
			return s.action ~= nil and Input.held(s.action)
		end, aim)
		Sound.play("Swing", Movement.position)
	end
	Vfx.emit("Smoke", Movement.position, WHITE, 3, 3)
	if not started then
		finish(s)
	end
end

-- the wind: streaks that rush past the hero
local function lines(dt: number)
	lineAt -= dt
	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not root or lineAt > 0 or Vfx.calm() then
		return
	end
	local v = root.AssemblyLinearVelocity
	local speed = v.Magnitude
	if speed < Swings.Lines then
		return
	end
	lineAt = LINE_EVERY * (4 - Vfx.quality(true))
	local way = v / speed
	local side = way:Cross(UP)
	side = if side.Magnitude > 0.05 then side.Unit else Vector3.xAxis
	local angle = math.random() * math.pi * 2
	local out = (side * math.cos(angle) + side:Cross(way) * math.sin(angle)) * (2.2 + math.random() * 3)
	local from = root.Position + out + way * 4
	Vfx.streak("Soft", from, from - way * (5 + speed * 0.12), WHITE, 0.7, 0.2)
end

-- CALLED BY THE HUB AND THE RUN ------------------------------------------------------------------------------------------------

function Swinger.open(s: Site)
	Swinger.close()
	buildSigns()
	site = s
	time, lookAt, restUntil, tiredUntil, flyUntil, counterUntil = 0, 0, 0, 0, 0, 0
	rest = nil
	rays.FilterDescendantsInstances = if s.solid then { s.solid } else {}
end

function Swinger.close()
	site, on, pending, Swinger.target, Swinger.wait = nil, nil, nil, nil, nil
	Swinger.auto = nil
	CameraRig.setPull(1)
	if counter then
		counter.Enabled = false
	end
end

function Swinger.isAt(s: Site): boolean
	return site == s
end

-- `free` = the hero may use an anchor right now
function Swinger.step(dt: number, free: boolean)
	local s = site
	if not s then
		return
	end
	time += dt
	local p, hanging = pending, Parkour.locked == "Swing" or Parkour.locked == "Launch"
	if p and time >= p.at then
		pending = nil
		if free then
			grab(s, p.anchor)
		else
			finish(s)
		end
	elseif on and not p and not hanging then
		finish(s) -- let go, jumped, slammed or bumped into something
	end
	if on or not free then
		Swinger.target, Swinger.wait = nil, nil
	elseif time >= lookAt then
		lookAt = time + LOOK_EVERY
		local a, waits = choose(s)
		Swinger.target, Swinger.wait = a, if waits then tiredUntil - time else nil
	end
	local shown = on or Swinger.target
	if s.view then
		Anchors.veil(s.view, workspace.CurrentCamera.CFrame.Position, CameraRig.subjects(), dt)
		Anchors.face(s.view, CameraRig.yaw)
		Anchors.step(s.view, if shown then shown.id else nil, dt)
	end
	local fast = on ~= nil or time < flyUntil
	CameraRig.setPull(if fast or (s.early and Swinger.target ~= nil) then s.zoom else 1)
	if fast then
		lines(dt)
	end
	if counter and counter.Enabled and on == nil and time > counterUntil then
		counter.Enabled = false
	end
end

return Swinger
