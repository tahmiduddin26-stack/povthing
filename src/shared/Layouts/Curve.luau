--!strict
-- The bent line of a glass tube: out of one mouth, up over everything, down into the other. Shared by layouts, looks and the ride.

type Line = { a: Vector3, b: Vector3, height: number } -- height = how far the bend pulls upwards

local Curve = {}

local LEAN = 0.3 -- how long the tube goes on in the direction of its mouth, as a share of the whole way

local function corners(f: Line): (Vector3, Vector3)
	local way = Vector3.new(f.b.X - f.a.X, 0, f.b.Z - f.a.Z) * LEAN
	local up = Vector3.new(0, f.height, 0)
	return f.a + way + up, f.b - way + up
end

-- the point at a share of the way, 0 = a, 1 = b
function Curve.at(f: Line, k: number): Vector3
	local c, d = corners(f)
	local n = 1 - k
	return f.a * (n * n * n) + c * (3 * n * n * k) + d * (3 * n * k * k) + f.b * (k * k * k)
end

-- the direction there. Its length = studs per whole share
function Curve.slope(f: Line, k: number): Vector3
	local c, d = corners(f)
	local n = 1 - k
	return (c - f.a) * (3 * n * n) + (d - c) * (6 * n * k) + (f.b - d) * (3 * k * k)
end

return Curve
