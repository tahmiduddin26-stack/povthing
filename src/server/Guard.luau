--!strict
-- How much health a horde can take from one hero in one go. A part of the health (GameConfig.Player.Guard.Most), however many monsters
-- hit, then a moment in which regular monsters and elites do nothing. Nobody loses it all in a crowd without a chance to get out.
-- Bosses are not held back: their attacks are announced and can be dodged.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local G = GameConfig.Player.Guard

export type Guard = {
	lost: number, -- health since the last quiet moment
	hitAt: number,
	ends: number, -- nothing hurts until then
}

local Guard = {}

function Guard.new(): Guard
	return { lost = 0, hitAt = -100, ends = -100 }
end

-- What is left of a hit, and whether it was the one that closes the guard. 0 = it does nothing
function Guard.take(g: Guard, clock: number, amount: number, maxHp: number, boss: boolean?): (number, boolean)
	if boss then
		return amount, false
	elseif clock < g.ends then
		return 0, false
	end
	if clock - g.hitAt > G.Forget then
		g.lost = 0
	end
	g.hitAt = clock
	local most = maxHp * G.Most
	local dealt = math.min(amount, most - g.lost)
	g.lost += dealt
	if g.lost < most - 0.01 then
		return dealt, false
	end
	g.lost = 0
	g.ends = clock + G.Time
	return dealt, true
end

return Guard
