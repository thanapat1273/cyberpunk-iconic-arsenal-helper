# Weapon pins from the game files

These scripts place each iconic's pin from the game's own data: where the item is placed in the world, the container or boss that has it, or the scene or quest step that hands it over. Game files are only read. Everything is extracted to `D:\Tools\cp77_extract` (outside the game and outside git).

## Pipeline (game 2.31)
| Step | Script | What it reads | Output |
|---|---|---|---|
| 1. World index | `sector_index.py all` (WolvenKit 10 nightly) | All 22,514 streaming sectors (city, interiors, quests, Phantom Liberty). 4 don't parse | `D:\Tools\cp77_extract\world\index\{refs,ids,templates,communities}.jsonl` |
| 2. Item database | `tweakdb.py` | `r6/cache/tweakdb.bin` and `tweakdb_ep1.bin`; names from WolvenKit's `tweakdbstr.kark` | `data/gamefiles/tweakdb_iconics.json`: each iconic's records, in-game name, crafting spec, and the chain to every boss, loot table, vendor or airdrop that references it |
| 3. Job pins | `journal_pins.py` | The quest journal (base + ep1) and the world index | `data/gamefiles/journal_pins.json`: 415 jobs; 5,437 of 5,948 map pins resolve |
| 4. Quest scripts | `quest_items.py` | 3,837 `.questphase` files | `data/gamefiles/quest_item_events.json`: give, inject, stash and other actions, each with its active objective |
| 5. Scenes | `scene_items.py` | 7,639 `.scene` files | `data/gamefiles/scene_item_events.json`: scene hand-overs, each with its quest step and the scene's world anchor |
| 6. Per weapon | `resolve_pins.py` | Steps 1–5 | `data/gamefiles/game_pins.json`: chosen source, chain, position, precision, distance moved, and whether to apply it |
| 7. Review images | `move_sheets.py 50` | `game_pins.json` | `data/gamefiles/moves/moves_*.png` (not committed) |

- **Shared helper:** `worldpos.py` resolves NodeRefs, characters and TweakDB ids to positions.
- **Lookup:** `where.py <query>` searches the world index.
- **Build:** `build.py` applies `game_pins.json` last, so it wins over all earlier sources. Rows with `"apply": false` are left for review.

## Source order in `resolve_pins.py`
A source is used only when none above it gives a position:

| Source | Meaning | Precision |
|---|---|---|
| `placed` | The item record, or a loot table holding it, sits on a placed world object: a pickup token, crate, suitcase or airdrop container | Spot |
| `pickup` | A quest or scene injects it into a specific container, or unlocks a specific pickup node | Spot |
| `boss` | A character's `lootDrop` holds the item or its crafting spec, and that character has one spawn spot (NCPD and gig bosses) | Spot |
| `scene` | A scene hands it to V | Building (the scene's `sceneLocation`) |
| `quest` | A quest script hands it to V | Building (the active objective's map pin) |
| `npc` | A story NPC carries it. Only spots in the phases of the weapon's own job count. Applied only if it follows a same-spot partner with a direct source (e.g. Fang follows Wild Dog), or confirms our pin within 80 m | Building |
| `vendor` | Only for weapons we list as bought from a vendor | Building |

Two filters run on top:
- **Random loot pools:** a loot table holding 3 or more of our weapons is ignored, e.g. `LootTables.Treasure_Airdrop_Loot`, the random treasure-airdrop pool.
- **Several positions in one source:** they're narrowed with the weapon's own job pins. If they still spread too far, the weapon is left alone.

## Things learned the hard way
- **Node names don't line up with positions by index.** In 2.31 sectors, `nodeRefs[i]` isn't aligned with `nodeData[i]`. The link is `globalNodeId = FNV-1a 64(ref with every '#' removed)`. The first version of this pipeline paired them by index; its positions were off by a median of 22 m and up to hundreds of metres, and it was removed.
- **Story NPCs** are communities. `#paco`, `#bree` and `#kruger` are spawn-set names with one spot per quest phase.
- **Crafting specs** are never handed over by quest scripts or scenes. They're boss loot (`Character.<job>_outpost_miniboss.lootDrop`).
- **Missing job:** 128 journal pins name no node. The game places those at runtime (e.g. Yinglong's job). The boss spawn covers that case.

## Rebuild
```
python -I tools/gamefiles/sector_index.py all          # needs WolvenKit 10 nightly + .NET 10 (portable is fine)
python -I tools/gamefiles/tweakdb.py iconics            # see the script header for options
python -I tools/gamefiles/journal_pins.py D:/Tools/cp77_extract D:/Tools/cp77_extract/world/index data/gamefiles/journal_pins.json
python -I tools/gamefiles/quest_items.py
python -I tools/gamefiles/scene_items.py
python -I tools/gamefiles/resolve_pins.py
python -I build.py data
python -I tools/gamefiles/crosscheck.py                 # our pins vs their own job's pins
```
