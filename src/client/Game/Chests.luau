--!strict
-- The treasure on top of the rocks on this screen. The server (server/Chests) says when one opens: RunEvent "Chest".

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Models = require(ReplicatedStorage.Shared.Models)
local Rigs = require(ReplicatedStorage.Shared.Rigs)
local Bus = require(script.Parent.Parent.Bus)
local UI = require(script.Parent.Parent.UI)
local Vfx = require(script.Parent.Parent.Vfx)
local ArenaView = require(script.Parent.ArenaView)

type Chest = { at: Vector3, model: Model, open: number? }

local CHEST = "LootChestGold"
local SCALE = 1.7
local LID = Rigs.models[CHEST].pieces.Head
local GOLD = Color3.fromHex("FFD23F")
local OPEN_TIME, STAY = 0.25, 1.6
local GLINT = 1.4 -- seconds between two sparkles, so it is seen from below

local Chests = {}
local list: { [number]: Chest } = {}
local folder: Folder? = nil
local glintAt = 0

function Chests.clear()
	table.clear(list)
	if folder then
		folder:Destroy()
		folder = nil
	end
end

-- after the arena stands
function Chests.start()
	Chests.clear()
	local layout = ArenaView.layout
	if not layout then
		return
	end
	local f = Instance.new("Folder")
	f.Name = "Chests"
	f.Parent = workspace
	folder = f
	glintAt = 0
	for id, spot in layout.chests do
		local at = ArenaView.origin + spot
		local model = Models.build(CHEST, SCALE)
		model:PivotTo(CFrame.new(at))
		model.Parent = f
		list[id] = { at = at, model = model, open = nil }
	end
end

function Chests.heard(d: any)
	local chest = list[d.id]
	if not chest then
		return
	elseif d.quiet then -- it was open before I came
		chest.model:Destroy()
		list[d.id] = nil
		return
	end
	chest.open = 0
	Vfx.explosion(chest.at + Vector3.new(0, 2, 0), 9, GOLD)
	Bus.fire("LairClear", chest.at)
	UI.toast(`TREASURE! +{d.coins} COINS`, "good")
end

function Chests.step(dt: number)
	glintAt -= dt
	local glint = glintAt <= 0
	if glint then
		glintAt = GLINT
	end
	for id, chest in list do
		local since = chest.open
		if not since then
			if glint then
				Vfx.emit("Stars", chest.at + Vector3.new(0, 3, 0), GOLD, 2, 4)
			end
			continue
		end
		since += dt
		chest.open = since
		local lid = chest.model:FindFirstChild("Head") :: BasePart?
		if lid then
			local hinge = LID.joint * SCALE
			local k = math.min(since / OPEN_TIME, 1)
			lid.CFrame = chest.model:GetPivot() * CFrame.new(hinge) * CFrame.Angles(math.rad(105) * k, 0, 0) * CFrame.new(LID.center * SCALE - hinge)
		end
		if since > STAY then
			Vfx.ring(chest.at, 6, GOLD, 0.3)
			chest.model:Destroy()
			list[id] = nil
		end
	end
end

return Chests
