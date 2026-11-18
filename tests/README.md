# Page tests

These scripts drive a real Chrome (or Edge) in the background, click through `index.html` like a user would, and save screenshots. They need Node 22 or later and no npm packages. WebGL runs in software (SwiftShader), so results look the same on any machine.

## Run one scenario

```
node tests/e2e/run.mjs tests/e2e/scenarios/smoke.mjs [results-folder]
```

- Run it from the `Iconic-Arsenal` folder.
- Rebuild `index.html` first (`python -I build.py data`) if you changed the template or data.
- **Output:**
  - numbered screenshots (`01_….png`) and `result.json` in the results folder (default `tests/results/<date>_<time>_<scenario>/`);
  - the checks, any page console errors, and a map-state snapshot after each `state()` call;
  - exit code 0 means every check passed and the page logged no errors.

## Write a scenario

Copy `tests/e2e/scenarios/smoke.mjs`. A scenario exports:
- `meta = {title, viewport: {width, height, dpr, mobile}}`.
- A default async function that receives these helpers:

| Helper | What it does |
|---|---|
| `page.goto()` | Opens `index.html` and waits until it has rendered. |
| `page.click(selector, text?)` | Real mouse click on the first visible element matching `selector` (optionally containing `text`), or on a point `{x, y}`. |
| `page.clickInCard(name, buttonSel = "[data-map]")` | Clicks a button inside the card titled `name`. The default button is Show on map. |
| `page.type(text)`, `page.key("Enter")` | Typing and keys. |
| `page.wheel(x, y, dy)` | Mouse wheel. |
| `page.setFiles("#fileInput", newestSaves(1))` | Loads save metadata files as if picked in the file dialog (`newestSaves` comes from `driver.mjs`). |
| `page.eval(js)` | Runs JS in the page and returns the value. The page's globals (`MV`, `S`, `WEAPONS`, `MAP`) are reachable. |
| `page.waitFor(js)`, `page.frames(ms)` | Waits for a condition, or for the page to draw. |
| `shot(label, {full})` | Saves a numbered screenshot. |
| `check(label, ok, detail)` | Records a pass/fail check. |
| `note(text)` | Records a note. |
| `state(label)` | Returns and records the map state. |

`page.send(method, params)` and `page.on` give raw DevTools access. `s11_byo_chat.mjs` uses them to serve the page over http and stand in for openrouter.ai (`Fetch.requestPaused`), (and for api.openai.com and api.anthropic.com), so the chat's AI box (including the site attribution headers OpenRouter gets), sign-in, the OpenRouter guide, the covered own-key option with its cheapest-first model list, and the answers are tested without any real account or network call. `s12_public_site.mjs` serves `site/` with the headers from `site/_headers` (the live Content-Security-Policy) and checks the public copy: the map from the game files (a pin opened under the CSP), no wiki screenshots, the fan-work notice, the chat under the CSP, the tab icons (SVG, 32 px and home-screen PNGs) loading under it, room in it for Cloudflare's Web Analytics beacon, and that the CSP blocks other hosts. `s14_search.mjs` checks the search: whole-word matching ("side" no longer finds Northside), name first and the rest in rank order in one grid, highlights and the cards' Matched in lines, typos, punctuation and synonyms, every status while searching, and the list of matches under the box with where each matched (mouse, keyboard, phone). `s13_first_visit.mjs` walks a first visit with no save: everything available, the Journal greyed out until Custom progression is turned on (and remembered), the save-loading guide on desktop and phone, and the chat's connect bar. `s15_unlocks.mjs` checks when weapons open: ticking the story in the Journal step by step (prologue, The Heist, Playing for Time, Transmission) opens the right weapons, unticking closes them, the cards' notes (NCPD area, world loot, best guess, endings), and that every job finished in the saves on this machine is open given the rest of its save (only the finished-job lists are read). `s16_owned_from_save.mjs` loads the newest save's `metadata.9.json` and `sav.dat` and checks Owned against a second sav.dat reader written in the test: same iconics, same place (backpack, stash, other), Missed only for weapons not held, the card's place line, a tick carried over from before the save, and a reload keeping it. `s19_map_markers.mjs` checks pins on the game's own map markers: Raiju, Agaou and Sparky on their Increased Criminal Activity's entrance marker with the loot as the gold ◆, named by the game's fast travel point; every marker pin is one the game shows by default and none sits on a loot marker shown only from inside; Raiju's map details and card say what the pin and the ◆ are. `s20_gig_gates.mjs` checks when gigs open, from the game's scripts: Dogtown's gigs in three groups (after Phantom Liberty's start; after *Get It Together*'s Pyramid scene; after *Firestarter*), *Concrete Cage Trap* after 19 of Regina's Watson gigs and the fixers' reward jobs after all of theirs; made-up saves before and after the Pyramid scene (the card names the fact the save lacks, and ticking past the save lifts it) and with 18 or 19 of Regina's gigs (the card counts them); and that every local save has set the facts of each job it finished. `s18_save_facts.mjs` checks the save's quest facts: made-up facts give the right statuses (Doom Doom lost after a fight in The Pickup and not sold by Herold unless Dum Dum died; missed Chaos sold only if the boss fight was skipped; Errata and Yasha sold; "V has had it" stops Herold), the card's lines and the Herold badge's rule; then the newest real save's facts match a second reader written in the test, and so does Herold's rule on them. `s17_map_layouts.mjs` checks where a weapon's details go: beside the map on a wide page (the map narrows, then gets its width back on close), docked on the map's left edge at 720-900 px (and folding to a strip), and that Wild Dog's fan, its gold ◆ and their labels stay in view and clear of the details each time.

**Modded fork only.** `s21_modded.mjs` checks the weapons that installed mods add:
- the modules on disk: every weapon with a located source has a pin, and every fact has the file it was read from;
- off by default (the page shows the game's own weapons only), on with the *Modded* chip, remembered after a reload;
- a modded card: mod badge, console command, numbers from the game data, "How we know", mod page link, the second source (*Also*);
- a weapon nothing hands out (Kodama): a full card that says the console command is the only way;
- statuses from made-up saves: Watson's in the prologue, shop level gates (9, 17, 25), the rest in Act 2, Gambiteer missed once its gig is done;
- the save's inventory: a shop copy counts as the weapon;
- search by the mod's name, the map's marked pins, a pickup's map details;
- the public copy: no local extras script and no mod icons.

In this fork `s16_owned_from_save.mjs` also allows for modded weapons in the newest save (counted only while *Modded* is on), and `s11_byo_chat.mjs`'s test server serves `local/mods-local.js`.

`state()` returns:
- the view and renderer (`webgl2`, `webgl1` or `2d picture`) and the zoom `k`;
- the selected weapon (`sel` / `selName`);
- the popup name, note and chips;
- how many pins are selected, dimmed and fanned out;
- whether the selected pin is in view and not covered by the popup.
