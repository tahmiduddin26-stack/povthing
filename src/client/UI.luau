--!strict
-- The UI kit: comic arcade. Panels with a thick outline, one big cut corner and a hard offset shadow, tilted ribbons for titles,
-- one hot colour per purpose. Text has a fixed size and never pulses: only the box behind it moves.
-- Two looks: plain (dark plum, in the fight dyed in the planet's colour, white words) and THEMES (a menu's own colour on the band, a window of
-- another hue, nearly white cards, deep words; the colour of an item lies on the plate behind its picture). A part takes the theme of the nearest ancestor that has one, so always give Parent. `Theme = "Store"` in the props starts one.
-- In a theme leave Color away from words, use Tone. Every pair of a theme's word and face has a contrast of 4.5 or more.
--
-- Everything is laid out for a 1280 x 720 screen (a phone shows about 1160 x 550 below the top bar, 1160 x 650 without it).
-- `props` may also hold any normal property (Position, AnchorPoint, LayoutOrder, ZIndex, Visible, Name, Parent...).
--
-- SCREEN   UI.blurWhile(who, isOpen)                       the 3D world is blurred while any isOpen() is true, however it closes
--          UI.init()                                       toast lane + Bus/remote "Toast". Call once, first
--          UI.root(name, order, insets?) -> ScreenGui       scaled, ResetOnSpawn off. insets: Enum.ScreenInsets, default CoreUISafeInsets
--          UI.scale() -> number                             screen pixels per design pixel right now
--          UI.fitRoot(gui, room)                            its scale follows one big window of `room` design pixels instead
--          UI.isUpright()                                   a phone held upright: 720 x 1280 instead of 1280 x 720
--          UI.atLeast(gui, width)                           upright: this screen is made smaller until so many design pixels fit across
--          UI.scaleOf(gui) -> number                        the same for something inside this gui, its own UIScales included
--          UI.dim(parent, onTap?, transparency?) -> TextButton   dark cover over the whole screen, notches included
-- BUILD    UI.new(class, props?, children?) -> Instance
--          UI.label{Text, TextSize=22, Role="title"|"body", Tone="soft"|"strong"|"good"|"bad", Color, Dark, Stroke, Align="Left"|"Right",
--                   Wrap, Fit=true} -> TextLabel           shrinks to fit its box
--          UI.panel{Size, Color, Cut=22, Outline=4, Shadow=7, Texture} -> Frame   Texture: a fine checker, dark look only
--          UI.plate{Color, Size, Cut=12} -> Frame           coloured field behind a picture on a card, takes the item's own colour
--          UI.button{Text, Icon, Variant, Size, TextSize, Sound, OnClick} -> (TextButton, TextLabel)   Variant: yellow orange teal pink red green plain on gray, in a theme also card card2 done
--          UI.iconButton{Icon, IconSize, Text (caption), Variant, Size, OnClick} -> (TextButton, TextLabel)
--          UI.setVariant(button, variant)   UI.setEnabled(button, on)   a disabled button is gray and answers with Error
--          UI.closeButton(panel, onClick) -> TextButton     sits on the panel's top right corner
--          UI.ribbon{Text, Color, Size, TextSize, Tilt=-2} -> (Frame, TextLabel)
--          UI.bar{Size, Color, Value, Text} -> { frame, fill, label, set(value 0..1, time?), color(Color3) }
--          UI.pill{Icon, Text, Size, Color, OnPlus} -> (Frame, TextLabel)
--          UI.badge(parent, text?) -> (text: string?) -> ()  corner bubble, call the result with nil to hide it
--          UI.scroller{Size, Direction="Y"|"X", Padding, Columns, CellSize} -> ScrollingFrame   mouse drag, wheel, canvas grows by itself
--          UI.icon(name, size, props?) -> ImageLabel        UI.cross(parent, size, color?) -> Frame (an X)
--          UI.rays(parent, color, size, props?) -> ImageLabel   turning sunburst
--          UI.viewport{Model, Size, Spin=true, Yaw, Pitch} -> (ViewportFrame, setModel(name?))
-- PARTS    UI.cut(radius)  UI.stroke(thickness?, color?)  UI.shadow(offset?, spread?)  UI.texture(id, tile, transparency, color?)  UI.shade(color, factor)
-- COLOUR   UI.Themes  UI.themeOf(inst) -> Theme?  UI.tint(color) -> light card face for words of any theme   UI.plateColor(color) -> face of a plate
--          UI.tone(inst, "text"|"soft"|"strong"|"good"|"bad") -> Color3    UI.edge(inst) -> Color3 of the outlines there
--          UI.dye(color, gui?)                             the plain look in a planet's colour, for new parts and for those inside gui
-- MOTION   UI.tween(inst, time, props, style?, dir?) -> Tween
--          UI.beckon(box, color?) -> set(on)                a round button beats and sends out rings while it is on
--          UI.pop(gui, amount=1.15)    punches the box, never the words    UI.shake(gui)
--          UI.popIn(gui, from=0.6)     UI.popOut(gui, done?)               whole panels in and out (popOut hides it)
--          UI.rise(gui, by=22, time=0.18)                  slides into its place, for panels with words (nothing scales)
--          UI.unroll(ribbon, time=0.18)   UI.rollUp(ribbon, done?)         the box rolls, the word is there or not
--          UI.countUp(label, target, { from, time, format }) -> finish()
-- TEXT     UI.toast(text, kind="good"|"bad"|"info")   UI.number(n) "12.3K"   UI.time(seconds) "3:07"   UI.textWidth(text, size, role?)
--          UI.toastLane(above?)                            in a fight they sit at the bottom, nil = under the top row
--          UI.holdToasts(who, on)                          toasts wait while a big moment is on screen
--          UI.pressed() -> (button?, os.clock() of it)     the kit button that was pressed last
--          UI.deaf(seconds)                                kit buttons ignore presses that long: a menu came up under the player's finger
-- TOUCH    a tap beside a button that is smaller than a fingertip counts as a tap on it, see NEAR. UI.reach(button, fn) adds one that is not of the kit
--          UI.small() -> boolean                           a phone: small words get bigger there, and body text takes the narrow title font
-- PLAYER   Roblox's own accessibility settings: text size (UI.label), less transparency (UI.dim), UI.still() = reduced motion
--          UI.sound(name)   UI.Colors   UI.Title, UI.Body (Font)

local ContentProvider = game:GetService("ContentProvider")
local GuiService = game:GetService("GuiService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TextService = game:GetService("TextService")
local TweenService = game:GetService("TweenService")
local UserInputService = game:GetService("UserInputService")

local Bus = require(script.Parent.Bus)
local Icons = require(script.Parent.Icons)
local Models = require(ReplicatedStorage.Shared.Models)
local Screen = require(game:GetService("ReplicatedFirst"):WaitForChild("First"):WaitForChild("Screen")) :: any
local Remotes = require(ReplicatedStorage.Shared.Remotes)

type Props = { [string]: any }

local UI = {}

local hex = Color3.fromHex
local WHITE = Color3.new(1, 1, 1)
local CENTER = Vector2.new(0.5, 0.5)

UI.Colors = {
	Ink = hex("170A26"),
	Body = hex("3B1E63"), -- these three change with UI.dye
	Raised = hex("55308A"),
	Line = hex("7445BE"),
	White = WHITE,
	Soft = hex("E9DAFF"), -- second line of text on the three above
	Gray = hex("6A5C80"),
	Yellow = hex("FFD23F"), -- do this
	Green = hex("3FDB62"), -- play, the colour of the portal
	Orange = hex("FF7A2E"), -- danger, bosses
	Teal = hex("36E0C8"), -- good, experience
	Pink = hex("FF4F8B"), -- health
}
local C = UI.Colors

UI.Title = Font.fromEnum(Enum.Font.Bangers)
UI.Body = Font.new("rbxasset://fonts/families/Montserrat.json", Enum.FontWeight.ExtraBold)

export type Theme = {
	face: Color3, -- the menu's own colour: the band on top of the window, and the button that opens it
	window: Color3, -- behind the cards, always another hue than the band
	card: Color3, -- nearly white, so the colour of an item stands out on it
	card2: Color3, -- a second kind of card next to the first
	plain: Color3, -- a button that is not the main thing
	off: Color3, -- a button that does nothing now
	edge: Color3, -- outlines and words
	soft: Color3, -- small words
	accent: Color3, -- ribbon, chosen tab, pips. White words on it
	strong: Color3, -- words that matter
	motif: string, -- the icon in the header
}

local function theme(colors: string, motif: string): Theme
	local c = string.split(colors, " ")
	return {
		face = hex(c[1]),
		window = hex(c[2]),
		card = hex(c[3]),
		card2 = hex(c[4]),
		plain = hex(c[5]),
		off = hex(c[6]),
		edge = hex(c[7]),
		soft = hex(c[8]),
		accent = hex(c[9]),
		strong = hex(c[10]),
		motif = motif,
	}
end

--           face   window card   card2  plain  off    edge   soft   accent strong
UI.Themes = {
	Store = theme("FF9F2E A48CFF FFFBF2 FFE0A6 E2DAFF CFCBDC 4A2100 7A4210 D13C0C B02E00", "coin"),
	Heroes = theme("FF86B4 6FC8FF FFF7FA FFCFE1 CDEBFF D0CAD8 4A0A2C 8A2A58 D81E68 B3124F", "heart"),
	Weapons = theme("35D3DC 88A2FF F6FDFF BDF1F0 D9E1FF C6CBDA 06323E 1B5F6C 0B7F93 0A6A7C", "gun"),
	Perks = theme("B794FF FFD04D FBF8FF E2D3FF FFEBB0 CFCAD9 2A0F5E 5E3FA0 7A3FF2 6428DA", "flask"),
	Rewards = theme("FF8A70 5CD0C8 FFFBF0 E3D8FF C4F1EB D6D0D6 4F130A 8C3A22 CE321A B52A14", "gift"),
	Quests = theme("62BDFF A6E05C F7FBFF C6E3FF DDF5BE C8CEDC 0A2C5A 2B5C93 1C6FD6 1659B3", "trophy"),
	Pass = theme("F07BE0 8FA6FF FFF7FD FFE08A D5DDFF CFC9DA 460A4A 862C86 B61FA6 9A148C", "crown"),
	Index = theme("63D46B FF9C94 FBFEF8 CBF2BE FFDCD6 C4CFCC 0C3A1C 2C6638 1C8038 176B2F", "clover"),
	Friends = theme("5FDD9A FFB45C F7FFFA C9F5DB FFE6C4 C8D2CC 083A22 24684A 128050 0C6C42", "person"),
	Settings = theme("CBB2F7 74DBB0 FBF9FF DFD0FF C4F3DF CBCBDC 33195E 644A92 8250D8 6C3CC0", "gear"),
	Play = theme("FFD23F 5DB8FF FFFCF2 FFE795 CDE9FF D3D0D4 463000 765300 C24E00 A34100", "star"),
	-- boxes of the hub, they have no window
	Coins = theme("FFD23F FFEB9A FFE27A FFE27A FFE27A E2D3A4 463000 765300 C24E00 8A3700", "star"),
	Level = theme("FF9F2E FFD23F FFE3B8 FFE3B8 FFD28A E3CDA6 4A2100 7A4210 D13C0C A02A00", "star"),
	Pad = theme("FF86B4 FFC2D8 FFE3EE FFE3EE FFC9DD DDBFCB 4A0A2C 8A2A58 D81E68 B3124F", "heart"),
} :: { [string]: Theme }
UI.Themes.Tomorrow = UI.Themes.Rewards
local GOOD, BAD = hex("064A35"), hex("8E2200")
local TINT = 0.77 -- how far a colour goes to white as the face of a card
local PLATE = 0.4 -- the same behind a picture

function UI.themeOf(inst: Instance?): Theme?
	local at = inst
	while at do
		local name = at:GetAttribute("Theme")
		if name ~= nil then
			return UI.Themes[name :: string]
		end
		at = at.Parent
	end
	return nil
end

local function themeFor(props: { [string]: any }): Theme?
	return if props.Theme then UI.Themes[props.Theme] else UI.themeOf(props.Parent)
end

function UI.tint(color: Color3): Color3
	return color:Lerp(WHITE, TINT)
end

function UI.plateColor(color: Color3): Color3
	return color:Lerp(WHITE, PLATE)
end

function UI.edge(inst: Instance?): Color3
	local t = UI.themeOf(inst)
	return if t then t.edge else C.Ink
end

local function toneColor(t: Theme?, tone: string): Color3
	if t then
		return if tone == "soft" then t.soft elseif tone == "strong" then t.strong elseif tone == "good" then GOOD elseif tone == "bad" then BAD else t.edge
	end
	return if tone == "soft" then C.Soft elseif tone == "strong" then C.Yellow elseif tone == "good" then C.Teal elseif tone == "bad" then C.Orange else WHITE
end

function UI.tone(inst: Instance?, tone: string): Color3
	return toneColor(UI.themeOf(inst), tone)
end

-- the hue of a planet at the kit's three depths: dark enough for white words, never gray or black
local function depths(color: Color3): { Color3 }
	local hue, saturation = color:ToHSV()
	local s = math.clamp(saturation, 0.6, 0.8)
	local list = {}
	for i, light in { 0.045, 0.085, 0.15 } do -- brightness as the eye sees it, the same for yellow and blue
		local v = 1
		local face = Color3.fromHSV(hue, s, v)
		while v > 0.1 and 0.2126 * face.R ^ 2.2 + 0.7152 * face.G ^ 2.2 + 0.0722 * face.B ^ 2.2 > light do
			v -= 0.02
			face = Color3.fromHSV(hue, s, v)
		end
		list[i] = face
	end
	return list
end

function UI.dye(color: Color3, gui: Instance?)
	local new = depths(color)
	local old = { C.Body, C.Raised, C.Line }
	C.Body, C.Raised, C.Line = new[1], new[2], new[3]
	for _, part in if gui then gui:GetDescendants() else {} do
		if part:IsA("GuiObject") then
			local i = table.find(old, part.BackgroundColor3)
			if i then
				part.BackgroundColor3 = new[i]
			end
		end
	end
end

local VARIANTS: { [string]: { face: Color3, dark: boolean } } = {
	yellow = { face = C.Yellow, dark = true },
	green = { face = C.Green, dark = true },
	teal = { face = C.Teal, dark = true },
	orange = { face = C.Orange, dark = false },
	pink = { face = C.Pink, dark = false },
	red = { face = hex("E5343F"), dark = false },
	gray = { face = C.Gray, dark = false },
}

-- plain, card, card2, done, on, face and gray belong to the theme
local function variantOf(name: string, t: Theme?): (Color3, boolean)
	if t then
		if name == "plain" or name == "navy" then
			return t.plain, true
		elseif name == "face" then
			return t.face, true
		elseif name == "card" then
			return t.card, true
		elseif name == "card2" then
			return t.card2, true
		elseif name == "done" then
			return UI.tint(C.Green), true
		elseif name == "on" then
			return t.accent, false
		elseif name == "gray" then
			return t.off, true
		end
	elseif name == "plain" or name == "navy" or name == "face" then
		return C.Line, false
	end
	local v = VARIANTS[name] or VARIANTS.yellow
	return v.face, v.dark
end

function UI.sound(name: string)
	Bus.fire("UiSound", name)
end

-- BUILDING BLOCKS ---------------------------------------------------------------------------------------------------

function UI.new(className: string, props: Props?, children: { Instance }?): any
	local inst = Instance.new(className) :: any
	for key, value in props or {} do
		if key ~= "Parent" then
			inst[key] = value
		end
	end
	for _, child in children or {} do
		child.Parent = inst
	end
	if props and props.Parent then
		inst.Parent = props.Parent
	end
	return inst
end

-- copies every normal property over the defaults and leaves the kit's own words (`skip`) out
local function merge(defaults: Props, props: Props, skip: { [string]: boolean }): Props
	for key, value in props do
		if not skip[key] then
			defaults[key] = value
		end
	end
	return defaults
end

function UI.shade(color: Color3, factor: number): Color3
	if factor > 1 then
		return color:Lerp(WHITE, factor - 1)
	end
	return Color3.new(color.R * factor, color.G * factor, color.B * factor)
end

-- the kit's shape: top left and bottom right are cut round, the other two stay sharp
function UI.cut(radius: number): UICorner
	local small, big = UDim.new(0, math.min(radius, 5)), UDim.new(0, radius)
	return UI.new("UICorner", { TopLeftRadius = big, BottomRightRadius = big, TopRightRadius = small, BottomLeftRadius = small })
end

function UI.stroke(thickness: number?, color: Color3?): UIStroke
	return UI.new("UIStroke", {
		Thickness = thickness or 4,
		Color = color or C.Ink,
		ApplyStrokeMode = Enum.ApplyStrokeMode.Border,
		LineJoinMode = Enum.LineJoinMode.Round,
	})
end

function UI.shadow(offset: number?, spread: number?, color: Color3?): Instance
	local o, s = offset or 7, spread or 4
	return UI.new("UIShadow", {
		Color = color or C.Ink,
		BlurRadius = UDim.new(0, 0),
		Offset = UDim2.fromOffset(math.round(o * 0.6), o),
		Spread = UDim2.fromOffset(s, s),
	})
end

function UI.texture(id: string, tile: number, transparency: number, color: Color3?): ImageLabel
	return UI.new("ImageLabel", {
		Name = "Texture",
		Size = UDim2.fromScale(1, 1),
		BackgroundTransparency = 1,
		Image = id,
		ImageColor3 = color or WHITE,
		ImageTransparency = transparency,
		ScaleType = Enum.ScaleType.Tile,
		TileSize = UDim2.fromOffset(tile, tile),
		ZIndex = 0,
	})
end

-- the lower edge of a face is a stronger tint of the same colour, never gray
local LIP = 0.78 -- where it starts, from the top
local function setLip(gradient: UIGradient, face: Color3)
	local hue, saturation, value = face:ToHSV()
	local low = Color3.fromHSV(hue, math.min(saturation * 1.12 + 0.05, 1), value * 0.95)
	local function part(a: number, b: number): number
		return if b > 0.004 then math.min(a / b, 1) else 1
	end
	local tint = Color3.new(part(low.R, face.R), part(low.G, face.G), part(low.B, face.B)) -- a gradient multiplies
	gradient.Color = ColorSequence.new({
		ColorSequenceKeypoint.new(0, WHITE),
		ColorSequenceKeypoint.new(LIP, WHITE),
		ColorSequenceKeypoint.new(LIP + 0.001, tint),
		ColorSequenceKeypoint.new(1, tint),
	})
end

local function lip(face: Color3): UIGradient
	local gradient = UI.new("UIGradient", { Name = "Lip", Rotation = 90 })
	setLip(gradient, face)
	return gradient
end

-- SCREENS -----------------------------------------------------------------------------------------------------------

local PHONE = 500 -- points. The short side of a phone's screen is less, a tablet's is more

function UI.small(): boolean
	local camera = workspace.CurrentCamera
	if not camera or UserInputService.PreferredInput ~= Enum.PreferredInput.Touch then
		return false
	end
	local view = camera.ViewportSize
	return math.min(view.X, view.Y) < PHONE
end

-- the player asked Roblox for reduced motion
function UI.still(): boolean
	return GuiService.ReducedMotionEnabled
end

local rootScales: { [UIScale]: boolean } = {} -- strong on purpose: screens live as long as the game
local fitted: { [UIScale]: { gui: ScreenGui, room: Vector2 } } = {} -- screens with one big window that fills what the device has
local FIT_MOST = 1.2 -- how much bigger than everything else such a window gets
local currentScale = 1
local lastView = Vector2.zero
local widths: { [UIScale]: number } = {} -- screens that need this much room across, also upright
local heights: { [UIScale]: number } = {} -- and this much from top to bottom
local LEAST = 0.45

function UI.isUpright(): boolean
	return Screen.isUpright()
end

local function scaleFor(scale: UIScale): number
	local need = widths[scale]
	return if need and Screen.isUpright() then math.min(currentScale, lastView.X / need, lastView.Y / (heights[scale] or 1)) else currentScale
end

local function fitWindow(scale: UIScale)
	local fit = fitted[scale]
	local screen = fit.gui.AbsoluteSize
	if screen.X > 0 and screen.Y > 0 then
		scale.Scale = math.min(screen.X / fit.room.X, screen.Y / fit.room.Y, currentScale * FIT_MOST)
	end
end

local function rescale()
	local camera = workspace.CurrentCamera
	if not camera then
		return
	end
	local view = camera.ViewportSize
	lastView = view
	local s = if Screen.isUpright() then math.min(view.X / 720, view.Y / 1280) else math.min(view.X / 1280, view.Y / 720)
	if UserInputService.PreferredInput == Enum.PreferredInput.Touch then
		s *= 1.1
	end
	currentScale = math.clamp(s, LEAST, 1.35)
	for scale in rootScales do
		if not fitted[scale] then
			scale.Scale = scaleFor(scale)
		end
	end
	for scale in fitted do
		fitWindow(scale)
	end
end

local function watchCamera()
	local camera = workspace.CurrentCamera
	if camera then
		camera:GetPropertyChangedSignal("ViewportSize"):Connect(rescale)
	end
	rescale()
end
workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchCamera)
UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(rescale)
watchCamera()
-- the signal is sometimes missed while the game is still loading, so look again now and then
task.spawn(function()
	while true do
		task.wait(0.5)
		local camera = workspace.CurrentCamera
		if camera and camera.ViewportSize ~= lastView then
			rescale()
		end
	end
end)

function UI.scale(): number
	return currentScale
end

function UI.root(name: string, order: number, insets: Enum.ScreenInsets?): ScreenGui
	local scale = UI.new("UIScale", { Name = "ScreenScale", Scale = currentScale })
	rootScales[scale] = true
	return UI.new("ScreenGui", {
		Name = name,
		DisplayOrder = order,
		ResetOnSpawn = false,
		ScreenInsets = insets or Enum.ScreenInsets.CoreUISafeInsets,
		ZIndexBehavior = Enum.ZIndexBehavior.Sibling,
		Parent = Players.LocalPlayer:WaitForChild("PlayerGui"),
	}, { scale })
end

-- for a screen with one big window: as big as the device allows. room = design pixels it needs, with everything that sticks out
function UI.fitRoot(gui: ScreenGui, room: Vector2)
	local scale = gui:FindFirstChild("ScreenScale") :: UIScale
	local old = fitted[scale]
	if old then -- the window changed its shape: the screen is already watched
		old.room = room
		fitWindow(scale)
		return
	end
	fitted[scale] = { gui = gui, room = room }
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
		fitWindow(scale)
	end)
	fitWindow(scale)
end

-- for a screen that is shown once
function UI.dropRoot(gui: ScreenGui)
	local scale = gui:FindFirstChild("ScreenScale") :: UIScale
	rootScales[scale], fitted[scale], widths[scale], heights[scale] = nil, nil, nil, nil
	gui:Destroy()
end

function UI.atLeast(gui: ScreenGui, width: number, height: number?)
	local scale = gui:FindFirstChild("ScreenScale") :: UIScale
	widths[scale], heights[scale] = width, height
	scale.Scale = scaleFor(scale)
end

-- A HUD starts at the very top, in the row of Roblox's own buttons, on every device. Returns the design pixels that
-- left-hand things must move right to stay clear of those buttons.
-- Upright the screen is too narrow for that: things on the left and in the middle go below the buttons, and only what
-- stands on the right shares their row. Then the first number is 0, the second is how high that row is and the third
-- where the free part of it begins. When Roblox shows so many buttons that nothing fits beside them, all goes below.
local BESIDE = 262 -- design pixels the things on the right need

function UI.topRow(root: Frame): (number, number, number)
	local gui = root.Parent :: ScreenGui
	local upright = Screen.isUpright()
	local scale = UI.scaleOf(root)
	local taken = GuiService.TopbarInset.Min.X / scale
	local below = upright and GuiService.TopbarInset.Width / scale < BESIDE
	local insets = if below then Enum.ScreenInsets.CoreUISafeInsets else Enum.ScreenInsets.DeviceSafeInsets
	if gui.ScreenInsets ~= insets then
		gui.ScreenInsets = insets
	end
	if below then
		return 0, 0, 0
	elseif upright then
		return 0, GuiService.TopbarInset.Height / scale, taken
	end
	return taken, 0, taken
end

local nearPress: (InputObject) -> boolean

function UI.dim(parent: Instance, onTap: (() -> ())?, transparency: number?): TextButton
	local cover = UI.new("TextButton", {
		Name = "Dim",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.new(1, 600, 1, 600), -- past the safe area, so notch strips are dark too
		BackgroundColor3 = C.Ink,
		BackgroundTransparency = (transparency or 0.55) * GuiService.PreferredTransparency,
		AutoButtonColor = false,
		Selectable = false,
		Text = "",
		ZIndex = 0,
		Parent = parent,
	})
	if onTap then
		cover.Activated:Connect(function(input)
			if not nearPress(input) then
				onTap()
			end
		end)
	end
	return cover
end

-- One blur for everything. It asks every frame instead of being told, so no way of closing a menu can leave it on
local BLUR_SIZE, BLUR_TIME = 18, 0.15
local watchers: { [string]: () -> boolean } = {}
local sizes: { [string]: number } = {}
local blur: BlurEffect? = nil

local function stepBlur(dt: number)
	local goal = 0
	for who, isOpen in watchers do
		if isOpen() then
			goal = math.max(goal, sizes[who])
		end
	end
	local effect = blur :: BlurEffect
	if effect.Size ~= goal then
		-- never less than BLUR_SIZE: a step measured by what is left halves and halves and leaves the blur on for good
		local step = math.max(goal, BLUR_SIZE) / BLUR_TIME * dt
		effect.Size = if effect.Size < goal then math.min(effect.Size + step, goal) else math.max(effect.Size - step, goal)
		effect.Enabled = effect.Size > 0
	end
end

function UI.blurWhile(who: string, isOpen: () -> boolean, size: number?)
	watchers[who], sizes[who] = isOpen, size or BLUR_SIZE
	if not blur then
		blur = UI.new("BlurEffect", { Name = "MenuBlur", Size = 0, Enabled = false, Parent = Lighting })
		RunService.Heartbeat:Connect(stepBlur)
	end
end

-- every UIScale between a gui and the glass, so sizes can be read in design pixels
local function chainScale(gui: Instance): number
	local s = 1
	local at: Instance? = gui
	while at do
		local scale = at:FindFirstChildOfClass("UIScale")
		if scale then
			s *= scale.Scale
		end
		if at:IsA("LayerCollector") then
			break
		end
		at = at.Parent
	end
	return math.max(s, 0.001)
end
UI.scaleOf = chainScale

-- TEXT --------------------------------------------------------------------------------------------------------------

local MEASURE = { title = Enum.Font.Bangers, body = Enum.Font.GothamBlack }
local HUGE = Vector2.new(100000, 100000)
local MIN_TEXT = 16

function UI.textWidth(text: string, size: number, role: string?): number
	return TextService:GetTextSize(text, size, MEASURE[role or "body"], HUGE).X
end

-- picks the biggest size up to `most` that fits the label's own box
local function fitText(l: TextLabel, most: number, role: string, stroke: number)
	local size = l.Size
	local scale = chainScale(l)
	local width = (if size.X.Scale == 0 then size.X.Offset else l.AbsoluteSize.X / scale) - stroke * 2
	if width <= 8 or l.ContentText == "" then
		return
	end
	local best = most
	if l.TextWrapped then
		local height = if size.Y.Scale == 0 then size.Y.Offset else l.AbsoluteSize.Y / scale
		local box = Vector2.new(width * 0.95, 100000)
		while best > MIN_TEXT and TextService:GetTextSize(l.ContentText, best, MEASURE[role], box).Y > height do
			best -= 1
		end
	else
		local wide = UI.textWidth(l.ContentText, most, role)
		if wide > width then
			best = math.max(math.floor(most * width / wide), math.min(MIN_TEXT, most))
		end
	end
	l.TextSize = best
end

local PHONE_WORDS = 24 -- no words smaller than this on a phone, about 12 points on a small one
local LARGER: { [Enum.PreferredTextSize]: number } = {
	[Enum.PreferredTextSize.Large] = 1.15,
	[Enum.PreferredTextSize.Larger] = 1.3,
	[Enum.PreferredTextSize.Largest] = 1.45,
}

-- the size and the font of a label for this screen and this player. Body text is too wide to grow in its box, so small
-- body text on a phone takes the narrow font of the titles
local function readable(props: Props): (number, string)
	local size, role = props.TextSize or 22, props.Role or "body"
	local least = size
	if UI.small() and size < PHONE_WORDS then
		least, role = PHONE_WORDS, "title"
	end
	local wanted = least * (LARGER[GuiService.PreferredTextSize] or 1)
	local box = props.Size
	if wanted > least and box and box.Y.Scale == 0 and not props.Wrap then
		wanted = math.clamp(box.Y.Offset, least, wanted)
	end
	return math.floor(wanted), role
end

local LABEL_WORDS =
	{ Theme = true, Tone = true, Role = true, Color = true, Dark = true, Stroke = true, Align = true, Wrap = true, Fit = true, Parent = true, TextSize = true }

function UI.label(props: Props): TextLabel
	local textSize, role = readable(props)
	local t = themeFor(props)
	-- deep words on a light face need no outline
	local bare = props.Dark or t ~= nil and props.Color == nil
	local thickness = if bare then 0 else props.Stroke or (if role == "title" then math.clamp(textSize * 0.1, 2.5, 6) else 2.5)
	local l = UI.new(
		"TextLabel",
		merge({
			BackgroundTransparency = 1,
			FontFace = if role == "title" then UI.Title else UI.Body,
			TextColor3 = props.Color or (if props.Dark then (if t then t.edge else C.Ink) else toneColor(t, props.Tone or "text")),
			TextSize = textSize,
			TextWrapped = props.Wrap == true,
			TextXAlignment = if props.Align then (Enum.TextXAlignment :: any)[props.Align] else Enum.TextXAlignment.Center,
			Size = UDim2.fromScale(1, 1),
			ZIndex = 3,
			Text = "",
		}, props, LABEL_WORDS)
	)
	if thickness > 0 then
		UI.new("UIStroke", { Thickness = thickness, Color = if t then t.edge else C.Ink, LineJoinMode = Enum.LineJoinMode.Round, Parent = l })
	end
	l.Parent = props.Parent
	if props.Fit ~= false then
		local function refit()
			fitText(l, textSize, role, thickness)
		end
		refit()
		l:GetPropertyChangedSignal("Text"):Connect(refit)
		if l.Size.X.Scale ~= 0 then
			local lastWidth = 0
			l:GetPropertyChangedSignal("AbsoluteSize"):Connect(function()
				local width = l.AbsoluteSize.X / chainScale(l)
				if math.abs(width - lastWidth) > 2 then -- a real new size, not just a panel popping in
					lastWidth = width
					refit()
				end
			end)
		end
	end
	return l
end

function UI.number(n: number): string
	if n < 1000 then
		return tostring(math.floor(n))
	elseif n < 10000 then
		local s = tostring(math.floor(n))
		return `{string.sub(s, 1, 1)},{string.sub(s, 2)}`
	end
	local units = { "K", "M", "B", "T" }
	local i = 0
	while n >= 1000 and i < #units do
		n /= 1000
		i += 1
	end
	local text = if n >= 100 then string.format("%d", math.floor(n)) else string.format("%.1f", math.floor(n * 10) / 10)
	return (string.gsub(text, "%.0$", "")) .. units[i]
end

function UI.time(seconds: number): string
	local s = math.max(math.floor(seconds), 0)
	if s >= 3600 then
		return string.format("%d:%02d:%02d", s // 3600, s // 60 % 60, s % 60)
	end
	return string.format("%d:%02d", s // 60, s % 60)
end

-- MOTION ------------------------------------------------------------------------------------------------------------

local LONGEST_MOVE = 1 -- seconds. What takes longer shows time running, not movement

function UI.tween(inst: Instance, time: number, props: Props, style: Enum.EasingStyle?, dir: Enum.EasingDirection?): Tween
	if UI.still() and time <= LONGEST_MOVE and (props.Position or props.Scale or props.Rotation or props.Size) then
		time = 0
	end
	local tween = TweenService:Create(inst, TweenInfo.new(time, style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out), props)
	tween:Play()
	return tween
end

local function popScale(gui: Instance): UIScale
	local scale = gui:FindFirstChild("Pop")
	return if scale then scale :: UIScale else UI.new("UIScale", { Name = "Pop", Parent = gui })
end

function UI.pop(gui: GuiObject, amount: number?)
	if UI.still() then
		return
	end
	local target: Instance = gui
	if gui:IsA("TextLabel") and gui.Parent and gui.Parent:IsA("GuiObject") then
		target = gui.Parent
	end
	local scale = popScale(target:FindFirstChild("Box") or target)
	scale.Scale = amount or 1.15
	UI.tween(scale, 0.32, { Scale = 1 }, Enum.EasingStyle.Back)
end

local BECKON = { Beat = 0.55, Grow = 1.1, Wave = 1.5, Thick = 9 }

-- "press me": the round box of a button beats and a ring runs out from it, until it is switched off. The words stand still
function UI.beckon(box: GuiObject, color: Color3?): (on: boolean) -> ()
	local home = box.Size
	local function times(k: number): UDim2
		return UDim2.new(home.X.Scale * k, home.X.Offset * k, home.Y.Scale * k, home.Y.Offset * k)
	end
	local wave = UI.new("Frame", {
		Name = "Wave",
		AnchorPoint = CENTER,
		Position = box.Position,
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 1,
		Parent = box.Parent,
	}, { UI.new("UICorner", { CornerRadius = UDim.new(1, 0) }) })
	local line = UI.new("UIStroke", { Color = color or C.Yellow, Parent = wave })
	local running: { Tween } = {}
	local lit = false
	return function(on: boolean)
		if on == lit then
			return
		end
		lit = on
		for _, tween in running do
			tween:Cancel()
		end
		table.clear(running)
		wave.Visible = on
		box.Size = home
		if on and UI.still() then
			wave.Size, line.Thickness = times(BECKON.Grow), BECKON.Thick / 2
		elseif on then
			wave.Size, line.Thickness = home, BECKON.Thick
			local beat = TweenInfo.new(BECKON.Beat / 2, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true)
			local out = TweenInfo.new(BECKON.Beat * 2, Enum.EasingStyle.Quad, Enum.EasingDirection.Out, -1)
			for _, move in
				{
					TweenService:Create(box, beat, { Size = times(BECKON.Grow) }),
					TweenService:Create(wave, out, { Size = times(BECKON.Wave) }),
					TweenService:Create(line, out, { Thickness = 0 }),
				}
			do
				move:Play()
				table.insert(running, move)
			end
		end
	end
end

function UI.popIn(gui: GuiObject, from: number?)
	local scale = popScale(gui)
	gui.Visible = true
	scale.Scale = from or 0.6
	UI.tween(scale, 0.3, { Scale = 1 }, Enum.EasingStyle.Back)
end

function UI.popOut(gui: GuiObject, done: (() -> ())?)
	local scale = popScale(gui)
	local tween = UI.tween(scale, 0.16, { Scale = 0.01 }, Enum.EasingStyle.Back, Enum.EasingDirection.In)
	tween.Completed:Once(function(state)
		if state == Enum.PlaybackState.Completed then
			gui.Visible = false
			scale.Scale = 1
		end
		if done then
			done()
		end
	end)
end

local resting: { [GuiObject]: UDim2 } = setmetatable({}, { __mode = "k" }) :: any
function UI.rise(gui: GuiObject, by: number?, time: number?)
	local rest = resting[gui] or gui.Position
	resting[gui] = rest
	gui.Visible = true
	gui.Position = rest + UDim2.fromOffset(0, by or 22)
	UI.tween(gui, time or 0.18, { Position = rest }, Enum.EasingStyle.Back).Completed:Once(function(state)
		if state == Enum.PlaybackState.Completed then
			resting[gui] = nil
		end
	end)
end

local rolls: { [Instance]: number } = setmetatable({}, { __mode = "k" }) :: any

-- moves the box and the folded ends of a ribbon between closed (0) and open (1). Returns the word and this roll's number
local function roll(ribbon: Frame, open: number, time: number, style: Enum.EasingStyle, dir: Enum.EasingDirection): (TextLabel, number)
	local turn = (rolls[ribbon] or 0) + 1
	rolls[ribbon] = turn
	for _, part in ribbon:GetChildren() do
		if part.Name == "Tail" then
			local side = if (part :: Frame).Rotation > 0 then 0 else 1
			UI.tween(part, time, { Position = UDim2.new(0.5 + (side - 0.5) * open, 0, 0, 14) }, style, dir)
		elseif part.Name == "Box" then
			UI.tween(part, time, { Size = UDim2.fromScale(open, 1) }, style, dir)
		end
	end
	return ribbon:FindFirstChildOfClass("TextLabel") :: TextLabel, turn
end

function UI.unroll(ribbon: Frame, time: number?)
	local length = time or 0.18
	for _, part in ribbon:GetChildren() do
		if part.Name == "Tail" then
			(part :: Frame).Position = UDim2.new(0.5, 0, 0, 14)
		elseif part.Name == "Box" then
			(part :: Frame).Size = UDim2.fromScale(0.05, 1)
		end
	end
	local word, turn = roll(ribbon, 1, length, Enum.EasingStyle.Back, Enum.EasingDirection.Out)
	word.Visible = false
	ribbon.Visible = true
	task.delay(length * 0.4, function()
		if rolls[ribbon] == turn then
			word.Visible = true
		end
	end)
end

function UI.rollUp(ribbon: Frame, done: (() -> ())?)
	local word, turn = roll(ribbon, 0, 0.12, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	word.Visible = false
	task.delay(0.12, function()
		if rolls[ribbon] == turn then
			ribbon.Visible = false
			if done then
				done()
			end
		end
	end)
end

local shaking: { [GuiObject]: number } = setmetatable({}, { __mode = "k" }) :: any
function UI.shake(gui: GuiObject)
	if shaking[gui] or UI.still() then
		return
	end
	local rest = gui.Rotation
	shaking[gui] = rest
	task.spawn(function()
		for _, angle in { -6, 5, -4, 3, -1 } do
			gui.Rotation = rest + angle
			task.wait(0.035)
		end
		gui.Rotation = rest
		shaking[gui] = nil
	end)
end

local counting: { [TextLabel]: RBXScriptConnection } = setmetatable({}, { __mode = "k" }) :: any
function UI.countUp(label: TextLabel, target: number, options: { from: number?, time: number?, format: ((number) -> string)? }?): () -> ()
	local o = options or {} :: any
	local from, length, format = o.from or 0, o.time or 0.6, o.format or UI.number
	local running = counting[label]
	if running then
		running:Disconnect()
	end
	local started = os.clock()
	local connection: RBXScriptConnection
	local function finish()
		if counting[label] == connection then
			counting[label] = nil
			label.Text = format(target)
		end
		connection:Disconnect()
	end
	connection = RunService.Heartbeat:Connect(function()
		local t = (os.clock() - started) / length
		if t >= 1 or not label.Parent then
			finish()
		else
			label.Text = format(from + (target - from) * (1 - (1 - t) ^ 3))
		end
	end)
	counting[label] = connection
	return finish
end

-- PICTURES ----------------------------------------------------------------------------------------------------------

function UI.icon(name: string, size: number, props: Props?): ImageLabel
	return UI.new(
		"ImageLabel",
		merge({
			Name = "Icon",
			Size = UDim2.fromOffset(size, size),
			BackgroundTransparency = 1,
			Image = Icons.id(name),
			ScaleType = Enum.ScaleType.Fit,
			ZIndex = 3,
		}, props or {}, {})
	)
end

function UI.cross(parent: Instance, size: number, color: Color3?): Frame
	local holder = UI.new("Frame", {
		Name = "Cross",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(size, size),
		BackgroundTransparency = 1,
		ZIndex = 3,
		Parent = parent,
	})
	for _, layer in { { C.Ink, 8, 1 }, { color or WHITE, 0, 2 } } do
		for _, angle in { 45, -45 } do
			UI.new("Frame", {
				AnchorPoint = CENTER,
				Position = UDim2.fromScale(0.5, 0.5),
				Size = UDim2.new(1.1, layer[2], 0.26, layer[2]),
				Rotation = angle,
				BackgroundColor3 = layer[1],
				BorderSizePixel = 0,
				ZIndex = layer[3],
				Parent = holder,
			}, { UI.new("UICorner", { CornerRadius = UDim.new(0, 3) }) })
		end
	end
	return holder
end

-- somebody with a plus: bring a friend
function UI.friend(parent: Instance, size: number, props: Props?): ImageLabel
	local icon = UI.icon("person", size, props)
	local plus = UI.cross(icon, size * 0.42, C.Green)
	plus.Position, plus.Rotation = UDim2.fromScale(0.9, 0.74), 45
	icon.Parent = parent
	return icon
end

-- a little house: the way back to the hub. White with a dark rim and a dark door
function UI.house(parent: Instance, size: number, props: Props?): Frame
	local holder = UI.new("Frame", {
		Name = "House",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(size, size),
		BackgroundTransparency = 1,
		ZIndex = 3,
		Parent = parent,
	})
	for key, value in props or {} do
		(holder :: any)[key] = value
	end
	local function piece(x: number, y: number, w: number, h: number, color: Color3, layer: number, turn: number?, grow: number?)
		UI.new("Frame", {
			AnchorPoint = CENTER,
			Position = UDim2.fromScale(x, y),
			Size = UDim2.new(w, grow or 0, h, grow or 0),
			Rotation = turn or 0,
			BackgroundColor3 = color,
			BorderSizePixel = 0,
			ZIndex = layer,
			Parent = holder,
		}, { UI.new("UICorner", { CornerRadius = UDim.new(0, 3) }) })
	end
	for _, layer in { { C.Ink, 8, 1 }, { WHITE, 0, 2 } } do
		local color, grow, z = layer[1] :: any, layer[2] :: any, layer[3] :: any
		piece(0.27, 0.33, 0.68, 0.2, color, z, -42, grow) -- the roof
		piece(0.73, 0.33, 0.68, 0.2, color, z, 42, grow)
		piece(0.5, 0.68, 0.62, 0.56, color, z, 0, grow)
	end
	piece(0.5, 0.42, 0.34, 0.34, WHITE, 2, 45)
	piece(0.5, 0.8, 0.2, 0.32, C.Ink, 3)
	return holder
end

function UI.rays(parent: Instance, color: Color3, size: number, props: Props?): ImageLabel
	local rays = UI.new(
		"ImageLabel",
		merge({
			Name = "Rays",
			AnchorPoint = CENTER,
			Position = UDim2.fromScale(0.5, 0.5),
			Size = UDim2.fromOffset(size, size),
			BackgroundTransparency = 1,
			Image = Icons.Sunburst,
			ImageColor3 = color,
			ImageTransparency = 0.3,
			ZIndex = 0,
			Parent = parent,
		}, props or {}, {})
	)
	if not UI.still() then
		TweenService:Create(rays, TweenInfo.new(24, Enum.EasingStyle.Linear, Enum.EasingDirection.Out, -1), { Rotation = 360 }):Play()
	end
	return rays
end

-- the camera goes round the model, so one write turns the whole thing
type Turntable = { camera: Camera, center: Vector3, distance: number, yaw: number, pitch: number, spin: boolean }
local turntables: { [ViewportFrame]: Turntable } = {}
local turning: RBXScriptConnection? = nil

local function aim(view: ViewportFrame, t: Turntable)
	local turn = CFrame.new(t.center) * CFrame.Angles(0, t.yaw, 0) * CFrame.Angles(-t.pitch, 0, 0)
	t.camera.CFrame = turn * CFrame.new(0, 0, t.distance)
	view.LightDirection = turn:VectorToWorldSpace(Vector3.new(0.5, -0.9, -0.8))
end

local function stepTurntables(dt: number)
	for view, t in turntables do
		if t.spin and view.Visible then
			t.yaw += dt * 0.9
			aim(view, t)
		end
	end
end

local VIEW_WORDS = { Model = true, Spin = true, Yaw = true, Pitch = true }

-- a hero is an outfit worn over the player's own avatar: on its own it has no head, so the pictures lend it yours
local FACE_AT = CFrame.new(0, 4.6, 0) -- where the head sits on the mannequin the suits were built on
local function giveFace(model: Model)
	local character = Players.LocalPlayer.Character
	local own = character and character:FindFirstChild("Head")
	local head: BasePart
	if own and own:IsA("BasePart") and own.Archivable then
		head = own:Clone()
		for _, child in head:GetChildren() do
			if not (child:IsA("Decal") or child:IsA("DataModelMesh") or child:IsA("SurfaceAppearance")) then
				child:Destroy()
			end
		end
		local k = 1.2 / head.Size.Y
		head.Size *= k
	else
		head = UI.new("Part", { Shape = Enum.PartType.Ball, Size = Vector3.one * 1.3, Color = Color3.fromRGB(245, 205, 160) })
		UI.new("Decal", { Texture = "rbxasset://textures/face.png", Face = Enum.NormalId.Front, Parent = head })
	end
	head.Name = "AvatarHead"
	head.Anchored, head.CanCollide, head.Transparency = true, false, 0
	head.CFrame = FACE_AT
	head.Parent = model
end

function UI.viewport(props: Props): (ViewportFrame, (string?) -> ())
	local camera = UI.new("Camera", { FieldOfView = 30 })
	local view = UI.new(
		"ViewportFrame",
		merge({
			Name = "Model",
			BackgroundTransparency = 1,
			CurrentCamera = camera,
			Ambient = Color3.fromRGB(150, 150, 165),
			LightColor = Color3.fromRGB(255, 250, 240),
			ZIndex = 3,
		}, props, VIEW_WORDS)
	)
	camera.Parent = view
	-- models face -Z, so half a turn puts the camera in front of the face
	local t: Turntable =
		{ camera = camera, center = Vector3.zero, distance = 10, yaw = props.Yaw or math.pi + 0.5, pitch = props.Pitch or 0.3, spin = props.Spin ~= false }
	turntables[view] = t
	if not turning then
		turning = RunService.RenderStepped:Connect(stepTurntables)
	end
	view.Destroying:Connect(function()
		turntables[view] = nil
	end)
	local wanted: string? = nil
	local function setModel(name: string?)
		wanted = name
		local old = view:FindFirstChildOfClass("Model")
		if old then
			old:Destroy()
		end
		if not name then
			return
		end
		task.spawn(function() -- the mesh may still be on its way from the server
			local ok, model = pcall(Models.build, name)
			if not ok then
				warn(model)
				return
			end
			if wanted ~= name or not turntables[view] then
				model:Destroy()
				return
			end
			if name:match("^Hero") then
				giveFace(model)
			end
			local box, size = model:GetBoundingBox()
			t.center = box.Position
			t.distance = size.Magnitude / 2 / math.sin(math.rad(15)) * 0.86
			model.Parent = view
			aim(view, t)
			-- a viewport drawn before the colours arrived stays grey: fetch them, then hand it the model again
			local colors = {}
			for _, part in model:GetDescendants() do
				if part:IsA("MeshPart") and part.TextureID ~= "" then
					table.insert(colors, part.TextureID)
				end
			end
			ContentProvider:PreloadAsync(colors)
			if model.Parent == view then
				model.Parent = nil
				model.Parent = view
			end
		end)
	end
	setModel(props.Model)
	return view, setModel
end

-- PANELS AND BARS ---------------------------------------------------------------------------------------------------

local PANEL_WORDS = { Theme = true, Color = true, Cut = true, Outline = true, Shadow = true, Texture = true }

function UI.panel(props: Props): Frame
	local outline = props.Outline or 4
	local t = themeFor(props)
	local edge = if t then t.edge else C.Ink
	local panel = UI.new(
		"Frame",
		merge({
			Name = "Panel",
			Size = UDim2.fromOffset(300, 200),
			BackgroundColor3 = props.Color or (if t then t.card else C.Body),
			BorderSizePixel = 0,
		}, props, PANEL_WORDS),
		{ UI.cut(props.Cut or 22), UI.stroke(outline, edge) }
	)
	if props.Theme then
		panel:SetAttribute("Theme", props.Theme)
	end
	if props.Shadow ~= 0 then
		UI.shadow(props.Shadow or 7, outline, edge).Parent = panel
	end
	if props.Texture and not t then -- light cards stay clean
		local texture = UI.texture(Icons.Checker, 20, 0.2)
		UI.cut(props.Cut or 22).Parent = texture
		texture.Parent = panel
	end
	return panel
end

function UI.plate(props: Props): Frame
	return UI.panel(merge({ Name = "Plate", Cut = 12, Outline = 3, Shadow = 0, Color = UI.plateColor(props.Color) }, props, { Color = true }))
end

local RIBBON_WORDS = { Text = true, Color = true, TextSize = true, Tilt = true, Dark = true }

function UI.ribbon(props: Props): (Frame, TextLabel)
	local t = themeFor(props)
	local edge = if t then t.edge else C.Ink
	local color = props.Color or (if t then t.accent else C.Yellow)
	local holder = UI.new(
		"Frame",
		merge({
			Name = "Ribbon",
			Size = UDim2.fromOffset(420, 72),
			BackgroundTransparency = 1,
			Rotation = props.Tilt or -2,
		}, props, RIBBON_WORDS)
	)
	for _, side in { 0, 1 } do -- the folded ends, behind and a little lower
		UI.new("Frame", {
			Name = "Tail",
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(side, 0, 0, 14),
			Size = UDim2.new(0, 60, 1, -6),
			Rotation = if side == 0 then 5 else -5,
			BackgroundColor3 = UI.shade(color, 0.6),
			BorderSizePixel = 0,
			Parent = holder,
		}, { UI.stroke(4, edge) })
	end
	local face = UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = color,
		BorderSizePixel = 0,
		ZIndex = 2,
		Parent = holder,
	}, { UI.stroke(5, edge), UI.shadow(6, 5, edge), lip(color), UI.texture(Icons.Stripes, 40, 0) })
	face.ClipsDescendants = false
	local label = UI.label({
		Text = props.Text or "",
		TextSize = props.TextSize or 50,
		Role = "title",
		Color = WHITE,
		Stroke = 5,
		Size = UDim2.new(1, -40, 1, 0),
		Position = UDim2.fromOffset(20, 0),
		Parent = holder,
	})
	return holder, label
end

export type Bar = { frame: Frame, fill: Frame, label: TextLabel, set: (number, number?) -> (), color: (Color3) -> () }
local BAR_FILL = 0.45 -- a dark colour (orange, pink) goes this far to white under deep words
local BAR_WORDS = { Theme = true, Color = true, Value = true, Text = true, TextSize = true }

function UI.bar(props: Props): Bar
	local t = themeFor(props)
	local function fillColor(color: Color3): Color3
		return if t and color.G < 0.56 then color:Lerp(WHITE, BAR_FILL) else color
	end
	local frame = UI.new(
		"Frame",
		merge({
			Name = "Bar",
			Size = UDim2.fromOffset(240, 24),
			BackgroundColor3 = if t then t.card:Lerp(WHITE, 0.5) else C.Body,
			BorderSizePixel = 0,
		}, props, BAR_WORDS),
		{ UI.cut(9), UI.stroke(3, if t then t.edge else C.Ink) }
	)
	if props.Theme then
		frame:SetAttribute("Theme", props.Theme)
	end
	local shine = lip(fillColor(props.Color or C.Teal))
	local fill = UI.new("Frame", {
		Name = "Fill",
		Size = UDim2.fromScale(math.clamp(props.Value or 1, 0, 1), 1),
		BackgroundColor3 = fillColor(props.Color or C.Teal),
		BorderSizePixel = 0,
		Parent = frame,
	}, { UI.cut(9), shine })
	local label = UI.label({ Text = props.Text or "", TextSize = props.TextSize or 18, Role = "title", Fit = false, Parent = frame })
	local shown = -1
	local running: Tween? = nil
	local function set(value: number, time: number?)
		local v = math.clamp(value, 0, 1)
		if math.abs(v - shown) < 0.002 and v ~= 0 and v ~= 1 or v == shown then
			return
		end
		shown = v
		fill.Visible = v > 0.005
		local full = UDim2.fromScale(v, 1)
		if running then -- or it would still pull the bar to its old value
			running:Cancel()
			running = nil
		end
		if time and time > 0 then
			running = UI.tween(fill, time, { Size = full })
			task.delay(time + 0.05, function() -- exactly there, whatever stopped the tween
				if shown == v then
					fill.Size = full
				end
			end)
		else
			fill.Size = full
		end
	end
	set(props.Value or 1)
	return {
		frame = frame,
		fill = fill,
		label = label,
		set = set,
		color = function(color: Color3)
			fill.BackgroundColor3 = fillColor(color)
			setLip(shine, fillColor(color))
		end,
	}
end

-- BUTTONS -----------------------------------------------------------------------------------------------------------

type ButtonParts = {
	box: Frame,
	scale: UIScale,
	stroke: UIStroke,
	lip: UIGradient?, -- not on whole cards
	label: TextLabel?,
	theme: Theme?,
	variant: string,
	enabled: boolean,
	hover: boolean,
}
local buttons: { [Instance]: ButtonParts } = setmetatable({}, { __mode = "k" }) :: any
local lastPressed: GuiButton? = nil
local lastPressedAt = 0
local lastDrag = 0 -- when a scroller was last dragged, so the release is not a click

local function paint(parts: ButtonParts)
	local face, dark = variantOf(if parts.enabled then parts.variant else "gray", parts.theme)
	parts.box.BackgroundColor3 = face
	if parts.lip then
		setLip(parts.lip, face)
	end
	local label = parts.label
	if label then
		label.TextColor3 = if dark then (if parts.theme then parts.theme.edge else C.Ink) else WHITE
		local outline = label:FindFirstChildOfClass("UIStroke")
		if outline then
			outline.Enabled = not dark
			outline.Color = if parts.theme then parts.theme.edge else C.Ink
		end
	end
end

function UI.setVariant(button: GuiButton, variant: string)
	local parts = buttons[button]
	if parts and parts.variant ~= variant then
		parts.variant = variant
		paint(parts)
	end
end

function UI.setEnabled(button: GuiButton, on: boolean)
	local parts = buttons[button]
	if parts and parts.enabled ~= on then
		parts.enabled = on
		paint(parts)
	end
end

local deafUntil = 0

function UI.deaf(seconds: number)
	deafUntil = os.clock() + seconds
end

-- NEAR: buttons may look small, but a fingertip covers about a centimetre. A tap that hits no button goes to the closest
-- one whose centimetre it is in. Buttons never take taps from each other that way.
local FINGER = 50 -- points, about a centimetre on a phone
local reaches: { [GuiButton]: () -> () } = {}

function UI.reach(button: GuiButton, fn: () -> ())
	reaches[button] = fn
	button.Destroying:Connect(function()
		reaches[button] = nil
	end)
end

-- the button on top at this point of the screen
local function buttonAt(at: Vector2): GuiObject?
	for _, object in Players.LocalPlayer.PlayerGui:GetGuiObjectsAtPosition(at.X, at.Y) do
		if object:IsA("GuiButton") and object.Active or object:IsA("TextBox") then
			return object
		end
	end
	return nil
end

local function nearButton(at: Vector2): GuiButton?
	local hit = buttonAt(at)
	if hit and hit.Name ~= "Dim" then
		return nil
	end
	local best: GuiButton?, least = nil, 1
	for button in reaches do
		local size = button.AbsoluteSize
		if size.X <= 0 or size.Y <= 0 or size.X >= FINGER and size.Y >= FINGER then
			continue
		end
		local middle = button.AbsolutePosition + size / 2
		local x = math.abs(at.X - middle.X) / (math.max(size.X, FINGER) / 2)
		local y = math.abs(at.Y - middle.Y) / (math.max(size.Y, FINGER) / 2)
		local far = math.max(x, y)
		if far < least and button:IsDescendantOf(Players.LocalPlayer) and buttonAt(middle) == button then -- not hidden, not under something
			best, least = button, far
		end
	end
	return best
end

local nearAt = 0

-- the dark cover around a window asks: was this tap meant for a button at its edge?
function nearPress(input: InputObject): boolean
	return input.UserInputType == Enum.UserInputType.Touch and (os.clock() - nearAt < 0.1 or nearButton(Vector2.new(input.Position.X, input.Position.Y)) ~= nil)
end

UserInputService.TouchTap:Connect(function(touches: { Vector2 })
	local at = touches[1]
	local button = at and nearButton(at)
	if button then
		nearAt = os.clock()
		reaches[button]()
	end
end)

function UI.pressed(): (GuiButton?, number)
	return lastPressed, lastPressedAt
end

-- hover, press and release move the box only, the words on top stay where they are
local function wire(button: TextButton, parts: ButtonParts, sound: string?, onClick: (() -> ())?)
	buttons[button] = parts
	local function to(s: number, time: number, style: Enum.EasingStyle?)
		UI.tween(parts.scale, time, { Scale = s }, style or Enum.EasingStyle.Back)
	end
	local function highlight(on: boolean, loud: boolean)
		if parts.hover == on then
			return
		end
		parts.hover = on
		to(if on then 1.06 else 1, 0.18)
		if on and loud then
			UI.sound("Hover")
		end
	end
	button.MouseEnter:Connect(function()
		if UserInputService.PreferredInput ~= Enum.PreferredInput.Touch then
			highlight(true, true)
		end
	end)
	button.MouseLeave:Connect(function()
		highlight(false, false)
		to(1, 0.18)
	end)
	button.SelectionGained:Connect(function()
		parts.stroke.Color = WHITE
		parts.stroke.Thickness = 7
		highlight(true, true)
	end)
	button.SelectionLost:Connect(function()
		parts.stroke.Color = if parts.theme then parts.theme.edge else C.Ink
		parts.stroke.Thickness = 4
		highlight(false, false)
	end)
	button.MouseButton1Down:Connect(function()
		to(0.9, 0.07, Enum.EasingStyle.Quad)
	end)
	button.MouseButton1Up:Connect(function()
		parts.scale.Scale = 1.1
		to(if parts.hover then 1.06 else 1, 0.3)
	end)
	local function press()
		if os.clock() - lastDrag < 0.2 or os.clock() < deafUntil then
			return
		elseif not parts.enabled then
			UI.sound("Error")
			UI.shake(button)
			return
		end
		if sound then
			UI.sound(sound)
		end
		lastPressed, lastPressedAt = button, os.clock()
		if onClick then
			onClick()
		end
	end
	button.Activated:Connect(press)
	UI.reach(button, press)
end

local noSelection: Frame? = nil
local function selectionImage(): Frame
	local image = noSelection or UI.new("Frame", { BackgroundTransparency = 1 })
	noSelection = image
	return image
end

local BUTTON_WORDS = {
	Theme = true,
	Text = true,
	Icon = true,
	IconSize = true,
	Variant = true,
	TextSize = true,
	Sound = true,
	OnClick = true,
	Cut = true,
	Parent = true,
	Color = true,
}

local CARD_HEIGHT = 100 -- a button higher than this is a card, its face is one flat colour

-- the invisible hit area and the box inside it. The words go next to the box, never in it.
local function buttonShell(props: Props, size: UDim2, cut: number): (TextButton, ButtonParts)
	local t = themeFor(props)
	local edge = if t then t.edge else C.Ink
	local stroke = UI.stroke(4, edge)
	local scale = UI.new("UIScale", { Name = "Pop" })
	local button = UI.new(
		"TextButton",
		merge({
			Name = "Button",
			Size = size,
			BackgroundTransparency = 1,
			AutoButtonColor = false,
			Text = "",
			SelectionImageObject = selectionImage(),
		}, props, BUTTON_WORDS)
	)
	if props.Theme then
		button:SetAttribute("Theme", props.Theme)
	end
	local gradient = if size.Y.Offset > CARD_HEIGHT then nil else lip(WHITE)
	local box = UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BorderSizePixel = 0,
		Parent = button,
	}, { UI.cut(cut), stroke, UI.shadow(6, 4, edge), scale })
	if gradient then
		gradient.Parent = box
	end
	return button,
		{
			box = box,
			scale = scale,
			stroke = stroke,
			lip = gradient,
			label = nil,
			theme = t,
			variant = props.Variant or "yellow",
			enabled = true,
			hover = false,
		}
end

local function clickSound(props: Props): string?
	if props.Sound == false then
		return nil
	end
	return props.Sound or "Click"
end

function UI.button(props: Props): (TextButton, TextLabel)
	local size: UDim2 = props.Size or UDim2.fromOffset(220, 64)
	local height = if size.Y.Offset > 0 then size.Y.Offset else 60
	local button, parts = buttonShell(props, size, props.Cut or math.min(18, height * 0.3))
	local left = 12
	if props.Icon then
		local iconSize = props.IconSize or math.round(height * 0.7)
		UI.icon(props.Icon, iconSize, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 12, 0.5, 0), Parent = parts.box })
		left = iconSize + 18
	end
	local label = UI.label({
		Name = "Word",
		Text = props.Text or "",
		TextSize = props.TextSize or math.round(height * 0.52),
		Role = "title",
		Color = WHITE, -- paint() decides
		Position = UDim2.fromOffset(left, 0),
		Size = UDim2.new(1, -left - 12, 1, 0),
		Parent = button,
	})
	parts.label = label
	paint(parts)
	wire(button, parts, clickSound(props), props.OnClick)
	button.Parent = props.Parent
	return button, label
end

function UI.iconButton(props: Props): (TextButton, TextLabel)
	local size: UDim2 = props.Size or UDim2.fromOffset(64, 64)
	local height = if size.Y.Offset > 0 then size.Y.Offset else 64
	local button, parts = buttonShell(merge({ Variant = "plain" }, props, {}), size, props.Cut or 16)
	if props.Icon then
		UI.icon(props.Icon, props.IconSize or math.round(height * 0.72), {
			AnchorPoint = CENTER,
			Position = UDim2.fromScale(0.5, if props.Text then 0.44 else 0.5),
			Parent = parts.box,
		})
	end
	local caption = UI.label({
		Name = "Word",
		Text = props.Text or "",
		TextSize = 20,
		Role = "title",
		Color = WHITE,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(0.5, 0, 1, -6),
		Size = UDim2.new(1, 16, 0, 22),
		Parent = button,
	})
	paint(parts)
	wire(button, parts, clickSound(props), props.OnClick)
	button.Parent = props.Parent
	return button, caption
end

function UI.closeButton(panel: GuiObject, onClick: () -> ()): TextButton
	local button = UI.iconButton({
		Name = "Close",
		Variant = "red",
		Size = UDim2.fromOffset(62, 62),
		AnchorPoint = CENTER,
		Position = UDim2.new(1, -10, 0, 10),
		ZIndex = 12,
		Sound = "Close",
		OnClick = onClick,
		Parent = panel,
	})
	UI.cross((buttons[button] :: ButtonParts).box, 28)
	return button
end

-- SMALL PARTS -------------------------------------------------------------------------------------------------------

local PILL_WORDS = { Theme = true, Icon = true, Text = true, Color = true, OnPlus = true, TextSize = true }

function UI.pill(props: Props): (Frame, TextLabel)
	local size: UDim2 = props.Size or UDim2.fromOffset(150, 40)
	local height = size.Y.Offset
	local t = themeFor(props)
	local edge = if t then t.edge else C.Ink
	local holder = UI.new("Frame", merge({ Name = "Pill", Size = size, BackgroundTransparency = 1 }, props, PILL_WORDS))
	if props.Theme then
		holder:SetAttribute("Theme", props.Theme)
	end
	local box = UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = props.Color or (if t then t.card else C.Raised),
		BorderSizePixel = 0,
		Parent = holder,
	}, { UI.cut(12), UI.stroke(3, edge), UI.shadow(4, 3, edge) })
	local left, right = 10, 10
	if props.Icon then
		local iconSize = math.round(height * 0.95)
		UI.icon(props.Icon, iconSize, { AnchorPoint = CENTER, Position = UDim2.new(0, height * 0.42, 0.5, 0), Parent = box })
		left = math.round(height * 0.9)
	end
	if props.OnPlus then
		right = height + 4
		UI.button({
			Name = "Plus",
			Text = "+",
			Variant = "teal",
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.new(1, 4, 0.5, 0),
			Size = UDim2.fromOffset(height, height),
			TextSize = math.round(height * 0.9),
			ZIndex = 4,
			OnClick = props.OnPlus,
			Parent = holder,
		})
	end
	local label = UI.label({
		Text = props.Text or "",
		TextSize = props.TextSize or math.round(height * 0.62),
		Role = "title",
		Position = UDim2.fromOffset(left, 0),
		Size = UDim2.new(1, -left - right, 1, 0),
		Parent = holder,
	})
	return holder, label
end

function UI.badge(parent: GuiObject, text: string?): (string?) -> ()
	local holder = UI.new("Frame", {
		Name = "Badge",
		AnchorPoint = CENTER,
		Position = UDim2.new(1, -4, 0, 4),
		Size = UDim2.fromOffset(30, 30),
		BackgroundTransparency = 1,
		Visible = false,
		ZIndex = 10,
		Parent = parent,
	})
	UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = C.Orange,
		Rotation = 8,
		Parent = holder,
	}, { UI.cut(10), UI.stroke(3, UI.edge(parent)) })
	local label = UI.label({ TextSize = 20, Role = "title", Color = WHITE, Fit = false, Parent = holder })
	local function set(words: string?)
		local news = words ~= nil and label.Text ~= words
		holder.Visible = words ~= nil
		label.Text = words or ""
		if words then
			holder.Size = UDim2.fromOffset(math.max(30, UI.textWidth(words, 20, "title") + 18), 30)
			if news then
				UI.pop(holder, 1.4)
			end
		end
	end
	set(text)
	return set
end

-- SCROLLING ---------------------------------------------------------------------------------------------------------

type Drag = { scroller: ScrollingFrame, start: Vector2, canvas: Vector2, moving: boolean }
local drag: Drag? = nil

UserInputService.InputChanged:Connect(function(input)
	local d = drag
	if not d or input.UserInputType ~= Enum.UserInputType.MouseMovement then
		return
	end
	local moved = Vector2.new(input.Position.X, input.Position.Y) - d.start
	if not d.moving and moved.Magnitude < 8 then
		return
	end
	d.moving = true
	lastDrag = os.clock()
	local room = d.scroller.AbsoluteCanvasSize - d.scroller.AbsoluteWindowSize
	local sideways = d.scroller.ScrollingDirection == Enum.ScrollingDirection.X
	d.scroller.CanvasPosition = if sideways
		then Vector2.new(math.clamp(d.canvas.X - moved.X, 0, math.max(room.X, 0)), 0)
		else Vector2.new(0, math.clamp(d.canvas.Y - moved.Y, 0, math.max(room.Y, 0)))
end)

UserInputService.InputEnded:Connect(function(input)
	if input.UserInputType == Enum.UserInputType.MouseButton1 and drag then
		if drag.moving then
			lastDrag = os.clock()
		end
		drag = nil
	end
end)

-- buttons swallow the press before the list sees it, so the press is read globally and checked against the list
local function inside(gui: GuiObject, at: Vector2): boolean
	local corner, size = gui.AbsolutePosition, gui.AbsoluteSize
	return at.X >= corner.X and at.Y >= corner.Y and at.X <= corner.X + size.X and at.Y <= corner.Y + size.Y
end

local function onScreen(gui: GuiObject): boolean
	local at: Instance? = gui
	while at do
		if at:IsA("GuiObject") and not at.Visible or at:IsA("ScreenGui") and not at.Enabled then
			return false
		end
		at = at.Parent
	end
	return true
end

local SCROLL_WORDS = { Direction = true, Padding = true, Columns = true, CellSize = true }

function UI.scroller(props: Props): ScrollingFrame
	local sideways = props.Direction == "X"
	local gap = props.Padding or 12
	local t = themeFor(props)
	local scroller = UI.new(
		"ScrollingFrame",
		merge({
			Name = "Scroller",
			BackgroundTransparency = 1,
			BorderSizePixel = 0,
			CanvasSize = UDim2.new(),
			ScrollBarThickness = 8,
			ScrollBarImageColor3 = if t then t.edge else C.Yellow,
			ScrollingDirection = if sideways then Enum.ScrollingDirection.X else Enum.ScrollingDirection.Y,
			ElasticBehavior = Enum.ElasticBehavior.WhenScrollable,
			Selectable = false,
		}, props, SCROLL_WORDS)
	)
	local edge = UDim.new(0, 8) -- room for outlines and shadows inside the clip
	UI.new("UIPadding", { PaddingLeft = edge, PaddingTop = edge, PaddingRight = UDim.new(0, 14), PaddingBottom = UDim.new(0, 14), Parent = scroller })
	local layout: UIGridStyleLayout
	if props.CellSize then
		layout = UI.new("UIGridLayout", {
			CellSize = props.CellSize,
			CellPadding = UDim2.fromOffset(gap, gap),
			FillDirectionMaxCells = props.Columns or 0,
			FillDirection = if sideways then Enum.FillDirection.Vertical else Enum.FillDirection.Horizontal,
		})
	else
		layout = UI.new("UIListLayout", {
			Padding = UDim.new(0, gap),
			FillDirection = if sideways then Enum.FillDirection.Horizontal else Enum.FillDirection.Vertical,
		})
	end
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.HorizontalAlignment = if sideways then Enum.HorizontalAlignment.Left else Enum.HorizontalAlignment.Center
	layout.Parent = scroller
	local function resize()
		local content = layout.AbsoluteContentSize / chainScale(scroller)
		scroller.CanvasSize = if sideways then UDim2.fromOffset(content.X + 24, 0) else UDim2.fromOffset(0, content.Y + 24)
	end
	layout:GetPropertyChangedSignal("AbsoluteContentSize"):Connect(resize)
	resize()
	local pressed = UserInputService.InputBegan:Connect(function(input)
		if input.UserInputType ~= Enum.UserInputType.MouseButton1 then
			return
		end
		local at = Vector2.new(input.Position.X, input.Position.Y)
		if inside(scroller, at) and onScreen(scroller) then
			drag = { scroller = scroller, start = at, canvas = scroller.CanvasPosition, moving = false }
		end
	end)
	scroller.InputChanged:Connect(function(input)
		if sideways and input.UserInputType == Enum.UserInputType.MouseWheel then
			local room = math.max(scroller.AbsoluteCanvasSize.X - scroller.AbsoluteWindowSize.X, 0)
			scroller.CanvasPosition = Vector2.new(math.clamp(scroller.CanvasPosition.X - input.Position.Z * 90, 0, room), 0)
		end
	end)
	scroller.Destroying:Connect(function()
		pressed:Disconnect()
	end)
	return scroller
end

-- TOASTS ------------------------------------------------------------------------------------------------------------

type Toast = { holder: Frame, label: TextLabel, text: string, count: number, ends: number }
local toasts: { Toast } = {}
local lane: Frame? = nil
local TOAST_COLORS = { good = C.Teal, bad = C.Orange, info = Color3.fromHex("7445BE") }

local MOST_TOASTS = 3
local holders: { [string]: boolean } = {} -- whoever shows a big moment right now
local held: { { text: string, kind: string? } } = {}

local function toastWidth(text: string): number
	return math.clamp(UI.textWidth(text, 22) + 56, 180, 640)
end

local function watchToast(toast: Toast)
	task.spawn(function()
		while os.clock() < toast.ends do
			task.wait(toast.ends - os.clock())
		end
		local i = table.find(toasts, toast)
		if i then
			table.remove(toasts, i)
		end
		UI.popOut(toast.holder, function()
			toast.holder:Destroy()
		end)
	end)
end

function UI.toast(text: string, kind: string?)
	if not lane then
		return
	elseif next(holders) then
		table.insert(held, { text = text, kind = kind })
		if #held > MOST_TOASTS then
			table.remove(held, 1)
		end
		return
	end
	for _, toast in toasts do
		if toast.text == text then
			toast.count += 1
			toast.ends = os.clock() + 2.2
			toast.label.Text = `{text}  x{toast.count}`
			toast.holder.Size = UDim2.fromOffset(toastWidth(toast.label.Text), 46)
			UI.pop(toast.holder, 1.08)
			return
		end
	end
	if #toasts >= MOST_TOASTS then
		toasts[1].ends = 0
		local oldest = table.remove(toasts, 1) :: Toast
		oldest.holder.Visible = false
	end
	local color = (TOAST_COLORS :: any)[kind or "info"] or TOAST_COLORS.info
	local dark = kind == "good"
	local holder = UI.new("Frame", { Name = "Toast", Size = UDim2.fromOffset(toastWidth(text), 46), BackgroundTransparency = 1, Parent = lane })
	UI.new("Frame", {
		Name = "Box",
		AnchorPoint = CENTER,
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = color,
		Parent = holder,
	}, { UI.cut(14), UI.stroke(4), UI.shadow(5, 4), lip(color) })
	local label = UI.label({ Text = text, TextSize = 22, Dark = dark, Size = UDim2.new(1, -32, 1, 0), Position = UDim2.fromOffset(16, 0), Parent = holder })
	local toast = { holder = holder, label = label, text = text, count = 1, ends = os.clock() + 2.6 }
	table.insert(toasts, toast)
	UI.popIn(holder)
	if kind == "bad" then
		UI.sound("Error")
	end
	watchToast(toast)
end

-- the run is over: what it still had to say is old news
function UI.dropToasts()
	table.clear(held)
	for _, toast in toasts do
		toast.ends = 0
		toast.holder.Visible = false
	end
	table.clear(toasts)
end

function UI.holdToasts(who: string, on: boolean)
	holders[who] = if on then true else nil
	if lane then
		lane.Visible = next(holders) == nil -- also those already on the screen
	end
	if not next(holders) then
		local waiting = held
		held = {}
		for _, toast in waiting do
			UI.toast(toast.text, toast.kind)
		end
	end
end

-- In a fight toasts sit at the bottom, so nothing covers the hero: `above` = design pixels from the lower edge.
-- Nil = under the top row, for the hub and its menus, where the buttons are at the bottom.
function UI.toastLane(above: number?)
	if not lane then
		return
	end
	if above and Screen.isUpright() then
		above = math.max(above, 330) -- over the round buttons, which reach to the middle
	end
	local y = if above then 1 else 0
	lane.AnchorPoint = Vector2.new(0.5, y)
	lane.Position = UDim2.new(0.5, 0, y, if above then -above elseif Screen.isUpright() then 84 else 116)
	local list = lane:FindFirstChildOfClass("UIListLayout") :: UIListLayout
	list.VerticalAlignment = if above then Enum.VerticalAlignment.Bottom else Enum.VerticalAlignment.Top
end

function UI.init()
	if lane then
		return
	end
	lane = UI.new("Frame", {
		Name = "Lane",
		Size = UDim2.fromOffset(660, 170),
		BackgroundTransparency = 1,
		Parent = UI.root("Toasts", 90),
	}, {
		UI.new("UIListLayout", { Padding = UDim.new(0, 12), HorizontalAlignment = Enum.HorizontalAlignment.Center, SortOrder = Enum.SortOrder.LayoutOrder }),
	})
	UI.toastLane(nil)
	Bus.on("Toast", UI.toast)
	task.spawn(function()
		Remotes.event("Toast").OnClientEvent:Connect(UI.toast)
	end)
end

return UI
