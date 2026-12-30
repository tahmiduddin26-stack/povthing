--!strict
-- The very first thing a joining player sees: runs before anything else has arrived and takes the place of Roblox's own loading screen.
-- It only puts up the picture (Backdrop). client/Title takes the same picture over: progress, monsters, the way in.

local ReplicatedFirst = game:GetService("ReplicatedFirst")

-- phones and tablets too: always landscape
task.spawn(function()
	(require(script.Screen) :: any).lock()
end)

local ok, problem = pcall(function()
	(require(script.Backdrop) :: any).start()
end)
if ok then
	ReplicatedFirst:RemoveDefaultLoadingScreen()
else
	warn("[First] " .. tostring(problem)) -- Title tries again and removes Roblox's screen itself
end
