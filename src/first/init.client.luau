--!strict
-- The very first thing a joining player sees: runs before anything else has arrived and takes the place of Roblox's own loading screen.
-- It only puts up the picture (Backdrop). client/Title takes the same picture over: progress, monsters, the way in.

local Players = game:GetService("Players")
local ReplicatedFirst = game:GetService("ReplicatedFirst")

-- the game is only made for lying phones, also when the place's own setting is lost
task.spawn(function()
	local gui = Players.LocalPlayer:WaitForChild("PlayerGui") :: PlayerGui
	gui.ScreenOrientation = Enum.ScreenOrientation.LandscapeSensor
end)

local ok, problem = pcall(function()
	(require(script.Backdrop) :: any).start()
end)
if ok then
	ReplicatedFirst:RemoveDefaultLoadingScreen()
else
	warn("[First] " .. tostring(problem)) -- Title tries again and removes Roblox's screen itself
end
