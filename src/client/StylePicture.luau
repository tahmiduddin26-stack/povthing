--!strict
-- A still picture of a trail or a kill effect, for the day 7 reward: the hero runs in front of the ribbon, or a monster bursts.
-- StylePicture.new(style, hero, size, props) -> Frame

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local UI = require(script.Parent.UI)
local Extras = require(ReplicatedStorage.Shared.Extras)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)

local CENTER = Vector2.new(0.5, 0.5)
local VICTIM = "Blorbit"
local BITS = 9
local HERO_AT = 0.7 -- of the width
local assets = GameConfig.Assets :: { [string]: string }

local StylePicture = {}

local function bit(parent: Frame, style: Extras.Style, i: number, at: Vector2, size: number)
	UI.new("ImageLabel", {
		Name = "Bit",
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(at.X, at.Y),
		Size = UDim2.fromOffset(size, size),
		Rotation = i * 47 % 60 - 30,
		BackgroundTransparency = 1,
		Image = assets[style.texture],
		ImageColor3 = style.colors[i % #style.colors + 1],
		ZIndex = 3,
		Parent = parent,
	})
end

function StylePicture.new(style: Extras.Style, hero: string, size: Vector2, props: { [string]: any }): Frame
	local frame = UI.new("Frame", { Name = "Prize", Size = UDim2.fromOffset(size.X, size.Y), BackgroundTransparency = 1, ClipsDescendants = true })
	for key, value in props do
		if key ~= "Parent" then
			frame[key] = value
		end
	end
	local high = size.Y
	if style.kind == "trail" then
		local x = size.X * HERO_AT
		local points = {}
		for i, color in style.colors do -- the first colour is next to the hero, on the right
			points[#style.colors - i + 1] = ColorSequenceKeypoint.new(1 - (i - 1) / (#style.colors - 1), color)
		end
		UI.new("Frame", {
			Name = "Ribbon",
			AnchorPoint = Vector2.new(1, 0.5),
			Position = UDim2.fromOffset(x, high * 0.52),
			Size = UDim2.fromOffset(x, high * 0.5),
			BackgroundColor3 = Color3.new(1, 1, 1),
			BorderSizePixel = 0,
			ZIndex = 2,
			Parent = frame,
		}, { UI.new("UIGradient", { Color = ColorSequence.new(points), Transparency = NumberSequence.new(0.85, 0) }) })
		for i = 1, BITS do
			bit(frame, style, i, Vector2.new((i - 0.5) / BITS * x * 0.9, high * (0.5 + 0.33 * math.sin(i * 2.4))), high * 0.26)
		end
	else
		for i = 1, BITS + 3 do
			local angle = i / (BITS + 3) * math.pi * 2
			local out = high * (0.36 + 0.08 * (i % 2))
			bit(frame, style, i, Vector2.new(size.X / 2 + math.cos(angle) * out * 1.6, high / 2 + math.sin(angle) * out), high * 0.28)
		end
	end
	local trail = style.kind == "trail"
	UI.viewport({
		Model = if trail then hero else VICTIM,
		AnchorPoint = CENTER,
		Position = UDim2.fromOffset(if trail then size.X * HERO_AT else size.X / 2, high / 2),
		Size = UDim2.fromOffset(high * 1.15, high * 1.15),
		Spin = false,
		Yaw = if trail then math.pi / 2 + 0.55 else nil, -- runs to the right
		Pitch = 0.2,
		ZIndex = 4,
		Parent = frame,
	})
	frame.Parent = props.Parent
	return frame
end

return StylePicture
