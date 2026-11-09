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
| 7. Quest starts | `quest_starts.py` | `journal_pins.json`, `game_pins.json` and the item events | `data/gamefiles/quest_starts.json`: each weapon's job start (its first located objective; call or message starts noted), the weapon's own step, and whether a separate start pin is shown |
| 8. Notes | Subagents, from an evidence bundle per weapon | Steps 2–7 and our wiki-checked notes | `data/gamefiles/obtain_notes/batch_*.json`: kind (guaranteed, missable, no job, no pin), note, how it can be missed, drop label. Hand decisions are in `obtain_overrides.json` |
| 9. Review images | `move_sheets.py 50`, `start_sheets.py` | `game_pins.json` | `data/gamefiles/moves/moves_*.png` (not committed) |
| 10. Fast travel | `fast_travel.py` | World index (data terminals with `linkedFastTravelPoint.pointRecord`) and TweakDB (`FastTravelPoints.*`: displayName, district, SubwayStation, showOnWorldMap; `Districts.*` names) | `data/gamefiles/fast_travel.json`: 229 points (163 shown on the in-game map, 82 metro), each with its in-game name, subdistrict and district. The map's labels |
| 11. Weapon pictures | `icons.py find`, `extract`, `cut` | TweakDB (each weapon's `appearanceResourceName`, `appearanceName`, `visualTags` -> `UIIcon.weapon_<resource>_<appearance>__<tag>`: atlas path hash + part name), the `item_icons*.inkatlas` atlases and their textures (WolvenKit 10) | `data/gamefiles/icons.json` and `img/<id>.webp`: each icon cut from the 4K atlas, trimmed, at most 400 px wide, WebP with transparency |
| 12. Hand-picked pins | `data/gamefiles/anchor_pins.json` (by hand) | Journal pins (`journal_pins.json`) and the world index (`where.py`) | Pins for the few weapons the automatic pass can't place (Divided We Stand, O'Five: their job objective's journal pin; Guts: the praying monks it lies next to). `build.py` applies them after `game_pins.json` |
| 13. Job unlocks | `quest_graph.py index`, `graph`, `unlocks` | The 3,837 `.questphase` files (fact checks, fact sets, phase loads, journal conditions) and the saves' `finishedQuests` lists only | `data/gamefiles/quest_graph.json` (what each of 718 jobs waits for) and `data/gamefiles/unlocks.json` (those gates checked against the saves, with district and fixer per gig). `build.py` turns them into each job's gates |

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
python -I tools/gamefiles/quest_graph.py index           # then: graph, unlocks
python -I build.py data
python -I tools/gamefiles/crosscheck.py                 # our pins vs their own job's pins
```

## Quest starts (2026-11-09)
- **Start pin:** a weapon tied to a job is pinned at the job's start. That's its first objective with a map position, skipping "Read the message…" steps; earlier pin-less objectives mean a call or message starts it.
- **Missable weapons** keep their own spot as `loc.drop`. The page shows it as a gold ◆ when the weapon is selected.
- **No separate start pin when:**
  - the start is within 100 m of the weapon; or
  - the weapon comes before the job's first place, e.g. finding Skippy starts Machine Gun.
- **Story NPCs in job pins** (communities): only their spots in the job's own phases count. If those spread more than 100 m, the pin has no position. This avoids averaging an NPC's spots across the whole story, as happened with Dum Dum in Second Conflict.

## Job unlocks (2026-11-09)
- **How a gate is found:** `quest_graph.py` walks back from where a job starts (the manager phase that loads it, or the journal node that opens it) and collects the fact checks and the jobs that must run first. A fact counts as "job X done" when its name says so (`q005_done`), or when X's script sets it in the same step that sets `X_done`.
- **Example:** `ep1_active` is set in `q110b.questphase` together with `q110_done`, so Phantom Liberty opens once *Transmission* is done. All 52 saves with *Dog Eat Dog* done also have *Transmission* done.
- **Checked against saves:** a "done" gate is dropped when any save finished the job without it (115 dropped). "Started" gates can't be contradicted by a list of finished jobs, so they are only kept for the story.
- **The build adds:** story jobs can't wait on later story jobs or (base game) on Phantom Liberty; the endings open with the point of no return (`02_sickness`, which a save never records: the page counts it done once an ending is); circular options are dropped.
- **Best-guess rules** where the scripts give nothing (marked on the card): Watson NCPD jobs while `q001` runs (a save has them done before `q001`); other Watson content after `q001`; Dogtown once `q301` can start; the rest after `q101` starts.
- **Not decoded:** side-job lines loaded at game start that wait inside their own scripts (`sq011`, `sq031`, `sq029`, `sq030`). The saves' `activeQuests` list is 64-bit hashes that don't match FNV-1a 64 or Murmur64A of journal paths, job codes or quest file paths, so jobs in progress aren't read from saves.
