# Layouts, parkour, climbing: the shared contract
Goal (user): planets must not feel like one layout with new paint. New platforms, new parkour, new structures, crazier. The player does all parkour moves AUTOMATICALLY while running and jumping (kids, phones: no new buttons). If you stay up high, monsters pile up on each other and climb to you, like World War Z.

## Data (src/shared/Arena.luau). Positions are relative to the arena centre, floor y = 0
`Arena.make(seed, planet)`; `planet` = index in Worlds.list. Client and server get the same result. Layout has:
- `platforms`: as today plus kinds `Slab` (big rectangle), `Lift` (goes up and down), `Orbit` (circles a centre), `Solid` (step of the landmark: no model of its own, never sinks, hold 0).
- `Arena.place(p, clock) -> x, y, z`: where a platform is now (x, z = centre, y = extra height for Lift). Use this, not Arena.offset, in new code. Standing height = p.top + y - drop.
- `features`: { id, kind, a: Vector3, b: Vector3, half: number, height: number }
  - `Zip` cable from a (high) to b (low). `Rail` grind rail a to b, both ways, top of the rail. `Bar` swing bar, a and b are its ends.
  - `Wall` upright slab, bottom edge a to b, `height` tall, 2 thick, solid: wall-run along it, wall-jump off it. `Net` same shape, you climb straight up it.
  - `Fan` updraft at a, radius half, `height` tall. `Ring` hoop at a, shoots you towards b. `Ramp` slope from a (low) to b (high), half wide, solid.
- `landmark`: { model = "Landmark<Id>", x, z, turn }? one huge climbable centrepiece per planet, about 44 x 44 and up to 26 high. `src/shared/Landmarks/<Id>.luau` returns { steps = { { x, z, top, half, halfZ } } }: its flat standing tops at turn 0. Missing model or file = no landmark.
Jump reach: single jump 10 high, double about 17, ground speed 25/s. Every route must be doable without any special move, features are the fast fun way.

## Models
Set `parkour` (assets/blender): ParkZipPost, ParkZipHandle, ParkRailPost, ParkRail (16 long on X, tileable), ParkBar, ParkWall (16 long x 14 high, tileable), ParkNet (8 x 12, tileable), ParkFan, ParkRing, ParkRamp (12 wide, 16 long, 8 high), ParkSlab (22 x 12 top), ParkLift, ParkOrbit. Neutral light textures, the game tints them with the planet's colours. Until they exist use plain Parts.

Set `parkour`, finished sizes in studs (X, up, Z in Roblox). Origin of every model = middle of its footprint at up = 0. "Front" = -Z: models point and carry you to -Z, so `CFrame.lookAt(a, b)` aims them. All colours are near white with dark arrows: tint with `MeshPart.Color`. One piece `Body`, unless noted.
| Model | Size | Use |
|---|---|---|
| ParkZipPost | 4.4, 10, 4.4 | cable runs along Z over the wheel at up 9.9 (axle 8.7); fork arrows point to -Z |
| ParkZipHandle | 4.1, 3.9, 2.6 | cable at up 3, runs along Z; hands on the bar at up 0.35 (bar along X) |
| ParkRailPost | 3.2, 3.5, 3.2 | the rail lies in the cradle at up 3, rail along X |
| ParkRail | 16, 1, 1.8 | along X, tiles on X; feet on up 1.0, so place it 1 under the feature line |
| ParkBar | 10, 1.4, 1.4 | along X, axis at up 0.7; may be stretched on X |
| ParkWall | 16, 14, 2 (skirting 2.3) | along X, tiles on X, both faces alike |
| ParkNet | 8, 12, 1 | flat in X/up, tiles on X and upwards |
| ParkFan | 9.8, 2.2, 9.8 | pieces Body + `Extra` = rotor: spin around the up axis, joint (0, 0.9, 0). Scale to 2 x half |
| ParkRing | 11.8, 12.9, 4.6 | hoop centre at up 6, hole radius 4, shoots to -Z |
| ParkRamp | 12, 8.3, 16 | low edge at +Z, high edge (up 8) at -Z; walk width 10.2 between kerbs 0.3 high; solid down to the floor |
| ParkSlab | 22, 3, 12 | stand at up 3 |
| ParkLift | 12 (13.7 with wheels), 3, same | stand at up 3 |
| ParkOrbit | 12 round, 3 | stand at up 3; arrows run counter-clockwise seen from above |

Set `landmarks_a/_b/_c`: LandmarkGardens and so on for all 25 ids.

## Who owns which file (only small surgical edits elsewhere, re-read a file right before editing it)
- Layouts: shared/Arena.luau, client/Game/ArenaView.luau, new shared/Layouts/*.
- Parkour: client/Game/Movement.luau, new client/Game/Parkour.luau, new shared/AnimData.luau, client/Animator.luau, Outfit.luau.
- Climbing: server/Horde.luau, client/Game/MonsterView.luau, client/Motion.luau, Protocol.luau.
- Hub: HubLayout, HubService, client/Hub.luau, HubHud, Menus/Play, party rules in RunService.
- Flight: client/Flight.luau, CameraRig.
- RunService is shared: touch only the lines you need.

## Working rules
Follow ARCHITECTURE.md (house rules) and keep `bash check.sh` clean. Do NOT press Play, stop Play, or change anything in Studio: the lead playtests. You may run read-only Luau in the Edit datamodel of studio 24d62660-aaf7-4388-87ba-d1bd3d3b757b (povthing) to test pure modules, never touch other Studio windows. Blender only through `py -3 run.py` in assets/blender. Must run well on phones: no per-frame garbage, few raycasts. Text in the UI: no emoji, no em dashes, UPPERCASE and short.
