--!strict
-- What the client knows: the player's save (profile) and the run being played.
-- Other modules read the fields. Only the run code (client/Game) writes State.run.

local Bus = require(script.Parent.Bus)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Doors = require(ReplicatedStorage.Shared.Doors)
local Remotes = require(ReplicatedStorage.Shared.Remotes)

export type Boss = { title: string, hp: number, elite: boolean, phase: number } -- hp is 0..1, phase 1 to 3
export type Skill = { title: string, left: number, total: number } -- the word on the button, seconds until ready, and of how many
export type Run = {
	level: any, -- Worlds.Level
	time: number, -- seconds played
	length: number, -- seconds of the plan
	left: number?, -- monsters still to clear in this sector, out of `need`
	need: number?,
	lead: number, -- seconds of training that came first, they do not count
	school: string?, -- "first" or "again" while the training is on (client/Coach leads through it)
	kills: number,
	combo: number, -- kills in a row, resets after 2.5 s without one
	coins: number,
	hidden: number?, -- coins of a chest that is still shut, the counter leaves them out
	xp: number,
	xpNeed: number,
	levelFull: boolean?, -- no more levels in this sector
	playerLevel: number,
	hp: number,
	maxHp: number,
	ult: number, -- 0..1
	dash: number, -- 0..1, 1 = ready
	airborne: boolean, -- high enough that the smart button says SLAM
	surge: string?, -- "warning", "on" or nil
	surgeEnds: number, -- os.clock() when the warning ends
	sector: number, -- 1 to 5, see shared/Sectors
	gate: { ends: number, through: boolean, pressed: boolean?, doors: { Doors.Placed } }?, -- the ways to the next sector are open until then (os.clock()), and whether I am in one
	prize: { coins: number, planet: number? }?, -- what beating the boss pays, told after each sector
	boss: Boss?,
	cards: { [string]: number }, -- card id -> level
	down: boolean,
	fallen: { ends: number, seconds: number, hope: boolean, help: string? }?, -- the whole crew is down until then (os.clock()). hope = somebody can still get up
	paused: boolean, -- cards are on screen
	revives: number, -- free revives left
	skills: { hook: Skill?, gadget: Skill? }, -- nil = not unlocked yet, no button
	hookReach: boolean?, -- the HOOK skill is ready and has something to pull on
	swingWait: number?, -- seconds until a swing in reach works again, after one that was held too long
	swing: string?, -- "SWING" or "LAUNCH" while an anchor is in reach of the hook, also without the HOOK skill
	camp: number?, -- 0..1, how long you have been on the same high spot
}

local State = {
	profile = nil :: any,
	run = nil :: Run?,
}

function State.init()
	Remotes.event("Profile").OnClientEvent:Connect(function(profile)
		State.profile = profile
		Bus.fire("Profile", profile)
	end)
end

function State.waitForProfile(): any
	while not State.profile do
		task.wait()
	end
	return State.profile
end

return State
