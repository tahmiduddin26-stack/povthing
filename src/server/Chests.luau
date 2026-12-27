--!strict
-- The treasure on top of the rocks (planets of GameConfig.Flow). Whoever climbs up there first opens it, everybody gets the coins.
-- One per place and sector. client/Game/Chests shows them.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Horde = require(script.Parent.Horde)

type World = {
	host: Horde.Host,
	pay: (coins: number) -> (),
	grow: (share: number) -> (), -- part of a level
	tell: (data: any) -> (),
}

local C = GameConfig.Flow.Chest

local Chests = {}
Chests.__index = Chests

function Chests.new(world: World)
	return setmetatable({ world = world, open = {} :: { [number]: boolean } }, Chests)
end
export type Chests = typeof(Chests.new(nil :: any))

function Chests.reset(self: Chests)
	table.clear(self.open)
end

function Chests.step(self: Chests)
	local host = self.world.host
	for id, at in host.layout.chests do
		if self.open[id] then
			continue
		end
		for _, t in host.targets do
			if t.alive and math.abs(t.y - at.Y) < C.High and (t.x - at.X) ^ 2 + (t.z - at.Z) ^ 2 < C.Near ^ 2 then
				self.open[id] = true
				self.world.pay(C.Coins)
				self.world.grow(C.Level)
				self.world.tell({ id = id, coins = C.Coins })
				break
			end
		end
	end
end

return Chests
