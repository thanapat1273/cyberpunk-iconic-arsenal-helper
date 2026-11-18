# Modded weapons: what was read, and where

Written by `tools/mods/modscan.py scan`. Don't edit by hand: rerun the scan.

Every line is one fact and the place it was read from. File paths are relative to the game folder; `archive :: path` is a file inside a mod archive; the 16 characters after a file are the start of its SHA-256 at scan time.

## Extra Iconics 2.3.2 (https://www.nexusmods.com/cyberpunk2077/mods/15889)

- Scanned 2026-11-19: 29 files (20 tweak files, 239 records), 19 iconic weapons.
- Files vs the install manifest: all unchanged.
- Mod page (`data/mods/notes/extra-iconics.json`): read 2026-11-19; description and bug reports read in the browser (Nexus blocks plain fetches); the page showed version 2.3.2, last updated 6 Nov 2026.
  - Page: The summary says 17 weapons; its list has 18 entries (Scylla & Charybdis are one entry, two weapons). The files define 19.
  - Page: It gives one location hint per weapon; the hints are paraphrased per weapon below.
  - Page: Level gates on the page: 9 (Tzijimura), 17 (High Doom, Firestorm), 25 (PS-11A, Desert Snake, Dice), 41 (Net Hound). The files agree except Net Hound: its stock entry uses the level 25 tier.
  - Page: Bug report 'Gambiteer unobtainable without code' (31 Jan 2026, status 'Being looked at'): a player found the doors to its underground area locked after finishing the gig Tyger and Vulture.
- Checked in the game files (2026-11-19): **Gambiteer can't be reached once Gig: Tyger and Vulture is finished.** The gig's own scripts disable the casino door (#hil_07_dvc_door_casino, action ForceDisabled) once the fact hil_07_finished is 1. Gambiteer's pickup lies inside the gig's site, about 3 m from its safe (#sts_hil_07_final_loot). Where: game quest scripts base/open_world/street_stories/westbrook/charter_hill/sts_wbr_hil_07/phase/sts_wbr_hil_07_bugfixing.questphase (phase 4: check hil_07_finished == 1, two steps before the door action) and ..._ow.questphase (phase 5, node 29); world index refs within 30 m of the pickup. In game: not checked in game.
- Checked in the game files (2026-11-19): **Ghost Blade is above Johnny Silverhand's plaque, not beside it.** The pickup is 2.8 m from #q204_johnny_plaque on the map but 11.1 m higher (pickup z 135.3, plaque z 124.2). Nothing named in the game's world data sits at the pickup's height within 14 m. The mod places a vinyl record mesh with it. Where: mod sector seijax\iconic_weapons\streaming\ghost_sword\ghost_sword.streamingsector (2 nodes); world index refs and templates. In game: not checked in game: how you see or reach it is the riddle.
- Checked in the game files (2026-11-19): **Four weapons switch fire mode with a key.** The tag ManualTriggerSwap is on Desert Snake, Firestorm, Mercy and Thunderstrike; Trigger Mode Control reads it. Where: r6/tweaks/SeijaxIconics/DesertSnake.yaml, Firestorm.yaml, Mercy.yaml, Thunderstrike.yaml.
- Scan note: sectors in archive/pc/mod/ExtraIconics.archive that no streaming block lists (the game doesn't load them): seijax\iconic_weapons\streaming\ghost_sword\ghost_sword_chippin_in.streamingsector, seijax\iconic_weapons\streaming\slice\slice_backup.streamingsector

### Danger Room (`Items.SJ_DangerRoom`)

- Records: `Items.SJ_DangerRoom`, `Items.SJ_DangerRoom_Shop`
- Page entry: SMG, Prologue; needs q001 done; pin (-1209.0, 2047.8).
- its own iconic weapon record Items.SJ_DangerRoom — `r6/tweaks/SeijaxIconics/DangerRoom.yaml` lines 48-140 (1c7fac956aed8331)
- name "Danger Room" (text key SJ_DangerRoom_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_SubmachineGun, cloned from the game's Items.Preset_Saratoga_Arasaka_2077 ("Shigure") — `r6/tweaks/SeijaxIconics/DangerRoom.yaml` lines 48-140 (1c7fac956aed8331)
- icon part "sj_dangerroom" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/DangerRoom.yaml` lines 48-140 (1c7fac956aed8331)
- numbers: 3.9 shots/s · 50 rds · 7 pellets (the sum of its stat modifiers: burst add 1; cycle add 0.06 add 0 add 0.2; cycleBonus add 0; mag add 50 add 0; magBonus add 0; pellets add 1 add 6) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.wat_kab_gunsmith_01 ("Straight Shooters", Gunsmith): stock entry for Items.SJ_DangerRoom_Shop, at any level, always in stock — `r6/tweaks/SeijaxIconics/DangerRoom.yaml` lines 149-155 (1c7fac956aed8331)
- the vendor is Character.wat_kab_gunsmith_01, who stands at (-1209.0, 2047.8, 7.8) (spot #wat_kab_ws_gun_trainer_01_idle, phase "default") — `the game's world index (communities) + TweakDB Character.wat_kab_gunsmith_01.vendorID`
- The page says: Kabuki's gunshop. — `data/mods/notes/extra-iconics.json` (mod page)

### Desert Snake (`Items.SJ_DesertSnake`)

- Records: `Items.SJ_Desert_Snake`, `Items.SJ_DesertSnake`, `Items.SJ_DesertSnake_Shop`
- Page entry: Pistol, Act 2, level 25+; needs q101 open; pin (572.0, -2203.4).
- its own iconic weapon record Items.SJ_Desert_Snake — `r6/tweaks/SeijaxIconics/DesertSnake.yaml` lines 158-222 (cc714858ac4c8567)
- name "Desert Snake" (text key SJ_DesertSnake_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Handgun, cloned from the game's Items.Preset_Nue_Arasaka_2020 ("Tamayura") — `r6/tweaks/SeijaxIconics/DesertSnake.yaml` lines 158-222 (cc714858ac4c8567)
- icon part "sj_deserts" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/DesertSnake.yaml` lines 158-222 (cc714858ac4c8567)
- numbers: 2.5 shots/s · 8 rds (the sum of its stat modifiers: burst add 1; cycle add 0.4 add 0; cycleBonus add 0; mag add 8 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.std_rcr_gunsmith_01 ("Gun Vendor", Gunsmith): stock entry for Items.SJ_DesertSnake_Shop, from level 25, always in stock — `r6/tweaks/SeijaxIconics/DesertSnake.yaml` lines 234-241 (cc714858ac4c8567)
- the vendor is Character.std_rcr_gunsmith_01, who stands at (572.0, -2203.4, 35.4) (spot #std_rcr_ws_gunsmith_01, phase "default") — `the game's world index (communities) + TweakDB Character.std_rcr_gunsmith_01.vendorID`
- The page says: Rancho Coronado's gunshop, from level 25. — `data/mods/notes/extra-iconics.json` (mod page)

### Dice (`Items.SJ_Dice`)

- Records: `Items.SND_Dice`, `Items.SJ_Dice`, `Items.SJ_Dice_Shop`
- Page entry: Pistol, Act 2, level 25+; needs q101 open; pin (-2440.7, -2401.4).
- its own iconic weapon record Items.SND_Dice — `r6/tweaks/SeijaxIconics/Dice.yaml` lines 178-234 (c5c9a80842499890)
- name "Dice" (text key SJ_Dice_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Handgun, cloned from the game's Items.Preset_Lexington_Default ("M-10AF Lexington") — `r6/tweaks/SeijaxIconics/Dice.yaml` lines 178-234 (c5c9a80842499890)
- icon part "sj_dice" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Dice.yaml` lines 178-234 (c5c9a80842499890)
- numbers: 8 shots/s · 20 rds (the sum of its stat modifiers: burst add 1; cycle add 0.125 add 0; cycleBonus add 0; mag add 20 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.pac_wwd_gunsmith_01 ("Gun Vendor", Gunsmith): stock entry for Items.SJ_Dice_Shop, from level 25, always in stock — `r6/tweaks/SeijaxIconics/Dice.yaml` lines 246-251 (c5c9a80842499890)
- the vendor is Character.pac_wwd_guns_01, who stands at (-2440.7, -2401.4, 16.7) (spot #pac_wwd_guns_01_ws, phase "A") — `the game's world index (communities) + TweakDB Character.pac_wwd_guns_01.vendorID`
- The page says: Pacifica's gunshop, from level 25. — `data/mods/notes/extra-iconics.json` (mod page)

### Firestorm (`Items.SJ_Firestorm`)

- Records: `Items.SJ_Preset_Firestorm`, `Items.SJ_Firestorm`, `Items.SJ_Firestorm_Shop`
- Page entry: Assault Rifle, Prologue, level 17+; needs q001 done; pin (-1714.1, 2223.5).
- its own iconic weapon record Items.SJ_Preset_Firestorm — `r6/tweaks/SeijaxIconics/Firestorm.yaml` lines 103-166 (c9a1f469b9132bdc)
- name "Firestorm" (text key SJ_Firestorm_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Rifle, cloned from the game's Items.Preset_Ajax_Default ("M251s Ajax") — `r6/tweaks/SeijaxIconics/Firestorm.yaml` lines 103-166 (c9a1f469b9132bdc)
- icon part "sj_firestorm" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Firestorm.yaml` lines 103-166 (c9a1f469b9132bdc)
- numbers: 2.51 shots/s · 30 rds (the sum of its stat modifiers: burst add 1; cycle add 0.133 add 0; cycleBonus add 0 add 2; mag add 30 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.wat_nid_foodshop_02 ("Totentanz", Food): stock entry for Items.SJ_Firestorm_Shop, from level 17, always in stock — `r6/tweaks/SeijaxIconics/Firestorm.yaml` lines 178-184 (c9a1f469b9132bdc)
- the vendor is Character.wat_nid_foodshop_02, who stands at (-1714.1, 2223.5, 86.2) (spot #wat_nid_ws_foodshop_02, phase "default") — `the game's world index (communities) + TweakDB Character.wat_nid_foodshop_02.vendorID`
- The page says: the Totentanz's bartender, from level 17. — `data/mods/notes/extra-iconics.json` (mod page)

### Gambiteer (`Items.SJ_Gambiteer`)

- Records: `Items.SJ_Gambiteer`, `Items.SJ_Gambiteer_Pickup`
- Page entry: Double-barrel shotgun, Act 2; needs sts_wbr_hil_07 active; pin (-51.0, -281.1).
- its own iconic weapon record Items.SJ_Gambiteer — `r6/tweaks/SeijaxIconics/Gambiteer.yaml` lines 73-125 (d9ae2b4178f1ea70)
- name "Gambiteer" (text key SJ_Gambiteer_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_ShotgunDual, cloned from the game's Items.Preset_Palica_Default ("DB-4 Palica") — `r6/tweaks/SeijaxIconics/Gambiteer.yaml` lines 73-125 (d9ae2b4178f1ea70)
- icon part "sj_gambiteer" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Gambiteer.yaml` lines 73-125 (d9ae2b4178f1ea70)
- numbers: 5 shots/s · 2 rds · 16 pellets (the sum of its stat modifiers: burst add 1; cycle add 0.2 add 0; cycleBonus add 0; mag add 2 add 0; magBonus add 0; pellets add 16) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- placed in the world at (-51.0, -281.1, 0.8): general_single_item_token.ent holding Items.SJ_Gambiteer_Pickup; loaded always (no quest condition) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\gambiteer\gambiteer.streamingsector` (9e7ecda81918f28f), node 0 of 1 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- it lies inside a job's site: 468 of the 718 named world nodes within 30 m belong to sts_wbr_hil_07 (Gig: Tyger and Vulture) — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- the notes make that job its requirement — `data/mods/notes/extra-iconics.json`
- nearest named things: #hil_07_tr_bouncer_attack 2.9 m away; #sts_hil_07_final_loot 2.9 m away, 1.7 m higher; #hil_07_dvc_camera_003 3.0 m away, 2.9 m higher; #hil_07_tr_den_trigger_001 4.2 m away — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page says: at the site of the gig Tyger and Vulture. — `data/mods/notes/extra-iconics.json` (mod page)
- It lies in the den under the casino, about 3 m from the gig's safe. Search the den before you leave. — `data/mods/notes/extra-iconics.json` (notes, hint)
- The gig's own script disables the casino door once the gig is finished, and a player's open bug report on the mod page (31 Jan 2026) says the den can't be reached after that. Then only the console code gets it. — `data/mods/notes/extra-iconics.json` (notes, why it can be missed)

### Ghost Blade (`Items.SJ_GhostBlade`)

- Records: `Items.SJ_GhostBlade`, `Items.SJ_GhostBlade_Off`, `Items.SJ_GhostBlade_Pickup`
- Page entry: Katana, Act 2; needs q101 open; pin (246.0, 615.8).
- its own iconic weapon record Items.SJ_GhostBlade — `r6/tweaks/SeijaxIconics/GhostBlade.yaml` lines 141-173 (a144e9fca436dda3)
- name "Ghost Blade" (text key SJ_GhostBlade_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Katana, cloned from the game's Items.Preset_Katana_Default ("Katana") — `r6/tweaks/SeijaxIconics/GhostBlade.yaml` lines 141-173 (a144e9fca436dda3)
- icon part "sj_ghostblade" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/GhostBlade.yaml` lines 141-173 (a144e9fca436dda3)
- placed in the world at (246.0, 615.8, 135.3): general_single_item_token.ent holding Items.SJ_GhostBlade_Pickup; loaded always (no quest condition); placed with it: worldMeshNode — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\ghost_sword\ghost_sword.streamingsector` (9e7ecda81918f28f), node 0 of 2 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- it lies inside a job's site: 17 of the 19 named world nodes within 30 m belong to q204 (New Dawn Fades) — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- the notes on that site: not a gate: the q204 nodes around it are the Columbarium's plaques (the epilogue's scene uses them), which stand there all game — `data/mods/notes/extra-iconics.json`
- nearest named things: #q204_johnny_plaque 2.8 m away, 11.1 m lower; #q204_alt_plaque 3.2 m away, 11.3 m lower; #gloria_martinez_plaque 12.2 m away, 11.7 m lower; #david_martinez_plaque 12.2 m away, 10.9 m lower — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page gives only a riddle (the same one as the item's in-game description) and says it's worth the search. — `data/mods/notes/extra-iconics.json` (mod page)
- North Oak Columbarium: the pickup is straight above Johnny Silverhand's plaque, about 11 m higher than the plaque. How you see or reach it is the riddle; it isn't checked in game. — `data/mods/notes/extra-iconics.json` (notes, hint)

### High Doom (`Items.SJ_HighDoom`)

- Records: `Items.Preset_High_Doom`, `Items.SJ_HighDoom`, `Items.SJ_HighDoom_Shop`
- Page entry: Revolver, Prologue, level 17+; needs q001 done; pin (-1022.7, 1440.8).
- its own iconic weapon record Items.Preset_High_Doom — `r6/tweaks/SeijaxIconics/HighDoom.yaml` lines 188-250 (714ea93207663595)
- name "High Doom" (text key SJ_HighDoom_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Revolver, cloned from the game's Items.Preset_Overture_Default ("Overture") — `r6/tweaks/SeijaxIconics/HighDoom.yaml` lines 188-250 (714ea93207663595)
- icon part "sj_highdoom" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/HighDoom.yaml` lines 188-250 (714ea93207663595)
- numbers: 2.5 shots/s · 8 rds (the sum of its stat modifiers: burst add 1; cycle add 0.4 add 0; cycleBonus add 0; mag add 6 add 0; magBonus add 0 add 0.34; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.wat_kab_junkshop_01 ("Frank's Emporium", Junk): stock entry for Items.SJ_HighDoom_Shop, from level 17, always in stock — `r6/tweaks/SeijaxIconics/HighDoom.yaml` lines 262-267 (714ea93207663595)
- the vendor is Character.wat_kab_junkshop_01, who stands at (-1022.7, 1440.8, 16.5) (spot #wat_kab_junk_01_ws_default, phase "default") — `the game's world index (communities) + TweakDB Character.wat_kab_junkshop_01.vendorID`
- The page says: Frank's Emporium in Kabuki, from level 17. — `data/mods/notes/extra-iconics.json` (mod page)

### Mercy (`Items.SJ_Mercy`)

- Records: `Items.SJ_Mercy`, `Items.SJ_Mercy_Pickup`
- Page entry: Assault Rifle, Act 2; needs q101 open; pin (-985.7, -4420.6).
- its own iconic weapon record Items.SJ_Mercy — `r6/tweaks/SeijaxIconics/Mercy.yaml` lines 150-235 (28f26ff6e6a548ca)
- name "Mercy" (text key SJ_Mercy_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Rifle, cloned from the game's Items.Preset_Masamune_Arasaka_2020 ("Nowaki") — `r6/tweaks/SeijaxIconics/Mercy.yaml` lines 150-235 (28f26ff6e6a548ca)
- icon part "sj_mercy" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Mercy.yaml` lines 150-235 (28f26ff6e6a548ca)
- numbers: 4 shots/s · 21 rds (the sum of its stat modifiers: burst add 1; cycle add 0.25 add 0; cycleBonus add 0; mag add 21 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- placed in the world at (-985.7, -4420.6, 65.0): general_single_item_token.ent holding Items.SJ_Mercy_Pickup; loaded always (no quest condition) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\mercy\mercy.streamingsector` (9e7ecda81918f28f), node 0 of 1 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- nearest named things: #bls_ina_se5_junkshop_01_ws_client_002 1.2 m away; #bls_ina_se5_junkshop_01_ws_client_001 2.1 m away; #bls_ina_junk_se5_01_tr_interior 2.5 m away; #bls_sm_ina_se5_junkshop_01 2.7 m away — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page says: near the junk vendor of Jackson Plains. — `data/mods/notes/extra-iconics.json` (mod page)
- It lies inside the junk shop, about 1 m from where its customers stand. — `data/mods/notes/extra-iconics.json` (notes, hint)

### Mistifier (`Items.SJ_Mistifier`)

- Records: `Items.SJ_Mistifier`, `Items.SJ_Mistifier_Pickup`
- Page entry: SMG, Act 2; needs q101 open; pin (-242.6, -33.4).
- its own iconic weapon record Items.SJ_Mistifier — `r6/tweaks/SeijaxIconics/Mistifier.yaml` lines 58-111 (7953bc99013f853b)
- name "Mistifier" (text key SJ_Mistifier_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_SubmachineGun, cloned from the game's Items.Preset_Senkoh_Default ("Senkoh LX") — `r6/tweaks/SeijaxIconics/Mistifier.yaml` lines 58-111 (7953bc99013f853b)
- icon part "sj_mistifier" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Mistifier.yaml` lines 58-111 (7953bc99013f853b)
- numbers: 15.4 shots/s · 30 rds (the sum of its stat modifiers: burst add 1; cycle add 0.13 add 0; cycleBonus add 0 add -0.5; mag add 30 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- placed in the world at (-242.6, -33.4, 1.4): general_single_item_token.ent holding Items.SJ_Mistifier_Pickup; loaded always (no quest condition) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\mistifier\mistifier.streamingsector` (9e7ecda81918f28f), node 0 of 1 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- nearest named things: #wbr_hil_ws_wech_01_237 1.4 m away, 5.8 m higher; #wbr_hil_clothingshop_01_ws_020 1.7 m away; #wbr_hil_clothingshop_01_ws_janitor_004 2.0 m away; #wbr_hil_clothingshop_01_ws_manager_001 2.6 m away — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page says: forgotten in Charter Hill's shopping area. — `data/mods/notes/extra-iconics.json` (mod page)
- It lies at the Charter Hill clothing shop, on the same floor as the shop's staff. — `data/mods/notes/extra-iconics.json` (notes, hint)

### Net Hound (`Items.SJ_NetHound`)

- Records: `Items.Preset_NetHound`, `Items.SJ_NetHound`, `Items.SJ_NetHound_Shop`
- Page entry: Sniper Rifle, Act 2, level 25+; needs q101 open; pin (-354.5, 1366.7).
- its own iconic weapon record Items.Preset_NetHound — `r6/tweaks/SeijaxIconics/NetHound.yaml` lines 143-166 (a94b82c32e25332c)
- name "Net Hound" (text key SJ_NetHound_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_SniperRifle, cloned from the game's Items.Preset_Ashura_Default ("Ashura") — `r6/tweaks/SeijaxIconics/NetHound.yaml` lines 143-166 (a94b82c32e25332c)
- icon part "sj_nethound" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/NetHound.yaml` lines 143-166 (a94b82c32e25332c)
- numbers: 1.67 shots/s · 1 rds (the sum of its stat modifiers: burst add 1; cycle add 0.6 add 0; cycleBonus add 0; mag add 1 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.wbr_jpn_netrunner_01 ("Netrunner", SkillTrainer): stock entry for Items.SJ_NetHound_Shop, from level 25, always in stock — `r6/tweaks/SeijaxIconics/NetHound.yaml` lines 223-228 (a94b82c32e25332c)
- the vendor is Character.wbr_jpn_netrun_01, who stands at (-354.5, 1366.7, 42.1) (spot #wbr_jpn_netrun_01_ws, phase "default") — `the game's world index (communities) + TweakDB Character.wbr_jpn_netrun_01.vendorID`
- The page says: the netrunner shop in Japantown, from level 41. The mod's stock entry uses the level 25 tier, so the files say 25. — `data/mods/notes/extra-iconics.json` (mod page)

### Net Ram (`Items.SJ_NetRam`)

- Records: `Items.Preset_NetRam`, `Items.SJ_NetRam`, `Items.SJ_NetRam_Pickup`
- Page entry: Sniper Rifle, Act 2; needs q101 open; pin (-3217.6, -3453.2).
- its own iconic weapon record Items.Preset_NetRam — `r6/tweaks/SeijaxIconics/NetRam.yaml` lines 69-90 (9b782547bc9c0a6b)
- name "Net Ram" (text key SJ_NetRam_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_SniperRifle, cloned from the game's Items.Preset_Ashura_Default ("Ashura") — `r6/tweaks/SeijaxIconics/NetRam.yaml` lines 69-90 (9b782547bc9c0a6b)
- icon part "sj_netram" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/NetRam.yaml` lines 69-90 (9b782547bc9c0a6b)
- numbers: 1.67 shots/s · 1 rds (the sum of its stat modifiers: burst add 1; cycle add 0.6 add 0; cycleBonus add 0; mag add 1 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.BlackMarketer_HUB ("Herold", Market): stock entry for Items.SJ_NetRam_Pickup, from level 17, always in stock, only with EP1 — `r6/tweaks/SeijaxIconics/NetRam.yaml` lines 160-165 (9b782547bc9c0a6b)
- the vendor is Character.cz_stadium_black_market_01, who stands at (-1400.7, -2007.4, 71.9) (spot #cz_stadium_ws_black_market_01, phase "A") — `the game's world index (communities) + TweakDB Character.cz_stadium_black_market_01.vendorID`
- added to the loot table LootTables.Loot_ma_bls_ina_se5_19 (drop chance 1) — `r6/tweaks/SeijaxIconics/NetRam.yaml` lines 147-154 (9b782547bc9c0a6b)
- that loot table is on a body at (-3217.6, -3453.2, 68.0): #ma_bls_ina_se5_19_loot — `the game's world index (ids), sector exterior_-51_-54_1_0, base\gameplay\loot\containers\bodies\mb_corpse_container.ent`
- it lies inside a job's site: 19 of the 32 named world nodes within 30 m belong to ma_bls_ina_se5_19 — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- the notes on that site: not a gate: an NCPD Scanner site is open ground, and the body's container is placed with it — `data/mods/notes/extra-iconics.json`
- nearest named things: #ma_bls_ina_se5_19_loot 0.0 m away; #ma_bls_ina_se5_19_tr 0.1 m away, 1.5 m lower; #ma_bls_ina_se5_19 0.1 m away — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page says: at the site of an op gone wrong, in Biotechnica Flats. — `data/mods/notes/extra-iconics.json` (mod page)
- The body lies at an NCPD Scanner site (the game's activity ma_bls_ina_se5_19), next to a shard case. — `data/mods/notes/extra-iconics.json` (notes, hint)

### PS-11A Plasma Gun (`Items.SJ_PlasmaShotgun`)

- Records: `Items.Preset_PlasmaShotgun`, `Items.SJ_PlasmaShotgun`, `Items.SJ_PlasmaShotgun_Shop`
- Page entry: Shotgun, Act 2, level 25+; needs q101 open; pin (1677.8, -776.0).
- its own iconic weapon record Items.Preset_PlasmaShotgun — `r6/tweaks/SeijaxIconics/PlasmaShotgun.yaml` lines 172-225 (4f6801b94c0f6549)
- name "PS-11A Plasma Gun" (text key SJ_PS11A_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Shotgun, cloned from the game's Items.Preset_Carnage_Default ("Carnage") — `r6/tweaks/SeijaxIconics/PlasmaShotgun.yaml` lines 172-225 (4f6801b94c0f6549)
- icon part "sj_plasmashotgun" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/PlasmaShotgun.yaml` lines 172-225 (4f6801b94c0f6549)
- numbers: 0.8 shots/s · 1 rds (the sum of its stat modifiers: burst add 1; cycle add 1.25 add 0; cycleBonus add 0; mag add 1 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.bls_ina_se1_gunsmith_02 ("Gun Vendor", Gunsmith): stock entry for Items.SJ_PlasmaShotgun_Shop, from level 25, always in stock — `r6/tweaks/SeijaxIconics/PlasmaShotgun.yaml` lines 237-242 (4f6801b94c0f6549)
- the vendor is Character.bls_ina_se1_gunsmith_02, who stands at (1677.8, -776.0, 50.4) (spot #bls_ina_se1_ws_gunsmith_02, phase "default") — `the game's world index (communities) + TweakDB Character.bls_ina_se1_gunsmith_02.vendorID`
- The page says: the gun shop outside the Sunset Motel, from level 25. — `data/mods/notes/extra-iconics.json` (mod page)

### Raijin (`Items.SJ_Raijin`)

- Records: `Items.SJ_Raijin`
- Page entry: Pistol, Prologue; needs q001 done; pin (-2095.1, 2559.2).
- its own iconic weapon record Items.SJ_Raijin — `r6/tweaks/SeijaxIconics/Raijin.yaml` lines 112-172 (63dfdf18bbd97112)
- name "Raijin" (text key SJ_Raijin_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Handgun, cloned from the game's Items.Preset_Kenshin_Default ("JKE-X2 Kenshin") — `r6/tweaks/SeijaxIconics/Raijin.yaml` lines 112-172 (63dfdf18bbd97112)
- icon part "sj_raiju" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Raijin.yaml` lines 112-172 (63dfdf18bbd97112)
- numbers: 5 shots/s · 20 rds (the sum of its stat modifiers: burst add 1; cycle add 0.2 add 0; cycleBonus add 0; mag add 20 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- placed in the world at (-2095.1, 2559.2, 18.2): general_single_item_token.ent holding Items.SJ_Raijin; loaded always (no quest condition); placed with it: stack_of_crates_a.ent, crate_grey.ent, crate_grey.ent — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\raijin\raijin.streamingsector` (9e7ecda81918f28f), node 3 of 4 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- The page says: near the second-northernmost gate of Arasaka Waterfront, and that reaching it needs Fortified Ankles. — `data/mods/notes/extra-iconics.json` (mod page)
- It lies by a pile of cargo crates; the mod adds three crates of its own a few metres away and higher up. — `data/mods/notes/extra-iconics.json` (notes, hint)
- The mod page says you need Fortified Ankles (the charged jump) to reach it. — `data/mods/notes/extra-iconics.json` (notes, caveat)

### Scylla (`Items.SJ_Scylla`)

- Records: `Items.SJ_Scylla`
- Page entry: Pistol, Act 2; needs q101 open; pin (3443.6, -1979.4).
- its own iconic weapon record Items.SJ_Scylla — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 242-295 (fd81304d1c1d4853)
- name "Scylla" (text key SJ_Scylla_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Handgun, cloned from the game's Items.Preset_Unity_Default ("Unity") — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 242-295 (fd81304d1c1d4853)
- icon part "sj_scylla" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 242-295 (fd81304d1c1d4853)
- numbers: 3.3 shots/s · 12 rds (the sum of its stat modifiers: burst add 1; cycle add 0.3 add 0; cycleBonus add 0; mag add 12 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.bls_ina_se1_medicstore_01 ("Meds Vendor", Medical): stock entry for Items.SJ_Scylla, at any level, always in stock — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 352-356 (fd81304d1c1d4853)
- the vendor is Character.bls_ina_se1_medicstore_01, who stands at (3443.6, -1979.4, 99.5) (spot #bls_ina_se1_ws_medicstore_01, phase "default") — `the game's world index (communities) + TweakDB Character.bls_ina_se1_medicstore_01.vendorID`
- The page says: the Medpoint of the Badlands (with Charybdis). — `data/mods/notes/extra-iconics.json` (mod page)

### Charybdis (`Items.SJ_Charybdis`)

- Records: `Items.SJ_Charybdis`
- Page entry: Pistol, Act 2; needs q101 open; pin (3443.6, -1979.4).
- its own iconic weapon record Items.SJ_Charybdis — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 296-349 (fd81304d1c1d4853)
- name "Charybdis" (text key SJ_Charybdis_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Handgun, cloned from the game's Items.Preset_Unity_Default ("Unity") — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 296-349 (fd81304d1c1d4853)
- icon part "sj_scylla" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 296-349 (fd81304d1c1d4853)
- numbers: 3.3 shots/s · 12 rds (the sum of its stat modifiers: burst add 1; cycle add 0.3 add 0; cycleBonus add 0; mag add 12 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.bls_ina_se1_medicstore_01 ("Meds Vendor", Medical): stock entry for Items.SJ_Charybdis, at any level, always in stock — `r6/tweaks/SeijaxIconics/ScyllaAndCharybdis.yaml` lines 357-360 (fd81304d1c1d4853)
- the vendor is Character.bls_ina_se1_medicstore_01, who stands at (3443.6, -1979.4, 99.5) (spot #bls_ina_se1_ws_medicstore_01, phase "default") — `the game's world index (communities) + TweakDB Character.bls_ina_se1_medicstore_01.vendorID`
- The page says: the Medpoint of the Badlands (with Scylla). — `data/mods/notes/extra-iconics.json` (mod page)

### Slice (`Items.SJ_Slice`)

- Records: `Items.SND_Slice`, `Items.SJ_Slice`, `Items.SJ_Slice_Pickup`
- Page entry: Machete, Prologue; needs q001 done; pin (-1063.9, 1421.9).
- its own iconic weapon record Items.SND_Slice — `r6/tweaks/SeijaxIconics/Slice.yaml` lines 96-127 (98fe54e5cedf1f2d)
- name "Slice" (text key SJ_Slice_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_Machete, cloned from the game's Items.Preset_Machete_Valentinos ("Machete") — `r6/tweaks/SeijaxIconics/Slice.yaml` lines 96-127 (98fe54e5cedf1f2d)
- icon part "sj_slice" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Slice.yaml` lines 96-127 (98fe54e5cedf1f2d)
- placed in the world at (-1063.9, 1421.9, 14.1): general_single_item_token.ent holding Items.SJ_Slice_Pickup; loaded always (no quest condition); placed with it: mq003_clue_blood.ent, mq003_corpse.ent — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\slice\slice.streamingsector` (9e7ecda81918f28f), node 0 of 3 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- it lies inside a job's site: 45 of the 468 named world nodes within 30 m belong to sts_wat_kab_101 (Gig: Small Man, Big Evil) — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- the notes on that site: not a gate: the gig Small Man, Big Evil plays in the building below; the rooftop is open — `data/mods/notes/extra-iconics.json`
- nearest named things: #wat_kab_ws_wk_02_street_130 4.6 m away, 8.5 m lower; #wat_kab_ws_wk_02_huts_com_043 11.9 m away, 6.7 m higher; #wat_kab_ws_wk_02_street_128 12.4 m away, 8.4 m lower; #kids_template_medium_day_com_010 13.2 m away, 10.8 m lower — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page says: on Kabuki's rooftops. — `data/mods/notes/extra-iconics.json` (mod page)
- It lies on a rooftop, about 8 m above the street. The mod places a corpse and a blood trail next to it. — `data/mods/notes/extra-iconics.json` (notes, hint)

### Special Delivery (`Items.SJ_SpecialDelivery`)

- Records: `Items.SJ_Nailer`, `Items.SJ_SpecialDelivery`, `Items.SJ_SpecialDelivery_Pickup`
- Page entry: Precision Rifle, Act 2; needs q101 open; pin (-1238.6, 587.4).
- its own iconic weapon record Items.SJ_Nailer — `r6/tweaks/SeijaxIconics/SpecialDelivery.yaml` lines 118-178 (b1ea8bf8f496a883)
- name "Special Delivery" (text key SJ_SDelivery_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_PrecisionRifle, cloned from the game's Items.Preset_Sor22_Default ("SOR-22") — `r6/tweaks/SeijaxIconics/SpecialDelivery.yaml` lines 118-178 (b1ea8bf8f496a883)
- icon part "sj_nailer" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/SpecialDelivery.yaml` lines 118-178 (b1ea8bf8f496a883)
- numbers: 2 shots/s · 3 rds (the sum of its stat modifiers: burst add 1; cycle add 0.5 add 0; cycleBonus add 0; mag add 10 add 0 add -7; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- placed in the world at (-1238.6, 587.4, 3.6): general_single_item_token.ent holding Items.SJ_SpecialDelivery_Pickup; loaded always (no quest condition) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\s_delivery\s_delivery.streamingsector` (9e7ecda81918f28f), node 0 of 1 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- nearest named things: #sa_ep1_courier_outro_vehicle_004 6.5 m away; #sa_ep1_courier_outro_vehicle_003 7.0 m away; #sa_ep1_courier_outro_trg_whole_boat_search 9.4 m away; #sa_ep1_courier_outro_enemy_14_ws_002 10.1 m away — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page says only that it's 'on the Akuma'. — `data/mods/notes/extra-iconics.json` (mod page)
- It lies at the waterside, next to a freight door and a weapon case. — `data/mods/notes/extra-iconics.json` (notes, hint)

### Thunderstrike (`Items.SJ_Thunderstrike`)

- Records: `Items.SJ_Thunderstrike`, `Items.SJ_Thunderstrike_Pickup`; not the weapon: `Items.SJ_Thunderstrike_Prop`
- Page entry: LMG, Act 2; needs q101 open; pin (-2338.4, 529.3).
- its own iconic weapon record Items.SJ_Thunderstrike — `r6/tweaks/SeijaxIconics/Thunderstrike.yaml` lines 205-293 (5d81fd31ed40d295)
- name "Thunderstrike" (text key SJ_Thunderstrike_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_LightMachineGun (set by the mod), cloned from the game's Items.Preset_Nekomata_Default ("Nekomata") — `r6/tweaks/SeijaxIconics/Thunderstrike.yaml` lines 205-293 (5d81fd31ed40d295)
- icon part "sj_thunderstrike" of seijax\iconic_weapons\icons\icons.inkatlas — `r6/tweaks/SeijaxIconics/Thunderstrike.yaml` lines 205-293 (5d81fd31ed40d295)
- numbers: 4 shots/s · 50 rds (the sum of its stat modifiers: burst add 1; cycle add 0.6 add 0 add -0.35; cycleBonus add 0; mag add 4 add 0 add 46; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- placed in the world at (-2338.4, 529.3, 11.6): general_single_item_token.ent holding Items.SJ_Thunderstrike_Pickup; loaded always (no quest condition) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\streaming\thunderstrike\thunderstrike.streamingsector` (9e7ecda81918f28f), node 0 of 1 (by its node index, read from the field the older sector layout keeps it in); listed in seijax\iconic_weapons\streaming\extra_iconics.streamingblock, which archive/pc/mod/ExtraIconics.archive.xl registers
- nearest named things: #ce_cct_dtn_01_dvc_intercom_neomilitary_001 1.6 m away; #ce_cct_dtn_01_ws_enemy_002_B 2.5 m away; #ce_cct_dtn_01_ws_enemy_006_B 3.7 m away; #ce_cct_dtn_01_ws_enemy_006_A 4.6 m away — `the game's world index (refs.jsonl: every placed node that has a NodeRef)`
- The page says: a shady corner of Downtown. It also says photo-mode poses don't grip it, and gives a prop copy for photos (Items.SJ_Thunderstrike_Prop). — `data/mods/notes/extra-iconics.json` (mod page)
- It lies by a gate with an intercom, at a spot where the game places enemies (its encounter ce_cct_dtn_01). — `data/mods/notes/extra-iconics.json` (notes, hint)

### Tzijimura (`Items.SJ_Tzijimura`)

- Records: `Items.Preset_Tzijimura`, `Items.SJ_Tzijimura`, `Items.SJ_Tzijimura_Shop`
- Page entry: SMG, Prologue, level 9+; needs q001 done; pin (-1891.0, 2730.5).
- its own iconic weapon record Items.Preset_Tzijimura — `r6/tweaks/SeijaxIconics/Tzijimura.yaml` lines 35-91 (c0294e037bee2c40)
- name "Tzijimura" (text key SJ_Tzijimura_name) — `archive/pc/mod/ExtraIconics.archive :: seijax\iconic_weapons\localization\en-us.json`
- type Wea_SubmachineGun, cloned from the game's Items.Preset_Shingen_Pimp ("TKI-20 Shingen") — `r6/tweaks/SeijaxIconics/Tzijimura.yaml` lines 35-91 (c0294e037bee2c40)
- icon part "weapon_Preset_Shingen_Default_None__Pimp" of base\gameplay\gui\common\icons\items\item_icons1.inkatlas — `r6/tweaks/SeijaxIconics/Tzijimura.yaml` lines 35-91 (c0294e037bee2c40)
- numbers: 6.7 shots/s · 30 rds (the sum of its stat modifiers: burst add 1; cycle add 0.15 add 0; cycleBonus add 0; mag add 30 add 0; magBonus add 0; pellets add 1) — `the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the game's own 83 iconic guns their known magazine and fire rate)`
- sold by Vendors.wat_nid_gunsmith_01 ("Iron & Lead", Gunsmith): stock entry for Items.SJ_Tzijimura_Shop, from level 9, always in stock — `r6/tweaks/SeijaxIconics/Tzijimura.yaml` lines 116-121 (c0294e037bee2c40)
- the vendor is Character.wat_nid_gunsmith_01, who stands at (-1891.0, 2730.5, 7.5) (spot #wat_nid_ws_gunsmith_01, phase "default") — `the game's world index (communities) + TweakDB Character.wat_nid_gunsmith_01.vendorID`
- The page says: the gun shop by the docks, from level 9. — `data/mods/notes/extra-iconics.json` (mod page)

## More Iconic Knife 1.4.5 (https://www.nexusmods.com/cyberpunk2077/mods/5899)

- Scanned 2026-11-19: 9 files (1 tweak files, 44 records), 8 iconic weapons.
- Files vs the install manifest: all unchanged.
- Mod page (`data/mods/notes/more-iconic-knife.json`): read 2026-11-19; description read in the browser; the page showed version 1.4.5, last updated 17 May 2024, 'compatible with 2.12'.
  - Page: The text still says 5 new knives; it lists 8, and the files define 8.
  - Page: Where: Coach Fred at Megabuilding H10, or the mod's online store (an optional file that needs Virtual Atelier; not installed here).
  - Page: It lists one console command per knife (Items.MIK_...), the same record names the scan finds.
  - Page: Read by another session on 2026-11-17 (More-Iconic-Knife/BLUEPRINT.md): some players in the comments couldn't see the knives at Coach Fred's; the console code is the fallback.
- Scan note: left out as a template other weapons are cloned from: Items.MIK_Knife_Base ("test")
- Scan note: left out as a template other weapons are cloned from: Items.MIK_Tanto_Base ("test")
- Scan note: left out as a template other weapons are cloned from: Items.MIK_Chefs_Knife_Base ("test")
- Scan note: left out as a template other weapons are cloned from: Items.MIK_Butchers_Knife_Base ("test")
- Scan note: left out as a template other weapons are cloned from: Items.MIK_Neurotoxin_Knife_Base ("test")

### Thunderbolt (`Items.MIK_Thunderbolt`)

- Records: `Items.MIK_Thunderbolt`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_Thunderbolt — `r6/tweaks/More Iconic Knife.yaml` lines 139-156 (ba933120c4daf975)
- name "Thunderbolt" (text key MoreIconicKnife-Thunderbolt-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Knife_Stinger ("Stinger") — `r6/tweaks/More Iconic Knife.yaml` lines 139-156 (ba933120c4daf975)
- icon part "Thunderbolt" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 139-156 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_Thunderbolt, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 805-807 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

### Psycho Knife (`Items.MIK_Psycho_Knife`)

- Records: `Items.MIK_Psycho_Knife`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_Psycho_Knife — `r6/tweaks/More Iconic Knife.yaml` lines 241-255 (ba933120c4daf975)
- name "Psycho Knife" (text key MoreIconicKnife-Psycho-Knife-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Knife_Stinger ("Stinger") — `r6/tweaks/More Iconic Knife.yaml` lines 241-255 (ba933120c4daf975)
- icon part "Psycho_Knife" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 241-255 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_Psycho_Knife, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 808-810 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

### Nostalgia (`Items.MIK_Nostalgia`)

- Records: `Items.MIK_Nostalgia`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_Nostalgia — `r6/tweaks/More Iconic Knife.yaml` lines 310-330 (ba933120c4daf975)
- name "Nostalgia" (text key MoreIconicKnife-Nostalgia-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Knife_Stinger ("Stinger") — `r6/tweaks/More Iconic Knife.yaml` lines 310-330 (ba933120c4daf975)
- icon part "Nostalgia" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 310-330 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_Nostalgia, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 811-813 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

### DX Homura (`Items.MIK_DX_Homura`)

- Records: `Items.MIK_DX_Homura`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_DX_Homura — `r6/tweaks/More Iconic Knife.yaml` lines 403-420 (ba933120c4daf975)
- name "DX Homura" (text key MoreIconicKnife-DX-Homura-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Tanto_Saburo ("Nehan") — `r6/tweaks/More Iconic Knife.yaml` lines 403-420 (ba933120c4daf975)
- icon part "DX_Homura" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 403-420 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_DX_Homura, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 814-816 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

### Zutsuu (`Items.MIK_Zutsuu`)

- Records: `Items.MIK_Zutsuu`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_Zutsuu — `r6/tweaks/More Iconic Knife.yaml` lines 447-461 (ba933120c4daf975)
- name "Zutsuu" (text key MoreIconicKnife-Zutsuu-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Tanto_Saburo ("Nehan") — `r6/tweaks/More Iconic Knife.yaml` lines 447-461 (ba933120c4daf975)
- icon part "Zutsuu" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 447-461 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_Zutsuu, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 817-819 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

### Sashimi (`Items.MIK_Sashimi`)

- Records: `Items.MIK_Sashimi`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_Sashimi — `r6/tweaks/More Iconic Knife.yaml` lines 520-534 (ba933120c4daf975)
- name "Sashimi" (text key MoreIconicKnife-Sashimi-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Chefs_Knife_Default ("Chef's Knife") — `r6/tweaks/More Iconic Knife.yaml` lines 520-534 (ba933120c4daf975)
- icon part "Sashimi" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 520-534 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_Sashimi, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 820-822 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

### Flying Guillotine (`Items.MIK_Guillotine`)

- Records: `Items.MIK_Guillotine`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_Guillotine — `r6/tweaks/More Iconic Knife.yaml` lines 665-698 (ba933120c4daf975)
- name "Flying Guillotine" (text key MoreIconicKnife-Guillotine-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_LongBlade, cloned from the game's Items.Preset_Butchers_Knife_Iconic ("Butcher's Cleaver") — `r6/tweaks/More Iconic Knife.yaml` lines 665-698 (ba933120c4daf975)
- icon part "Guillotine" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 665-698 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_Guillotine, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 823-825 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

### Green Spear (`Items.MIK_Green_Spear`)

- Records: `Items.MIK_Green_Spear`
- Page entry: Throwing knife, Prologue; needs q001 done; pin (-1430.2, 1338.7).
- its own iconic weapon record Items.MIK_Green_Spear — `r6/tweaks/More Iconic Knife.yaml` lines 772-786 (ba933120c4daf975)
- name "Green Spear" (text key MoreIconicKnife-Green-Spear-Name) — `archive/pc/mod/More Iconic Knife.archive :: more_iconic_knife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Neurotoxin_Knife_Iconic ("Blue Fang") — `r6/tweaks/More Iconic Knife.yaml` lines 772-786 (ba933120c4daf975)
- icon part "Green_Spear" of more_iconic_knife\icon\item_icons.inkatlas — `r6/tweaks/More Iconic Knife.yaml` lines 772-786 (ba933120c4daf975)
- sold by Vendors.wat_lch_melee_01 ("Coach Fred", SkillTrainer): stock entry for Items.MIK_Green_Spear, at any level, always in stock — `r6/tweaks/More Iconic Knife.yaml` lines 826-827 (ba933120c4daf975)
- the vendor is Character.wat_lch_melee_01, who stands at (-1430.2, 1338.7, 119.1) (spot #ws_wat_lch_melee_01, phase "default"; 5 other spots in quest phases) — `the game's world index (communities) + TweakDB Character.wat_lch_melee_01.vendorID`
- The page says: Coach Fred at Megabuilding H10, or the online store. — `data/mods/notes/more-iconic-knife.json` (mod page)

## Kodama - Unique Throwing Knife 1.2 (https://www.nexusmods.com/cyberpunk2077/mods/37155)

- Scanned 2026-11-19: 4 files (1 tweak files, 10 records), 1 iconic weapons.
- Files vs the install manifest: all unchanged.
- Mod page (`data/mods/notes/kodama.json`): read 2026-11-19; description read in the browser; the page showed last updated 9 Nov 2026 (files: 1.2), tested by its author on 2.31.
  - Page: Getting it: sold in the author's Virtual Atelier store ('Remmy's Store') for 20,000, or spawned with the console command Items.Kodama.
  - Page: The store is not part of this mod's files: nothing in them registers a store, so the scan finds no source.
  - Page: It starts at Common and upgrades normally; the Sonic Shock level and its spread range grow with rarity (spread from Rare: 10 m, Epic 15 m, Legendary 20 m).
- Scan note: Kodama: no source in the mod's files (console code Items.Kodama; the notes name a store)

### Kodama (`Items.Kodama`)

- Records: `Items.Kodama`
- Page entry: Throwing knife, Any time; needs nothing; no pin.
- its own iconic weapon record Items.Kodama — `r6/tweaks/QuickhackThrowingKnife/Kodama.yaml` lines 5-34 (6949da7e456f7506)
- name "Kodama" (text key Kodama_Name) — `archive/pc/mod/QuickhackThrowingKnife.archive :: pc\mod\QuickhackThrowingKnife\localization\en-us.json`
- type Wea_Knife, cloned from the game's Items.Preset_Knife_Kurtz_1 ("Fang") — `r6/tweaks/QuickhackThrowingKnife/Kodama.yaml` lines 5-34 (6949da7e456f7506)
- icon part "Kodama" of pc\mod\quickhackthrowingknife\icons\kodama_icon.inkatlas — `r6/tweaks/QuickhackThrowingKnife/Kodama.yaml` lines 5-34 (6949da7e456f7506)
- named in a script (its effect code) — `r6/scripts/QuickhackThrowingKnife/Kodama.reds` line 1 (ce4049faf4e42663)
- named in a script (its effect code) — `r6/scripts/QuickhackThrowingKnife/Kodama.reds` line 21 (ce4049faf4e42663)
- nothing hands it out: no vendor stock entry, loot table, placed pickup, recipe, reward or store script in the mod's 4 files names any of its records, so the console command is the only way — `every file of the mod (the list is in the module's "files")`
- The page says: the author's Virtual Atelier store (20,000), or the console command. — `data/mods/notes/kodama.json` (mod page)

