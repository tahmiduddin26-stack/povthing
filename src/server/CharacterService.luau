--!strict
-- Spawns characters once their save is loaded, respawns them in the hub, and tells every client who wears what.

local Players = game:GetService("Players")

local DataService = require(script.Parent.DataService)
local HubService = require(script.Parent.HubService)
local RunService = require(script.Parent.RunService)
local Trial = require(script.Parent.Trial)

local CharacterService = {}

local function wear(player: Player)
	local profile = DataService.get(player)
	if profile then
		player:SetAttribute("Hero", profile.hero)
		player:SetAttribute("Gun", profile.gun)
		player:SetAttribute("Trail", if profile.trail ~= "" then profile.trail else nil)
	end
end

local function onCharacter(player: Player, character: Model)
	local humanoid = character:WaitForChild("Humanoid", 10) :: Humanoid?
	if not humanoid then
		return
	end
	humanoid.BreakJointsOnDeath = false
	humanoid.Died:Once(function()
		RunService.leave(player) -- a reset ends the run for this player
		task.wait(1.5)
		if player.Parent == Players and player.Character == character then
			character:Destroy()
			HubService.returnPlayer(player)
		end
	end)
end

function CharacterService.init()
	DataService.onChanged(wear)
	DataService.onLoaded(function(player)
		wear(player)
		player.CharacterAdded:Connect(function(character)
			onCharacter(player, character)
		end)
		HubService.returnPlayer(player)
		-- a new player is shooting monsters seconds after joining. The hub comes after the first run
		-- unless they came to a friend: then they start in the hub, where the friend can take them along
		local withFriend = (player:GetJoinData().ReferredByPlayerId or 0) > 0 or player.FollowUserId > 0
		local profile = DataService.get(player)
		if (not withFriend or Trial.is(player)) and profile and profile.stats.runs == 0 and profile.tutorial == 0 then
			RunService.start({ player }, 1)
		end
	end)
end

return CharacterService
