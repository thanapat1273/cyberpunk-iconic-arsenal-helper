// s21: iconics the game puts in more than one place (data/gamefiles/occasions.json, game_pins.json "appearances").
// Genjiroh: the Arasaka Estate desk and Play It Safe's parade; Death and Taxes: Clouds and, if left there, Judy's
// apartment. The pins sit on the game's own placed copies (not a fast travel point), the card and the map details show
// a toggle, and the chosen occasion drives the card's words, its needs, the pin and "Show on map". Also: Erebus is
// pinned on its own Crafting Spec, not on the Canto deck's (a recipe that only hides when V has Erebus).
import fs from "node:fs";
import path from "node:path";
export const meta = { title: "S21: occasions: several places the game puts an iconic (toggle on card and map)", viewport: { width: 1440, height: 900, dpr: 1 } };

const DATA = p => JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../../../data/gamefiles", p), "utf8"));
const GP = Object.fromEntries(DATA("game_pins.json").map(r => [r.id, r]));
const FT = DATA("fast_travel.json");
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

export default async function ({ page, shot, check, note }) {
  await page.goto();

  // --- the data: pins on the game's own placed copies ---
  const W = await page.eval(`Object.fromEntries(["genjiroh", "death-and-taxes", "erebus"].map(id => { const w = WEAPONS.find(x => x.id === id);
    return [id, {loc: {x: w.loc.x, y: w.loc.y}, occ: (w.occ || []).map(o => ({tab: o.tab, x: o.loc.x, y: o.loc.y, how: o.howToGet, req: o.requires, where: o.location, game: o.loc.game}))}]; }))`);
  const g = W.genjiroh, apps = GP.genjiroh.appearances || [];
  const estateFT = FT.find(p => p.name === "Arasaka Estate");
  note(JSON.stringify(g.occ.map(o => [o.tab, Math.round(o.x), Math.round(o.y), o.where])));
  check("Genjiroh: two occasions in story order, Play It Safe first and the Arasaka Estate second", g.occ.length === 2 && g.occ[0].tab === "Play It Safe" && g.occ[1].tab === "Arasaka Estate", g.occ.map(o => o.tab));
  check("Genjiroh: each pin is on one of the game's placed copies (within 1 m)", g.occ.every(o => apps.some(a => dist(o, a) < 1)), apps.map(a => [a.job, a.place]));
  check("Genjiroh's estate pin is inside the estate, not on its fast travel point at the gate (200 m+)", dist(g.occ[1], estateFT) > 200, Math.round(dist(g.occ[1], estateFT)));
  check("Genjiroh: the Play It Safe copy is in Japantown and needs Play It Safe", /Japantown/.test(g.occ[0].where) && g.occ[0].req.some(r => r.name === "Play It Safe" && r.state === "active"), g.occ[0]);
  const d = W["death-and-taxes"];
  check("Death and Taxes: Clouds during Ex-Factor, then Judy's apartment in Kabuki once Ex-Factor is done",
    d.occ.length === 2 && /Japantown/.test(d.occ[0].where) && /Kabuki/.test(d.occ[1].where) && d.occ[1].req.some(r => r.state === "done" && r.fact === "sq026_02_done"), d.occ);
  const erebusSpec = GP.erebus;
  check("Erebus: pinned on its own Crafting Spec (the haunted gun recipe), not on the Canto deck's", /haunted_gun_recipe/.test(erebusSpec.label || "") && dist(W.erebus.loc, erebusSpec) < 1, erebusSpec.label);
  // weapons inside entity templates (template_items.py), positions checked against their prefab
  const P = await page.eval(`Object.fromEntries(["lizzie", "carmen", "skippy", "dying-night"].map(id => { const w = WEAPONS.find(x => x.id === id), l = w.loc;
    return [id, {x: (l.drop || l).x, y: (l.drop || l).y, src: l.game && l.game.source, ref: l.game && l.game.ref, occ: (w.occ || []).map(o => o.tab), how: (w.occ || []).map(o => o.howToGet)}]; }))`);
  note(JSON.stringify(P));
  check("Lizzie: pinned on its token in Lizzie's Bar (q105_mox_gun_token.ent), not on the bar's landmark",
    /mox gun token/.test(P.lizzie.ref || "") && dist(P.lizzie, GP.lizzie) < 1 && dist(P.lizzie, {x: -1188.9, y: 1566.2}) > 10, P.lizzie);
  check("Carmen: its token's spot comes from its prefab (Dogtown, by the Black Sapphire), not the Little China row it was paired with",
    dist(P.carmen, {x: -1825, y: -2400}) < 20, P.carmen);
  check("Skippy: the alley first, Regina's case once Machine Gun is done", P.skippy.occ.join() === "Vista del Rey alley,Regina's case" && /Regina/.test(P.skippy.how[1]), P.skippy);
  check("Dying Night: on its job's journal pin at Wilson's shop, not the atrium's fast travel point", dist(P["dying-night"], {x: -1447, y: 1318}) < 5, P["dying-night"]);
  const ereb = await page.eval(`(() => { const l = WEAPONS.find(x => x.id === "erebus").loc; return {point: l.pointName, note: l.note}; })()`);
  check("Erebus's card names the engineering repair bay (the door under the big fan) and the way in without Technical 20",
    /Engineering repair bay/.test(ereb.point) && /ventilation fan/.test(ereb.note) && /Technical Ability 20/.test(ereb.note), ereb);

  // --- the card: a toggle; the chosen occasion drives the words and the needs ---
  await page.eval(`S.filter.status = "all"; S.filter.q = "genjiroh"; document.querySelector("#search").value = "Genjiroh"; render()`);
  await page.frames(200);
  const cardOf = () => page.eval(`(() => { const c = document.querySelector('#cards .card[data-id="genjiroh"]'); if(!c) return null;
    return {btns: [...c.querySelectorAll(".occb")].map(b => [b.textContent.trim().replace(/\\s+/g, " "), b.getAttribute("aria-pressed")]),
      get: c.querySelector(".kv dd").textContent.trim(), where: c.querySelector(".kv .locline") ? c.querySelector(".kv .locline").textContent : "",
      needs: [...c.querySelectorAll(".reqs li")].map(li => li.textContent.replace(/\\s+/g, " ").trim()).join(" | "), pill: c.querySelector(".pill").textContent}; })()`);
  let c = await cardOf();
  note(JSON.stringify(c));
  check("Genjiroh's card: a toggle with both places, the 1st pressed", c && c.btns.length === 2 && c.btns[0][1] === "true" && /Play It Safe/.test(c.btns[0][0]) && /Arasaka Estate/.test(c.btns[1][0]), c && c.btns);
  check("1st occasion: Play It Safe's words, Japantown, and the job it needs", /code 2906/.test(c.get) && /Japantown/.test(c.where) && /Play It Safe/.test(c.needs), c);
  await page.eval(`document.querySelector('#cards .card[data-id="genjiroh"]').scrollIntoView({block: "center"})`);
  await page.frames(250);
  await shot("genjiroh-card-play-it-safe");
  await page.click('#cards .card[data-id="genjiroh"] .occb[data-i="1"]');
  await page.frames(250);
  c = await cardOf();
  note(JSON.stringify(c));
  check("2nd occasion: the estate's words and place", c.btns[1][1] === "true" && /Arasaka Estate \(North Oak\)/.test(c.get) && /North Oak/.test(c.where), c);
  await shot("genjiroh-card-estate");

  // --- Show on map: the pin of the chosen occasion; switching in the details moves the pin ---
  await page.click('#cards .card[data-id="genjiroh"] [data-map]');
  await page.frames(900);
  const mapState = () => page.eval(`(() => { const w = WEAPONS.find(x => x.id === "genjiroh"), s = siteOf("genjiroh"), p = document.querySelector("#mapPop");
    return {sel: MV.sel, x: w.loc.x, y: w.loc.y, site: s && s.key, pressed: [...p.querySelectorAll(".occb")].map(b => b.getAttribute("aria-pressed")),
      text: p.textContent.replace(/\\s+/g, " ").slice(0, 500), selPin: !!document.querySelector("#pins .pin.sel")}; })()`);
  let m = await mapState();
  note(JSON.stringify(m));
  check("Show on map from the 2nd occasion: the selected pin is the estate copy, and the details show the toggle on it",
    m.sel === "genjiroh" && dist(m, g.occ[1]) < 1 && m.pressed.join() === "false,true" && m.selPin && /Arasaka Estate/.test(m.text), m);
  await shot("genjiroh-map-estate");
  await page.eval(`(() => { const s = siteOf("genjiroh"); MV.k = Math.min(kMax(), 28); MV.tx = MV.W * 0.4 - s.px * MV.k; MV.ty = MV.H / 2 - s.py * MV.k; draw(); })()`);
  await page.frames(500);
  await shot("genjiroh-map-estate-close");
  await page.click('#mapPop .occb[data-i="0"]');
  await page.frames(900);
  m = await mapState();
  note(JSON.stringify(m));
  check("switching to the 1st occasion in the details moves the selected pin to Play It Safe's parade", m.sel === "genjiroh" && dist(m, g.occ[0]) < 1 && m.pressed.join() === "true,false" && m.selPin && /code 2906/.test(m.text), m);
  await shot("genjiroh-map-play-it-safe");

  // --- status: the best occasion counts, and shows first until the visitor picks one ---
  const run = (finished, facts) => page.eval(`(() => {
    S.occPicked = {};
    S.save = {name: "test", ts: 1, playthroughID: "t", finished: ${JSON.stringify(finished)}, active: [], tracked: "", pl: true, level: 50, attrs: {},
              inv: {ids: {}, facts: ${JSON.stringify(facts)}}};
    autoOcc(); const F = finishedSet(), A = activeSet(), o = {};
    for(const id of ["genjiroh", "death-and-taxes"]){ const w = WEAPONS.find(x => x.id === id), s = weaponStatus(w, F, A);
      o[id] = {status: s.status, occSt: s.occSt, shown: occIndex(w)}; }
    return o; })()`);
  const act2 = ["q000", "q001", "q003", "q004", "q005", "q101"];
  let r = await run([...act2, "q112"], {});
  note("Takemura's line done: " + JSON.stringify(r));
  check("after Play It Safe, Genjiroh is still available (the estate copy), and the estate shows", r.genjiroh.status === "available" && r.genjiroh.occSt[0] === "passed" && r.genjiroh.shown === 1, r.genjiroh);
  r = await run([...act2, "q105"], {q112_safehouse_call_done: 1});
  check("Play It Safe over (q112_safehouse_call_done) while Takemura's line goes on: its copy is gone, the estate shows",
    r.genjiroh.occSt[0] === "passed" && r.genjiroh.occSt[1] === "available" && r.genjiroh.shown === 1, r.genjiroh);
  r = await run([...act2, "q105", "q110"], {sq026_02_done: 1});
  note("Ex-Factor done (fact), not taken: " + JSON.stringify(r));
  check("Ex-Factor done and Death and Taxes not taken: it's available at Judy's apartment, and that occasion shows",
    r["death-and-taxes"].status === "available" && r["death-and-taxes"].occSt[0] === "passed" && r["death-and-taxes"].shown === 1, r["death-and-taxes"]);
  r = await run([...act2, "q105", "q110"], {});
  check("before Ex-Factor ends, Death and Taxes shows Clouds", r["death-and-taxes"].shown === 0 && r["death-and-taxes"].occSt[1] === "locked", r["death-and-taxes"]);
  await page.eval(`S.save = null; S.occPicked = {}; render()`);

  // search finds it by either place
  const hits = await page.eval(`(() => { S.filter.q = "play it safe"; document.querySelector("#search").value = "play it safe"; render();
    return [...document.querySelectorAll("#cards .card")].map(c => c.dataset.id); })()`);
  check("searching 'play it safe' finds Genjiroh (its 2nd occasion) whichever occasion shows", hits.includes("genjiroh"), hits.slice(0, 8));
}
