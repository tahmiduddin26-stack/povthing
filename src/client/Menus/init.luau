--!strict
-- The menu window of the hub: opens and closes it, the wallet in its corner, controller focus, and everything the pages share.
-- Every menu stands alone: its own colour is on the band, the window behind the cards has another one (UI.Themes), and there is no way over to another menu. Tabs only lead to parts of the same menu.
-- One page is alive at a time, it is built when it opens and destroyed when it closes.
--
-- FOR EVERYONE   Menus.init()
--                Menus.open(name, section?)       Play Weapons Heroes Perks Store Rewards Tomorrow Quests Pass Index Settings
--                                                 Store sections: deals passes coins boost
--                Menus.close()   Menus.isOpen() -> boolean
--                Menus.ready(name) -> number      how many things wait to be claimed on Rewards, Quests, Pass or Index
--                Menus.now() -> server time       Menus.played() -> seconds played today, Menus.today() -> day number
-- A PAGE         { title, parts: { { section, text } }?, build(menu, area, section?) -> { refresh(profile), first: GuiButton?, shoulder(direction)? }, ready?(menu, profile) -> number }
--                `menu` is this module, `area` a frame of 1060 x 418. refresh runs after the build and after every change of the save.
--                On a phone held upright (menu.upright()) the menu fills the screen: `area` is 660 wide and 950 to 1300 high, read area.Size.
--                Turning the phone builds the window and the page anew.
-- FOR PAGES      act{ button, label, name, data, sound, quiet, done(message, reward) }   asks the server once, answers with sound and toast
--                run(button, label, work)         the same guard for longer work    invoke(name, data) -> (ok, message, reward)
--                buy(button, label, key)          Robux    price(key, fn(text))    onSale(key) -> boolean
--                act{ pay = gui } instead of a reveal: coins fly from there into the wallet (payout)
--                model(props) -> (view, set(name?, dark?))    a 3D picture, meshes arrive one per frame, dark = silhouette
--                priceButton(props) -> { button, label, set(words, icon?, on, variant?) }
--                pips(parent, count, props) -> set(n)         rewardRow(parent, reward, size, props) -> Frame
--                showcase(area, items, onPick, options?)    a list, a big stage and the page's own side, for Weapons and Heroes.
--                                                 Upright it is Menus/Stand: stage, facts, cards, and a bar for the buttons
--                later(fn)  every(seconds, fn)    both stop when the page closes

local GuiService = game:GetService("GuiService")
local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Client = script.Parent
local Bus = require(Client.Bus)
local Icons = require(Client.Icons)
local Cursor = require(Client.Cursor)
local Input = require(Client.Input)
local Reveal = require(Client.Reveal)
local ScreenFx = require(Client.ScreenFx)
local State = require(Client.State)
local Timeline = require(Client.Timeline)
local UI = require(Client.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Extras = require(ReplicatedStorage.Shared.Extras)
local Remotes = require(ReplicatedStorage.Shared.Remotes)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

export type Handle = { refresh: (any) -> (), first: GuiButton?, shoulder: ((number) -> ())? }
type Part = { section: string, text: string }
type PageModule = { title: string, parts: { Part }?, build: (any, Frame, string?) -> Handle, ready: ((any, any) -> number)? }
type Page = { name: string, section: string?, frame: Frame, handle: Handle? }

local PAGES: { [string]: PageModule } = {
	Play = require(script.Play) :: any,
	Weapons = require(script.Weapons) :: any,
	Heroes = require(script.Heroes) :: any,
	Perks = require(script.Perks) :: any,
	Store = require(script.Store) :: any,
	Index = require(script.Index) :: any,
	Rewards = require(script.Rewards) :: any,
	Tomorrow = require(script.Tomorrow) :: any,
	Quests = require(script.Quests) :: any,
	Pass = require(script.Pass) :: any,
	Settings = require(script.Settings) :: any,
}

-- the shape of the window: lying, and on a phone held upright, where it fills the screen (tallShape)
type Shape = {
	tall: boolean,
	size: Vector2,
	room: Vector2,
	home: UDim2,
	band: number, -- height of the coloured header
	beside: number?, -- upright, when the header shares the row of Roblox's own buttons: where the free part of it begins
	tabs: Rect,
	area: number,
}
local LYING: Shape = {
	tall = false,
	size = Vector2.new(1100, 500),
	room = Vector2.new(1150, 546),
	home = UDim2.new(0.5, 0, 0.5, 8),
	band = 60,
	tabs = Rect.new(294, 10, 792, 52),
	area = 68,
}
local TALL_WIDE, TALL_LEAST = 700, 1100 -- upright: design pixels, the height follows the screen
local WALLET_BESIDE = 222 -- its left edge from the right one, there
local BESIDE = 365 -- the title, the wallet and the cross need this much beside the buttons of Roblox, or they go below
local TABS_ROW = 50 -- upright the tabs get a row of their own, the page starts this much lower
local WALK_IN = 0.5 -- seconds without an answer after a menu came up by walking to its stand
local MOTIFS = 7 -- pictures in it
local AWAY = UDim2.fromOffset(0, 4000) -- hidden things wait down there: unlike Visible this keeps their sizes right
local FIRST_OPEN = { grow = 0.1, window = 0.12, split = 0.16, cards = 0.08 } -- once per session
local OPEN = { grow = 0.05, window = 0.06, split = 0.13, cards = 0.08 }
local CARD_GAP = 0.04 -- between two pieces of a page, less when there are many
local CLOSE = 0.17
local LATEST = 0.25 -- by then the page is there, whatever the frames did
local LONGEST_ANSWER = 8 -- seconds without an answer before the buttons work again
local PAY_TIME = 0.5 -- coins on their way to the wallet
local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local BLACK = Color3.new(0.03, 0.03, 0.06)
local player = Players.LocalPlayer

local ChatTag = require(script.ChatTag)
local Stand = require(script.Stand)

local Menus = {}

local dress: (string) -> ()
local showWallet: (any) -> ()

local gui: ScreenGui
local window: Frame
local shape = LYING -- of the window that stands now
local dressed = "" -- the menu whose colours the window wears
local shoulderKeys: { Frame } = {}
local shoulders: InputContext
local tabButtons: { [string]: TextButton } = {}
local walletLabel: TextLabel
local walletShown = -1

local page: Page? = nil
local openedByWalking = false
local motion: Timeline.Handle? = nil -- the window coming, going, or a new page filling up
local gooSeen = false
local source: GuiButton? = nil -- the button that opened the window
local request = 0 -- the one that is on its way, 0 = none
local requests = 0
local quietUntil = 0 -- no meshes are built while the goo moves
local paying: Timeline.Handle? = nil
local walletHeld = false -- the number waits for the coins that fly to it
local profilesSeen = 0
local profileAt = 0

-- TIME --------------------------------------------------------------------------------------------------------------

function Menus.now(): number
	return workspace:GetServerTimeNow()
end

function Menus.today(): number
	return Economy.day(math.floor(Menus.now()))
end

function Menus.played(): number
	local profile = State.profile
	return if profile then profile.gifts.played + os.clock() - profileAt else 0
end

function Menus.upright(): boolean
	return shape.tall
end

function Menus.ready(name: string): number
	local ready, profile = PAGES[name].ready, State.profile
	return if ready and profile then ready(Menus, profile) else 0
end

-- PAGE LIFE ---------------------------------------------------------------------------------------------------------

local queue: { { page: Page?, fn: () -> () } } = {}
local pumping = false

-- one job per frame, so a page full of meshes does not freeze a phone
function Menus.later(fn: () -> ())
	table.insert(queue, { page = page, fn = fn })
	if pumping then
		return
	end
	pumping = true
	task.spawn(function()
		while #queue > 0 do
			while os.clock() < quietUntil do
				RunService.Heartbeat:Wait()
			end
			local job = table.remove(queue, 1) :: any
			if job.page == page and page then
				task.spawn(job.fn)
				RunService.Heartbeat:Wait()
			end
		end
		pumping = false
	end)
end

function Menus.every(seconds: number, fn: () -> ())
	local mine = page
	task.spawn(function()
		while page == mine do
			task.wait(seconds)
			if page == mine then
				fn()
			end
		end
	end)
end

function Menus.refresh()
	local current, profile = page, State.profile
	if current and current.handle and profile then
		current.handle.refresh(profile)
	end
end

-- SERVER ------------------------------------------------------------------------------------------------------------

function Menus.invoke(name: string, data: any?): (boolean, any, any?)
	local remote = Remotes.func("HubAction") :: any
	local called, ok, message, reward = pcall(function(): (any, any, any)
		return remote:InvokeServer(name, data)
	end)
	if not called then
		return false, "NO CONNECTION. TRY AGAIN!"
	end
	return ok == true, message, reward
end

-- only one request at a time: a second press while the first is on its way does nothing.
-- An answer that never comes must not lock every button of the hub
function Menus.run(button: GuiButton, label: TextLabel, work: () -> ())
	if request ~= 0 then
		return
	end
	requests += 1
	local mine = requests
	request = mine
	local before = label.Text
	label.Text = "..."
	local function release()
		if request ~= mine then
			return
		end
		request = 0
		if button.Parent and label.Text == "..." then
			label.Text = before
		end
		Menus.refresh()
	end
	task.spawn(function()
		local fine, problem = pcall(work :: () -> ...any)
		if not fine then
			warn(`[Menus] {problem}`)
		end
		release()
	end)
	task.delay(LONGEST_ANSWER, release)
end

-- the save arrives a moment after the answer. Without it the button would offer the same thing again
local function waitForProfile(seen: number)
	local started = os.clock()
	while profilesSeen == seen and os.clock() - started < 0.6 do
		task.wait()
	end
end

export type Act = {
	button: GuiButton,
	label: TextLabel,
	name: string,
	data: any?,
	sound: string?,
	quiet: boolean?,
	quick: boolean?, -- nothing in the save changes, so there is no need to wait for it
	done: ((any, any?) -> ())?,
	pay: GuiObject?, -- coins of the answer fly from here into the wallet
}

local function releaseWallet()
	walletHeld = false
	if State.profile then
		showWallet(State.profile)
	end
end

-- a small burst, then coins fly into the wallet of the window
function Menus.payout(from: GuiObject, reward: any)
	if paying then
		paying:cancel()
	end
	walletHeld = true
	paying = Timeline.play({
		{
			at = 0,
			run = function(handle)
				handle:add(releaseWallet)
				if (reward.coins or 0) <= 0 then
					return
				end
				local layer = ScreenFx.layer(handle, gui, 30)
				local at = ScreenFx.at(layer, from)
				local label = walletLabel
				ScreenFx.burst(handle, layer, at, { count = 14, color = C.Yellow, speed = 900, size = 22, life = 0.5, stars = true })
				ScreenFx.fly(handle, layer, at, ScreenFx.at(layer, label), "coin", 8, PAY_TIME, function(i)
					if i == 1 then
						releaseWallet()
					end
					if i % 2 == 1 then
						UI.sound("Tick")
					end
					if label.Parent then
						UI.pop(label.Parent :: GuiObject, 1.15)
					end
				end)
				ScreenFx.ring(handle, layer, at, C.White, 260, 0.3, 12)
			end,
		},
	}, { length = PAY_TIME + 0.6 })
end

function Menus.act(spec: Act)
	Menus.run(spec.button, spec.label, function()
		local seen = profilesSeen
		walletHeld = spec.pay ~= nil
		local ok, message, reward = Menus.invoke(spec.name, spec.data)
		local words = if typeof(message) == "string" then message else ""
		if spec.pay then
			if ok and reward and page and spec.pay:IsDescendantOf(gui) then
				Menus.payout(spec.pay, reward)
			else
				releaseWallet()
			end
		end
		if not ok then
			UI.toast(if words ~= "" then words else "NOT POSSIBLE", "bad")
			UI.shake(spec.button)
			return
		end
		if spec.sound then
			UI.sound(spec.sound)
		end
		if words ~= "" and not spec.quiet then
			UI.toast(words, "good")
		end
		UI.pop(spec.button, 1.15)
		if not spec.quick and words ~= "" then
			waitForProfile(seen)
		end
		if spec.done then
			spec.done(message, reward)
		end
	end)
end

-- ROBUX -------------------------------------------------------------------------------------------------------------

local prices: { [string]: number } = {}

local function item(key: string): any
	return Economy.PASSES[key] or Economy.PRODUCTS[key]
end

-- things without an id are free in Studio and not for sale yet anywhere else
function Menus.onSale(key: string): boolean
	return item(key).id ~= 0 or RunService:IsStudio()
end

-- calls fn with the price we know, and again when Roblox tells the real one
function Menus.price(key: string, fn: (string) -> ())
	local entry = item(key)
	fn(`R$ {prices[key] or entry.price}`)
	if prices[key] or entry.id == 0 then
		return
	end
	task.spawn(function()
		local kind = if Economy.PASSES[key] then Enum.InfoType.GamePass else Enum.InfoType.Product
		local ok, info = pcall(function()
			return (MarketplaceService :: any):GetProductInfoAsync(entry.id, kind)
		end)
		if ok and info and info.PriceInRobux then
			prices[key] = info.PriceInRobux
			fn(`R$ {info.PriceInRobux}`)
		end
	end)
end

function Menus.buy(button: GuiButton, label: TextLabel, key: string)
	Menus.act({
		button = button,
		label = label,
		name = "BuyWithRobux",
		data = { key = key },
		done = function(message)
			if message ~= "" then -- free in Studio. A real purchase sounds when the prompt is done
				UI.sound("Purchase")
			end
		end,
	})
end

-- SHARED PARTS ------------------------------------------------------------------------------------------------------

function Menus.model(props: { [string]: any }): (ViewportFrame, (string?, boolean?) -> ())
	local view, setModel = UI.viewport(props)
	local shown: string? = nil
	local function set(name: string?, dark: boolean?)
		view.ImageColor3 = if dark then BLACK else C.White
		if name == shown then
			return
		end
		shown = name
		setModel(nil)
		if name then
			Menus.later(function()
				if shown == name then
					setModel(name)
				end
			end)
		end
	end
	return view, set
end

export type PriceButton = { button: TextButton, label: TextLabel, set: (string, string?, boolean, string?) -> () }

local PRICE_GAP = 6

function Menus.priceButton(props: { [string]: any }): PriceButton
	local button, label = UI.button(props)
	local size = math.round(button.Size.Y.Offset * 0.84)
	local icon = UI.icon("coin", size, {
		AnchorPoint = Vector2.new(0, 0.5),
		Visible = false,
		Parent = button:FindFirstChild("Box"),
	})
	local function set(words: string, picture: string?, on: boolean, variant: string?)
		local left = if picture then size + 10 else 12
		icon.Visible = picture ~= nil
		if picture then -- right in front of the words, both together in the middle
			icon.Image = Icons.id(picture)
			local together = size + PRICE_GAP + UI.textWidth(words, props.TextSize, "title")
			icon.Position = UDim2.new(0.5, -math.min(together, button.Size.X.Offset - 16) / 2, 0.5, 0)
			left = size + PRICE_GAP + 8
		end
		label.Position = UDim2.fromOffset(left, 0)
		label.Size = UDim2.new(1, -left - 8, 1, 0)
		label.Text = words
		if variant then
			UI.setVariant(button, variant)
		end
		UI.setEnabled(button, on)
	end
	return { button = button, label = label, set = set }
end

function Menus.pips(parent: Instance, count: number, props: { [string]: any }): (number) -> ()
	local gap = 4
	local holder = UI.new("Frame", { Name = "Pips", BackgroundTransparency = 1, Parent = parent })
	for key, value in props do
		if key ~= "Color" then
			holder[key] = value
		end
	end
	UI.new(
		"UIListLayout",
		{ FillDirection = Enum.FillDirection.Horizontal, Padding = UDim.new(0, gap), SortOrder = Enum.SortOrder.LayoutOrder, Parent = holder }
	)
	local width = (holder.Size.X.Offset - gap * (count - 1)) / count
	local theme = UI.themeOf(parent)
	local full, empty = if theme then theme.accent else C.Yellow, if theme then theme.plain else C.Body
	local list: { Frame } = {}
	for i = 1, count do
		list[i] = UI.new("Frame", {
			Size = UDim2.new(0, width, 1, 0),
			BorderSizePixel = 0,
			LayoutOrder = i,
			Parent = holder,
		}, { UI.stroke(2, UI.edge(parent)), UI.new("UICorner", { CornerRadius = UDim.new(0, 4) }) } :: { Instance })
	end
	return function(n: number)
		for i, pip in list do
			pip.BackgroundColor3 = if i <= n then props.Color or full else empty
		end
	end
end

-- icon and words of everything inside a reward
function Menus.rewardParts(reward: any): { { icon: string, text: string, style: string? } }
	local parts: { { icon: string, text: string, style: string? } } = {}
	if reward.style then
		local style = Extras.styleById[reward.style]
		table.insert(parts, { icon = style.icon, text = style.title, style = style.id })
	end
	if reward.hero then
		table.insert(parts, { icon = "person", text = Weapons.heroById[reward.hero].title })
	end
	if reward.gun then
		table.insert(parts, { icon = "star", text = Weapons.gunById[reward.gun].title })
	end
	if reward.coins then
		table.insert(parts, { icon = "coin", text = UI.number(reward.coins) })
	end
	return parts
end

local REWARD = { icon = 1.45, gap = 2, edge = 8, between = 10, least = 16 } -- icon: times the text size, edge: room for the outline of the words

-- the biggest text size up to `most` at which everything fits into the box
local function rewardSize(parts: { { icon: string, text: string } }, most: number, box: UDim2, vertical: boolean?): number
	local wide = if box.X.Offset > 0 then box.X.Offset else math.huge
	local high = if box.Y.Offset > 0 then box.Y.Offset else math.huge
	local size = most
	while size > REWARD.least do
		local width, height = 0, if vertical then 0 else size * REWARD.icon
		for _, part in parts do
			local cell = size * REWARD.icon + REWARD.gap + UI.textWidth(part.text, size, "title") + REWARD.edge
			if vertical then
				width, height = math.max(width, cell), height + size * REWARD.icon
			else
				width += cell + (if width > 0 then REWARD.between else 0)
			end
		end
		if width <= wide and height <= high then
			break
		end
		size -= 1
	end
	return size
end

-- size = the biggest text size, it shrinks until everything fits into props.Size
function Menus.rewardRow(parent: Instance, reward: any, most: number, props: { [string]: any }): Frame
	local row = UI.new("Frame", { Name = "Reward", BackgroundTransparency = 1, ZIndex = 4, Parent = parent })
	for key, value in props do
		if key ~= "Vertical" then
			row[key] = value
		end
	end
	UI.new("UIListLayout", {
		FillDirection = if props.Vertical then Enum.FillDirection.Vertical else Enum.FillDirection.Horizontal,
		HorizontalAlignment = Enum.HorizontalAlignment.Center,
		VerticalAlignment = Enum.VerticalAlignment.Center,
		SortOrder = Enum.SortOrder.LayoutOrder,
		Padding = UDim.new(0, if props.Vertical then 0 else REWARD.between),
		Parent = row,
	})
	local parts = Menus.rewardParts(reward)
	local size = rewardSize(parts, most, row.Size, props.Vertical)
	local iconSize = math.floor(size * REWARD.icon)
	for i, part in parts do
		local words = UI.textWidth(part.text, size, "title") + REWARD.edge
		local cell = UI.new("Frame", {
			Size = UDim2.fromOffset(iconSize + REWARD.gap + words, iconSize),
			BackgroundTransparency = 1,
			LayoutOrder = i,
			Parent = row,
		})
		UI.icon(part.icon, iconSize, { Parent = cell })
		UI.label({
			Text = part.text,
			TextSize = size,
			Role = "title",
			Position = UDim2.fromOffset(iconSize + REWARD.gap, 0),
			Size = UDim2.fromOffset(words, iconSize),
			Parent = cell,
		})
	end
	return row
end

Menus.STAGE_AT, Menus.STAGE_SIZE = Vector2.new(10, 84), Vector2.new(364, 270)

local LIST_FULL = 4 -- more than this do not fit: then MORE BELOW gets a place of its own under the list
local STAGE_WIDE = 384

-- the list of things to choose from and the chosen one turning on a stage. Lying: stage 384 x 418, side 382 x 418
function Menus.showcase(area: Frame, items: { Stand.Item }, onPick: (string) -> (), options: Stand.Options?): Stand.Showcase
	if Menus.upright() then
		return Stand.build(Menus, area, items, onPick, options)
	end
	local wide, high = STAGE_WIDE, Menus.STAGE_SIZE.Y
	local list = UI.scroller({
		Position = UDim2.fromOffset(-6, -6),
		Size = UDim2.fromOffset(276, if #items > LIST_FULL then 384 else 430),
		Padding = 12,
		Parent = area,
	})
	local stage = UI.panel({
		Name = "Stage",
		Position = UDim2.fromOffset(282, 0),
		Size = UDim2.fromOffset(wide, 418),
		Parent = area,
	})
	local setLight = Stand.light(stage, { cut = 22, podium = Vector2.new(376, 120), up = 104 })
	Stand.footPlate(stage, 6)
	local title =
		UI.label({ TextSize = 46, Role = "title", Color = C.White, Position = UDim2.fromOffset(12, 8), Size = UDim2.fromOffset(wide - 24, 48), Parent = stage })
	local blurb = UI.label({ TextSize = 18, Color = C.White, Position = UDim2.fromOffset(12, 56), Size = UDim2.fromOffset(wide - 24, 24), Parent = stage })
	local _, setBig = Menus.model({
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.new(0.5, 0, 0, 82),
		Size = UDim2.fromOffset(280, high + 4),
		Parent = stage,
	})
	local cells: { [string]: { button: TextButton, words: TextLabel } } = {}
	local first: GuiButton? = nil

	local function pick(id: string)
		for _, entry in items do
			local on = entry.id == id
			UI.setVariant(cells[entry.id].button, if on then "yellow" else "card")
			if on then
				title.Text = entry.title
				blurb.Text = entry.blurb
				setLight(entry.color)
				setBig(if entry.icon then nil else id)
			end
		end
		onPick(id)
	end

	-- the chosen one is on screen when the page comes up
	local shown = false
	local wanted: string? = nil
	local function reveal()
		if shown or not wanted then
			return
		end
		local button = cells[wanted].button
		local at = button.AbsolutePosition - list.AbsolutePosition + list.CanvasPosition
		-- not before the canvas reaches that far, or the scroll is thrown away
		if button.AbsoluteSize.Y > 0 and list.AbsoluteCanvasSize.Y >= at.Y + button.AbsoluteSize.Y then
			shown = true
			local middle = at + button.AbsoluteSize / 2 - list.AbsoluteWindowSize / 2
			list.CanvasPosition = Vector2.new(0, math.max(0, middle.Y))
		end
	end

	for i, entry in items do
		local button = UI.button({
			Name = entry.id,
			Variant = "card",
			Size = UDim2.fromOffset(240, 74),
			LayoutOrder = i,
			OnClick = function()
				pick(entry.id)
			end,
			Parent = list,
		})
		Stand.namePlate(button, 76, 8, 156, 58)
		Stand.art({
			Color = entry.color,
			Position = UDim2.fromOffset(9, 8),
			Size = UDim2.fromOffset(60, 58),
			Parent = button,
		})
		if entry.icon then
			UI.icon(entry.icon, 50, { Position = UDim2.fromOffset(14, 12), Parent = button })
		else
			local _, set = Menus.model({ Position = UDim2.fromOffset(4, 4), Size = UDim2.fromOffset(70, 66), Spin = false, Parent = button })
			Menus.later(function()
				set(entry.id)
			end)
		end
		UI.label({
			Text = entry.title,
			TextSize = 26,
			Role = "title",
			Color = C.White,
			Align = "Left",
			Position = UDim2.fromOffset(82, 8),
			Size = UDim2.fromOffset(146, 30),
			Parent = button,
		})
		local words = UI.label({
			TextSize = 18,
			Color = C.Yellow,
			Align = "Left",
			Position = UDim2.fromOffset(82, 38),
			Size = UDim2.fromOffset(146, 26),
			Parent = button,
		})
		cells[entry.id] = { button = button, words = words }
		first = first or button
	end

	list.ScrollBarThickness = 12
	-- there is more below: say so. A fat scroll bar, and a button that pages down and goes once you are at the end
	local more = UI.button({
		Name = "More",
		Text = "MORE BELOW",
		TextSize = 24,
		Variant = "teal",
		Position = UDim2.fromOffset(12, 382),
		Size = UDim2.fromOffset(240, 38),
		ZIndex = 10,
		Selectable = false,
		OnClick = function()
			local most = math.max(0, list.AbsoluteCanvasSize.Y - list.AbsoluteWindowSize.Y)
			local step = list.AbsoluteWindowSize.Y * 0.7
			list.CanvasPosition = Vector2.new(0, math.min(most, list.CanvasPosition.Y + step))
		end,
		Parent = area,
	})
	local function hint()
		more.Visible = list.AbsoluteCanvasSize.Y - list.AbsoluteWindowSize.Y - list.CanvasPosition.Y > 24
	end
	list:GetPropertyChangedSignal("AbsoluteCanvasSize"):Connect(reveal)
	for _, property in { "CanvasPosition", "AbsoluteCanvasSize", "AbsoluteWindowSize" } do
		list:GetPropertyChangedSignal(property):Connect(hint)
	end
	hint()

	local side = UI.new("Frame", {
		Name = "Side",
		Position = UDim2.fromOffset(678, 0),
		Size = UDim2.fromOffset(382, 418),
		BackgroundTransparency = 1,
		Parent = area,
	})

	return {
		first = first :: GuiButton,
		stage = stage,
		foot = UI.new("Frame", {
			Name = "Foot",
			Position = UDim2.fromOffset(6, 366),
			Size = UDim2.fromOffset(372, 44),
			BackgroundTransparency = 1,
			ZIndex = 4,
			Parent = stage,
		}),
		side = side,
		deal = side,
		pick = function(id: string)
			pick(id)
			wanted = id
			task.defer(reveal)
		end,
		status = function(id: string, text: string, equipped: boolean, _: string?)
			local words = cells[id].words
			words.Text = text
			words.TextColor3 = if equipped then C.Teal else C.Yellow
		end,
	}
end

-- WINDOW ------------------------------------------------------------------------------------------------------------

local function themeNow(): UI.Theme
	return UI.Themes[dressed]
end

local function showTabs(name: string, section: string?)
	local parts = PAGES[name].parts or {}
	if next(tabButtons) == nil then
		local row = shape.tabs
		local width = math.min((row.Width - 8 * (#parts - 1)) / math.max(#parts, 1), 170)
		for i, part in parts do
			tabButtons[part.section] = UI.button({
				Name = part.text,
				Text = part.text,
				TextSize = 24,
				Variant = "plain",
				Sound = "Tab",
				Position = UDim2.fromOffset(row.Min.X + (i - 1) * (width + 8), row.Min.Y),
				Size = UDim2.fromOffset(width, row.Height),
				ZIndex = 5,
				OnClick = function()
					Menus.open(name, part.section)
				end,
				Parent = window,
			})
		end
	end
	for key, button in tabButtons do
		UI.setVariant(button, if key == section then "on" else "plain")
	end
end

local closeWithSound: () -> ()

local function showShoulders()
	local current = page
	local handle = current and current.handle
	local there = Input.mode() == "Gamepad" and (next(tabButtons) ~= nil or (handle ~= nil and handle.shoulder ~= nil))
	local last = 0 -- right end of the tabs
	for _, button in tabButtons do
		last = math.max(last, button.Position.X.Offset + button.Size.X.Offset)
	end
	if #shoulderKeys == 2 then
		shoulderKeys[2].Position = UDim2.fromOffset(if last > 0 then last else shape.tabs.Max.X - 14, shape.tabs.Min.Y - 6)
	end
	for _, key in shoulderKeys do
		key.Visible = there
	end
end

local function focus()
	local current = page
	if current then
		Cursor.show("Menus", current.handle and current.handle.first, closeWithSound)
	end
	showShoulders()
end

-- MOVEMENT: the window comes out of goo, its page fills up in reading order, and it leaves towards where it came from

-- the parts of a page that can arrive one after the other
local function piecesOf(frame: Frame): { GuiObject }
	local pieces = {}
	for _, child in frame:GetChildren() do
		if child:IsA("GuiObject") then
			local group = child:IsA("Frame") and child.BackgroundTransparency == 1 and child:FindFirstChild("Box") == nil
			if group and #child:GetChildren() > 1 and not child:FindFirstChildWhichIsA("UIGridStyleLayout") then
				for _, inner in child:GetChildren() do
					if inner:IsA("GuiObject") then
						table.insert(pieces, inner)
					end
				end
			else
				table.insert(pieces, child)
			end
		end
	end
	local order = {}
	for _, piece in pieces do
		local at = piece.AbsolutePosition / UI.scaleOf(piece)
		order[piece] = math.floor(at.Y / 60) * 10000 + at.X
	end
	table.sort(pieces, function(a, b)
		return order[a] < order[b]
	end)
	return pieces
end

-- hides the pieces and returns the beats that bring them in, all of them within `within` seconds
local function cascade(frame: Frame, start: number, within: number): ({ Timeline.Beat }, () -> ())
	local pieces = piecesOf(frame)
	local gap = math.min(CARD_GAP, within / math.max(#pieces - 1, 1))
	local rest: { [GuiObject]: UDim2 } = {}
	local beats: { Timeline.Beat } = {}
	for i, piece in pieces do
		rest[piece] = piece.Position
		piece.Position += AWAY
		table.insert(beats, {
			at = start + (i - 1) * gap,
			run = function()
				local home, shown = rest[piece], piece.Visible
				rest[piece] = nil
				piece.Position = home
				UI.rise(piece, 24, 0.16)
				piece.Visible = shown
				if piece:FindFirstChild("Box") and piece:IsA("GuiButton") then
					UI.pop(piece, 0.8)
				end
				if i % 3 == 1 then
					UI.sound("Tick")
				end
			end,
		})
	end
	return beats, function() -- cut short: everything to its place
		for piece, home in rest do
			piece.Position = home
		end
	end
end

local function stopMotion()
	local old = motion
	motion = nil
	if old then
		old:cancel()
	end
	window.Position = shape.home
end

-- the button that opened the window, the hero after walking up to something, or the lower edge
local function origin(layer: Frame): UDim2
	local button = source
	if button and button:IsDescendantOf(game) then
		return ScreenFx.at(layer, button)
	end
	local character = player.Character
	local root = character and character.PrimaryPart
	return root and ScreenFx.atWorld(layer, root.Position) or UDim2.new(0, layer.AbsoluteSize.X / 2 / UI.scaleOf(layer), 1, 0)
end

-- the cursor comes once the page stands still, on the button that matters
local function refocus(at: number): Timeline.Beat
	return {
		at = at,
		run = function()
			focus()
		end,
	}
end

local function enterWindow(frame: Frame)
	stopMotion()
	local pace = if gooSeen then OPEN else FIRST_OPEN
	local first = not gooSeen
	gooSeen = true
	local beats, restore = cascade(frame, pace.window, pace.cards)
	window.Position = shape.home + AWAY
	local layer: Frame
	local split: (number) -> ()
	table.insert(beats, {
		at = 0,
		run = function(handle)
			handle:add(restore)
			layer = ScreenFx.layer(handle, gui, 20)
			split = ScreenFx.goo(handle, layer, shape.home, shape.size, themeNow().window, pace.grow)
			UI.sound("Open")
			if first then
				UI.sound("Goo")
			end
		end,
	})
	table.insert(beats, {
		at = pace.window - 0.001, -- before the first piece
		run = function(handle)
			window.Position = shape.home
			split(pace.split)
			if first then
				local middle = UDim2.fromScale(0.5, 0.5)
				ScreenFx.burst(handle, layer, middle, { count = 14, color = themeNow().face, speed = 2200, size = 40, life = 0.3 })
			end
		end,
	})
	table.insert(beats, refocus(pace.window + pace.cards + 0.01))
	local mine = Timeline.play(beats, { length = pace.window + math.max(pace.split, pace.cards) + 0.4 })
	motion = mine
	quietUntil = os.clock() + pace.window + pace.split
	task.delay(LATEST, function()
		if motion == mine and window.Position ~= shape.home then
			stopMotion() -- slow frames ate the show: no goo, everything to its place
		end
	end)
end

local function enterPage(frame: Frame)
	stopMotion()
	local beats, restore = cascade(frame, 0, OPEN.cards)
	table.insert(beats, refocus(OPEN.cards + 0.01))
	motion = Timeline.play(beats, { length = 0.4 });
	(motion :: Timeline.Handle):add(restore)
end

local function leaveWindow()
	stopMotion()
	window.Position = shape.home + AWAY
	motion = Timeline.play({
		{
			at = 0,
			run = function(handle)
				local layer = ScreenFx.layer(handle, gui, 20)
				local to = origin(layer)
				ScreenFx.shell(handle, layer, shape.home, shape.size, themeNow().window, to, CLOSE)
				ScreenFx.burst(handle, layer, shape.home, { count = 8, color = themeNow().accent, speed = 900, size = 34, life = 0.3 })
			end,
		},
		{
			at = CLOSE,
			run = function()
				if source and source:IsDescendantOf(game) then
					UI.pop(source, 1.2)
				end
			end,
		},
	}, {
		length = CLOSE,
		onDone = function()
			window.Position = shape.home
			gui.Enabled = false
		end,
	})
end

local function clearPage()
	local old = page
	page = nil
	if old then
		old.frame:Destroy()
	end
end

local function inRun(): boolean
	return State.run ~= nil or player:GetAttribute("RunId") ~= nil
end

function Menus.isOpen(): boolean
	return page ~= nil
end

-- the page itself, in the window that stands now
local function mount(name: string, section: string?): Frame
	local module = PAGES[name]
	local top = shape.area + (if shape.tall and module.parts then TABS_ROW else 0)
	local frame = UI.new("Frame", {
		Name = name,
		Position = UDim2.fromOffset(20, top),
		Size = UDim2.fromOffset(shape.size.X - 40, shape.size.Y - top - (if shape.tall then 8 else 14)),
		BackgroundTransparency = 1,
		Parent = window,
	})
	local new: Page = { name = name, section = section, frame = frame, handle = nil }
	page = new
	showTabs(name, section)
	local handle = module.build(Menus, frame, section)
	new.handle = handle
	if State.profile then
		handle.refresh(State.profile)
	end
	return frame
end

function Menus.open(name: string, section: string?)
	local module = PAGES[name]
	if not module or inRun() then
		return
	end
	if not State.profile then
		UI.toast("LOADING YOUR SAVE", "info")
		return
	end
	if module.parts then
		section = section or module.parts[1].section
	end
	local before = page
	if before and before.name == name and before.section == section then
		return
	end
	clearPage()
	if dressed ~= name then
		stopMotion()
		dress(name)
	end
	gui.Enabled = true
	if not before then
		Bus.fire("MenuShown", true)
	end
	if not before then
		openedByWalking = false
		Input.setContext("Menu", true)
		shoulders.Enabled = true
		local button, pressedAt = UI.pressed()
		source = if button and os.clock() - pressedAt < 0.5 and not button:IsDescendantOf(gui) then button else nil
	end
	local frame = mount(name, section)
	if before then
		enterPage(frame)
	else
		enterWindow(frame)
	end
	showShoulders()
end

function Menus.close()
	if not page then
		return
	end
	clearPage()
	if paying then
		paying:cancel()
	end
	openedByWalking = false
	Input.setContext("Menu", false)
	shoulders.Enabled = false
	Cursor.hide("Menus") -- back to the game
	leaveWindow()
	Bus.fire("MenuShown", false)
end

function closeWithSound()
	if page and not Reveal.busy() then
		UI.sound("Close")
		Menus.close()
	end
end

-- the next part of this menu, or whatever its page does with the shoulder buttons
local function shoulder(direction: number)
	local current = page
	if not current then
		return
	end
	local parts = PAGES[current.name].parts
	if parts then
		for i, part in parts do
			if part.section == current.section then
				UI.sound("Tab")
				Menus.open(current.name, parts[(i - 1 + direction) % #parts + 1].section)
				return
			end
		end
	elseif current.handle and current.handle.shoulder then
		UI.sound("Tab")
		current.handle.shoulder(direction)
	end
end

-- on a light card: the yellow of the coins would get lost on a yellow band
local function buildWallet()
	local _, label = UI.pill({
		Theme = "Coins",
		Color = themeNow().card,
		Icon = "coin",
		Position = UDim2.fromOffset(shape.size.X - (if shape.beside then WALLET_BESIDE elseif shape.tall then 276 else 248), shape.band / 2 - 23),
		Size = UDim2.fromOffset(if shape.beside then 142 else 192, 46),
		TextSize = 34,
		ZIndex = 5,
		Parent = window,
	})
	walletLabel, walletShown = label, -1
end

function showWallet(profile: any)
	if walletHeld then
		return
	end
	local value = profile.coins
	if value ~= walletShown then
		if walletShown < 0 or not page then
			walletLabel.Text = UI.number(value)
		else
			UI.countUp(walletLabel, value, { from = walletShown })
			UI.pop(walletLabel, 1.12)
		end
		walletShown = value
	end
end

-- L1 and R1 at both ends of the header
local function buildShoulderKeys()
	table.clear(shoulderKeys)
	for i, code in { Enum.KeyCode.ButtonL1, Enum.KeyCode.ButtonR1 } do
		local key = UI.new("Frame", {
			Name = code.Name,
			AnchorPoint = CENTER,
			Position = UDim2.fromOffset(if i == 1 then shape.tabs.Min.X else shape.tabs.Max.X - 14, shape.tabs.Min.Y - 6),
			Size = UDim2.fromOffset(38, 38),
			BackgroundTransparency = 1,
			ZIndex = 11,
			Visible = false,
			Parent = window,
		})
		Input.chip(key, code, { Position = UDim2.fromScale(0.5, 0.5) })
		table.insert(shoulderKeys, key)
	end
end

local function listenShoulders()
	shoulders = UI.new("InputContext", { Name = "MenuTabs", Priority = 2600, Sink = false, Enabled = false })
	for _, side in { { name = "L1", key = Enum.KeyCode.ButtonL1, by = -1 }, { name = "R1", key = Enum.KeyCode.ButtonR1, by = 1 } } do
		local action = UI.new("InputAction", { Name = side.name, Type = Enum.InputActionType.Bool, Parent = shoulders }, {
			UI.new("InputBinding", { KeyCode = side.key }),
		})
		action.Pressed:Connect(function()
			shoulder(side.by)
		end)
	end
	shoulders.Parent = ReplicatedStorage
end

-- upright the page is as high as this screen allows
local function shapeNow(): Shape
	local upright = UI.isUpright()
	local screen, free = gui.AbsoluteSize, GuiService.TopbarInset
	local scale = math.max(math.min(screen.X / TALL_WIDE, screen.Y / TALL_LEAST), 0.01)
	local left = math.max(free.Min.X / scale - (screen.X / scale - TALL_WIDE) / 2, 0)
	local beside = upright and free.Height > 0 and TALL_WIDE - left >= BESIDE
	local insets = if beside then Enum.ScreenInsets.DeviceSafeInsets else Enum.ScreenInsets.CoreUISafeInsets
	if gui.ScreenInsets ~= insets then
		gui.ScreenInsets = insets -- the screen gets another size from this, then turned() asks again
	end
	if not upright then
		return LYING
	end
	local size = Vector2.new(TALL_WIDE, math.max(TALL_LEAST, math.floor(screen.Y / scale)))
	local band = if beside then math.floor(free.Height / scale) else 60
	return {
		tall = true,
		size = size,
		room = size,
		home = UDim2.fromScale(0.5, 0.5),
		band = band,
		beside = if beside then left else nil,
		tabs = Rect.new(20, band + 12, 680, band + 62),
		area = band + 12,
	}
end

-- the coloured header with the menu's own picture, big and pale, in a loose row
local function buildBand(theme: UI.Theme)
	local corner = UDim.new(0, 0)
	local out = if shape.tall then Stand.BLEED else 0 -- upright it reaches the edges of the screen, behind Roblox's own buttons too
	local band = UI.new("Frame", {
		Name = "Band",
		Position = UDim2.fromOffset(-out, -out),
		Size = UDim2.new(1, out * 2, 0, shape.band + out),
		BackgroundColor3 = theme.face,
		BorderSizePixel = 0,
		ClipsDescendants = true,
		Parent = window,
	}, {
		UI.new("UICorner", {
			TopLeftRadius = if shape.tall then corner else UDim.new(0, 24),
			TopRightRadius = if shape.tall then corner else UDim.new(0, 5),
			BottomLeftRadius = corner,
			BottomRightRadius = corner,
		}),
	})
	for i = 1, MOTIFS do
		UI.icon(theme.motif, 78, {
			Name = "Motif",
			AnchorPoint = CENTER,
			Position = UDim2.fromOffset(out + (if shape.tall then 40 else 300) + (i - 1) * 118, out + (if i % 2 == 1 then 18 else 44)),
			Rotation = if i % 2 == 1 then -14 else 12,
			ImageColor3 = UI.shade(theme.face, 1.5),
			ImageTransparency = 0.45,
			ZIndex = 1,
			Parent = band,
		})
	end
	UI.new("Frame", {
		Name = "Line",
		Position = UDim2.fromOffset(-out, shape.band),
		Size = UDim2.new(1, out * 2, 0, 4),
		BackgroundColor3 = theme.edge,
		BorderSizePixel = 0,
		Parent = window,
	})
end

-- a new window in the colours of this menu
function dress(name: string)
	if window then
		window:Destroy()
	end
	dressed = name
	shape = shapeNow()
	table.clear(tabButtons)
	local theme = themeNow()
	window = UI.panel({
		Name = "Window",
		Theme = name,
		AnchorPoint = CENTER,
		Position = shape.home,
		Size = UDim2.fromOffset(shape.size.X, shape.size.Y),
		Color = theme.window,
		Cut = if shape.tall then 0 else 28,
		Outline = if shape.tall then 0 else 5,
		Shadow = if shape.tall then 0 else nil,
		Active = true, -- a tap inside never reaches the dark cover
		SelectionGroup = true,
		SelectionBehaviorUp = Enum.SelectionBehavior.Stop,
		SelectionBehaviorDown = Enum.SelectionBehavior.Stop,
		SelectionBehaviorLeft = Enum.SelectionBehavior.Stop,
		SelectionBehaviorRight = Enum.SelectionBehavior.Stop,
		Parent = gui,
	})
	if shape.tall then
		UI.new("Frame", {
			Name = "Ground",
			Position = UDim2.fromOffset(-Stand.BLEED, -Stand.BLEED),
			Size = UDim2.new(1, Stand.BLEED * 2, 1, Stand.BLEED * 2),
			BackgroundColor3 = theme.window,
			BorderSizePixel = 0,
			ZIndex = 0,
			Parent = window,
		})
	end
	buildBand(theme)
	local left = shape.beside
	if left then -- no room for the ends of a ribbon
		UI.label({
			Text = PAGES[name].title,
			TextSize = 46,
			Role = "title",
			Color = C.White,
			Position = UDim2.fromOffset(left + 6, 0),
			Size = UDim2.fromOffset(shape.size.X - WALLET_BESIDE - left - 14, shape.band),
			ZIndex = 8,
			Parent = window,
		})
	else
		UI.ribbon({
			Text = PAGES[name].title,
			Position = UDim2.fromOffset(40, if shape.tall then 0 else -16),
			Size = UDim2.fromOffset(194, 58),
			TextSize = 42,
			ZIndex = 8,
			Parent = window,
		})
	end
	buildWallet()
	if State.profile then
		showWallet(State.profile)
	end
	local close = UI.closeButton(window, Menus.close)
	if shape.tall then
		close.Position = UDim2.new(1, -40, 0, shape.band / 2 + 1)
	end
	Input.chip(close, "Close", { Position = UDim2.new(0, 2, 1, -2) })
	buildShoulderKeys()
	UI.fitRoot(gui, shape.room)
end

-- the phone was turned, or the screen has another height: the window and its page are built again in the new shape
local function turned()
	local new = shapeNow()
	if new.size == shape.size and new.beside == shape.beside then
		return
	end
	stopMotion()
	local current = page
	clearPage()
	dress(dressed)
	if current then
		mount(current.name, current.section)
		focus()
	end
end

local function onProfile(profile: any)
	profilesSeen += 1
	profileAt = os.clock()
	showWallet(profile)
	if request == 0 then -- otherwise the page is brought up to date when the answer is dealt with
		Menus.refresh()
	end
end

function Menus.init()
	gui = UI.root("Menus", 50)
	gui.Enabled = false
	gui.ClipToDeviceSafeArea = false -- upright the colours go on under the notch
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(turned)
	GuiService:GetPropertyChangedSignal("TopbarInset"):Connect(turned)
	UI.dim(gui, closeWithSound)
	UI.blurWhile("Menus", function()
		return page ~= nil and gui.Enabled
	end)
	dress("Store")
	listenShoulders()
	ChatTag.init()
	Bus.on("Profile", onProfile)
	if State.profile then
		onProfile(State.profile)
	end
	Bus.on("OpenMenu", function(name: string)
		if not page and PAGES[name] then
			Menus.open(name)
			openedByWalking = page ~= nil
			UI.deaf(WALK_IN) -- a jump must not buy what lies under the cursor
		end
	end)
	Bus.on("CloseMenu", function()
		if openedByWalking then
			closeWithSound()
		end
	end)
	Bus.on("RunStart", Menus.close)
	Bus.on("Loading", Menus.close)
	player.CharacterRemoving:Connect(Menus.close)
	player:GetAttributeChangedSignal("RunId"):Connect(function()
		if player:GetAttribute("RunId") ~= nil then
			Menus.close()
		end
	end)
	Input.on("Close", closeWithSound)
	GuiService.MenuOpened:Connect(closeWithSound)
	Input.onMode(function()
		if page then
			focus()
		end
	end)
	local function bought(_: any, _: any, purchased: boolean)
		if purchased then
			UI.sound("Purchase")
		end
	end
	MarketplaceService.PromptGamePassPurchaseFinished:Connect(bought)
	MarketplaceService.PromptProductPurchaseFinished:Connect(bought)
end

return Menus
