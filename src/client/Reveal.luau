--!strict
-- The one show for getting something: a hero, a gun, the starter pack, the daily reward, a gift.
-- A dark shape shakes, turns white, there it is, with its name on a ribbon. 1.7 to 2.4 s, the first tap jumps to the prize, the next one ends it.
-- Everything is already saved when it plays. One queue: big moments wait for each other, for the end of a run and hold back the toasts.
--
-- Reveal.init()             also watches the save: new heroes, guns and the starter pack show up by themselves, wherever they came from
-- Reveal.show(prize)        for rewards the save does not tell apart, like the daily reward
-- Reveal.busy() -> boolean
-- A prize with `pack` is a bought pack: it gets the big 3D show of client/PackShow. Another pack needs only its own packOf() call.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Bus = require(script.Parent.Bus)
local Cursor = require(script.Parent.Cursor)
local Input = require(script.Parent.Input)
local PackShow = require(script.Parent.PackShow)
local ScreenFx = require(script.Parent.ScreenFx)
local State = require(script.Parent.State)
local StylePicture = require(script.Parent.StylePicture)
local Timeline = require(script.Parent.Timeline)
local UI = require(script.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

export type Part = { icon: string?, model: string?, style: string?, text: string }
-- one part with a model is shown big. Several parts come out of a gift, side by side
export type Pack = { spec: PackShow.Spec, productId: number } -- productId 0 = no Roblox window to wait for
export type Prize = { title: string, line: string?, color: Color3, parts: { Part }, pack: Pack? }

local Reveal = {}

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local HIT = 0.1 + ScreenFx.UNVEIL_HIT
local LONG, SHORT = 2.4, 1.9 -- seconds until it closes by itself: something to own, or coins
local LEAVE = 0.16
local PICTURE = 300
local TILE = 168
local MOST_AT_ONCE = 3 -- more new things than this come from a test command
local PAUSE = 0.2

local player = Players.LocalPlayer
local gui: ScreenGui
local queue: { Prize } = {}
local working = false
local tap: (() -> ())? = nil -- while one is on screen
local stop: (() -> ())? = nil

-- THE STAGE ---------------------------------------------------------------------------------------------------------

local function buildParts(stage: Frame, prize: Prize): { Frame }
	local tiles = {}
	for i, part in prize.parts do
		local tile = UI.panel({
			AnchorPoint = CENTER,
			Position = UDim2.new(0.5, (i - (#prize.parts + 1) / 2) * (TILE + 22), 0.5, -50),
			Size = UDim2.fromOffset(TILE, TILE + 20),
			Color = UI.shade(prize.color, 0.5),
			Visible = false,
			ZIndex = 4,
			Parent = stage,
		})
		if part.model then
			UI.viewport({ Model = part.model, Position = UDim2.fromOffset(14, 6), Size = UDim2.fromOffset(TILE - 28, TILE - 34), Parent = tile })
		elseif part.style and State.profile then
			StylePicture.new(Extras.styleById[part.style], State.profile.hero, Vector2.new(TILE - 16, TILE - 40), {
				Position = UDim2.fromOffset(8, 8),
				ZIndex = 3,
				Parent = tile,
			})
		else
			UI.icon(part.icon or "star", 116, { AnchorPoint = CENTER, Position = UDim2.new(0.5, 0, 0.5, -20), Parent = tile })
		end
		UI.label({
			Text = part.text,
			TextSize = 38,
			Role = "title",
			AnchorPoint = Vector2.new(0.5, 1),
			Position = UDim2.new(0.5, 0, 1, -6),
			Size = UDim2.new(1, -12, 0, 46),
			Parent = tile,
		})
		table.insert(tiles, tile)
	end
	return tiles
end

local function play(prize: Prize, done: () -> ())
	local stage = UI.new("Frame", { Name = "Stage", Size = UDim2.fromScale(1, 1), BackgroundTransparency = 1, Parent = gui })
	local first = prize.parts[1]
	local single = #prize.parts == 1 and first.model ~= nil
	local open = true
	local show: Timeline.Handle

	local dim = UI.dim(stage, function()
		if tap then
			tap()
		end
	end, 0.35)
	local rays = UI.rays(stage, prize.color, 900, { Position = UDim2.new(0.5, 0, 0.5, -50), ImageTransparency = 0.75, ZIndex = 1 })
	local place = { AnchorPoint = CENTER, Position = UDim2.new(0.5, 0, 0.5, -50), Size = UDim2.fromOffset(PICTURE, PICTURE), ZIndex = 4, Parent = stage }
	local picture: GuiObject
	if single then
		local props = table.clone(place) :: any
		props.Model, props.Spin = first.model, false
		picture = UI.viewport(props)
	else
		picture = UI.icon("gift", PICTURE * 0.7, { AnchorPoint = CENTER, Position = place.Position, ZIndex = 4, Parent = stage })
	end
	ScreenFx.shadow(picture, true)
	local tiles = if single then {} else buildParts(stage, prize)
	local ribbon = UI.ribbon({
		Text = prize.title,
		Color = prize.color,
		TextSize = 56,
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 142),
		Size = UDim2.fromOffset(math.clamp(UI.textWidth(prize.title, 56, "title") + 110, 340, 760), 76),
		Visible = false,
		ZIndex = 6,
		Parent = stage,
	})
	local line = UI.label({
		Text = prize.line or "",
		TextSize = 26,
		Position = UDim2.new(0.5, -400, 0.5, 194),
		Size = UDim2.fromOffset(800, 36),
		Visible = false,
		ZIndex = 6,
		Parent = stage,
	})

	-- the box parts leave quickly, the words are gone at once
	local function leave()
		if not open then
			return
		end
		open, tap, stop = false, nil, nil
		show:cancel()
		line.Visible = false
		UI.rollUp(ribbon)
		rays.Visible = false
		for _, tile in tiles do
			tile.Visible = false
		end
		local fx = Timeline.play({}, { length = LEAVE })
		if single then
			UI.tween(picture, LEAVE, { Size = UDim2.new() }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
		else
			local layer = ScreenFx.layer(fx, stage, 8)
			for _, tile in tiles do
				ScreenFx.shell(fx, layer, ScreenFx.at(layer, tile), Vector2.new(TILE, TILE), tile.BackgroundColor3, ScreenFx.at(layer, tile), LEAVE)
			end
		end
		UI.tween(dim, LEAVE, { BackgroundTransparency = 1 })
		Input.setContext("Results", false)
		Cursor.hold("Reveal", false)
		task.delay(LEAVE, function()
			stage:Destroy()
			done()
		end)
	end

	Cursor.hold("Reveal", true)
	Input.setContext("Results", true) -- E, ENTER or A
	tap = function()
		if show.clock < HIT then
			show:skip()
		else
			leave()
		end
	end
	stop = leave

	local layer: Frame
	local beats: { Timeline.Beat } = {
		{
			at = 0,
			run = function(handle)
				layer = ScreenFx.layer(handle, stage, 5)
				UI.sound("Open")
			end,
		},
		{
			at = HIT + 0.12,
			run = function()
				UI.unroll(ribbon, 0.2)
				UI.sound("Card")
			end,
		},
		{
			at = HIT + 0.3,
			run = function()
				line.Visible = true
			end,
		},
		{
			at = if single then LONG else SHORT,
			run = function()
				task.defer(leave)
			end,
		},
	}
	local shape = ScreenFx.unveil(
		0.1,
		function()
			return layer
		end,
		picture,
		prize.color,
		PICTURE,
		function()
			ScreenFx.flash(C.White, 0.6)
			UI.sound("Reveal")
			rays.ImageTransparency = 0.25
			picture.Visible = single
			for i, tile in tiles do
				UI.rise(tile, 30 + i * 8, 0.2)
			end
			if not single then
				UI.sound("Coins")
			end
		end
	)
	show = Timeline.play(table.move(shape, 1, #shape, #beats + 1, beats), { length = LONG + 1, skipTo = HIT })
end

-- THE QUEUE ---------------------------------------------------------------------------------------------------------

local function inHub(): boolean
	return State.run == nil and player:GetAttribute("RunId") == nil
end

-- Plays the big show and returns when it is over. false = it could not, the small one takes over.
local function playPack(pack: Pack): boolean
	if not PackShow.ready() then
		return false
	end
	local over = false
	local fine, problem = pcall(PackShow.play, pack.spec, function()
		over = true
	end)
	if not fine then
		warn(`[Reveal] pack show: {problem}`)
		PackShow.stop()
		return false
	end
	while not over do
		task.wait()
	end
	return true
end

local function work()
	if working then
		return
	end
	working = true
	task.spawn(function()
		while #queue > 0 do
			if inHub() then
				local prize = table.remove(queue, 1) :: Prize
				local over = false
				UI.holdToasts("Reveal", true)
				local pack = prize.pack
				if pack then
					PackShow.await(pack.productId)
					if not inHub() then -- a trip began meanwhile: later
						table.insert(queue, 1, prize)
						continue
					elseif playPack(pack) then
						if #queue == 0 then
							UI.holdToasts("Reveal", false)
						end
						continue
					end
				end
				local fine, problem = pcall(play, prize, function()
					over = true
				end)
				if not fine then
					warn(`[Reveal] {problem}`)
					Input.setContext("Results", false)
					Cursor.hold("Reveal", false)
					tap, stop = nil, nil
					local stage = gui:FindFirstChild("Stage")
					if stage then
						stage:Destroy()
					end
				end
				while fine and not over do
					task.wait()
				end
				if #queue == 0 then
					UI.holdToasts("Reveal", false)
				end
			else
				UI.holdToasts("Reveal", false)
				task.wait(PAUSE)
			end
		end
		working = false
	end)
end

function Reveal.busy(): boolean
	return tap ~= nil or PackShow.busy()
end

function Reveal.show(prize: Prize)
	if #prize.parts > 0 then
		table.insert(queue, prize)
		work()
	end
end

-- WHAT IS NEW IN THE SAVE -------------------------------------------------------------------------------------------

type Known = { guns: { [string]: any }, heroes: { [string]: any }, starter: boolean }
local known: Known? = nil

-- the data for the big show. `had` = the guns owned before, so a second copy counts as coins
local function packOf(key: string, had: { [string]: any }, unlocked: number, short: boolean?): Pack
	local product = (Economy.PRODUCTS :: any)[key]
	local reward = Economy.scaled(product.reward :: Economy.Reward, unlocked)
	local gun = reward.gun
	local coins = reward.coins or 0
	if gun and had[gun] then
		gun = nil
		coins += Economy.duplicateCoins(unlocked)
	end
	return {
		productId = product.id,
		spec = {
			title = `{product.title}!`,
			model = gun or "LootCoinPile",
			name = if gun then Weapons.gunById[gun].title else `{UI.number(coins)} COINS`,
			gun = gun,
			coins = coins,
			short = short,
		},
	}
end

local function starterPack(profile: any, before: Known): Prize
	local product = Economy.PRODUCTS.STARTER_PACK
	local reward = Economy.scaled(product.reward :: Economy.Reward, profile.unlocked)
	local parts: { Part } = {}
	local coins = reward.coins or 0
	if reward.gun and not before.guns[reward.gun] then
		table.insert(parts, { model = reward.gun, text = Weapons.gunById[reward.gun].title })
	elseif reward.gun then
		coins += Economy.duplicateCoins(profile.unlocked)
	end
	table.insert(parts, { icon = "coin", text = UI.number(coins) })
	return { title = `{product.title}!`, color = C.Orange, parts = parts, pack = packOf("STARTER_PACK", before.guns, profile.unlocked) }
end

-- the admin button STARTER SHOW: only the picture, nothing is given. The counters end on what you have
local function replay()
	local profile = State.profile
	if profile and not PackShow.busy() then
		local prize = starterPack(profile, { guns = {}, heroes = {}, starter = false })
		local pack = prize.pack :: Pack
		pack.productId = 0
		pack.spec.coins = math.min(pack.spec.coins, profile.coins)
		Reveal.show(prize)
	end
end

local function onProfile(profile: any)
	local before = known
	known = { guns = table.clone(profile.guns), heroes = table.clone(profile.heroes), starter = profile.starterPack == true }
	if not before then
		return
	end
	if before.starter and not profile.starterPack then -- the save was reset
		PackShow.stop()
	end
	local found: { Prize } = {}
	local packed: string? = nil
	if profile.starterPack and not before.starter then
		table.insert(found, starterPack(profile, before))
		packed = (Economy.PRODUCTS.STARTER_PACK.reward :: Economy.Reward).gun
	end
	for id in profile.heroes do
		local hero = Weapons.heroById[id]
		if hero and not before.heroes[id] then
			table.insert(found, { title = hero.title, line = hero.bonus, color = hero.color, parts = { { model = id, text = hero.title } } })
		end
	end
	for id in profile.guns do
		local gun = Weapons.gunById[id]
		local top = profile.guns[id] >= Weapons.GUN_LEVELS
		if gun and top and (before.guns[id] or 0) < Weapons.GUN_LEVELS then
			table.insert(found, { title = "MAX LEVEL!", line = gun.blurb, color = gun.color, parts = { { model = id, text = gun.title } } })
		elseif gun and not before.guns[id] and id ~= packed then
			table.insert(found, { title = gun.title, line = gun.blurb, color = gun.color, parts = { { model = id, text = gun.title } } })
		end
	end
	if #found <= MOST_AT_ONCE then
		for _, prize in found do
			Reveal.show(prize)
		end
	end
end

function Reveal.init()
	gui = UI.root("Reveal", 60, Enum.ScreenInsets.DeviceSafeInsets)
	UI.atLeast(gui, 1000)
	UI.blurWhile("Reveal", function()
		return tap ~= nil and gui.Enabled
	end)
	PackShow.init()
	Remotes.event("HubEvent").OnClientEvent:Connect(function(name: string)
		if name == "PackShow" then
			replay()
		end
	end)
	if State.profile then
		onProfile(State.profile)
	end
	Bus.on("Profile", onProfile)
	Input.on("Continue", function()
		if tap then
			tap()
		end
	end)
	for _, message in { "Flight", "Loading", "RunStart" } do -- the game goes on, the prize is saved anyway
		Bus.on(message, function()
			PackShow.stop()
			if stop then
				stop()
			end
		end)
	end
end

return Reveal
