-- Scene kit for thumbnails made in Studio. Lives as ModuleScript `Kit` in a temporary folder workspace.ThumbTmp. See README.md
local K = {}
local Rigs = require(game:GetService("ReplicatedStorage").Shared.Rigs)
local root = workspace.ThumbTmp
local packs = root:FindFirstChild("Packs")
local rad, V, C = math.rad, Vector3.new, Color3.fromRGB
K.GREEN, K.SKY = C(70, 205, 55), C(120, 200, 255)
local sun = V(-0.558, 0, -0.399).Unit
local z = (CFrame.Angles(0, rad(28), 0) * sun).Unit
local x = V(0, 1, 0):Cross(z)
function K.A(a, b, c) return CFrame.Angles(rad(a or 0), rad(b or 0), rad(c or 0)) end
local A = K.A
function K.scene(i, floor)
	local n = string.format("S%02d", i)
	if root:FindFirstChild(n) then root[n]:Destroy() end
	local f = Instance.new("Folder") f.Name = n f.Parent = root
	local o = V(6000 + (i % 6) * 3500, 500, 6000 + (i // 6) * 3500)
	local S = { f = f, cf = CFrame.fromMatrix(o, x, V(0, 1, 0), z), i = i }
	if floor ~= false then
		for ix = -4, 4 do for iz = -4, 0 do S.floor = K.block(S, V(400, 2, 400), V(ix * 400, -1, iz * 400 + 150), floor or K.GREEN) end end
	end
	
	return S
end
function K.part(S, size, pos, col, rot, shape)
	local p = Instance.new("Part") p.Anchored = true p.CanCollide = false p.Size = size p.Color = col p.Material = Enum.Material.SmoothPlastic
	if shape then p.Shape = shape end
	p.CFrame = S.cf * CFrame.new(pos) * (rot or CFrame.identity) p.Parent = S.f return p
end
function K.block(S, size, pos, col, rot)
	local p = workspace.Baseplate:Clone() p.Anchored = true p.Size = size p.Color = col p.CFrame = S.cf * CFrame.new(pos) * (rot or CFrame.identity)
	local t = p:FindFirstChildOfClass("Texture") t.Texture = "rbxassetid://97312918832868" t.StudsPerTileU = 2.6 t.StudsPerTileV = 2.6 t.Transparency = 0
	if t and size.Y > 2.5 then for _, face in { "Front", "Back", "Left", "Right" } do local c = t:Clone() c.Face = Enum.NormalId[face] c.Parent = p end end
	p.Parent = S.f return p
end
function K.oval(S, parent, cf, size, col)
	local p = Instance.new("Part") p.Anchored = true p.CanCollide = false p.CastShadow = false p.Material = Enum.Material.SmoothPlastic p.Color = col p.Size = size
	local m = Instance.new("SpecialMesh") m.MeshType = Enum.MeshType.Sphere m.Parent = p p.CFrame = cf p.Parent = parent return p
end
function K.line(m, col, fill, ft)
	local h = Instance.new("Highlight") h.FillTransparency = ft or 1 h.FillColor = fill or C(255, 255, 255) h.OutlineColor = col h.OutlineTransparency = 0 h.DepthMode = Enum.HighlightDepthMode.Occluded h.Adornee = m h.Parent = m return h
end
function K.lamp(S, pos, bright, range, col)
	local p = K.part(S, V(1, 1, 1), pos, C(255, 255, 255)) p.Transparency = 1
	local l = Instance.new("PointLight") l.Brightness = bright l.Range = range l.Color = col or C(255, 246, 230) l.Shadows = false l.Parent = p
end
function K.monster(S, name, pos, look, h, turn, o)
	o = o or {}
	local rig = Rigs.models[name] local k = h / rig.height
	local at = S.cf * CFrame.new(pos)
	if look then at = CFrame.lookAt(at.Position, (S.cf * CFrame.new(look.X, pos.Y, look.Z)).Position) end
	at *= (o.rot or CFrame.identity) if o.at then at = S.cf * o.at end
	local g = Instance.new("Model") g.Name = name
	local function joint(piece)
		local d = rig.pieces[piece] local t = turn and turn[piece] or CFrame.identity
		local own = CFrame.new(d.joint) * t * CFrame.new(-d.joint)
		return d.parent and joint(d.parent) * own or own
	end
	for piece, d in rig.pieces do
		if not (o.only and not table.find(o.only, piece)) then
			local src = packs[rig.set]:FindFirstChild(name .. "__" .. piece, true)
			if src then
				local p = src:Clone() p.Anchored = true p.CanCollide = false p.Color = C(255, 255, 255) p.Material = Enum.Material.SmoothPlastic p.Size = d.size * k
				local c = joint(piece) * CFrame.new(d.center)
				p.CFrame = at * (c.Rotation + c.Position * k) p.Parent = g
				if o.paint then p.TextureID = "" p.Color = o.paint for _, q in p:GetChildren() do q:Destroy() end end
			end
		end
	end
	g.Parent = S.f
	if o.line then K.line(g, o.line) end
	return g
end
function K.crowd(S, name, h, x0, x1, z0, z1, gap, look, skip, seed, o)
	local r = Random.new(seed or 5) local n, row = 0, 0
	local q = z0
	while q > z1 do
		local px = x0 + (row % 2) * gap / 2
		while px < x1 do
			local a, b = px + r:NextNumber(-0.17, 0.17) * gap, q + r:NextNumber(-0.17, 0.17) * gap
			if not (skip and skip(a, b)) then
				K.monster(S, name, V(a, 0, b), look or V(a * 0.4, 0, 60), h * r:NextNumber(0.9, 1.12), nil, o) n += 1
				if n % 25 == 0 then task.wait() end
			end
			px += gap
		end
		q -= gap * 0.9 row += 1
	end
	return n
end
local W, BLK = C(255, 255, 255), C(0, 0, 0)
local function face(S, m, h, kind)
	local s = h.Size.X / 2
	local function ov(x, y, z, w, hh, col, yaw, roll) K.oval(S, m, h.CFrame * CFrame.new(x * s, y * s, -z * s) * A(0, yaw or 0, roll or 0), V(w * s, hh * s, 0.07 * s), col) end
	if kind == "happy" then -- the avatar's own dot eyes and smile
		for _, q in { -1, 1 } do ov(q * 0.34, 0.14, 0.97, 0.2, 0.36, BLK, -q * 20) end
		ov(0, -0.38, 1.0, 0.7, 0.4, BLK) ov(0, -0.29, 1.03, 0.76, 0.38, h.Color)
		return
	end
	local big = kind == "shock"
	if kind == "grin" then
		for _, q in { -1, 1 } do ov(q * 0.34, 0.12, 0.94, 0.17, 0.34, BLK, -q * 20) end
		ov(0, -0.4, 1.0, 0.72, 0.52, BLK) ov(0, -0.4, 1.03, 0.62, 0.42, C(150, 25, 45)) ov(0, -0.3, 1.04, 0.62, 0.24, W) ov(0, -0.13, 1.05, 0.84, 0.28, h.Color)
		return
	end
	for _, q in { -1, 1 } do
		ov(q * 0.37, 0.13, 0.92, big and 0.5 or 0.42, big and 0.62 or 0.5, BLK, -q * 20) ov(q * 0.37, 0.13, 0.95, big and 0.42 or 0.34, big and 0.54 or 0.42, W, -q * 20)
		ov(q * 0.37 + (kind == "side" and 0.09 or 0) - (kind == "sideL" and 0.09 or 0), kind == "down" and 0.0 or 0.11, 0.985, 0.13, 0.17, BLK, -q * 20)
		if kind == "angry" then ov(q * 0.36, 0.42, 0.97, 0.5, 0.13, BLK, -q * 18, q * 22) end
		if big or kind == "down" then ov(q * 0.38, 0.55, 0.9, 0.34, 0.08, BLK, -q * 18, -q * 16) end
	end
	if kind == "angry" then ov(0, -0.44, 1.0, 0.6, 0.34, BLK) ov(0, -0.44, 1.03, 0.5, 0.22, W)
	else ov(0, -0.45, 1.0, big and 0.5 or 0.42, big and 0.62 or 0.5, BLK) ov(0, -0.6, 1.035, 0.34, 0.2, C(230, 50, 70)) end
end
K.pose = {
	panic = { Waist = A(-10), Neck = A(5), LeftShoulder = A(150, 0, -28), LeftElbow = A(20), RightShoulder = A(130, 0, 32), RightElbow = A(30), LeftHip = A(30, 0, -14), LeftKnee = A(-40), RightHip = A(-15, 0, 14), RightKnee = A(-20) },
	fall = { Waist = A(-14), Neck = A(12), LeftShoulder = A(160, 0, -45), LeftElbow = A(15), RightShoulder = A(120, 0, 60), RightElbow = A(15), LeftHip = A(55, 0, -20), LeftKnee = A(-60), RightHip = A(10, 0, 25), RightKnee = A(-50) },
	aim = { RightShoulder = A(82, 0, -12), RightElbow = A(8), LeftShoulder = A(80, 0, 34), LeftElbow = A(12), LeftHip = A(18, 0, -10), LeftKnee = A(-22), RightHip = A(-16, 0, 12), RightKnee = A(-10) },
	lift = { Waist = A(-4), LeftShoulder = A(172, 0, -14), RightShoulder = A(172, 0, 14), LeftHip = A(8, 0, -14), RightHip = A(-6, 0, 14), LeftKnee = A(-12), RightKnee = A(-10) },
	stand = { LeftShoulder = A(6, 0, -10), RightShoulder = A(6, 0, 10), LeftElbow = A(12), RightElbow = A(12), LeftHip = A(0, 0, -4), RightHip = A(0, 0, 4) },
	point = { LeftShoulder = A(6, 0, -12), LeftElbow = A(20), RightShoulder = A(95, 0, 20), RightElbow = A(4), LeftHip = A(0, 0, -7), RightHip = A(-10, 0, 7) },
	selfie = { Waist = A(4), RightShoulder = A(95, 0, 8), RightElbow = A(5), LeftShoulder = A(14, 0, -22), LeftElbow = A(70), LeftHip = A(0, 0, -6), RightHip = A(0, 0, 6) },
	climb = { Waist = A(-6), Neck = A(14), LeftShoulder = A(165, 0, -8), LeftElbow = A(10), RightShoulder = A(110, 0, 8), RightElbow = A(50), LeftHip = A(20, 0, -8), LeftKnee = A(-30), RightHip = A(85, 0, 10), RightKnee = A(-85) },
	hide = { Waist = A(6), LeftShoulder = A(40, 0, 6), LeftElbow = A(70), RightShoulder = A(40, 0, -6), RightElbow = A(100), LeftHip = A(70, 0, -8), LeftKnee = A(-95), RightHip = A(50, 0, 8), RightKnee = A(-90) },
	run = { Waist = A(-8), Neck = A(6), LeftShoulder = A(85, 0, -14), LeftElbow = A(80), RightShoulder = A(-45, 0, 14), RightElbow = A(80), LeftHip = A(-35, 0, -3), LeftKnee = A(-55), RightHip = A(65, 0, 3), RightKnee = A(-60) },
	hang = { Waist = A(-4), Neck = A(20), LeftShoulder = A(178, 0, -4), RightShoulder = A(70, 0, 60), RightElbow = A(30), LeftHip = A(10, 0, -10), LeftKnee = A(-30), RightHip = A(40, 0, 12), RightKnee = A(-60) },
	reach = { Waist = A(4), Neck = A(-10), LeftShoulder = A(172, 0, 4), RightShoulder = A(120, 0, 50), RightElbow = A(70), LeftHip = A(-4, 0, -10), RightHip = A(-4, 0, 12), LeftKnee = A(-8), RightKnee = A(-40) },
}
function K.boy(S, pos, yaw, pose, kind, o)
	o = o or {}
	local d = Instance.new("HumanoidDescription")
	d.HairAccessory = "63690008" d.Shirt = o.girl and 144076436 or 144076358 d.Pants = o.girl and 144076512 or 144076760
	for _, p in { "HeadColor", "TorsoColor", "LeftArmColor", "RightArmColor", "LeftLegColor", "RightLegColor" } do d[p] = C(242, 243, 243) end
	local m = game:GetService("Players"):CreateHumanoidModelFromDescription(d, Enum.HumanoidRigType.R15)
	m.Name = "Boy" m:ScaleTo(o.scale or 1.7)
	local L = {}
	for _, j in m:GetDescendants() do if j:IsA("AnimationConstraint") then table.insert(L, { n = j.Name, pa = j.Attachment0.Parent, pb = j.Attachment1.Parent, a = j.Attachment0.CFrame, b = j.Attachment1.CFrame }) end end
	local acc = m:FindFirstChildOfClass("Accessory") local h = acc.Handle local at = h:FindFirstChildOfClass("Attachment") local hl, hr = at.CFrame, m.Head[at.Name].CFrame
	for _, q in m:GetDescendants() do if q:IsA("BasePart") then q.Anchored = true q.CanCollide = false end end
	for _, q in m:GetDescendants() do if q:IsA("Constraint") or q:IsA("WeldConstraint") or q:IsA("JointInstance") or q:IsA("Attachment") or q:IsA("NoCollisionConstraint") or q:IsA("LuaSourceContainer") then q:Destroy() end end
	local P = table.clone(K.pose[pose] or pose) for k, v in o.pose or {} do P[k] = v end
	local r = m.HumanoidRootPart
	r.CFrame = S.cf * CFrame.new(pos) * (o.tilt or CFrame.identity) * A(0, 180 + yaw, 0)
	local done = { [r] = true }
	for _ = 1, 16 do for _, j in L do if done[j.pa] and not done[j.pb] then j.pb.CFrame = j.pa.CFrame * j.a * (P[j.n] or CFrame.identity) * j.b:Inverse() done[j.pb] = true end end end
	h.CFrame = m.Head.CFrame * hr * hl:Inverse()
	if not o.mid then
		local low = math.huge
		for _, q in m:GetChildren() do if q:IsA("BasePart") and q ~= r then local c, e = q.CFrame, q.Size / 2 low = math.min(low, c.Y - math.abs(c.RightVector.Y) * e.X - math.abs(c.UpVector.Y) * e.Y - math.abs(c.LookVector.Y) * e.Z) end end
		local up = V(0, (S.cf * pos).Y - low, 0)
		for _, q in m:GetDescendants() do if q:IsA("BasePart") then q.CFrame += up end end
	end
	m.Head.TextureID = ""
	face(S, m, m.Head, kind or "shock")
	if o.girl then
		local s = m.Head.Size.X
		for i, q in { { 0.66, 0.95, 0.42 }, { 0.92, 0.78, 0.4 }, { 1.16, 0.52, 0.34 } } do K.oval(S, m, m.Head.CFrame * CFrame.new(0, q[1] * s, 0.12 * s) * A(8), V(q[2] * s, q[3] * s, q[2] * s), i == 2 and C(200, 60, 30) or C(230, 80, 35)) end
	end
	m.Humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	m.Parent = S.f task.wait() task.wait() for _, q in m:GetDescendants() do if q:IsA("NoCollisionConstraint") or q:IsA("Weld") or q:IsA("Animator") or q:IsA("FaceControls") then q:Destroy() end end
	K.line(m, o.line or W, W, 0.9)
	return m
end
function K.item(S, name, cf, k, line)
	local rig = Rigs.models[name] local g = Instance.new("Model") g.Name = name
	for piece, d in rig.pieces do
		local src = packs[rig.set]:FindFirstChild(name .. "__" .. piece, true)
		local p = src:Clone() p.Anchored = true p.CanCollide = false p.Color = W p.Material = Enum.Material.SmoothPlastic p.Size = d.size * k
		p.CFrame = cf * CFrame.new(d.center * k) p.Parent = g
	end
	g.Parent = S.f if line then K.line(g, line) end return g
end
function K.gun(S, m, name, dir, k, off)
	local d = Rigs.models[name].pieces.Body
	local w = S.cf:VectorToWorldSpace(dir) local hand = m.RightHand.Position + S.cf:VectorToWorldSpace(off or V(0, 0, 0))
	return K.item(S, name, CFrame.lookAt(hand, hand + w) * CFrame.new(-d.joint * k), k)
end
-- camera: local eye and target -> world numbers for the screenshot
function K.cam(S, e, t)
	local a, b = S.cf * e, S.cf * t
	return string.format("%d: [%.2f, %.2f, %.2f] -> [%.2f, %.2f, %.2f]", S.i, a.X, a.Y, a.Z, b.X, b.Y, b.Z)
end
-- the point of a model behind a pixel of the 1744x1080 screenshot (camera e -> t, 50 degrees)
function K.hit(S, m, e, t, px, py)
	local cf = CFrame.lookAt(S.cf * e, S.cf * t) local h = math.tan(rad(25))
	local d = (cf.RightVector * ((px - 872) / 540 * h) + cf.UpVector * ((540 - py) / 540 * h) + cf.LookVector).Unit
	local p = RaycastParams.new() p.FilterType = Enum.RaycastFilterType.Include p.FilterDescendantsInstances = { m }
	local r = workspace:Raycast(cf.Position, d * 2000, p) return r and r.Position, d
end
-- heavy angry brow (or a glowing eye) between two pixels
function K.brow(S, m, e, t, a, b, w, col, neon, near)
	local p, d = K.hit(S, m, e, t, a[1], a[2]) local q, d2 = K.hit(S, m, e, t, b[1], b[2])
	p = p or q q = q or p if not p then return "miss" end
	local o0 = S.cf * e local r = math.min((p - o0).Magnitude, (q - o0).Magnitude) - (near or w * 0.3)
	p, q = o0 + d * r, o0 + d2 * r
	local x0 = K.oval(S, m, CFrame.lookAt((p + q) / 2, q), V(w, w, (p - q).Magnitude), col) if neon then x0.Material = Enum.Material.Neon end
end
function K.sweep() for _, b in root:GetDescendants() do if b.Name == "Boy" then for _, q in b:GetDescendants() do if q:IsA("Constraint") or q:IsA("NoCollisionConstraint") or q:IsA("Attachment") or q:IsA("JointInstance") or q:IsA("Animator") or q:IsA("WrapTarget") then q:Destroy() end end end end end
return K
