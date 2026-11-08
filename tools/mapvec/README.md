# mapvec: vector map from the game's map meshes

These scripts turn the 3D map meshes in Malgalad/cyberpunk-2077-map-editor into `../../img/_mapvec.json`: 2D triangle layers in world metres, which the page draws with WebGL. The repo has no licence, so this is for private use only.

## Pipeline
Put the downloaded `.drc` / `.dds` / `3dmap_view.json` files in their own folder, separate from these scripts.

1. **Decode and place the meshes:**
   - `decode.cjs` decodes the Draco meshes. It needs npm `draco3d`.
   - `mapdata.py` rebuilds the placements from `3dmap_view.json`.
2. **`prep.py`** projects to 2D and drops walls and degenerate triangles. It uses `heightfield.py` to find road and metro pieces hidden under terrain.
3. **`buildings.py`** decodes the district `*_data.dds` files into building footprints.
4. **`polys.mjs` + `layers.json`** merge each layer per 500 m tile, simplify it and write the JSON. Per-layer settings are in `layers.json`. Needs `clipper-lib` and `earcut`.
5. **`preview.py`** renders PNG previews and checks fast travel points against the roads. **`overlapcheck.cjs`** checks for overlapping triangles.

The colours shown on the page are overridden in `build.py` (the `STYLE` dict). The data keeps the game colours.
