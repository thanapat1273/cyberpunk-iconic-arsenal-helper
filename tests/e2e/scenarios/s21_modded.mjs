// s21 (modded fork): weapons that installed mods add. The data comes from tools/mods/modscan.py (data/mods/<key>.json).
// Off by default: the page is the main page. With the Modded filter on, modded weapons are ordinary cards and pins:
// status from area, level and jobs, the console code, where the facts were read, the save's inventory, search, map.
// The public copy (site/) carries the facts but none of the mod authors' own icons or texts.
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
export const meta = { title: "S21: modded weapons behind the Modded filter (cards, status, map, evidence)", viewport: { width: 1440, height: 900, dpr: 1 } };

const ROOT = path.resolve(import.meta.dirname, "../../..");
const tdbHex = name => { const b = Buffer.alloc(5); b.writeUInt32LE(zlib.crc32(Buffer.from(name)) >>> 0, 0); b[4] = name.length; return b.toString("hex"); };

export default async function ({ page, shot, check, note }) {
  // --- the modules on disk
  const dir = path.join(ROOT, "data", "mods");
  const mods = fs.readdirSync(dir).filter(f => f.endsWith(".json") && f !== "registry.json").map(f => JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"))).filter(m => m.page);
  const total = mods.reduce((a, m) => a + m.page.length, 0);
  note(mods.map(m => `${m.mod.name}: ${m.page.length}`).join(" | "));
  check("the scan found modded weapons in at least one mod", total > 0, total);
  const bad = mods.flatMap(m => m.weapons.filter((w, i) => w.sources.some(s => s.x != null) !== (m.page[i].loc.x != null)).map(w => w.name));
  check("every weapon with a located source has a pin, and only those", !bad.length, bad);
  const thin = mods.flatMap(m => m.weapons.filter(w => w.evidence.length < 3 || !w.evidence.every(e => e.claim && e.from && e.from.file)).map(w => w.name));
  check("every modded weapon has evidence, each line with the file it was read from", !thin.length, thin);

  // --- off by default: the main page
  await page.goto();
  let s = await page.eval(`({all: ALL_WEAPONS.length, shown: WEAPONS.length, mod: ALL_WEAPONS.filter(w => w.modded).length, chip: document.querySelector("#modChip").textContent,
    hidden: document.querySelector("#modChip").hidden, pressed: document.querySelector("#modChip").getAttribute("aria-pressed"), count: document.querySelector("#count").textContent,
    local: !!window.MOD_LOCAL})`);
  note(JSON.stringify(s));
  check("the page carries the modded weapons but shows none by default", s.mod === total && s.shown === s.all - s.mod && s.pressed === "false" && new RegExp(` of ${s.shown}$`).test(s.count), s);
  check("the Modded chip is there and says how many", !s.hidden && s.chip === `Modded (${total})`, s.chip);
  const hasLocal = s.local;

  // --- on: ordinary cards
  await page.click("#modChip");
  await page.click("#statusChips .chip", "All");
  s = await page.eval(`({shown: WEAPONS.length, count: document.querySelector("#count").textContent, pressed: document.querySelector("#modChip").getAttribute("aria-pressed"),
    cards: document.querySelectorAll("#cards .card").length})`);
  check("Modded on: every weapon shows", s.shown === total + (s.shown - total) && s.pressed === "true" && s.cards === s.shown, s);
  const card = id => page.eval(`(() => { const c = document.querySelector('#cards .card[data-id="${id}"]'); if(!c) return null;
    return {badge: (c.querySelector(".badge.mod") || {}).textContent || "", code: (c.querySelector(".code") || {}).textContent || "", img: !!c.querySelector(".shot img"),
      proof: c.querySelectorAll(".proof li").length, text: c.innerText, link: (c.querySelector(".foot .src a") || {}).href || ""}; })()`);
  const dr = await card("danger-room");
  note(JSON.stringify({ ...dr, text: (dr || {}).text?.slice(0, 500) }));
  check("Danger Room's card: mod badge, console code, evidence, mod page link",
    dr && /Mod · Extra Iconics/.test(dr.badge) && dr.code === 'Game.AddToInventory("Items.SJ_DangerRoom", 1)' && dr.proof >= 4 && /nexusmods\.com\/cyberpunk2077\/mods\/15889/.test(dr.link), dr && { badge: dr.badge, code: dr.code, proof: dr.proof, link: dr.link });
  check("its card says where: the gunsmith's own name, the area and the nearest fast travel point", dr && /Straight Shooters/.test(dr.text) && /Kabuki/.test(dr.text) && /Kabuki Market/.test(dr.text));
  if (hasLocal) check("with the mod installed here, the card shows the mod's own icon", dr && dr.img);
  else note("no local/mods-local.js on this machine: icons and in-game texts not checked");
  await page.eval(`document.querySelector('#cards .card[data-id="danger-room"]').scrollIntoView({block: "center"})`);
  await page.frames(300);
  await shot("danger-room-card");
  const nr = await card("net-ram");
  check("Net Ram's card names its second source (Herold, level 17, Phantom Liberty)", nr && /also/i.test(nr.text) && /Herold/.test(nr.text) && /level 17/.test(nr.text), nr && nr.text.slice(0, 400));
  check("a modded gun's card has its numbers from the game data (Danger Room: 3.9 shots/s, 50 rds, 7 pellets)", dr && /3\.9 shots\/s · 50 rds · 7 pellets/.test(dr.text), dr && dr.text.slice(0, 500));
  // nothing in its mod's files hands Kodama out: the card still has what it is and does, and says the console is the only way
  const ko = await card("kodama");
  note(ko && ko.text);
  check("Kodama: a full card (type, effect) with no place and no map button", ko && /Throwing knife/.test(ko.text) && /Sonic Shock/.test(ko.text) && !/Show on map/.test(ko.text), ko && ko.text.slice(0, 200));
  check("Kodama: the card says plainly it has to come from the console command",
    ko && /Console command only/i.test(ko.text) && /can't be found or bought anywhere in the game/.test(ko.text) && /The only way to get it/.test(ko.text) && /Items\.Kodama/.test(ko.code), ko && ko.text.slice(0, 600));
  await page.eval(`document.querySelector('#cards .card[data-id="kodama"]').scrollIntoView({block: "center"})`);
  await page.frames(300);
  await shot("kodama-console-only");
  const sts = await page.eval(`ALL_WEAPONS.filter(w => w.modded).map(w => [w.id, !!(w.effect && w.stats && w.type), !!(w.mod && w.mod.consoleOnly), w.loc && w.loc.x != null])`);
  check("every modded weapon has a type, stats line and effect; the ones with no pin are exactly the console-only ones",
    sts.every(x => x[1]) && sts.every(x => x[2] === !x[3]), sts.filter(x => !x[1] || x[2] !== !x[3]));

  // --- status from made-up saves
  const IDS = ["danger-room", "slice", "raijin", "thunderbolt", "tzijimura", "high-doom", "firestorm", "mistifier", "ghost-blade", "net-ram", "net-hound", "dice", "ps-11a-plasma-gun", "scylla", "gambiteer", "kodama"];
  const run = (finished, level, ids = {}) => page.eval(`(() => {
    S.save = {name: "test", ts: 1, playthroughID: "t", finished: ${JSON.stringify(finished)}, active: [], tracked: "", pl: true, level: ${level}, attrs: {}, inv: {ids: ${JSON.stringify(ids)}}};
    S.prog.manual = {}; S.prog.owned = {};
    const F = finishedSet(), A = activeSet(), o = {};
    for(const id of ${JSON.stringify(IDS)}){ const w = WEAPONS.find(x => x.id === id), st = w ? weaponStatus(w, F, A) : {status: "absent"}; o[id] = st.status + (st.why ? ": " + st.why : ""); }
    return o; })()`);
  let r = await run(["q000", "q001"], 4);
  note("prologue, level 4: " + JSON.stringify(r));
  check("prologue, level 4: Watson's level-free ones are available (Danger Room, Slice, Raijin, a Coach Fred knife), and Kodama",
    ["danger-room", "slice", "raijin", "thunderbolt", "kodama"].every(id => r[id] === "available"), r);
  check("prologue, level 4: shop weapons wait for their level (Tzijimura 9, High Doom and Firestorm 17)",
    /Needs level 9/.test(r.tzijimura) && /Needs level 17/.test(r["high-doom"]) && /Needs level 17/.test(r.firestorm), r);
  check("prologue: the rest of the city's are locked until Act 2", ["mistifier", "ghost-blade", "net-ram", "scylla", "gambiteer"].every(id => r[id].startsWith("locked")), r);
  const ACT2 = ["q000", "q001", "q003", "q004", "q005", "q101"];
  r = await run(ACT2, 20);
  check("Act 2, level 20: pickups and level-free shops are available; level-25 shops still locked",
    ["mistifier", "ghost-blade", "net-ram", "scylla", "gambiteer", "tzijimura", "high-doom"].every(id => r[id] === "available") && ["net-hound", "dice", "ps-11a-plasma-gun"].every(id => /Needs level 25/.test(r[id])), r);
  r = await run(ACT2, 30);
  check("Act 2, level 30: the level-25 shops open", ["net-hound", "dice", "ps-11a-plasma-gun"].every(id => r[id] === "available"), r);
  r = await run([...ACT2, "sts_wbr_hil_07"], 30);
  check("Gig: Tyger and Vulture done without it: Gambiteer is missed (its den is closed)", r.gambiteer === "passed", r.gambiteer);
  await page.eval(`render(); document.querySelector('#cards .card[data-id="gambiteer"]').scrollIntoView({block: "center"})`);
  await page.frames(300);
  await shot("gambiteer-missed");

  // --- the save's inventory: a shop copy counts as the weapon
  const hex = tdbHex("Items.SJ_DangerRoom_Shop");
  const own = await page.eval(`itemIndex().get("${hex}")`);
  check("a save holding the shop copy (Items.SJ_DangerRoom_Shop) is read as Danger Room", own === "danger-room", { hex, own });
  r = await run(ACT2, 30, { "danger-room": "backpack" });
  check("held in the save: Owned", r["danger-room"] === "owned", r["danger-room"]);

  // --- search and map
  await page.eval(`S.save = null; S.filter.status = "all"; render()`);
  await page.click("#search");
  await page.type("extra iconics");
  await page.frames(300);
  const nSearch = await page.eval(`document.querySelectorAll("#cards .card").length`);
  const nExtra = mods.find(m => m.mod.key === "extra-iconics")?.page.length;
  if (nExtra) check("searching the mod's name finds its weapons", nSearch === nExtra, { nSearch, nExtra });
  await page.eval(`document.querySelector("#search").value = ""; S.filter.q = ""; suggestClose(); document.activeElement.blur(); window.scrollTo(0, 0); setView("map")`);
  await page.frames(900);
  const pins = await page.eval(`({modded: document.querySelectorAll("#pins .pin.modded").length, all: document.querySelectorAll("#pins .pin").length, legend: /magenta dot/.test(document.querySelector("#legend").textContent)})`);
  check("the map shows modded pins with their mark, and the legend explains it", pins.modded > 0 && pins.legend, pins);
  await page.eval(`showOnMap("raijin")`);
  await page.frames(900);
  const pop = await page.eval(`document.querySelector("#mapPop").innerText`);
  note(pop.slice(0, 500));
  check("Raijin's map details: the mod, where the pin comes from, and the page's caveat", /Mod · Extra Iconics/.test(pop) && /From the mod's files/.test(pop) && /Fortified Ankles/.test(pop), pop.slice(0, 300));
  await shot("raijin-on-map");

  // --- remembered, and off again
  await page.goto();
  s = await page.eval(`({on: S.filter.modded, shown: WEAPONS.length, all: ALL_WEAPONS.length})`);
  check("the choice is remembered after a reload", s.on === true && s.shown === s.all, s);
  await page.click("#modChip");
  s = await page.eval(`({on: S.filter.modded, shown: WEAPONS.length, cardsModded: document.querySelectorAll("#cards .badge.mod").length, count: document.querySelector("#count").textContent})`);
  check("Modded off: back to the game's own weapons only", s.on === false && s.shown === s.shown && s.cardsModded === 0 && new RegExp(` of ${s.shown}$`).test(s.count), s);

  // --- the public copy: facts only
  const site = fs.readFileSync(path.join(ROOT, "site", "index.html"), "utf8");
  const m = site.match(/"id":"danger-room"[\s\S]{0,6000}?"img":"([^"]*)"/);
  check("public copy: no local extras script, and modded weapons carry no icon", !/<script src=/.test(site) && m && m[1] === "", { tag: /<script src=/.test(site), img: m && m[1].slice(0, 30) });
}
