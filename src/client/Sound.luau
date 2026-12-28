--!strict
-- Plays every sound: pooled voices, limits per slot, left and right by where it happens on screen. Says what music fits (client/Music plays it).
-- Listens to the Bus itself. Others only need Sound.play(name, position?, pitch?). Names and numbers live in shared/Sounds.

local ContentProvider = game:GetService("ContentProvider")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local Bus = require(script.Parent.Bus)
local Heat = require(script.Parent.Heat)
local Music = require(script.Parent.Music)
local State = require(script.Parent.State)
local Sectors = require(ReplicatedStorage.Shared.Sectors)
local Sounds = require(ReplicatedStorage.Shared.Sounds)

local Sound = {}

type Voice = { sound: Sound, seat: Attachment?, started: number, ends: number }
type Pool = { takes: { { Voice } }, turn: number, last: number }
type Queued = { name: string, position: Vector3?, pitch: number, volume: number }

local HEARD = 78 -- studs from the middle of the screen where a sound is gone
local PAN_WIDTH = 46 -- studs to the side where a sound sits fully left or right
local SCALE = { 0, 2, 4, 7, 9, 12, 14, 16, 19, 21 } -- pentatonic, in semitones
local COMBO_ROOT = 0.75 -- the first note of a combo, so there is room to climb
local POPS = { "PopRound", "PopSnap", "PopBite", "PopRound", "PopGoo" }
local MAX_QUEUE = 9

local rng = Random.new()
local pools: { [string]: Pool } = {}
local queue: { Queued } = {}
local nextQueued = 0
local started = false

local function group(name: string, parent: Instance): SoundGroup
	local g = Instance.new("SoundGroup")
	g.Name = name
	g.Volume = 1
	g.Parent = parent
	return g
end

local effects = group("Effects", SoundService)
local flatGroup = group("Flat", effects)
local worldGroup = group("World", effects)
local musicGroup = group("Music", SoundService)
local muffle = Instance.new("EqualizerSoundEffect")
muffle.LowGain, muffle.MidGain, muffle.HighGain = 0, 0, 0
muffle.Parent = musicGroup
do
	-- keeps thirty pops in a second from turning into noise
	local squash = Instance.new("CompressorSoundEffect")
	squash.Threshold = -16
	squash.Ratio = 5
	squash.Attack = 0.004
	squash.Release = 0.09
	squash.GainMakeup = 2
	squash.Parent = worldGroup
end

local stage = Instance.new("Part")
stage.Name = "SoundStage"
stage.Anchored = true
stage.CanCollide, stage.CanQuery, stage.CanTouch, stage.CastShadow = false, false, false, false
stage.Transparency = 1
stage.Size = Vector3.one * 0.1
stage.CFrame = CFrame.identity

---------------------------------------------------------------------------
-- voices
---------------------------------------------------------------------------

local function newVoice(slot: Sounds.Slot, clipName: string): Voice
	local clip = Sounds.clips[clipName]
	local s = Instance.new("Sound")
	s.Name = clipName
	s.SoundId = clip.id
	s.PlaybackRegionsEnabled = true
	s.PlaybackRegion = NumberRange.new(clip.from, if slot.length then math.min(clip.to, clip.from + slot.length) else clip.to)
	local seat: Attachment? = nil
	if slot.flat then
		s.SoundGroup = flatGroup
		s.Parent = flatGroup
	else
		local a = Instance.new("Attachment")
		a.Parent = stage
		s.SoundGroup = worldGroup
		s.RollOffMinDistance = 5000 -- distance is handled here, the seat only gives the direction
		s.RollOffMaxDistance = 10000
		s.Parent = a
		seat = a
	end
	return { sound = s, seat = seat, started = 0, ends = 0 }
end

local function poolOf(name: string): Pool?
	local pool = pools[name]
	if pool then
		return pool
	end
	local slot = Sounds.slots[name]
	if not slot then
		return nil
	end
	local made: Pool = { takes = {}, turn = 0, last = 0 }
	local each = math.ceil(slot.voices / #slot.clips)
	for i, clipName in slot.clips do
		local voices = {}
		for _ = 1, each do
			table.insert(voices, newVoice(slot, clipName))
		end
		made.takes[i] = voices
	end
	pools[name] = made
	return made
end

-- a silent voice, or the one that has played longest
local function freeVoice(voices: { Voice }, now: number): Voice
	local oldest = voices[1]
	for _, voice in voices do
		if now >= voice.ends then
			return voice
		end
		if voice.started < oldest.started then
			oldest = voice
		end
	end
	return oldest
end

-- where the camera looks: the height of your character under the middle of the screen
local function focus(camera: Camera): Vector3
	local look = camera.CFrame.LookVector
	local character = Players.LocalPlayer.Character
	local root = character and character.PrimaryPart
	local depth = if root then (root.Position - camera.CFrame.Position):Dot(look) else 74
	return camera.CFrame.Position + look * depth
end

-- how loud (0..1) and how far to the side (-1..1) something is
local function placed(position: Vector3): (number, number)
	local camera = workspace.CurrentCamera
	if not camera then
		return 1, 0
	end
	local offset = position - focus(camera)
	local far = offset.Magnitude / HEARD
	if far >= 1 then
		return 0, 0
	end
	return 1 - far * far * 0.9, math.clamp(offset:Dot(camera.CFrame.RightVector) / PAN_WIDTH, -1, 1)
end

local function start(name: string, loud: number, pan: number, pitch: number, depth: number): boolean
	local pool, slot = poolOf(name), Sounds.slots[name]
	if not pool then
		return false
	end
	local now = os.clock()
	if now - pool.last < slot.gap then
		return false
	end
	pool.last = now
	pool.turn = pool.turn % #slot.clips + 1
	local clip = Sounds.clips[slot.clips[pool.turn]]
	local voice = freeVoice(pool.takes[pool.turn], now)
	local s = voice.sound
	local speed = rng:NextNumber(slot.pitch[1], slot.pitch[2]) * pitch
	s.PlaybackSpeed = speed
	s.Volume = slot.volume * clip.gain * loud
	local camera = workspace.CurrentCamera
	if voice.seat and camera then
		voice.seat.WorldPosition = camera.CFrame:PointToWorldSpace(Vector3.new(pan * 60, 0, -100))
	end
	s:Play()
	voice.started = now
	voice.ends = now + (s.PlaybackRegion.Max - s.PlaybackRegion.Min) / speed
	if slot.layers and depth < 2 then
		for _, layer in slot.layers do
			start(layer, loud, pan, pitch, depth + 1)
		end
	end
	return true
end

local function playAt(name: string, position: Vector3?, pitch: number, loud: number): boolean
	if not started then
		return false
	end
	local pan = 0
	if position then
		local near
		near, pan = placed(position)
		loud *= near
	end
	if loud < 0.03 then
		return false
	end
	return start(name, loud, pan, pitch, 0)
end

-- Plays a slot of shared/Sounds. Without a position it plays in the middle.
function Sound.play(name: string, position: Vector3?, pitch: number?)
	playAt(name, position, pitch or 1, 1)
end

-- For films, where the camera is far from everything: how loud, and how far to the side (-1..1), instead of a place
function Sound.cue(name: string, loud: number?, pitch: number?, pan: number?)
	if started then
		start(name, loud or 1, pan or 0, pitch or 1, 0)
	end
end

---------------------------------------------------------------------------
-- beds: sounds that go on
---------------------------------------------------------------------------

type Bed = { sound: Sound, volume: number, pitch: number, ease: number, ends: number }
local beds: { [string]: Bed } = {}

local function setBed(name: string, loud: number, pitch: number, ease: number, ends: number)
	local pool, slot = poolOf(name), Sounds.slots[name]
	if not started or not pool then
		return
	end
	local bed = beds[name]
	if not bed then
		bed = { sound = pool.takes[1][1].sound, volume = 0, pitch = 1, ease = 0, ends = 0 }
		beds[name] = bed
	end
	bed.volume = slot.volume * Sounds.clips[slot.clips[1]].gain * loud
	bed.pitch, bed.ease, bed.ends = pitch, ease, ends
	local s = bed.sound
	if loud > 0 and not s.IsPlaying then
		s.Looped = true
		s.LoopRegion = s.PlaybackRegion
		s.PlaybackSpeed = pitch
		s.Volume = 0
		s:Play()
	end
end

-- Goes on until it is asked for with loud = 0. Comes, goes and changes softly, so it can be called every frame
function Sound.bed(name: string, loud: number, pitch: number?)
	local bed = beds[name]
	setBed(name, loud, pitch or (if bed then bed.pitch else 1), 6, math.huge)
end

local function bedFrame(dt: number, now: number)
	for _, bed in beds do
		local s = bed.sound
		if s.IsPlaying then
			local want = if now < bed.ends then bed.volume else 0
			local near = math.min(1, dt * bed.ease)
			s.Volume += (want - s.Volume) * near
			s.PlaybackSpeed += (bed.pitch - s.PlaybackSpeed) * near
			if want == 0 and s.Volume < 0.01 then
				s:Stop()
			end
		end
	end
end

---------------------------------------------------------------------------
-- pops, notes and pickups
---------------------------------------------------------------------------

-- the pitch of a step of the scale. The clip `Note` and everything tuned to it stay in key
local function note(step: number): number
	return 2 ^ (SCALE[math.clamp(step, 1, #SCALE)] / 12)
end
Sound.note = note

-- fast at first, then slower: 3 kills = second step, 10 = fourth, 100 = the top
local function comboStep(combo: number): number
	return 1 + math.floor(1.75 * math.log(1 + combo / 3, 2))
end

-- kills of one blast arrive together: they are played one after the other, as a crackle
local function enqueue(name: string, position: Vector3?, pitch: number, volume: number)
	if #queue < MAX_QUEUE then
		table.insert(queue, { name = name, position = position, pitch = pitch, volume = volume })
	end
end

local function drainQueue(now: number)
	if #queue == 0 or now < nextQueued then
		return
	end
	local item = table.remove(queue, 1) :: Queued
	playAt(item.name, item.position, item.pitch, item.volume)
	-- the longer the line, the faster it goes
	nextQueued = now + rng:NextNumber(0.03, 0.05) * (if #queue > 4 then 0.7 else 1)
end

local function onKill(data: any)
	if (data.hold or 0) > 0 then
		return -- elites and bosses burst later, see onBeat
	end
	local pop = POPS[rng:NextInteger(1, #POPS)]
	if not data.mine then
		enqueue(pop, data.position, rng:NextNumber(0.85, 1), 0.4)
		return
	end
	local step = comboStep(data.combo or 0)
	enqueue(pop, data.position, 0.86 + 0.045 * step + 0.02 * Heat.power(), 1)
	if (data.combo or 0) >= 10 and data.combo % 10 == 0 then -- every tenth rings on top
		playAt("CritTing", data.position, 0.7 + 0.04 * math.min(data.combo // 10, 10), 1)
	end
	if (data.combo or 0) >= 2 then
		-- a neighbour note now and then makes a melody instead of one repeated tone
		local wander = rng:NextInteger(0, 2)
		playAt("PopNote", data.position, COMBO_ROOT * note(step + wander), 1)
	end
end

-- the sound of sliding on a rail or a line: goes on while the messages keep coming
local function ride(kind: string)
	setBed("GrindLoop", 1, if kind == "Zip" then 1.25 else 1, 14, os.clock() + 0.2)
end

local gemStep, gemAt = 0, 0
local function onGem()
	local now = os.clock()
	gemStep = if now - gemAt > 0.7 then 1 else gemStep + 0.5
	gemAt = now
	playAt("Gem", nil, note(math.floor(gemStep)), 1)
end

---------------------------------------------------------------------------
-- music
---------------------------------------------------------------------------

local musicSetting = 1
local surge, boss, cardsOpen = false, false, false
local trip = false -- between two sectors: the music sounds as behind the cards
local duckLevel, duckEnds = 1, 0
local level, speed, high = 0, 1, 0
local fighting = false -- a run is on and not over
local musicSector = 0 -- the sector the fight track was picked for

-- a new track for every sector, the last one belongs to the boss
local function sectorMusic(n: number)
	if n == musicSector then
		return
	end
	musicSector = n
	if n >= Sectors.COUNT then
		Music.boss()
	else
		Music.battle()
	end
end

local function startRun(run: State.Run?)
	surge, boss, cardsOpen = false, false, false
	fighting = true
	musicSector = 0
	sectorMusic(if run then run.sector else 1)
end

local function toHub()
	surge, boss, cardsOpen = false, false, false
	fighting = false
	Music.hub()
end

-- the music steps back for a big moment
local function duck(to: number, time: number)
	duckLevel = to
	duckEnds = os.clock() + time
end

local function musicFrame(dt: number, now: number)
	local ducked = now < duckEnds
	local calm = cardsOpen or trip
	local wantLevel = (if ducked then duckLevel else 1) * (if boss or Heat.over then 1.25 elseif surge then 1.18 else 1) * (if calm then 0.7 else 1)
	local wantSpeed = if surge then 1.07 elseif boss then 1.04 else 1
	local wantHigh = if calm then -26 elseif ducked then -10 else 0
	level += (wantLevel - level) * math.min(1, dt * (if ducked then 12 else 1.6))
	speed += (wantSpeed - speed) * math.min(1, dt * 2)
	high += (wantHigh - high) * math.min(1, dt * 5)
	musicGroup.Volume = level * musicSetting
	Music.step(dt, speed, fighting and Heat.over)
	muffle.HighGain = high
	muffle.MidGain = high * 0.35
end

---------------------------------------------------------------------------
-- Bus
---------------------------------------------------------------------------

-- 0 to 1, heard at once. The settings page uses it while a finger is still on the slider
function Sound.setVolume(key: string, value: number)
	if key == "music" then
		musicSetting = value
	else
		TweenService:Create(effects, TweenInfo.new(0.15), { Volume = value }):Play()
	end
end

local function asVolume(value: any, default: number): number
	if type(value) == "number" then
		return math.clamp(value, 0, 1)
	end
	return if value == false then 0 else default
end

local function readSettings(profile: any)
	local settings = profile and profile.settings
	if settings then
		Sound.setVolume("music", asVolume(settings.music, 1))
		Sound.setVolume("sfx", asVolume(settings.sfx, 1))
	end
end

local lastCards: any = nil
local function onCards(cards: any)
	cardsOpen = cards ~= nil
	if cards and cards.choices then
		for i = 1, #cards.choices do
			task.delay(0.1 + i * 0.09, playAt, "CardDeal", nil, 0.9 + i * 0.1, 1)
		end
	end
	lastCards = cards
end

local function onPickCard(i: number)
	local choice = lastCards and lastCards.choices and lastCards.choices[i]
	if choice and choice.kind == "evolve" then
		duck(0.3, 1.8)
		Sound.play("Evolve")
	else
		Sound.play("CardPick")
	end
end

local function onRunEnd(data: any)
	surge, boss, cardsOpen = false, false, false
	fighting = false
	table.clear(queue)
	duck(0.12, 2.8)
	Sound.play(if data and data.win then "Victory" else "Defeat")
end

local function onSurgeWarning()
	duck(0.45, 3.2)
	Sound.play("SurgeRiser")
	Sound.play("SurgeSiren")
end

-- what an ultimate adds to the common blow
local ULT_SOUNDS: { [string]: string } = {
	bubble = "PopGoo",
	quake = "Slam",
	storm = "Zap",
	feast = "DinnerBell",
	freeze = "Ice",
	meteor = "Explosion",
	shadow = "BlackHole",
	dance = "Milestone",
	rampage = "Claw",
	nova = "BoomBig",
}

-- what it adds to the rising sound before
local ULT_GATHERS: { [string]: string } = {
	bubble = "DecoyInflate",
	storm = "Draft",
	meteor = "RocketLaunch",
	shadow = "GooBombSuck",
	dance = "CardDeal",
	nova = "BlackHole",
}
-- how high the common blow sounds: light ones above 1, heavy ones below
local ULT_PITCH: { [string]: number } = { bubble = 1.18, quake = 0.86, feast = 1.12, freeze = 1.1, meteor = 0.92, shadow = 0.96, dance = 1.08, nova = 0.8 }
-- what is heard with every later beat: slot, pitch of the first one, and how much the next one differs
local ULT_ECHOES: { [string]: { any } } = {
	bubble = { "BubbleTrap", 1, 0.07 },
	quake = { "Slam", 0.92, -0.1 },
	storm = { "Zap", 1.1, -0.08 },
	feast = { "DinnerBell", 0.94, -0.06 },
	freeze = { "Ice", 1.35, 0 },
	meteor = { "Explosion", 1.1, -0.04 },
	shadow = { "Dash", 0.72, 0 },
	dance = { "Milestone", 1, 0.12 },
	rampage = { "Claw", 0.88, 0 },
	nova = { "Shimmer", 0.8, 0 },
}

-- The big effects say where they are: a rising sound on gather, nothing on hold, low and bright together on the hit.
-- The music makes room for it.
-- the pack show: one sound per beat, no music in the hold. Every duck ends by itself, so a skip leaves nothing behind
local PACK_SOUNDS = {
	tell = "PackWhistle",
	land = "PackLand",
	thump = "PackThump",
	gather = "PackStrain",
	hit = "PackBurst",
	rise = "PackGunRise",
	reveal = "Reveal",
	catch = "PackCatch",
	card = "PackFanfare",
}
local PACK_DUCKS = { land = { 0.5, 0.5 }, gather = { 0.25, 0.6 }, hold = { 0, 0.28 }, hit = { 0.2, 1.2 }, volley = { 0.5, 0.6 }, card = { 0.3, 1.5 } }

local function onPackBeat(beat: string, k: number?)
	local ducked = PACK_DUCKS[beat]
	if ducked then
		duck(ducked[1], ducked[2])
	end
	local name = PACK_SOUNDS[beat]
	if name then
		Sound.play(name, nil, 0.85 + 0.15 * (k or 1)) -- every thump a little higher
	end
end

local TIER_SOUNDS = { "Combo25", "Combo25", "Combo50", "Combo100", "Combo100" }

-- the kill streak and the rare moments: what -> beat -> what to play. Same rule: rising, silence, low and bright together
local RARE_BEATS: { [string]: { [string]: (Vector3?, number) -> () } } = {
	Rampage = {
		hit = function(_, tier)
			playAt(TIER_SOUNDS[tier] or "Combo100", nil, 0.86 + 0.07 * tier, 1)
			if tier >= 4 then
				Sound.play("BoomBig")
			end
		end,
	},
	Overdrive = {
		tell = function(at)
			Sound.play("BigTell", at)
		end,
		gather = function(at)
			duck(0.3, 0.4)
			Sound.play("UltGather", at)
		end,
		hold = function()
			duck(0, 0.14)
		end,
		hit = function(at)
			duck(0.35, 0.8)
			Sound.play("SurgeStart")
			Sound.play("Ultimate", at)
		end,
		tick = function(_, left)
			playAt("UiTick", nil, 1.5 - 0.15 * left, 1)
		end,
		over = function(at)
			Sound.play("SurgeEnd", nil, 0.85)
			Sound.play("DecoyPop", at)
		end,
	},
	Massacre = {
		hold = function()
			duck(0, 0.32)
			Sound.play("BigTell", nil, 0.6)
		end,
		hit = function(at)
			duck(0.25, 1.3)
			Sound.play("PopBoss", at)
			Sound.play("Combo100", nil, 0.85)
			Sound.play("Cheer")
		end,
	},
	Golden = {
		tell = function()
			duck(0.5, 0.8)
			Sound.play("Reveal")
		end,
		glint = function(at)
			Sound.play("Shimmer", at, 1.15)
		end,
		hit = function()
			duck(0.3, 1.2)
			Sound.play("PackBurst")
			Sound.play("PackFanfare")
		end,
		coin = function(_, i)
			playAt("Coin", nil, 0.9 + 0.035 * i, 1) -- every one a little higher
		end,
		away = function(at)
			Sound.play("DecoyPop", at)
		end,
	},
	Legend = {
		gather = function(at)
			duck(0.25, 0.4)
			Sound.play("UltGather", at)
		end,
		hold = function()
			duck(0, 0.14)
		end,
		hit = function(at)
			duck(0.3, 1.4)
			Sound.play("Evolve")
			Sound.play("Ultimate", at)
			Sound.play("Shimmer")
		end,
	},
	Chain = {
		boom = function(at)
			playAt("Explosion", at, 1, 0.7)
		end,
		bolt = function(at)
			playAt("Zap", at, 1, 0.7)
		end,
	},
}

local function onBeat(data: any)
	local at, beat = data.position, data.beat
	local rare = RARE_BEATS[data.what]
	if rare then
		local play = rare[beat]
		if play then
			play(at, data.k or 1)
		end
		return
	end
	if data.what == "Ult" then
		local loud = if data.mine then 1 else 0.5
		if beat == "tell" then
			playAt("BigTell", at, 1, loud)
		elseif beat == "gather" then
			playAt("UltGather", at, 1, loud)
			local more = ULT_GATHERS[data.id]
			if more then
				playAt(more, at, 1, loud * 0.8)
			end
			if data.mine then
				duck(0.35, 0.5)
			end
		elseif beat == "hold" and data.mine then
			duck(0.04, 0.15)
		elseif beat == "hit" then
			if data.mine then
				duck(0.45, 0.9)
			end
			playAt("Ultimate", at, ULT_PITCH[data.id] or 1, loud)
			playAt(ULT_SOUNDS[data.id] or "Slam", at, 1, loud)
		elseif beat == "echo" then
			local echo = ULT_ECHOES[data.id]
			if echo then
				playAt(echo[1], at, echo[2] + echo[3] * ((data.k or 1) - 1), loud * 0.85)
			end
		end
	elseif data.what == "Boss" then
		if beat == "gather" then
			duck(0.15, 1)
			Sound.play("BossGather")
		elseif beat == "pop" then -- every one a little higher
			playAt("BossPop", at, 0.8 + 0.12 * (data.k or 1), 1)
		elseif beat == "hold" then
			duck(0, 0.28)
		elseif beat == "hit" then
			duck(0.2, 1.4)
			Sound.play("PopBoss", at)
		end
	elseif data.what == "Elite" then
		Sound.play("PopElite", at)
	elseif data.what == "Arrive" then
		Sound.play(if beat == "gather" then "BossFalling" else "BossLand", at)
	elseif data.what == "Pack" then
		onPackBeat(beat, data.k)
	elseif data.what == "Surge" and beat == "echo" then
		Sound.play("GooBig", at)
	end
end

local function onArrival(slotName: string, time: number)
	duck(0.25, time)
	Sound.play(slotName)
end

-- the countdown to a flight: alone or by portal (FlyCount) or on a party pad (PadCount). They are heard as one, so never twice
local counts: { fly: number?, pad: number? } = {}
local counted: number? = nil -- the number heard last

local function countBeat(left: number)
	local C = Sounds.count
	local step = C.steps[left]
	if not step then
		return
	end
	local pitch = 2 ^ (step / 12)
	if left <= C.duckFrom then
		duck(0.55, 1.1)
	end
	playAt("CountBeat", nil, pitch, C.loud[left])
	if left <= C.double then
		task.delay(C.doubleAfter, function()
			if counted == left then
				playAt("CountBeat", nil, pitch, C.loud[left] * C.doubleLoud)
			end
		end)
	end
end

local function onCount()
	local before, left = counted, counts.fly or counts.pad
	if left == before then
		return
	end
	counted = left
	if left and left > 0 then
		countBeat(left)
	elseif left == 0 or before and before > 0 and Players.LocalPlayer:GetAttribute("RunId") ~= nil then -- a leader may start early
		duck(0.3, 1)
		Sound.play("CountGo")
	elseif before and before > 0 then
		Sound.play("CountCancel")
	end
end

-- the last seconds before the gate to the next sector closes
local gateSecond = 0
local function gateFrame(now: number)
	local gate = State.run and State.run.gate
	local left = if gate and not gate.through then math.ceil(gate.ends - now) else 0
	if left ~= gateSecond then
		gateSecond = left
		if left > 0 and left <= Sounds.count.gate then
			Sound.play("GateTick")
		end
	end
end

local healthAt = -1 -- when a health pack was taken: its chime stands for the healing too

local function onPowerTaken(data: any)
	if data.mine then
		if data.kind == "Health" then
			healthAt = os.clock()
		elseif data.kind == "Bomb" then
			duck(0.45, 0.7)
		end
	end
	playAt(`Power{data.kind}`, data.position, 1, if data.mine then 1 else Sounds.powerFar)
end

-- messages that only play one slot where they happen
local AT_POSITION = {
	Jump = "Jump",
	DoubleJump = "DoubleJump",
	Dash = "Dash",
	Slam = "Slam",
	Land = "Land",
	PlatformCrack = "PlatformCrack",
	PlatformSink = "PlatformSink",
	Bounce = "Bounce",
	Cannon = "Cannon",
	Skid = "Skid",
	GeyserHiss = "Draft",
	GeyserBurst = "GeyserBurst",
	TubeIn = "Dash",
	TubeOut = "Bounce",
}

-- moves without a sound of their own message
local MOVE_SOUNDS: { [string]: string } = {
	Vault = "Vault",
	Mantle = "Grab",
	WallLeft = "Step",
	WallRight = "Step",
	WallKick = "WallKick",
	Climb = "Grab",
	Zip = "Zip",
	Rail = "RailOn",
	Bar = "Swing",
	Twist = "Hoop",
	Updraft = "Draft",
	Roll = "Tumble",
	Slide = "Swing",
	Tube = "Zip",
	Geyser = "Bounce",
	Portal = "Portal",
}

local function listen()
	for message, slotName in AT_POSITION do
		Bus.on(message, function(position)
			Sound.play(slotName, if typeof(position) == "Vector3" then position else nil)
		end)
	end
	Bus.on("Siege", function(position)
		Sound.play("Climbers", position)
	end)
	Bus.on("Pounce", function(position)
		Sound.play("Pounce", position)
	end)
	Bus.on("LairWake", function(position)
		duck(0.5, 0.8)
		Sound.play("RoarElite", position)
	end)
	Bus.on("LairClear", function(position)
		Sound.play("Milestone")
		Sound.play("Coin", position)
	end)
	Bus.on("LairThief", function()
		Sound.play("DoubleJump")
		Sound.play("Reveal")
	end)
	Bus.on("CampWarning", function()
		duck(0.5, 0.8)
		Sound.play("CampWarning")
	end)
	Bus.on("PlayPressed", function()
		Sound.play("Portal")
	end)
	Bus.on("Move", function(data)
		local name = MOVE_SOUNDS[data.name]
		if name then
			Sound.play(name, data.position)
		end
	end)
	Bus.on("Flow", function(data) -- every new move in a chain climbs the scale
		Sound.play("Flow", nil, note(data.level * 2))
	end)
	-- hook anchors: a whoosh through the lowest point, a kick at the end, a note higher for every anchor of a chain
	Bus.on("SwingLow", function(position)
		Sound.play("Swing", position)
	end)
	Bus.on("SwingLaunch", function(position)
		Sound.play("Bounce", position)
	end)
	Bus.on("SwingChain", function(count)
		Sound.play("Flow", nil, note(math.min(count, 12) * 2))
	end)
	Bus.on("Grind", function(data)
		if data.kind == "Rail" or data.kind == "Zip" then
			ride(data.kind)
		elseif data.kind == "WallLeft" or data.kind == "WallRight" or data.kind == "Climb" then
			Sound.play("Step", data.position)
		end
	end)
	Bus.on("UiSound", function(name)
		Sound.play(Sounds.ui[name] or name)
	end)
	Bus.on("Kill", onKill)
	Bus.on("Hit", function(data)
		Sound.play(if data.crit then "Crit" else "Hit", data.position)
	end)
	Bus.on("Shot", function(data)
		playAt(data.gun, data.position, 1, if data.mine then 1 else 0.35)
	end)
	Bus.on("Hurt", function()
		Sound.play("Hurt")
	end)
	Bus.on("Heal", function(amount)
		if (tonumber(amount) or 0) >= 5 and os.clock() - healthAt > 0.5 then -- regeneration stays silent
			Sound.play("Heal")
		end
	end)
	Bus.on("PowerSpawn", function(data)
		Sound.play("PowerSpawn", data.position)
	end)
	Bus.on("PowerTaken", onPowerTaken)
	Bus.on("Guard", function(on)
		if on then
			playAt("PowerShield", nil, 1.2, 0.5)
		end
	end)
	Bus.on("PowerEnd", function()
		Sound.play("PowerEnd")
	end)
	Bus.on("FlyCount", function(left)
		counts.fly = left
		onCount()
	end)
	Bus.on("PadCount", function(left)
		counts.pad = left
		onCount()
	end)
	Bus.on("XpGain", onGem)
	Bus.on("CoinGain", function()
		Sound.play("Coin")
	end)
	Bus.on("LevelUp", function()
		duck(0.5, 1)
		Sound.play("LevelUp")
	end)
	Bus.on("Cards", onCards)
	Bus.on("Trip", function(on)
		trip = on == true
	end)
	Bus.on("PickCard", onPickCard)
	Bus.on("ComboMilestone", function(count)
		if count < 25 then
			playAt("Combo25", nil, 0.9, 0.7)
		else
			Sound.play(if count >= 100 then "Combo100" elseif count >= 50 then "Combo50" else "Combo25")
		end
	end)
	Bus.on("SurgeWarning", onSurgeWarning)
	Bus.on("SurgeStart", function()
		surge = true
		Sound.play("SurgeStart")
	end)
	Bus.on("SurgeEnd", function()
		surge = false
		Sound.play("SurgeEnd")
	end)
	Bus.on("Elite", function()
		onArrival("RoarElite", 1.2)
	end)
	Bus.on("Boss", function()
		boss = true
		Music.boss()
		onArrival("RoarBoss", 2.2)
	end)
	Bus.on("BossPhase", function(data)
		Sound.play("RoarBoss", data.position)
	end)
	Bus.on("BossMove", function(data)
		Sound.play(if data.move == "wave" then "Slam" elseif data.move == "beam" then "BlackHole" else "DecoyInflate", data.position)
	end)
	Bus.on("Sector", function(data)
		sectorMusic(data.n)
		Sound.play("Milestone")
	end)
	Bus.on("BossDown", function()
		boss = false
	end)
	Bus.on("UltReady", function()
		Sound.play("UltReady")
	end)
	Bus.on("Beat", onBeat)
	Bus.on("Down", function(player)
		playAt("Down", nil, 1, if player == Players.LocalPlayer then 1 else 0.5)
	end)
	Bus.on("Revived", function()
		Sound.play("Revive")
	end)
	Bus.on("RunStart", startRun)
	Bus.on("Film", function(seconds: number) -- the opening has the sounds for itself
		duck(0.2, seconds)
	end)
	Bus.on("Launch", function()
		duck(0.4, 1.5)
		Sound.play("Cannon")
		Sound.play("SkyRush")
	end)
	Bus.on("Dive", function()
		duck(0.45, 2)
		Sound.play("SkyRush", nil, 0.85)
	end)
	Bus.on("FlightEnd", function(feet)
		if feet then -- nil when the trip was called off
			Sound.play("PlanetLand", feet)
		end
	end)
	Bus.on("RunEnd", onRunEnd)
	Bus.on("RunClosed", toHub)
	Bus.on("ResultsClosed", toHub)
	Bus.on("Profile", readSettings)
end

-- two soft thumps while you are nearly out of health
local nextBeat = 0
local function lowHealthFrame(now: number)
	local run = State.run
	if not run or run.down or run.paused or run.hp <= 0 or run.hp > run.maxHp * 0.3 or now < nextBeat then
		return
	end
	nextBeat = now + 0.95
	Sound.play("LowHealth")
end

-- one slot after the other, so joining does not stutter
local function warmUp()
	local all: { Instance } = {}
	for name in Sounds.slots do
		local pool = poolOf(name)
		if pool then
			for _, voices in pool.takes do
				table.insert(all, voices[1].sound)
			end
		end
		task.wait()
	end
	ContentProvider:PreloadAsync(all)
end

function Sound.init()
	if started then
		return
	end
	started = true
	stage.Parent = workspace
	Music.init(musicGroup)
	readSettings(State.profile)
	listen()
	if State.run then
		startRun(State.run)
	else
		toHub()
	end
	RunService.Heartbeat:Connect(function(dt)
		local now = os.clock()
		drainQueue(now)
		musicFrame(dt, now)
		lowHealthFrame(now)
		gateFrame(now)
		bedFrame(dt, now)
	end)
	task.spawn(warmUp)
end

return Sound
