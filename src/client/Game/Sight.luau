--!strict
--!native
-- What the camera can see: monsters and gems outside of the picture cost less. look() once a frame, then sees() for each thing.
-- The camera moves after the monsters do, so this is the picture of the frame before: ask with a few studs to spare.

local Sight = {}

local eyeX, eyeY, eyeZ = 0, 0, 0
local rightX, rightY, rightZ = 1, 0, 0
local upX, upY, upZ = 0, 1, 0
local lookX, lookY, lookZ = 0, 0, -1
local tanX, tanY = 1, 1 -- how fast the picture widens with the distance
local slantX, slantY = 1, 1 -- a ball reaches over the slanted border by this much of its radius
local known = false

function Sight.look()
	local camera = workspace.CurrentCamera
	known = camera ~= nil and camera.ViewportSize.Y > 1
	if not camera or not known then
		return
	end
	local frame, size = camera.CFrame, camera.ViewportSize
	local at, right, up, look = frame.Position, frame.RightVector, frame.UpVector, frame.LookVector
	eyeX, eyeY, eyeZ = at.X, at.Y, at.Z
	rightX, rightY, rightZ = right.X, right.Y, right.Z
	upX, upY, upZ = up.X, up.Y, up.Z
	lookX, lookY, lookZ = look.X, look.Y, look.Z
	tanY = math.tan(math.rad(camera.FieldOfView) / 2)
	tanX = tanY * size.X / size.Y
	slantX, slantY = math.sqrt(1 + tanX * tanX), math.sqrt(1 + tanY * tanY)
end

-- could a ball at this place in the world be in the picture?
function Sight.sees(x: number, y: number, z: number, radius: number): boolean
	if not known then
		return true
	end
	local dx, dy, dz = x - eyeX, y - eyeY, z - eyeZ
	local far = dx * lookX + dy * lookY + dz * lookZ
	return far > -radius
		and math.abs(dx * rightX + dy * rightY + dz * rightZ) < far * tanX + radius * slantX
		and math.abs(dx * upX + dy * upY + dz * upZ) < far * tanY + radius * slantY
end

return Sight
