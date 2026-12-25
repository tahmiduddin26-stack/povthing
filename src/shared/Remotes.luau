--!strict
-- All network messages. The server creates them once with Remotes.init(), clients wait for them.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local EVENTS = {
	-- server -> client
	"RunEvent", -- (name, data): everything that happens in a run that is not an enemy position
	"Spawns", -- (buffer): new enemies, see Protocol
	"Kills", -- (buffer): dead enemies and what they drop, see Protocol
	"Profile", -- (profile): the player's whole save after a change
	"Toast", -- (text, kind): "good", "bad" or "info"
	"HubSwing", -- hub anchors, both ways. client -> server (anchor id, 0 = let go), server -> everybody else in the hub (player, id)
	"HubEvent", -- (name, data): lobby pads, gifts ready, server boosts
	-- client -> server
	"Hits", -- (buffer): enemies this player's weapons touched, see Protocol
	"Pickups", -- (buffer): gem ids walked over, see Protocol
	"RunAction", -- (name, data): Slam, Ult, PickCard, Reroll, Revive, Leave, Loaded
}
local UNRELIABLE = {
	"RunFx", -- server -> client (name, data): run events that are only for looks
	"Snapshot", -- server -> client (buffer): enemy positions, see Protocol
	"Move", -- parkour. client -> server (clip id, heading 0..255), server -> team mates (player, id, heading), see shared/Moves
}
local FUNCTIONS = {
	"HubAction", -- (name, data) -> (ok, message or data): buying, equipping, claiming, starting levels
}

local Remotes = {}
local folder: Folder? = nil

function Remotes.init()
	assert(RunService:IsServer(), "only the server creates remotes")
	local f = Instance.new("Folder")
	f.Name = "Remotes"
	for _, name in EVENTS do
		local e = Instance.new("RemoteEvent")
		e.Name = name
		e.Parent = f
	end
	for _, name in UNRELIABLE do
		local e = Instance.new("UnreliableRemoteEvent")
		e.Name = name
		e.Parent = f
	end
	for _, name in FUNCTIONS do
		local e = Instance.new("RemoteFunction")
		e.Name = name
		e.Parent = f
	end
	f.Parent = ReplicatedStorage
	folder = f
end

local function get(name: string): Instance
	local f = folder or ReplicatedStorage:WaitForChild("Remotes") :: Folder
	folder = f
	return f:WaitForChild(name)
end

function Remotes.event(name: string): RemoteEvent
	return get(name) :: RemoteEvent
end

function Remotes.func(name: string): RemoteFunction
	return get(name) :: RemoteFunction
end

return Remotes
