--!strict
-- The music: which track plays and the crossfade from one to the next. client/Sound says when (hub, fight, boss, overdrive),
-- shared/Sounds has the tracks. Loudness for big moments and the music setting are the SoundGroup's, not this module's.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Sounds = require(ReplicatedStorage.Shared.Sounds)

local Music = {}

type Kind = "hub" | "battle" | "boss"
type Deck = { sound: Sound, weight: number, volume: number, speed: number }
type Bag = { list: { string }, left: { string }, last: string }

local FADE = 1.8 -- seconds from one track to the next
local RUSH_FADE = 0.45 -- overdrive comes in fast
local STALL = 8 -- seconds a track may take to load before another one is taken

local M = Sounds.music
local rng = Random.new()

local function deck(name: string): Deck
	local s = Instance.new("Sound")
	s.Name = name
	s.Volume = 0
	return { sound = s, weight = 0, volume = 0, speed = 1 }
end

local decks = { deck("TrackA"), deck("TrackB") }
local rush = deck("Rush")
local live = 1
local kind: Kind? = nil
local hubAt = 0
local stalled = 0

local battles: Bag = { list = M.battle, left = {}, last = "" }
local bosses: Bag = { list = M.boss, left = {}, last = "" }

-- every track once before any comes back, and never the same twice in a row
local function draw(bag: Bag): string
	if #bag.left == 0 then
		bag.left = table.clone(bag.list)
	end
	local i = rng:NextInteger(1, #bag.left)
	if bag.left[i] == bag.last then
		i = i % #bag.left + 1
	end
	bag.last = table.remove(bag.left, i) :: string
	return bag.last
end

local function nextOf(which: Kind): string
	if which == "battle" then
		return draw(battles)
	elseif which == "boss" then
		return draw(bosses)
	end
	hubAt = hubAt % #M.hub + 1
	return M.hub[hubAt]
end

local function play(which: Kind)
	kind = which
	stalled = 0
	-- a deck that was not heard yet is simply loaded again, else the other one takes over
	if decks[live].weight > 0.05 then
		live = 3 - live
	end
	local d = decks[live]
	d.weight = 0
	d.volume = if which == "hub" then M.volume else M.fightVolume
	d.speed = if which == "hub" then M.hubSpeed else 1
	d.sound:Stop()
	d.sound.SoundId = nextOf(which)
	d.sound.Looped = which ~= "hub"
	d.sound.Volume = 0
	d.sound.TimePosition = 0
	d.sound:Play()
end

-- the hub's tracks go on where they are
function Music.hub()
	if kind ~= "hub" then
		hubAt = rng:NextInteger(0, #M.hub - 1)
		play("hub")
	end
end

-- a new fight track, whatever plays now
function Music.battle()
	play("battle")
end

function Music.boss()
	if kind ~= "boss" then
		play("boss")
	end
end

local function towards(value: number, target: number, step: number): number
	return if value < target then math.min(target, value + step) else math.max(target, value - step)
end

-- equal power, so the middle of a crossfade is not quieter
local function curve(weight: number): number
	return math.sin(weight * math.pi / 2)
end

local function rushFrame(dt: number, on: boolean)
	if on and not rush.sound.IsPlaying then
		rush.sound.TimePosition = 0
		rush.sound:Play()
	end
	if not on or rush.sound.IsLoaded then
		rush.weight = towards(rush.weight, if on then 1 else 0, dt / RUSH_FADE)
	end
	rush.sound.Volume = M.fightVolume * curve(rush.weight)
	if not on and rush.weight == 0 and rush.sound.IsPlaying then
		rush.sound:Stop()
	end
end

-- `speed` is the playing speed on top of the track's own, `overdrive` puts the frenzy track over it
function Music.step(dt: number, speed: number, overdrive: boolean)
	rushFrame(dt, overdrive)
	local ready = decks[live].sound.IsLoaded -- the old track goes on until the new one is there
	local under = math.cos(rush.weight * math.pi / 2)
	for i, d in decks do
		if ready then
			d.weight = towards(d.weight, if i == live then 1 else 0, dt / FADE)
		end
		d.sound.Volume = d.volume * curve(d.weight) * under
		d.sound.PlaybackSpeed = speed * d.speed
		if i ~= live and d.weight == 0 and d.sound.IsPlaying then
			d.sound:Stop()
		end
	end
end

-- a track that never loads never ends either: take another one
local function watch()
	while true do
		task.wait(2)
		local s = decks[live].sound
		if s.IsPlaying and s.IsLoaded then
			stalled = 0
		else
			stalled += 2
			if stalled >= STALL and kind then
				play(kind)
			end
		end
	end
end

function Music.init(into: SoundGroup)
	rush.sound.SoundId = M.overdrive
	rush.sound.Looped = true
	for _, d in { decks[1], decks[2], rush } do
		d.sound.SoundGroup = into
		d.sound.Parent = into
	end
	for i, d in decks do
		d.sound.Ended:Connect(function() -- only hub tracks end, the others loop
			if i == live and kind then
				play(kind)
			end
		end)
	end
	task.spawn(watch)
end

return Music
