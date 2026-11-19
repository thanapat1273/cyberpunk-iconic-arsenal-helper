# Iconic Arsenal: the modded fork

> **This is a fork. It never goes into the main version.**
> - **Folder:** `Iconic-Arsenal-Modded`, branch `modded`. The main version is the `Iconic-Arsenal` folder and the `main` branch.
> - **One way only:** `main` may be merged into `modded` to pick up its fixes. `modded` is never merged or pushed into `main` (a push hook in this copy refuses it), and no pull request goes from it to `main`.
> - **Open it:** double-click `index.html` in this folder (with the mods' own icons and in-game texts, on a PC that has the mods installed).
> - **Online:** the branch is on GitHub (pushed 2026-11-19), and Cloudflare builds a preview of the public copy at https://modded.iconic-arsenal.pages.dev. That copy has the facts only: no mod icons, and our own short effect summaries.

It is the main page plus the iconic weapons your installed mods add.

- **The Modded filter** (beside *Fits my build*): off, the page is the main page. On, the modded weapons are ordinary cards and map pins, with the same statuses. The choice is remembered.
- **Where the data comes from:** each mod's own files, read by `tools/mods/modscan.py`: the weapon records, names, type and numbers, the shops that stock them with their level gates, the pickups the mod places in the world, the loot tables it adds to. Hints that are only on the mod's page are in `data/mods/notes/`, in our own words.
- **Every fact has its source:** `data/mods/EVIDENCE.md`, and "How we know" on each card.
- **A modded card also has:** a *Mod* badge, the console command, other ways to get it (*Also*), the mod and what its page says. A weapon that nothing in its mod hands out has a *Console command only* badge and says the console is the only way.
- **A magenta dot** on a map pin marks a modded weapon.
- **Your save:** a modded weapon in V's backpack or stash is read as Owned, like any other. Shop and pickup copies count as the weapon.
- **Mods scanned so far (28 weapons):**

  | Mod | Weapons | Where |
  |---|---|---|
  | Extra Iconics 2.3.2 | 19 | 10 shops (with level gates from 9 to 25), 8 placed pickups, 1 body's loot; Net Ram also at Herold's |
  | More Iconic Knife 1.4.5 | 8 | Coach Fred, Megabuilding H10 |
  | Kodama 1.2 | 1 | Console command only (its store needs Virtual Atelier) |

- **After adding, updating or removing a mod:**
  ```
  python -I tools/mods/modscan.py discover
  python -I tools/mods/modscan.py scan
  python -I build.py data
  ```
  How it works, what it can't read yet, and the road to a fully automatic scan: [`tools/mods/README.md`](tools/mods/README.md).
- **Not in git:** the mod authors' own icons and in-game texts (`local/`, `img/mods/`). They are rebuilt from the installed mods, and the public copy (`site/`) never carries them.
- **Test:** `node tests/e2e/run.mjs tests/e2e/scenarios/s21_modded.mjs`.

Everything below is the main version's README.

---

# Iconic Arsenal

A standalone page that reads your Cyberpunk 2077 saves and shows which iconic weapons your current story progress has unlocked. No mod, CET or game needed.

- **Open it:** https://iconic-arsenal.pages.dev (the public site, see Public site below). You can also double-click `index.html` (Chrome or Edge), or use the Claude edition (https://claude.ai/artifact/GoqR1BGH4ewZfJKt66NgZK, the owner's organization only). The Claude edition remembers your ticks across devices; the site and the local file remember them in that browser only.
- **First visit:** every iconic shows as **available** until you give the page some progress. The three GOG promo items stay locked; Yasha, an ended Twitch drop, shows as one Herold Lowe sells.
- **Load saves:** click **Load saves folder** and pick `%USERPROFILE%\Saved Games\CD Projekt Red\Cyberpunk 2077`, or drag that folder onto the page. Each save's `metadata.9.json` is read, plus the `sav.dat` of the save you pick (only for which iconics are in V's inventory, and a few dozen quest facts: the choices that decide some weapons, and Herold Lowe's rules). All of it stays inside the page. The newest save is picked automatically, and the dropdown switches saves or playthroughs.
  - **How to load your saves?** (next to the buttons) opens a step-by-step guide with drawn pictures of the folder window and the browser's "upload" question. The pictures use made-up names and dates.
- **Statuses:**

  | Status | Meaning |
  |---|---|
  | Available now | Requirements met; get it during an open quest or from the world/vendor. |
  | Locked | Shows the next quest you need. Under **Needs**, a short note says how the job comes to you (fixer call, NCPD scanner, which district to go to). |
  | Missed / Job done | Missable, and its job is finished, or a choice in the save already lost it (**Lost on this save**, e.g. Doom Doom after a fight in *The Pickup*). With the save's inventory read: **Missed**, it isn't in V's backpack or stash (missed, sold or dismantled); the card says whether Herold Lowe sells it on this save, and if not, why. Without it: **Job done**, check your stash. |
  | Owned | In the save's inventory (V's backpack, the stash or V's other storage), or you ticked "I have it". |

- **Owned from the save:** the page unpacks the chosen save's `sav.dat` in the browser (LZ4 blocks, then its node table), walks the `inventory` node's lists (V's backpack, the stash, a few small others) and looks up each item's ID against the iconics' item records from the game's item database (`data/gamefiles/tweakdb_iconics.json`; NPC test loadouts and crafting specs don't count). About 0.1 s for a 3.4 MB save. The result is remembered with the save, so a reload keeps it. "I have it" ticks made before any save was loaded carry over into the first playthrough you open.

- **Choices and Herold Lowe from the save (since 2026-11-11):** the same `sav.dat` holds the game's quest facts (`FactsDB`: each fact's name hashed with FNV-1a 32, and its value). The page keeps only the facts the weapons need: those in Herold Lowe's own rules, his "V has had it" flags, and choices that lose a weapon (*The Pickup*'s `q003_royce_dead`, `q003_combat_scenario`, `q003_no_deal`, `q003_dumdum_dead` for Doom Doom). The game's shop script shows a Herold item only while all its facts hold and V doesn't hold one, so a weapon reads **Herold Lowe sells it** only when the save meets that rule. Without a `sav.dat`, the card gives the rule in words.

- **Journal (quest log):** ticks come from the save automatically. Tick anything the save doesn't record. The "Finish next" list shows which quests unlock the most iconics.
  - **Ticks open the next jobs** the way the game's quest scripts gate them: tick *The Heist* and Act 2's jobs and the open world open; tick *Transmission* and Phantom Liberty and Dogtown open. Unticking closes them again. Gigs and NCPD Scanner jobs that unlock an iconic have their own groups.
  - **Without a save,** the Journal is greyed out under **Custom progression search**. That button turns on ticking by hand, and the page remembers it. **Show everything again** turns it off; your ticks are kept.
- **Find (search):** type a name, a type, a maker, an effect, a district or a quest.
  - **Words match from their start:** "side" finds "Side Job" or "south side", not "Northside" or "outside". In a weapon's name a word may match anywhere ("xing" finds Ba Xing Chong).
  - **Forgiving:**
    - one typo in a name ("satory" finds Satori);
    - capitals, accents and punctuation don't matter ("o five" finds O'Five);
    - word endings and a few synonyms count ("silencer" finds silenced pistols, "fire" finds Burn).
  - **Ranked by where it matched,** in one grid: name first, then type or maker, effect, play style or build, where it is, and how to get it / quests. At the same level, available weapons come first.
  - **The matched words are highlighted** on the cards. A card matched outside its name gets a **Matched in** line saying where, e.g. "Matched in Quests · Main Job: The Ripperdoc · starts with **Jac**kie Welles".
  - **Every status:** a search shows every matching iconic, whatever **Show** is set to (the Show chips dim). The class, kind and **Fits my build** filters still apply.
  - **The list under the box:** while you type, every match drops down in the cards' order. Each row shows the weapon's type and status, plus a tag for where it matched (Name, Type, Effect, Play style, Where, Quests) with the matched words. Pick one with the mouse, or with the arrow keys and Enter, to jump to its card (or its pin, on the map). Esc closes the list.
- **Where:** every card has a **Where** row:
  - the subdistrict and district (e.g. *Kabuki, Watson*), the exact spot and the nearest fast travel point;
  - the job line, for weapons that come at the end of several jobs;
  - a **Show on map** button.
- **Map** (View → Map): pins for the weapons your filters show, with an icon per activity type:

  | Icon | Activity |
  |---|---|
  | M | Main Job |
  | S | Side Job |
  | G | Gig |
  | N | NCPD Scanner / Increased Criminal Activity |
  | Ψ | Cyberpsycho Sighting |
  | $ | Vendor |
  | L | Loot spot |
  | A | Airdrop |
  | H | Stash reward |

  - **Status:** the border colour shows your status. A dashed border means only the rough area is known.
  - **Moving around:** drag to pan; scroll, pinch or double-click to zoom. A scale bar shows distance. District, subdistrict and fast travel labels appear as you zoom in.
  - **Sharp at any zoom:** the map is drawn with WebGL from the game's own map meshes (roads, buildings, water, metro), so it stays sharp at every zoom. Pins and labels are drawn on top and are never scaled.
  - **Round pin with a number:** several weapons close together at this zoom. Click it to zoom in until they separate.
  - **Pin with a red number:** several weapons on the same map point. Click it to fan them out with name tags. The popup says whether they're truly picked up in the same spot or only share the nearest known point.
  - **Selected pin:** bigger, cyan, with a pulsing ring; other pins dim. **Show on map** (cards and chat) jumps there and selects it the same way.
  - **Weapons with a job or activity are pinned where the game's own map shows it (since 2026-11-12).** That's the game's map marker for it (`data/gamefiles/poi_pins.json`): an Increased Criminal Activity's entrance (the three skulls), a gig's or side job's marker, an NCPD job's. Without one, the quest's start: the job's first place, or the first place a call or message sends you; the popup says who calls.
    - **Example:** Raiju's Increased Criminal Activity shows its marker at the entrance by the Kress Street fast travel point until you go in; the loot room is 215 m on, at the end of the tunnel. So the pin is the entrance and the loot room is the gold ◆.
    - **Can't be missed** (handed to you): the pin at the quest start is all there is.
    - **Can be missed** (found, looted, a boss or NPC drop, a choice or an optional challenge), or **pinned on a map marker more than 30 m from where you get it**: selecting it also shows a gold ◆ where you get it, linked by a dashed line. The note says when in the job it happens and what to do. If Herold Lowe sells it as a backup, the note links to his stall.
    - **No quest** (world loot, NCPD activities, airdrops): one pin at the item.
  - **Details:** what the weapon does first (its **iconic effect** and weapon type), then where it is, the pin precision and your route. The off-map list shows the effect too.
    - **Where they open:** next to the map, which narrows while they're open and widens back when you close them, so nothing covers it. The map then pans, and zooms out only if it must, so the selected pin, the other pins of its group, the gold ◆ and their labels all stay in view.
    - **Map area 720 to 900 px wide:** the details dock on the map's left edge instead, and ◂ folds them to a strip.
    - **Phones:** a sheet along the bottom that opens low (picture, name, status, job, where). Tap or drag its handle up for the rest, down to shrink or close it.
  - **Off the map:** weapons with no single spot are listed under the map. These are random airdrops, V's stash rewards, promo items, and job lines.
- **Ask the fixer** (button, bottom right): ask for a weapon by name or by style, e.g. "silenced pistols I can get now", "best for stealth" or "where do I get Satori?".
  - The answer includes weapon cards with how to get each one and its **route**: the quests you still need from your current progress.
  - **Which AI answers.** Every question runs on the visitor's own account; the site has no AI key of its own.
    - **The AI box** under the chat title shows what answers, and is the way to connect:
      - Offline, it's a cyan box: **Connect OpenRouter (free) to use the chatbot**. One click opens OpenRouter's sign-in.
      - Under it sit **How to connect?** and the striped **Use my own API key · I know what I'm doing** cover.
      - Once an AI is connected, the box turns green and names the model and the account or key.
      - The arrow on its right opens the full menu: OpenRouter (model, Disconnect) and the own-key form.
    - **How to connect?** opens a step-by-step guide with drawn pictures (made-up details): click the cyan box, get past OpenRouter's sign-in page any way, set a small credit limit (and an expiration, if you like) as a safe guard, check the address in the orange box, Authorize.
    - **Your OpenRouter account:** OpenRouter's own sign-in (OAuth with PKCE) brings back a key for that visitor, kept in their browser.
      - The default model is OpenRouter's free router, the cheapest (a free account gets about 50 questions a day).
      - With credits you can pick Claude, GPT or Gemini, listed cheapest first with a rough price per question.
      - Works on a web address (the hosted site, or `localhost`), not on a file opened from disk.
      - Disconnect forgets the key here; deleting it under Keys on OpenRouter cancels it.
    - **Your Claude account:** the Claude edition on claude.ai answers with the viewer's own Claude usage (it asks permission the first time). It can only be shared inside the owner's organization, so the website doesn't link it. `CLAUDE_EDITION` in `template.html` is `null`; a public claude.ai link there would bring the slot back.
    - **Your own API key** (OpenAI, Anthropic, Gemini, Groq): works, but the site owner doesn't recommend pasting keys into a web page, so it's under a cover. One click on **Use my own API key · I know what I'm doing** lifts it (for that page load only) and opens the key form on its own.
      - The key stays in memory only (never saved), goes straight to the provider, and is forgotten on reload, on **Forget key**, or when the provider rejects it.
      - Each provider has a **Get a key** link.
      - **Model** is a dropdown: the provider's chat models cheapest first, priced from OpenRouter's public list, with the cheapest picked. "Other model…" takes any name. Groq, which OpenRouter doesn't price, has a short built-in list; so does every provider if the price list can't load.
      - `PASTE_KEYS_ENABLED` in `template.html` removes the option entirely.
    - **Offline finder:** with no AI connected, a keyword finder answers with the same cards and routes.
  - The prompt sent to OpenRouter is trimmed: full lines only for the weapons the question is about (plus the last answer's and what's available now), short lines for the rest. That's about 14 K characters instead of 86 K.

## Files
| File | What |
|---|---|
| `index.html` | The built page (data embedded) |
| `site/index.html`, `site/_headers` | The public copy and its response headers, served by Cloudflare Pages (see Public site) |
| `template.html` | Page code with data placeholders |
| `build.py` | Merges `data/` into `template.html` → `index.html`, `site/` and `weapons.json` |
| `data/weapons_*.json` | First-pass research (5 groups, 99 weapons) |
| `data/verified.json` | Wiki-checked corrections and the 17 added iconics (applied on top) |
| `img/` | Weapon pictures: the game's inventory icons, cut by `tools/gamefiles/icons.py` (embedded into `index.html` at build) |
| `img/favicon.svg`, `img/favicon-32.png`, `img/apple-touch-icon.png` | Tab icon: HUD lock-on brackets with a red/cyan split around a gold star, on a cut-corner tile. The PNGs come from `node tools/favicon.mjs`; the build embeds all three |
| `data/quest_prereqs.json` | Quest names, types and the story order (its old unlock guesses are no longer used) |
| `data/gamefiles/quest_graph.json` | What each job waits for, read from the game's quest scripts by the full reader (`tools/gamefiles/quest_flow.py`) |
| `data/gamefiles/unlocks.json` | Those gates per job, plus the stage rule for jobs the reader gives none, and each gig's district and fixer (`quest_graph.py unlocks`). No save data |
| `data/quest-ids.md` | Journal ID → quest name list (modding wiki) |
| `data/locations/result_1..5.json` | Per-weapon location research: activity type, job, district, subdistrict, spot, nearest fast travel, job line |
| `data/locations/locations.json`, `dogtown.json` | World coordinates of fast travel points and landmarks (Night City/Badlands; Dogtown). Sources and licenses in `sources.md` |
| `data/locations/pick_north.json`, `pick_south.json`, `pick_dogtown.json` | Hand-picked position per weapon (precision spot/building/street/area, venue, which weapons truly share a spot), applied over the research results |
| `img/_mapvec.json` | Vector map: 2D triangle layers from the game's own 3D map files (WebGL). Rebuild with `tools/mapvec/` |
| `img/_map.webp` | Fallback picture if WebGL is unavailable: a 1536 px render of `_mapvec.json` |
| `tools/mapvec/` | Scripts that pull the map out of the game and turn it into `_mapvec.json` (extract, place, merge, simplify, preview) |
| `data/gamefiles/fast_travel.json` | The game's fast travel points (position, in-game name, district): the map's labels |

Rebuild after editing data: `python -I build.py data`

## Accuracy
- **116 iconics.** On 2026-11-08, 114 were checked page by page against the Cyberpunk Wiki (Fandom) and are marked **Wiki-checked**. Not checked there: Yasha (an ended Twitch drop) and Ozob's Nose (added 2026-11-11 from the game files).
- **Card data:** stats (damage per hit, attacks/s, magazine, pellets), manufacturer, type and how to get it come from the wiki. Effects are in my own words. When each job opens comes from the game files (below).
- **Pictures** are the game's own inventory icons (`img/`): cut from its icon atlases, trimmed, at most 400 px wide, WebP with transparency, about 6 KB each (651 KB for the first 115; Ozob's Nose, a grenade, by its record's `iconPath`, against 1,038 KB for the wiki pictures they replaced). They're embedded in `index.html`, so the page is one self-contained file.
- **Herold Lowe backup:** his rules come from the game (`tools/gamefiles/herold.py` -> `data/gamefiles/herold.json`, the TweakDB vendor `Vendors.BlackMarketer_HUB`). He stocks 36 of the page's iconics; 33 are marked as backups (Order is his own stock; Plan B and La Chingona Dorada he sells only on Phantom Liberty's quick start). Each has a rule, e.g. Kongou once *The Heist* is done, Doom Doom only if Dum Dum died in *The Pickup*, the Firestarter guns only on Songbird's path, Yasha any time. With a save's facts the page checks the rule; Herold's shop needs *Dog Eat Dog* done.
- **Steam guide cross-check (2026-11-11):** the page was compared with a community list of iconics; every difference was settled in the game files (`data/gamefiles/guide_check.json` says where), not taken from the guide. Fixed: Chaos (only from Royce's boss fight), Doom Doom (only after a peaceful deal with Dum Dum alive), Her Majesty (handed over, can't be missed), Riskit and Ol' Reliable (not exclusive), Hypercritical (on the sink), Ambition (Hasan must live), Cheetah (kill or knock out Angie), Fenrir (*Sacrum Profanum* is also titled *Losing My Religion*), Yasha (Herold sells it); added Ozob's Nose. 20 requirement labels now use the game's journal title for their job (e.g. Doom Doom: *Second Conflict*, not *A Like Supreme*).
- **Fixes from the check:**
  - Removed a non-existent entry.
  - Added 17 iconics the first pass missed: Coronation, Sihil, BFC 9000, the Dogtown x-MOD2s, Rook, Order, the level-40 Barghest airdrop chain, and the GOG promo items.
  - Nehan, Stinger, Blue Fang, Headhunter, Fang, Agaou and Claw are throwing weapons.
- **When jobs open (since 2026-11-11):** read from the game's quest scripts alone by a full reader (`tools/gamefiles/quest_flow.py`). No save data goes into it.
  - **How:** all 3,298 quest script files are joined into one graph of the game, as the scripts wire it: a manager calls the files it loads through named inputs and outputs, AND joins wait for each of their inputs, a check's "yes" and "no" branches are kept apart. For every step it works out what is true on every way of getting there, and a job's gates are what is true where its journal entry switches on.
  - **Facts follow their setters:** a check such as "Phantom Liberty is on" (`ep1_active`) is traced to the steps that set it: the end of *Transmission*. So Phantom Liberty waits for *Transmission* without anything naming it.
  - **What is not a way in:** debug and "start at chapter" selectors, quick starts and bug-fix entrances (side inputs such as "Q003", "EP1_Standalone", "CYB-656199_In"). Phantom Liberty's manager gives each chapter its own input, and those are followed only where its own flow leads.
  - **Result:** 666 of 722 jobs reached, 647 with gates, e.g. the prologue chain, Act 2's three lines, Transmission after Evelyn's line, Phantom Liberty's chapters, Kerry's line after *Chippin' In*, River's line after *The Hunt*.
  - **Gigs (since 2026-11-12):** not just location and story.
    - *Scenes set facts too.* *Spy in the Jungle*, *Jason Foreman* and *Talent Academy* wait for Mr. Hands's scene at the Pyramid in *Get It Together*. *Heaviest of Hearts* and *Roads to Redemption* wait for *Firestarter*.
    - *Fixers keep a tally of their gigs.* *Concrete Cage Trap* needs 19 of Regina's 23 Watson gigs and *Kab 107*. Some Heywood, Santo Domingo, Badlands and City Center gigs need part of their fixer's tally, and each reward gig needs all of it. Cards count them: "after 19 of Regina Jones's Watson gigs (18 done)".
    - *Save facts.* With a save's `sav.dat` loaded, a job also waits for the fact the game checks; the card names it. A ticked job past the save lifts that.
    - *Never checked:* street cred. Level only sets the quality of Regina's reward.
    - How it's read: `tools/gamefiles/README.md`, "Gig gates".
  - **Best guess** (marked on the card): jobs the reader gives no gate (unreached, or open from the start in the scripts) follow their stage: Watson NCPD jobs and Wilson's gun while the prologue's main job runs, other Watson gigs after it, Dogtown with *Dog Eat Dog*, the rest of the city with Act 2. The endings open with the point of no return.
  - **World loot** (no job of its own) opens with its area, and the card says where to go.
  - **Test only:** saves never filter the gates. `python -I tools/gamefiles/quest_flow.py check` and `s15_unlocks` check them against the saves on this machine: on 348 saves, none of the 259 "finished" and count gates is contradicted, and every one of 15,405 finished jobs is open given the rest of its save. The jobs Phantom Liberty's quick start marks done for its premade V aren't held to their gates. `s20_gig_gates` checks each save's facts for the 11,873 finished jobs that have them.
- **Map pins:** 103 of 116 weapons have a pin (Ozob's Nose: its job's own map pin). 21 sit on their activity's game map marker; for 12 of them the weapon's own spot is the ◆ (Raiju, Agaou and Sparky at their Increased Criminal Activity's entrance; Fenrir at Sacrum Profanum's marker; Volkodav, Rosco, Ogou, Hercules 3AX, Hypercritical, Crimestopper and Pizdets at their gig's; The Headsman at its NCPD job's). Every coordinate comes from a dataset (AMM teleport points, quest-NPC positions, fast travel points); none were typed in by hand.

  | Pin precision | Weapons |
  |---|---|
  | Exact spot | 30 |
  | Building | 43 |
  | Nearby street | 19 |
  | Rough area | 10 |

  The other 13 have no single spot: V's stash, promo items, and random airdrops.
- **Fixed by the spot pass (2026-11-08):**
  - Konpeki Plaza is in Watson (Arasaka Waterfront).
  - Carmen is in Dogtown (Paco and Babs' tent by the Black Sapphire).
  - Sasquatch's Hammer comes from Main Job: I Walk the Line (Grand Imperial Mall, Pacifica).
  - Prototype: Shingen Mark V is at the Arasaka Industrial Park (Santo Domingo).
  - Chaos and Doom Doom are in Northside.
  - Riskit and Ol' Reliable are in Bree's hideout lab (Dogtown).
  - Job types: Automatic Love and We Gotta Live Together are Main Jobs; Riders on the Storm and I'll Fly Away are Side Jobs.
- **Pins from the game files (2026-11-09):**
  - 80 pins come straight from the game's own data (`tools/gamefiles/`):

    | Source | Pins |
    |---|---|
    | The item or its loot table placed in the world (pickup tokens, containers, airdrops) | 42 |
    | A boss's spawn point (the boss drops the item or its crafting spec) | 16 |
    | A scene that hands it over | 10 |
    | A quest's loot container or pickup | 5 |
    | A story NPC during the job | 4 |
    | A vendor | 3 |

  - Each card and popup says which one. 43 pins moved more than 50 m.
  - Overwatch is in Panam's sniper loot at the sq004 farmhouse, not the Aldecaldo camp.
  - Murphy's Law is left for review.
  - 34 weapons have no single place in the game data (V's stash, promo items, random airdrops, some story hand-overs) and keep their researched pins.
  - Fenrir's job is Sacrum Profanum (its in-game title).
- **Still doubtful:**
  - Genjiroh's job.
  - The Brave Atlas (Alabai, Borzaya) and Los Osos Motel aren't in any dataset.
  - Details are in each weapon's `notes` in `pick_*.json`.
- **Editing:** correct entries in `data/verified.json` and run `python -I build.py data`.

## Public site (Cloudflare Pages)
`python -I build.py data` writes the page twice: `index.html` and `site/index.html`. Both are full HTML documents (doctype, `<head>`, `<body>`) built around the template, which is a fragment: browsers render them in standards mode, and Cloudflare Web Analytics can add its beacon. Cloudflare Pages serves the `site/` folder as it is, with no build step on their side.

**Both copies are the same page.** The map, its labels and the pins come from the game files, and no third-party screenshots are kept.

**What the page adds for the open web:** CD PROJEKT RED's fan-content rules ask for an "unofficial fan work" line in an obvious place. It is under the title and in the footer, along with credits and a privacy note.

**`site/_headers`:** written by the build. It holds the Content-Security-Policy, which:
- lets the page run only its own script (by its SHA-256 hash, so the header changes with every build), plus Cloudflare's Web Analytics beacon from `static.cloudflareinsights.com`;
- loads Google Fonts and shows `data:` images;
- talks only to `openrouter.ai`, the four own-key providers (`api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`, `api.groq.com`), and, for the page-view counts, its own domain and `cloudflareinsights.com`.

Any other host is blocked. `KEY_HOSTS` in `build.py` must match `KEY_PROVIDERS` in `template.html`; the build stops if one is missing.

**Traffic and usage** (nothing about saves is ever counted):
- **Page views:** Cloudflare Web Analytics. The owner turns it on once in the dashboard: **Workers & Pages** → `iconic-arsenal` → **Metrics** → **Enable** under Web Analytics; Cloudflare adds its beacon on the next deploy. It shows visits, page views, referrers, countries, browsers and devices, and load speed. No cookies, no query strings; full detail for 7 days, summaries for 6 months; no custom events, so it can't count save loads or searches.
- **Chatbot:** each chat request names the site to OpenRouter (`HTTP-Referer: https://iconic-arsenal.pages.dev`, title "Iconic Arsenal"), so OpenRouter keeps a usage page for the site: tokens per model over time, totals across everyone who connects. `X-OpenRouter-App-Visibility: hidden` keeps it out of OpenRouter's public rankings; that setting only applies when the app page is first created.

**One-time setup** (the owner does this; nothing here needs a key or secret):
1. Create a free account at dash.cloudflare.com.
2. **Workers & Pages** → **Create** → **Pages** → **Connect to Git**. Let Cloudflare's GitHub app see only this repository.
3. **Project name:** `iconic-arsenal` (gives `iconic-arsenal.pages.dev`). CDPR's rules say a domain must not contain the game's or the company's names, so no "cyberpunk" in it.
4. **Build settings:**
   - Production branch `main`.
   - Framework preset **None**.
   - Build command **empty** (if the form insists, `exit 0`).
   - Build output directory `site`.
5. **Save and Deploy.** From then on, every merge to `main` goes live. Every pull request gets its own preview address.

**Merging stacked PRs:** use GitHub's normal **Merge pull request** button, not Squash. Squashing rewrites the commits, and the next PR in the stack then conflicts.

## Tests
`tests/` drives the page in a background Chrome and saves screenshots: `node tests/e2e/run.mjs tests/e2e/scenarios/smoke.mjs`. See `tests/README.md`.

## Licence
- The MIT licence in `LICENSE` covers this project's own code and write-ups only.
- Cyberpunk 2077, its weapon images and its map belong to CD PROJEKT RED.
- The map (`img/_mapvec.json`, `img/_map.webp`) and its labels are built from the game's own files with `tools/mapvec/` and `tools/gamefiles/fast_travel.py`. Until 2026-11-09 the map was decoded from the Malgalad/cyberpunk-2077-map-editor files (no licence); none of those are used any more.
- The public site follows CD PROJEKT RED's fan content guidelines: free, no ads or paywall, the "unofficial fan work" notice under the title and in the footer, and no game or company name in the domain.
- The data sources and their licences are listed in `data/locations/sources.md`.
- **Weapon pictures** are the game's own inventory icons, cut from its icon atlases with `tools/gamefiles/icons.py` (since 2026-11-09; before that, the wiki's infobox images).
- **Wiki text:** weapon facts are checked against and summarized from the Cyberpunk Wiki on Fandom, licensed CC BY-SA 3.0. Text adapted from it (in `data/` and on the page) is shared under the same licence. Each card links its wiki page, and the footer credits the wiki with the licence.
- **Only the game and the Cyberpunk Wiki:** the page shows and links nothing else. On 2026-11-09 the last pins that had been moved after comparing Fextralife wiki screenshots were re-placed from the game's own files (`data/gamefiles/anchor_pins.json`), and that wiki's data, tools and downloaded copies were deleted. Other sites' links were also dropped from the research data.
