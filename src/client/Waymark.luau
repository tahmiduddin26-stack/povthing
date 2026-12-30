--!strict
-- "Go there": a ring on the floor, an arrow that bounces over it, and dots that run from the hero to it. For client/Coach.
-- Waymark.set(position, radius)   Waymark.set(nil)   there is only one. `position` lies on the ground it stands on

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Waymark = {}

local GOLD = Color3.fromHex("FFD23C")
local DOTS = 7
local STEP = 4.5 -- studs between two dots
local PACE = 9 -- studs a second
local NEAR = 6 -- no dots this close to the place
local ARROW = 7.5 -- studs over the ground
local AWAY = CFrame.new(0, -5000, 0)

local folder: Folder? = nil
local disc: Part, ring: Part, shaft: Part, left: WedgePart, right: WedgePart
local dots: { Part } = {}
local goal: Vector3? = nil
local wide = 5
local connection: RBXScriptConnection? = nil

local function part(class: string, size: Vector3, clear: number, shape: Enum.PartType?): any
	local p: any = Instance.new(class)
	if shape then
		p.Shape = shape
	end
	p.Size = size
	p.Color = GOLD
	p.Material = Enum.Material.Neon
	p.Transparency = clear
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.CFrame = AWAY
	p.Parent = folder
	return p
end

local function build()
	local f = Instance.new("Folder")
	f.Name = "Waymark"
	f.Parent = workspace
	folder = f
	disc = part("Part", Vector3.new(0.1, 1, 1), 0.72, Enum.PartType.Cylinder)
	ring = part("Part", Vector3.new(0.12, 1, 1), 0.5, Enum.PartType.Cylinder)
	shaft = part("Part", Vector3.new(1.3, 2.4, 1), 0)
	left = part("WedgePart", Vector3.new(1, 2, 1.8), 0)
	right = part("WedgePart", Vector3.new(1, 2, 1.8), 0)
	for i = 1, DOTS do
		dots[i] = part("Part", Vector3.new(0.12, 1.5, 1.5), 0.15, Enum.PartType.Cylinder)
	end
end

local FLAT = CFrame.Angles(0, 0, math.pi / 2)
-- the two halves of the tip: wedges upside down, their high sides together
local LEFT = CFrame.fromMatrix(Vector3.new(-0.9, -0.3, 0), Vector3.zAxis, -Vector3.yAxis, Vector3.xAxis)
local RIGHT = CFrame.fromMatrix(Vector3.new(0.9, -0.3, 0), -Vector3.zAxis, -Vector3.yAxis, -Vector3.xAxis)

local function step()
	local at = goal
	if not at then
		return
	end
	local now = os.clock()
	local beat = (now * 1.1) % 1
	disc.Size = Vector3.new(0.1, wide * 2, wide * 2)
	disc.CFrame = CFrame.new(at + Vector3.new(0, 0.2, 0)) * FLAT
	ring.Size = Vector3.new(0.12, wide * 2 * beat, wide * 2 * beat)
	ring.Transparency = 0.35 + 0.65 * beat
	ring.CFrame = CFrame.new(at + Vector3.new(0, 0.26, 0)) * FLAT
	-- flat to the camera
	local _, turned = workspace.CurrentCamera.CFrame:ToOrientation()
	local tip = CFrame.new(at + Vector3.new(0, ARROW + math.abs(math.sin(now * 4)) * 1.8, 0)) * CFrame.Angles(0, turned, 0) * CFrame.Angles(-0.35, 0, 0)
	shaft.CFrame = tip * CFrame.new(0, 1.9, 0)
	left.CFrame = tip * LEFT
	right.CFrame = tip * RIGHT

	local character = Players.LocalPlayer.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	local way = if root then (at - root.Position) * Vector3.new(1, 0, 1) else Vector3.zero
	local far = way.Magnitude
	for i, dot in dots do
		local along = 3 + (i - 1) * STEP + now * PACE % STEP
		if root and along < far - NEAR + 1 then
			local ground = root.Position.Y - 2.8
			dot.CFrame = CFrame.new(root.Position.X + way.X / far * along, ground, root.Position.Z + way.Z / far * along) * FLAT
		else
			dot.CFrame = AWAY
		end
	end
end

function Waymark.set(position: Vector3?, radius: number?)
	goal, wide = position, radius or 5
	if position then
		if not folder then
			build()
		end
		connection = connection or RunService.PreRender:Connect(step)
	else
		if connection then
			connection:Disconnect()
			connection = nil
		end
		if folder then
			folder:Destroy()
			folder = nil
			table.clear(dots)
		end
	end
end

return Waymark
