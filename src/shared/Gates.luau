--!strict
-- The gate between two sectors: every planet has its own, with its own way in, ride, tunnel and way out. Models: assets/blender/GATES.md,
-- where the mouth is and how the moving part opens: GateFacts (written by tools/gen_gates.py). client/Game/Gates shows it, client/SectorTrip plays it.

local GateFacts = require(script.Parent.GateFacts)

export type Way = "gulp" | "step" | "bounce" | "dive" | "run" | "whirl" | "slide" | "press" | "fuse" | "sink" | "beam"
export type Path = "drop" | "twist" | "waves" | "warp" | "bends" | "bumps"
export type Exit = "spit" | "hatch" | "drift" | "fountain" | "surf" | "pop" | "unfold" | "beam"
export type Show = {
	enter: Way,
	path: Path,
	sides: number, -- of the tunnel: 4 = a square shaft, 8 = round
	turn: number, -- degrees from ring to ring
	gap: number, -- every so many rings one is missing, 0 = a closed tube
	leave: Exit,
	pose: "sit" | "stand" | "hang", -- on the ride
	a: Color3, -- the tunnel's two colours
	b: Color3,
	glow: Color3, -- light and splashes
	call: string,
}
export type Facts = GateFacts.Facts

local Gates = {}
Gates.shows = {} :: { [string]: Show }

local function gate(id: string, call: string, enter: Way, ride: { any }, leave: Exit, colors: { string })
	Gates.shows[id] = {
		call = call,
		enter = enter,
		pose = ride[1],
		path = ride[2],
		sides = ride[3],
		turn = ride[4],
		gap = ride[5],
		leave = leave,
		a = Color3.fromHex(colors[1]),
		b = Color3.fromHex(colors[2]),
		glow = Color3.fromHex(colors[3]),
	}
end

--   planet      what to do                    way in    pose     path     sides turn gap   way out     tunnel colours, glow
gate("Gardens", "HOP INTO THE STONE POT!", "gulp", { "stand", "drop", 8, 0, 0 }, "spit", { "8E949E", "5A6068", "FFC46A" })
gate("Sands", "STEP INTO THE TOMB!", "step", { "sit", "bends", 4, 0, 0 }, "hatch", { "E0A64A", "B8742E", "2FD6E8" })
gate("Shroom", "BOUNCE INTO THE SHROOM!", "bounce", { "hang", "waves", 6, 10, 3 }, "drift", { "C86BFF", "7A3FC0", "FFE14A" })
gate("Docks", "DIVE INTO THE ICE HOLE!", "dive", { "stand", "bumps", 8, 0, 0 }, "fountain", { "8FE3FF", "4C9CE0", "FFFFFF" })
gate("Candy", "JUMP INTO THE GUMBALLS!", "whirl", { "sit", "twist", 8, 15, 0 }, "pop", { "FF9BC8", "FFF0F6", "4FD8FF" })
gate("Neon", "CATCH THE LAST TRAIN!", "run", { "stand", "warp", 4, 0, 2 }, "surf", { "FF4FD8", "3A2E8C", "3CF0FF" })
gate("Honey", "INTO THE HIVE!", "press", { "sit", "drop", 6, 0, 0 }, "spit", { "FFB52E", "D9780F", "FFF0A0" })
gate("Hollow", "INTO THE PUMPKIN!", "gulp", { "sit", "bends", 6, -12, 4 }, "hatch", { "6A44B8", "35245E", "FF9A2E" })
gate("Lagoon", "JUMP INTO THE CLAM!", "gulp", { "sit", "waves", 8, 6, 0 }, "fountain", { "36E0C8", "1FA0B8", "FFF3C0" })
gate("Diner", "DIVE INTO THE SODA!", "dive", { "sit", "twist", 8, 0, 3 }, "pop", { "E8402F", "FFF3DC", "FFC83D" })
gate("Bone", "SLIDE INTO THE JAWS!", "slide", { "sit", "bumps", 6, 0, 2 }, "spit", { "E8D8B0", "8C5A44", "FF6A4A" })
gate("Glacier", "WALK THROUGH THE MIRROR!", "press", { "sit", "drop", 4, 11, 0 }, "unfold", { "BFEFFF", "4C8CC8", "FFFFFF" })
gate("Molten", "INTO THE VOLCANO!", "dive", { "stand", "bends", 8, 0, 4 }, "fountain", { "FF7A2E", "5A2028", "FFE14A" })
gate("Cocoa", "INTO THE HOT COCOA!", "whirl", { "sit", "waves", 8, 20, 0 }, "fountain", { "8A4A26", "5A2C16", "FFF0DC" })
gate("Arcade", "JUMP INTO THE GAME!", "press", { "sit", "warp", 4, 45, 2 }, "unfold", { "4FE0FF", "2C2C68", "FF4F8A" })
gate("Reef", "THE WHALE GIVES YOU A LIFT!", "slide", { "stand", "waves", 6, 0, 0 }, "pop", { "FF8FA0", "C04C78", "8FF0FF" })
gate("Picnic", "HOP INTO THE BASKET!", "bounce", { "stand", "bumps", 4, 0, 0 }, "hatch", { "FF6B5A", "FFF8EC", "8AE05A" })
gate("Swamp", "INTO THE CAULDRON!", "sink", { "sit", "twist", 6, 8, 3 }, "pop", { "9BE04A", "34503A", "C07AFF" })
gate("Wreck", "CLIMB INTO THE CANNON!", "fuse", { "sit", "waves", 4, 0, 3 }, "spit", { "B8743C", "5E4630", "7FE0FF" })
gate("Sundae", "DOWN THE WAFFLE CONE!", "whirl", { "sit", "bends", 8, 0, 0 }, "surf", { "FFC8E0", "D98A5A", "FFFFFF" })
gate("Forge", "INTO THE FURNACE!", "run", { "sit", "drop", 4, 0, 3 }, "surf", { "FF4A3C", "38283C", "FFC23A" })
gate("Sunken", "INTO THE TEMPLE WELL!", "sink", { "sit", "twist", 8, -10, 4 }, "fountain", { "3CA0FF", "285C94", "FFE9A0" })
gate("Jungle", "LET THE POD TAKE YOU!", "beam", { "hang", "bends", 6, 14, 3 }, "drift", { "3CE08C", "1E6A58", "FF7AE0" })
gate("Station", "THROUGH THE AIRLOCK!", "run", { "sit", "warp", 6, 0, 3 }, "hatch", { "DDE2FF", "5A6494", "FFC23A" })
gate("Cosmos", "INTO THE WORMHOLE!", "beam", { "stand", "twist", 6, 24, 2 }, "beam", { "7A4DFF", "2A1A5E", "7CF23F" })
gate("Carnival", "BE THE CANNONBALL!", "fuse", { "sit", "bumps", 8, 0, 2 }, "pop", { "FF5C8A", "FFF0D0", "27D3C3" })
gate("Teapot", "TIME FOR A DIP!", "sink", { "sit", "bends", 8, 9, 0 }, "spit", { "D07A2A", "F0B060", "FF9BB5" })
gate("Lab", "INTO THE TELEPORTER!", "beam", { "stand", "warp", 8, 0, 2 }, "unfold", { "8EF03A", "7A4DFF", "FFFFFF" })
gate("Topsy", "THROUGH THE WRONG DOOR!", "press", { "hang", "twist", 4, 18, 3 }, "drift", { "FF8A6A", "26233F", "FFD23F" })
gate("Music", "DOWN THE HORN!", "whirl", { "stand", "waves", 8, 0, 3 }, "surf", { "F2B632", "2F4FD0", "FF5C6A" })

function Gates.show(id: string): Show
	return Gates.shows[id] or Gates.shows.Gardens
end

function Gates.facts(id: string): Facts
	return GateFacts.list[id] or GateFacts.plain
end

return Gates
