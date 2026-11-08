// s5: load newest save, then Show on map for the first "Available now" card that has a map button.
import { newestSaves } from "../driver.mjs";
export const meta = { title: "S5: load newest save, Show on map for an available weapon", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  await page.setFiles("#fileInput", newestSaves(1));
  let loaded = true;
  try {
    await page.waitFor(`document.querySelector("#saveChip").textContent.trim().length > 0 && /^\\d+$/.test(document.querySelector("#nAvail").textContent.trim())`, 15000);
  } catch { loaded = false; }
  await page.frames(500);
  await shot("save-loaded");
  const chip = await page.eval(`document.querySelector("#saveChip").textContent.trim()`);
  const nAvail = await page.eval(`document.querySelector("#nAvail").textContent.trim()`);
  note("saveChip: " + chip + " | available: " + nAvail);
  check("save loaded (chip has text)", loaded && chip.length > 0, chip);
  check("at least one weapon Available now", /^\d+$/.test(nAvail) && +nAvail > 0, nAvail);

  const info = await page.eval(`(() => {
    const cards = [...document.querySelectorAll("#cards .card")];
    const c = cards.find(c => c.querySelector("[data-map]"));
    if (!c) return {total: cards.length};
    const p = c.querySelector(".pill");
    const dd = c.querySelector("dt") ? [...c.querySelectorAll("dt")].find(d => d.textContent.trim() === "Where") : null;
    return {total: cards.length, name: c.querySelector("h3").textContent.trim(), pill: p ? p.textContent.trim() : null,
      where: dd && dd.nextElementSibling ? dd.nextElementSibling.textContent.trim().replace(/\\s+/g, " ") : null};
  })()`);
  note("card info: " + JSON.stringify(info));
  check("found a card with Show on map", !!info.name, JSON.stringify(info));
  if (!info.name) return;
  await page.eval(`[...document.querySelectorAll("#cards .card")].find(c => c.querySelector("h3").textContent.trim() === ${JSON.stringify(info.name)}).scrollIntoView({block: "center"})`);
  await page.frames(300);
  await shot("card-before-click");
  await page.clickInCard(info.name);
  await page.frames(1000);
  const s = await state("after show on map");
  note(JSON.stringify(s));
  const popPill = await page.eval(`(() => { const p = document.querySelector("#mapPop .pill"); return p ? p.textContent.trim() : null; })()`);
  check("view is map", s.view === "map", s.view);
  check("selName equals clicked card", s.selName === info.name, s.selName + " vs " + info.name);
  check("exactly 1 selected pin", s.selectedPins === 1, s.selectedPins);
  check("popupName equals card", s.popupName === info.name, s.popupName);
  check("popup status pill equals card status", !!popPill && popPill === info.pill, popPill + " vs " + info.pill);
  check("selected pin in view and not under popup", s.selectedPinInView && !s.selectedPinCoveredByPopup);
  await shot("show-on-map-result");
}
