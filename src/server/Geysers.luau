--!strict
-- Steam vents on the server: whoever stands on one when it bursts is thrown into the air. Players throw themselves (client/Game/Parkour),
-- this is for the monsters. Where the vents are and when they blow: the layout and shared/Moves, so every screen agrees.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage.Shared
local Moves = require(Shared.Moves)
local Protocol = require(Shared.Protocol)
local Horde = require(script.Parent.Horde)

local Geysers = {}

local STATE = Protocol.STATE
local EXTRA = 1.2 -- studs around the hole that count as well
local HIGH = 4 -- monsters above this stand on something else
local MOST = 25 -- monsters one burst can lift
local UP = 46
local OUT = 13

-- once per tick. `wake` = told about sleepers before they fly
function Geysers.step(horde: Horde.Horde, host: any, dt: number, wake: (Horde.Enemy) -> ())
	local clock = host.clock
	for _, f in host.layout.features do
		if f.kind ~= "Geyser" or Moves.geyser(f, clock) >= dt then
			continue
		end
		local lifted = 0
		for _, e in table.clone(horde.list) do
			local dx, dz = e.x - f.a.X, e.z - f.a.Z
			local reach = f.half + EXTRA + e.radius
			if lifted < MOST and e.monster.tier == "regular" and e.state ~= STATE.Tumble and e.y < HIGH and dx * dx + dz * dz < reach * reach then
				lifted += 1
				if e.state == STATE.Sleep then
					wake(e)
				end
				local d = math.max(math.sqrt(dx * dx + dz * dz), 0.5)
				horde.climb:tumble(e, 0, 0, 0)
				e.vx, e.vy, e.vz = dx / d * OUT, UP * (0.8 + math.random() * 0.4), dz / d * OUT
			end
		end
	end
end

return Geysers
