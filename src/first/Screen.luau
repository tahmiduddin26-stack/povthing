--!strict
-- Which way round the screen is. Phones and tablets: upright while the game loads, then what the player picked (client/ScreenChoice, SETTINGS).
-- Computers, consoles and VR always lie on their side and never get the question.
--
-- Screen.handheld()        a phone or a tablet
-- Screen.lock(mode)        "portrait" or "landscape": turns the screen and keeps it there. Always landscape on anything else
-- Screen.isUpright()       the picture is higher than wide right now, on a phone or tablet: the layouts ask this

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
Screen.mode = "portrait"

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

function Screen.lock(mode: string)
	Screen.mode = if mode == "portrait" and Screen.handheld() then "portrait" else "landscape"
	local gui = Players.LocalPlayer:WaitForChild("PlayerGui") :: PlayerGui
	local want = if Screen.mode == "portrait" then Enum.ScreenOrientation.Portrait else Enum.ScreenOrientation.LandscapeSensor
	if gui.ScreenOrientation ~= want then
		gui.ScreenOrientation = want
	end
end

function Screen.isUpright(): boolean
	local camera = workspace.CurrentCamera
	return camera ~= nil and camera.ViewportSize.Y > camera.ViewportSize.X and Screen.handheld()
end

return Screen
