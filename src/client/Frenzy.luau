--!strict
-- The kill streak on the hero: what every RAMPAGE tier adds (aura, ring on the floor, trail) and the three parts of OVERDRIVE (entry, wild
-- state, exit). It keeps client/Heat up to date, which the pops, shots, sounds and the meter read. Beats: VFX.md. The words are in client/FrenzyHud.
-- The aura is one invisible part with a few emitters that follows the hero, nothing is created while fighting.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Bus = require(script.Parent.Bus)
local Heat = require(script.Parent.Heat)
local Moments = require(script.Parent.Moments)
local Pieces = require(script.Parent.Pieces)
local State = require(script.Parent.State)
local Strokes = require(script.Parent.Strokes)
local Vfx = require(script.Parent.Vfx)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)

local Frenzy = {}

local T = GameConfig.Assets
local WHITE = Color3.new(1, 1, 1)
local BLACK = Color3.fromHex("0B0814")
local TINY = Vector3.new(0.05, 0.05, 0.05)
local V, C = Vector3.new, CFrame.new
local take, go = Pieces.take, Pieces.go
local PARKED = CFrame.new(0, 9000, 0)
local SHARE = { 0.35, 0.65, 1 } -- of the particles, by quality

local player = Players.LocalPlayer
local HIT = 0.5 -- the entry of OVERDRIVE lands this long after the message
local entering = 0 -- os.clock() of that hit: until then the hero stays as he was

local function some(count: number): number
	return Strokes.share(count, Vfx.quality())
end

local function tell(what: string, beat: string, k: number?)
	Bus.fire("Beat", { what = what, beat = beat, position = Vfx.feetOf(), mine = true, k = k })
end

---------------------------------------------------------------------------
-- the aura: index = Heat.power(), 1 to 6
---------------------------------------------------------------------------

type Aura = { drops: number, sparks: number, ring: number, spikes: number, trail: number, size: number }
local AURAS: { Aura } = {
	{ drops = 5, sparks = 0, ring = 6.5, spikes = 0, trail = 0, size = 0.9 },
	{ drops = 9, sparks = 0, ring = 7.5, spikes = 0, trail = 0.2, size = 1.1 },
	{ drops = 13, sparks = 5, ring = 8.5, spikes = 0, trail = 0.28, size = 1.3 },
	{ drops = 18, sparks = 9, ring = 9.5, spikes = 11, trail = 0.36, size = 1.5 },
	{ drops = 24, sparks = 14, ring = 10.5, spikes = 13.5, trail = 0.44, size = 1.7 },
	{ drops = 34, sparks = 22, ring = 12, spikes = 16, trail = 0.55, size = 2 },
}

local seat: Part
local drops: ParticleEmitter
local sparks: ParticleEmitter
local trail: Trail
type Plate = { part: Part, decal: Decal, size: number, turn: number }
local ring: Plate
local spikes: Plate
local shown = -1 -- the power the aura is set to
local shownShare = 0
local lastFeet = Vector3.zero

local function plainPart(name: string, parent: Instance): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.Transparency = 1
	p.CFrame = PARKED
	p.Parent = parent
	return p
end

local function plate(name: string, texture: string, parent: Instance): Plate
	local p = plainPart(name, parent)
	p.Size = V(1, 0.05, 1)
	local decal = Instance.new("Decal")
	decal.Texture = texture
	decal.Face = Enum.NormalId.Top
	decal.Transparency = 0.25
	decal.Parent = p
	return { part = p, decal = decal, size = 0, turn = 0 }
end

local function emitter(texture: string, life: NumberRange, speed: NumberRange, light: number): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Texture = texture
	e.Lifetime = life
	e.Speed = speed
	e.SpreadAngle = Vector2.new(14, 14)
	e.EmissionDirection = Enum.NormalId.Top
	e.Shape = Enum.ParticleEmitterShape.Cylinder
	e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Volume
	e.LightEmission, e.LightInfluence = light, 0
	e.Rotation = NumberRange.new(0, 360)
	e.Rate = 0
	e.Enabled = false
	e.Parent = seat
	return e
end

local function buildAura()
	local folder = Instance.new("Folder")
	folder.Name = "Frenzy"
	seat = plainPart("Aura", folder)
	seat.Size = V(4.5, 0.4, 4.5)
	drops = emitter(T.Glow, NumberRange.new(0.35, 0.6), NumberRange.new(6, 11), 0.3)
	sparks = emitter(T.Sparkle, NumberRange.new(0.3, 0.55), NumberRange.new(9, 16), 0.7)
	sparks.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1.1), NumberSequenceKeypoint.new(1, 0) })
	local a, b = Instance.new("Attachment"), Instance.new("Attachment")
	a.Position, b.Position = V(0, 1.6, 0), V(0, 3.8, 0)
	a.Parent, b.Parent = seat, seat
	trail = Instance.new("Trail")
	trail.Attachment0, trail.Attachment1 = a, b
	trail.FaceCamera = true
	trail.LightEmission, trail.LightInfluence = 0.35, 0
	trail.WidthScale = NumberSequence.new(1, 0)
	trail.Transparency = NumberSequence.new(0.25, 0.6)
	trail.MinLength = 0.4
	trail.Enabled = false
	trail.Parent = seat
	ring = plate("Ring", Strokes.pick("GooRing", T.Shockwave), folder)
	spikes = plate("Spikes", Strokes.pick("SunSpikes", T.Rays), folder)
	folder.Parent = workspace
end

local function paintAura(color: Color3)
	drops.Color = ColorSequence.new(color:Lerp(WHITE, 0.35), color)
	sparks.Color = ColorSequence.new(color:Lerp(WHITE, 0.6))
	trail.Color = ColorSequence.new(color:Lerp(WHITE, 0.3), color)
	ring.decal.Color3 = color
	spikes.decal.Color3 = color
end

local function setAura(power: number)
	local share = SHARE[Vfx.quality()]
	if power == shown and share == shownShare then
		return
	end
	shown, shownShare = power, share
	local look, aura = Heat.look(), AURAS[power]
	drops.Enabled = aura ~= nil
	sparks.Enabled = aura ~= nil and aura.sparks > 0
	trail.Enabled = aura ~= nil and aura.trail > 0
	if aura and look then
		drops.Rate, sparks.Rate = aura.drops * share, aura.sparks * share
		drops.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, aura.size), NumberSequenceKeypoint.new(1, 0) })
		trail.Lifetime = math.max(aura.trail, 0.05)
		paintAura(look.color)
	end
end

local function layPlate(p: Plate, want: number, feet: Vector3, height: number, speed: number, dt: number)
	p.size += (want - p.size) * math.min(1, dt * 9)
	if p.size < 0.3 then
		if want == 0 and p.part.Position.Y < 5000 then
			p.part.CFrame = PARKED
		end
		return
	end
	p.turn = (p.turn + speed * dt) % (math.pi * 2)
	p.part.Size = V(p.size, 0.05, p.size)
	p.part.CFrame = C(feet + V(0, height, 0)) * CFrame.Angles(0, p.turn, 0)
end

local hue = 0
local pulseAt = 0

local function stepAura(dt: number)
	local run = State.run
	local feet = Vfx.feetOf()
	local waits = os.clock() < entering
	local power = if waits then 0 else Heat.power()
	if not feet or player:GetAttribute("Down") or (run and run.down) then
		power = 0
	end
	setAura(power)
	local aura = AURAS[power]
	if not feet then -- no hero, nothing under him
		ring.size, spikes.size = 0, 0
		ring.part.CFrame, spikes.part.CFrame = PARKED, PARKED
		return
	elseif aura or ring.size > 0.3 or spikes.size > 0.3 then
		if (feet - lastFeet).Magnitude > 20 then -- put somewhere else: no line across the arena
			trail:Clear()
		end
		lastFeet = feet
		seat.CFrame = C(feet)
		local breath = if power == 6 then 1 + 0.06 * math.sin(os.clock() * 7) else 1
		-- in OVERDRIVE the ring shrinks with the time that is left
		local left = if power == 6 then 0.55 + 0.45 * Heat.fill else 1
		layPlate(ring, if aura then aura.ring * breath * left else 0, feet, 0.3, 1.2 + power * 0.35, dt)
		layPlate(spikes, if aura and Vfx.quality() > 1 then aura.spikes * breath else 0, feet, 0.22, -0.8 - power * 0.3, dt)
	end
	if power == 6 then
		hue += dt * 2.6
		local k = 0.5 + 0.5 * math.sin(hue)
		spikes.decal.Color3 = Heat.OVERDRIVE.color:Lerp(Heat.ACCENT, k)
		if os.clock() > pulseAt and not (run and run.paused) then -- a beat under the feet
			pulseAt = os.clock() + 0.55
			Vfx.ring(feet, 11, if k > 0.5 then Heat.ACCENT else Heat.OVERDRIVE.color, 0.4)
		end
	end
end

---------------------------------------------------------------------------
-- a tier up
---------------------------------------------------------------------------

local stampedTier, stampedAt = 0, 0
local SAME_AGAIN = 7 -- seconds before a tier that was lost and won again gets its stamp once more

local function tierUp(tier: number)
	local now = os.clock()
	if tier <= stampedTier and now - stampedAt < SAME_AGAIN then
		return
	end
	stampedTier, stampedAt = tier, now
	local feet, look = Vfx.feetOf(), Heat.TIERS[tier]
	if not feet or not look then
		return
	end
	Bus.fire("Stamp", { text = look.name .. "!", color = look.color, deep = look.deep, size = 52 + tier * 9, time = 0.55 + tier * 0.12, rank = tier })
	tell("Rampage", "hit", tier)
	Vfx.punch(0.012 * tier, 0.3)
	Vfx.shake(0.06 * tier, 0.2 + 0.03 * tier)
	local set = Pieces.open(feet + V(0, 0.3, 0), feet)
	Moments.play(0.9, {
		{
			at = 0,
			run = function()
				Strokes.core(set, WHITE, 4 + tier, 1.2)
				Strokes.splash(set, look.color, some(6 + tier * 3), 2, 9 + tier * 3, 1.6 + tier * 0.25, 2, 0.25)
				if tier >= 3 then
					Strokes.star(set, { WHITE, look.color, look.deep }, some(8 + tier * 2), 12 + tier * 3.5, 1.4 + tier * 0.3, 1.2, 0.18)
				end
				Vfx.emit("Rays", feet + V(0, 2, 0), look.color, 14 + tier * 4, 1)
			end,
		},
		{
			at = 0.07,
			run = function()
				Strokes.ring(set, look.color, 4, 12 + tier * 4, 0.42)
				Vfx.emit("Stars", feet + V(0, 3, 0), Heat.bright(), 3 + tier * 0.4, some(4 + tier * 2))
				if tier >= 4 then
					Strokes.ring(set, WHITE, 3, 10 + tier * 3, 0.34, 0.06)
				end
			end,
		},
	}, set)
end

---------------------------------------------------------------------------
-- OVERDRIVE
---------------------------------------------------------------------------

local function enter()
	local start = Vfx.feetOf()
	if not start then
		return
	end
	local main, accent, deep = Heat.OVERDRIVE.color, Heat.ACCENT, Heat.OVERDRIVE.deep
	local at: Vector3 = start
	local set = Pieces.open(start + V(0, 0.3, 0), start)
	entering = os.clock() + HIT
	Moments.play(
		1.9,
		{
			{
				at = 0, -- tell: one glint
				run = function()
					tell("Overdrive", "tell")
					Vfx.emit("Flare", at + V(0, 5, 0), WHITE, 11, 1)
				end,
			},
			{
				at = 0.06, -- gather: the floor goes dark, everything is drawn into the hero
				run = function()
					tell("Overdrive", "gather")
					Vfx.dim(0.85, HIT - 0.08)
					Strokes.shade(set, 34, 0.26, HIT)
					Strokes.pull(set, main, some(18), 30, 0.32, 1.7)
					Strokes.pull(set, accent, some(8), 22, 0.32, 1.2)
					local heart = take(set, "Blob", main:Lerp(WHITE, 0.7), C(0, 2.4, 0), TINY, { clear = 0.25 })
					go(heart, 0.3, nil, V(6, 5, 6), "in")
					go(heart, 0.05, nil, V(3.4, 3.4, 3.4), "both", nil, 0.33)
					go(heart, 0.02, nil, TINY, "line", nil, HIT - 0.06)
				end,
			},
			{
				at = HIT - 0.12, -- hold: nothing moves
				run = function()
					tell("Overdrive", "hold")
					Vfx.punch(0.06, 0.05, 0.09)
				end,
			},
			{
				at = HIT,
				run = function()
					tell("Overdrive", "hit")
					Bus.fire("Stamp", { text = "OVERDRIVE!", color = main, deep = deep, size = 112, time = 1.15, rank = 8 })
					Vfx.flash(main:Lerp(WHITE, 0.6), 0.6, 0.24)
					Vfx.shake(0.8, 0.6)
					Vfx.slow(0.08, 0.1)
					Strokes.core(set, WHITE, 15, 2)
					Strokes.star(set, { WHITE, main, BLACK }, some(18), 38, 3.4, 1.6, 0.32)
					Strokes.splash(set, main, some(22), 4, 32, 4, 3, 0.7)
					Strokes.cracks(set, main:Lerp(WHITE, 0.3), 30, some(8), 4, 1.3, 0.1, 0.5)
					Vfx.emit("Rays", at + V(0, 2, 0), main, 46, 1)
					Vfx.emit("Glow", at + V(0, 2, 0), main, 26, 1)
					Vfx.chunks(at, main, some(16), 1.2, 36, true)
				end,
			},
			{
				at = HIT + 0.08, -- echo, in the second colour
				run = function()
					Strokes.ring(set, main, 10, 44, 0.55)
					Strokes.ring(set, accent, 8, 34, 0.6, 0.07)
					Strokes.ring(set, WHITE, 6, 24, 0.35, 0.03)
					Strokes.dust(set, deep:Lerp(WHITE, 0.3), some(16), 8, 32, 4.5, 0.6)
					Vfx.emit("Stars", at + V(0, 3, 0), accent, 6, some(14))
				end,
			},
			{
				at = HIT + 0.3,
				run = function()
					Vfx.confetti(at, some(16), 30, true)
				end,
			},
		},
		set,
		function(handle)
			local feet = Vfx.feetOf()
			if handle.clock < HIT and feet then -- it travels with the hero until it hits
				at = feet
				Pieces.follow(set, feet + V(0, 0.3, 0), feet)
			end
		end
	)
end

-- the light runs back into the hero and goes out with a puff. No flash, no shake: the fight goes on
local function leave()
	local feet = Vfx.feetOf()
	if not feet then
		return
	end
	tell("Overdrive", "over")
	local main = Heat.OVERDRIVE.color
	local set = Pieces.open(feet + V(0, 0.3, 0), feet)
	Moments.play(0.9, {
		{
			at = 0,
			run = function()
				local plate1 =
					take(set, "Flat", main, C(0, 0.1, 0), V(26, 0.05, 26), { texture = Strokes.pick("GooRing", T.Shockwave), clear = 0.15, spin = 5 })
				go(plate1, 0.26, nil, V(3, 0.05, 3), "in")
				go(plate1, 0.02, nil, TINY, "line", nil, 0.27)
				Strokes.pull(set, main, some(8), 13, 0.24, 0.9)
			end,
		},
		{
			at = 0.3,
			run = function()
				Strokes.ring(set, WHITE, 2, 11, 0.4)
				for i = 1, some(5) do
					Vfx.emit("Smoke", feet + V(math.cos(i * 1.3) * 1.5, 2, math.sin(i * 1.3) * 1.5), WHITE, 4, 1)
				end
			end,
		},
	}, set)
end

---------------------------------------------------------------------------
-- messages
---------------------------------------------------------------------------

local ticked = 0

local function onRampage(data: any)
	local before = Heat.tier
	Heat.tier = math.clamp(math.floor(tonumber(data.tier) or 0), 0, #Heat.TIERS)
	Heat.fill = math.clamp(tonumber(data.fill) or 0, 0, 1)
	if Heat.tier > before and not Heat.over then
		tierUp(Heat.tier)
	end
end

local lasts = 8
local function onOverdrive(data: any)
	local on = data.on == true
	if on == Heat.over then
		return
	end
	Heat.over = on
	if on then
		lasts = math.max(tonumber(data.seconds) or 8, 1)
		Heat.fill, ticked = 1, 4
		enter()
	else
		entering = 0
		leave()
		-- winning a tier back right after it would drown the exit
		stampedTier, stampedAt = GameConfig.Rampage.After, os.clock()
	end
end

local function reset()
	Heat.tier, Heat.fill, Heat.over = 0, 0, false
	stampedTier, entering = 0, 0
end

local function step(dt: number)
	local run = State.run
	if Heat.over and not (run and run.paused) then
		Heat.fill = math.max(Heat.fill - dt / lasts, 0) -- the server corrects it a few times a second
		local left = math.ceil(Heat.fill * lasts)
		if left < ticked and left > 0 then
			ticked = left
			tell("Overdrive", "tick", left)
		end
	end
	stepAura(dt)
end

function Frenzy.init()
	buildAura()
	Bus.on("Rampage", onRampage)
	Bus.on("Overdrive", onOverdrive)
	for _, message in { "RunStart", "RunEnd", "RunClosed", "Flight" } do
		Bus.on(message, reset)
	end
	RunService.PreRender:Connect(step)
end

return Frenzy
