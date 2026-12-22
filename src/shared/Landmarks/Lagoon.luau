--!strict
-- Standing tops of LandmarkLagoon (lighthouse with tiki decks and a slide), measured on the mesh by assets/blender/check_landmarks_a.py
return {
	steps = {
		{ x = 1, z = -11.2, top = 6.04, half = 7.4, halfZ = 5 },
		{ x = -14.9, z = 0, top = 12.04, half = 4.3, halfZ = 5.4 },
		{ x = 16.6, z = 1.7, top = 12.63, half = 4.3, halfZ = 4.9 },
		{ x = -12.1, z = 14.9, top = 18.54, half = 4.3, halfZ = 4.5 },
		{ x = 16.7, z = 16.1, top = 19.54, half = 4.1, halfZ = 4.1 },
		{ x = 2.4, z = 9, top = 25.03, half = 4.25, halfZ = 4.25, bottom = 22.4 },
	},
	blocks = {
		{ x = 2.4, z = 9, bottom = 0, top = 17.4, half = 3.8, halfZ = 3.8 },
		{ x = 2.4, z = 9, bottom = 17.4, top = 22.4, half = 2.9, halfZ = 2.9 },
		{ x = 16.6, z = -3.7, bottom = 0, top = 3.6, half = 4, halfZ = 0.7 },
	},
	ramps = {
		{ a = Vector3.new(-15.3, 10.7, -8.6), b = Vector3.new(-15, 11.6, -6.6), half = 1.3 },
		{ a = Vector3.new(-16.6, 8.1, -11.4), b = Vector3.new(-15.3, 10.7, -8.6), half = 1.3 },
		{ a = Vector3.new(-15.6, 4.9, -15), b = Vector3.new(-16.6, 8.1, -11.4), half = 1.3 },
		{ a = Vector3.new(-12.4, 2.5, -17.4), b = Vector3.new(-15.6, 4.9, -15), half = 1.3 },
		{ a = Vector3.new(-8.8, 1.5, -18.4), b = Vector3.new(-12.4, 2.5, -17.4), half = 1.3 },
	},
}
