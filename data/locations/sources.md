# Sources for locations.json (CET world coordinates: x, y, z)

Raw fetched files are in ./raw/. Build script: ./build.py. District polygons: ./district_polygons.json.
Nothing from Nexus Mods was downloaded; no found code was run (files only parsed as text).

| Source | Content | Rows used | License |
|---|---|---|---|
| github.com/cyberscript77/release (.../cyberscript/mod/data/fasttravelmarkref.json) and cyberscript77/wiki fasttravel-position.md | ~147 datastream/metro fast travel points with name + x,y,z (Night City + Badlands; no Dogtown, no West Wind Estate) | 127 unique fast-travel | NONE STATED in either repo (CyberScript mod). Coordinates are game facts, but confirm with the author before redistributing the file. |
| github.com/rfuzzo/cyberpunk-nexus-script-dump, mods/5755 "Make A Living - Courier" NCExpress.lua | ~97 named courier drop points with district + subdistrict + x,y,z | 96 landmark rows | Dump repo: Unlicense; the mod itself has no stated license. |
| github.com/cyberscript77/wiki districts.md | Polygons (x,y) for 7 districts, plus subdistrict names (Badlands sub-area names, no coords) | 7 district-center rows (polygon centroids, computed); full polygons in district_polygons.json | none stated |
| github.com/spuddeh/simple-location-manager presets (apartments, konpeki; base64 JSON) | V's 6 apartments (incl. Dogtown), Konpeki Plaza interior points | ~15 landmark rows | MIT |
| github.com/Open2077/open77-resources (rp_config/defaults.lua, rp_ripperdoc, dogtown.lua) | Hand-surveyed zone centres: Afterlife, Lizzie's, Kabuki Market, H10, Viktor, NCPD HQ, Badlands camps, Dogtown origin (marked provisional) | ~12 | MIT |
| Derived | Subdistrict centres = median of fast-travel/courier points per subdistrict | 16 subdistrict-center rows | derived |

Evaluated and REJECTED (coordinates do not match the real game world):
- Ifeoluwa90/cp77-command-builder data/commands.txt (MIT): 8 places, e.g. Afterlife at 1132,-1161; inconsistent with every other source.
- nobody71004/RedSync teleport.lua (AGPL-3.0): all points cluster near x~1800,y~350; not game coordinates.

Seen but not used: nczoning/nc-zoning-board map_constants.py (license NOASSERTION; useful world extent: X -6298..5815, Y -7684..4427 for the 8k map image), evengineer1ng/ncm-online (NOASSERTION; has fast_travel_nodes/places lists, provenance unclear), andreaolivato/cyberpunk-codes (a few quest-gig CET points; NOASSERTION), Open77 chinatown/watson.lua (walked probes), TweakDB fasttravelpoints.tweak (CDPR-Modding-Documentation; ids and names only, no coordinates).

Gaps: Dogtown and Pacifica West Wind Estate fast travel points, Badlands sub-area centres (names known, no coords), quest/gig/NCPD/cyberpsycho pins (no public dump found; CyberpsychoEncounters mod has no coordinates). Verify in game with CET before relying on any value.

## dogtown.json (added 2026-11-08)
| Source | Content | Rows used | License |
|---|---|---|---|
| github.com/rfuzzo/cyberpunk-nexus-script-dump, mods/11996 "Ultimate AMM Locations Collection" (`PC-DG*` files), read as text with gh | Dogtown AMM teleport points: x, y, z, yaw, name | 6 fast-travel (names inferred from file names), 109 landmark | Dump repo: Unlicense; the mod itself has no stated license |

Not found anywhere: Brave Atlas, Los Osos Motel, Tranquil Terrace, The Needle. Points with z near 440 (Black Sapphire interior) or below -190 (Cynosure) are instanced or underground.

## Per-weapon research (result_1..5.json)
Five research passes over wiki pages, read one page at a time. coords are null for every weapon (no public per-quest coordinate data). build.py turns each spot into a pin; the order is in KNOWLEDGE-BASE.md. Pariah's district was corrected by hand to Morro Rock, Badlands.

## pick_north / pick_south / pick_dogtown (added 2026-11-08)
One hand-checked position per weapon, chosen from these datasets (read as text through gh from rfuzzo/cyberpunk-nexus-script-dump, which is Unlicense; none of the individual mods states a licence):
- UALC, the Ultimate AMM Locations Collection (mod 11996): all 714 files.
- Stealthrunner (mod 7616): quest-NPC positions.
- Revengers V (mod 12276): NCPD activity boss names.
- Night City Treasure Hunt (mod 7967).
- Simple Menu (mod 818): travel.lua and labels.lua.

Every x/y was copied from a dataset; none were averaged or offset. Per-weapon reasoning is in each pick's `notes`. The extracted point lists (amm_north.json, amm_south.json, simplemenu_points_south.json, sr_charloc.json) were working files and are not kept here.

## Vector map (img/_mapvec.json) and its labels
- **Since 2026-11-09:** built from the game's own 3D map files (meshes, `3dmap_view.ent`, district box textures), extracted with `tools/mapvec/fromgame.py`. The map labels (districts, subdistricts, fast travel points with their in-game names) come from `data/gamefiles/fast_travel.json` (`tools/gamefiles/fast_travel.py`: world index + TweakDB).
- **Before that:** decoded from the Malgalad/cyberpunk-2077-map-editor copies of the same files (no licence), with labels from `locations.json`.
- `locations.json` and `dogtown.json` are still used to research pins (anchors for weapons without a game-data pin), but not drawn on the map.

## Wiki pass (2026-11-08): Fextralife
- **Fetched** with `tools/wiki/fxl_fetch.py`: one request at a time, a pause between requests, an honest client name.
- **Coverage:**
  - 87 of our 115 iconics have a Fextralife page.
  - 38 of those pages have an in-game map screenshot.
- **Licence:** "Contributions to Fextralife Wikis are licensed under a Custom License". The screenshots used to be shown, credited, on the cards; they're no longer kept (see below).
- **Pin checks:**
  - Subagents compared each screenshot with our vector map using `tools/wiki/locate.py view`. They used the street layout, coastline and fast travel icons, and also compared Fextralife's how-to-get text with ours.
  - Results are in `data/wiki/fextralife/found/*.json`. Each has a verdict (same, moved or no-info), the new position, a confidence level, text differences and evidence.
  - `build.py` applies only moves rated high or medium confidence.
- **Screenshots removed (2026-11-09):** the pins now come mostly from the game's own files, so the screenshots are no longer kept: not on the cards, not in `img/wiki/`, and the raw downloads and the check images cut from them are deleted. `shots.json`, which hid or captioned individual shots, is gone too. The position moves in `found/*.json` and `review.json` still apply.

## Game files (2026-11-09)
- **What:** pins taken from the game's own data, read with WolvenKit 10 nightly plus our own TweakDB reader, game 2.31 with Phantom Liberty.
- **Inputs:** the world sectors, the item database (`tweakdb.bin`), the quest journal, the quest scripts and the scenes.
- **Where:** pipeline and source order in `tools/gamefiles/README.md`; results per weapon, with the chain of game records behind each, in `data/gamefiles/game_pins.json`.
- **Status:** read-only on game files; private use.
