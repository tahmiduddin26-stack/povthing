--!strict
--!native
-- Experience gems on the floor. Every player sees their own copies and walks over them.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Models = require(Shared.Models)
local Protocol = require(Shared.Protocol)
local Remotes = require(Shared.Remotes)
local Bus = require(script.Parent.Parent.Bus)
local Sight = require(script.Parent.Sight)

type Gem = { id: number, kind: number, part: BasePart, x: number, y: number, z: number, vy: number, speed: number, flying: boolean, turn: number }

local Pickups = {}
local MAX = 220
local AWAY = CFrame.new(0, -5000, 0)
local SPARE = 4 -- studs around the picture where gems still turn

local gems: { Gem } = {}
local here = Vector3.zero -- the hero, seen from the origin
local pools: { { BasePart } } = {}
local folder: Folder? = nil
local origin = Vector3.zero
local collected: { number } = {}
local sendAt = 0
local parts: { BasePart } = {}
local beat = 0 -- gems that only turn take turns: half of them each frame
local frames: { CFrame } = {}

function Pickups.start(at: Vector3)
	Pickups.clear()
	origin = at
	local f = Instance.new("Folder")
	f.Name = "Pickups"
	f.Parent = workspace
	folder = f
end

function Pickups.clear()
	table.clear(gems)
	table.clear(pools)
	table.clear(collected)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

function Pickups.drop(id: number, kind: number, x: number, y: number, z: number)
	if not folder then
		return
	end
	pools[kind] = pools[kind] or {}
	local part = table.remove(pools[kind])
	if not part then
		local fresh = Models.piece(GameConfig.Gems[kind].model, "Body")
		fresh.Size *= 1.7 -- readable from high above
		fresh.Parent = folder
		part = fresh
	end
	table.insert(gems, {
		id = id,
		kind = kind,
		part = part :: BasePart,
		x = x + math.random() * 2 - 1,
		y = y + 2,
		z = z + math.random() * 2 - 1,
		vy = 22,
		speed = 0,
		flying = false,
		turn = math.random() * 6,
	})
	if #gems > MAX then
		gems[1].flying = true -- too many on the floor: the oldest one flies to you
	end
end

-- everything flies to the player (boss down, magnet)
-- the closest one that still lies there, for the arrow of client/Coach
function Pickups.nearest(): Vector3?
	local best: Gem?, bestD = nil, math.huge
	for _, g in gems do
		local d = (g.x - here.X) ^ 2 + (g.z - here.Z) ^ 2
		if not g.flying and d < bestD then
			best, bestD = g, d
		end
	end
	return if best then origin + Vector3.new(best.x, math.max(best.y - 2, 0), best.z) else nil
end

function Pickups.pullAll()
	for _, g in gems do
		g.flying = true
	end
end

function Pickups.step(dt: number, player: Vector3, magnet: number)
	table.clear(parts)
	table.clear(frames)
	beat = 1 - beat
	local px, py, pz = player.X - origin.X, player.Y - origin.Y, player.Z - origin.Z
	here = player - origin
	local reach = magnet * magnet
	for i = #gems, 1, -1 do
		local g = gems[i]
		local dx, dy, dz = px - g.x, py - g.y, pz - g.z
		local flat = dx * dx + dz * dz
		if g.flying then
			g.speed = math.min(g.speed + 190 * dt, 150)
			local d = math.sqrt(flat + dy * dy)
			local move = g.speed * dt
			if d <= move + 1.6 then
				gems[i] = gems[#gems]
				gems[#gems] = nil
				table.insert(collected, g.id)
				g.part.CFrame = AWAY
				table.insert(pools[g.kind], g.part)
				Bus.fire("XpGain", GameConfig.Gems[g.kind].xp)
				continue
			end
			g.x += dx / d * move
			g.y += dy / d * move
			g.z += dz / d * move
		else
			if g.vy ~= 0 then
				g.vy -= 90 * dt
				g.y += g.vy * dt
				if g.y <= 1 then
					g.y = 1
					g.vy = 0
				end
			elseif flat < reach then
				g.flying = true
				g.speed = -25 -- a little hop away before it zips in
			end
			g.turn += dt * 2.5
			if g.vy == 0 and not g.flying and (g.id % 2 == beat or not Sight.sees(origin.X + g.x, origin.Y + g.y, origin.Z + g.z, SPARE)) then
				continue -- it lies where it is, nobody sees it turn
			end
		end
		table.insert(parts, g.part)
		table.insert(frames, CFrame.new(origin.X + g.x, origin.Y + g.y, origin.Z + g.z) * CFrame.Angles(0, g.turn, 0.25))
	end
	if #parts > 0 then
		workspace:BulkMoveTo(parts, frames, Enum.BulkMoveMode.FireCFrameChanged)
	end
	local now = os.clock()
	if #collected > 0 and now > sendAt then
		sendAt = now + 0.15
		Remotes.event("Pickups"):FireServer(Protocol.packIds(collected))
		table.clear(collected)
	end
end

return Pickups
