// A card's Where section and the map popup show the wiki's in-game map screenshot for the weapon.
export const meta = { title: "Wiki map shot on card and popup", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  const name = "Yinglong";
  await page.goto();
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type(name);
  await page.frames(300);
  const card = await page.eval(`(() => {
    const c = [...document.querySelectorAll("#cards .card")].find(c => c.querySelector("h3").textContent.trim() === ${JSON.stringify(name)});
    const f = c && c.querySelector(".wshot"), img = f && f.querySelector("img");
    if (f) f.scrollIntoView({block: "center"});
    return {has: !!f, loaded: !!(img && img.complete && img.naturalWidth > 0), w: img ? img.naturalWidth : 0, caption: f ? f.querySelector("figcaption").textContent : ""};
  })()`);
  note(JSON.stringify(card));
  check("card has the in-game map shot", card.has);
  check("shot image decodes", card.loaded, card.w);
  check("caption credits the wiki", /Fextralife/.test(card.caption), card.caption);
  await shot("card-with-map-shot");
  await page.clickInCard(name);
  await page.frames(900);
  const s = await state("after show on map");
  const pop = await page.eval(`!!document.querySelector("#mapPop .wshot img")`);
  check("popup shows the shot too", pop);
  check(`${name} selected`, s.selName === name, s.selName);
  // game data: Denzel Cryer (Character.ma_hey_spr_11_outpost_miniboss, drops the Yinglong spec) spawns at -2056.1, -1325.4
  const d = await page.eval(`(() => { const l = WEAPONS.find(w => w.name === ${JSON.stringify(name)}).loc; return Math.round(Math.hypot(l.x + 2056.1, l.y + 1325.4)); })()`);
  check("pin is on the boss's game-data spawn point (within 30 m)", d <= 30, d + " m");
  const ph = await page.eval(`Math.round(document.querySelector("#mapPop .wshot img").getBoundingClientRect().height)`);
  check("popup shot is full size, not squeezed", ph >= 120, ph);
  await shot("popup-with-map-shot");
  await page.click("#mapPop .wshot img");
  const lb = await page.eval(`(() => { const l = document.querySelector("#lightbox"); return {open: !l.hidden, w: Math.round(l.querySelector("img").getBoundingClientRect().width)}; })()`);
  check("clicking the shot opens it large", lb.open && lb.w >= 600, lb);
  await shot("shot-enlarged");
  await page.key("Escape");
  check("Escape closes the large view", await page.eval(`document.querySelector("#lightbox").hidden`));
}
