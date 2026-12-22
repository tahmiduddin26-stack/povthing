--!strict
-- The bought kill effect: what your own kills throw on top of the normal burst. Looks and numbers are in shared/Extras.
-- Vfx calls Vfx.killStyle for every small kill of yours that gets the full pop, elites and bosses come from the Bus.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Bus = require(script.Parent.Bus)
local Extras = require(ReplicatedStorage.Shared.Extras)
local State = require(script.Parent.State)
local Vfx = require(script.Parent.Vfx)

local CONFETTI_POWER = 20

local KillFx = {}

local turn = 0
local window, inWindow = 0, 0

local function worn(): Extras.Style?
	local profile = State.profile
	return if profile then Extras.styleById[profile.burst] else nil
end

local function play(style: Extras.Style, middle: Vector3, floor: Vector3, k: number)
	turn = turn % #style.colors + 1
	local color = style.colors[turn]
	local share = Vfx.quality() / 3
	for _, pop in style.pops or {} do
		Vfx.emit(pop.kind, middle, color, pop.size * k, math.max(1, math.round(pop.count * share * k)))
	end
	if style.confetti then
		Vfx.confetti(floor, style.confetti * k, CONFETTI_POWER * math.sqrt(k))
	end
	local wave = style.wave
	if wave then
		Vfx.wave(wave.kind, floor, color, 1, wave.to * k, wave.time)
	end
end

local function small(middle: Vector3, floor: Vector3)
	local style = worn()
	if not style then
		return
	end
	local now = os.clock()
	if now - window > 0.1 then
		window, inWindow = now, 0
	end
	inWindow += 1
	if inWindow <= Extras.BURSTS_PER_TENTH[Vfx.quality()] then
		play(style, middle, floor, 1)
	end
end

local function big(data: any)
	local hold = data.hold or 0
	local style = worn()
	if style and data.mine and hold > 0 then
		task.delay(hold, function()
			play(style, data.position, Vfx.floorUnder(data.position), Extras.BURST_BIG)
		end)
	end
end

function KillFx.init()
	Vfx.killStyle = small
	Bus.on("Kill", big)
end

return KillFx
