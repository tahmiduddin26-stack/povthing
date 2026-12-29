--!strict
-- PLAY AS NEW in the admin panel: a visit with an empty save, exactly what a new player gets, from the loading screen on.
-- It happens on a server of its own. The real save is not even opened there, and nothing of the visit is kept or counted:
-- no save, leaderboards, badges, reminders or statistics, and nothing can be bought.
--
-- Trial.is(player)               this visit is one
-- Trial.go(player, fresh)        over to one (true), or back to the real save (false)

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")
local TeleportService = game:GetService("TeleportService")

local FLAG = "newPlayer"

local Trial = {}

-- Players can write their own teleport data, but only a server can reserve one: both together can not be faked
function Trial.is(player: Player): boolean
	if RunService:IsStudio() then
		return ServerStorage:GetAttribute("Trial") == true or player:GetAttribute("Trial") == true -- there is no teleport in Studio
	elseif game.PrivateServerId == "" or game.PrivateServerOwnerId ~= 0 then
		return false
	end
	local data = player:GetJoinData().TeleportData
	return typeof(data) == "table" and (data :: any)[FLAG] == true
end

-- Studio stays on its server: AdminService swaps the save (DataService.pretend) and starts the first run
function Trial.go(player: Player, fresh: boolean): (boolean, string)
	if RunService:IsStudio() then
		player:SetAttribute("Trial", if fresh then true else nil)
		return true, if fresh then "YOU ARE A NEW PLAYER NOW" else "BACK TO YOUR SAVE"
	end
	local options = Instance.new("TeleportOptions")
	if fresh then
		options.ShouldReserveServer = true
		options:SetTeleportData({ [FLAG] = true })
	end
	local ok, problem = pcall(TeleportService.TeleportAsync, TeleportService, game.PlaceId, { player }, options)
	if not ok then
		warn(`[Trial] {problem}`)
		return false, "THAT DID NOT WORK. TRY AGAIN"
	end
	return true, if fresh then "SEE YOU AS A NEW PLAYER" else "BACK TO YOUR SAVE"
end

function Trial.init()
	TeleportService.TeleportInitFailed:Connect(function(player: Player, result: Enum.TeleportResult, message: string)
		warn(`[Trial] {player.Name}: {result.Name} {message}`)
	end)
	local function mark(player: Player)
		if Trial.is(player) then
			player:SetAttribute("Trial", true) -- the button in the admin panel leads back then
		end
	end
	Players.PlayerAdded:Connect(mark)
	for _, player in Players:GetPlayers() do
		mark(player)
	end
end

return Trial
