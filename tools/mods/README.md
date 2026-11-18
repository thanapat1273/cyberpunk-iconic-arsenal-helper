# Modded weapons: the scanner

This fork of Iconic Arsenal also lists the iconic weapons that installed mods add. `modscan.py` reads each mod's own files, works out what each weapon is and where it comes from, and writes one data module per mod. `build.py` puts the modules on the page, behind the **Modded** filter.

- **Rerun any time:** when a mod is added, updated or removed.
- **Read-only:** the game folder and the mods are only read. Nothing from a mod is executed.
- **Every fact has a source:** the file, the line span or resource inside it, and the file's hash. `data/mods/EVIDENCE.md` lists them all.

## Run it

```
python -I tools/mods/modscan.py discover     # which tweak folders add iconic weapons, and is each one registered?
python -I tools/mods/modscan.py scan         # scan every registered mod (or: scan <key> ...)
python -I build.py data                      # put the result on the page
python -I tools/mods/stats.py check          # the stat reader against the game's own iconics
```

Needs the same tools as `tools/gamefiles/`: the WolvenKit 10 nightly CLI, the portable .NET 10 runtime, the world index (`sector_index.py`), PyYAML and Pillow.

## What goes where

| Path | What | In git |
|---|---|---|
| `data/mods/registry.json` | The mods to scan, and which installed files are each mod's | yes |
| `data/mods/notes/<key>.json` | What the files can't say: the mod page's hints and our own game-file checks, in our own words | yes |
| `data/mods/<key>.json` | The module the scan writes: weapons, sources, evidence, and the page's card entries | yes |
| `data/mods/EVIDENCE.md` | Every fact and where it was read, per weapon | yes |
| `local/mods/<key>/texts.json` | The mod's own in-game texts (description, iconic effect) | **no** |
| `img/mods/<id>.webp` | The mod's own icons, cut from its atlas | **no** |
| `local/mods-local.js` | The two above, packed by `build.py`; `index.html` loads it when it is there | **no** |
| `D:/Tools/cp77_extract/mods/<key>/` | The mod archives' data files, unbundled and converted (work folder) | outside the repo |

The mod authors' icons and texts stay out of git and out of the public copy (`site/`). They are rebuilt from the installed mod in seconds. Without them a card shows no picture and our own short effect summary from the notes.

## What the scan reads, step by step

1. **The mod's files** (`registry.json`): an install manifest (`label | path | sha256`) filtered by label, or an explicit `files` list. Every file is hashed; a file changed since the manifest is logged.
2. **Tweak files** (`tweakxl.py`): TweakXL YAML with the file and line span of every record. `$base` chains and list edits (`!append`, `!remove`, ...) are resolved on top of the game's TweakDB (`tools/gamefiles/tweakdb.py`).
3. **Which records are iconic weapons:** an `Items.` record that sets its own `displayName`, whose resolved `itemType` is a weapon, and whose resolved `tags` hold `IconicWeapon` (or whose `statModifiers` hold `Quality.IconicItem`).
   - **Family:** every other record cloned from it is the same weapon (an alias, a shop copy, a pickup copy). All of them count when a save's inventory is read. A copy that drops the `IconicWeapon` tag is a prop and doesn't count.
   - **Template:** a named iconic record that other weapons are cloned from and that nothing hands out is left out (More Iconic Knife's `MIK_Knife_Base`, named "test").
   - **Console code:** the family record named most like the weapon; of equals, a later alias over the first record (`Items.SJ_Dice` for `Items.SND_Dice`).
4. **Archives** (`wkit.py`): texts, icon atlases, streaming blocks and sectors are unbundled and converted to JSON once per archive hash.
5. **Texts:** the ArchiveXL file's `localization.onscreens`. A tweak names a text by its secondary key (`LocKey#SJ_x`, a bare key, `LocKey("x")`), its primary key, or the FNV-1a 64 number of the secondary key.
6. **Type and numbers:** class, type and Power/Tech/Smart from the resolved record. Magazine, shots per second and pellets come from the stat modifiers (`stats.py`), the same sum that gives the game's own 83 iconic guns their known numbers.
7. **Where it comes from:**
   - **Vendor:** a `Vendors.x` record whose `itemStock` gets one of the family's records. The level gate is the entry's `generationPrereqs` (a `Level` stat prereq in the game's TweakDB). The vendor's spot: the character whose `vendorID` is that vendor, at its default spot in the world index. The shop's name is the vendor record's own.
   - **Placed pickup:** the sectors listed by the streaming blocks the ArchiveXL file registers. A node that holds one of the family's TweakDBIDs is the pickup; its position is the node's. Sectors in the archive that no block lists are logged and ignored.
   - **Loot table:** a `LootTables.x` record that gets a family record. The spot is the game's container that uses that table (world index).
   - **Scripts:** a script that names a family record is logged; one that registers a Virtual Atelier store becomes a store source.
   - **Anything else** in the mod that names a family record (a recipe, a reward) is logged, so a new way of handing a weapon out is seen, not missed.
   - **Nothing:** the card says plainly that only the console command gives it.
8. **What is around each spot:** every named node of the game's world within 30 m. If most belong to one job, the weapon "lies inside that job's site". That is a lead, not a gate: the scan logs it until the notes say what it means (`requires`, or `"site": "not a gate: why"`).
9. **When it opens** (the card's "Needs"): the notes' `requires` when given; else its area, as the main page does for the game's own world loot (Watson after the prologue's rescue, Dogtown with Phantom Liberty, the rest with Act 2), plus the shop's level.

## Notes files

One per mod, keyed by the weapon's in-game name. All fields are optional.

| Field | Use |
|---|---|
| `effect` | Our own short summary. Used when the mod's in-game text isn't on this PC, and in the public copy |
| `page` | The mod page's own hint for this weapon, paraphrased |
| `hint`, `caveat` | Shown under "Where" (how to reach it; what you need) |
| `requires`, `missable`, `missableNote`, `minLevel` | Override the gate the scan works out |
| `site` | The reviewed answer to a job-site lead: `"not a gate: why"` |
| `pointName`, `place` | Names for the pin |
| `primary` | Which kind of source is the pin when there are several (`placed`, `loot`, `vendor`) |
| `console`, `include`, `storeNote` | Override the console code; keep a template; a line about a separate store |

`page` at the top says which page was read, when and how. `checks` records each thing verified in the game files: what, what was found, where, the date, and whether it was checked in game.

**Mod pages:** Nexus blocks plain fetches, so pages are read in the browser and the hints written into the notes by hand, in our own words. A page's text is never copied into the repo.

## Format facts learned on the first three mods

- **Old sector layout:** Extra Iconics' sectors are version 62. WolvenKit 10 reads them one field off: `nodeIdx` is garbage (0 or 278528 for every node), and the real index sits in the low 16 bits of the float `secondaryRefPointDistance` (`0x04000000`..`0x04000003` for a 4-node sector). The position (`transform.position`) reads correctly. `sector_items` uses the node index, then that field, then node order, and says which.
- **Loot tokens:** a placed single item is a `worldEntityNode` with `general_single_item_token.ent`; the item is `itemTDBID` (a number) in its instance data. TweakDBID = CRC32 of the record name, plus its length in the fifth byte.
- **`Off` is a string:** TweakXL's YAML has only `true`/`false`. PyYAML's default would read the visual tag `Off` as False.
- **Inline stat groups:** a mod removes a game stat group and appends a clone with an edited list (`$base: Items.Base_Shingen_Technical_Stats`, `statModifiers: [!append ...]`). The edits apply to the base group's list.
- **Iconic mods change magazine and fire rate through bonus stats:** `MagazineCapacityBonus` and `CycleTimeBonus` (fractions) on the mod part in the `IconicWeaponMod` slot.
- **Files found without a list:** the ArchiveXL files that name a resource in the icon atlas's folder, the archive beside each, and the script folder named like the tweak folder. For all three mods this finds exactly the manifest's files (9, 4 and 29).

## Toward the automatic mode

What already runs with no hand work: finding the weapon mods (`discover`), their files, the weapons, names, types, numbers, icons, in-game texts, vendors with level gates and spots, placed pickups, loot tables, the surroundings, console codes, and console-only cards.

What still needs a person, and why:

| Step | Why | What would remove it |
|---|---|---|
| A registry entry (key, name, version, link) | The files don't carry the Nexus id or version | `discover` already prints a draft entry; the link can be asked for once |
| The mod page's hints | Nexus blocks plain fetches | A saved copy of the page text per mod, or the Nexus API with the user's own key |
| Whether a job site gates access | The data shows the site, not the doors | Reading the job's scripts for door actions near the pickup, as done by hand for Gambiteer |
| Reaching the spot (a jump, a riddle) | Not in any file | Stays a note |
| Melee attack speed, damage | Not plain constants | The game's stat curves |

Sources this scan doesn't know yet (it logs anything that names a weapon record, so they show up): crafting recipes, quest rewards, items a quest script hands out, a mod's own quests.
