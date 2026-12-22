--!strict
-- What the client knows: the player's save (profile) and the run being played.
-- Other modules read the fields. Only the run code (client/Game) writes State.run.

local Bus = require(script.Parent.Bus)
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Remotes = require(ReplicatedStorage.Shared.Remotes)

export type Boss = { title: string, hp: number, elite: boolean } -- hp is 0..1
export type Skill = { title: string, left: number, total: number } -- the word on the button, seconds until ready, and of how many
export type Run = {
	level: any, -- Worlds.Level
	time: number, -- seconds played
	length: number, -- seconds until the final monster
	kills: number,
	combo: number, -- kills in a row, resets after 2.5 s without one
	coins: number,
	xp: number,
	xpNeed: number,
	playerLevel: number,
	hp: number,
	maxHp: number,
	ult: number, -- 0..1
	dash: number, -- 0..1, 1 = ready
	airborne: boolean, -- high enough that the smart button says SLAM
	surge: string?, -- "warning", "on" or nil
	surgeEnds: number, -- os.clock() when the warning or the surge ends
	nextSurge: number, -- seconds
	boss: Boss?,
	cards: { [string]: number }, -- card id -> level
	down: boolean,
	paused: boolean, -- cards are on screen
	revives: number, -- free revives left
	skills: { hook: Skill?, gadget: Skill? }, -- nil = not unlocked yet, no button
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
