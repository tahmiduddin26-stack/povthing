--!strict
-- A hero who is down, and the team mate who picks them up. Only the look: the server counts the seconds (attributes Down and Reviving).
-- Down: they sit on the floor and see stars, in a circle that shows how close a helper has to stand. It fills up while somebody helps.
-- Helping: the left hand reaches out and a line of light joins the two, the gun goes on shooting.
-- Up: the helper pulls, the hero shoots up with a spin and lands with both fists in the air, and the circle flies apart.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Outfit = require(script.Parent.Outfit)
local Sound = require(script.Parent.Sound)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)

type Fallen = {
	player: Player,
	clock: number,
	sit: number, -- 0 standing, 1 on the floor
	fill: number, -- of the circle
	noted: number, -- the last note that was played
	up: number?, -- seconds since they were picked up
	helper: Helper?,
	spot: Vector3?, -- where the circle was drawn
	drawn: number, -- how much of it was lit then
	folder: Folder,
	pieces: { BasePart },
	stars: { BasePart },
	from: Attachment,
	to: Attachment,
	line: Beam,
	dome: BasePart,
	edge: Highlight,
	pose: (Outfit.Worn) -> (),
}
type Helper = { player: Player, target: Player, weight: number, pull: number?, pose: (Outfit.Worn) -> () }

local Rescue = {}
Rescue.calm = 1 -- how fast the monsters are: slower while somebody helps, as on the server

local P = GameConfig.Player
local localPlayer = Players.LocalPlayer
local PIECES = 24
local STARS = 3
local NOTES = 5
local WAITING, FILLED = Color3.fromHex("FF9A2E"), Color3.fromHex("4DF03C")
local STAR = Color3.fromHex("FFD23C")
-- seconds after the pull: down a little, up in the air, back on the floor, arms down
local PULL, LAND, DONE = 0.2, 0.95, 1.3
local HIGH = 8 -- studs: above the splats of the monsters that blow up below
local BURST = 0.32 -- the circle flies apart
local LET_GO = 0.42 -- the line of light
local HELP_DONE = 1.05

local fallen: { [Player]: Fallen } = {}
local helpers: { [Player]: Helper } = {}

local function span(t: number, from: number, to: number): number
	return math.clamp((t - from) / (to - from), 0, 1)
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

local function rootOf(player: Player): BasePart?
	local character = player.Character
	return character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
end

local function here(player: Player): boolean
	local id = localPlayer:GetAttribute("RunId")
	return id ~= nil and player.Parent ~= nil and player:GetAttribute("RunId") == id
end

local function limb(player: Player, name: string): Vector3?
	local character = player.Character
	local part = character and character:FindFirstChild(name)
	return if part and part:IsA("BasePart") then part.Position else nil
end

-- POSES, on top of what client/Outfit does ----------------------------------------------------------------------------

local function arm(side: number, raise: number, out: number): CFrame
	return CFrame.Angles(0, 0, side * out) * CFrame.Angles(raise, 0, 0)
end

local function poseFallen(s: Fallen, worn: Outfit.Worn)
	local rig = worn.rig
	local hips = worn.joints.LowerTorso :: any
	if not rig or not hips then
		return
	end
	local joints = worn.joints
	local up = s.up
	-- on the floor: legs straight ahead, the head hangs and sways, and one hand goes up to whoever helps
	local down = smooth(s.sit)
	local sway = math.sin(s.clock * 2.1)
	local hope = if up then 1 else smooth(span(s.fill, 0, 0.25))
	local lift, turn, joy = 0, 0, 0
	if up then
		down = 1 - smooth(span(up, PULL * 0.5, PULL + 0.16))
		local k = span(up, PULL, LAND)
		lift = 4 * HIGH * k * (1 - k)
		turn = 2 * math.pi * smooth(k)
		joy = smooth(span(up, PULL, PULL + 0.12)) * (1 - smooth(span(up, LAND + 0.05, DONE)))
	end
	local sink = 1.5 * down + (if up then 0.2 * math.sin(math.pi * span(up, 0, PULL)) else 0)
	hips.Transform = CFrame.new(0, (lift - sink) * rig.scale, 0)
		* CFrame.Angles(0, turn, 0)
		* hips.Transform
		* CFrame.Angles(0.12 * down, 0, 0.05 * sway * down)
	Outfit.blend(joints.UpperTorso, CFrame.Angles(-0.3 * (1 - hope * 0.7), 0, 0.07 * sway), down)
	Outfit.blend(joints.Head, CFrame.Angles(-0.45 + 0.8 * hope, 0, 0.16 * sway), down)
	for side, name in { [-1] = "Left", [1] = "Right" } do
		Outfit.blend(joints[`{name}UpperLeg`], CFrame.Angles(1.42, 0, side * 0.2), down)
		Outfit.blend(joints[`{name}LowerLeg`], CFrame.identity, down)
		Outfit.blend(joints[`{name}UpperArm`], arm(side, if side < 0 then 0.25 + 1.9 * hope else 0.25, 0.3), down)
		Outfit.blend(joints[`{name}LowerArm`], CFrame.identity, down)
		-- in the air: fists to the sky, legs apart
		Outfit.blend(joints[`{name}UpperArm`], arm(side, 2.75, 0.3), joy)
		Outfit.blend(joints[`{name}LowerArm`], CFrame.identity, joy)
		Outfit.blend(joints[`{name}UpperLeg`], CFrame.Angles(0.15, 0, side * 0.45), math.clamp(lift / HIGH, 0, 1))
	end
end

local function poseHelper(h: Helper, worn: Outfit.Worn)
	local rig, chest = worn.rig, worn.character:FindFirstChild("UpperTorso") :: BasePart?
	local other = rootOf(h.target)
	if not rig or not chest or not other then
		return
	end
	local joints, weight = worn.joints, smooth(h.weight)
	local way = chest.CFrame:VectorToObjectSpace(other.Position - chest.Position - Vector3.new(0, rig.scale, 0))
	-- never through the own chest: what is behind or on the right is reached past the left side
	way = Vector3.new(math.min(way.X, math.abs(way.X) * 0.3), way.Y, way.Z)
	if way.Z > 0 then
		way = Vector3.new(-math.max(math.abs(way.X), way.Z * 0.6), way.Y, way.Z * 0.5)
	end
	way = if way.Magnitude > 0.1 then way.Unit else Vector3.new(-0.3, -0.5, -0.8).Unit
	local reach = CFrame.fromRotationBetweenVectors(-Vector3.yAxis, way)
	local pull = h.pull
	if pull then -- a short tug, then the arm swings up over the head
		local high = smooth(span(pull, PULL * 0.5, PULL + 0.2))
		reach = reach:Lerp(arm(-1, 2.7, 0.25), high)
		local back = math.sin(math.pi * span(pull, 0, PULL + 0.3))
		Outfit.blend(joints.UpperTorso, CFrame.Angles(0.35, 0, 0), back * 0.8 * weight)
	end
	Outfit.blend(joints.LeftUpperArm, reach, weight)
	Outfit.blend(joints.LeftLowerArm, CFrame.identity, weight)
	Outfit.blend(joints.LeftHand, CFrame.identity, weight)
	local side = math.clamp(math.atan2(-way.X, -way.Z), -1.1, 1.1)
	Outfit.blend(joints.Head, CFrame.Angles(0, side, 0) * CFrame.Angles(-0.25, 0, 0), weight * 0.8)
end

-- client/Cheer goes first when both want the same hero
local function wear(player: Player, pose: (Outfit.Worn) -> ())
	if not Outfit.overlays[player] then
		Outfit.overlays[player] = pose
	end
end

local function unwear(player: Player, pose: (Outfit.Worn) -> ())
	if Outfit.overlays[player] == pose then
		Outfit.overlays[player] = nil
	end
end

-- THE CIRCLE, THE STARS AND THE LINE ----------------------------------------------------------------------------------

local function piece(parent: Instance, color: Color3, size: Vector3, shape: Enum.PartType?): BasePart
	local part = Instance.new("Part")
	part.Anchored = true
	part.CanCollide, part.CanQuery, part.CanTouch = false, false, false
	part.CastShadow = false
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Shape = shape or Enum.PartType.Block
	part.Size = size
	part.Parent = parent
	return part
end

local function build(player: Player): Fallen
	local folder = Instance.new("Folder")
	folder.Name = "Rescue"
	local pieces, stars = {}, {}
	for _ = 1, PIECES do
		local part = piece(folder, WAITING, Vector3.one * 0.1)
		part.Transparency = 1
		table.insert(pieces, part)
	end
	for _ = 1, STARS do
		table.insert(stars, piece(folder, STAR, Vector3.one * 0.5, Enum.PartType.Ball))
	end
	local holder = piece(folder, WAITING, Vector3.one * 0.1)
	holder.Transparency = 1
	holder.CFrame = CFrame.identity
	local from, to = Instance.new("Attachment"), Instance.new("Attachment")
	from.Parent, to.Parent = holder, holder
	local line = Instance.new("Beam")
	line.Attachment0, line.Attachment1 = from, to
	line.CurveSize0, line.CurveSize1 = 4, -4 -- both ends bend upwards, over the heads of the monsters
	line.Segments = 12
	line.FaceCamera = true
	line.LightEmission, line.LightInfluence = 0.5, 0
	line.Color = ColorSequence.new(Color3.new(1, 1, 1), FILLED)
	line.Transparency = NumberSequence.new(0.1)
	line.Enabled = false
	line.Parent = holder
	local dome = piece(folder, WAITING, Vector3.one * 0.1, Enum.PartType.Ball)
	dome.Material = Enum.Material.ForceField
	dome.Transparency = 1
	-- a crowd may stand on top of them: their outline shows through it
	local edge = Instance.new("Highlight")
	edge.FillTransparency = 1
	edge.OutlineColor = WAITING
	edge.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	edge.Enabled = false
	edge.Parent = folder
	folder.Parent = workspace
	local s: Fallen
	s = {
		player = player,
		clock = 0,
		sit = 0,
		fill = 0,
		noted = 0,
		up = nil,
		helper = nil,
		spot = nil,
		drawn = -1,
		folder = folder,
		pieces = pieces,
		stars = stars,
		from = from,
		to = to,
		line = line,
		dome = dome,
		edge = edge,
		pose = function(worn)
			poseFallen(s, worn)
		end,
	}
	return s
end

-- alone, or with everybody on the floor, nobody can come: no circle then
local function helpPossible(s: Fallen): boolean
	for _, other in Players:GetPlayers() do
		if other ~= s.player and here(other) and other:GetAttribute("Down") ~= true then
			return true
		end
	end
	return false
end

local function drawCircle(s: Fallen, feet: Vector3)
	local up = s.up
	if not up and not helpPossible(s) then
		if s.spot then
			s.spot = nil
			for _, part in s.pieces do
				part.Transparency = 1
			end
		end
		return
	elseif up and not s.spot then
		return -- it was not there, so it does not burst either
	end
	local away = if up then span(up, 0, BURST) else 0
	local lit = math.floor(s.fill * PIECES + 0.5)
	if not up and lit == s.drawn and s.spot and (s.spot - feet).Magnitude < 0.05 then
		return
	end
	s.spot, s.drawn = feet, lit
	local radius = P.ReviveRange * (1 + 0.45 * (1 - (1 - away) ^ 2))
	local long, thin = 2 * math.pi * P.ReviveRange / PIECES * 0.62, 1 - away
	for i, part in s.pieces do
		local on = up ~= nil or i <= lit
		part.Color = if on then FILLED else WAITING
		part.Transparency = if away >= 1 then 1 elseif on then 0 else 0.45
		part.Size = Vector3.new(long * thin + 0.05, 0.12, (if on then 0.6 else 0.35) * thin + 0.05)
		-- it fills up from the top of the screen
		part.CFrame = CFrame.new(feet + Vector3.new(0, 0.15, 0)) * CFrame.Angles(0, -(i - 0.5) / PIECES * 2 * math.pi, 0) * CFrame.new(0, 0, -radius)
	end
end

-- no monster gets in here (server/Horde). It grows as fast as the server pushes them out
local function drawDome(s: Fallen, feet: Vector3)
	local away = if s.up then span(s.up, 0, BURST) else 0
	local grown = math.min(s.clock * P.ShelterSpeed, P.ReviveRange)
	local dome = s.dome
	dome.Size = Vector3.one * 2 * grown * (1 + 0.45 * (1 - (1 - away) ^ 2))
	dome.CFrame = CFrame.new(feet)
	dome.Color = WAITING:Lerp(FILLED, if s.up then 1 else s.fill)
	dome.Transparency = away
end

local function drawStars(s: Fallen)
	local head = limb(s.player, "Head")
	local size = if s.up or not head then 0 else s.sit
	for i, part in s.stars do
		part.Transparency = if size > 0.05 then 0 else 1
		if head and size > 0.05 then
			local a = s.clock * 3.4 + i / STARS * 2 * math.pi
			part.Size = Vector3.one * 0.5 * size
			part.CFrame = CFrame.new(head + Vector3.new(math.cos(a) * 1.7, 1.5 + math.sin(a * 2) * 0.15, math.sin(a) * 1.7))
		end
	end
end

local BENT = CFrame.Angles(0, 0, math.pi / 2)
local function drawLine(s: Fallen)
	local h = s.helper
	local a, b = h and limb(h.player, "LeftHand"), limb(s.player, "LeftHand")
	local strength = if h then h.weight * (1 - span(s.up or 0, PULL, LET_GO)) else 0
	s.line.Enabled = a ~= nil and b ~= nil and strength > 0.05
	if a and b then
		s.from.CFrame, s.to.CFrame = CFrame.new(a) * BENT, CFrame.new(b) * BENT
		local width = strength * (0.35 + 0.35 * s.fill)
		s.line.Width0, s.line.Width1 = width, width
	end
end

local function drawEdge(s: Fallen)
	local worn = Outfit.wornBy(s.player)
	local edge = s.edge
	edge.Adornee = if worn then worn.holder else s.player.Character
	edge.Enabled = not s.up or s.up < LAND
	edge.OutlineColor = WAITING:Lerp(FILLED, if s.up then 1 else smooth(math.clamp(s.fill * 2, 0, 1)))
end

-- WHO IS DOWN AND WHO HELPS -------------------------------------------------------------------------------------------

local function flat(v: Vector3): number
	return Vector2.new(v.X, v.Z).Magnitude
end

local function dropHelper(s: Fallen)
	local h = s.helper
	if h then
		s.helper = nil
		helpers[h.player] = nil
		unwear(h.player, h.pose)
	end
end

local function findHelper(s: Fallen, at: Vector3): Player?
	local best, near = nil, P.ReviveRange + 1.5 -- everybody sees the others a little late
	for _, other in Players:GetPlayers() do
		local root = if other ~= s.player and here(other) and other:GetAttribute("Down") ~= true and not helpers[other] then rootOf(other) else nil
		if root and flat(root.Position - at) < near then
			best, near = other, flat(root.Position - at)
		end
	end
	return best
end

local function stepHelper(s: Fallen, at: Vector3, helped: boolean, dt: number)
	local h = s.helper
	if h then
		local root = rootOf(h.player)
		if not here(h.player) or not root or h.player:GetAttribute("Down") == true then
			dropHelper(s)
			return
		end
		wear(h.player, h.pose)
		local pull = h.pull
		if pull then
			h.pull = pull + dt
			h.weight = 1 - span(pull, HELP_DONE - 0.25, HELP_DONE)
		else
			local close = helped and flat(root.Position - at) < P.ReviveRange + 2.5
			h.weight = math.clamp(h.weight + (if close then dt else -dt) / 0.18, 0, 1)
			if h.weight <= 0 and not close then
				dropHelper(s)
			end
		end
	elseif helped and not s.up then
		local who = findHelper(s, at)
		if who then
			local new: Helper
			new = {
				player = who,
				target = s.player,
				weight = 0,
				pull = nil,
				pose = function(worn)
					poseHelper(new, worn)
				end,
			}
			s.helper, helpers[who] = new, new
		end
	end
end

local function remove(s: Fallen)
	dropHelper(s)
	unwear(s.player, s.pose)
	s.folder:Destroy()
	fallen[s.player] = nil
end

local function stepFallen(s: Fallen, dt: number): boolean
	local root = rootOf(s.player)
	local humanoid = root and (root.Parent :: Instance):FindFirstChildOfClass("Humanoid")
	if not here(s.player) or not root or not humanoid then
		return false
	end
	s.clock += dt
	local progress = (s.player:GetAttribute("Reviving") or 0) :: number
	local up = s.up
	if up then
		s.up = up + dt
		if up >= DONE and (not s.helper or up >= HELP_DONE) then
			return false
		end
	else
		s.sit = math.min(s.sit + dt / 0.3, 1)
		if s.player:GetAttribute("Down") ~= true then
			Rescue.up(s.player)
		elseif progress > 0 then
			s.fill = math.max(s.fill, s.fill + (progress - s.fill) * (1 - math.exp(-9 * dt)))
			local note = math.floor(s.fill * NOTES)
			if note > s.noted then
				Sound.play("Flow", root.Position, 1 + 0.12 * note)
			end
			s.noted = note
		else
			s.fill = math.max(s.fill - dt * P.ReviveFade / P.ReviveTime, 0) -- as the server counts back
			s.noted = math.floor(s.fill * NOTES)
		end
	end
	wear(s.player, s.pose)
	stepHelper(s, root.Position, progress > 0, dt)
	drawCircle(s, root.Position - Vector3.new(0, root.Size.Y / 2 + humanoid.HipHeight, 0))
	drawDome(s, root.Position - Vector3.new(0, root.Size.Y / 2 + humanoid.HipHeight, 0))
	drawStars(s)
	drawLine(s)
	drawEdge(s)
	return true
end

-- back on their feet, with or without help
function Rescue.up(player: Player)
	local s = fallen[player]
	if not s or s.up then
		return
	end
	s.up, s.fill = 0, 1
	local h = s.helper
	if h then
		h.pull, h.weight = 0, 1
	end
	Sound.play("Bounce", limb(player, "Head"))
end

function Rescue.step(dt: number)
	for _, player in Players:GetPlayers() do
		local s = fallen[player]
		if player:GetAttribute("Down") == true and here(player) then
			if s and s.up then
				remove(s) -- down again before the landing
				s = nil
			end
			if not s then
				fallen[player] = build(player)
			end
		end
	end
	local helping = false
	for _, s in table.clone(fallen) do
		if not stepFallen(s, dt) then
			remove(s)
		elseif not s.up and (s.player:GetAttribute("Reviving") or 0) :: number > 0 then
			helping = true
		end
	end
	local change = (1 - P.ReviveCalm) * dt / P.ReviveCalmIn
	Rescue.calm = if helping then math.max(Rescue.calm - change, P.ReviveCalm) else math.min(Rescue.calm + change, 1)
end

function Rescue.stop()
	Rescue.calm = 1
	for _, s in table.clone(fallen) do
		remove(s)
	end
end

return Rescue
