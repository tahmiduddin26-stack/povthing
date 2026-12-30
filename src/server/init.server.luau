--!strict
-- Server start. The hub floor exists before the first player, meshes follow a moment later.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage.Shared
local GameConfig = require(Shared.GameConfig)
local Remotes = require(Shared.Remotes)

Players.CharacterAutoLoads = false
workspace.Gravity = GameConfig.Player.Gravity
Remotes.init()

for _, name in { "Baseplate", "SpawnLocation" } do
	local old = workspace:FindFirstChild(name)
	if old then
		old:Destroy()
	end
end

task.spawn(function()
	require(script.ModelService).init()
end)

local SERVICES = {
	"HubActions",
	"Trial",
	"DataService",
	"Progress",
	"Journal",
	"ShopService",
	"MonetizationService",
	"RewardService",
	"InviteService",
	"Badges",
	"Reminders",
	"LeaderboardService",
	"AdminService",
	"MoveRelay",
	"RunService",
	"HubService",
	"CharacterService",
}
for _, name in SERVICES do
	local module = script:FindFirstChild(name)
	if module then
		local ok, problem = pcall(function()
			(require(module) :: any).init()
		end)
		if not ok then
			warn(`[Server] {name} failed: {problem}`)
		end
	end
end
