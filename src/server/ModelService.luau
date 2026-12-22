--!strict
-- Loads every uploaded mesh pack once and leaves clean pieces in ReplicatedStorage.Models.

local InsertService = game:GetService("InsertService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Rigs = require(ReplicatedStorage.Shared.Rigs)

local ModelService = {}

local function loadPack(set: string, id: number): Instance?
	for attempt = 1, 4 do
		local ok, result = pcall(InsertService.LoadAsset, InsertService, id)
		if ok then
			return result
		end
		warn(`[Models] {set} attempt {attempt}: {result}`)
		task.wait(attempt)
	end
	return nil
end

function ModelService.init()
	local folder = Instance.new("Folder")
	folder.Name = "Models"
	folder.Parent = ReplicatedStorage

	local bySet: { [string]: { string } } = {}
	for name, rig in Rigs.models do
		bySet[rig.set] = bySet[rig.set] or {}
		table.insert(bySet[rig.set], name)
	end

	local waiting = 0
	for set, id in Rigs.assets do
		waiting += 1
		task.spawn(function()
			local pack = loadPack(set, id)
			if pack then
				for _, name in bySet[set] do
					for piece, data in Rigs.models[name].pieces do
						local mesh = pack:FindFirstChild(`{name}__{piece}`, true) :: MeshPart?
						if mesh then
							mesh.Anchored = true
							mesh.CanCollide = false
							mesh.CanTouch = false
							mesh.CanQuery = false
							mesh.CastShadow = false
							mesh.Color = Color3.new(1, 1, 1)
							mesh.Material = Enum.Material.SmoothPlastic
							mesh.Size = data.size
							mesh.CFrame = CFrame.identity
							mesh.Parent = folder
						else
							warn(`[Models] {set} has no {name}__{piece}`)
						end
					end
				end
				pack:Destroy()
			end
			waiting -= 1
		end)
	end
	while waiting > 0 do
		task.wait()
	end
	folder:SetAttribute("Ready", true)
end

return ModelService
