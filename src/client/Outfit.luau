--!strict
-- Hero clothes and guns on avatars, client side only. The server sets attributes on the Player:
-- Hero (model name), Gun (model name), Armed (true during a run). Everything else happens here.
-- A hero is a full suit of rigid shells: hat, chest, whole arms, whole legs. The avatar's own limbs and everything
-- that would poke through are made invisible while it is worn, and come back when it is taken off.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Animator = require(script.Parent.Animator)
local Shared = ReplicatedStorage:WaitForChild("Shared")
local Models = require(Shared:WaitForChild("Models"))
local Rigs = require(Shared:WaitForChild("Rigs"))

type Joint = AnimationConstraint | Motor6D
type Joints = { [string]: Joint } -- by the name of the part the joint moves
type Look = { hero: string?, gun: string? }
export type Worn = {
	character: Model,
	look: Look,
	holder: Model, -- a model, so client/Rescue can draw a line around it
	hidden: { [BasePart | Decal]: number }, -- what we made invisible, and how it was before
	joints: Joints,
	animator: Animator?,
	rig: Animator.Rig?, -- plays the run's own animations while a gun is out, nil for R6
	gun: BasePart?,
	tip: Vector3, -- muzzle, seen from the middle of the gun
	reach: number, -- arm length compared to the blocky mannequin
	kick: number,
	torso: BasePart, -- its size and the head's: when they change the avatar was rescaled
	torsoSize: Vector3,
	head: BasePart,
	headSize: Vector3,
}
type Wearer = { worn: Worn?, dirty: boolean, building: boolean, conns: { RBXScriptConnection }, bodyConns: { RBXScriptConnection }, character: Model? }

local Outfit = {}
-- poses on top of everything else, by player (client/Cheer, client/Rescue)
Outfit.overlays = {} :: { [Player]: (Worn) -> () }

local GUN_SCALE = 1.5 -- a big toy: it has to read from a camera 74 studs up
local ARM_RAISE = math.rad(52) -- 90 is straight ahead. Low enough to keep the face free above the gun
local ARM_INWARD = math.rad(27) -- both hands meet in front of the chest
local CHECK_EVERY = 0.25

-- the mannequin the suits were built on: the box each piece was wrapped around, and the avatar parts that fill the same place
type Slot = { center: Vector3, size: Vector3, r15: { string }, r6: string }
local SLOTS: { [string]: Slot } = {
	Head = { center = Vector3.new(0, 4.6, 0), size = Vector3.new(1.2, 1.2, 1.2), r15 = { "Head" }, r6 = "Head" },
	Body = { center = Vector3.new(0, 3, 0), size = Vector3.new(2, 2, 1), r15 = { "UpperTorso", "LowerTorso" }, r6 = "Torso" },
	ArmL = { center = Vector3.new(-1.5, 3, 0), size = Vector3.new(1, 2, 1), r15 = { "LeftUpperArm", "LeftLowerArm", "LeftHand" }, r6 = "Left Arm" },
	ArmR = { center = Vector3.new(1.5, 3, 0), size = Vector3.new(1, 2, 1), r15 = { "RightUpperArm", "RightLowerArm", "RightHand" }, r6 = "Right Arm" },
	LegL = { center = Vector3.new(-0.5, 1, 0), size = Vector3.new(1, 2, 1), r15 = { "LeftUpperLeg", "LeftLowerLeg", "LeftFoot" }, r6 = "Left Leg" },
	LegR = { center = Vector3.new(0.5, 1, 0), size = Vector3.new(1, 2, 1), r15 = { "RightUpperLeg", "RightLowerLeg", "RightFoot" }, r6 = "Right Leg" },
}
local LIMBS = { "ArmL", "ArmR", "LegL", "LegR" }

local KEEP = { -- sits on the face, which every hero leaves open
	[Enum.AccessoryType.Face] = true,
	[Enum.AccessoryType.Eyebrow] = true,
	[Enum.AccessoryType.Eyelash] = true,
}
local ON_HEAD = { [Enum.AccessoryType.Hat] = true, [Enum.AccessoryType.Hair] = true }

local wearers: { [Player]: Wearer } = {}
local stage: Folder? = nil

-- MEASURING THE AVATAR

local function jointsOf(character: Model): Joints
	local joints: Joints = {}
	for _, d in character:GetDescendants() do
		if d:IsA("AnimationConstraint") or d:IsA("Motor6D") then
			local moved = (d :: any).Part1 :: BasePart?
			if moved and moved.Parent == character then
				joints[moved.Name] = d :: Joint
			end
		end
	end
	return joints
end

-- where a joint puts its part, seen from the part it hangs on, with no animation playing
local function restOf(joint: Joint): CFrame
	local j = joint :: any
	return j.C0 * j.C1:Inverse()
end

-- the box a slot's avatar parts fill, seen from the first of them, standing at rest
local function boxOf(character: Model, joints: Joints, slot: Slot): (BasePart?, CFrame, Vector3)
	local single = character:FindFirstChild(slot.r6)
	if #slot.r15 == 1 or (single and single:IsA("BasePart")) then
		local part = character:FindFirstChild(slot.r15[1]) or single
		if not part or not part:IsA("BasePart") then
			return nil, CFrame.identity, Vector3.one
		end
		local size = part.Size
		if slot.r6 == "Head" and size.X > size.Y * 1.7 then
			size = Vector3.one * size.Y * 1.2 -- the old R6 head is a wide block drawn as a ball
		end
		return part, CFrame.identity, size
	end
	local first = character:FindFirstChild(slot.r15[1]) :: BasePart?
	if not first then
		return nil, CFrame.identity, Vector3.one
	end
	local top, bottom = first.Size.Y / 2, -first.Size.Y / 2
	local wide, deep = first.Size.X, first.Size.Z
	local at = CFrame.identity
	for i = 2, #slot.r15 do
		local part = character:FindFirstChild(slot.r15[i]) :: BasePart?
		-- a torso hangs the other way round: the lower part carries the upper one
		local joint = if slot.r6 == "Torso" then joints[slot.r15[1]] else joints[slot.r15[i]]
		if not part or not joint then
			return nil, CFrame.identity, Vector3.one
		end
		at *= if slot.r6 == "Torso" then restOf(joint):Inverse() else restOf(joint)
		top = math.max(top, at.Y + part.Size.Y / 2)
		bottom = math.min(bottom, at.Y - part.Size.Y / 2)
		if i < #slot.r15 then
			wide, deep = math.max(wide, part.Size.X), math.max(deep, part.Size.Z)
		end
	end
	return first, CFrame.new(0, (top + bottom) / 2, 0), Vector3.new(wide, top - bottom, deep)
end

-- HIDING WHAT WOULD POKE THROUGH

local function hide(worn: Worn, thing: BasePart | Decal)
	if worn.hidden[thing] == nil then
		worn.hidden[thing] = thing.Transparency
		thing.Transparency = 1
	end
end

local function hideWithDecals(worn: Worn, part: BasePart)
	hide(worn, part)
	for _, d in part:GetDescendants() do
		if d:IsA("Decal") then
			hide(worn, d)
		end
	end
end

-- how much of an accessory's box lies inside the box of a hero piece (0 to 1)
local function overlap(handle: BasePart, piece: BasePart): number
	local rel = piece.CFrame:ToObjectSpace(handle.CFrame)
	local r, u, l, half = rel.RightVector:Abs(), rel.UpVector:Abs(), rel.LookVector:Abs(), handle.Size / 2
	local reach = r * half.X + u * half.Y + l * half.Z
	local limit = piece.Size / 2
	local lo, hi = (rel.Position - reach):Max(-limit), (rel.Position + reach):Min(limit)
	local shared = (hi - lo):Max(Vector3.zero)
	local whole = reach * 2
	return (shared.X * shared.Y * shared.Z) / math.max(whole.X * whole.Y * whole.Z, 0.001)
end

local function hideAccessories(worn: Worn, pieces: { [string]: BasePart })
	for _, accessory in worn.character:GetChildren() do
		if not accessory:IsA("Accessory") or KEEP[accessory.AccessoryType] then
			continue
		end
		local handle = accessory:FindFirstChild("Handle")
		if not handle or not handle:IsA("BasePart") then
			continue
		end
		local against = if ON_HEAD[accessory.AccessoryType] then pieces.Head else pieces.Body
		-- jackets, trousers and other layered clothes are worn outside the body, right where the suit is
		local layered = handle:FindFirstChildWhichIsA("WrapLayer") ~= nil and accessory.AccessoryType ~= Enum.AccessoryType.Hair
		if layered or (against and overlap(handle, against) > 0.12) then
			hideWithDecals(worn, handle)
		end
	end
end

-- PUTTING IT ON AND TAKING IT OFF

local function attach(part: BasePart, to: BasePart, offset: CFrame, holder: Instance)
	part.Anchored = false
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	part.CastShadow = false
	part.Massless = true
	part.RootPriority = -127
	part.CFrame = to.CFrame * offset
	local weld = Instance.new("Weld")
	weld.Part0 = to
	weld.Part1 = part
	weld.C0 = offset
	weld.Parent = part
	part.Parent = holder
end

local function takeOff(worn: Worn)
	if worn.rig then
		Animator.free(worn.rig)
		worn.rig = nil
	end
	worn.holder:Destroy()
	for thing, before in worn.hidden do
		thing.Transparency = before
	end
	table.clear(worn.hidden)
end

local function putHero(worn: Worn, hero: string)
	local rig = Rigs.models[hero]
	if not rig then
		return
	end
	local pieces: { [string]: BasePart } = {}
	for name, data in rig.pieces do
		local slot = SLOTS[name]
		local part, box, size = boxOf(worn.character, worn.joints, slot)
		if part then
			local ratio = size / slot.size
			-- a suit may be stretched to fit, but never squeezed into a string
			local widest = math.max(ratio.X, ratio.Z)
			ratio = Vector3.new(math.max(ratio.X, widest * 0.8), ratio.Y, math.max(ratio.Z, widest * 0.8))
			local piece = Models.piece(hero, name)
			piece.Size = data.size * ratio
			attach(piece, part, box * CFrame.new((data.center - slot.center) * ratio), worn.holder)
			pieces[name] = piece
		end
	end
	for _, name in LIMBS do
		if pieces[name] then
			local slot = SLOTS[name]
			for _, partName in slot.r15 do
				local part = worn.character:FindFirstChild(partName)
				if part and part:IsA("BasePart") then
					hide(worn, part)
				end
			end
			local part = worn.character:FindFirstChild(slot.r6)
			if part and part:IsA("BasePart") then
				hide(worn, part)
			end
		end
	end
	hideAccessories(worn, pieces)
end

-- which way an arm points when it holds the gun, seen from the chest. side: -1 left, 1 right
local function armTurn(side: number, raise: number): CFrame
	return CFrame.Angles(0, side * ARM_INWARD, 0) * CFrame.Angles(raise, 0, 0)
end

local function putGun(worn: Worn, gun: string)
	local rig = Rigs.models[gun]
	local upper, box, size = boxOf(worn.character, worn.joints, SLOTS.ArmR)
	if not rig or not upper then
		return
	end
	local data = rig.pieces.Body
	local k = GUN_SCALE * math.clamp(size.Y / 2, 0.7, 1.5)
	local part = Models.piece(gun, "Body")
	part.Size = data.size * k
	-- the grip sits in the fist, pulled a little towards the middle, and the gun is level when the arm is raised
	local fist = box * CFrame.new(0, -size.Y * 0.42, 0)
	local inward = Vector3.new(-size.X * 0.1, 0, 0)
	local turn = armTurn(1, ARM_RAISE):Inverse()
	local offset = CFrame.new(fist.Position + turn * inward) * turn * CFrame.new((data.center - data.joint) * k)
	attach(part, upper, offset, worn.holder)
	worn.gun = part
	worn.tip = Vector3.new(0, part.Size.Y * 0.12, -part.Size.Z / 2)
	worn.reach = size.Y / 2
end

-- Dresses any avatar right away (may wait for the meshes). Call undress() with the result to put everything back.
function Outfit.dress(character: Model, look: Look): Worn?
	local torso = (character:FindFirstChild("UpperTorso") or character:FindFirstChild("Torso")) :: BasePart?
	local head = character:FindFirstChild("Head") :: BasePart?
	if not torso or not head then
		return nil
	end
	local holder = Instance.new("Model")
	holder.Name = character.Name
	local worn: Worn = {
		character = character,
		look = look,
		holder = holder,
		hidden = {},
		joints = jointsOf(character),
		animator = character:FindFirstChildWhichIsA("Animator", true),
		rig = nil,
		gun = nil,
		tip = Vector3.zero,
		reach = 1,
		kick = 0,
		torso = torso,
		torsoSize = torso.Size,
		head = head,
		headSize = head.Size,
	}
	local ok, problem = pcall(function()
		if look.hero then
			putHero(worn, look.hero)
		end
		if look.gun then
			putGun(worn, look.gun)
		end
	end)
	if not ok then
		takeOff(worn) -- a mesh is missing: better the plain avatar than half a suit
		warn(`[Outfit] {character.Name}: {problem}`)
		return nil
	end
	holder.Parent = stage or workspace
	return worn
end

function Outfit.undress(worn: Worn)
	takeOff(worn)
end

-- HOLDING THE GUN

local function rotate(joint: Joint?, turn: CFrame)
	-- turn = where the moved part should point, seen from the part it hangs on. C0 and C1 are only read.
	if joint then
		local j = joint :: any
		joint.Transform = j.C0.Rotation:Inverse() * turn * j.C1.Rotation
	end
end

local function hold(worn: Worn)
	local animator = worn.animator
	if animator and animator.EvaluationThrottled then
		return -- far away: the animation is not refreshed this frame, so the last pose still stands
	end
	local joints = worn.joints
	local kick = worn.kick
	local hips = (joints.LowerTorso or joints.Torso) :: any
	if hips then
		-- the hips keep bobbing, but the chest stays level and faces where the player aims
		if joints.UpperTorso then
			local tilt = (hips.C0 * hips.Transform * hips.C1:Inverse()).Rotation
			rotate(joints.UpperTorso, tilt:Inverse() * CFrame.Angles(kick * 0.07, 0, 0))
		else
			hips.Transform = CFrame.new(hips.Transform.Position)
		end
	end
	local neck = joints.Head
	if neck then
		neck.Transform = neck.Transform:Lerp(CFrame.identity, 0.7)
	end
	local back = CFrame.new(0, 0, kick * 0.28 * worn.reach)
	local raise = ARM_RAISE + kick * 0.16
	rotate(joints.RightUpperArm or joints["Right Arm"], back * armTurn(1, raise))
	rotate(joints.LeftUpperArm or joints["Left Arm"], back * armTurn(-1, raise))
	rotate(joints.RightLowerArm, CFrame.identity)
	rotate(joints.LeftLowerArm, CFrame.identity)
	rotate(joints.RightHand, CFrame.identity)
	rotate(joints.LeftHand, CFrame.identity)
end

-- the same on top of our own animation: the body goes its way, the chest turns to the target as far as it can,
-- and each arm holds the gun on the target as much as the clip allows
local CHEST_TURN = math.rad(80)

local function blendTo(joint: Joint?, turn: CFrame, weight: number)
	if joint and weight > 0.01 then
		local before = joint.Transform
		rotate(joint, turn)
		joint.Transform = before:Lerp(joint.Transform, weight)
	end
end

Outfit.blend = blendTo

local function holdMoving(worn: Worn, rig: Animator.Rig)
	local joints, kick = worn.joints, worn.kick
	local hips, waist = rig.shown[1].Rotation, rig.shown[2].Rotation
	local twist = math.clamp(-rig.yaw, -CHEST_TURN, CHEST_TURN) * rig.aim
	local body = CFrame.Angles(0, rig.yaw, 0)
	local chest = body * (hips * waist):Lerp(CFrame.identity, rig.level) * CFrame.Angles(0, twist, 0)
	rotate(joints.UpperTorso, (body * hips):Inverse() * chest * CFrame.Angles(kick * 0.07, 0, 0))
	joints.Head.Transform = joints.Head.Transform:Lerp(CFrame.identity, 0.7 * rig.aim)
	-- a target right behind the back: the arm follows the chest instead of going through it
	local missing = math.abs(rig.yaw + twist)
	local reach = math.clamp((2.4 - missing) / 0.7, 0, 1)
	local inside = chest:Inverse() * CFrame.new(0, 0, kick * 0.28 * worn.reach)
	local raise = ARM_RAISE + kick * 0.16
	local right, left = rig.right * reach, rig.left * reach
	blendTo(joints.RightUpperArm, inside * armTurn(1, raise), right)
	blendTo(joints.RightLowerArm, CFrame.identity, right)
	blendTo(joints.RightHand, CFrame.identity, right)
	blendTo(joints.LeftUpperArm, inside * armTurn(-1, raise), left)
	blendTo(joints.LeftLowerArm, CFrame.identity, left)
	blendTo(joints.LeftHand, CFrame.identity, left)
end

local function preSimulation(dt: number)
	for player, wearer in wearers do
		local worn = wearer.worn
		if worn and worn.gun then
			worn.kick *= math.exp(-dt * 15)
			local rig = worn.rig
			if rig then
				Animator.step(rig, dt)
				holdMoving(worn, rig)
				local overlay = Outfit.overlays[player]
				if overlay then
					overlay(worn)
				end
			elseif player:GetAttribute("Down") ~= true then
				hold(worn)
			end
		end
	end
end

-- a kick of the arms, 1 = a normal shot
function Outfit.recoil(player: Player, strength: number)
	local wearer = wearers[player]
	local worn = wearer and wearer.worn
	if worn then
		worn.kick = math.min(math.max(worn.kick, 0) + strength, 1.8)
	end
end

function Outfit.wornBy(player: Player): Worn?
	local wearer = wearers[player]
	return wearer and wearer.worn
end

-- tip of the gun in world space, nil while no gun is out
function Outfit.muzzle(player: Player): Vector3?
	local wearer = wearers[player]
	local worn = wearer and wearer.worn
	local gun = worn and worn.gun
	if worn and gun and gun.Parent then
		return gun.CFrame * worn.tip
	end
	return nil
end

-- WATCHING THE PLAYERS

local function known(name: any): string?
	return if type(name) == "string" and Rigs.models[name] then name else nil
end

local function strip(wearer: Wearer)
	if wearer.worn then
		takeOff(wearer.worn)
		wearer.worn = nil
	end
end

local function clearConns(list: { RBXScriptConnection })
	for _, c in list do
		c:Disconnect()
	end
	table.clear(list)
end

local function isWhole(character: Model): boolean
	-- streamed in and assembled: every slot can be measured
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if not humanoid or not character:FindFirstChild("HumanoidRootPart") or not character:FindFirstChild("Head") then
		return false
	end
	local r15 = humanoid.RigType == Enum.HumanoidRigType.R15
	for _, slot in SLOTS do
		if r15 then
			for _, name in slot.r15 do
				if not character:FindFirstChild(name) then
					return false
				end
			end
		elseif not character:FindFirstChild(slot.r6) then
			return false
		end
	end
	return true
end

local function watchBody(wearer: Wearer, character: Model?)
	clearConns(wearer.bodyConns)
	strip(wearer)
	wearer.character = character
	wearer.dirty = true
	if character then
		local function touched(child: Instance)
			if child:IsA("BasePart") or child:IsA("Accessory") then
				wearer.dirty = true
			end
		end
		table.insert(wearer.bodyConns, character.ChildAdded:Connect(touched))
		table.insert(wearer.bodyConns, character.ChildRemoved:Connect(touched))
	end
end

local function refresh(player: Player, wearer: Wearer)
	if wearer.building then
		return
	end
	local character = player.Character
	if character ~= wearer.character then
		watchBody(wearer, character)
	end
	if not character or not character:IsDescendantOf(workspace) or not isWhole(character) then
		strip(wearer)
		wearer.dirty = true
		return
	end
	local hero = known(player:GetAttribute("Hero"))
	local gun = if player:GetAttribute("Armed") == true then known(player:GetAttribute("Gun")) else nil
	local worn = wearer.worn
	if
		worn
		and not wearer.dirty
		and worn.look.hero == hero
		and worn.look.gun == gun
		and worn.torso.Size == worn.torsoSize
		and worn.head.Size == worn.headSize
	then
		return
	end
	if not Models.ready() then
		return
	end
	wearer.dirty = false
	wearer.building = true
	strip(wearer)
	if hero or gun then
		local result = Outfit.dress(character, { hero = hero, gun = gun })
		if result then
			if wearers[player] == wearer and player.Character == character then
				wearer.worn = result
				if result.gun then
					result.rig = Animator.new(character, result.joints)
				end
			else
				takeOff(result) -- left or respawned while the meshes were loading
			end
		end
	end
	wearer.building = false
end

local function onPlayer(player: Player)
	if wearers[player] then
		return
	end
	local wearer: Wearer = { worn = nil, dirty = true, building = false, conns = {}, bodyConns = {}, character = nil }
	wearers[player] = wearer
	local function now()
		refresh(player, wearer)
	end
	for _, name in { "Hero", "Gun", "Armed" } do
		table.insert(wearer.conns, player:GetAttributeChangedSignal(name):Connect(now))
	end
	table.insert(wearer.conns, player.CharacterAdded:Connect(now))
	table.insert(
		wearer.conns,
		player.CharacterRemoving:Connect(function()
			watchBody(wearer, nil)
		end)
	)
	table.insert(
		wearer.conns,
		player.CharacterAppearanceLoaded:Connect(function()
			wearer.dirty = true
			now()
		end)
	)
	task.spawn(now)
end

local function offPlayer(player: Player)
	local wearer = wearers[player]
	if wearer then
		wearers[player] = nil
		clearConns(wearer.conns)
		clearConns(wearer.bodyConns)
		strip(wearer)
	end
end

function Outfit.init()
	local folder = Instance.new("Folder")
	folder.Name = "Outfits"
	folder.Parent = workspace
	stage = folder

	Players.PlayerAdded:Connect(onPlayer)
	Players.PlayerRemoving:Connect(offPlayer)
	for _, player in Players:GetPlayers() do
		onPlayer(player)
	end
	RunService.PreSimulation:Connect(preSimulation)

	-- catches what has no event: parts streaming in and out, late body scaling, meshes that were not ready yet
	task.spawn(function()
		while true do
			task.wait(CHECK_EVERY)
			for player, wearer in wearers do
				task.spawn(refresh, player, wearer)
			end
		end
	end)
end

return Outfit
