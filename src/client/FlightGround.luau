--!strict
-- The real arena while a planet is under it: the flat floor bends over the round planet, then everything that stands on it
-- slides into the ground, so nothing is left to be seen when the arena goes. Landing runs the same thing backwards.
-- Only meshes that can be seen are moved, the invisible parts players stand on stay where they are.

local HubLayout = require(game:GetService("ReplicatedStorage").Shared.HubLayout)
local GroundTones = require(script.Parent.Game.GroundTones)

type Thing = {
	part: BasePart,
	rest: CFrame, -- where it stands on the flat floor
	turn: CFrame,
	x: number, -- the direction from the middle, one long
	z: number,
	out: number, -- how far from the middle
	y: number,
	deep: number, -- how far down it is out of sight
	edge: number, -- 0 stays, 1 fades out: the outer floor
}
type Tucked = { thing: Instance, home: Instance }

local FlightGround = {}

local SOFT, ROUND = 130, 205 -- the floor fades out from here to there, or the corners of a square would show
local BURIED = 3 -- how deep the tops of things end up under the floor

local things: { Thing } = {}
local parts: { BasePart } = {}
local frames: { CFrame } = {}
local tucked: { Tucked } = {}
local winds: { ParticleEmitter } = {} -- updrafts, switched off while there is no floor under them
local middle = Vector3.zero
local lastBend, lastSink, lastFade = 0, 0, 0

local function tuck(thing: Instance)
	local parent = thing.Parent
	if parent then
		table.insert(tucked, { thing = thing, home = parent })
		thing.Parent = nil
	end
end

-- half the height of a part that may stand crooked
local function halfHeight(part: BasePart): number
	local at, size = part.CFrame, part.Size
	return (math.abs(at.RightVector.Y) * size.X + math.abs(at.UpVector.Y) * size.Y + math.abs(at.LookVector.Y) * size.Z) / 2
end

local function take(part: BasePart)
	local from = part.Position - middle
	local out = math.sqrt(from.X * from.X + from.Z * from.Z)
	local flat = halfHeight(part)
	table.insert(things, {
		part = part,
		rest = part.CFrame,
		turn = part.CFrame.Rotation,
		x = if out > 0.01 then from.X / out else 1,
		z = if out > 0.01 then from.Z / out else 0,
		out = out,
		y = from.Y,
		deep = from.Y + flat + BURIED,
		edge = if from.Y + flat < 2 and part.Size.X > 20 then math.clamp((out - SOFT) / (ROUND - SOFT), 0, 1) else 0,
	})
	table.insert(parts, part)
	table.insert(frames, part.CFrame)
end

-- takes the arena over. Hands back the middle of its floor, `guess` when there is none
function FlightGround.arena(guess: Vector3): Vector3
	FlightGround.forget()
	local arena = workspace:FindFirstChild("Arena")
	local land = arena and arena:FindFirstChild("Land") :: BasePart?
	if not arena or not land then
		return guess
	end
	middle = Vector3.new(land.Position.X, guess.Y, land.Position.Z)
	tuck(land)
	local tones = arena:FindFirstChild("Tones")
	if tones then
		tuck(tones)
	end
	for _, thing in arena:GetDescendants() do
		if thing:IsA("BasePart") and thing.Transparency < 1 then
			take(thing)
		elseif thing:IsA("ParticleEmitter") and thing.Enabled then
			thing.Enabled = false
			table.insert(winds, thing)
		end
	end
	return middle
end

-- the hub's glowing sea and the blimp, everything that floats around the roof
function FlightGround.hub()
	local hub = workspace:FindFirstChild("HubLocal")
	for _, thing in if hub then hub:GetChildren() else {} do
		if thing:IsA("PVInstance") and thing:GetPivot().Position.Y < HubLayout.FLOOR - 15 then
			tuck(thing)
		end
	end
end

local function fadeEdge(fade: number)
	if fade == lastFade then
		return
	end
	lastFade = fade
	for _, thing in things do
		if thing.edge > 0 then
			thing.part.Transparency = thing.edge * fade
		end
	end
end

-- `curve`: 1 / radius of the planet, 0 is flat. `sink`: 0 everything stands, 1 only bare ground is left. `fade`: 1 the floor has a soft round edge
function FlightGround.shape(curve: number, sink: number, fade: number)
	fadeEdge(fade)
	if #things == 0 or (curve == lastBend and sink == lastSink) then
		return
	end
	lastBend, lastSink = curve, sink
	for i, thing in things do
		local angle = thing.out * curve
		local sin, cos = math.sin(angle), math.cos(angle)
		local y = thing.y - thing.deep * sink
		local out, down = thing.out, 0
		if curve > 1e-6 then
			out, down = sin / curve, (cos - 1) / curve
		end
		out += y * sin
		local at = middle + Vector3.new(thing.x * out, down + y * cos, thing.z * out)
		frames[i] = CFrame.new(at) * CFrame.fromAxisAngle(Vector3.new(thing.z, 0, -thing.x), angle) * thing.turn
	end
	workspace:BulkMoveTo(parts, frames, Enum.BulkMoveMode.FireCFrameChanged)
end

-- the arena is gone (or belongs to somebody else again)
function FlightGround.forget()
	table.clear(things)
	table.clear(parts)
	table.clear(frames)
	lastBend, lastSink, lastFade = 0, 0, 0
	for _, wind in winds do
		wind.Enabled = true
	end
	table.clear(winds)
	for _, item in tucked do
		item.thing.Parent = item.home
	end
	if #tucked > 0 then
		GroundTones.fadeIn()
	end
	table.clear(tucked)
end

-- everything back to its place
function FlightGround.restore()
	fadeEdge(0)
	for i, thing in things do
		frames[i] = thing.rest
	end
	if #things > 0 then
		workspace:BulkMoveTo(parts, frames, Enum.BulkMoveMode.FireCFrameChanged)
	end
	FlightGround.forget()
end

return FlightGround
