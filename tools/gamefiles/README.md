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
| 11. Weapon pictures | `icons.py find`, `extract`, `cut` | TweakDB (each weapon's `appearanceResourceName`, `appearanceName`, `visualTags` -> `UIIcon.weapon_<resource>_<appearance>__<tag>`: atlas path hash + part name), the `item_icons*.inkatlas` atlases and their textures (WolvenKit 10) | `data/gamefiles/icons.json` and `img/<id>.webp`: each icon cut from the 4K atlas, trimmed, at most 400 px wide, WebP with transparency. Items added in `guide_check.json` (Ozob's Nose) use their record's `iconPath` (`UIIcon.<iconPath>`); `extract` and `cut` take weapon ids to do only those |
| 12. Hand-picked pins | `data/gamefiles/anchor_pins.json` (by hand) | Journal pins (`journal_pins.json`) and the world index (`where.py`) | Pins for the few weapons the automatic pass can't place (Divided We Stand, O'Five: their job objective's journal pin; Guts: the praying monks it lies next to). `build.py` applies them after `game_pins.json` |
| 13. Job unlocks | `quest_graph.py index`, then `quest_flow.py` (the full reader), then `quest_graph.py unlocks` | The 3,298 non-noise `.questphase` files: steps, links with their sockets, what each step checks and sets, which phase loads which file | `data/gamefiles/quest_graph.json` (each job's gates: what is true on every way to where it opens) and `data/gamefiles/unlocks.json` (those gates, stage rules for the rest, district and fixer per gig). No save data; `quest_flow.py check` tests them against your saves |
| 14. Herold Lowe's rules | `herold.py` | TweakDB `Vendors.BlackMarketer_HUB` (Herold, `Character.cz_stadium_black_market_01`): each `itemStock` entry's item and `generationPrereqs` (fact checks) | `data/gamefiles/herold.json`: the 36 iconics he stocks, each with its rule (facts besides `<item>_owned`) and its `<item>_owned` flag. The game's `vendor.script` (`Vendor.PlayerCanBuy`) checks the prereqs every time the shop opens and hides an iconic V holds |
| 15. Corrections | `data/gamefiles/guide_check.json` (by hand) | The quest scripts, scenes, journal pins and TweakDB, per entry (its `evidence`) | Fixes found by cross-checking a Steam community guide (2026-11-11): how-to texts, missable flags, map notes, Doom Doom's `lostIf` facts, and Ozob's Nose (a grenade: `Quality.IconicItem` without the `IconicWeapon` tag, so step 2 missed it). `build.py` applies it after `data/verified.json` |
| 16. Map markers | `poi_pins.py` | The cooked journals' `gameJournalPointOfInterestMappin` entries (path, icon `typedVariant`, `staticNodeRef`) and the cooked `03_night_city.poimappins` (base, then Phantom Liberty's copy, which replaces it): positions keyed by Murmur3 (seed `0x5EEDBA5E`) of the journal path; the quest index for which quest files switch each marker | `data/gamefiles/poi_pins.json`: 741 markers, 719 with a position: icon kind (Increased Criminal Activity, Gig, Side Job, NCPD...), the world node, and whether the map shows it by default (an `<id>_entry_mappin` / `<id>` pair shows the entrance until you go in). `quest_starts.py` makes a weapon's activity marker its pin |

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

Filters on top:
- **Random loot pools:** a loot table holding 3 or more of our weapons is ignored, e.g. `LootTables.Treasure_Airdrop_Loot`, the random treasure-airdrop pool.
- **Several positions in one source:** they're narrowed with the weapon's own job pins. If they still spread too far, no single pin is chosen. Placed copies more than 120 m apart are kept as **appearances** (see "Occasions" below), each with the job and place its world path names.
- **Crafting specs:** only a recipe that makes the weapon counts (`<recipe>.craftingResult`). A recipe that names it only in `hideOnItemsAdded` is another item's, hidden once V has this one. The Canto deck's spec hides when V has Erebus's, and pinning that table put Erebus 149 m from its own spec.
- **NPC spots** apply when they confirm our pin within 80 m, follow a same-spot partner, or, when our hand pin is only a rough area, lie within 50 m of the job's own map pins (Widow Maker: Nash at the Raffen Shiv ambush). A precise hand pin that disagrees stays for review: Murphy's Law's NPC spot is #kruger in Firestarter's deal phase, not the stadium market where you loot him.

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
python -I tools/gamefiles/quest_graph.py index           # then: quest_flow.py, quest_graph.py unlocks, quest_flow.py check
python -I tools/gamefiles/quest_graph.py scenes          # the facts each scene sets (raw scenes under D:/Tools/cp77_extract/scenes/raw)
python -I tools/gamefiles/quest_graph.py codefacts       # the fact names the exe, the compiled scripts and TweakDB name
python -I tools/gamefiles/herold.py                      # Herold Lowe's rules
python -I build.py data
python -I tools/gamefiles/crosscheck.py                 # our pins vs their own job's pins
```

## Quest starts (2026-11-09; map markers 2026-11-12)
- **Map marker first (2026-11-12):** if the weapon's activity has a map marker the game shows by default (`poi_pins.json`), that is the pin. The weapon is linked to it by exact id only: the activity code in the world node path of its item, container or boss (`...we_ep1_01_prefab.../#we_ep1_01_loot` -> `we_ep1_01`), or its journal job when the weapon is one of the job's steps. The marker must lie within 300 m of the weapon or 100 m of the job's first located objective. The weapon's own spot becomes the gold ◆ when it is more than 30 m away, whatever its kind. `build.py` checks that every such weapon sits on its marker.
- **Why:** the earlier passes pinned the weapon's own spot (`resolve_pins.py`) or the job's first objective (journal quests only). An Increased Criminal Activity has no journal job, only map markers, so Raiju was pinned in its loot room 215 m from the entrance marker the game's map shows.
- **Start pin:** otherwise a weapon tied to a job is pinned at the job's start. That's its first objective with a map position, skipping "Read the message…" steps; earlier pin-less objectives mean a call or message starts it.
- **Missable weapons** keep their own spot as `loc.drop`. The page shows it as a gold ◆ when the weapon is selected.
- **No separate start pin when:**
  - the start is within 100 m of the weapon; or
  - the weapon comes before the job's first place, e.g. finding Skippy starts Machine Gun.
- **Story NPCs in job pins** (communities): only their spots in the job's own phases count. If those spread more than 100 m, the pin has no position. This avoids averaging an NPC's spots across the whole story, as happened with Dum Dum in Second Conflict.

## Job unlocks: the full reader (2026-11-11)
`quest_flow.py` reads when each job opens from the quest scripts alone. Saves are only a test.
- **One graph of the game:** every non-noise questphase file is read (`quest_graph.QFile`: steps, links with the socket they leave and arrive at, each step's checks with their AND / OR / NOT logic, the facts it sets, the file or inline graph a phase runs). A link into a phase's socket goes into the sub-graph's input of that name; a link out of a phase's socket leaves from the sub-graph's output of that name. A phase that names a file runs that file (its embedded graph is only a copy of the sockets).
- **Where the game begins:** the four root files nothing loads (`cyberpunk2077`, `ep1`, the two tutorial files). About 500 other files nothing normal loads stay unreached; their jobs get the stage rules.
- **Not a way in:** side inputs named after a special start or a bug ticket ("Testing", "EP1_Standalone", "Handson_2020", "to_mq025", "CYB-656199_In"), and inputs named after a job that are only shortcuts into the graph's own flow ("Q003" in the prologue, "Q110" in Act 2). Inputs named after the file's own job or the first input's job (the lifepaths) stay.
- **What is true at each step** (a must-analysis, solved to its fixpoint): entering a job's file means it started; leaving a job's main phase, or a step that sets `<job>_done` / `_finished` / `_completed`, means it is done; past a pause, or out of a check's "True" output, its condition holds. An AND join waits for each of its sockets (any link into a socket will do); other merges need only what all their ways in share. An empty phase passes through.
- **Facts follow their setters,** in rounds until nothing changes: a fact check needs what is true at every reached step that sets the fact, leaving out steps reached only after a check on that same fact (`ep1_active` is also set inside a Phantom Liberty job). Facts no reached step sets (`cp77_new_game`, set by the engine) block nothing, except the never-set and weak ones in "Gig gates" below.
- **A job's gates:** what is true at every step where its journal entry switches on (`quests/.../<job>`), or where its main file starts; reduced to the jobs not implied by others.
- **Found on the way:** the root's "start at chapter" selector, wired into the prologue's and Act 2's shortcut inputs; the Dogtown gig manager's bug-fix checks (both answers load every gig); an AND join in Dog Eat Dog whose third socket is also fed by a test start; the empty last phase of the lifepath file.
- **Check:** `python -I tools/gamefiles/quest_flow.py check` (302 saves: 241 "finished" gates, none contradicted) and `s15_unlocks` (every finished job in the saves is open given the rest of its save).
- **Jobs in progress** still aren't read from saves: `activeQuests` is a list of 64-bit hashes that match neither FNV-1a 64 nor Murmur64A of journal paths, job codes or quest file paths.

## Pin accuracy and occasions (2026-11-12)
- **Why Genjiroh was off:** the game places it twice, as single-item tokens: on a desk in the Arasaka Estate (`north_oaks/loc_q113_arasaka_estate…/loc_q113_arasaka_estate_loot`, 27 m from the estate's security system) and at Play It Safe's parade (`japan_town/{loc_q112_parade_area}…`). With no job of its own to narrow them, the two spots 1 km apart made the placed source "ambiguous". So the hand pick (`data/locations/pick_north.json`) stayed, and it was the "Arasaka Estate" fast-travel point at the gate, 270 m from the desk.
- **Fix:** `resolve_pins.py` keeps far-apart placed copies as `appearances` in `game_pins.json`: position, the job and place its world path names (`loc_q113_arasaka_estate` → q113, "arasaka estate"; the innermost job code wins), and the node. `worldpos.World.tdb()` now returns each node's world path. Two weapons have them: Genjiroh, and Death and Taxes.
- **Death and Taxes:** Clouds during Ex-Factor, or Judy's apartment. `sq026_quest_bugfixes` (graph 80) waits for `sq026_02_done`. If V has fewer than one `Items.Preset_Nue_Maiko`, it turns on Judy's apartment's loot variant `var_maiko_weapon` and turns off the Clouds copy.
- **Occasions:** `data/gamefiles/occasions.json` (by hand) orders each weapon's appearances and gives each its words, its needs (with a requirement `fact` for one part of a job line: a save lists `sq026` only once all four of Judy's jobs are done) and its pin label. `build.py` builds `w.occ`, fails if an occasion matches no appearance, and warns about appearances with no entry. On the page each such card, and the map details, gets a toggle. The chosen occasion's words, needs and pin drive the card, the details and "Show on map", and switching in the details moves the selected pin. The weapon's status is its best occasion's (Genjiroh stays available after Play It Safe), and until you pick, the best one shows.
- **Stand-in pins:** `build.py` lists every pin that comes neither from the game files nor from a map marker and sits within 5 m of a fast-travel point or named landmark. These are stand-ins, not the weapon's spot. After this pass: Dying Night (Megabuilding H10: Atrium), Lizzie (Lizzie's Bar), Rasetsu (sniper nest), Murphy's Law (The Black Market), Kappa (Luxor High Wellness Spa). Scalpel's pin is Northside's centre, already labelled a rough area. Their items aren't placed in the world index: they come from loot tables on NPCs or entity templates (Plan B: `LootTables.q101_dex_corpse_gun`; Kappa: `LootTables.Ep1_ls_hlp_06`; Tsumetogi: `LootTables.sq026_lt_katana_hiromi`), quest hand-overs whose objective has no pin (Rasetsu), or story NPCs (Murphy's Law). The next source to add is loot tables inside entity templates and character records.
- **Check:** `s21_occasions` covers the pins on the placed copies, the toggle on the card and the map, Show on map per occasion, the best-occasion status with save facts, search by either place, and Erebus on its own spec.

## Gig gates (2026-11-12)
Gigs don't all open on location and story alone. Some wait for other gigs, a fixer's tally, or a scene inside a main job. Street cred is never checked, and level is checked only for the quality of Regina's reward. What the reader learned:
- **Scenes set facts.** `quest_graph.py scenes` reads every scene's `questSetVar_NodeType` steps (`scene_facts.json`: 3,189 of 7,639 scenes set facts), and a quest step that plays a scene sets what it sets. *Spy in the Jungle*, *Jason Foreman* and *Talent Academy* wait on `q303_hands_scene_done`, set only in Mr. Hands's scene at the Pyramid (`q303_04_mr_hands.scene`, during *Get It Together*).
- **Test scenes and files are skipped** (`NOISE`, now with `chicken` and `/tests/`): `sts_ep1_06_chicken_test.scene` sets `ep1_active`, and counting it opened Phantom Liberty without *Transmission*.
- **Ways are ranked** at every merge and among a check's alternatives:
  - *dead*: through a check on a `debug_` fact, or on a fact set only at steps nothing leads to inside graphs the game runs. Example: Regina's orphaned `sts_wat_kab_tier_3`, next to her reached tier steps. A setter in a file the reader never enters doesn't count; `q001_sts_tutorial` sets `sts_loop_start` and only `persistent_content` loads it.
  - *weak*: through a check on a fact nothing we read sets. That means no quest file, no scene, and no mention in the exe, the compiled scripts or TweakDB (`quest_graph.py codefacts`: 624 of 13,209 fact names are named there, such as `wanted_level`, `ep1_standalone`, the tutorials' facts and shard facts). Example: `sts_ep1_tier_2`. A fact the code names stays free.
  - Only the best-ranked ways count. So Dogtown's manager check "tier_2 **or** debug_sts_start **or** the Pyramid scene" means the Pyramid scene, and Regina's "tier_3 **or** tier_3_2" means tier_3_2 (19 gigs).
- **Fixers' tallies are count gates.** In `street_stories_new_fixer_loop` each fixer's counter (`wat_sts_counter`, …) is one "+1" step fed by one pause per gig. The pause waits on that gig's end facts (`hil_07_finished`, jpn_01's debrief or failed facts, `rey_09_finished` XOR `rey_09_target_died`). Each branch is one job: the one whose files set those facts. A check "counter ≥ N" becomes `{"count": N, "any": [the gigs]}`. Examples: *Concrete Cage Trap* needs 19 of Regina's 23 Watson gigs and *Kab 107*; the fixers' reward jobs need all their counted gigs; some Heywood and Santo Domingo gigs need 7–10 of their district's.
- **`<x>_finished` set in a job whose code ends in `_<x>` means that job is done** (`kab_107_finished`: `sts_wat_kab_107`).
- **Facts the page checks in a save** (`facts` per job): true on every way to its start, never reset, set inside the jobs its gates name, and not by the job itself. With a save's `sav.dat` loaded, a job whose facts aren't set yet stays locked ("Your save hasn't reached the point the game checks for it yet"), unless jobs past the save are ticked by hand. Facts from further back (`q105_*`, `ep1_active`) are left out: a Phantom Liberty quick start never sets them.
- **Phantom Liberty's quick start** (its root script) marks `mq024`, `sq018`, `sq025` and the main story done for its premade V. Its saves list `mq024` with no Watson gigs. `quick_start_done` in `quest_graph.json` lists them, and the save checks don't hold them to their gates.
- **Check:** `quest_flow.py check` (348 saves, every "done" gate and count gate: none contradicted). `s20_gig_gates` covers the gates, made-up saves with and without the Pyramid scene, Regina's tally on the card, and every local save's facts for its finished jobs.

## Save facts and Herold Lowe (2026-11-11)
- **Facts in a save:** `sav.dat` has a `FactsDB` node with several `FactsTable` children. Each: u32 node id, a packed count, then that many u32 fact-name hashes (FNV-1a 32 of the name, sorted) and as many i32 values. Checked on the newest local save: `q003_done` = 1, `ep1_active` = 1, `q003_active` = 0. Murmur3 and FNV-1a 64 don't match.
- **Herold's stock in a save:** the `ScriptableSystemsContainer` (`MarketSystem` -> `vendors` -> `stock`) lists all 36 iconics whatever the facts, items V owns included: the filter runs when the shop opens (`vendor.script`, `PlayerCanBuy`), not when the stock is made. So the rule, not the saved stock, says what he shows.
- **The Pickup (q003):** `q003_royce_dead` is set only in `q003_royce_bossfight` (after a hostile deal, `q003_combat_scenario`, or no deal, `q003_no_deal`); `q003_dumdum_dead` only in `q003_militech_combat` (after a peaceful deal). *Second Conflict* (`sq011_nancy`, node 276) plays `sq011_07a_royce`, the only scene that gives Dum Dum Doom Doom, only if none of the four is set.
- **Job states from facts:** `<job>_active` facts exist for only 42 of 321 jobs (none for gigs or NCPD jobs), so the page doesn't use them for jobs in progress.

## Map markers (2026-11-12)
- **Two files make a marker:** the journal entry (`points_of_interest/<group>/<id>`, `gameJournalPointOfInterestMappin`: icon in `mappinData.typedVariant`, world node in `staticNodeRef`) and the cooked position in `base/worlds/03_night_city/_compiled/default/03_night_city.poimappins` (`gameCookedPointOfInterestMappinData`: `journalPathHash` = Murmur3_32 of the path, seed `0x5EEDBA5E`, and `position`). Phantom Liberty ships its own copy of that file at the same path; it replaces the base one.
- **Increased Criminal Activity (Dogtown) = world encounters `we_ep1_01`, `we_ep1_05`, `we_ep1_17`**, icon `Zzz12_WorldEncounterVariant` (the three skulls). Each has `<id>_entry_mappin` at the entrance and `<id>` on its main loot. `ep1_world_encounters` switches the entrance marker on; the encounter's open-world loop swaps to the loot marker when you enter `#<id>_tr_whole_location` and back when you leave.
- **Not in the journal pins:** `journal_pins.py` reads only quest > objective > map pin entries, so these markers were never read before.
