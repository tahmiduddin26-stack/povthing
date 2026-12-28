--!strict
-- One Roblox notification the day after a visit: the next daily reward is ready. Only players who said yes to Roblox's own question
-- (REMIND ME, client/Menus/Tomorrow) and are 13 or older ever get one, Roblox checks that.
-- Leaving schedules it for about the same time tomorrow, coming back takes it off again.
-- Asleep until GameConfig.Reminder.MessageId is filled in. It also needs HTTP requests switched on and an Open Cloud key
-- with user.user-notification read and write in the experience's secrets, see ARCHITECTURE.md.

local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)
local DataService = require(script.Parent.DataService)
local Trial = require(script.Parent.Trial)

local API = "https://apis.roblox.com/cloud/v2"
local LAUNCH = "daily" -- comes back with a player who tapped the notification
local LATER = 23 * 3600 -- about the time they played today
local AFTER_MIDNIGHT = 600 -- the day changes at midnight UTC, never before that
local SHUTDOWN_WAIT = 8

local Reminders = {}

local working = 0
local warned = false

local function request(method: "GET" | "POST", path: string, body: any?): any?
	working += 1
	local ok, result = pcall(function(): any
		local answer = HttpService:RequestAsync({
			Url = API .. path,
			Method = method,
			Headers = { ["x-api-key"] = HttpService:GetSecret(GameConfig.Reminder.Secret), ["Content-Type"] = "application/json" } :: any,
			Body = if body then HttpService:JSONEncode(body) else nil,
		})
		-- a player who said no is a normal answer and stays quiet
		return if answer.Success and answer.Body ~= "" then HttpService:JSONDecode(answer.Body) else nil
	end)
	working -= 1
	if not ok and not warned then
		warned = true
		warn(`[Reminders] {result}`)
	end
	return if ok then result else nil
end

-- when the next reward can be claimed, close to the hour they played
function Reminders.time(now: number): number
	return math.max(now + LATER, (Economy.day(now) + 1) * 86400 + AFTER_MIDNIGHT)
end

-- the day that waits then, and what it pays, for the text "Your day {day} reward is ready: {reward}"
function Reminders.words(profile: DataService.Profile, now: number): (number, string)
	local day = Economy.tomorrow(profile.daily.streak, profile.daily.last, Economy.day(now))
	local reward = Economy.scaled(Economy.dailyReward(day, profile.guns), profile.unlocked)
	local style = if reward.style then Extras.styleById[reward.style] else nil
	local gun = if reward.gun then Weapons.gunById[reward.gun] else nil
	return day, if style then style.title elseif gun then gun.title else `{reward.coins} coins`
end

local function schedule(player: Player)
	local profile = DataService.get(player)
	if not profile or profile.stats.runs == 0 or Trial.is(player) then
		return
	end
	local now = os.time()
	local day, reward = Reminders.words(profile, now)
	request("POST", `/users/{player.UserId}/notifications`, {
		source = { universe = `universes/{game.GameId}` },
		payload = {
			type = "MOMENT",
			messageId = GameConfig.Reminder.MessageId,
			scheduleTime = DateTime.fromUnixTimestamp(Reminders.time(now)):ToIsoDate(),
			parameters = { day = { stringValue = tostring(day) }, reward = { stringValue = reward } },
			joinExperience = { launchData = LAUNCH },
			analyticsData = { category = "Daily reward" },
		},
	})
end

local function cancel(player: Player)
	local filter = `universe=="universes/{game.GameId}"&&user=="users/{player.UserId}"&&state==Scheduled`
	local list = request("GET", `/notifications?filter={HttpService:UrlEncode(filter)}`)
	for _, entry in if list then list.notifications or {} else {} do
		request("POST", `/notifications/{entry.id}:cancel`, {})
	end
end

local function joined(player: Player)
	if Trial.is(player) then
		return
	end
	if player:GetJoinData().LaunchData == LAUNCH then
		player:SetAttribute("OpenRewards", true) -- client/HubHud
	end
	cancel(player)
end

function Reminders.init()
	if GameConfig.Reminder.MessageId == "" or RunService:IsStudio() then
		return
	end
	workspace:SetAttribute("Reminders", true)
	Players.PlayerAdded:Connect(joined)
	for _, player in Players:GetPlayers() do
		task.spawn(joined, player)
	end
	Players.PlayerRemoving:Connect(schedule)
	game:BindToClose(function()
		local started = os.clock()
		task.wait()
		while working > 0 and os.clock() - started < SHUTDOWN_WAIT do
			task.wait(0.1)
		end
	end)
end

return Reminders
