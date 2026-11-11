// s20: when gigs open, from the game's scripts (tools/gamefiles/quest_flow.py, "Gig gates" in tools/gamefiles/README.md).
// Part 1 checks the gates read from the game files: Mr. Hands's Dogtown gigs in three groups (Phantom Liberty's start,
// Get It Together after the Pyramid scene, Firestarter's q304), Regina's tally for Concrete Cage Trap and the fixers'
// reward jobs. Part 2 gives made-up saves and checks the weapon statuses and the card's lines, the save's facts
// included. Part 3 reads every local save: each finished job's facts must be set in that save (saves that go on
// from a Phantom Liberty quick start included).
import fs from "node:fs";
import path from "node:path";
import { SAVES_DIR } from "../driver.mjs";
import { factsOf } from "./s18_save_facts.mjs";
export const meta = { title: "S20: gig gates from the game's scripts (story stage, Pyramid scene, fixer tallies, save facts)", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note }) {
  await page.goto();

  // --- part 1: the gates as read from the game files ---
  const Q = await page.eval(`(() => { const o = {};
    for(const k of ["sts_ep1_01", "sts_ep1_03", "sts_ep1_08", "sts_ep1_13", "sts_ep1_06", "sts_ep1_07", "sts_wat_kab_01", "watson_reward", "westbrook_reward"])
      o[k] = QUESTS[k] ? {pre: QUESTS[k].pre || [], facts: QUESTS[k].facts || []} : null;
    return o; })()`);
  const has = (k, kind, job) => (Q[k]?.pre || []).some(g => !g.count && g.kind === kind && g.any.includes(job));
  const cnt = k => (Q[k]?.pre || []).find(g => g.count);
  note(JSON.stringify(Object.fromEntries(Object.entries(Q).map(([k, v]) => [k, v && v.pre.map(g => g.count ? `${g.count} of ${g.any.length} ${g.label || ""}` : `${g.kind}:${g.any.join("|")}`)]))));
  check("Dogtown's first gigs open after Phantom Liberty's start (q301)", has("sts_ep1_01", "done", "q301"), Q.sts_ep1_01);
  for (const k of ["sts_ep1_03", "sts_ep1_08", "sts_ep1_13"])
    check(`${k} waits for Get It Together and the Pyramid scene (q303_hands_scene_done), not Phantom Liberty's start`,
      has(k, "started", "q303") && Q[k].facts.includes("q303_hands_scene_done"), Q[k]);
  for (const k of ["sts_ep1_06", "sts_ep1_07"])
    check(`${k} waits for Firestarter (q304) to be done`, has(k, "done", "q304"), Q[k]);
  const kab = cnt("sts_wat_kab_01");
  check("Concrete Cage Trap: 19 of Regina Jones's Watson gigs and Kab 107 done",
    kab && kab.count === 19 && kab.any.length >= 19 && /Regina Jones's Watson gigs/.test(kab.label || "") && has("sts_wat_kab_01", "done", "sts_wat_kab_107"), Q.sts_wat_kab_01);
  const orphan = await page.eval(`Object.entries(QUESTS).flatMap(([k, q]) => (q.pre || []).filter(g => !g.count && g.kind === "started")
    .flatMap(g => g.any.filter(j => !QUESTS[j]).map(j => k + " -> " + j)))`);
  check("every 'started' gate names a job the page knows (else it would fall back to the default gate)", !orphan.length, orphan.slice(0, 20));
  const wr = cnt("watson_reward"), br = cnt("westbrook_reward");
  check("Regina's reward gig: all her counted Watson gigs", wr && wr.count === wr.any.length && wr.count >= 20, wr);
  check("a count never asks for more jobs than it counts (Westbrook)", br && br.count <= br.any.length, br);

  // --- part 2: made-up saves ---
  const PL = ["q000", "q001", "q003", "q004", "q005", "q101", "q103", "q105", "q110", "q112", "q301", "q302"];
  const plFacts = Object.fromEntries([...new Set([...Q.sts_ep1_03.facts, ...Q.sts_ep1_06.facts])].map(f => [f, 1]));
  const run = (finished, facts, manual = {}) => page.eval(`(() => {
    S.save = {name: "test", ts: 1, playthroughID: "t", finished: ${JSON.stringify(finished)}, active: [], tracked: "", pl: true, level: 50, attrs: {},
              inv: ${facts ? `{ids: {}, facts: ${JSON.stringify(facts)}}` : `{ids: {}}`}};
    S.prog.manual = ${JSON.stringify(manual)};
    const F = finishedSet(), A = activeSet(), o = {};
    for(const id of ["pizdets", "kappa-x-mod2", "crimestopper", "hercules-3ax", "volkodav", "hypercritical"]){
      const w = WEAPONS.find(x => x.id === id); o[id] = weaponStatus(w, F, A).status; }
    return o; })()`);
  const noScene = Object.fromEntries(Object.entries(plFacts).filter(([f]) => f !== "q303_hands_scene_done" && f !== "q304_done"));
  let r = await run(PL, noScene);
  note("q302 done, no Pyramid scene yet: " + JSON.stringify(r));
  check("before the Pyramid scene: Volkodav's gig is open, Talent Academy's and Firestarter's gigs are not",
    r.volkodav === "available" && r.pizdets === "locked" && r["kappa-x-mod2"] === "locked" && r.crimestopper === "locked" && r["hercules-3ax"] === "locked", r);
  await page.eval(`S.filter.status = "all"; render()`);
  await page.frames(200);
  const card = await page.eval(`(() => { const c = document.querySelector('#cards .card[data-id="pizdets"]'); return c ? [...c.querySelectorAll(".reqs .note")].map(n => n.textContent.trim()).join(" | ") : null; })()`);
  note(card);
  check("Pizdets's card says the save hasn't reached the game's check yet, naming the fact", /hasn't reached the point the game checks/.test(card || "") && /q303_hands_scene_done/.test(card || ""), card);
  await page.eval(`document.querySelector('#cards .card[data-id="pizdets"]').scrollIntoView({block: "center"})`);
  await page.frames(300);
  await shot("pizdets-before-pyramid");

  r = await run(PL, { ...noScene, q303_hands_scene_done: 1 });
  check("after the Pyramid scene: Talent Academy's gig opens, Firestarter's not yet", r.pizdets === "available" && r.crimestopper === "locked", r);
  r = await run(PL, noScene, { q303: true });
  check("Get It Together ticked past the save by hand: the save's facts no longer hold it back", r.pizdets === "available", r);
  r = await run([...PL, "q303", "q304"], plFacts);
  check("Firestarter done: Heaviest of Hearts's and Roads to Redemption's gigs open", r.crimestopper === "available" && r["hercules-3ax"] === "available", r);

  // Concrete Cage Trap: Regina's tally
  const watson = kab.any.filter(j => j !== "sts_wat_kab_01" && j !== "sts_wat_kab_107");
  const base = ["q000", "q001", "q003", "q004", "q005", "sts_wat_kab_107"];
  r = await run([...base, ...watson.slice(0, 17)], null);     // 18 counted, Kab 107 included
  check("18 of Regina's gigs: Concrete Cage Trap stays locked", r.hypercritical === "locked", r);
  const kabNote = await page.eval(`(() => { render(); const c = document.querySelector('#cards .card[data-id="hypercritical"]'); return c ? [...c.querySelectorAll(".reqs .note")].map(n => n.textContent.trim()).join(" | ") : null; })()`);
  note(kabNote);
  check("its card counts them: after 19 of Regina Jones's Watson gigs (18 done)", /after 19 of Regina Jones's Watson gigs \(18 done\)/.test(kabNote || ""), kabNote);
  r = await run([...base, ...watson.slice(0, 18)], null);
  check("19 of them: Concrete Cage Trap opens", r.hypercritical === "available", r);
  await page.eval(`S.save = null; S.prog.manual = {}; render()`);

  // --- part 3: every local save: a finished job's facts are set in it ---
  if (!fs.existsSync(SAVES_DIR)) { note("no saves on this machine: real-save part skipped"); return; }
  const quick = new Set(JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../../../data/gamefiles/quest_graph.json"), "utf8")).quick_start_done || []);
  const all = await page.eval(`Object.fromEntries(Object.entries(QUESTS).filter(([k, q]) => q.facts && q.facts.length).map(([k, q]) => [k, q.facts]))`);
  const names = [...new Set(Object.values(all).flat())];
  const dirs = fs.readdirSync(SAVES_DIR).map(d => path.join(SAVES_DIR, d)).filter(d => fs.existsSync(path.join(d, "sav.dat")) && fs.existsSync(path.join(d, "metadata.9.json")));
  let saves = 0, jobs = 0; const bad = {}; const t0 = Date.now();
  for (const d of dirs) {
    let fin, facts;
    try {
      fin = String(JSON.parse(fs.readFileSync(path.join(d, "metadata.9.json"), "utf8")).Data.metadata.finishedQuests || "").split(/\s+/).filter(Boolean);
      facts = factsOf(path.join(d, "sav.dat"), names);
    } catch { continue; }
    saves++;
    const F = new Set(await page.eval(`${JSON.stringify(fin)}.map(keyOf)`));
    if ([...F].every(j => quick.has(j))) continue;               // a quick-start save: its jobs were never played
    for (const k of F) {
      if (!all[k] || quick.has(k)) continue;
      jobs++;
      for (const f of all[k]) if (!(facts[f] > 0)) bad[`${k}: ${f}`] = (bad[`${k}: ${f}`] || 0) + 1;
    }
  }
  note(`${saves} saves, ${jobs} finished jobs with facts, read in ${Date.now() - t0} ms`);
  check(`every finished job's facts are set in its save (${saves} saves)`, !Object.keys(bad).length, JSON.stringify(bad).slice(0, 600));
}
