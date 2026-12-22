--!strict
-- The bought trails behind everybody who wears one (player attribute Trail, set by the server): one ribbon and one emitter each.
-- They only show while somebody runs or dashes. Looks and numbers are in shared/Extras.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Bus = require(script.Parent.Bus)
local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Vfx = require(script.Parent.Vfx)

type Tail = { id: string, root: BasePart, things: { Instance }, trail: Trail, bits: ParticleEmitter, bitsPerSecond: number, last: Vector3 }

local assets = GameConfig.Assets :: { [string]: string }
local BIT_SPREAD = Vector2.new(35, 35)
local SMOOTH = 0.12 -- seconds the speed is averaged over: positions of others come in steps

local Trails = {}

local tails: { [Player]: Tail } = {}
local speeds: { [Player]: number } = {}
local flying = false -- between two planets the real characters are parked

local function gradient(colors: { Color3 }): ColorSequence
	local points = {}
	for i, color in colors do
		points[i] = ColorSequenceKeypoint.new((i - 1) / (#colors - 1), color)
	end
	return ColorSequence.new(points)
end

local function drop(player: Player)
	local tail = tails[player]
	if tail then
		tails[player], speeds[player] = nil, nil
		for _, thing in tail.things do
			thing:Destroy()
		end
	end
end

local function build(player: Player, style: Extras.Style, root: BasePart)
	local width = style.width or 1.5
	local top, bottom = Instance.new("Attachment"), Instance.new("Attachment")
	top.Name, bottom.Name = "TrailTop", "TrailBottom"
	top.Position, bottom.Position = Vector3.new(0, width / 2 - 0.6, 0), Vector3.new(0, -width / 2 - 0.6, 0)
	top.Parent, bottom.Parent = root, root

	local trail = Instance.new("Trail")
	trail.Attachment0, trail.Attachment1 = top, bottom
	trail.Color = gradient(style.colors)
	trail.Transparency = NumberSequence.new(0.1, 1)
	trail.WidthScale = NumberSequence.new(1, 0.15)
	trail.Lifetime = style.life or 0.5
	trail.LightEmission, trail.LightInfluence = 0.25, 0
	trail.FaceCamera = true
	trail.Enabled = false
	trail.Parent = root

	local size = style.bitSize or 1
	local bits = Instance.new("ParticleEmitter")
	bits.Texture = assets[style.texture]
	bits.Color = gradient(style.colors)
	bits.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, size * 0.7),
		NumberSequenceKeypoint.new(0.4, size),
		NumberSequenceKeypoint.new(1, 0),
	})
	bits.Lifetime = NumberRange.new(0.45, 0.75)
	bits.Speed = NumberRange.new(1, 3)
	bits.SpreadAngle = BIT_SPREAD
	bits.Rotation = NumberRange.new(-30, 30)
	bits.RotSpeed = NumberRange.new(-90, 90)
	bits.Acceleration = Vector3.new(0, -(style.fall or 0), 0)
	bits.LightEmission, bits.LightInfluence = 0.3, 0
	bits.Rate = 0
	bits.Enabled = false
	bits.Parent = bottom

	tails[player] = {
		id = style.id,
		root = root,
		things = { trail, bits, top, bottom },
		trail = trail,
		bits = bits,
		bitsPerSecond = style.bits or 8,
		last = root.Position,
	}
	speeds[player] = 0
end

local function show(tail: Tail, on: boolean)
	if tail.trail.Enabled ~= on then
		tail.trail.Enabled = on
		tail.bits.Enabled = on
	end
end

local function step(player: Player, tail: Tail, dt: number)
	local at = tail.root.Position
	local moved = at - tail.last
	tail.last = at
	if flying or moved.Magnitude > Extras.TRAIL_JUMP then
		tail.trail:Clear()
		show(tail, false)
		speeds[player] = 0
		return
	end
	local speed = speeds[player]
	speed += (moved.Magnitude / math.max(dt, 0.001) - speed) * math.min(dt / SMOOTH, 1)
	speeds[player] = speed
	local dashing = speed > Extras.TRAIL_DASH
	show(tail, speed > Extras.TRAIL_FROM and player:GetAttribute("Down") ~= true)
	-- the phone in trouble keeps the ribbons and draws only its own bits
	local quality = Vfx.quality(player == Players.LocalPlayer)
	local rate = tail.bitsPerSecond * quality / 3 * (if dashing then Extras.TRAIL_DASH_BITS else 1)
	if tail.bits.Rate ~= rate then
		tail.bits.Rate = rate
	end
end

function Trails.init()
	Bus.on("Flight", function()
		flying = true
	end)
	Bus.on("FlightEnd", function()
		flying = false
	end)
	Players.PlayerRemoving:Connect(drop)
	RunService.Heartbeat:Connect(function(dt)
		for _, player in Players:GetPlayers() do
			local id = player:GetAttribute("Trail")
			local style = if type(id) == "string" then Extras.styleById[id] else nil
			local character = player.Character
			local root = style and character and character:FindFirstChild("HumanoidRootPart")
			local tail = tails[player]
			if tail and (tail.id ~= id or tail.root ~= root) then
				drop(player)
				tail = nil
			end
			if style and root and root:IsA("BasePart") then
				if tail then
					step(player, tail, dt)
				else
					build(player, style, root)
				end
			end
		end
	end)
end

return Trails
