--!strict
-- The light of the hub: a slow day that is the same for everybody on the server. Afternoon, sunset, a short evening, and back.
-- In the evening the street lamps, the stands, the party pads and the portal glow. It never gets really dark: signs and vendors stay easy to find.
-- client/Hub calls step() while nobody flies: flights and runs have a light of their own (client/Flight, Game/LevelLight) and it eases out of theirs.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local HubLayout = require(ReplicatedStorage.Shared.HubLayout)
local Glow = require(script.Parent.Glow)
local Vfx = require(script.Parent.Vfx)

local HubLight = {}

local hex = Color3.fromHex
local DAY = 300 -- seconds for all of it. The attribute HubTime (0..1) on Lighting stops it, for tests
local EASE = 1.2 -- per second

type Sky = { at: number, clock: number, bright: number, ambient: Color3, outdoor: Color3, air: Color3, lamps: number }
-- at = share of the day. More of it is bright than dark
local SKIES: { Sky } = {
	{ at = 0, clock = 13.4, bright = 1.9, ambient = hex("A8A29C"), outdoor = hex("CCC6BE"), air = hex("9FC4FF"), lamps = 0 },
	{ at = 0.35, clock = 15.4, bright = 1.95, ambient = hex("AEA294"), outdoor = hex("D2C4B0"), air = hex("B4C8F0"), lamps = 0 },
	{ at = 0.52, clock = 17.1, bright = 1.8, ambient = hex("B08C80"), outdoor = hex("D0A48C"), air = hex("FFB48A"), lamps = 0.5 },
	{ at = 0.62, clock = 17.8, bright = 1.2, ambient = hex("8C78A4"), outdoor = hex("9C88BC"), air = hex("D88CC0"), lamps = 1 },
	{ at = 0.8, clock = 17.8, bright = 1.2, ambient = hex("8C78A4"), outdoor = hex("9C88BC"), air = hex("D88CC0"), lamps = 1 },
	{ at = 1, clock = 13.4, bright = 1.9, ambient = hex("A8A29C"), outdoor = hex("CCC6BE"), air = hex("9FC4FF"), lamps = 0 },
}

local LAMP = hex("FFC878")
local PORTAL, PARTY = hex("FFA63C"), hex("FF5CC0")
local STANDS = {
	Rewards = hex("FFC23C"),
	Store = hex("FF6A5A"),
	Heroes = hex("5AB4FF"),
	Weapons = hex("FF8A3C"),
	Perks = hex("6AF0C8"),
	Pass = hex("B48CFF"),
	Index = hex("FF8CC8"),
} :: { [string]: Color3 }

type Spot = { light: PointLight, power: number, wave: number, always: number, least: number }
local spots: { Spot } = {}
local now: Sky? = nil

-- always = the share that shines by day too, least = the quality that has it
local function spot(name: string, at: Vector3, color: Color3, range: number, power: number, always: number, wave: number, least: number)
	local part, light = Glow.lamp(name)
	part.CFrame = CFrame.new(at)
	light.Color, light.Range = color, range
	table.insert(spots, { light = light, power = power, wave = wave, always = always, least = least })
end

local function skyAt(share: number): Sky
	for i = 2, #SKIES do
		local a, b = SKIES[i - 1], SKIES[i]
		if share <= b.at then
			local k = (share - a.at) / (b.at - a.at)
			k = k * k * (3 - 2 * k)
			return {
				at = share,
				clock = a.clock + (b.clock - a.clock) * k,
				bright = a.bright + (b.bright - a.bright) * k,
				ambient = a.ambient:Lerp(b.ambient, k),
				outdoor = a.outdoor:Lerp(b.outdoor, k),
				air = a.air:Lerp(b.air, k),
				lamps = a.lamps + (b.lamps - a.lamps) * k,
			}
		end
	end
	return SKIES[1]
end

function HubLight.step(dt: number)
	local want = skyAt(((Lighting:GetAttribute("HubTime") :: number?) or Workspace:GetServerTimeNow() / DAY) % 1)
	local air = Lighting:FindFirstChildOfClass("Atmosphere")
	local last: Sky = now
		or {
			at = 0,
			clock = Lighting.ClockTime,
			bright = Lighting.Brightness,
			ambient = Lighting.Ambient,
			outdoor = Lighting.OutdoorAmbient,
			air = if air then air.Color else want.air,
			lamps = 0,
		}
	local k = 1 - math.exp(-EASE * dt)
	local sky: Sky = {
		at = want.at,
		clock = last.clock + (want.clock - last.clock) * k,
		bright = last.bright + (want.bright - last.bright) * k,
		ambient = last.ambient:Lerp(want.ambient, k),
		outdoor = last.outdoor:Lerp(want.outdoor, k),
		air = last.air:Lerp(want.air, k),
		lamps = last.lamps + (want.lamps - last.lamps) * k,
	}
	now = sky
	if math.abs(Lighting.ClockTime - sky.clock) > 0.008 then
		Lighting.ClockTime = sky.clock
	end
	Lighting.Brightness = sky.bright
	Lighting.Ambient, Lighting.OutdoorAmbient = sky.ambient, sky.outdoor
	if air then
		air.Color = sky.air
	end
	local time, quality, still = os.clock(), Vfx.quality(), Vfx.calm()
	for _, s in spots do
		local power = if quality >= s.least then s.power * math.max(sky.lamps, s.always) else 0
		if s.wave > 0 and not still then
			power *= 1 + s.wave * math.sin(time * 2)
		end
		s.light.Brightness = power
		s.light.Enabled = power > 0.03
	end
end

-- somebody else has the light now
function HubLight.stop()
	if now then
		now = nil
		for _, s in spots do
			s.light.Enabled = false
		end
	end
end

function HubLight.init()
	local floor = HubLayout.FLOOR
	for i, item in HubLayout.props do
		if item.model == "HubLamp" then
			spot(`Lamp{i}`, Vector3.new(item.x, floor + 9.5, item.z), LAMP, 26, 1.6, 0, 0, 1)
		end
	end
	for _, shop in HubLayout.shops do
		local at = HubLayout.cframe(shop.x, shop.z, shop.yaw) * HubLayout.STAND
		spot(shop.menu, at + Vector3.new(0, 7, 0), STANDS[shop.menu], 20, 1.2, 0, 0.1, 2)
	end
	for i, pad in HubLayout.pads do
		spot(`Pad{i}`, Vector3.new(pad.x, floor + 7, pad.z), PARTY, 18, 1, 0, 0.2, 2)
	end
	local portal = HubLayout.portal
	spot("Portal", Vector3.new(portal.x, floor + 6, portal.z + 9), PORTAL, 24, 1.6, 0.35, 0.25, 1)
end

return HubLight
