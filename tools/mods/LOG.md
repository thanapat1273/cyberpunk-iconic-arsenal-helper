# Scanner log

What each run met, how it was settled and how that was checked. Newest first. The rules that came out of it are in [`README.md`](README.md); every weapon's facts are in [`data/mods/EVIDENCE.md`](../../data/mods/EVIDENCE.md).

## 2026-11-19: first run (Extra Iconics 2.3.2, More Iconic Knife 1.4.5, Kodama 1.2)

**Result:** 28 weapons (19 + 8 + 1). 27 have a pin; Kodama is console command only. 19 shop entries on 11 vendors, 8 placed pickups, 1 loot table. All 28 icons cut, all in-game texts found.

**Checked against other work:**
- **Positions and level gates** match `Extra-Iconics/WEAPON-LOCATIONS.md`, which another session worked out by hand on 2026-11-17: all 9 pickup and loot spots and all 10 vendor spots to 0.1 m, and every level gate.
- **Files found without a list** match the install manifests exactly: 29, 9 and 4 files.
- **The stat sum** gives the wiki's magazine and fire rate for all 83 of the game's own iconic guns (`stats.py check`).
- **The user's newest save** holds three More Iconic Knife knives (Green Spear, Thunderbolt, DX Homura). The page reads them as Owned from the item IDs the scan computed, and a second reader in `s16_owned_from_save` agrees.

**Problems, in the order they came up:**

| # | What went wrong | Cause | Settled by | Checked how |
|---|---|---|---|---|
| 1 | More Iconic Knife gave 13 weapons, 5 of them named "test" | Its five `MIK_*_Base` records have their own name and are iconic, but are only templates | A named iconic record that other weapons are cloned from and that nothing hands out is left out, and logged | The 8 left are the 8 the mod page lists |
| 2 | Raijin was pinned at (0, 0) | The sector's `nodeIdx` is 0 for all four nodes: version 62 sectors read one field off in WolvenKit 10 | The real index is in the low 16 bits of the float `secondaryRefPointDistance` | The four values are `0x04000000`..`0x04000003`; in Slice's sector `0x03000000`..`0x03000002`; the pickup's position then equals the hand-made list's |
| 3 | The knives' effect texts were empty | Their tweak names texts by number (`LocKey#1164828636449643598`): the FNV-1a 64 of the secondary key | Texts are indexed by secondary key, primary key and that number | All 8 effect texts found |
| 4 | Net Hound's console code came out as `Items.Preset_NetHound` | `Items.SJ_NetHound` isn't a bare alias: it also swaps a part | The code is the family record named most like the weapon; of equals, a later record over the first | All 19 match the codes on the mod page |
| 5 | Tzijimura had no icon | It reuses a game icon (`item_icons1.inkatlas`) | An atlas that isn't in the mod is looked up in the game icons `tools/gamefiles/icons.py` has extracted | Icon cut |
| 6 | Flying Guillotine was typed "Sword" | `Wea_LongBlade` with the `Throwable` evolution | A blade the game throws is a throwing knife | It sits with the mod's other seven knives under Throwables |
| 7 | "It lies at the site of New Dawn Fades" on Ghost Blade's card | The plaques around it are named `q204_*` | A job site is a lead: it is worded on the card only when the notes make that job the requirement | Gambiteer keeps its line; Ghost Blade, Slice and Net Ram don't |
| 8 | Tzijimura had no numbers | The mod removes a stat group and appends an inline clone with an edited list | The edits apply to the cloned group's list | 6.7 shots/s, 30 rds, as the Shingen |
| 9 | 17 of the game's 83 iconic guns didn't match the wiki (Problem Solver: 40 rds, not 90) | Iconic mods scale magazine and cycle time through `MagazineCapacityBonus` and `CycleTimeBonus`; and the wiki rounds (12.5 shots/s is written 13) | Both stats are in the sum; the check allows for the wiki's rounding | 83 of 83 match |
| 10 | A literal `\n` in an effect text | The texts mark a line break that way | Replaced by a space | Danger Room's card |
| 11 | `s11_byo_chat` logged 3 console errors | Its test server answers every request with the page, also `local/mods-local.js` | The server serves that file | 0 errors |
| 12 | `s16_owned_from_save` counted wrong | The newest save holds modded knives; the chip and the Owned tile count only what is shown | The test expects the game's own while Modded is off, and all of them while it is on | 11 of 11 |

**Found in the game files, not in the mods:**
- **Gambiteer and its gig.** The gig's scripts apply `ForceDisabled` to `#hil_07_dvc_door_casino` after checking `hil_07_finished == 1` (`sts_wbr_hil_07_bugfixing.questphase`, phase 4). The pickup is about 3 m from the gig's safe. A player's open report on the mod page (31 Jan 2026) says the same. So the card: during *Gig: Tyger and Vulture*, missable.
- **Ghost Blade's height.** 2.8 m from Johnny Silverhand's plaque on the map, 11.1 m above it. Nothing named in the game's world data is at that height within 14 m. The mod places a vinyl record mesh with it.
- **Net Hound's level.** The mod page says 41; the stock entry uses the level 25 tier.
- **The mod page says 17 weapons;** the files define 19.

**Not checked in game:** every position is from the files. Worth a look in game: Raijin (the mod adds three crates near it, higher up), Ghost Blade (how you see or reach it), and whether Coach Fred shows the knives (some players on the mod page said he didn't).
