--!strict
-- Real light for a moment: what explodes, strikes or slams lights up the floor around it. A few PointLights that take turns,
-- fewer on slow devices, none of them with shadows. With LESS FLASHING they are half as bright and fade slowly.
-- Lights that stay (planets, bosses) are in client/Game/LevelLight, made with Glow.lamp.

local RunService = game:GetService("RunService")

local Glow = {}

local BURSTS = { 1, 2, 3 } -- at the same time, by quality
local APART = 0.12 -- seconds between two: a chain of explosions is one light, not ten
local AWAY = CFrame.new(0, 9000, 0)

type Burst = { part: Part, light: PointLight, born: number, time: number, power: number }
local bursts: { Burst } = {}
local folder = Instance.new("Folder")
folder.Name = "Glow"
local turn, lastAt = 0, 0
local quality: () -> number = function()
	return 2
end
local calm: () -> boolean = function()
	return false
end

-- a light that stays until its Brightness is 0
function Glow.lamp(name: string): (Part, PointLight)
	local part = Instance.new("Part")
	part.Name = name
	part.Anchored, part.CanCollide, part.CanTouch, part.CanQuery, part.CastShadow = true, false, false, false, false
	part.Transparency = 1
	part.Size = Vector3.one
	part.CFrame = AWAY
	local light = Instance.new("PointLight")
	light.Shadows, light.Enabled, light.Brightness = false, false, 0
	light.Parent = part
	part.Parent = folder
	return part, light
end

function Glow.burst(at: Vector3, color: Color3, range: number, power: number, time: number)
	local now = os.clock()
	if #bursts == 0 or now - lastAt < APART then
		return
	end
	lastAt = now
	turn = turn % BURSTS[quality()] + 1
	local b = bursts[turn]
	if calm() then
		power, time = power * 0.5, time * 2
	end
	b.part.CFrame = CFrame.new(at + Vector3.new(0, 7, 0)) -- a bit up, so it reaches the floor around and not one spot
	b.light.Color, b.light.Range, b.light.Brightness, b.light.Enabled = color, math.min(range, 50), power, true
	b.born, b.time, b.power = now, time, power
end

local function step()
	local now = os.clock()
	for _, b in bursts do
		if b.light.Enabled then
			local k = (now - b.born) / b.time
			if k >= 1 then
				b.light.Enabled = false
				b.part.CFrame = AWAY
			else
				b.light.Brightness = b.power * (1 - k) ^ 2
			end
		end
	end
end

-- called by client/Vfx, which knows how fast this device is
function Glow.init(getQuality: () -> number, getCalm: () -> boolean)
	quality, calm = getQuality, getCalm
	folder.Parent = workspace
	for i = 1, BURSTS[#BURSTS] do
		local part, light = Glow.lamp(`Burst{i}`)
		bursts[i] = { part = part, light = light, born = 0, time = 1, power = 0 }
	end
	RunService.PreRender:Connect(step)
end

return Glow
