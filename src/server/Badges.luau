--!strict
-- Roblox badges. What earns one is read from the save, so progress from before a badge existed counts too.
-- Ids are in GameConfig.Badges, 0 = not made yet.

local BadgeService = game:GetService("BadgeService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local DataService = require(script.Parent.DataService)
local Trial = require(script.Parent.Trial)

local EARNED: { [string]: (DataService.Profile) -> boolean } = {
	FirstRun = function(profile)
		return profile.stats.runs >= 1
	end,
	FirstWin = function(profile)
		return profile.stats.wins >= 1
	end,
	FirstBoss = function(profile)
		return profile.stats.bosses >= 1
	end,
	Planet10 = function(profile)
		return (profile.levels["10"] or 0) >= 1 -- 0 = only a friend beat one further on
	end,
	SevenDays = function(profile)
		return profile.daily.streak >= 7
	end,
	Kills1000 = function(profile)
		return profile.stats.kills >= 1000
	end,
	Kills10000 = function(profile)
		return profile.stats.kills >= 10000
	end,
	Planet5 = function(profile)
		return (profile.levels["5"] or 0) >= 1
	end,
	Planet25 = function(profile)
		return (profile.levels["25"] or 0) >= 1
	end,
	FiveGuns = function(profile)
		local n = 0
		for _ in profile.guns do
			n += 1
		end
		return n >= 5
	end,
}

local Badges = {}

local asked: { [Player]: { [string]: boolean } } = {} -- once per visit is enough

local function give(player: Player, id: number)
	local ok, problem = pcall(function()
		if not BadgeService:UserHasBadgeAsync(player.UserId, id) and player.Parent then
			BadgeService:AwardBadgeAsync(player.UserId, id)
		end
	end)
	if not ok then
		warn(`[Badges] {id}: {problem}`)
	end
end

local function check(player: Player, profile: DataService.Profile)
	if Trial.is(player) then
		return
	end
	local mine = asked[player]
	if not mine then
		if not player.Parent then
			return
		end
		mine = {}
		asked[player] = mine
	end
	for name, earned in EARNED do
		local id = GameConfig.Badges[name]
		if id > 0 and not mine[name] and earned(profile) then
			mine[name] = true
			task.spawn(give, player, id)
		end
	end
end

function Badges.init()
	DataService.onChanged(check)
	Players.PlayerRemoving:Connect(function(player)
		asked[player] = nil
	end)
end

return Badges
