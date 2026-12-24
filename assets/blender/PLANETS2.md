# Five new planets (26 to 30) and the new parkour gear

Read `BRIEF.md` (work loop, texture, holes), then `PROPS.md` section "World kits" (the 14 models, sizes, flat tops). Same kit, same look, same quality as
`out/glacier_env_sheet.png`, `out/candy_env_sheet.png`, `out/landmarks_c_sheet.png`, `out/globes_sheet.png`: look at those first, and read `glacier_env.py` for a good example of a kit.
The user has said twice that planets start to look alike. A new planet must differ from the other 25 in SHAPES, not only in colours: outlines of caps,
columns, walls and props must be things only this planet has. Go crazy, keep it readable. No emoji, no text, no logos, no characters from films, games or books.
Bright and saturated, chunky, toy-like. Platforms brighter than the ground. Nothing that looks like a monster.

## What each planet artist makes (own files only)
1. `<id>_env.py`: the 14 models, `S = kit.Set("<id>_env")`, prefix `<Id>`. Build, look, fix, then `--pack`.
2. `land_<id>.py`: `from landkit import *`, one `@landmark def Landmark<Id>(m)`. About 44 x 44, up to 26 high, 5 to 7 flat standing tops declared with `step(m, x, y, top, half, half_y)`
   (at least 7 x 7, first one at most 9 high, each next one at most 9 up and 7 across from another, 9 studs of free air above each). Facts file `landmarks_d/<Id>.json` (format in `landmarks_d_check.py`).
   `py -3 run.py land_<id>.py --only Landmark<Id>` then `py -3 run.py landmarks_d_check.py Landmark<Id>` until it says OK; that writes src/shared/Landmarks/<Id>.luau. Do NOT use --pack here.
   Look at how `landmarks_c.py` builds LandmarkForge or LandmarkSundae for the level of detail.
3. `globe_<id>.py`: `from globekit import *`, one `@S.model(tris=2300, res=1024) def Globe<Id>(m)`, `S.run()` last. See GlobeArcade and GlobeGlacier in `globes.py`. The planet should read at once as that place from far away.
   One bare spot of about 24 degrees round, within 50 degrees of the north pole, must stay free of landmarks (the arena lands there). Do NOT use --pack here.
Then `py -3 run.py check_holes.py <id>_env` and fix what it finds.

Every script starts with `import os, sys` and `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))` BEFORE it imports landkit, globekit or kit.
`py -3` may not exist in your shell: use /c/Users/Tahmid/AppData/Local/Programs/Python/Python313/python.exe. Build at most 3 models per command, one command at a time, timeout 600000 ms.

## The planets
| Id, title | Idea | Colours |
|---|---|---|
| Carnival, WILD CARNIVAL | Fairground at night-of-summer: striped tents, ticket booths, carousel poles, popcorn boxes, balloon bunches, prize wheels, light bulbs on every rim. Caps are carousel or drum tops with bulb rims, columns are striped tent poles / stacked circus podiums, wall is bunting between striped posts. Landmark: a big top with climbable podiums, a high-striker tower and a swing-ride roof | Ground burgundy 8C2F4A with a calm star-ring carpet pattern. Cream FFF0D0 and tomato red E8402F stripes, gold FFC23A. Usable gear will be turquoise 27D3C3, so do not use turquoise on props |
| Teapot, TEAPOT TERRACE | A giant tea party: cups, saucers, cake stands, sugar cubes, macarons, spoons, sandwiches, biscuits. Caps are scalloped plates, columns are stacked cups and saucers, tower is a cake stand tier, wall is a lace rim with teaspoons, bouncer is a wobbly jelly or sponge, cannon is a pouring teapot spout. Landmark: huge teapot with cups and a cake stand to climb. NOT an ice cream or candy planet: china, tea and baking | Ground mint tablecloth 5FB8A0 with lace embroidery. White china F8FBFF with cobalt 2F5FD0 pattern, rose FF9BB5, gold rims. Gear will be coral FF6040 |
| Lab, GOO LAB | Mad scientist's laboratory: giant flasks, beakers, test tube racks, microscope, tesla coil, dials, warning stripes, petri dishes, goo drips. Caps are petri dishes / steel lab stools, columns are glass cylinders with coloured goo inside (opaque glass look), wall is racks of test tubes, bouncer a rubber stopper, mover a conveyor or trolley. Landmark: giant bubbling flask on a burner stand with pipes, dials and platforms | Ground cool lavender steel 8A90AC, clean lab tiles with a few grates and small green goo drops. White F4F7FF, acid green 8EF03A, violet 7A4DFF. Gear will be hot pink FF3F96 |
| Topsy, TOPSY TURVY | Upside-down dream town: crooked houses standing on their roofs, doors to nowhere, stairs that go nowhere, umbrellas, clocks without numbers, giant keys and keyholes, spirals, chequers. Caps are chequered floors with crooked picture-frame rims, columns are upside-down house towers with windows, wall is a wobbly row of doors, tower a chimney-pot roof turned over. Landmark: a crooked mansion standing on its roof with stairs winding round it. NOT spooky, NOT Alice: no cards, cats, hats or rabbits | Ground coral D9604F with calm wavy chequer. Black-navy 26233F and cream FFF6E4 chequers, violet A06BFF, sunny yellow FFD23F. Gear will be turquoise-mint 35E6C0 |
| Music, BOOGIE BOULEVARD | A town made of instruments: piano keys, drums, trumpets, speakers with cones, vinyl records, cassette reels, tambourines, xylophone bars, guitar necks. Caps are drum heads with tension rods, columns are speaker stacks, tower a gramophone / bass drum, bouncer a speaker cone or snare, crumble a cracked record, cannon a tuba or trumpet, wall piano keys. Landmark: a giant drum kit and trumpet stage with keyboard stairs. NOT neon arcade: daylight, wood, brass, enamel | Ground royal blue 2F4FD0 with calm groove rings. Brass F2B632, cherry red E23B4E, cream FFF3DC, black 201C30. Gear will be orange FF8A1F |

## New parkour gear: `parkour2.py`, set `parkour2` (one artist)
Read `parkour.py` first: same style, near-white textures (the game multiplies them with the planet's gear colour), dark arrows, one piece `Body` unless noted. Front = Blender +Y (Roblox -Z).
Origin = middle of the footprint at up = 0 unless noted. Sizes X x Y(depth) x up in studs, Blender axes.
| Model | Size, pivot | What it is |
|---|---|---|
| ParkWheel | ring in the X-up plane, CENTRE AT THE ORIGIN, rim radius exactly 14 to the middle of the rim, 2 thick in Y, 1200 tris | Ferris wheel: double rim, 8 spokes to a hub, bulbs on the rim. The game spins it round the Y axis. All 8 spokes alike |
| ParkWheelLeg | 14 x 1.6 x 20, axle at up 20 at x = 0 | A-frame that holds the axle, seen flat from the front. Used twice, before and behind the wheel, stretched in height |
| ParkGondola | 10 x 10 x 3, flat top exactly at up 3 | round cabin roof you stand on: scalloped rim and a ring round the edge, a stub of a hanger at up 0 is fine. Flat clear top at least 9.6 wide |
| ParkMetroBase | 9 x 7 x 7 | body of a metronome: tapering wooden wedge with a dial slot in front, slot open on top |
| ParkMetroArm | 1.4 x 1 x 16, foot at the origin, reaches up | the swinging arm with a sliding weight at two thirds; the game turns it round Y at its foot and stretches it |
| ParkMetroDeck | 11 x 11 x 2.6, flat top exactly at up 2.6 | platform on top of the arm, arrows left and right, a joint ball below |
| ParkGeyser | 9 x 9 x 2.6 | steam vent: low ring of chunky plates round a dark open hole of radius 2.6, bolts, four arrows. Extra piece `Extra`: lid plate of radius 2.5 lying in the hole at up 1.8 that the game pops up, joint (0, 0, 1.8) |
| ParkTubeMouth | funnel, opening radius 3.6, 5 deep, CENTRE OF THE OPENING AT THE ORIGIN, faces Blender +Y (Roblox -Z), narrows to radius 2.9 towards -Y | end of a vacuum tube you jump into, thick lip, arrows running in. Open right through, inner wall must have faces (wall thickness) |
| ParkTubeRing | ring in the X-up plane, CENTRE AT THE ORIGIN, inner radius 2.9, outer 3.5, 1 thick in Y, 200 tris | clamp round the glass tube every few studs |
| ParkPortal | upright doorway frame, 10 wide, 2.4 deep, 12 up, hole 7 wide and 9.6 high with a rounded top, both faces alike | glowing magic door frame. Extra piece `Extra`: flat swirl disc that fills the hole (0.3 thick, spiral arms in dark on white, seen from both sides), joint at the middle of the hole (0, 0, 5.2) |
When all are done: bake, look, `--pack`, look at `out/parkour2_sheet.png`, run `check_holes.py parkour2`.

## Rules
Own files only: no edits to kit.py, run.py, landkit.py, globekit.py or other sets. No git, no uploads, no Roblox Studio. Look at every PNG you make and be your own hard critic: compare with the glacier sheet.
Report back in under 15 lines: files, sheet path, triangle counts over budget, anything still weak, and the check results.
