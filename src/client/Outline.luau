--!strict
-- A red line around my own hero while a run is on, seen through the crowd, so nobody loses themselves in the mess.
-- Not while down (client/Rescue draws its own line then) and not during films.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Outfit = require(script.Parent.Outfit)
local State = require(script.Parent.State)

local Outline = {}

local player = Players.LocalPlayer
local RED = Color3.fromHex("FF2B3D")

function Outline.init()
	local edge = Instance.new("Highlight")
	edge.Name = "MyOutline"
	edge.FillTransparency = 1
	edge.OutlineColor = RED
	edge.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
	edge.Enabled = false
	edge.Parent = workspace
	RunService.PreRender:Connect(function()
		local run = State.run
		local worn = Outfit.wornBy(player)
		local body = if worn then worn.holder else player.Character
		local on = run ~= nil and not run.down and body ~= nil
		if on and edge.Adornee ~= body then -- another suit, or a new body
			edge.Adornee = body
		end
		if edge.Enabled ~= on then
			edge.Enabled = on
		end
	end)
end

return Outline
