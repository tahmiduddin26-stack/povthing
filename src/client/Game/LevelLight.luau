--!strict
-- The light of a level. It moves with the fight: the sun travels while a sector is cleared, a surge turns it warm, the final monster
-- brings dusk, an open gate gold. On top every planet has lights of its own (LOOKS), and the boss and the gate carry one.
-- set() is the plain light of a place, at once: flights and films start and end with it. step() moves on from there, only in runs.
-- Everybody has to see every monster at any time: nothing here gets darker than DARKEST.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Sectors = require(Shared.Sectors)
local Worlds = require(Shared.Worlds)
local Bus = require(script.Parent.Parent.Bus)
local Glow = require(script.Parent.Parent.Glow)
local State = require(script.Parent.Parent.State)
local Vfx = require(script.Parent.Parent.Vfx)
local CameraRig = require(script.Parent.CameraRig)
local Gates = require(script.Parent.Gates)
local Movement = require(script.Parent.Movement)

local LevelLight = {}

local hex = Color3.fromHex
local WHITE = Color3.new(1, 1, 1)
local WARM, GOLD = hex("FF9A5A"), hex("FFD98A")

-- hours from the start to the end of a sector: another time of day in every part of a planet. The sun stands behind the camera
local HOURS = { { 13.2, 14.9 }, { 14.8, 16.2 }, { 11.4, 13.2 }, { 15.4, 16.6 }, { 15.2, 16.9 } }
local BRIGHT = 1.9
local DARKEST = 0.36 -- the brightest channel of the light in the shadows
local BLEND = 1.3 -- per second

type Mood = { clock: number, bright: number, ambient: Color3, outdoor: Color3 }
local base: Mood = { clock = 13.2, bright = BRIGHT, ambient = hex("A8A29C"), outdoor = hex("CCC6BE") }
local now: Mood = table.clone(base)
local worldColor = WHITE

-- THE LIGHTS OF THE PLANETS -------------------------------------------------------------------------------------------
-- They wander round my hero and only tint the floor: with much more power white monsters burn out. path: how they move, dim: how much of the daylight goes, so they show

type Look = { colors: { Color3 }, path: "circle" | "drift", speed: number, power: number, range: number, beat: number, flicker: number, dim: number }
local LOOKS: { [string]: Look } = {
	disco = {
		colors = { hex("FF3FC8"), hex("36E8FF"), hex("FFE04A"), hex("8A5CFF") },
		path = "circle",
		speed = 0.55,
		power = 1.3,
		range = 36,
		beat = 2,
		flicker = 0,
		dim = 0.24,
	},
	embers = {
		colors = { hex("FF6A1E"), hex("FF9A2E"), hex("FF4A1E"), hex("FFB04A") },
		path = "drift",
		speed = 0.12,
		power = 1.4,
		range = 36,
		beat = 0,
		flicker = 0.35,
		dim = 0.24,
	},
	water = {
		colors = { hex("4AF0E0"), hex("3CA8FF"), hex("8CFFE8"), hex("4AD0FF") },
		path = "drift",
		speed = 0.3,
		power = 1,
		range = 38,
		beat = 0,
		flicker = 0.18,
		dim = 0.14,
	},
	aurora = {
		colors = { hex("5CFFB0"), hex("8A7CFF"), hex("4AD8FF"), hex("D07CFF") },
		path = "drift",
		speed = 0.2,
		power = 1.1,
		range = 40,
		beat = 6,
		flicker = 0,
		dim = 0.18,
	},
	spooky = {
		colors = { hex("9BFF4A"), hex("B45CFF"), hex("FF9A3C"), hex("6AE8C0") },
		path = "drift",
		speed = 0.22,
		power = 1.1,
		range = 34,
		beat = 0,
		flicker = 0.25,
		dim = 0.24,
	},
}
local LOOK_OF = {
	Neon = "disco",
	Arcade = "disco",
	Music = "disco",
	Carnival = "disco",
	Molten = "embers",
	Forge = "embers",
	Lagoon = "water",
	Reef = "water",
	Sunken = "water",
	Wreck = "water",
	Docks = "aurora",
	Glacier = "aurora",
	Station = "aurora",
	Cosmos = "aurora",
	Jungle = "aurora",
	Shroom = "spooky",
	Hollow = "spooky",
	Swamp = "spooky",
	Lab = "spooky",
	Topsy = "spooky",
} :: { [string]: string } -- the others are sunny
local HANG = 18 -- studs over the floor: lower ones burn whoever walks under them white
local LAMPS = { 1, 3, 4 } -- by quality

type Lamp = { part: Part, light: PointLight, shown: number }
local lamps: { Lamp } = {}
local bossLamp: Lamp, gateLamp: Lamp
local look: Look? = nil
local centre = Vector3.zero
local time = 0

local function newLamp(name: string): Lamp
	local part, light = Glow.lamp(name)
	return { part = part, light = light, shown = 0 }
end

-- goes on and off softly
local function shine(l: Lamp, dt: number, at: Vector3?, color: Color3, range: number, power: number)
	l.shown += ((if at then power else 0) - l.shown) * (1 - math.exp(-4 * dt))
	local on = l.shown > 0.03
	l.light.Enabled = on
	if at then
		l.part.CFrame = CFrame.new(at)
		l.light.Color, l.light.Range = color, range
	end
	if on then
		l.light.Brightness = l.shown
	end
end

local function off()
	for _, l in lamps do
		l.shown, l.light.Enabled = 0, false
	end
	for _, l in { bossLamp, gateLamp } do
		l.shown, l.light.Enabled = 0, false
	end
end

local function stepLamps(dt: number, hero: Vector3)
	centre = if (hero - centre).Magnitude > 60 then hero else centre + (hero - centre) * (1 - math.exp(-0.7 * dt)) -- a new arena is far away
	local l = look
	local many = if l then LAMPS[Vfx.quality()] else 0
	local still = Vfx.calm()
	for i, lamp in lamps do
		if not l or i > many then
			shine(lamp, dt, nil, WHITE, 0, 0)
			continue
		end
		local a = time * l.speed + i * math.pi * 2 / #lamps
		local at = if l.path == "circle"
			then Vector3.new(math.cos(a) * 24, 0, math.sin(a) * 17)
			else Vector3.new(math.cos(a) * (27 + 5 * math.sin(time * 0.31 + i)), 0, math.sin(a) * (20 + 4 * math.cos(time * 0.23 + i * 2)))
		local color, power = l.colors[(i - 1) % #l.colors + 1], l.power
		if l.beat > 0 then -- the colours go round, gliding from one to the next
			local step = time / l.beat + i
			color = l.colors[math.floor(step) % #l.colors + 1]:Lerp(l.colors[(math.floor(step) + 1) % #l.colors + 1], math.clamp((step % 1 - 0.6) / 0.4, 0, 1))
		end
		if l.flicker > 0 and not still then
			power *= 1 + l.flicker * math.noise(time * 2.2, i * 7.3) * 2
		end
		shine(lamp, dt, centre + at + Vector3.new(0, HANG, 0), color, l.range, power)
	end
end

-- THE DAYLIGHT --------------------------------------------------------------------------------------------------------

local function mix(a: number, b: number, k: number): number
	return a + (b - a) * k
end

local function dimmed(color: Color3, share: number): Color3
	local most = math.max(color.R, color.G, color.B, 0.01)
	local k = math.max(1 - share, math.min(DARKEST / most, 1))
	return Color3.new(color.R * k, color.G * k, color.B * k)
end

local function apply()
	if math.abs(Lighting.ClockTime - now.clock) > 0.008 then
		Lighting.ClockTime = now.clock
	end
	Lighting.Brightness = now.bright
	Lighting.Ambient, Lighting.OutdoorAmbient = now.ambient, now.outdoor
end

-- the plain light of a place, nil = the hub
function LevelLight.set(world: Worlds.World?, sector: number?)
	local air = Lighting:FindFirstChildOfClass("Atmosphere") or Instance.new("Atmosphere")
	air.Parent = Lighting
	local name = if world then LOOK_OF[world.id] else nil
	look = if name then LOOKS[name] else nil
	worldColor = if world then world.color else WHITE
	local dim = if look then look.dim else 0
	base = {
		clock = (HOURS[sector or 1] or HOURS[1])[1],
		bright = BRIGHT * (1 - dim),
		ambient = dimmed(if world then world.sky.ambient else hex("A8A29C"), dim),
		outdoor = dimmed(if world then world.sky.outdoor else hex("CCC6BE"), dim),
	}
	now = table.clone(base)
	if bossLamp then
		off()
	end
	centre = Movement.position
	Lighting.ClockTime = now.clock
	apply()
	Lighting.GeographicLatitude = 58 -- the sun stands behind the camera, so floors never glare
	Lighting.EnvironmentSpecularScale = 0.2
	air.Density = 0.08 -- more washes the colours out from this far up
	air.Color = if world then world.color:Lerp(WHITE, 0.45) else hex("9FC4FF")
	air.Decay = if world then world.sky.ground:Lerp(world.color, 0.5) else hex("9FC4FF")
	air.Haze = 0.6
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

-- every frame of a run
function LevelLight.step(dt: number, run: State.Run)
	time += dt
	local hours = HOURS[run.sector] or HOURS[1]
	local boss = run.boss
	local final = boss ~= nil and run.sector == Sectors.COUNT
	local done = 0
	if final and boss then
		done = 1 - boss.hp
	elseif run.gate then
		done = 1
	elseif run.left and run.need then
		done = 1 - run.left / math.max(run.need, 1)
	end
	local clock = mix(hours[1], hours[2], math.clamp(done, 0, 1))
	local bright, ambient, outdoor = base.bright, base.ambient, base.outdoor
	if final then
		local tone = worldColor:Lerp(hex("6A5CC8"), 0.5)
		bright *= 0.62
		ambient, outdoor = dimmed(ambient, 0.4):Lerp(tone, 0.16), dimmed(outdoor, 0.42):Lerp(tone, 0.16)
	elseif run.gate then
		bright *= 1.08
		ambient, outdoor = ambient:Lerp(GOLD, 0.18), outdoor:Lerp(GOLD, 0.25)
	elseif run.surge == "on" then
		bright *= 0.85
		ambient, outdoor = dimmed(ambient, 0.12):Lerp(WARM, 0.2), dimmed(outdoor, 0.12):Lerp(WARM, 0.26)
	end
	local k = 1 - math.exp(-BLEND * dt)
	now.clock, now.bright = mix(now.clock, clock, k), mix(now.bright, bright, k)
	now.ambient, now.outdoor = now.ambient:Lerp(ambient, k), now.outdoor:Lerp(outdoor, k)
	apply()

	local hero = Movement.position
	stepLamps(dt, hero)
	local bossAt = CameraRig.boss()
	local phase = if boss then boss.phase else 1
	shine(
		bossLamp,
		dt,
		if bossAt then bossAt + Vector3.new(0, 20, 0) else nil,
		worldColor:Lerp(hex("FF5A3C"), math.min(0.25 * phase, 0.75)),
		46,
		0.8 + 0.3 * phase
	)
	local gate = if run.gate and Gates.at then Gates.at.Position + Vector3.new(0, 15, 0) else nil
	shine(gateLamp, dt, gate, GOLD, 40, 0.3) -- it hangs between the two gates: with more the white ones burn out
end

function LevelLight.init()
	for i = 1, LAMPS[#LAMPS] do
		lamps[i] = newLamp(`Planet{i}`)
	end
	bossLamp, gateLamp = newLamp("Boss"), newLamp("Gate")
	LevelLight.set(nil)
	Bus.on("Flight", off)
end

return LevelLight
