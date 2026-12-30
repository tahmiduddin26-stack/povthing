--!strict
-- The rare moments in the world: the golden monster and its jackpot, MASSACRE, a legendary card taking effect, chains of explosions and
-- lightning, and the ghosts of GHOST PARADE. Beats: VFX.md. Words and flying coins are in client/FrenzyHud.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Bus = require(script.Parent.Bus)
local Heat = require(script.Parent.Heat)
local Moments = require(script.Parent.Moments)
local Pieces = require(script.Parent.Pieces)
local State = require(script.Parent.State)
local Strokes = require(script.Parent.Strokes)
local Vfx = require(script.Parent.Vfx)
local ArenaView = require(script.Parent.Game.ArenaView)
local MonsterView = require(script.Parent.Game.MonsterView)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local Rare = {}

local T = GameConfig.Assets
local hex = Color3.fromHex
local WHITE = Color3.new(1, 1, 1)
local BLACK = hex("0B0814")
local GOLD, AMBER, CREAM = hex("FFD23F"), hex("C26A00"), hex("FFF3B8")
local V, C = Vector3.new, CFrame.new
local PARKED = CFrame.new(0, 9000, 0)
local UPRIGHT = CFrame.Angles(0, 0, math.rad(90))

local folder = Instance.new("Folder")
folder.Name = "Rare"

local function some(count: number): number
	return Strokes.share(count, Vfx.quality())
end

local function tell(what: string, beat: string, position: Vector3?, k: number?)
	Bus.fire("Beat", { what = what, beat = beat, position = position, mine = true, k = k })
end

local function plainPart(name: string, color: Color3): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.Color = color
	p.Material = Enum.Material.Neon
	p.CFrame = PARKED
	p.Parent = folder
	return p
end

---------------------------------------------------------------------------
-- the golden monster: light under it, a column that shows from afar, a trail of sparkles
---------------------------------------------------------------------------

type Beacon = { id: number?, at: Vector3, seen: boolean, born: number, glintAt: number }
local beacon: Beacon? = nil
local COLUMN = 15
local column: Part
local rays: Part
local dust: ParticleEmitter

local function buildBeacon()
	column = plainPart("Column", GOLD)
	column.Shape = Enum.PartType.Cylinder
	column.Transparency = 0.55
	rays = plainPart("Light", GOLD)
	rays.Transparency = 1
	rays.Size = V(15, 0.05, 15)
	local decal = Instance.new("Decal")
	decal.Texture, decal.Face, decal.Color3, decal.Transparency = T.Rays, Enum.NormalId.Top, GOLD, 0.1
	decal.Parent = rays
	dust = Instance.new("ParticleEmitter")
	dust.Texture = T.Sparkle
	dust.Color = ColorSequence.new(CREAM, GOLD)
	dust.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 1.5), NumberSequenceKeypoint.new(1, 0) })
	dust.Lifetime = NumberRange.new(0.8, 1.4)
	dust.Speed = NumberRange.new(1, 3)
	dust.SpreadAngle = Vector2.new(180, 180)
	dust.Acceleration = V(0, -3, 0)
	dust.RotSpeed = NumberRange.new(-180, 180)
	dust.LightEmission, dust.LightInfluence = 0.7, 0
	dust.Shape = Enum.ParticleEmitterShape.Sphere
	dust.Enabled = false
	dust.Parent = column
end

local function hideBeacon()
	beacon = nil
	dust.Enabled = false
	column.CFrame, rays.CFrame = PARKED, PARKED
end

-- where the golden one is, for the arrow at the edge of the screen
function Rare.golden(): Vector3?
	return if beacon then beacon.at else nil
end

local function goldenAppears(data: any)
	local at: Vector3 = data.at
	beacon = { id = data.id, at = at, seen = false, born = os.clock(), glintAt = 0 }
	dust.Rate = ({ 6, 12, 20 })[Vfx.quality()]
	dust.Enabled = true
	tell("Golden", "tell", at)
	local set = Pieces.open(at + V(0, 0.3, 0), at)
	Moments.play(0.9, {
		{
			at = 0,
			run = function()
				Strokes.pull(set, GOLD, some(10), 16, 0.22, 1.2)
			end,
		},
		{
			at = 0.25,
			run = function()
				Strokes.core(set, CREAM, 8, 1.5)
				Strokes.star(set, { CREAM, GOLD, AMBER }, some(12), 20, 2.2, 1.4, 0.25)
				Strokes.ring(set, GOLD, 5, 24, 0.5, 0.05)
				Vfx.emit("Stars", at + V(0, 3, 0), GOLD, 5, some(10))
			end,
		},
	}, set)
end

local function stepBeacon()
	local b = beacon
	if not b then
		return
	end
	local now = os.clock()
	local e = if b.id then MonsterView.byId[b.id] else nil
	if e then
		b.seen = true
		b.at = ArenaView.origin + V(e.x, e.y, e.z)
		MonsterView.gild(b.id :: number)
	elseif b.id and (b.seen or now - b.born > 4) then
		hideBeacon() -- it is gone, and nobody told us how
		return
	end
	local grow = math.min((now - b.born) / 0.4, 1)
	local breath = 1 + 0.12 * math.sin(now * 4)
	column.Size = V(COLUMN * grow, 1.7 * breath, 1.7 * breath)
	column.CFrame = C(b.at + V(0, COLUMN * grow * 0.5, 0)) * UPRIGHT
	rays.CFrame = C(b.at + V(0, 0.35, 0)) * CFrame.Angles(0, now * 1.2, 0)
	if now > b.glintAt then
		b.glintAt = now + 1.6
		tell("Golden", "glint", b.at)
		Vfx.ring(b.at, 10, GOLD, 0.6)
	end
end

-- the jackpot: a fountain of coins that comes up in four bursts and flies into the counters
local FOUNTAIN = { 0.09, 0.22, 0.34, 0.45 }

local function jackpot(at: Vector3, coins: number)
	local set = Pieces.open(Vfx.floorUnder(at + V(0, 2, 0)) + V(0, 0.3, 0), at)
	local beats: { any } = {
		{
			at = 0, -- tell and hold in one: it turns white and everything hangs
			run = function()
				Vfx.slow(0.1, 0.09)
				Vfx.punch(0.06, 0.4, 0.09)
				Vfx.emit("Flare", at + V(0, 3, 0), WHITE, 16, 1)
			end,
		},
		{
			at = FOUNTAIN[1],
			run = function()
				tell("Golden", "hit", at)
				Vfx.flash(CREAM, 0.4, 0.2)
				Vfx.shakeFrom(at, 0.55, 0.45)
				Strokes.core(set, CREAM, 12, 2)
				Strokes.star(set, { CREAM, GOLD, AMBER }, some(18), 32, 3, 1.6, 0.35)
				Strokes.splash(set, GOLD, some(18), 3, 24, 3, 3, 0.7)
				Vfx.emit("Rays", at + V(0, 2, 0), GOLD, 40, 1)
				Vfx.column(at, GOLD, 4, 26, 0.6)
				Bus.fire("Jackpot", { at = at, coins = coins })
			end,
		},
		{
			at = FOUNTAIN[1] + 0.08,
			run = function()
				Strokes.ring(set, GOLD, 8, 34, 0.55)
				Strokes.ring(set, WHITE, 6, 24, 0.4, 0.05)
			end,
		},
	}
	for i, late in FOUNTAIN do
		table.insert(beats, {
			at = late + 0.01,
			run = function()
				Vfx.emit("Coins", at + V(0, 2, 0), WHITE, 5 + i * 0.7, some(12))
				Vfx.chunks(at, if i % 2 == 0 then CREAM else GOLD, some(8), 0.9, 28 + i * 3, true)
			end,
		})
	end
	Moments.play(1.6, beats, set)
end

local function goldenGone(data: any)
	local b = beacon
	local at = if b and b.seen then b.at else data.at
	hideBeacon()
	if (data.coins or 0) > 0 then
		jackpot(at, data.coins)
	else -- it got away
		tell("Golden", "away", at)
		Vfx.emit("Smoke", at + V(0, 2, 0), GOLD, 7, some(8))
		Vfx.emit("Stars", at + V(0, 3, 0), GOLD, 3, some(5))
		Bus.fire("Toast", "THE GOLDEN ONE GOT AWAY", "info")
	end
end

---------------------------------------------------------------------------
-- MASSACRE: a breath without colours, then everything at once
---------------------------------------------------------------------------

local BREATH = 0.3

local function onMassacre(data: any)
	local feet = Vfx.feetOf()
	local at: Vector3 = data.at or feet or Vector3.zero
	local near = feet ~= nil and (feet - at).Magnitude < 70 -- a friend's, far away, does not take your colours
	local look = Heat.look() or Heat.TIERS[3]
	local floor = Strokes.floorOf(at)
	local set = Pieces.open(floor, at)
	Moments.play(1.7, {
		{
			at = 0,
			run = function()
				if near then
					tell("Massacre", "hold", at)
					Vfx.drain(1, BREATH)
					Vfx.slow(0.08, BREATH)
					Vfx.punch(0.13, 0.5, BREATH)
				end
			end,
		},
		{
			at = BREATH,
			run = function()
				tell("Massacre", "hit", at)
				Bus.fire("Stamp", {
					text = "MASSACRE!",
					sub = `{data.count or 0} MONSTERS AT ONCE`,
					color = hex("FF7A2E"),
					deep = hex("6A1400"),
					size = 124,
					time = 1.3,
					rank = 7,
				})
				if near then
					Vfx.flash(WHITE, 0.5, 0.22)
					Vfx.shake(0.9, 0.7)
				end
				Strokes.core(set, WHITE, 18, 2)
				Strokes.star(set, { WHITE, look.color, BLACK }, some(20), 46, 4, 1.8, 0.35)
				Strokes.splash(set, look.color, some(26), 5, 38, 5, 4, 1)
				Vfx.emit("Rays", at + V(0, 3, 0), GOLD, 50, 1)
				Vfx.chunks(floor, look.color, some(20), 1.4, 40, true)
			end,
		},
		{
			at = BREATH + 0.09,
			run = function()
				Strokes.ring(set, look.color, 12, 52, 0.6, 0, Strokes.pick("GooRing", T.Shockwave))
				Strokes.ring(set, WHITE, 8, 36, 0.4, 0.05)
				Vfx.emit("Coins", at + V(0, 3, 0), WHITE, 6, some(14))
			end,
		},
		{
			at = BREATH + 0.4,
			run = function()
				Vfx.confetti(floor, some(24), 36, true)
			end,
		},
	}, set)
end

---------------------------------------------------------------------------
-- a legendary card takes effect, as soon as the fight goes on
---------------------------------------------------------------------------

local waiting: any = nil
local waitedFrom = 0
local LEGEND_HIT = 0.5

local function legend(data: any)
	local start = Vfx.feetOf()
	if not start then
		return
	end
	local info = Weapons.legendaryById[data.id]
	local color: Color3 = if info then info.color else GOLD
	local at: Vector3 = start
	local set = Pieces.open(start + V(0, 0.3, 0), start)
	Moments.play(
		2,
		{
			{
				at = 0,
				run = function()
					tell("Legend", "gather", at)
					Vfx.emit("Flare", at + V(0, 5, 0), WHITE, 10, 1)
					Vfx.dim(0.8, LEGEND_HIT - 0.05)
					Strokes.shade(set, 30, 0.3, LEGEND_HIT)
					Strokes.pull(set, GOLD, some(16), 28, 0.36, 1.6)
				end,
			},
			{
				at = LEGEND_HIT - 0.12,
				run = function()
					tell("Legend", "hold", at)
				end,
			},
			{
				at = LEGEND_HIT,
				run = function()
					tell("Legend", "hit", at)
					Bus.fire("Stamp", {
						text = data.title or (if info then info.title else "LEGENDARY!"),
						sub = data.blurb or (if info then info.blurb else ""),
						color = color,
						deep = AMBER,
						size = 88,
						time = 2.2,
						rank = 9,
						wait = true,
					})
					Vfx.flash(CREAM, 0.5, 0.24)
					Vfx.shake(0.6, 0.5)
					Vfx.punch(0.07, 0.5)
					Strokes.core(set, WHITE, 11, 2)
					-- a crown of light: long rays in gold and the card's own colour
					Strokes.star(set, { CREAM, GOLD, color }, some(20), 36, 3.2, 1.5, 0.45)
					Vfx.column(at, GOLD, 6, 34, 0.7)
					Vfx.emit("Rays", at + V(0, 2, 0), GOLD, 44, 1)
				end,
			},
			{
				at = LEGEND_HIT + 0.09,
				run = function()
					Strokes.ring(set, GOLD, 8, 40, 0.6)
					Strokes.ring(set, color, 6, 28, 0.6, 0.08)
					Vfx.emit("Stars", at + V(0, 3, 0), color, 6, some(14))
				end,
			},
			{
				at = LEGEND_HIT + 0.5,
				run = function()
					Vfx.confetti(at, some(18), 30, true)
				end,
			},
		},
		set,
		function(handle)
			local feet = Vfx.feetOf()
			if handle.clock < LEGEND_HIT and feet then
				at = feet
				Pieces.follow(set, feet + V(0, 0.3, 0), feet)
			end
		end
	)
end

local function stepLegend()
	if waiting and os.clock() - waitedFrom > 0.4 and not (State.run and State.run.paused) then
		local data = waiting
		waiting = nil
		legend(data)
	end
end

---------------------------------------------------------------------------
-- chains: up to fifty blasts a second come in, only so many get the full picture
---------------------------------------------------------------------------

local BLASTS = { 6, 12, 20 } -- full ones a second, by quality
local BOLTS = { 10, 20, 34 }
local BOOM = hex("FF9A2E")
local second, blasts, bolts = 0, 0, 0

local function boom(at: Vector3)
	blasts += 1
	local most = BLASTS[Vfx.quality()]
	local color = Heat.warm(BOOM, 0.7)
	if blasts <= most then
		Vfx.explosion(at, GameConfig.Chain.BoomRadius, color)
	elseif blasts <= most * 2 then -- the short version
		Vfx.ring(at, GameConfig.Chain.BoomRadius, color, 0.3)
		Vfx.emit("Glow", at + V(0, 1.5, 0), color, 10, 1)
	end
end

local function onChain(data: any)
	local from, to = data.from, data.to or {}
	if typeof(from) ~= "Vector3" then
		return
	end
	local now = os.clock()
	if now - second >= 1 then
		second, blasts, bolts = now, 0, 0
	end
	tell("Chain", if data.kind == "bolt" then "bolt" else "boom", from)
	if data.kind == "bolt" then
		for _, at in to do
			bolts += 1
			if bolts <= BOLTS[Vfx.quality()] then
				Vfx.lightning(from, at, hex("B48CFF"))
			end
		end
	else
		boom(from)
		for _, at in to do
			boom(at)
		end
	end
end

---------------------------------------------------------------------------
-- GHOST PARADE: small ghosts that circle everybody who has them
---------------------------------------------------------------------------

type Ghost = { body: Part, tail: Part, face: Part }
local ghosts: { Ghost } = {}
local GHOST = hex("C8FFF0")
local ghostsShown = 0

local function newGhost(): Ghost
	local body, tail, face = plainPart("Ghost", GHOST), plainPart("Tail", hex("8FFFE0")), plainPart("Eyes", BLACK)
	for _, part in { body, tail } do
		local mesh = Instance.new("SpecialMesh")
		mesh.MeshType = Enum.MeshType.Sphere
		mesh.Parent = part
		part.Transparency = 0.2
	end
	face.Material = Enum.Material.SmoothPlastic
	body.Size, tail.Size, face.Size = V(1.9, 2, 1.9), V(1.3, 1.1, 2.6), V(1, 0.5, 0.3)
	return { body = body, tail = tail, face = face }
end

local function stepGhosts()
	local run = State.run
	local used = 0
	if run then
		local L = GameConfig.Legendary
		for _, who in Players:GetPlayers() do
			local count = who:GetAttribute("Ghosts")
			local feet = if type(count) == "number" and count > 0 and who:GetAttribute("RunId") then Vfx.feetOf(who) else nil
			if feet then
				for i = 1, math.min(count :: number, 6) do
					used += 1
					local ghost = ghosts[used] or newGhost()
					ghosts[used] = ghost
					local a = run.time * L.GhostSpin + i / count * math.pi * 2
					local side = V(math.cos(a), 0, math.sin(a))
					local at = feet + side * L.GhostRing + V(0, 3 + math.sin(run.time * 5 + i) * 0.4, 0)
					local frame = CFrame.lookAlong(at, V(-side.Z, 0, side.X))
					ghost.body.CFrame = frame
					ghost.tail.CFrame = frame * C(0, -0.35, 1.3)
					ghost.face.CFrame = frame * C(0, 0.25, -0.86)
				end
			end
		end
	end
	for i = used + 1, ghostsShown do
		local ghost = ghosts[i]
		ghost.body.CFrame, ghost.tail.CFrame, ghost.face.CFrame = PARKED, PARKED, PARKED
	end
	ghostsShown = used
end

---------------------------------------------------------------------------
-- start
---------------------------------------------------------------------------

local function reset()
	waiting = nil
	hideBeacon()
end

function Rare.init()
	folder.Parent = workspace
	buildBeacon()
	Bus.on("Golden", function(data)
		if data.state == "spawn" and typeof(data.at) == "Vector3" then
			goldenAppears(data)
		elseif data.state == "dead" and typeof(data.at) == "Vector3" then
			goldenGone(data)
		end
	end)
	Bus.on("ChestJackpot", function(data) -- client/Game/BossChest
		jackpot(data.at, data.coins)
	end)
	Bus.on("Massacre", onMassacre)
	Bus.on("Legendary", function(data)
		waiting, waitedFrom = data, os.clock()
	end)
	Bus.on("Chain", onChain)
	for _, message in { "RunStart", "RunEnd", "RunClosed", "Flight" } do
		Bus.on(message, reset)
	end
	RunService.PreRender:Connect(function()
		stepBeacon()
		stepLegend()
		stepGhosts()
	end)
end

return Rare
