--!strict
-- The look of the vendors, and their whole layout on a phone held upright: the chosen thing floats over a lit podium across the whole screen,
-- a strip with its facts under it, a grid of cards to choose from, and the buttons in a bar at the lower edge of the screen.
--
-- Stand.build(menu, area, items, onPick, options?) -> Showcase     Menus.showcase calls it when upright
-- Stand.stage(menu, area, width, height) -> Stage                  only the stage at the top of the page: show{ title, blurb, color, model?, icon? }
-- Stand.light(frame, look?) -> setColor(color)                     the night sky with a beam of light and a podium, for pages with their own layout
-- Stand.art(props) -> Frame                                        a small box of that, behind the picture on a card: Color, Position, Size, Parent
-- Stand.namePlate(parent, x, y, width, height)                     the dark plate behind white names
-- Stand.footPlate(stage, up)                                       the light one behind the words at the bottom of a stage
-- Stand.dealBar(area, height) -> Frame                             the bar for the buttons at the lower edge of the screen

local Client = script.Parent.Parent
local Icons = require(Client.Icons)
local UI = require(Client.UI)

-- `model` = the 3D model when it has another name than the id. With an icon there is no model
export type Item = { id: string, title: string, blurb: string, color: Color3, icon: string?, model: string? }
export type Options = {
	strip: number?, -- height of the facts, 0 = none
	bigIcon: boolean?, -- the icon stands on the stage. Without it a page fills the stage of its icon items by itself
}
export type Showcase = {
	first: GuiButton,
	stage: Frame, -- with a title on top
	foot: Frame, -- bottom of the stage, 372 x 44
	side: Frame, -- the facts: read side.Size
	deal: Frame, -- the buttons, 660 x Stand.DEAL. Lying it is the same frame as side
	pick: (string) -> (),
	status: (string, string, boolean, string?) -> (), -- id, words under the name, equipped, and upright one more line
}
export type Look = {
	bleed: number?, -- reaches this far past both sides of the frame
	cut: number?, -- round corners
	podium: Vector2?, -- its size, nil = none
	up: number?, -- its middle over the lower edge
}
export type Shown = { title: string, blurb: string, color: Color3, model: string?, icon: string? }
export type Stage = { frame: Frame, foot: Frame, show: (Shown) -> () }
type Cell = { button: TextButton, status: TextLabel, line: TextLabel }

local Stand = {}
Stand.DEAL = 134 -- height of the bar with the buttons
Stand.BLEED = 400 -- design pixels that backgrounds reach past the page, so they fill any screen to its edges

local STRIP = 104
local GAP = 12
local COLUMNS = 3
local CARD = 214 -- height of a card
local CARD_ART = 100
local STAGE_SHARE = 0.5 -- the stage gets at least this much of what the stage and the cards share
local MODEL_TOP, MODEL_FOOT = 84, 76 -- the model keeps this far from both ends of the stage
local MODEL_MOST = 560
local BEAM = 0.66 -- how much of the width the beam takes
local PODIUM = { size = Vector2.new(620, 190), up = 120 }
local SKY = ColorSequence.new({
	ColorSequenceKeypoint.new(0, Color3.fromHex("1D2C8F")),
	ColorSequenceKeypoint.new(0.6, Color3.fromHex("4A2AA8")),
	ColorSequenceKeypoint.new(1, Color3.fromHex("2A1466")),
})
local METAL, METAL_TOP = Color3.fromHex("4B3F8F"), Color3.fromHex("8E7FE0")
local CENTER = Vector2.new(0.5, 0.5)
local WHITE = UI.Colors.White

-- three discs, the middle one shines in the colour of the thing
local function buildPodium(stage: Frame, size: Vector2, up: number): BasePart
	local camera = UI.new("Camera", { FieldOfView = 20, CFrame = CFrame.Angles(-0.3, 0, 0) * CFrame.new(0, 0, 17) })
	local view = UI.new("ViewportFrame", {
		Name = "Podium",
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 1, -up),
		Size = UDim2.fromOffset(size.X, size.Y),
		BackgroundTransparency = 1,
		CurrentCamera = camera,
		Ambient = Color3.fromRGB(190, 190, 200),
		LightColor = WHITE,
		LightDirection = Vector3.new(0.3, -1, -0.5),
		ZIndex = 1,
		Parent = stage,
	})
	camera.Parent = view
	local function disc(wide: number, high: number, y: number, color: Color3): BasePart
		return UI.new("Part", {
			Shape = Enum.PartType.Cylinder,
			Anchored = true,
			Material = Enum.Material.SmoothPlastic,
			Size = Vector3.new(high, wide, wide),
			CFrame = CFrame.new(0, y, 0) * CFrame.Angles(0, 0, math.pi / 2),
			Color = color,
			Parent = view,
		})
	end
	disc(11, 0.9, -0.75, METAL)
	local glow = disc(9.6, 0.3, -0.2, WHITE)
	disc(8.6, 0.3, 0, METAL_TOP)
	return glow
end

function Stand.light(stage: Frame, look: Look?): (Color3) -> ()
	local set: Look = look or {}
	local bleed, up = set.bleed or 0, set.up or 0
	local wide, high = stage.Size.X.Offset, stage.Size.Y.Offset
	local back = UI.new("Frame", {
		Name = "Sky",
		Position = UDim2.fromOffset(-bleed, 0),
		Size = UDim2.new(1, bleed * 2, 1, 0),
		BackgroundColor3 = WHITE,
		BorderSizePixel = 0,
		ClipsDescendants = true,
		ZIndex = 0,
		Parent = stage,
	}, { UI.new("UIGradient", { Color = SKY, Rotation = 90 }), UI.cut(set.cut or 0) })
	local beam = UI.new("Frame", {
		Name = "Beam",
		AnchorPoint = Vector2.new(0.5, 0),
		Position = UDim2.fromScale(0.5, 0),
		Size = UDim2.new(0, wide * BEAM, 1, -up),
		BorderSizePixel = 0,
		Parent = back,
	}, {
		UI.new("UIGradient", {
			Transparency = NumberSequence.new({
				NumberSequenceKeypoint.new(0, 1),
				NumberSequenceKeypoint.new(0.3, 0.45),
				NumberSequenceKeypoint.new(0.7, 0.45),
				NumberSequenceKeypoint.new(1, 1),
			}),
		}),
	})
	local rays = UI.rays(back, WHITE, math.min(wide, high) - 8, { ImageTransparency = 0.8, ZIndex = 2 }) -- turning things are not clipped, so they have to fit
	local glow = if set.podium then buildPodium(stage, set.podium, up) else nil
	return function(color: Color3)
		beam.BackgroundColor3 = color
		rays.ImageColor3 = UI.plateColor(color)
		if glow then
			glow.Color = UI.plateColor(color)
		end
	end
end

function Stand.art(props: { [string]: any }): Frame
	local size: UDim2 = props.Size
	local frame = UI.panel({
		Name = "Art",
		Color = METAL,
		Cut = 12,
		Outline = 3,
		Shadow = 0,
		Position = props.Position,
		Size = size,
		Parent = props.Parent,
	})
	Stand.light(frame, { cut = 12 })(props.Color)
	return frame
end

function Stand.namePlate(parent: Instance, x: number, y: number, wide: number, high: number)
	UI.panel({
		Name = "Name",
		Color = UI.edge(parent),
		Cut = 8,
		Outline = 0,
		Shadow = 0,
		Position = UDim2.fromOffset(x, y),
		Size = UDim2.fromOffset(wide, high),
		ZIndex = 2,
		Parent = parent,
	})
end

function Stand.footPlate(stage: Frame, up: number)
	UI.panel({
		Name = "FootPlate",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -up),
		Size = UDim2.fromOffset(372, 48),
		Cut = 14,
		Shadow = 0,
		ZIndex = 3,
		Parent = stage,
	})
end

-- picture, a dark plate with the name and the state, one more line under it
local function buildCard(menu: any, list: Instance, entry: Item, order: number, wide: number, onClick: () -> ()): Cell
	local button = UI.button({
		Name = entry.id,
		Variant = "card",
		Size = UDim2.fromOffset(wide, CARD),
		LayoutOrder = order,
		OnClick = onClick,
		Parent = list,
	})
	Stand.art({ Color = entry.color, Position = UDim2.fromOffset(9, 8), Size = UDim2.fromOffset(wide - 18, CARD_ART), Parent = button })
	if entry.icon then
		UI.icon(entry.icon, 78, { AnchorPoint = Vector2.new(0.5, 0), Position = UDim2.new(0.5, 0, 0, 19), Parent = button })
	else
		local _, set = menu.model({
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.fromScale(0.5, 0),
			Size = UDim2.fromOffset(120, 114),
			Spin = false,
			Parent = button,
		})
		menu.later(function()
			set(entry.model or entry.id)
		end)
	end
	Stand.namePlate(button, 9, 114, wide - 18, 64)
	local function line(y: number, high: number, props: { [string]: any }): TextLabel
		props.Role = "title"
		props.Position = UDim2.fromOffset(12, y)
		props.Size = UDim2.fromOffset(wide - 24, high)
		props.Parent = button
		return UI.label(props)
	end
	line(115, 32, { Text = entry.title, TextSize = 30, Color = WHITE })
	return { button = button, status = line(147, 28, { TextSize = 24, Color = UI.Colors.Yellow }), line = line(181, 26, { TextSize = 24 }) }
end

-- the bar the buttons stand on, to the edges of the screen
function Stand.dealBar(area: Frame, high: number): Frame
	local theme = UI.themeOf(area) :: UI.Theme
	local deal = UI.new("Frame", {
		Name = "Deal",
		Position = UDim2.fromOffset(0, area.Size.Y.Offset - high),
		Size = UDim2.fromOffset(area.Size.X.Offset, high),
		BackgroundTransparency = 1,
		ZIndex = 2,
		Parent = area,
	})
	UI.new("Frame", {
		Name = "Bar",
		Position = UDim2.fromOffset(-Stand.BLEED, -10),
		Size = UDim2.new(1, Stand.BLEED * 2, 1, Stand.BLEED),
		BackgroundColor3 = theme.card,
		BorderSizePixel = 0,
		ZIndex = 0,
		Parent = deal,
	}, { UI.stroke(5, theme.edge) })
	return deal
end

function Stand.stage(menu: any, area: Frame, wide: number, high: number): Stage
	local stage = UI.new("Frame", {
		Name = "Stage",
		Size = UDim2.fromOffset(wide, high),
		BackgroundColor3 = METAL,
		BorderSizePixel = 0,
		Parent = area,
	})
	local setLight = Stand.light(stage, { bleed = Stand.BLEED, podium = PODIUM.size, up = PODIUM.up })
	local title = UI.label({
		TextSize = 56,
		Role = "title",
		Color = WHITE,
		Position = UDim2.fromOffset(12, 8),
		Size = UDim2.fromOffset(wide - 24, 56),
		ZIndex = 5,
		Parent = stage,
	})
	local blurb = UI.label({
		TextSize = 26,
		Role = "title",
		Color = WHITE,
		Position = UDim2.fromOffset(12, 64),
		Size = UDim2.fromOffset(wide - 24, 32),
		ZIndex = 5,
		Parent = stage,
	})
	local art = math.min(high - MODEL_TOP - MODEL_FOOT, MODEL_MOST)
	local artAt = UDim2.new(0.5, 0, 0, MODEL_TOP + (high - MODEL_TOP - MODEL_FOOT - art))
	local _, setBig = menu.model({ AnchorPoint = Vector2.new(0.5, 0), Position = artAt, Size = UDim2.fromOffset(art, art), Parent = stage })
	local bigIcon = UI.icon("star", art * 0.7, {
		AnchorPoint = CENTER,
		Position = artAt + UDim2.fromOffset(0, art * 0.46),
		Visible = false,
		Parent = stage,
	})
	Stand.footPlate(stage, 14)
	local foot = UI.new("Frame", {
		Name = "Foot",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -16),
		Size = UDim2.fromOffset(372, 44),
		BackgroundTransparency = 1,
		ZIndex = 4,
		Parent = stage,
	})
	return {
		frame = stage,
		foot = foot,
		show = function(what: Shown)
			title.Text = what.title
			blurb.Text = what.blurb
			setLight(what.color)
			setBig(what.model)
			bigIcon.Visible = what.icon ~= nil
			if what.icon then
				bigIcon.Image = Icons.id(what.icon)
			end
		end,
	}
end

function Stand.build(menu: any, area: Frame, items: { Item }, onPick: (string) -> (), options: Options?): Showcase
	local set: Options = options or {}
	local wide, high = area.Size.X.Offset, area.Size.Y.Offset
	local strip = set.strip or STRIP
	local stripRoom = if strip > 0 then strip + GAP else 0
	-- one thing alone needs no cards. The stage takes what they leave over
	local columns = math.min(COLUMNS, #items)
	local rows = if #items > 1 then math.ceil(#items / columns) else 0
	local shared = high - Stand.DEAL - GAP - 10 - stripRoom
	local wanted = if rows > 0 then rows * (CARD + GAP) + 22 else 0
	local stageHigh = math.floor(math.max(shared * STAGE_SHARE, shared - wanted))

	local stage = Stand.stage(menu, area, wide, stageHigh)
	local side = UI.new("Frame", {
		Name = "Side",
		Position = UDim2.fromOffset(0, stageHigh + GAP),
		Size = UDim2.fromOffset(wide, strip),
		BackgroundTransparency = 1,
		Parent = area,
	})
	local top = stageHigh + stripRoom
	local list = UI.scroller({
		Name = "Cards",
		Position = UDim2.fromOffset(-8, top),
		Size = UDim2.fromOffset(wide + 22, high - Stand.DEAL - 10 - top),
		Padding = GAP,
		Columns = columns,
		CellSize = UDim2.fromOffset((wide - GAP * (columns - 1)) // columns, CARD),
		Visible = rows > 0,
		Parent = area,
	})
	local deal = Stand.dealBar(area, Stand.DEAL)

	local cells: { [string]: Cell } = {}
	local function pick(id: string)
		for _, entry in items do
			local on = entry.id == id
			UI.setVariant(cells[entry.id].button, if on then "yellow" else "card")
			if on then
				stage.show({
					title = entry.title,
					blurb = entry.blurb,
					color = entry.color,
					model = if entry.icon then nil else entry.model or id,
					icon = if set.bigIcon then entry.icon else nil,
				})
			end
		end
		onPick(id)
	end
	for i, entry in items do
		cells[entry.id] = buildCard(menu, list, entry, i, (wide - GAP * (columns - 1)) // columns, function()
			pick(entry.id)
		end)
	end

	-- the chosen one is on screen when the page comes up, but not before the canvas reaches that far or the scroll is thrown away
	local target: string? = nil
	local function reveal()
		local button = target and cells[target].button
		if not button or button.AbsoluteSize.Y == 0 then
			return
		end
		local at = button.AbsolutePosition.Y - list.AbsolutePosition.Y + list.CanvasPosition.Y
		if list.AbsoluteCanvasSize.Y >= at + button.AbsoluteSize.Y then
			target = nil
			list.CanvasPosition = Vector2.new(0, math.max(0, at + button.AbsoluteSize.Y / 2 - list.AbsoluteWindowSize.Y / 2))
		end
	end
	list:GetPropertyChangedSignal("AbsoluteCanvasSize"):Connect(reveal)

	return {
		first = cells[items[1].id].button,
		stage = stage.frame,
		foot = stage.foot,
		side = side,
		deal = deal,
		pick = function(id: string)
			pick(id)
			target = id
			task.defer(reveal)
		end,
		status = function(id: string, text: string, equipped: boolean, line: string?)
			local cell = cells[id]
			cell.status.Text = text
			cell.status.TextColor3 = if equipped then UI.Colors.Teal else UI.Colors.Yellow
			cell.line.Text = line or ""
		end,
	}
end

return Stand
