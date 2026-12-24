# EFFECTS

The timing sheet for the big moments. Every effect has: TELL, GATHER, HOLD (almost nothing moves), HIT (everything on one frame),
ECHO, SETTLE (layers leave one after another). Small things (kill, hit, jump, dash) stay as they are: one frame, cheap, pooled.
Our motif is GOO and TOYS: blobs, drips, bubbles, foam shards, stars. Three tones per effect: near white core, full colour, dark edge.
At most one accent colour, late.

| Moment | TELL | GATHER | HOLD | HIT | ECHO | SETTLE |
|---|---|---|---|---|---|---|
| Ultimate (all 10) | 0 glint on the hero | 0.05-0.35 pulled in, floor darkens | 0.12 | 0.5 | 0.6 second ring, chunks | to 1.6 |
| Loading picture (`src/first`, `Title`) | first frame: THE FLOOR IS, eyes in the goo, platforms | 0-0.65 goo pulled up to the empty place | 0.2, the sea stands still | 0.85 goo splat and MONSTERS! are there, white ring, wave through the sea | 0.93 yellow ring, green goo, drips grow | monsters, hero and planets join as they load; a full bar goes straight into the hub |
| Way into the hub | button gone, hero leaps out | 0-0.42 the crowd jumps after him, goo draws back | - | 0.74 goo has covered everything | - | 0.84-1.39 it drains away |
| Slam | in the air | falling streak | none | landing | 0.08 cracks, dust wave | to 0.8 |
| Elite falls | swells 0.1, white | - | 0.06 | 0.16 | coins, ring | to 1 |
| Boss falls | 0 slow motion for this client's effects | 0.1-0.9 swells, cracks of light, small pops ever faster | 0.25 | 1.2 | goo rain, coins | to 3 |
| Level up, on the hero | 0 | 0.05-0.2 | 0.05 | 0.25 | cards open | to 0.8 |
| Victory window | 0 dim | 0.05-0.3 goo fills the window's place | 0.08 | 0.4 goo splits, window is there | stars 0.6 / 0.85 / 1.05, third one biggest | rewards count, ribbon |
| Menu window | 0 click | first time per session 0.25 goo opener, later 0.12 | - | body | cards in reading order, 0.04 apart | trim |
| Bought pack (`PackShow`) | 0 sky, glint, whistle; 0.5-1.15 crate falls and lands | 1.75 / 2.15 / 2.4 three thumps, picture one colour on each; 2.45 stars pulled in | 2.95, 0.25 | 3.2 crate bursts, the one flash | 3.27 cyan ring; 3.35 gun rises; 4.15 colour + name; 4.5 volley, goo fireworks | 5-6.5 coins and gems into the counters, 6.45 hero catches the gun, 6.9 end card |
| New planet, hero, weapon | 0 dim | dark shape shakes, 2-3 beats, gaps get shorter | 0.15 | white, model is there | ribbon, name | rays |

## Rules
- The server decides hits. An ultimate does its damage at `Weapons.ULT_IMPACT` (0.5 s) after the press, on server and clients alike.
  The hero cannot be hurt from the press until the hit. Buttons and movement always keep working.
- Never hide an attack that is about to land: red warnings are drawn above everything.
- At most three bright full screen flashes in any second, never pure red. Setting `flash` (LESS FLASHING) replaces them by a dim; `shake` as before.
- Text never fades, scales or wobbles; the box behind it moves. No emoji, no em dashes.
- Longer than 1.2 s: a tap finishes it, the reward was already given before.
- Everything from pools or cleaned up at the end. Own ultimate in full, team mates' at one quality step less.
- A sound per beat: rising on GATHER, silence on HOLD, low and bright together on HIT.

## The effects kit
16 meshes (`assets/blender/fxkit.py`) and 8 flipbooks of 4 x 4 frames (`fxbooks.py`, then `assets/ui/vfx/make_books.py`). Meshes are coloured by the ramp in `Shared.FxSkin`
(a SurfaceAppearance with Overlay): it carries light and dark, `part.Color` gives the colour. TextureID cannot do that. New ramp = new id in `FxSkin.model.json`.
Look at the ultimates in a playtest: `workspace:SetAttribute("Fx", "Quake")` on the client, or `"Ults"` for all ten.

## Guns and abilities
`GunFx` = muzzle, what flies, impact and boom of every gun, turret and drone. `AbilityFx` = the looks of the ten abilities by level (level 5 has the showpiece, evolved goes on top). `Game/Arsenal` only says when and where.
Everything is counted by `Small.may` (Muzzle, Impact, Boom, Touch, Show: so many a second for each quality, team mates share 60% at one step lower, less with LESS FLASHING).
Refused = the cheap version; a boom always shows how far it reached. Pieces come from "small" sets, which never take what an ultimate needs (`extra` in FxKit). During an ultimate booms are simple.
Nothing of ours is red. Puddles, black holes and booms call `Vfx.cover`, which draws the outlines of red warnings over everything.
Preview: `workspace:SetAttribute("Fx", "Guns")`, `"Arms"`, `"Saws 3"` (6 = evolved), `"Load"` for the worst case. All words are at the top of `FxPreview`. Works in the hub (toy targets) and in a run (hits do not count).

## The pack show
`PackShow` plays on its own stage at (0, 1500, 0), seen by this client only, with a double of the player's character. Not in the hub, because stalls and players
would stand in the picture, and not in a ViewportFrame, because that has no particles, neon or shadows. The camera tips up, and the place changes while only sky is seen.
Positions come from the clock alone, so a skip is a jump to 6.9 and every exit runs through `restore()`. Colours: orange, gold, dark ember, one cyan accent.
Another pack = another `packOf(key, had, unlocked, short)` in `Reveal`; `short` starts at 2.0, just before the last thump.
Look at it again: SETTINGS, ADMIN, STARTER SHOW. It gives nothing.

## The loading picture
`src/first` runs from ReplicatedFirst before anything else has arrived: `Backdrop` (sky, words, front goo, the wipe) and `Sea` (goo, eyes, platforms, one ViewportFrame of plain parts).
It needs no upload and no shared code, so the first frame is complete. `Title` takes the same picture over: `TitleCast` brings in the real models, each only after its mesh and colours
are loaded and drawn once as a speck behind the picture. Nobody took over within 6 s: the word lands alone. The wipe runs on the clock and a second timer ends it. No full screen flash anywhere.
Between hub and fights the same picture carries the planet's name, colour, monsters and pots, with the short wipe (0.6 s).
