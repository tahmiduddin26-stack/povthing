--!strict
-- The shapes big effects are built from: parts borrowed from a pool, moved by simple orders ("be there, this big, in 0.1 s").
-- A Set belongs to one effect. Closing it hands every piece back, whatever was still moving. Vfx steps this once per frame.
-- When the pool is empty take() returns nil. All orders accept nil, so an effect simply gets fewer pieces.
-- Besides plain parts there are the meshes of client/FxKit (they stand on their point, plain parts have it in the middle) and "Sheet",
-- a flat picture that plays a 4x4 flipbook once. Guns and abilities open "small" sets: they only get what the big effects can spare.
-- What has not been loaded yet is replaced by a plain part of the same size.

local FxKit = require(script.Parent.FxKit)

local Pieces = {}

export type Plain = "Block" | "Blob" | "Disc" | "Flat" | "Sheet"
export type Kit =
	"Crown"
	| "Pillar"
	| "Shock"
	| "Crack"
	| "Slash"
	| "Ribbon"
	| "Ice"
	| "Rock"
	| "Shard"
	| "Meteor"
	| "Fork"
	| "Funnel"
	| "KingCrown"
	| "Bell"
	| "Ghost"
	| "Disco"
export type Kind = Plain | Kit
export type Ease = "out" | "in" | "both" | "line" | "back"
type Move = {
	at: number,
	time: number,
	ease: Ease,
	cf: CFrame,
	size: Vector3,
	clear: number,
	color: Color3,
	begun: boolean,
	cf0: CFrame,
	size0: Vector3,
	clear0: number,
	color0: Color3,
}
export type Piece = {
	kind: Kind,
	part: BasePart,
	decal: Decal?,
	sheet: Texture?, -- the decal of a Sheet: shows one of 16 pictures
	skin: Instance?, -- light and shade of a mesh
	seat: Vector3, -- where the middle is above the point it stands on, in parts of its size
	frame: number, -- of a Sheet: 0 to 15
	plays: number, -- seconds for all 16
	begins: number,
	cf: CFrame, -- seen from the middle of its set
	size: Vector3, -- width, height, depth. Discs too: they lie flat
	clear: number,
	color: Color3,
	spin: number, -- radians a second around itself
	orbit: number, -- around the middle of the set
	turned: number,
	orbited: number,
	high: boolean, -- true = follows the hero's feet, false = stays on the floor below
	fresh: boolean,
	drawn: Vector3, -- the size its part has. Writing it again would cost as much as a new one
	moves: { Move },
}
export type Set = { floor: Vector3, feet: Vector3, list: { Piece }, moved: boolean, open: boolean, small: boolean, ends: number? }
export type Look = {
	clear: number?,
	high: boolean?,
	texture: string?,
	dull: boolean?,
	spin: number?,
	orbit: number?,
	bare: boolean?,
	plays: number?,
	wait: number?,
}
-- bare: a mesh without light and shade, in one flat colour. plays: seconds a Sheet needs for its pictures, wait: seconds before it starts

local MOST: { [string]: number } = { Block = 120, Blob = 110, Disc = 40, Flat = 30, Sheet = 12 }
local EXTRA: { [string]: number } = { Block = 0, Blob = 60, Disc = 10, Flat = 50, Sheet = 6 } -- only for small sets
local PARKED = CFrame.new(0, 9000, 0)
local UPRIGHT = CFrame.Angles(0, 0, math.rad(90)) -- cylinders lie on their side by default
local TINY = Vector3.one * 0.05

local parent: Instance? = nil
local free: { [string]: { Piece } } = { Block = {}, Blob = {}, Disc = {}, Flat = {}, Sheet = {} }
local made: { [string]: number } = { Block = 0, Blob = 0, Disc = 0, Flat = 0, Sheet = 0 }
local sets: { Set } = {}
local clock = 0
local inUse = 0

local function wrap(kind: Kind, part: BasePart, decal: Decal?): Piece
	part.CFrame = PARKED
	part.Parent = parent
	made[kind] += 1
	return {
		kind = kind,
		part = part,
		decal = decal,
		sheet = if kind == "Sheet" then decal :: any else nil,
		skin = part:FindFirstChild("Skin"),
		seat = Vector3.zero,
		frame = -1,
		plays = 0,
		begins = 0,
		cf = CFrame.identity,
		size = TINY,
		clear = 0,
		color = Color3.new(),
		spin = 0,
		orbit = 0,
		turned = 0,
		orbited = 0,
		high = false,
		fresh = true,
		drawn = Vector3.zero,
		moves = {},
	}
end

local function newPiece(kind: Kind): Piece?
	if MOST[kind] == nil then
		local mesh = FxKit.part(kind)
		return if mesh then wrap(kind, mesh) else nil
	end
	local p = Instance.new("Part")
	p.Name = kind
	p.Anchored = true
	p.CanCollide, p.CanQuery, p.CanTouch, p.CastShadow = false, false, false, false
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.Shape = if kind == "Disc" then Enum.PartType.Cylinder else Enum.PartType.Block
	p.Size = TINY
	local decal: Decal? = nil
	if kind == "Blob" then
		local mesh = Instance.new("SpecialMesh") -- a ball that may be long or flat
		mesh.MeshType = Enum.MeshType.Sphere
		mesh.Parent = p
	elseif kind == "Flat" or kind == "Sheet" then
		p.Transparency = 1
		local d: Decal = if kind == "Sheet" then Instance.new("Texture") else Instance.new("Decal")
		d.Face = Enum.NormalId.Top
		d.Parent = p
		decal = d
	end
	return wrap(kind, p, decal)
end

-- makes `share` of every pool ahead of time, the rest only if it is ever needed
function Pieces.init(folder: Instance, share: number)
	parent = folder
	for kind, most in MOST do
		for i = 1, math.ceil(most * share) do
			local piece = newPiece(kind :: any)
			if piece then
				table.insert(free[kind], piece)
			end
			if i % 25 == 0 then
				task.wait()
			end
		end
	end
end

-- small: a gun or an ability. ends: closes itself after so many seconds
function Pieces.open(floor: Vector3, feet: Vector3, small: boolean?, ends: number?): Set
	local set: Set = {
		floor = floor,
		feet = feet,
		list = {},
		moved = false,
		open = true,
		small = small == true,
		ends = if ends then clock + ends else nil,
	}
	table.insert(sets, set)
	return set
end

-- the whole effect moves with the hero
function Pieces.follow(set: Set, floor: Vector3, feet: Vector3)
	set.floor, set.feet, set.moved = floor, feet, true
end

local function giveBack(piece: Piece)
	piece.part.CFrame = PARKED
	table.clear(piece.moves)
	table.insert(free[piece.kind], piece)
	inUse -= 1
end

function Pieces.close(set: Set)
	if not set.open then
		return
	end
	set.open = false
	for _, piece in set.list do
		giveBack(piece)
	end
	table.clear(set.list)
	local i = table.find(sets, set)
	if i then
		table.remove(sets, i)
	end
end

-- one that lies idle, or a new one while there may be more
local function borrow(kind: string, small: boolean): Piece?
	if not free[kind] then
		free[kind], made[kind] = {}, 0
	end
	local mesh = FxKit.mesh(kind)
	local big = if mesh then mesh.copies else MOST[kind] or 0
	local most = big + (if mesh then mesh.extra else EXTRA[kind] or 0)
	if small and #free[kind] + most - made[kind] <= big then
		return nil
	end
	local piece = table.remove(free[kind])
	if piece then
		return piece
	end
	if not parent or made[kind] >= most then
		return nil
	end
	return newPiece(kind :: any)
end

function Pieces.take(set: Set, kind: Kind, color: Color3, at: CFrame, size: Vector3, look: Look?): Piece?
	if not set.open then
		return nil
	end
	if typeof(color) ~= "Color3" then -- one bad piece must not stop all the others
		warn(`[Pieces] {kind} without a colour: {debug.traceback()}`)
		color = Color3.new(1, 1, 1)
	end
	local l = look or {} :: Look
	local mesh = FxKit.mesh(kind)
	local wanted: string, picture = kind, l.texture
	if mesh and not mesh.source then
		wanted, picture = mesh.spare, mesh.picture
	elseif kind == "Sheet" and not FxKit.ready(l.texture or "") then
		return nil -- one picture of sixteen would look broken, and the shapes around it are enough
	end
	local piece = borrow(wanted, set.small)
	if not piece then
		return nil
	end
	local p = piece :: Piece
	p.seat = if mesh and wanted ~= "Flat" then mesh.seat else Vector3.zero
	p.cf, p.size, p.color, p.clear = at, size, color, l.clear or 0
	p.spin, p.orbit, p.turned, p.orbited = l.spin or 0, l.orbit or 0, 0, 0
	p.high, p.fresh = l.high == true, true
	p.frame, p.plays, p.begins = -1, l.plays or 0.6, clock + (l.wait or 0)
	if p.decal then
		p.decal.Texture = picture or ""
	else
		p.part.Material = if l.dull then Enum.Material.SmoothPlastic else Enum.Material.Neon
	end
	if p.skin then
		p.skin.Parent = if l.bare then nil else p.part
	end
	inUse += 1
	table.insert(set.list, p)
	return p
end

-- Moves, grows, fades or recolours a piece. What is left out stays as the order before it wanted it.
-- `wait` = seconds until it starts. Orders of one piece must be given in the order they start.
function Pieces.go(piece: Piece?, time: number, cf: CFrame?, size: Vector3?, ease: Ease?, clear: number?, wait: number?, color: Color3?)
	if not piece then
		return
	end
	local before = piece.moves[#piece.moves]
	local from: any = before or piece
	table.insert(piece.moves, {
		at = clock + (wait or 0),
		time = math.max(time, 0.001),
		ease = ease or "out",
		cf = cf or from.cf,
		size = size or from.size,
		clear = clear or from.clear,
		color = color or from.color,
		begun = false,
		cf0 = piece.cf,
		size0 = piece.size,
		clear0 = piece.clear,
		color0 = piece.color,
	})
end

local function eased(ease: Ease, t: number): number
	if ease == "out" then
		return 1 - (1 - t) ^ 4
	elseif ease == "in" then
		return t * t
	elseif ease == "both" then
		return t * t * (3 - 2 * t)
	elseif ease == "back" then
		local u = t - 1
		return 1 + 2.7 * u * u * u + 1.7 * u * u
	end
	return t
end

-- returns whether anything about it changed
local function advance(piece: Piece): boolean
	local moves = piece.moves
	while moves[2] and clock >= moves[2].at do
		table.remove(moves, 1)
	end
	local m = moves[1]
	if not m or clock < m.at then
		return false
	end
	if not m.begun then
		m.begun = true
		m.cf0, m.size0, m.clear0, m.color0 = piece.cf, piece.size, piece.clear, piece.color
	end
	local t = math.min((clock - m.at) / m.time, 1)
	local k = eased(m.ease, t)
	piece.cf = m.cf0:Lerp(m.cf, k)
	piece.size = m.size0:Lerp(m.size, k):Max(TINY)
	-- fades start late, so a ring is still bright when it reaches its full size
	piece.clear = math.clamp(m.clear0 + (m.clear - m.clear0) * (if m.clear > m.clear0 then t * t else k), 0, 1)
	piece.color = m.color0:Lerp(m.color, math.clamp(k, 0, 1))
	if t >= 1 then
		table.remove(moves, 1)
	end
	return true
end

local function show(piece: Piece, origin: Vector3)
	local part = piece.part
	local frame = piece.cf
	if piece.turned ~= 0 then
		frame *= CFrame.Angles(0, piece.turned, 0)
	end
	if piece.orbited ~= 0 then
		frame = CFrame.Angles(0, piece.orbited, 0) * frame
	end
	frame += origin
	local s = piece.size
	if piece.seat ~= Vector3.zero then
		frame *= CFrame.new(piece.seat * s)
	end
	-- a piece shrunk to nothing is out of sight, so it costs no drawing
	if piece.clear >= 0.995 or (piece.sheet and (piece.frame < 0 or piece.frame > 15)) or s.X <= 0.051 or s.Z <= 0.051 then
		part.CFrame = PARKED
		return
	end
	local lies = piece.kind == "Disc"
	if piece.drawn ~= s then
		piece.drawn = s
		part.Size = if lies then Vector3.new(s.Y, s.X, s.Z) else s
	end
	part.CFrame = if lies then frame * UPRIGHT else frame
	local sheet = piece.sheet
	if sheet then
		sheet.StudsPerTileU, sheet.StudsPerTileV = s.X * 4, s.Z * 4
		sheet.OffsetStudsU, sheet.OffsetStudsV = s.X * (piece.frame % 4), s.Z * (piece.frame // 4)
	end
end

-- the next picture of a Sheet. Before it starts and after the last one there is nothing to see
local function turnPage(piece: Piece): boolean
	local frame = math.floor((clock - piece.begins) / piece.plays * 16)
	if frame == piece.frame then
		return false
	end
	piece.frame = math.clamp(frame, -1, 16)
	return true
end

local function paint(piece: Piece)
	local decal = piece.decal
	if decal then
		decal.Color3, decal.Transparency = piece.color, piece.clear
	else
		piece.part.Color, piece.part.Transparency = piece.color, piece.clear
	end
end

function Pieces.step(dt: number)
	clock += dt
	for _, set in sets do
		for _, piece in set.list do
			local changed = advance(piece)
			if piece.sheet and turnPage(piece) then
				changed = true
			end
			if piece.spin ~= 0 then
				piece.turned += piece.spin * dt
			end
			if piece.orbit ~= 0 then
				piece.orbited += piece.orbit * dt
			end
			if changed or piece.fresh then
				paint(piece)
			end
			if changed or piece.fresh or set.moved or piece.spin ~= 0 or piece.orbit ~= 0 then
				show(piece, if piece.high then set.feet else set.floor)
			end
			piece.fresh = false
		end
		set.moved = false
	end
	for i = #sets, 1, -1 do
		local ends = sets[i].ends
		if ends and clock >= ends then
			Pieces.close(sets[i])
		end
	end
end

-- the size of a kit mesh `wide` studs across, and `tall` high if it should not keep its shape
Pieces.sized = FxKit.size

-- for tests: pieces lent out, and effects that still hold some
function Pieces.lent(): (number, number)
	return inUse, #sets
end

return Pieces
