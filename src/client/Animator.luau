--!strict
-- Plays the clips of shared/AnimData (keyframed in Blender, assets/blender/parkour_anim.py) on R15 avatars during a run, without uploaded animations.
-- Walking, jumping and falling are chosen here from the way the avatar moves. Moves are started by client/Game/Parkour, and by the network for team mates.
-- The whole body turns to the way it travels while the avatar's root keeps facing the target. client/Outfit owns the avatar's joints:
-- it asks for a rig, steps it every PreSimulation, and lays the gun arms on top with the weights left in the rig.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local AnimData = require(ReplicatedStorage.Shared.AnimData)
local Moves = require(ReplicatedStorage.Shared.Moves)

type Clip = {
	name: string,
	loop: boolean,
	length: number,
	aim: number,
	level: number,
	right: number,
	left: number,
	times: { number },
	frames: { { CFrame } }, -- one pose per key, joints in the order of AnimData.joints
}

export type Rig = {
	character: Model,
	root: BasePart,
	joints: { any }, -- AnimationConstraint or Motor6D, both have .Transform
	scale: number, -- leg length compared to the avatar the clips were made on
	shown: { CFrame }, -- the pose right now, before the body is turned
	from: { CFrame }, -- the pose a blend started from
	clip: Clip,
	time: number,
	fade: number, -- 0 to 1
	fadeTime: number,
	action: string?, -- the move being played
	speed: number,
	heading: number?, -- the way a move goes, world yaw. nil = the way the avatar flies
	expires: number,
	grounded: boolean,
	told: boolean, -- Movement says whether we stand, for team mates it is guessed
	sink: number, -- speed up or down in the last moment in the air
	quiet: number, -- seconds without going up or down
	backwards: boolean,
	yaw: number, -- the body's turn, seen from the root
	aim: number,
	level: number,
	right: number,
	left: number,
}

local Animator = {}

local COUNT = #AnimData.joints
local RUN_SPEED = 23 -- at this speed the planted foot of the run cycle stays put (avatar of the clips)
local LAND_SPEED = -38 -- falls slower than this land without a squash
-- moves that make no sense on the ground: landing ends them
local AIRBORNE = {
	Hop = true,
	HopFlip = true,
	HopSpin = true,
	HopDive = true,
	Leap = true,
	Flip = true,
	Twist = true,
	Star = true,
	Updraft = true,
	Superman = true,
	WallKick = true,
	Slam = true,
	Bar = true,
	Portal = true,
	Geyser = true,
}
-- and these end when the hero jumps out of them
local GROUNDED = { Roll = true, Tumble = true }

local clips: { [string]: Clip } = {}
local rigs: { [Model]: Rig } = {}

local function decode(name: string, data: AnimData.Clip): Clip
	local clip: Clip = {
		name = name,
		loop = data.loop,
		length = data.length,
		aim = data.aim,
		level = data.level,
		right = data.right,
		left = data.left,
		times = {},
		frames = {},
	}
	local k = data.keys
	local width = 4 + COUNT * 4
	for row = 0, #k / width - 1 do
		local at = row * width
		local frame = table.create(COUNT)
		for j = 1, COUNT do
			local q = at + 4 + (j - 1) * 4
			local x, y, z = 0, 0, 0
			if j == 1 then
				x, y, z = k[at + 2] / 1000, k[at + 3] / 1000, k[at + 4] / 1000
			end
			frame[j] = CFrame.new(x, y, z, k[q + 1] / 1000, k[q + 2] / 1000, k[q + 3] / 1000, k[q + 4] / 1000)
		end
		table.insert(clip.times, k[at + 1] / 1000)
		table.insert(clip.frames, frame)
	end
	return clip
end
for name, data in AnimData.clips do
	clips[name] = decode(name, data)
end
-- hanging on the hook's rope is the zip pose, but a move of its own
clips.Swing = table.clone(clips.Zip)
clips.Swing.name = "Swing"
-- so are these
-- Leap = the flip off a ledge, Tumble = the roll out of a flip: looks only, they feed no FLOW
for name, like in { Tube = "Superman", Portal = "Twist", Geyser = "Star", Leap = "HopFlip", Tumble = "Roll" } do
	clips[name] = table.clone(clips[like])
	clips[name].name = name
end

local function wrap(angle: number): number
	return (angle + math.pi) % (2 * math.pi) - math.pi
end

-- world yaw of a direction, 0 = -Z
function Animator.yawOf(direction: Vector3): number
	return math.atan2(-direction.X, -direction.Z)
end

function Animator.length(name: string): number
	return clips[name].length
end

-- joints by the name of the part they move. nil when this avatar can't be animated (R6, or still loading)
function Animator.new(character: Model, joints: { [string]: any }): Rig?
	local root = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if not root or not humanoid then
		return nil
	end
	local list, shown = {}, {}
	for i, name in AnimData.joints do
		local joint = joints[name]
		if not joint then
			return nil
		end
		list[i], shown[i] = joint, joint.Transform
	end
	local rig: Rig = {
		character = character,
		root = root,
		joints = list,
		scale = math.clamp((humanoid.HipHeight + root.Size.Y / 2) / 3, 0.4, 3),
		shown = shown,
		from = table.clone(shown),
		clip = clips.Idle,
		time = 0,
		fade = 0,
		fadeTime = 0.15,
		action = nil,
		speed = 1,
		heading = nil,
		expires = math.huge,
		grounded = true,
		told = false,
		sink = 0,
		quiet = 1,
		backwards = false,
		yaw = 0,
		aim = 1,
		level = 1,
		right = 1,
		left = 1,
	}
	rigs[character] = rig
	return rig
end

-- can this avatar play poses?
function Animator.knows(character: Model?): boolean
	return character ~= nil and rigs[character] ~= nil
end

function Animator.free(rig: Rig)
	if rigs[rig.character] == rig then
		rigs[rig.character] = nil
	end
end

local function switch(rig: Rig, name: string, fadeTime: number)
	table.move(rig.shown, 1, COUNT, 1, rig.from)
	rig.clip = clips[name]
	rig.time = 0
	rig.fade = 0
	rig.fadeTime = fadeTime
end

-- Starts a move. heading = world yaw of the way it goes, speed scales the time. A loop runs until stop() or until `seconds` are over
function Animator.play(character: Model?, name: string, heading: number?, speed: number?, seconds: number?)
	local rig = character and rigs[character]
	local clip = clips[name]
	if not rig or not clip then
		return
	end
	rig.heading = heading
	rig.speed = speed or 1
	rig.expires = os.clock() + (seconds or math.huge)
	if rig.action == name and clip.loop then
		return -- it goes on
	end
	rig.action = name
	switch(rig, name, if clip.loop then 0.12 else 0.07)
end

-- ends a move, or only that one when a name is given
function Animator.stop(character: Model?, name: string?)
	local rig = character and rigs[character]
	if rig and rig.action and (name == nil or rig.action == name) then
		rig.action = nil
		rig.heading = nil
	end
end

function Animator.setGrounded(character: Model?, grounded: boolean)
	local rig = character and rigs[character]
	if rig then
		rig.told = true
		rig.grounded = grounded
	end
end

-- nobody tells us whether a team mate stands: it does when it has not gone up or down for a moment
local function guessGround(rig: Rig, dt: number, rise: number)
	rig.quiet = if math.abs(rise) < 6 then rig.quiet + dt else 0
	rig.grounded = rig.quiet > 0.11
end

-- what the body does when no move is on
local function walk(rig: Rig, dt: number, velocity: Vector3, pace: number, fell: number)
	local want, fade = "Idle", 0.14
	if not rig.grounded then
		if velocity.Y > 6 or (rig.clip.name == "Jump" and velocity.Y > -14) then
			want, fade = "Jump", 0.06
		else
			want, fade = "Fall", 0.22
		end
	elseif pace > 3 then
		want, fade = "Run", 0.1
	elseif fell < LAND_SPEED or (rig.clip.name == "Land" and rig.time < rig.clip.length) then
		want, fade = "Land", 0.04
	end
	if rig.clip.name ~= want then
		switch(rig, want, fade)
	end
	-- the legs keep step with the ground, longer legs take slower steps
	local stride = math.clamp(pace / (RUN_SPEED * rig.scale), 0.45, 1.9)
	rig.time += dt * (if want == "Run" then stride * (if rig.backwards then -1 else 1) else 1)
end

local function act(rig: Rig, dt: number, rise: number, fell: number)
	rig.time += dt * rig.speed
	local clip = rig.clip
	local over = os.clock() > rig.expires or (not clip.loop and rig.time >= clip.length)
	local down = rig.grounded and AIRBORNE[clip.name] and (rig.time > 0.2 or fell < -10)
	local jumped = not rig.grounded and GROUNDED[clip.name] and rise > 20
	if over or down or jumped then
		rig.action = nil
		rig.heading = nil
	end
end

-- the body turns to where it goes. Running back it keeps its front to the target and the legs run in reverse
local function turn(rig: Rig, dt: number, velocity: Vector3, pace: number)
	local facing = Animator.yawOf(rig.root.CFrame.LookVector)
	local want = 0
	if rig.action then
		want = if rig.heading then wrap(rig.heading - facing) elseif pace > 4 then wrap(Animator.yawOf(velocity) - facing) else rig.yaw
		rig.backwards = false
	elseif pace > 3 then
		want = wrap(Animator.yawOf(velocity) - facing)
		local limit = math.rad(if rig.backwards then 95 else 120)
		rig.backwards = math.abs(want) > limit
		if rig.backwards then
			want = wrap(want + math.pi)
		end
	end
	rig.yaw = wrap(rig.yaw + wrap(want - rig.yaw) * (1 - math.exp(-dt * (if rig.action then 24 else 15))))
end

local function pose(rig: Rig, dt: number)
	local clip = rig.clip
	local t = if clip.loop then rig.time % clip.length else math.clamp(rig.time, 0, clip.length)
	local times = clip.times
	local low, high = 1, #times
	while high - low > 1 do
		local mid = (low + high) // 2
		if t < times[mid] then
			high = mid
		else
			low = mid
		end
	end
	local a, b = clip.frames[low], clip.frames[high]
	local alpha = math.clamp((t - times[low]) / math.max(times[high] - times[low], 0.001), 0, 1)
	rig.fade = math.min(rig.fade + dt / rig.fadeTime, 1)
	local k = rig.fade * rig.fade * (3 - 2 * rig.fade)
	local shown, from = rig.shown, rig.from
	for i = 1, COUNT do
		local target = a[i]:Lerp(b[i], alpha)
		if i == 1 then
			target = target.Rotation + target.Position * rig.scale
		end
		if k < 1 then
			target = from[i]:Lerp(target, k)
		end
		shown[i] = target
		if i > 1 then
			rig.joints[i].Transform = target
		end
	end
	rig.joints[1].Transform = CFrame.Angles(0, rig.yaw, 0) * shown[1]
end

-- one frame of one avatar
function Animator.step(rig: Rig, dt: number)
	local velocity = rig.root.AssemblyLinearVelocity
	local pace = Vector3.new(velocity.X, 0, velocity.Z).Magnitude
	local stood = rig.grounded
	if not rig.told then
		guessGround(rig, dt, velocity.Y)
	end
	local fell = if rig.grounded and not stood then rig.sink else 0
	if not rig.grounded then
		rig.sink = velocity.Y
	end
	if rig.action then
		act(rig, dt, velocity.Y, fell)
	end
	if not rig.action then
		walk(rig, dt, velocity, pace, fell)
	end
	turn(rig, dt, velocity, pace)
	pose(rig, dt)
	local clip, k = rig.clip, 1 - math.exp(-dt * 16)
	rig.aim += (clip.aim - rig.aim) * k
	rig.level += (clip.level - rig.level) * k
	rig.right += (clip.right - rig.right) * k
	rig.left += (clip.left - rig.left) * k
end

-- a team mate's move came in: 0 ends it
function Animator.hear(character: Model?, id: number, heading: number)
	local name = Moves.clips[id]
	if name then
		Animator.play(character, name, heading / 255 * 2 * math.pi, 1, Moves.Net.Expire)
	else
		Animator.stop(character)
	end
end

return Animator
