--!strict
-- The effects kit made in Blender (assets/blender/fxkit.py and fxbooks.py): 16 meshes of any colour and 8 animated pictures.
-- This module knows what has arrived on this device. Until a mesh or a picture is there, Pieces and Vfx draw something plain instead,
-- so an effect always plays. Loading starts once the loading picture is over, or with the first run, one thing after the other.

local ContentProvider = game:GetService("ContentProvider")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Bus = require(script.Parent.Bus)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Models = require(ReplicatedStorage.Shared.Models)
local Rigs = require(ReplicatedStorage.Shared.Rigs)

local FxKit = {}

-- size = as it was modelled, seat = where its middle is above the point it stands on, in parts of its size
export type Mesh = { model: string, size: Vector3, seat: Vector3, copies: number, extra: number, spare: string, picture: string?, source: MeshPart? }

local T: { [string]: string } = GameConfig.Assets :: any
local BOOKS = { T.FxGoo, T.FxBoom, T.FxPuff, T.FxArc, T.FxFrost, T.FxFire, T.FxImpact, T.FxSwirl }
local PATIENCE = 12 -- seconds after the meshes are there, if no run starts earlier

local meshes: { [string]: Mesh } = {}
local loaded: { [string]: boolean } = {}
local hurry = false

-- copies = the most a big effect may use, extra = that many more so guns and abilities never take them away (Pieces.open, small), spare = the plain part that stands in for it, picture = what lies there if that is a flat one
local function mesh(name: string, copies: number, extra: number, spare: string, picture: string?)
	local rig = Rigs.models[`Fx{name}`]
	if rig then
		local body = rig.pieces.Body
		meshes[name] =
			{ model = `Fx{name}`, size = body.size, seat = body.center / body.size, copies = copies, extra = extra, spare = spare, picture = picture }
	end
end
mesh("Crown", 6, 6, "Flat", T.GooRing)
mesh("Pillar", 8, 8, "Blob")
mesh("Shock", 16, 10, "Flat", T.Shockwave)
mesh("Crack", 16, 6, "Flat", T.Rays)
mesh("Slash", 10, 14, "Blob")
mesh("Ribbon", 6, 0, "Flat", T.Ring)
mesh("Ice", 34, 20, "Blob")
mesh("Rock", 34, 0, "Block")
mesh("Shard", 44, 40, "Blob")
mesh("Meteor", 16, 0, "Blob")
mesh("Fork", 16, 8, "Flat", T.Lightning)
mesh("Funnel", 4, 5, "Flat", T.Rays)
mesh("KingCrown", 3, 6, "Flat", T.Ring)
mesh("Bell", 3, 0, "Blob")
mesh("Ghost", 14, 0, "Blob")
mesh("Disco", 3, 0, "Blob")

function FxKit.mesh(name: string): Mesh?
	return meshes[name]
end

-- a new part of that mesh, or nil while it is not loaded. It shows any Color through its shared skin
function FxKit.part(name: string): MeshPart?
	local entry = meshes[name]
	local source = entry and entry.source
	return if source then source:Clone() else nil
end

-- whether an animated picture has arrived
function FxKit.ready(texture: string): boolean
	return loaded[texture] == true
end

-- the size of a mesh that is `wide` studs across and `tall` high. Without tall it keeps its shape
function FxKit.size(name: string, wide: number, tall: number?): Vector3
	local entry = meshes[name]
	if not entry then
		return Vector3.new(wide, tall or wide, wide)
	end
	local s = entry.size
	local k = wide / math.max(s.X, s.Z)
	return Vector3.new(s.X * k, tall or s.Y * k, s.Z * k)
end

local function fetch(thing: any): boolean
	local good = true
	local ok = pcall(function()
		ContentProvider:PreloadAsync({ thing }, function(_, status)
			good = good and status == Enum.AssetFetchStatus.Success
		end)
	end)
	return ok and good
end

local function loadAll()
	Models.waitReady()
	local began = os.clock()
	while not hurry and os.clock() - began < PATIENCE do
		task.wait(0.25)
	end
	local skin = ReplicatedStorage.Shared:FindFirstChild("FxSkin")
	if skin then
		fetch(skin)
	end
	local folder = ReplicatedStorage:FindFirstChild("Models")
	for name, entry in meshes do
		local found = folder and folder:FindFirstChild(`{entry.model}__Body`)
		if found and found:IsA("MeshPart") and fetch(found) then
			local source = found:Clone()
			source.Name = name
			source.Anchored = true
			source.CanCollide, source.CanQuery, source.CanTouch, source.CastShadow = false, false, false, false
			source.TextureID = ""
			for _, child in source:GetChildren() do
				child:Destroy()
			end
			if skin then
				local own = skin:Clone()
				own.Name = "Skin"
				own.Parent = source
			end
			entry.source = source
		end
	end
	for attempt = 1, 3 do
		local missing = false
		for _, texture in BOOKS do
			if not loaded[texture] then
				local picture = Instance.new("Decal") -- a bare id is reported as failed the first time
				picture.Texture = texture
				loaded[texture] = fetch(picture) or nil
				missing = missing or not loaded[texture]
			end
		end
		if not missing then
			break
		end
		task.wait(5 * attempt)
	end
end

function FxKit.init()
	local function now()
		hurry = true
	end
	Bus.on("RunStart", now)
	Bus.on("Flight", now)
	task.spawn(loadAll)
end

return FxKit
