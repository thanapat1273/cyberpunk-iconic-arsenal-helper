# mapvec: vector map from the game's own map files

These scripts turn the in-game world map (the 3D map) from your own Cyberpunk 2077 install into `../../img/_mapvec.json`: 2D triangle layers in world metres, which the page draws with WebGL. `fallback.py` also renders `../../img/_map.webp`, the picture shown when WebGL isn't available. Everything comes from the game files; the method for reading them (placements, district box textures, metro zoom bands) follows the open-source Malgalad/cyberpunk-2077-map-editor, but none of its files are used.

## Game files
All in `basegame_1_engine.archive`, except `nw4_data.xbm` (`basegame_4_gamedata.archive`):

| File | What |
|---|---|
| `base\entities\cameras\3dmap\3dmap_{terrain,water,roads,roads_borders,metro,cliffs}.mesh` | Map meshes (LOD 1 submeshes) |
| `base\entities\cameras\3dmap\3dmap_view.ent` | Where each mesh and district sits |
| `base\entities\cameras\3dmap\3dmap_triangle_soup.mesh` | Per-district materials: the building box texture and its bounds |
| `base\fx\textures\3dmap\static\<district>_data.xbm` | Building boxes: position, rotation and scale per box, 16-bit RGBA |

## Pipeline
Use a work folder outside the repo, e.g. `D:\Tools\cp77_extract\map3d\work`. It needs WolvenKit 10 (CLI) and .NET 10 (portable is fine), plus npm `clipper-lib` and `earcut` for step 4.

1. **`python -I fromgame.py <work>`** pulls the files above out of the game with WolvenKit. It writes:
   - `raw/`: the district textures as DDS, and the layout entity and soup mesh as JSON;
   - `decoded/`: the meshes as flat binaries plus `summary.json`.

   It only reads the game folder.
2. **`python -I mapdata.py <work>/raw <work>/decoded/mapdata.json`** rebuilds the placements from `3dmap_view.json`, chaining parent transforms (FixedPoint = Bits / 2^17).
3. **`MAPVEC_DIR=<work> python -I prep.py <work>`** projects to 2D and drops walls and degenerate triangles.
   - It uses `heightfield.py` to find road and metro pieces hidden under terrain.
   - It uses `buildings.py` to turn the district textures into building footprints, split into low, mid and tall bands at 40 m and 120 m.
4. **`node polys.mjs <toolsDir> <work> layers.json`** merges each layer per 500 m tile, simplifies it and writes `<work>/mapvec.json`. Per-layer settings are in `layers.json`. `<toolsDir>` holds the `node_modules`.
5. **`python -I fallback.py <work>/mapvec.json <work>/_map.webp`** renders the fallback picture.
6. Copy `mapvec.json` to `img/_mapvec.json` and `_map.webp` to `img/_map.webp`, then run `python -I build.py data`.

**Checks:**
- `preview.py <work> ../../data/locations/locations.json <work>/mapvec.json` renders PNG previews and measures how far fast travel points sit from the roads. With a reference picture in `<work>/raw/full_map.png`, it also compares against that.
- `overlapcheck.cjs` checks for overlapping triangles.

The colours shown on the page are overridden in `build.py` (the `STYLE` dict). The data keeps the game colours.

The map's labels (districts, subdistricts and fast travel points) come from the game too: `tools/gamefiles/fast_travel.py` writes `data/gamefiles/fast_travel.json`, and `build.py` reads it.

## Check against the earlier map (2026-11-09, game 2.31)
- **Same layout:** the placements match the earlier map, built from Malgalad's copies, exactly, and so does the box count (253,820).
- **Same triangle counts** for terrain, water, cliffs and metro. Roads have 56,656 triangles against 57,539 earlier, and road borders 93,504 against 94,891, presumably from a game update.
- **Same accuracy:** fast travel points sit a median 1.3 m from a road (identical), and the road overlap with the earlier map's reference picture is 98.7% (98.8% before), with no shift.
