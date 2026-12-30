--!strict
-- After every sector the planet's boss drops in, roars, throws the heroes off their feet and flees through the gate that rises
-- under it: everybody sees who waits at the end, and has somebody to run after. It costs no health, the server knows nothing of it.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local Bosses = require(Shared.Bosses)
local Models = require(Shared.Models)
local Monsters = require(Shared.Monsters)
local Rigs = require(Shared.Rigs)
local Worlds = require(Shared.Worlds)
local Cheer = require(script.Parent.Parent.Cheer)
local Motion = require(script.Parent.Parent.Motion)
local Outfit = require(script.Parent.Parent.Outfit)
local Sound = require(script.Parent.Parent.Sound)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)
local Movement = require(script.Parent.Movement)

local BossTease = {}
BossTease.FLEE = 1.25 -- seconds before the gate opens: the same moment in which the gate begins to rise (client/Game/Gates)

-- seconds
local FALL = 0.5 -- it lands when the camera is back from the cheer
local STAYS = 1.65 -- at least so long on the floor
local STRIKE = 0.65 -- it hits so long before it flees
local SWING = 0.55 -- to the hit, and as long after it
local FLEE = BossTease.FLEE
local DROP = 60 -- studs it falls
local HIGH = 20 -- of the jump into the gate
local MOUTH = 4 -- studs over the floor, where it vanishes
local SMALL = 0.12 -- part of its size at the end of the jump

-- the heroes: seconds in the air, until they begin to get up, until they stand
local AIR, LIE, STAND = 0.68, 1.3, 1.7
local THROW, LIFT = 24, 56 -- studs a second
local REACH = 34 -- who is farther away stays on their feet
local STARS = 3

type Hit = { player: Player, time: number, stars: { BasePart }, pose: (Outfit.Worn) -> () }
type Show = {
	model: string,
	parts: { BasePart },
	sizes: { Vector3 },
	folder: Folder,
	sign: BillboardGui,
	words: TextLabel,
	floor: Vector3,
	size: number,
	time: number,
	lands: number,
	flees: number,
	ends: number,
	color: Color3,
	yaw: number,
	hits: { Hit },
}
local show: Show? = nil
local frames: { CFrame } = {}

local function span(t: number, from: number, to: number): number
	return math.clamp((t - from) / (to - from), 0, 1)
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

-- on the back: thrown with arms and legs in front, flat on the floor, and up again
local function poseHit(hit: Hit, worn: Outfit.Worn)
	local rig, joints = worn.rig, worn.joints
	local hips = joints.LowerTorso :: any
	if not rig or not hips then
		return
	end
	local t = hit.time
	local up = smooth(span(t, LIE, STAND))
	local flying = smooth(span(t, 0, 0.12)) * (1 - span(t, AIR - 0.08, AIR + 0.06))
	local flat = smooth(span(t, AIR - 0.12, AIR + 0.04)) * (1 - up)
	local lean = math.rad(38) * flying + math.rad(86) * flat
	hips.Transform = CFrame.new(0, -1.75 * flat * rig.scale, 0) * CFrame.Angles(lean, 0, 0) * hips.Transform
	for side, name in { [-1] = "Left", [1] = "Right" } do
		Outfit.blend(joints[`{name}UpperArm`], CFrame.Angles(0, 0, side * 0.35) * CFrame.Angles(1.5, 0, 0), flying)
		Outfit.blend(joints[`{name}UpperLeg`], CFrame.Angles(1.1, 0, side * 0.15), flying)
		Outfit.blend(joints[`{name}UpperArm`], CFrame.Angles(0, 0, side * 1.25), flat)
		Outfit.blend(joints[`{name}LowerArm`], CFrame.identity, flat)
		Outfit.blend(joints[`{name}UpperLeg`], CFrame.Angles(0, 0, side * 0.28), flat)
		Outfit.blend(joints[`{name}LowerLeg`], CFrame.identity, flat)
	end
end

local function dropHit(hit: Hit)
	if Outfit.overlays[hit.player] == hit.pose then
		Outfit.overlays[hit.player] = nil
	end
	for _, star in hit.stars do
		star:Destroy()
	end
end

-- every client throws its own hero. The others are seen flying by themselves, only their pose is added here
local function strike(s: Show)
	local me = Players.LocalPlayer
	Vfx.shake(0.9, 0.35)
	Sound.play("BossLand", s.floor)
	for _, player in Players:GetPlayers() do
		local root = player.Character and player.Character:FindFirstChild("HumanoidRootPart") :: BasePart?
		if not root or player:GetAttribute("RunId") ~= me:GetAttribute("RunId") or (root.Position - s.floor).Magnitude > REACH then
			continue
		end
		local stars = {}
		for _ = 1, STARS do
			local star = Instance.new("Part")
			star.Shape = Enum.PartType.Ball
			star.Material = Enum.Material.Neon
			star.Color = UI.Colors.Yellow
			star.Size = Vector3.one * 0.5
			star.Anchored, star.Transparency = true, 1
			star.CanCollide, star.CanQuery, star.CanTouch, star.CastShadow = false, false, false, false
			star.Parent = s.folder
			table.insert(stars, star)
		end
		local hit: Hit
		hit = {
			player = player,
			time = 0,
			stars = stars,
			pose = function(worn)
				poseHit(hit, worn)
			end,
		}
		table.insert(s.hits, hit)
		Outfit.overlays[player] = hit.pose
		Vfx.ring(root.Position, 6, Color3.new(1, 1, 1), 0.3)
		if player == me then
			Movement.knock(s.floor, THROW, LIFT, STAND)
		end
	end
end

local function stepHits(s: Show, dt: number)
	for i = #s.hits, 1, -1 do
		local hit = s.hits[i]
		local before = hit.time
		hit.time += dt
		local head = hit.player.Character and hit.player.Character:FindFirstChild("Head") :: BasePart?
		if hit.time >= STAND or not head then
			table.remove(s.hits, i)
			dropHit(hit)
			continue
		end
		if before < AIR and hit.time >= AIR then
			Vfx.ring(head.Position, 5, s.color, 0.3)
			Sound.play("Bounce", head.Position)
		end
		local dizzy = hit.time > AIR and hit.time < LIE + 0.15
		for n, star in hit.stars do
			local a = hit.time * 7 + n / STARS * 2 * math.pi
			star.Transparency = if dizzy then 0 else 1
			star.Position = head.Position + Vector3.new(math.cos(a) * 1.7, 1.4, math.sin(a) * 1.7)
		end
	end
end

function BossTease.stop()
	if show then
		for _, hit in show.hits do
			dropHit(hit)
		end
		show.folder:Destroy()
		show = nil
	end
end

-- `floor`: where the gate comes up, `opens`: seconds until it is open, `last`: the next sector is the boss
function BossTease.start(level: Worlds.Level, floor: Vector3, opens: number, last: boolean)
	BossTease.stop()
	local model = level.final
	local size = Bosses.Size * (if level.finalIsBoss then 1 else Bosses.Guardian)
	local folder = Instance.new("Folder")
	folder.Name = "BossTease"
	folder.Parent = workspace
	local parts, sizes = {}, {}
	for _, piece in Motion.pieces(model) do
		local part = Models.piece(model, piece)
		part.CanCollide, part.CanQuery, part.CanTouch = false, false, false
		part.Size *= size
		part.CFrame = CFrame.new(floor + Vector3.new(0, 500, 0))
		part.Parent = folder
		table.insert(parts, part)
		table.insert(sizes, part.Size)
	end
	local post = Instance.new("Part") -- what it says hangs over its head
	post.Anchored, post.Transparency = true, 1
	post.CanCollide, post.CanQuery, post.CanTouch = false, false, false
	post.Size = Vector3.one * 0.2
	post.Position = floor + Vector3.new(0, Rigs.models[model].height * size + 3, 0)
	post.Parent = folder
	local sign = UI.new("BillboardGui", {
		Name = "BossSign",
		Adornee = post,
		Size = UDim2.fromOffset(420, 84),
		LightInfluence = 0,
		Enabled = false,
		Parent = folder,
	})
	UI.label({
		Text = Monsters.byName[model].title,
		TextSize = 26,
		Role = "title",
		Stroke = 4,
		Color = UI.Colors.Yellow,
		Fit = false,
		Size = UDim2.new(1, 0, 0, 34),
		Parent = sign,
	})
	local words = UI.label({
		Text = if last then "COME AND FIGHT ME!" else "YOU CAN'T BEAT ME!",
		TextSize = 36,
		Role = "title",
		Stroke = 5,
		Fit = false,
		Position = UDim2.fromOffset(0, 34),
		Size = UDim2.new(1, 0, 0, 48),
		Parent = sign,
	})
	local flees = opens - FLEE
	show = {
		model = model,
		parts = parts,
		sizes = sizes,
		folder = folder,
		sign = sign,
		words = words,
		floor = floor,
		size = size,
		time = 0,
		lands = math.min(Cheer.length() + 0.1, flees - STAYS),
		flees = flees,
		ends = opens - 0.05,
		color = level.color,
		yaw = 0,
		hits = {},
	}
end

function BossTease.step(dt: number)
	local s = show
	if not s then
		return
	end
	local before = s.time
	s.time += dt
	local t = s.time
	local function passed(at: number): boolean
		return before < at and t >= at
	end
	if t < s.lands - FALL then
		return
	elseif t >= s.ends then
		Vfx.ring(s.floor + Vector3.new(0, MOUTH, 0), 9, s.color, 0.4)
		BossTease.stop()
		return
	end
	if passed(s.lands - FALL) then
		Sound.play("BossFalling", s.floor)
	elseif passed(s.lands) then
		Vfx.shake(1.1, 0.5)
		Vfx.ring(s.floor + Vector3.new(0, 0.4, 0), 18, s.color, 0.55)
		Sound.play("BossLand", s.floor)
		Sound.play("RoarBoss", s.floor)
		s.sign.Enabled = true
	elseif passed(s.flees) then
		s.words.Text = "BYE BYE!"
		Sound.play("GadgetThrow", s.floor)
	end

	local hits = s.flees - STRIKE
	if passed(hits) then
		strike(s)
	end
	stepHits(s, dt)

	local to = Movement.position - s.floor
	if t < s.flees and Vector2.new(to.X, to.Z).Magnitude > 1 then
		s.yaw = math.atan2(-to.X, -to.Z) -- it looks at my hero
	end
	local leap = span(t, s.flees, s.ends)
	local fall = 1 - span(t, s.lands - FALL, s.lands)
	-- up fast, then down into the gate
	local y = DROP * fall ^ 1.5 + 4 * HIGH * leap * (1 - leap) + MOUTH * leap
	local shrink = 1 - (1 - SMALL) * span(leap, 0.55, 1)
	local land = math.sin(math.pi * span(t, s.lands, s.lands + 0.22)) * 0.14 -- squashed for a moment
	local turned = s.yaw + math.pi * span(leap, 0, 0.25) -- away from us
	local at = CFrame.new(s.floor + Vector3.new(0, y, 0)) * CFrame.Angles(0, turned, 0)
	local running = if leap > 0 then 1.2 else 0
	local swing = span(t, hits - SWING, hits + SWING) % 1
	table.clear(frames)
	Motion.pose(s.model, at, s.size * shrink, t * (if leap > 0 then 2 else 1), running, swing, 0, frames, 1, 0)
	local fat = Vector3.new(1 + land * 0.5, 1 - land, 1 + land * 0.5) * shrink
	for i, part in s.parts do
		part.Size = s.sizes[i] * fat
		part.CFrame = frames[i]
	end
end

return BossTease
