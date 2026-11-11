// s15: when weapons unlock follows the game's quest scripts. Ticking jobs in the Journal opens the next ones step by
// step (and unticking closes them again); every job a real save has finished must be open given the rest of that save.
import fs from "node:fs";
import path from "node:path";
import { SAVES_DIR } from "../driver.mjs";
export const meta = { title: "S15: unlocks follow the game's quest scripts (Journal ticks, real saves)", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note }) {
  await page.goto();
  await page.eval(`document.querySelector("#customOn").click()`);
  await page.frames(200);
  const st = ids => page.eval(`(() => { const F = finishedSet(), A = activeSet(), o = {};
    for(const id of ${JSON.stringify(ids)}) o[id] = weaponStatus(WEAPONS.find(w => w.id === id), F, A).status; return o; })()`);
  const tick = async (keys, on = true) => {
    for (const k of keys) await page.eval(`(() => { const b = document.querySelector("#q_${k}"); if(b.checked !== ${on}) b.click(); })()`);
    await page.frames(150);
  };
  const expect = async (label, want) => {
    const got = await st(Object.keys(want));
    const bad = Object.entries(want).filter(([id, s]) => got[id] !== s);
    check(label, !bad.length, bad.length ? bad.map(([id, s]) => `${id}: ${got[id]} (want ${s})`).join(", ") : Object.entries(got).map(([k, v]) => k + " " + v).join(", "));
  };

  await expect("nothing ticked: story weapons locked", { chaos: "locked", buzzsaw: "locked", kongou: "locked", "plan-b": "locked" });
  await tick(["q000"]);
  await expect("lifepath done: Watson NCPD jobs and Wilson's gun open, The Pickup not yet", { buzzsaw: "available", "dying-night": "available", chaos: "locked" });
  await tick(["q001"]);
  await expect("prologue done: Watson opens (The Pickup, NCPD jobs, Wilson's gun)", { chaos: "available", buzzsaw: "available", "dying-night": "available", sihil: "available", kongou: "locked" });
  await tick(["q003", "q004"]);
  await expect("The Pickup and The Information done: The Heist opens", { kongou: "available", satori: "available", "plan-b": "locked", skippy: "locked" });
  await tick(["q005"]);
  await expect("The Heist done: Act 2 and the open world open", { "plan-b": "available", skippy: "available", seraph: "locked", lizzie: "locked", hawk: "locked" });
  await tick(["heywood_reward"]);
  await expect("Padre's reward gig done: Seraph", { seraph: "available" });
  await tick(["q101"]);
  await expect("Playing for Time done: the three Act 2 lines open", { lizzie: "available", "jinchu-maru": "available", "widow-maker": "available", hawk: "locked" });
  await tick(["q105"]);
  await expect("Evelyn's line done: Transmission opens, Phantom Liberty not yet", { "butcher-s-cleaver": "available", hawk: "locked" });
  await tick(["q110"]);
  await expect("Transmission done: Phantom Liberty and Dogtown open", { hawk: "available", sparky: "available" });
  await tick(["q110"], false);
  await expect("unticking Transmission closes Dogtown again", { hawk: "locked" });
  await tick(["q110"]);

  // the notes under each requirement
  await page.eval(`S.filter.status = "all"; render()`);
  await page.frames(200);
  const notes = await page.eval(`(() => { const o = {};
    for(const id of ["buzzsaw", "plan-b", "skippy", "pride"]){ const c = document.querySelector('#cards .card[data-id="' + id + '"]');
      o[id] = c ? [...c.querySelectorAll(".reqs .note")].map(n => n.textContent.trim()).join(" | ") : null; } return o; })()`);
  note(JSON.stringify(notes));
  check("NCPD job note names the area", /NCPD Scanner job in Northside, Watson/.test(notes.buzzsaw || ""), notes.buzzsaw);
  check("world loot note says where to go", /No job of its own: .*go to Badlands/.test(notes["plan-b"] || ""), notes["plan-b"]);
  check("a side job gated by the game files has no best-guess note", !/best guess/.test(notes.skippy || ""), notes.skippy);
  check("ending note says it comes after the point of no return", /point of no return/.test(notes.pride || ""), notes.pride);
  await page.eval(`document.querySelector('#cards .card[data-id="buzzsaw"]').scrollIntoView({block: "center"})`);
  await page.frames(300);
  await shot("card-notes");

  // real saves: every finished job must be open given the rest of that save (only the finished job codes are read)
  const lists = fs.readdirSync(SAVES_DIR).map(d => path.join(SAVES_DIR, d, "metadata.9.json")).filter(f => fs.existsSync(f))
    .map(f => { try { return String(JSON.parse(fs.readFileSync(f, "utf8")).Data.metadata.finishedQuests || "").split(/\s+/).filter(Boolean); } catch { return null; } })
    .filter(Boolean);
  if (!lists.length) { note("no saves on this machine: save check skipped"); return; }
  // jobs Phantom Liberty's quick start marks done for its premade V (mq024 without Regina's Watson gigs): not held to their gates
  const quick = JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../../../data/gamefiles/quest_graph.json"), "utf8")).quick_start_done || [];
  note("quick start marks done: " + quick.join(", "));
  const res = await page.eval(`(() => { const lists = ${JSON.stringify(lists)}, A = new Set(), quick = new Set(${JSON.stringify(quick)}); let jobs = 0; const bad = {};
    for(const L of lists){
      const F = new Set(L.map(keyOf));
      Object.entries(QUESTS).forEach(([k, q]) => { if(q.doneIf && q.doneIf.some(j => F.has(j))) F.add(k); });
      for(const k of F){ if(!QUESTS[k] || quick.has(k)) continue; jobs++;
        const G = new Set(F); G.delete(k);
        if(!unlocked(k, G, A)) bad[k] = (bad[k] || 0) + 1; }
    }
    return {saves: lists.length, jobs, bad}; })()`);
  note(JSON.stringify(res));
  check(`every finished job in ${res.saves} saves is open given the rest of its save`, !Object.keys(res.bad).length, JSON.stringify(res.bad));
}
