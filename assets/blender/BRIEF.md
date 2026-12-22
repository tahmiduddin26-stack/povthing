# Brief for anyone modelling a set

Goal: creatures for a Roblox horde shooter seen from a high camera (57 degrees down, far away).
"Low poly but very nice texture." Chunky, funny, toothy vinyl-toy monsters that kids want to collect.

## Read first
1. The docstring and the `Model` class (all shape methods) in `kit.py`. Skip the Painter code.
2. `pilot.py`: four finished examples at the right quality. Look at `out/pilot_sheet.png`.
3. Your set in `ROSTER.md`. Names are fixed. Descriptions are a starting point: make them better.

## Work loop
Write `<set>.py` (same shape as pilot.py, `S = kit.Set("<set>")`, `S.run()` last), then for 2 or 3 models at a time:
1. `py -3 run.py <set>.py --only A,B --draft` (seconds: shapes and flat colours, writes `out/<set>/A_draft.png`)
2. Read the PNG and fix what is wrong. Repeat until the shape is right.
3. `py -3 run.py <set>.py --only A,B` (full bake, 10 to 35 s each, writes `out/<set>/A.png`)
4. Read the PNG. Fix, rebake, move on.
When all 11 are done: `py -3 run.py <set>.py --pack`, then read `out/<set>_sheet.png` and fix the weakest two.

Never build more than 3 models per command (1 for a boss) and run one command at a time: the PC is shared
and builds queue for 3 slots. Always pass a 600000 ms timeout because of the queue. Do not start Blender any other way.
In each PNG the left half is the game camera (what matters most), the right half is the menu view.

## What good looks like
- **Silhouette first.** One big idea per creature, exaggerated. Recognisable as a black blob from the left view.
- **Big faces.** Regular monsters: eye radius 0.34 to 0.5. Eyes high on the front, look z 0.6 to 0.9, so they stare
  up at the camera. Mouth above the belly, never hidden under a brow, brim or belly.
- **Colour.** One saturated main colour, one contrasting secondary, one small bright accent. Mid to light values:
  near-black creatures disappear on screen (dark themes need bright trim, glowing eyes and cracks). Neighbours in a
  set must differ in main colour. Do not match your world's floor colour (given in your task).
- **Texture.** Pick the pattern that fits each material (`tex=`), give `c2` a richer hue, not just darker: shift
  greens to teal, oranges to crimson, pinks to violet. Change `ts` when the pattern looks too fine or too coarse.
- **Organic bodies** use `soft="b"` so shapes melt together. Hard things (armour, crates, horns, teeth) stay hard.
- **Moving pieces.** The game swings pieces around their joint, there is no skeleton. Legs, arms, wings, tail, jaw and
  head that should move must be their own piece with the joint at the shoulder, hip or hinge, and must overlap the body
  so no gap opens when they swing about 35 degrees. Walkers need LegL and LegR (hoppers and floaters do not),
  flyers need WingL and WingR, biters a Jaw, elites and bosses also Head and ArmL/ArmR where they make sense.
  Regulars: 1 to 5 pieces. Elites: up to 7. Bosses: up to 11.
- **No floating bits, no gaps, no thin sticks** under about 0.12 studs, nothing poking through where it should not.
- Flyers: put the body 1.5 to 2 studs above Z = 0. Everything else stands on Z = 0.
- Stay inside the triangle budget. The build prints a warning when hard parts eat it all and soft bodies turn to mush.
- Ordinary things first: a creature that reads instantly beats a clever one that needs explaining.

## Limits
- Create and edit only `<set>.py`. Do not change kit.py, run.py or other sets. If the kit has a bug, work around it and report it.
- No image generators, no downloaded models or textures. Everything comes out of this kit.
- No uploads, no Roblox Studio, no git commands.

## Report back (short)
One line per creature: name, pieces, tris, and anything still weak. Then kit problems, if any. Be honest about weak ones.

## Holes (added 22 Dec, after the kit fix)

Roblox does not draw the back of a face, so an inside-out or missing face lets players look into the model. Previews now hide back faces too.
After the final bakes run `py -3 run.py check_holes.py <set>` (seconds). Anything it lists above 0.3% from the game view needs a look: rebake first
(the kit fixed most causes), then close the open shape (give tubes, rings and cups a wall thickness or a cap).
