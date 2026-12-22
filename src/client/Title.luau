--!strict
-- The curtain. When you join: the loading picture of src/first gets its monsters, its progress bar and the way in. Between hub and
-- fights: the same picture with the planet's name and colour while an arena is being built. Beat sheet in VFX.md.
-- The hub's models load behind it (HUB_SETS). The bar counts what is really there and never goes back. After LONGEST_WAIT a slow
-- device gets in anyway and the rest follows. JUMP IN only shows when it works, and after AUTO_ENTER it goes by itself.

local ContentProvider = game:GetService("ContentProvider")
local GuiService = game:GetService("GuiService")
local ReplicatedFirst = game:GetService("ReplicatedFirst")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Models = require(ReplicatedStorage.Shared.Models)
local Rigs = require(ReplicatedStorage.Shared.Rigs)
local Sounds = require(ReplicatedStorage.Shared.Sounds)
local Worlds = require(ReplicatedStorage.Shared.Worlds)
local Bus = require(script.Parent.Bus)
local Input = require(script.Parent.Input)
local ScreenFx = require(script.Parent.ScreenFx)
local Sound = require(script.Parent.Sound)
local State = require(script.Parent.State)
local Timeline = require(script.Parent.Timeline)
local TitleCast = require(script.Parent.TitleCast)
local UI = require(script.Parent.UI)
local First: any = ReplicatedFirst:WaitForChild("First")
local Backdrop = require(First:WaitForChild("Backdrop")) :: any
local Sea = require(First:WaitForChild("Sea")) :: any

local Title = {}

local TIPS = {
	"PLATFORMS SINK. KEEP HOPPING!",
	"JUMP TWICE TO REACH THE TALL PILLARS",
	"SLAM FROM UP HIGH FOR A BIGGER BLAST",
	"YOU HIT HARDER FROM HIGH GROUND",
	"MAX AN ABILITY AND FIND ITS PARTNER TO EVOLVE IT",
	"CANNONS FLY YOU ACROSS THE ARENA",
	"STAND NEAR A FALLEN FRIEND TO HELP THEM UP",
	"JUMP OVER GROUND SLAMS",
	"BEAT A PLANET TO FLY TO THE NEXT ONE",
}
local DASH_TIPS = { Keyboard = "PRESS SHIFT TO DASH OUT OF TROUBLE", Gamepad = "DASH OUT OF TROUBLE", Touch = "TAP DASH TO GET OUT OF TROUBLE" }
local TIP_TIME = 3.6

-- what stands in the hub loads behind the curtain, so nothing pops in once it is gone
local HUB_SETS = { "hubbase", "hubshops", "npcs", "heroes", "loot", "arsenal" } -- the last two fill the menus
-- these show up without a warning in the middle of a fight: they load while the player walks around the hub
local FIGHT_SETS = { "gadgets", "parkour", "globes" }
local LONGEST_WAIT = 15 -- seconds; a slow phone gets in anyway, the rest follows
local HELPERS = 6 -- meshes loading at the same time
local AUTO_ENTER = 9 -- seconds after JUMP IN came up
local SOUND_WAIT = 1.2 -- the title lands without its sound rather than late
-- how much of the bar each step is worth
local WORTH = { profile = 0.08, packs = 0.14, meshes = 0.72, game = 0.06 }

-- one or two of every family, the most colourful ones, in the order they come up out of the goo
local CROWD = {
	"Gloopling",
	"Donutty",
	"Batbrat",
	"Sharkle",
	"Moonmunch",
	"Eyegor",
	"Shroomer",
	"Burgrrr",
	"Blorbit",
	"Cactoid",
	"Bombrat",
	"Lollipunk",
	"Glitchling",
	"Spookle",
	"Starstomp",
	"Meatballer",
	"Snowbrute",
}
local BOSSES = { "Chompzilla", "KingCavity" }
local FEW, MANY = 9, #CROWD -- on touch screens, on everything else

-- THE LANDING, in seconds. The picture has been up since the first moment of joining, that was the TELL
local GATHER, HOLD, HIT, ECHO, LANDED = 0, 0.65, 0.85, 0.93, 1.7
local LAND_SOUNDS = { "BossGather", "PackBurst", "GooBig" }

local tip: TextLabel
local bar: UI.Bar
local button: TextButton
local tapAll: TextButton
local building = false -- an arena is on its way
local joining = true -- the first time, with the bar
local waiting = false -- JUMP IN is on screen
local tipIndex = math.random(1, #TIPS)
local landing: Timeline.Handle? = nil
local visit = 0 -- counts every time the curtain closes

local function nextTip()
	tipIndex = tipIndex % (#TIPS + 1) + 1
	tip.Text = TIPS[tipIndex] or DASH_TIPS[Input.mode()]
end

local function turnTips(mine: number)
	while visit == mine do
		nextTip()
		task.wait(TIP_TIME)
	end
end

-- PRELOADING --------------------------------------------------------------------------------------------------------

-- one mesh after the other through a few helpers, so that `onEach` is an honest count
local function preload(sets: { string }, onEach: ((number, number) -> ())?)
	local folder = ReplicatedStorage:WaitForChild("Models")
	local queue: { Instance } = {}
	for _, set in sets do
		for name, rig in Rigs.models do
			if rig.set == set then
				for piece in rig.pieces do
					local mesh = folder:FindFirstChild(`{name}__{piece}`)
					if mesh then
						table.insert(queue, mesh)
					end
				end
			end
		end
	end
	local nextMesh, done = 1, 0
	local function help()
		while nextMesh <= #queue do
			local mesh = queue[nextMesh] :: MeshPart
			nextMesh += 1
			local list: { any } = { mesh }
			if mesh.TextureID ~= "" then
				table.insert(list, mesh.TextureID)
			end
			pcall(ContentProvider.PreloadAsync, ContentProvider, list)
			done += 1
			if onEach then
				onEach(done, #queue)
			end
		end
	end
	for _ = 1, HELPERS do
		task.spawn(help)
	end
	while done < #queue do
		task.wait(0.05)
	end
end

local function preloadSounds()
	local list: { Instance } = {}
	for _, name in LAND_SOUNDS do
		for _, clip in Sounds.slots[name].clips do
			table.insert(list, UI.new("Sound", { SoundId = Sounds.clips[clip].id }))
		end
	end
	local done = false
	task.spawn(function()
		pcall(ContentProvider.PreloadAsync, ContentProvider, list)
		done = true
	end)
	local from = os.clock()
	while not done and os.clock() - from < SOUND_WAIT do
		task.wait()
	end
end

-- THE LANDING -------------------------------------------------------------------------------------------------------

local function shakes(): number
	local settings = State.profile and State.profile.settings
	return if settings and settings.shake == false then 0 else 1
end

local function land()
	if Backdrop.landed() or building then
		return
	end
	local gold, goo = UI.Colors.Yellow, Backdrop.goo
	local layer: Frame, at: UDim2
	landing = Timeline.play({
		{
			at = GATHER,
			run = function(handle)
				layer = ScreenFx.layer(handle, Backdrop.fx, 1)
				local spot: Frame = Backdrop.splat
				local middle = layer.AbsoluteSize / UI.scaleOf(layer) / 2
				at = UDim2.fromOffset(middle.X, spot.Position.Y.Offset)
				ScreenFx.gather(handle, layer, at, goo, 560, 26, HOLD)
				Sound.play("BossGather", nil, 1.4) -- over when the hold begins
			end,
		},
		{
			at = HOLD,
			run = function()
				Sea.rate = 0.04
			end,
		},
		{
			at = HIT,
			keep = true,
			run = function(handle)
				Backdrop.land(shakes())
				Sound.play("PackBurst")
				ScreenFx.ring(handle, layer, at, UI.Colors.White, 1500, 0.55, 26)
				ScreenFx.burst(handle, layer, at, { count = 36, color = UI.Colors.Orange, speed = 1700, size = 52, life = 1.1, gravity = 1100 })
			end,
		},
		{
			at = ECHO,
			run = function(handle)
				ScreenFx.ring(handle, layer, at, gold, 1050, 0.6, 14)
				ScreenFx.burst(handle, layer, at, { count = 18, color = goo, speed = 1100, size = 34, life = 0.9, stars = true })
				Sound.play("GooBig")
			end,
		},
	}, {
		length = LANDED + 0.6,
		onDone = function()
			Sea.rate = 1
			Backdrop.land(0) -- if a beat went wrong
		end,
	})
end

local function stopLanding()
	if landing then
		landing:cancel()
		landing = nil
	end
	Sea.rate = 1
end

-- IN AND OUT --------------------------------------------------------------------------------------------------------

local function hideControls()
	bar.frame.Visible = false
	button.Visible, tapAll.Visible = false, false
	waiting = false
end

local function show(small: string, big: string, color: Color3?, line: string?)
	visit += 1
	stopLanding()
	TitleCast.clear()
	hideControls()
	Input.setContext("Title", true)
	Sea.tide = 1
	Backdrop.show(small, big, color)
	if line then
		tip.Text = line
	else
		task.spawn(turnTips, visit)
	end
end

local WAY_SOUNDS = { cover = "Slam", drain = "PlatformSink" }

local function leave(quick: boolean)
	if not Backdrop.isOpen() then
		return
	end
	visit += 1
	local mine = visit
	stopLanding()
	TitleCast.close()
	hideControls()
	Input.setContext("Title", false)
	Backdrop.leave(if quick then Backdrop.WAYS.quick else Backdrop.WAYS.enter, function(beat: string)
		if beat == "gone" then
			if visit == mine then
				TitleCast.clear()
			end
		elseif not quick then
			Sound.play(WAY_SOUNDS[beat])
		end
	end)
end

local function enter()
	if not waiting or building then
		return
	end
	joining = false
	UI.sound("Click")
	Sound.play("Bounce")
	leave(false)
end

local function offerEntry()
	local mine = visit
	bar.frame.Visible = false
	button.Visible, tapAll.Visible = true, true
	UI.rise(button, 30, 0.22)
	waiting = true
	Sound.play("Reveal")
	task.delay(AUTO_ENTER, function()
		if visit == mine then
			enter()
		end
	end)
end

-- JOINING -----------------------------------------------------------------------------------------------------------

local function heroName(): string
	local profile = State.profile
	local name = profile and profile.hero
	return if type(name) == "string" and Rigs.models[name] then name else "HeroRookie"
end

local function join()
	local got = { profile = 0, packs = 0, meshes = 0, game = 0 }
	local shown = 0
	local function count()
		local sum = 0
		for step, part in got do
			sum += (WORTH :: any)[step] * part
		end
		if sum > shown then -- never back
			shown = sum
			bar.set(sum, 0.2)
			bar.label.Text = `LOADING {math.floor(sum * 100 + 0.001)}%`
			Sea.tide = sum
		end
	end
	local mine = visit
	Input.setContext("Title", true)
	task.spawn(turnTips, mine)
	task.spawn(function()
		preloadSounds()
		if visit == mine then
			land()
		end
	end)
	local crowd = table.move(CROWD, 1, if UserInputService.PreferredInput == Enum.PreferredInput.Touch then FEW else MANY, 1, {})
	TitleCast.call(crowd, BOSSES, "GardensTower")

	task.spawn(function()
		State.waitForProfile()
		got.profile = 1
		count()
		if not building then
			TitleCast.hero(heroName())
		end
	end)
	task.spawn(function()
		if not game:IsLoaded() then
			game.Loaded:Wait()
		end
		got.game = 1
		count()
	end)
	task.spawn(function()
		State.waitForProfile()
		Models.waitReady()
		got.packs = 1
		count()
		local loaded = false
		task.spawn(function()
			preload(HUB_SETS, function(done, all)
				got.meshes = done / all
				count()
			end)
			loaded = true
			if visit == mine then
				TitleCast.planets()
			end
			preload(FIGHT_SETS)
		end)
		if not game:IsLoaded() then
			game.Loaded:Wait()
		end
		local from = os.clock()
		while not loaded and not building and os.clock() - from < LONGEST_WAIT do
			task.wait(0.1)
		end
		local handle = landing -- the title has landed before anybody goes in
		while not building and not Backdrop.landed() or handle and not handle.finished and handle.clock < LANDED do
			task.wait()
			handle = landing
		end
		if not building and joining and visit == mine then
			task.wait(0.25) -- the full bar is seen
		end
		if not building and joining and visit == mine then
			offerEntry()
		end
	end)
end

local function buildControls()
	local layer: Frame = Backdrop.controls
	tapAll = UI.new("TextButton", {
		Name = "Anywhere",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		Text = "",
		AutoButtonColor = false,
		Selectable = false,
		Visible = false,
		ZIndex = 1,
		Parent = layer,
	})
	tapAll.Activated:Connect(enter)
	tip = UI.label({
		TextSize = 30,
		Stroke = 3.5,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 1, -118),
		Size = UDim2.fromOffset(960, 40),
		Parent = layer,
	})
	bar = UI.bar({
		Size = UDim2.fromOffset(560, 40),
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 1, -54),
		Color = UI.Colors.Yellow,
		Value = 0,
		Text = "LOADING 0%",
		TextSize = 26,
		ZIndex = 3,
		Parent = layer,
	})
	button = UI.button({
		Text = "JUMP IN!",
		Variant = "yellow",
		Size = UDim2.fromOffset(320, 68),
		TextSize = 44,
		Sound = false,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 1, -52),
		Visible = false,
		ZIndex = 4,
		OnClick = enter,
		Parent = layer,
	})
	Input.chip(button, "Enter", { Position = UDim2.new(1, -4, 0, 10) })
	Input.on("Enter", enter)
end

function Title.init()
	Backdrop.start() -- is up already, unless src/first could not run
	ReplicatedFirst:RemoveDefaultLoadingScreen()
	GuiService.TouchControlsEnabled = true
	buildControls()

	Bus.on("Loading", function(level)
		building, joining = true, false
		show(if level.finalIsBoss then `PLANET {level.id}: BIG BOSS` else `PLANET {level.id}`, level.title, level.color)
		-- the monsters that wait there. Their colours are needed in a moment anyway
		TitleCast.call(level.regulars, { level.final }, `{Worlds.list[level.world].kit}Tower`)
		TitleCast.hero(heroName())
	end)
	-- RunClosed: called off while it was still building. Flight: the trip shows itself
	for _, message in { "RunStart", "RunClosed", "Flight" } do
		Bus.on(message, function()
			building = false
			if State.run or not joining or message == "Flight" then
				joining = false
				leave(true)
			end
		end)
	end
	Bus.on("ResultsClosed", function()
		show("THE FLOOR IS", "MONSTERS!", nil, "BACK TO THE ROOF")
		local mine = visit
		task.delay(1.1, function()
			if visit == mine then
				leave(true)
			end
		end)
	end)
	join()
end

return Title
