--!strict
-- Hands out ready-made meshes. The server loads every uploaded pack once (server/ModelService),
-- cleans the pieces and leaves them in ReplicatedStorage.Models as <Model>__<Piece>.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Rigs = require(script.Parent.Rigs)

local Models = {}
local folder: Folder? = nil

local function store(): Folder
	local f = folder or ReplicatedStorage:WaitForChild("Models") :: Folder
	folder = f
	return f
end

-- true once the server has finished loading all packs
function Models.ready(): boolean
	local f = ReplicatedStorage:FindFirstChild("Models")
	return f ~= nil and f:GetAttribute("Ready") == true
end

function Models.waitReady()
	while not Models.ready() do
		task.wait(0.1)
	end
end

-- a fresh clone of one piece, anchored, no collisions, not placed anywhere yet
function Models.piece(model: string, piece: string): MeshPart
	local source = store():WaitForChild(`{model}__{piece}`, 30)
	assert(source, `missing mesh {model}__{piece}`)
	return source:Clone() :: MeshPart
end

-- the whole thing standing at the origin, facing -Z. PivotTo() it wherever you like (pivot = the feet).
function Models.build(name: string, scale: number?): Model
	local rig = Rigs.models[name]
	assert(rig, `no model called {name}`)
	local k = scale or 1
	local model = Instance.new("Model")
	model.Name = name
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.new(0.2, 0.2, 0.2)
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.CanTouch = false
	root.CanQuery = false
	root.CFrame = CFrame.identity
	root.Parent = model
	model.PrimaryPart = root
	for piece, data in rig.pieces do
		local part = Models.piece(name, piece)
		part.Name = piece
		part.Size = data.size * k
		part.CFrame = CFrame.new(data.center * k)
		part.Parent = model
	end
	return model
end

return Models
