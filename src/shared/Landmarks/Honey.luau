--!strict
-- Standing tops of LandmarkHoney (burst beehive with a stair of wax cells), measured on the mesh by assets/blender/check_landmarks_a.py
return {
	steps = {
		{ x = 0, z = -13.22, top = 5.06, half = 3.5, halfZ = 3.5 },
		{ x = 17.3, z = -3.8, top = 6.03, half = 3.5, halfZ = 3.5 },
		{ x = -8.58, z = -8.27, top = 8.06, half = 3.5, halfZ = 3.5 },
		{ x = 8.58, z = -8.27, top = 10.06, half = 3.5, halfZ = 3.5 },
		{ x = 0, z = -3.31, top = 13.06, half = 3.5, halfZ = 3.5 },
		{ x = -17.6, z = -4.5, top = 14.03, half = 3.5, halfZ = 3.5 },
		{ x = 8.58, z = 1.64, top = 17.56, half = 3.5, halfZ = 3.5 },
		{ x = -8.58, z = 1.64, top = 20.06, half = 3.5, halfZ = 3.5 },
		{ x = 0, z = 6.6, top = 24.06, half = 3.5, halfZ = 3.5 },
	},
	blocks = {
		{ x = 0, z = 16.6, bottom = 0, top = 15.8, half = 4, halfZ = 3.6 },
		{ x = 12, z = 10.8, bottom = 0, top = 11, half = 1.4, halfZ = 1.8 },
		{ x = -12, z = 10.8, bottom = 0, top = 11, half = 1.4, halfZ = 1.8 },
		{ x = 12.9, z = -3.3, bottom = 0, top = 6, half = 0.9, halfZ = 1.5 }, -- cracks between the cells and the hives on both sides
		{ x = -13.1, z = -3.3, bottom = 0, top = 8, half = 1.1, halfZ = 1.5 },
	},
}
