--!strict
-- What players do, for Roblox analytics: where they are when they leave, how far they get, what they open, buy and wear.
-- The onboarding, tutorial, planet and Robux funnels and the economy are in Progress.
-- Roblox allows 10 funnels (these 5 and the 4 of Progress make 9) and counts a step that was left out as done:
-- a funnel holds only what happens in this order. Everything else is an event. Only ever add steps to the end.
--
-- Funnels   Minutes (each visit)     New Players (once per player, planets 1 to 4)     Run (each run from sector 1)
--           Hub (each stay there)    Shop (each time a shop is opened)
-- Events    VisitEnded  PlanetStarted  GunAndHero  RunCoins  HeroChanged  GunChanged  MenuOpened  ScreenPicked
--
-- Studio sends nothing. For tests: attribute LogStats = true on ServerStorage prints every call.

local AnalyticsService = game:GetService("AnalyticsService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local DataService = require(script.Parent.DataService)
local HubActions = require(script.Parent.HubActions)
local Trial = require(script.Parent.Trial)

type Visit = {
	since: number,
	minutes: number, -- steps of MINUTES that were reached
	session: string,
	new: string, -- "First Visit" or "Returning"
	place: string, -- where they are now
	detail: string,
	hub: string?, -- this stay in the hub
	shop: { session: string, page: string }?,
}

local MINUTES = { 1, 2, 3, 4, 5, 7, 10, 15, 20, 30, 45, 60 }
local SECTORS = { "Sector 1", "Sector 2", "Sector 3", "Sector 4", "Final Monster" }
local WON = #SECTORS + 1
local NEW = {
	"Joined",
	"Planet 1 Fight",
	"Planet 1 Sector 2",
	"Planet 1 Sector 3",
	"Planet 1 Sector 4",
	"Planet 1 Final Monster",
	"Planet 1 Beaten",
	"Planet 2 Started",
	"Planet 2 Beaten",
	"Planet 3 Started",
	"Planet 3 Beaten",
	"Planet 4 Started",
	"Planet 4 Beaten",
}
local SHOPS = { Weapons = true, Heroes = true, Perks = true }
local PAGES = { "Play", "Weapons", "Heroes", "Perks", "Store", "Index", "Rewards", "Tomorrow", "Quests", "Pass", "Friends", "Settings" }
local HUB_AFTER = 1 -- a new player is put into the hub for a moment before the first run: that is no visit there
local CHECK_EVERY = 5

local Journal = {}

local visits: { [Player]: Visit } = {}

-- SENDING ---------------------------------------------------------------------------------------------------------

local function fields(list: { string }): { [string]: string }
	local K = Enum.AnalyticsCustomFieldKeys
	local all: { [string]: string } = {}
	for i, key in { K.CustomField01, K.CustomField02, K.CustomField03 } do
		all[key.Name] = list[i]
	end
	return all
end

local function send(player: Player, what: string, work: () -> ())
	if Trial.is(player) then
		return
	end
	if RunService:IsStudio() and ServerStorage:GetAttribute("LogStats") == true then
		print(`[Journal] {what}`)
	end
	pcall(work)
end

local function event(player: Player, name: string, value: number, list: { string })
	send(player, `{name} = {value} ({table.concat(list, ", ")})`, function()
		AnalyticsService:LogCustomEvent(player, name, value, fields(list))
	end)
end

local function funnel(player: Player, name: string, session: string, step: number, title: string, list: { string })
	send(player, `{name} {step}: {title} ({table.concat(list, ", ")})`, function()
		AnalyticsService:LogFunnelStepEvent(player, name, session, step, title, fields(list))
	end)
end

local function planetName(planet: number): string
	return string.format("Planet %02d", planet)
end

-- NEW PLAYERS -----------------------------------------------------------------------------------------------------

-- only for who was new when this funnel came: everybody else would seem to have skipped its beginning
local function newStep(player: Player, name: string)
	local profile = DataService.get(player)
	local step = table.find(NEW, name)
	if not profile or not step or profile.funnel[`New {name}`] or (step > 1 and not profile.funnel[`New {NEW[1]}`]) then
		return
	end
	profile.funnel[`New {name}`] = true
	funnel(player, "New Players", tostring(player.UserId), step, name, {})
end

-- a guest on the planet of a friend has not got there by themself
local function ownPlanet(player: Player, planet: number): boolean
	local profile = DataService.get(player)
	return profile ~= nil and planet <= profile.unlocked
end

-- WHERE THEY ARE --------------------------------------------------------------------------------------------------

local function flewOff(player: Player, visit: Visit)
	if visit.hub then
		funnel(player, "Hub", visit.hub, 3, "Flew Off", {})
		visit.hub = nil
	end
end

function Journal.training(player: Player)
	local visit = visits[player]
	if visit then
		flewOff(player, visit)
		visit.place, visit.detail = "Tutorial", "Tutorial"
	end
end

-- a run begins for this player. `how` is "New", "Resumed" or "Joined"
function Journal.started(player: Player, planet: number, how: string, crew: number)
	local visit, profile = visits[player], DataService.get(player)
	if not visit or not profile then
		return
	end
	flewOff(player, visit)
	local team = if crew > 1 then "Team" else "Alone"
	event(player, "PlanetStarted", 1, { planetName(planet), how, team })
	event(player, "GunAndHero", 1, { profile.gun, profile.hero, team })
	if planet > 1 and ownPlanet(player, planet) then
		newStep(player, `Planet {planet} Started`)
	end
end

-- the fight in this sector begins. `trail` = the funnel of this run, nil for who did not start in sector 1
function Journal.sector(player: Player, planet: number, sector: number, trail: string?)
	local visit = visits[player]
	if visit then
		visit.place, visit.detail = planetName(planet), SECTORS[sector]
	end
	if trail then
		funnel(player, "Run", trail, sector, SECTORS[sector], { planetName(planet) })
	end
	if planet == 1 then
		newStep(player, if sector == 1 then "Planet 1 Fight" else `Planet 1 {SECTORS[sector]}`)
	end
end

-- the run is over for this player. `how` is "Won", "Died" or "Left"
function Journal.ended(player: Player, planet: number, sector: number, how: string, coins: number, trail: string?)
	local visit = visits[player]
	if visit and how ~= "Left" then -- who quits in the middle of a fight left from there
		visit.place, visit.detail = planetName(planet), `Results, {how}`
	end
	event(player, "RunCoins", coins, { planetName(planet), SECTORS[sector], how })
	if how == "Won" then
		if trail then
			funnel(player, "Run", trail, WON, "Won", { planetName(planet) })
		end
		if ownPlanet(player, planet) then
			newStep(player, `Planet {planet} Beaten`)
		end
	end
end

function Journal.hub(player: Player)
	task.delay(HUB_AFTER, function()
		local visit = visits[player]
		if visit and not visit.hub and player.Parent == Players and player:GetAttribute("RunId") == nil then
			visit.hub = HttpService:GenerateGUID(false)
			visit.place, visit.detail = "Hub", "Hub"
			funnel(player, "Hub", visit.hub :: string, 1, "Arrived", {})
		end
	end)
end

-- a countdown runs: the portal, PLAY or a pad
function Journal.countdown(player: Player)
	local visit = visits[player]
	if visit and visit.hub then
		funnel(player, "Hub", visit.hub, 2, "Countdown", {})
	end
end

-- WHAT THEY OPEN, BUY AND WEAR --------------------------------------------------------------------------------------

function Journal.bought(player: Player)
	local visit = visits[player]
	if visit and visit.shop then
		funnel(player, "Shop", visit.shop.session, 2, "Bought", { visit.shop.page })
	end
end

-- `kind` is "Hero" or "Gun"
function Journal.changed(player: Player, kind: string, from: string, to: string, how: string)
	if from ~= to then
		event(player, `{kind}Changed`, 1, { to, from, how })
	end
end

function Journal.screen(player: Player, way: string)
	event(player, "ScreenPicked", 1, { way })
end

local function menuSeen(player: Player, data: any): (boolean, any)
	local visit = visits[player]
	local page = data.page
	if not visit or not table.find(PAGES, page) then
		return false, "NOT POSSIBLE"
	end
	event(player, "MenuOpened", 1, { page, visit.new })
	visit.shop = nil
	if SHOPS[page] then
		visit.shop = { session = HttpService:GenerateGUID(false), page = page }
		funnel(player, "Shop", (visit.shop :: any).session, 1, "Opened", { page })
	end
	return true, nil
end

-- VISITS ----------------------------------------------------------------------------------------------------------

local function watchMinutes()
	while true do
		task.wait(CHECK_EVERY)
		for player, visit in visits do
			local nextAt = MINUTES[visit.minutes + 1]
			if nextAt and os.clock() - visit.since >= nextAt * 60 then
				visit.minutes += 1
				funnel(player, "Minutes", visit.session, visit.minutes + 1, `{nextAt} Min`, { visit.new })
			end
		end
	end
end

function Journal.init()
	DataService.onLoaded(function(player, profile)
		local new = profile.stats.runs == 0 and profile.unlocked == 1 and profile.tutorial == 0
		local first = new and not profile.funnel[`New {NEW[1]}`]
		local visit: Visit = {
			since = os.clock(),
			minutes = 0,
			session = HttpService:GenerateGUID(false),
			new = if first then "First Visit" else "Returning",
			place = "Loading",
			detail = "Loading",
		}
		visits[player] = visit
		funnel(player, "Minutes", visit.session, 1, "Joined", { visit.new })
		if new then
			newStep(player, NEW[1])
		end
	end)
	Players.PlayerRemoving:Connect(function(player)
		local visit = visits[player]
		visits[player] = nil
		if visit then
			event(player, "VisitEnded", math.floor(os.clock() - visit.since), { visit.place, visit.detail, visit.new })
		end
	end)
	HubActions.handle("MenuSeen", menuSeen)
	task.spawn(watchMinutes)
end

return Journal
