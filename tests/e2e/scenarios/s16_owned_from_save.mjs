// s16: Owned from the save's inventory (sav.dat). Loads the newest save's metadata.9.json + sav.dat, compares the
// page's result with a separate reader written here, and checks "Missed", the card line, carried-over ticks and reload.
import fs from "node:fs";
import path from "node:path";
import { newestSaves } from "../driver.mjs";
export const meta = { title: "S16: Owned read from the save's inventory, Job done becomes Missed", viewport: { width: 1440, height: 900, dpr: 1 } };

// --- a second, independent sav.dat reader (Node), to check the page against ---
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
function inventoryOf(file, itemToWeapon) {
  const b = fs.readFileSync(file);
  const fz = b.indexOf("FZLC");
  const n = b.readUInt32LE(fz + 4);
  const blocks = [...Array(n)].map((_, k) => [b.readUInt32LE(fz + 8 + 12 * k), b.readUInt32LE(fz + 12 + 12 * k), b.readUInt32LE(fz + 16 + 12 * k)]);
  const data = Buffer.alloc(blocks.reduce((a, x) => a + x[2], 0));
  let at = 0;
  for (const [o, c] of blocks) at = unlz4(b.subarray(o + 8, o + c), data, at);
  let i = b.readUInt32LE(b.length - 8) + 4;
  const v = () => { let x = b[i++], r = x & 63, s = 6; const neg = x & 128; let more = x & 64;
    while (more) { x = b[i++]; r += (x & 127) * 2 ** s; s += 7; more = x & 128; } return neg ? -r : r; };
  const nodes = [];
  for (let k = v(); k > 0; k--) { const l = Math.abs(v()); const name = b.toString("latin1", i, i + l); i += l;
    nodes.push({ name, off: b.readUInt32LE(i + 8) - blocks[0][0], size: b.readUInt32LE(i + 12) }); i += 16; }
  const inv = nodes.find(x => x.name === "inventory");
  const items = nodes.filter(x => x.name === "itemData" && x.off >= inv.off && x.off < inv.off + inv.size).sort((a, c) => a.off - c.off);
  const out = {}; let p = inv.off + 8, k = 0;
  for (let s = data.readUInt32LE(inv.off + 4); s > 0; s--) {
    const id = Number(data.readBigUInt64LE(p)), cnt = data.readUInt32LE(p + 8); p += 12;
    const place = id === 1 ? "backpack" : id === 1000000 ? "stash" : "other";
    for (let j = 0; j < cnt; j++) { const it = items[k++]; const w = itemToWeapon.get(data.toString("hex", it.off + 4, it.off + 9));
      if (w && (!out[w] || out[w] === "other")) out[w] = place; p = it.off + it.size; }
  }
  return out;
}

export default async function ({ page, shot, check, note }) {
  const meta9 = newestSaves(1)[0];
  if (!meta9) { note("no saves on this machine: skipped"); return; }
  const sav = path.join(path.dirname(meta9), "sav.dat");
  const W = JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../../../weapons.json"), "utf8"));
  const map = new Map(); W.forEach(w => (w.items || []).forEach(k => map.set(k, w.id)));
  // modded fork: the page reads every weapon it knows from the save, modded ones too (expectedAll), but with the Modded
  // filter off (the default) it shows and counts only the game's own (expected)
  const t0 = Date.now(); const expectedAll = inventoryOf(sav, map);
  const moddedIds = new Set(W.filter(w => w.modded).map(w => w.id));
  const expected = Object.fromEntries(Object.entries(expectedAll).filter(([id]) => !moddedIds.has(id)));
  note(`Node reader: ${Object.keys(expected).length} iconics (+${Object.keys(expectedAll).length - Object.keys(expected).length} modded: ${Object.keys(expectedAll).filter(id => moddedIds.has(id)).join(", ") || "none"}) in ${Date.now() - t0} ms`);

  await page.goto();
  // a tick made before any save is loaded should carry into the playthrough; pick one the save doesn't hold
  const tickId = W.find(w => !expectedAll[w.id] && !w.modded).id;
  await page.eval(`document.querySelector('[data-own="${tickId}"]').click()`);
  await page.setFiles("#fileInput", [meta9, sav]);
  await page.waitFor(`S.save && S.save.inv && (S.save.inv.ids || S.save.inv.error || S.save.inv.missing)`, 30000);
  await page.frames(300);
  const got = await page.eval(`({ids: S.save.inv.ids || null, err: S.save.inv.error || null, owned: S.prog.owned, chip: document.querySelector("#saveChip").textContent,
    tile: document.querySelector(".tile.passed .l").textContent, nOwned: +document.querySelector("#nOwned").textContent})`);
  note(got.chip.replace(/\s+/g, " ").slice(-90));
  check("page read the inventory", !!got.ids, got.err);
  const same = got.ids && JSON.stringify(Object.entries(got.ids).sort()) === JSON.stringify(Object.entries(expectedAll).sort());
  check("page and the separate reader agree on every iconic and where it is", same, { page: got.ids && Object.keys(got.ids).length, node: Object.keys(expectedAll).length });
  check("save chip says how many iconics the inventory holds", new RegExp(`Inventory: ${Object.keys(expected).length} iconics`).test(got.chip), got.chip.slice(-120));
  check("a tick made before loading the save carries over", got.owned[tickId] === true, Object.keys(got.owned));
  check("Owned = found in the save + ticks", got.nOwned === Object.keys(expected).length + 1, got.nOwned);
  check("'Job done' reads 'Missed' once the inventory is known", got.tile === "Missed", got.tile);

  const statuses = await page.eval(`(() => { const F = finishedSet(), A = activeSet(); const o = {}; WEAPONS.forEach(w => o[w.id] = weaponStatus(w, F, A)); return o; })()`);
  const missedHeld = Object.entries(statuses).filter(([id, s]) => s.status === "passed" && expected[id]);
  check("no weapon in the inventory is listed as Missed", !missedHeld.length, missedHeld.map(x => x[0]));
  const ownedNotHeld = Object.entries(statuses).filter(([id, s]) => s.status === "owned" && !expected[id] && id !== tickId);
  check("nothing else counts as Owned", !ownedNotHeld.length, ownedNotHeld.map(x => x[0]));

  // the card says where it is, with a locked tick
  const id = Object.keys(expected)[0];
  await page.eval(`S.filter.status = "owned"; render(); document.querySelector('#cards .card[data-id="${id}"]').scrollIntoView({block: "center"})`);
  await page.frames(300);
  const foot = await page.eval(`(() => { const c = document.querySelector('#cards .card[data-id="${id}"]'); const box = c.querySelector(".foot input");
    return {text: c.querySelector(".foot .own").textContent.replace(/\\s+/g, " ").trim(), disabled: box.disabled, checked: box.checked}; })()`);
  check("owned card says where it is, tick locked", /^In (V's backpack|the stash|V's other storage) save$/.test(foot.text) && foot.disabled && foot.checked, foot);
  await shot("owned-from-save");

  // reload: the inventory result is remembered with the save, no files needed
  await page.goto();
  await page.frames(300);
  const after = await page.eval(`({n: +document.querySelector("#nOwned").textContent, ids: S.save && S.save.inv && S.save.inv.ids ? Object.keys(S.save.inv.ids).length : 0})`);
  check("after a reload, Owned is still read from the remembered inventory", after.ids === Object.keys(expectedAll).length && after.n === got.nOwned, after);
  if (moddedIds.size && Object.keys(expectedAll).length > Object.keys(expected).length) {
    await page.click("#modChip");
    const on = await page.eval(`({n: +document.querySelector("#nOwned").textContent, chip: document.querySelector("#saveChip").textContent})`);
    check("Modded on: the modded weapons the save holds count as Owned too", on.n === Object.keys(expectedAll).length + 1 && new RegExp(`Inventory: ${Object.keys(expectedAll).length} iconics`).test(on.chip), on.n);
    await page.click("#modChip");
  }
}
