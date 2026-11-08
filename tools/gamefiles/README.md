# Job positions from the game files

These scripts read job map pins straight from the game's own data. That data is the same for every save; your save only decides which jobs are unlocked.

## What the data says
- **The quest journal** (`cooked_journal.journal`, in the base game and in `ep1`) lists every job, objective and map pin: 415 jobs and 5,948 pins.
  - A pin doesn't hold coordinates. It names a world node, such as `#ma_wbr_jpn_20_tr_map` or a full `$/03_night_city/...` path.
  - 128 pins name nothing. The game places those at runtime; Yinglong's job, `ma_hey_spr_11`, is one of them.
- **The quest streaming sectors** (`quest_*.streamingsector`, 2,306 files in `basegame_3_nightcity.archive`) list node refs in `nodeRefs[i]`, with each node's world position in `nodeData[i].Position`.
  - A journal pin resolves when its node's name, or the last `#segment` of its path, appears there.
- **Checks:**
  - Sovereign's and Buzzsaw's NCPD markers land 33 m from the centre of the jobs' enemies in the Stealthrunner data.
  - 15 of our pins sit within 100 m of a pin from their own job.

## Limits (2026-11-08, game 2.31, WolvenKit 9.1.0)
- **Exterior and interior sectors:** WolvenKit 9.1.0 can't read them for this game version; it hits an unknown world-node type. Pins whose nodes live there stay unresolved.
- **Quest sectors:** 171 of the 2,306 hit the same error.
- **Result:** 694 of 5,948 pins resolve, and 233 of 385 jobs have at least one resolved pin.
- **Matching our weapons:** only weapons whose job has a title can be matched. World loot, vendors and most Phantom Liberty items have none.

## Rebuild
Requirements:
- WolvenKit.Console 9.1.0 (github.com/WolvenKit/WolvenKit), which needs the .NET 10 runtime. A portable runtime works: set `DOTNET_ROOT` to its folder.
- Game files are only read. Extract into a folder outside the game folder; `D:\Tools\cp77_extract` is used below.

```
WK=D:\Tools\WolvenKit-9.1.0\WolvenKit.CLI.exe   (with DOTNET_ROOT=D:\Tools\dotnet-10.0.14)
G=<game>\archive\pc
WK unbundle G\content\basegame_4_gamedata.archive -o OUT -r "cooked_journal\.journal$"
WK unbundle G\ep1\ep1_2_gamedata.archive        -o OUT -r "cooked_journal\.journal$"
WK unbundle G\content\basegame_3_nightcity.archive -o OUT\sectors -r "quest_[0-9a-f]+\.streamingsector$"
WK unbundle G\content\lang_en_text.archive      -o OUT -r "onscreens\.json$"
WK unbundle G\ep1\lang_en_text.archive          -o OUT\ep1_lang -r "onscreens\.json$"
WK convert s <each journal, the sectors folder, each onscreens.json>
python -I tools/gamefiles/refindex.py OUT/sectors OUT/refindex_quest.json
python -I tools/gamefiles/journal_pins.py OUT OUT/refindex_quest.json data/gamefiles/journal_pins.json
python -I tools/gamefiles/crosscheck.py
```

## Output
- **`data/gamefiles/journal_pins.json`:** per job, its in-game title, type, district and objectives, with each pin's id, node ref and position (or `null`).
- **`data/gamefiles/crosscheck.json`:** per pinned weapon, the matched job keys and the distance to the nearest resolved pin of that job, with the objective it belongs to.

Verdicts:

| Verdict | Meaning |
|---|---|
| agrees | Within 100 m of a pin from its job |
| near | 100–300 m |
| far | Over 300 m |
| no positions | The job's pins are in sectors we can't read yet |
| no job match | The weapon has no named job |

"far" usually means only other stages of a long job resolved. For example, only "Take the suit" resolved of The Heist's 116 objectives.
