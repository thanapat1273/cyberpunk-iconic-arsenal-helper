// s19: pins go where the game's own map shows the activity (data/gamefiles/poi_pins.json, the game's map markers), and the
// weapon's own spot becomes the gold ◆. Raiju, Agaou and Sparky come from Increased Criminal Activities (the three
// skulls): the game shows each one's entrance marker until you go in, so the pin is the entrance and the loot is the ◆.
import fs from "node:fs";
import path from "node:path";
export const meta = { title: "S19: pins on the game's own map markers (Increased Criminal Activity entrances), weapon spot as ◆", viewport: { width: 1440, height: 900, dpr: 1 } };

const POI = JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../../../data/gamefiles/poi_pins.json"), "utf8")).markers;
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

export default async function ({ page, shot, check, note }) {
  await page.goto();
  const W = await page.eval(`WEAPONS.map(w => ({id: w.id, name: w.name, loc: w.loc && {x: w.loc.x, y: w.loc.y, start: w.loc.start || null, drop: w.loc.drop || null}}))`);
  const by = Object.fromEntries(W.map(w => [w.id, w]));
  const marker = id => POI.find(m => m.id === id);

  // the three Increased Criminal Activity weapons
  for (const [wid, act, near] of [["raiju", "we_ep1_01", "Kress Street"], ["agaou", "we_ep1_05", "Luxor High Wellness Spa"], ["sparky", "we_ep1_17", "Terra Cognita"]]) {
    const w = by[wid], entry = marker(act + "_entry_mappin"), loot = marker(act);
    const ok = w.loc && w.loc.start && w.loc.start.marker && dist(w.loc, entry) < 5 && w.loc.drop && dist(w.loc.drop, loot) < 40;
    check(`${w.name}: pinned on its Increased Criminal Activity's entrance marker, the loot as ◆`, !!ok,
      { pinToEntry: Math.round(dist(w.loc, entry)), dropToLoot: w.loc.drop && Math.round(dist(w.loc.drop, loot)), label: w.loc.start && w.loc.start.label });
    check(`${w.name}: the marker is named by its activity and the game's fast travel point`, w.loc.start && w.loc.start.label.startsWith("Increased Criminal Activity:") && w.loc.start.label.includes(near), w.loc.start && w.loc.start.label);
  }
  check("Raiju's entrance marker is the one by Kress Street, 200 m+ from the loot room", dist(by.raiju.loc, by.raiju.loc.drop) > 200, Math.round(dist(by.raiju.loc, by.raiju.loc.drop)));

  // every marker pin is a marker the game shows by default; no pin sits on a loot marker the game shows only from inside
  const onMarker = W.filter(w => w.loc && w.loc.start && w.loc.start.marker);
  const bad = onMarker.filter(w => !POI.some(m => m.default && m.x != null && dist(w.loc, m) < 1)).map(w => w.id);
  note(`${onMarker.length} weapons pinned on a game map marker: ${onMarker.map(w => w.id).join(", ")}`);
  check("every map-marker pin is one of the game's default markers", onMarker.length >= 10 && !bad.length, bad);
  const hidden = POI.filter(m => !m.default && m.x != null);
  const onHidden = W.filter(w => w.loc && w.loc.x != null && hidden.some(m => dist(w.loc, m) < 5)).map(w => w.id);
  check("no weapon is pinned on a marker the game only shows while you're inside", !onHidden.length, onHidden);

  // the map: Raiju's details say what the pin is, and the ◆ shows
  await page.eval(`showOnMap("raiju")`);
  await page.frames(900);
  const pop = await page.eval(`(() => { const p = document.querySelector("#mapPop"); return {text: p.textContent.replace(/\\s+/g, " "), drop: !!document.querySelector("#pins .pin.drop"), sel: !!document.querySelector("#pins .pin.sel")}; })()`);
  note(pop.text.slice(0, 600));
  check("map details: 'Map marker: Increased Criminal Activity: Barghest (near Kress Street)'", /Map marker: Increased Criminal Activity: Barghest \(near Kress Street\)/.test(pop.text), pop.text.slice(0, 300));
  check("map details: the pin is the game's own map marker, the gold ◆ is where you get it",
    /Pin: the game's own map marker for this Increased Criminal Activity; the gold ◆ is where you get it/.test(pop.text) && /◆ Where you get it: Gated cache/.test(pop.text), pop.text.slice(0, 400));
  check("the gold ◆ is drawn next to the selected pin", pop.drop && pop.sel, pop);
  await shot("raiju-marker");

  // the card says the same
  await page.eval(`setView("cards"); S.filter.status = "all"; render(); document.querySelector('#cards .card[data-id="raiju"]').scrollIntoView({block: "center"})`);
  await page.frames(300);
  const card = await page.eval(`document.querySelector('#cards .card[data-id="raiju"] .kv').textContent.replace(/\\s+/g, " ")`);
  check("Raiju's card: map marker line and the ◆ spot", /Map marker: Increased Criminal Activity: Barghest/.test(card) && /◆ Where you get it/.test(card), card.slice(0, 300));
}
