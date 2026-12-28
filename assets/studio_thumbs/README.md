# Thumbnails made in Roblox Studio

The look: real Roblox avatar, green studs, blue sky, one threat, one instant story. Pictures: `assets/marketing/thumbs4`.

1. In Studio (edit mode) make `workspace.ThumbTmp` (Folder, `Archivable = false`) with a Folder `Packs`. For every monster/gun/loot set you need: `game:GetService("InsertService"):LoadAsset(id)`, name it after the set (`molten`, `reef`, ...), put it in `Packs`. Ids: `ids.json`. The sets must be the ones `Shared.Rigs` was made from.
2. Add a ModuleScript `Kit` with `kit.luau`. After editing it, clone the module and require the clone (require caches).
3. Set the camera's field of view to 50, run `scenes.luau`; it prints eye and target per scene. Take a screenshot with those (1744x1080 with a large Studio window) and save them as `NN.jpg` in one folder.
4. `py -3 assets/studio_thumbs/post.py <folder> <out> [numbers]` crops to 1920x1080, paints the sky and adds words and arrows. `GROUND` holds the screenshot row where the ground starts, per picture.
5. Delete `ThumbTmp` and put the field of view back.

Notes: scenes stand at x/z 6000 and up, turned so the sun lights the front. Leftover constraints draw skeleton lines: `K.sweep()` removes them. A Pillow flood fill on `Image.fromarray(...)` does nothing without `.copy()`.
