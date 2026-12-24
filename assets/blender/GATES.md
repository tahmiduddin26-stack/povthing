# Sector gates: one portal and one ride for each of the 30 planets

When a sector is beaten a gate rises out of the floor. The hero goes into it (a short film), rides through a tunnel on the planet's own ride,
and comes out of the same gate somewhere else. Read `BRIEF.md` (work loop, texture, holes) and the helpers of `landkit.py`; `parkour2.py` is a good example of a
hard-surface set, `out/teapot_env_sheet.png`, `out/glacier_env_sheet.png` and `out/landmarks_c_sheet.png` show the quality. Use the colours of the planet's own kit
(`<planet>_env.py`; Gardens, Sands, Docks, Candy, Neon, Hollow, Diner, Molten, Reef, Cosmos have one too) but keep the gate brighter than the ground: it is the one thing the player must find.
No emoji, no text, no logos, nothing from films, games or books. Must read at once from the game camera (high, 57 degrees down) and look great close up: the film is shot from 15 studs away.

## `Gate<Id>`: at most 1700 triangles, pieces `Body` + `Extra`
- Stands on up = 0, middle of the footprint at the origin, front = Blender +Y. Footprint at most 17 x 17, height 7 to 17.
- **Mouth**: a real opening the hero (5 tall, 4 wide) disappears into, radius at least 3.3, at least 3 deep, closed at the bottom with a bright swirl or glow (`tex="glow"`), never see-through.
  `up` mouths open to the sky, rim at up 3 to 8. `front` mouths face +Y, lower edge at up 0.3 to 1.5.
- **Extra** is the moving part (lid, jaw, door, disc), joint exactly at its hinge or centre. Model it in its CLOSED place. It must be able to open without cutting through Body.
- Facts in `gates/<Id>.json`, Blender axes, studs, degrees:
  `{"mouth": [x, y, up], "radius": 3.6, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 95}, "seat": 1.2}`
  mouth = middle of the opening. mover kinds: `hinge` (axis x, y or z; open = signed degrees, right-hand rule in Blender axes, that open it), `slide` ("by": [x, y, up] studs), `spin` (axis; it just keeps turning, mouth is always free).
  seat = up of the surface the hero sits or stands on in `Ride<Id>` (for `hang`: up of the grip, hero hangs below it).

## `Ride<Id>`: at most 750 triangles, one piece `Body`
Front = +Y, about 5 to 8 long, 4 to 6 wide, lowest point at up 0, middle at the origin. `sit`: a clear seat at least 2.6 wide at x = 0, y = 0. `stand`: a clear flat top at least 3.4 x 3.4 there.
`hang`: a grip bar or handles 2 wide at x = 0, y = 0, nothing below it for 6 studs (so it all floats: lowest point is the grip).

## The worlds
| Id | Gate (mouth) and what Extra is | Ride |
|---|---|---|
| Gardens | giant pitcher flower with frilly petals (up); lid petal, hinge | curled leaf boat, stand |
| Sands | tall golden sarcophagus standing in stone blocks (front); its lid as a door, hinge | sarcophagus lid as a sled, sit |
| Shroom | fat mushroom with a hole in the cap (up); ring of spore bulbs, spin | dandelion-like spore parachute, hang |
| Docks | ice fishing hole in a mound with a crooked fishing hut roof beside it (up); round ice plug, hinge | ice floe with a flag, stand |
| Candy | gumball machine with an open glass globe (opaque) (up); its red lid, hinge | half a hollow gumball shell, sit |
| Neon | underground station entrance with light tubes (front); pair of sliding doors as ONE door that slides to the side | hoverboard, stand |
| Honey | striped beehive with a hexagon hole and honey drips (front); hexagon wax lid, hinge at the top | big honey dipper, sit |
| Hollow | grinning pumpkin house, the mouth is the way in (front); lower jaw, hinge | small wooden coffin boat, sit |
| Lagoon | giant clam (up, tilted a little is fine); upper shell, hinge at the back | striped swim ring, sit |
| Diner | giant paper soda cup with a bent straw (up); plastic lid, hinge | burger bun with lettuce rim, sit |
| Bone | dinosaur skull half in the ground (front); lower or upper jaw, hinge | rib cage sled, sit |
| Glacier | tall mirror of ice in a frame of crystals (front, mouth filled deep inside with glowing swirl); crown of floating shards, spin (axis y) | wooden toboggan, sit |
| Molten | small volcano of basalt plates with iron clamps (up); iron grate, hinge | knight's shield, stand |
| Cocoa | giant mug of hot chocolate with a whirlpool (up); marshmallow ring, spin | wafer raft with a marshmallow, sit |
| Arcade | arcade cabinet, the screen is the way in (front); joystick and button panel, slides down | chunky pixel rocket, sit |
| Reef | friendly whale head coming out of the sand (front); lower jaw, hinge | bubble scooter with a handle, stand |
| Picnic | wicker basket with a chequered cloth (up); wicker lid, hinge | slice of watermelon, stand |
| Swamp | witch's cauldron on a log fire (up); big spoon, spin (axis z) | broom with a seat of straw, sit |
| Wreck | ship's cannon pointing steeply up from a broken deck (up); muzzle ring flap, hinge | rum barrel lying on its side, sit |
| Sundae | waffle cone funnel set in a scoop hill (up); wafer fan lid, hinge | banana split boat, sit |
| Forge | furnace with a round mouth and chimney (front); iron door, hinge | mine cart, sit |
| Sunken | round temple gate of pillars lying as a well with glowing water (up); stone disc with a sea star relief, hinge | shell chariot, sit |
| Jungle | alien seed pod with glowing ribs (up); ring of tendril tips, spin | glowing winged seed glider, hang |
| Station | airlock with warning stripes (front); round hatch, slides up | rocket chair, sit |
| Cosmos | ring of crater stones standing upright round a wormhole (front); spiral disc, spin (axis y) | small flat-topped meteor, stand |
| Carnival | human cannon with stars and stripes on wheels, barrel steeply up (up); muzzle cap, hinge | bumper car, sit |
| Teapot | china teapot, open on top (up); its lid, hinge | teacup on a saucer, sit |
| Lab | teleporter tube with coils (front); glass door (opaque, light), slides up | petri dish hovercraft, stand |
| Topsy | crooked door hanging upside down in a picture frame (front); the door, hinge | umbrella, hang |
| Music | gramophone, its horn is the way in, horn low and facing front (front); the record on top, spin (axis z) | vinyl record, stand |

## Work
Three artists, own files only: `gates_a.py` (Gardens to Diner), `gates_b.py` (Bone to Sundae), `gates_c.py` (Forge to Music), sets of the same names. No edits to kit.py, run.py, landkit.py or other sets, no git, no uploads, no Roblox Studio.
Python: /c/Users/Tahmid/AppData/Local/Programs/Python/Python313/python.exe. Draft several, look, fix, then bake. At most 4 models per command, one command at a time per artist, timeout 600000 ms.
Last: `--pack`, look at `out/gates_x_sheet.png`, `run.py check_holes.py gates_x`, fix what is above 0.3%. The mouth must not show as a hole.
Report in under 15 lines: files, sheet, anything over budget or weak, check results.
