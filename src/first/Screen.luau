--!strict
-- The game is always landscape, on every device. A phone or tablet turns with the hand, but only from one landscape side to the other.
--
-- Screen.handheld()        a phone or a tablet
-- Screen.lock()            turns the screen on its side and keeps it there
-- Screen.isUpright()       the picture is higher than wide right now, on a phone or tablet: only for a moment, until it has turned

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

-- once, at the start: a keyboard connected to a phone later on must not turn the layouts over
local HANDHELD = UserInputService.TouchEnabled
	and not UserInputService.KeyboardEnabled
	and not UserInputService.MouseEnabled
	and not UserInputService.VREnabled
	and not GuiService:IsTenFootInterface()

local Screen = {}

function Screen.handheld(): boolean
	if RunService:IsStudio() then -- the test windows of Studio are computers: this attribute makes one a phone, or not
		local forced = Players.LocalPlayer:GetAttribute("Handheld")
		if forced ~= nil then
			return forced == true
		end
		return UserInputService.TouchEnabled -- its phone simulator still has the keyboard and mouse of the computer
	end
	return HANDHELD
end

function Screen.lock()
	local gui = Players.LocalPlayer:WaitForChild("PlayerGui") :: PlayerGui
	if gui.ScreenOrientation ~= Enum.ScreenOrientation.LandscapeSensor then
		gui.ScreenOrientation = Enum.ScreenOrientation.LandscapeSensor
	end
end

function Screen.isUpright(): boolean
	local camera = workspace.CurrentCamera
	return camera ~= nil and camera.ViewportSize.Y > camera.ViewportSize.X and Screen.handheld()
end

return Screen
