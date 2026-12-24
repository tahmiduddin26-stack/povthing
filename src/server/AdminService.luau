--!strict
-- Test commands for the owner. HubAction "Admin" { command, args }, everything is checked here and only touches the caller's own save.
-- Admins get the attribute Admin = true, so the client knows whether to show the panel.

local GroupService = game:GetService("GroupService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local Worlds = require(ReplicatedStorage.Shared.Worlds)
local DataService = require(script.Parent.DataService)
local HubActions = require(script.Parent.HubActions)
local MonetizationService = require(script.Parent.MonetizationService)
local Progress = require(script.Parent.Progress)
local RewardService = require(script.Parent.RewardService)
local Runs = require(script.Parent.RunService)

local OWNER_RANK = 254
local MAX_AMOUNT = 1e9

local AdminService = {}

local admins: { [Player]: boolean } = setmetatable({}, { __mode = "k" }) :: any

local function isAdmin(player: Player): boolean
	if RunService:IsStudio() or table.find(GameConfig.AdminIds, player.UserId) then
		return true
	elseif game.CreatorType == Enum.CreatorType.User then
		return player.UserId == game.CreatorId
	end
	local ok, result = pcall(GroupService.GetRolesInGroupAsync, GroupService, player.UserId, game.CreatorId)
	if ok then
		for _, role in (result :: any).Roles do
			if role.Rank >= OWNER_RANK then
				return true
			end
		end
	end
	return false
end

local function unlockAll(player: Player, profile: DataService.Profile)
	for _, gun in Weapons.guns do
		profile.guns[gun.id] = profile.guns[gun.id] or 1
	end
	for _, hero in Weapons.heroes do
		profile.heroes[hero.id] = true
	end
	profile.unlocked = Worlds.COUNT
	DataService.changed(player)
end

local COMMANDS = {
	Coins = function(player, _, args)
		local amount = HubActions.int(args.amount, 1, MAX_AMOUNT)
		if not amount then
			return false, "AMOUNT?"
		end
		return true, Progress.describe(Progress.grant(player, { coins = amount }, "Admin"))
	end,
	Gems = function(player, _, args)
		local amount = HubActions.int(args.amount, 1, MAX_AMOUNT)
		if not amount then
			return false, "AMOUNT?"
		end
		return true, Progress.describe(Progress.grant(player, { gems = amount }, "Admin"))
	end,
	UnlockAll = function(player, profile)
		unlockAll(player, profile)
		return true, "EVERYTHING UNLOCKED"
	end,
	SetLevel = function(player, profile, args)
		local level = HubActions.int(args.level, 1, Worlds.COUNT)
		if not level then
			return false, `PLANET 1 TO {Worlds.COUNT}?`
		end
		profile.unlocked = level
		DataService.changed(player)
		return true, `PLANET {level} OPEN`
	end,
	-- ends the run you are in as a win, to look at the results and the flight
	WinRun = function(player)
		return Runs.win(player), "PLANET BEATEN"
	end,
	-- on to the next sector, or the next phase of the boss
	NextSector = function(player)
		return Runs.skip(player), "ON TO THE NEXT ONE"
	end,
	-- on: your runs start as strong as the planet asks for, whatever you own
	TestPower = function(player)
		local on = player:GetAttribute("TestPower") ~= true
		player:SetAttribute("TestPower", on)
		return true, if on then "YOU FIT EVERY PLANET NOW" else "BACK TO YOUR OWN POWER"
	end,
	-- gives a card of the run you are in, to try it out: { card = "GunBounce", level = 5 }
	Card = function(player, _, args)
		local level = HubActions.int(args.level, 1, GameConfig.Run.MaxCardLevel)
		if typeof(args.card) ~= "string" or not level then
			return false, "WHICH CARD?"
		end
		return Runs.giveCard(player, args.card, level), "CARD ADDED"
	end,
	-- a health pack or power-up right in front of you: { kind = "Rage" }, all of them in GameConfig.Powerups.Kinds
	Power = function(player, _, args)
		if typeof(args.kind) ~= "string" then
			return false, "WHICH POWER?"
		end
		return Runs.power(player, args.kind), "GO AND GET IT"
	end,
	-- plays the show of the starter pack again (client/PackShow). Gives nothing
	PackShow = function(player)
		Remotes.event("HubEvent"):FireClient(player, "PackShow")
		return true, "HERE IT COMES"
	end,
	ResetData = function(player)
		DataService.reset(player)
		MonetizationService.applyPasses(player)
		RewardService.refresh(player)
		return true, "SAVE IS NEW AGAIN"
	end,
} :: { [string]: (Player, DataService.Profile, { [any]: any }) -> (boolean, string) }

local function run(player: Player, data: any): (boolean, string)
	local command = if typeof(data.command) == "string" then COMMANDS[data.command] else nil
	if not admins[player] or not command then
		return false, "NOT POSSIBLE"
	end
	local args = if typeof(data.args) == "table" then data.args else {}
	return command(player, DataService.get(player) :: DataService.Profile, args)
end

function AdminService.init()
	HubActions.handle("Admin", run)
	DataService.onLoaded(function(player)
		if isAdmin(player) then
			admins[player] = true
			player:SetAttribute("Admin", true)
		end
	end)
end

return AdminService
