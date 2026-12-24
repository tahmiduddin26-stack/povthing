--!strict
-- The danger verdict of a planet as a coloured strip (shared/Power bands): words that change with the colour, and a lock when
-- it cannot be started. Used by the planet picker, the countdown to a flight and the results.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(script.Parent.UI)
local Power = require(ReplicatedStorage.Shared.Power)

local Verdict = {}

export type Chip = { frame: Frame, set: (Power.Band, string?) -> () } -- words = instead of the band's title

-- props: Position, Size (offsets), Parent, and whatever else a panel takes
function Verdict.chip(props: { [string]: any }, textSize: number): Chip
	local settings = table.clone(props)
	settings.Name, settings.Cut, settings.Outline, settings.Shadow = "Verdict", 10, 3, 0
	local frame = UI.panel(settings)
	local height = settings.Size.Y.Offset
	local lock = UI.icon("lock", height - 6, { AnchorPoint = Vector2.new(0, 0.5), Position = UDim2.new(0, 6, 0.5, 0), ZIndex = 4, Parent = frame })
	local label = UI.label({
		TextSize = textSize,
		Role = "title",
		Dark = true,
		Parent = frame,
	})
	local function set(band: Power.Band, words: string?)
		local look = Power.looks[band]
		frame.BackgroundColor3 = look.color
		label.TextColor3 = if look.dark then UI.Colors.Ink else UI.Colors.White
		local shut = band == "danger"
		lock.Visible = shut
		label.Position = UDim2.fromOffset(if shut then height else 4, 0)
		label.Size = UDim2.new(1, if shut then -height - 6 else -8, 1, 0)
		label.Text = words or look.title
	end
	return { frame = frame, set = set }
end

return Verdict
