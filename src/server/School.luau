--!strict
-- The training at the start of the very first run: no waves, nothing hurts, monsters come when the lesson needs them.
-- client/Coach leads through it and says which lesson begins (RunAction "Lesson"). Numbers: GameConfig.School.
-- One object per run. RunService asks it instead of the waves while it is there.

local HttpService = game:GetService("HttpService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Arena = require(ReplicatedStorage.Shared.Arena)
local School = require(ReplicatedStorage.Shared.GameConfig).School
local Horde = require(script.Parent.Horde)

export type World = { horde: Horde.Horde, host: Horde.Host, regulars: { string } }

local Class = {}
Class.__index = Class

-- `again`: somebody watches it once more. It ends in the hub and pays nothing
function Class.new(world: World, again: boolean)
	return setmetatable({
		world = world,
		again = again,
		id = HttpService:GenerateGUID(false), -- of this training in the statistics
		reached = 1, -- the last one of School.Steps that was reached
		began = os.clock(),
		taught = {} :: { [string]: boolean },
		keep = 0, -- monsters that are always there in this lesson
		spare = 0, -- how many may still come for it
		ring = 0,
		over = false,
	}, Class)
end
export type School = typeof(Class.new(nil :: any, false))

-- monsters all round the hero, ring behind ring, slow enough to look at. One hit is enough for each
local function circle(self: School, count: number, ring: number, gems: number)
	local world = self.world
	local t = world.host.targets[1]
	if not t then
		return
	end
	local turn = math.random() * math.pi * 2
	for i = 1, count do
		local row = (i - 1) // School.Row
		local inRow = math.min(count - row * School.Row, School.Row)
		local angle = turn + row * 0.17 + i / inRow * math.pi * 2
		local far = ring + row * School.RowGap
		local x = math.clamp(t.x + math.cos(angle) * far, -Arena.PLAY_HALF, Arena.PLAY_HALF)
		local z = math.clamp(t.z + math.sin(angle) * far, -Arena.PLAY_HALF, Arena.PLAY_HALF)
		x, z = Arena.beside(world.host.layout, x, z, 3)
		local e = world.horde:spawn(world.regulars[(i - 1) % 2 + 1], x, z, { most = School.Hp })
		e.speed *= School.Speed
		e.gem = if i <= gems then 2 else 1
	end
end

-- the client begins a lesson. Each one brings its monsters once
function Class.teach(self: School, name: any): boolean
	local lesson = if type(name) == "string" then School.Lessons[name] else nil
	if not lesson or self.taught[name] then
		return false
	end
	self.taught[name] = true
	self.keep, self.spare, self.ring = lesson.keep, lesson.spare, lesson.ring
	circle(self, lesson.count, lesson.ring, lesson.gems)
	return true
end

-- True when it has gone on for too long: then the fight begins anyway
function Class.step(self: School): boolean
	local missing = math.min(self.keep - #self.world.horde.list, self.spare)
	if missing > 0 then
		self.spare -= missing
		circle(self, missing, self.ring, 0)
	end
	return os.clock() - self.began > School.Longest
end

return Class
