--!strict
-- Client start: waits for the shared code and the meshes, then switches every module on.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

ReplicatedStorage:WaitForChild("Shared")
ReplicatedStorage:WaitForChild("Remotes")

local State = require(script.State)
State.init()

-- one broken module must never take the game down with it
local function boot(name: string)
	local module = script:FindFirstChild(name)
	if not module then
		return
	end
	local ok, problem = pcall(function()
		(require(module) :: any).init()
	end)
	if not ok then
		warn(`[Client] {name} failed: {problem}`)
	end
end

for _, name in
	{
		"UI",
		"TitleCast",
		"Title",
		"ScreenChoice",
		"Input",
		"Cursor",
		"Vfx",
		"Ults",
		"Moments",
		"Sound",
		"Outfit",
		"Outline",
		"NameTags",
		"Trails",
		"KillFx",
		"Flight",
		"SectorTrip",
		"Intro",
		"Game",
		"Joining",
		"Frenzy",
		"Rare",
		"Hud",
		"FrenzyHud",
		"PowerHud",
		"Coach",
		"Cards",
		"Results",
		"Reveal",
		"Menus",
		"HubHud",
		"Hub",
		"HubSwing",
		"HubRail",
		"FxPreview",
	}
do
	boot(name)
end
