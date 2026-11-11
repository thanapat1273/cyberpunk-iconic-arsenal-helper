// s18: the save's quest facts (sav.dat FactsDB). Part 1 sets made-up facts and checks the statuses they lead to (Doom Doom
// lost after a fight in The Pickup, Herold Lowe's own rules). Part 2 loads the newest real save and checks the page's
// facts against a separate reader written here, and Herold's rule against them.
import fs from "node:fs";
import path from "node:path";
import { newestSaves } from "../driver.mjs";
export const meta = { title: "S18: save facts: choices that lose a weapon, and when Herold Lowe sells it", viewport: { width: 1440, height: 900, dpr: 1 } };

// --- a second, independent reader for the facts (Node) ---
function unlz4(src, dst, at) {
  let i = 0;
  while (i < src.length) {
    const t = src[i++]; let n = t >> 4;
    if (n === 15) for (let x = 255; x === 255;) { x = src[i++]; n += x; }
    src.copy(dst, at, i, i + n); at += n; i += n;
    if (i >= src.length) break;
    const back = src.readUInt16LE(i); i += 2;
    let m = (t & 15) + 4;
    if ((t & 15) === 15) for (let x = 255; x === 255;) { x = src[i++]; m += x; }
    for (let k = 0; k < m; k++, at++) dst[at] = dst[at - back];
  }
  return at;
}
const fnv = s => { let h = 0x811c9dc5; for (const c of Buffer.from(s, "latin1")) h = Math.imul(h ^ c, 0x01000193) >>> 0; return h; };
export function factsOf(file, names) {
  const b = fs.readFileSync(file);
  const fz = b.indexOf("FZLC"), n = b.readUInt32LE(fz + 4);
  const blocks = [...Array(n)].map((_, k) => [b.readUInt32LE(fz + 8 + 12 * k), b.readUInt32LE(fz + 12 + 12 * k), b.readUInt32LE(fz + 16 + 12 * k)]);
  const data = Buffer.alloc(blocks.reduce((a, x) => a + x[2], 0));
  let at = 0;
  for (const [o, c] of blocks) at = unlz4(b.subarray(o + 8, o + c), data, at);
  let i = b.readUInt32LE(b.length - 8) + 4;
  const v = () => { let x = b[i++], r = x & 63, s = 6; const neg = x & 128; let more = x & 64;
    while (more) { x = b[i++]; r += (x & 127) * 2 ** s; s += 7; more = x & 128; } return neg ? -r : r; };
  const want = new Map(names.map(nm => [fnv(nm), nm])), out = {};
  for (let k = v(); k > 0; k--) {
    const l = Math.abs(v()); const name = b.toString("latin1", i, i + l); i += l;
    const off = b.readUInt32LE(i + 8) - blocks[0][0]; i += 16;
    if (name !== "FactsTable") continue;
    let p = off + 4, x = data[p++], cnt = x & 63, s = 6, more = x & 64;
    while (more) { x = data[p++]; cnt += (x & 127) * 2 ** s; s += 7; more = x & 128; }
    for (let j = 0; j < cnt; j++) { const nm = want.get(data.readUInt32LE(p + 4 * j)); if (nm) out[nm] = data.readInt32LE(p + 4 * cnt + 4 * j); }
  }
  return out;
}

export default async function ({ page, shot, check, note }) {
  await page.goto();
  const IDS = ["doom-doom", "chaos", "errata", "yasha", "apparition", "plan-b"];
  const run = (finished, facts, ids = {}) => page.eval(`(() => {
    S.save = {name: "test", ts: 1, playthroughID: "t", finished: ${JSON.stringify(finished)}, active: [], tracked: "", pl: true, level: 50, attrs: {},
              inv: {ids: ${JSON.stringify(ids)}, facts: ${JSON.stringify(facts)}}};
    const F = finishedSet(), A = activeSet(), o = {};
    for(const id of ${JSON.stringify(IDS)}){ const w = WEAPONS.find(x => x.id === id), s = weaponStatus(w, F, A);
      o[id] = {status: s.status, viaLowe: !!s.viaLowe, lost: !!s.lost, heroldNo: s.heroldNo || null, sure: !!s.heroldSure}; }
    return o; })()`);
  const base = ["q000", "q001", "q003", "q004", "q005", "q101", "q103", "q105", "q110", "q112", "q301"];

  // the hostile Pickup (the user's own route): Royce killed in his boss fight, Dum Dum alive
  let r = await run(base, {q003_royce_dead: 1, q003_combat_scenario: 1, q003_done: 1, q105_done: 1});
  note("hostile Pickup: " + JSON.stringify(r));
  check("hostile Pickup: Doom Doom is lost, and Herold won't sell it (Dum Dum didn't die)",
    r["doom-doom"].status === "passed" && r["doom-doom"].lost && r["doom-doom"].heroldNo === "rule", r["doom-doom"]);
  check("hostile Pickup: missed Chaos isn't sold either (the boss fight happened)", r.chaos.status === "passed" && r.chaos.heroldNo === "rule", r.chaos);
  check("Errata missed after Evelyn's line: Herold sells it (his rule holds on the save)", r.errata.status === "available" && r.errata.viaLowe && r.errata.sure, r.errata);
  check("Yasha (ended Twitch drop): Herold sells it once Dogtown opens", r.yasha.status === "available" && r.yasha.viaLowe, r.yasha);
  check("Plan B is no longer a Herold backup (he only sells it on Phantom Liberty's quick start)",
    await page.eval(`!WEAPONS.find(w => w.id === "plan-b").lowe`), null);

  // a peaceful deal, then Dum Dum died fighting Militech: both come from Herold
  r = await run(base, {q003_dumdum_dead: 1, q003_royce_bossfight_avoided: 1, q003_done: 1});
  note("peaceful Pickup, Dum Dum dead: " + JSON.stringify(r));
  check("Dum Dum died: Doom Doom lost in its job, but Herold sells it", r["doom-doom"].status === "available" && r["doom-doom"].lost && r["doom-doom"].viaLowe, r["doom-doom"]);
  check("no boss fight: Herold sells Chaos", r.chaos.status === "available" && r.chaos.viaLowe && r.chaos.sure, r.chaos);

  // a peaceful deal and Dum Dum alive: Doom Doom still comes from Second Conflict
  r = await run(base, {q003_royce_bossfight_avoided: 1, q003_done: 1});
  check("peaceful Pickup, Dum Dum alive: Doom Doom isn't lost", !r["doom-doom"].lost && r["doom-doom"].status !== "passed", r["doom-doom"]);

  // V has had it before: the game's own flag stops Herold
  r = await run(base, {q003_royce_bossfight_avoided: 1, kenshin_royce_owned: 1, ashura_twitch_owned: 1});
  check("had Chaos before (sold or dismantled): Herold won't sell it again", r.chaos.status === "passed" && r.chaos.heroldNo === "had", r.chaos);
  check("had Yasha before: back to its gate", r.yasha.status === "locked", r.yasha);

  // the card says so
  await run(base, {q003_royce_dead: 1, q003_combat_scenario: 1});
  await page.eval(`S.filter.status = "all"; render(); document.querySelector('#cards .card[data-id="doom-doom"]').scrollIntoView({block: "center"})`);
  await page.frames(200);
  const card = await page.eval(`document.querySelector('#cards .card[data-id="doom-doom"] .why').textContent`);
  note(card);
  check("Doom Doom's card: lost on this save, and why Herold won't sell it", /Lost on this save/.test(card) && /Herold Lowe won't sell it on this save: he only does once Dum Dum died/.test(card), card);
  await shot("doom-doom-lost");

  // without a save's facts the card gives Herold's rule in words
  await page.eval(`S.save.inv = {ids: {}}; render()`);
  await page.frames(100);
  const badge = await page.eval(`document.querySelector('#cards .card[data-id="doom-doom"] .badge.lowe').title`);
  check("Herold badge names his rule", /Dum Dum died in The Pickup/.test(badge), badge);

  // --- part 2: the newest real save ---
  const meta9 = newestSaves(1)[0];
  if (!meta9) { note("no saves on this machine: real-save part skipped"); return; }
  const sav = path.join(path.dirname(meta9), "sav.dat");
  await page.goto();
  await page.setFiles("#fileInput", [meta9, sav]);
  await page.waitFor(`S.save && S.save.inv && (S.save.inv.ids || S.save.inv.error || S.save.inv.missing)`, 30000);
  await page.frames(200);
  const got = await page.eval(`({facts: S.save.inv.facts || null, err: S.save.inv.error || null, names: [...factNames().values()]})`);
  check("page read the save's facts", !!got.facts, got.err);
  const t0 = Date.now(); const expected = factsOf(sav, got.names); note(`Node reader: ${Object.keys(expected).length} of ${got.names.length} facts in ${Date.now() - t0} ms`);
  const same = got.facts && JSON.stringify(Object.entries(got.facts).sort()) === JSON.stringify(Object.entries(expected).sort());
  check("page and the separate reader agree on every fact", same, { page: got.facts && Object.keys(got.facts).length, node: Object.keys(expected).length });
  const live = await page.eval(`(() => { const F = finishedSet(), A = activeSet(), o = {};
    WEAPONS.filter(w => w.herold || w.lostIf).forEach(w => { const s = weaponStatus(w, F, A); o[w.id] = [s.status, s.viaLowe ? "herold" : s.heroldNo || "", s.lost ? "lost" : ""].filter(Boolean).join(" "); });
    return o; })()`);
  note("this save: " + JSON.stringify(live));
  // Herold's rule, worked out here from the Node reader's facts
  const W = JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../../../weapons.json"), "utf8"));
  const f = nm => expected[nm] || 0;
  const op = (x, o, v) => o === ">=" ? x >= v : o === "<=" ? x <= v : o === "==" ? x === v : o === ">" ? x > v : o === "<" ? x < v : x !== v;
  const pageSells = await page.eval(`Object.fromEntries(WEAPONS.filter(w => w.herold).map(w => [w.id, heroldSells(w)]))`);
  const nodeSells = Object.fromEntries(W.filter(w => w.herold).map(w => [w.id,
    !(w.herold.owned && f(w.herold.owned) > 0) && w.herold.rule.every(([n, o, v]) => op(f(n), o, v))]));
  const disagree = Object.keys(nodeSells).filter(id => pageSells[id] !== nodeSells[id]);
  note("Herold sells on this save (rule holds): " + Object.keys(nodeSells).filter(id => nodeSells[id]).join(", "));
  check("Herold's rule on the page matches the separate reader's facts", !disagree.length, disagree);
}
