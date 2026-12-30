--!strict
-- Depth for the ground: every planet keeps its own colour, but in several tones of it. Three see-through shapes lie over the tiles:
-- wide patches of a deeper shade, wandering ways of a sunlit one, and patches that lean towards the planet's second colour.
-- The middle of each has a further shade of its own, so there are six tones besides the floor's.
-- They are turned and mixed differently in every sector. Made by assets/blender/ground.py.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")
local Shared = ReplicatedStorage.Shared
local GroundColors = require(Shared.GroundColors)
local Models = require(Shared.Models)
local Rigs = require(Shared.Rigs)

local Vfx = require(script.Parent.Parent.Vfx)

local GroundTones = {}

local HIGH = 0.03 -- over the tiles, under every ring, shadow and warning (those start at 0.1)
local SHIFT = 25
-- All of them reach far down, so that their middles are deep below the ground: a see-through part is drawn by the distance to its middle.
-- Each one is this much shorter than the one it lies on. With their middles at the same place they swapped places whenever the camera
-- turned, and the ground flickered
local SHORTER = 120
local FADE = 0.8

-- how strong the shade, the light and the second colour are, sector by sector. Twice as strong in the middle of a patch
local MIX = {
	{ 0.34, 0.3, 0.3 },
	{ 0.28, 0.24, 0.42 },
	{ 0.42, 0.26, 0.3 },
	{ 0.26, 0.36, 0.38 },
	{ 0.45, 0.24, 0.34 },
}

local shown: { [BasePart]: number } = {}

local function lay(
	model: string,
	color: Color3,
	middle: Color3,
	strength: number,
	turn: number,
	shift: Vector3,
	layer: number,
	origin: CFrame,
	parent: Instance,
	narrow: Vector3
)
	local rig = Rigs.models[model]
	if not rig then
		return
	end
	local at = origin * CFrame.new(shift.X, HIGH, shift.Z) * CFrame.Angles(0, turn * math.pi / 2, 0)
	for piece, data in rig.pieces do
		local part = Models.piece(model, piece)
		part.Name = "Tone"
		part.CastShadow = false
		part.Color = if piece == "Extra" then middle else color
		part.Transparency = 1 - strength
		local rank = layer * 2 + (if piece == "Extra" then 1 else 0)
		local tall = data.size.Y - rank * SHORTER
		part.Size = Vector3.new(data.size.X * narrow.X, tall, data.size.Z * narrow.Z)
		part.CFrame = at * CFrame.new(data.center.X * narrow.X, rank * 0.014 - tall / 2, data.center.Z * narrow.Z)
		part.Parent = parent
		shown[part] = 1 - strength
	end
end

function GroundTones.build(worldIndex: number, area: number, origin: CFrame, parent: Instance, scale: number)
	local narrow = Vector3.new(scale, 1, scale) -- a boss arena is smaller
	table.clear(shown)
	local tones = GroundColors.tones(worldIndex)
	local mix = MIX[(area - 1) % #MIX + 1]
	local random = Random.new(worldIndex * 31 + area)
	local function shift(): Vector3
		return Vector3.new(random:NextNumber(-SHIFT, SHIFT), 0, random:NextNumber(-SHIFT, SHIFT)) * narrow
	end
	local group = Instance.new("Folder")
	group.Name = "Tones"
	lay("GroundShade", tones.deep, tones.deeper, mix[1], random:NextInteger(0, 3), shift(), 1, origin, group, narrow)
	if Vfx.quality() > 1 then -- every see-through layer costs a weak phone a whole screen of drawing
		lay("GroundSecond", tones.second, tones.third, mix[3], random:NextInteger(0, 3), shift(), 0, origin, group, narrow)
	end
	lay("GroundWays", tones.light, tones.lighter, mix[2], random:NextInteger(0, 3), shift(), 2, origin, group, narrow)
	group.Parent = parent
end

-- the flat shapes cannot bend with the ground of a landing (client/FlightGround), so they come in softly after it
function GroundTones.fadeIn()
	for part, rest in shown do
		if part:IsDescendantOf(workspace) then
			part.Transparency = 1
			TweenService:Create(part, TweenInfo.new(FADE), { Transparency = rest }):Play()
		end
	end
end

function GroundTones.clear()
	table.clear(shown)
end

return GroundTones
