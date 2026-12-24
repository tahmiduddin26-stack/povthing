--!strict
-- The coaster rail on the edge of the rooftop hub: jump at it from anywhere and grind round the whole roof, over hills at the back,
-- until you jump off. Every lap makes it faster. Only this client draws and uses it, team mates see the pose (server/MoveRelay).
-- The line itself: HubLayout.track. The invisible walls stand in its way, so they let the rider through while they ride.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local HubLayout = require(Shared.HubLayout)
local Models = require(Shared.Models)
local ArenaGear = require(script.Parent.Game.ArenaGear)
local Bus = require(script.Parent.Bus)
local CameraRig = require(script.Parent.Game.CameraRig)
local Movement = require(script.Parent.Game.Movement)
local Parkour = require(script.Parent.Game.Parkour)
local State = require(script.Parent.State)

local HubRail = {}

local RAIL, POST = Color3.fromHex("FFD23F"), Color3.fromHex("FF5FA8")
local PIECES = 64
local POSTS = 32
local SNAP = 4.6 -- studs to the side that still catch the rail
local BELOW, ABOVE = 3.4, 3 -- feet this far under or over it
local REST = 0.5 -- seconds after a ride before the next one
local SAFE = 0.6 -- a rider who jumped off is back behind the walls by then

local player = Players.LocalPlayer
local folder: Folder? = nil
local riding = false
local offAt = -10
local through = false -- the walls are open
local laps = 0

local function world(s: number): Vector3
	return HubLayout.track(s) + Vector3.yAxis * HubLayout.FLOOR
end

local function build()
	local home = Instance.new("Folder")
	home.Name = "HubRail"
	folder = home
	local long = HubLayout.TRACK_LENGTH / PIECES
	for i = 0, PIECES - 1 do
		local a, b = world(i * long), world((i + 1) * long)
		local frame = ArenaGear.along((a + b) / 2, b - a) * CFrame.new(0, -1, 0)
		ArenaGear.piece("ParkRail", "Body", frame, Vector3.new((b - a).Magnitude / 16 * 1.02, 1, 1), RAIL, home)
	end
	for i = 0, POSTS - 1 do
		local top = HubLayout.track(i * HubLayout.TRACK_LENGTH / POSTS)
		local low = 3 -- inside the railing
		local tall = math.max(top.Y - 1 - low, 0.5)
		ArenaGear.plain(Vector3.new(1, tall, 1), CFrame.new(top.X, HubLayout.FLOOR + low + tall / 2, top.Z), POST, home)
	end
	home.Parent = workspace
end

local function setWalls(open: boolean)
	if through ~= open then
		through = open
		local hub = workspace:FindFirstChild("Hub") -- looked up each time: they may load after this script
		for _, wall in if hub then hub:GetDescendants() else {} do
			if wall.Name == "EdgeWall" and wall:IsA("BasePart") then
				wall.CanCollide = not open
			end
		end
	end
end

local function here(): boolean
	return player:GetAttribute("RunId") == nil and State.run == nil
end

-- the closest place on the rail: how far along
local function closest(at: Vector3): number
	local best, bestGap = 0, math.huge
	local steps = 160
	for i = 0, steps - 1 do
		local s = i / steps * HubLayout.TRACK_LENGTH
		local p = HubLayout.track(s)
		local gap = (p.X - at.X) ^ 2 + (p.Z - at.Z) ^ 2
		if gap < bestGap then
			best, bestGap = s, gap
		end
	end
	return best
end

local function onLap()
	laps += 1
	Bus.fire("SwingLaunch", Movement.position)
	Bus.fire("Flow", { level = math.min(laps, 5), position = Movement.position })
end

local function tryStart(root: BasePart)
	local v = root.AssemblyLinearVelocity
	local at = Movement.position - Vector3.yAxis * HubLayout.FLOOR
	local half = HubLayout.HALF
	-- cheap test first: not even close to the edge, or standing on the floor
	if at.Y < 1.5 or math.max(math.abs(at.X) - half.X, math.abs(at.Z) - half.Y) < -SNAP - 3 then
		return
	end
	local s = closest(at)
	local p = HubLayout.track(s)
	if Vector2.new(p.X - at.X, p.Z - at.Z).Magnitude > SNAP or at.Y < p.Y - BELOW or at.Y > p.Y + ABOVE or v.Y > 30 then
		return
	end
	local way = HubLayout.track(s + 1) - p
	local wish = if v.Magnitude > 4 then v else Movement.facing
	laps = 0
	if Parkour.grind(world, HubLayout.TRACK_LENGTH, s, if wish:Dot(way) >= 0 then 1 else -1, onLap) then
		riding = true
		setWalls(true)
	end
end

local function step()
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not folder or not root or not here() then
		riding = false
		setWalls(false)
		return
	end
	local now = os.clock()
	if riding then
		if Parkour.locked == "Track" then
			CameraRig.setPull(1.18)
			return
		end
		riding, offAt = false, now
		CameraRig.setPull(1)
	end
	if through then
		local at, half = root.Position, HubLayout.HALF
		local edge = HubLayout.RAIL_DEPTH + 1.2
		local x, z = math.clamp(at.X, -half.X + edge, half.X - edge), math.clamp(at.Z, -half.Y + edge, half.Y - edge)
		if x == at.X and z == at.Z then
			setWalls(false)
		elseif now - offAt > SAFE then
			root.CFrame += Vector3.new(x - at.X, 0, z - at.Z)
			setWalls(false)
		end
	elseif Parkour.locked == nil and now - offAt > REST then
		tryStart(root)
	end
end

function HubRail.init()
	task.spawn(function()
		Models.waitReady()
		build()
	end)
	player:GetAttributeChangedSignal("RunId"):Connect(function()
		if folder then
			folder.Parent = if here() then workspace else nil
		end
	end)
	RunService.PreRender:Connect(step)
end

return HubRail
