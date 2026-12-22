# Where the Blender work stands

Nothing but the pilot pack is uploaded yet.

1. All ten monster sets are built and packed. gardens (7 creatures) and candy (8 creatures plus Cottonfang and Licorash legs) are back with their artists after review.
2. Reviews (script monster-review-wf_b91eec44-f62.js, one set or more in args), started but not confirmed finished:
   docks cosmos molten = wf_b91eec44-f62, reef = wf_eaa0fac9-f11, neon hollow = wf_defbf918-f59, sands = wf_07d79381-be7.
   diner = wf_9791618d-f11.
3. World kits, heroes, npcs, loot, hub: continued at medium effort by workflow finish-worlds-gear-hub (critic lists in out/_review). arsenal and hollow_env passed.
4. Kit fixes are in kit.py since 16:28: faces point outwards (stale normals turned whole shapes inside out, invisible in Roblox),
   `_cull` samples more points, soles kept unless flat, stronger irises, previews hide back faces. EVERY set needs the final rebake.
   `check_holes.py` found holes in about 60 models before the fix. Still open after it: NeonBouncer Extra (the cloth ring in
   `loft(...[::-1], cap=False)` faces down) and ReefCannon Head (gap between the coral rim and the barrel).
5. Then: rebake all sets with the final kit, run check_holes.py on all of them, `rigs.py --check` (pilot Gloopling duplicates the gardens one),
   upload each `out/<set>.glb`, put ids in ids.json, run rigs.py, check every model in Studio.

## Uploaded (ids in ids.json) and checked in Studio, 2026-12-22 17:05
All 10 monster sets (110 monsters) uploaded.
Wait about 6 seconds after placing meshes before a screenshot, textures stream in.

## World, gear, hub: uploaded and checked in Studio, 2026-12-22 17:25
All 10 `_env` sets, arsenal, loot, npcs, hubbase, hubshops: every piece present and textured, floor tiles join. Picture: out/worlds_in_studio.jpg.
heroes uploaded too (17:27). All sets have ids.
