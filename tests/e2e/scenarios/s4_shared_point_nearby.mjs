// s4: Show on map for a weapon that only shares the nearest known point (Crimestopper, Dogtown).
export const meta = { title: "S4: Crimestopper shares a map point (nearby fan-out)", viewport: { width: 1280, height: 800, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type("Crimestopper");
  await page.frames(400);
  await shot("card-crimestopper");
  const where = await page.eval(`(() => {
    const c = [...document.querySelectorAll("#cards .card")].find(c => c.querySelector("h3").textContent.trim() === "Crimestopper");
    return c ? c.innerText.replace(/\\s+/g, " ") : null;
  })()`);
  note("card text: " + where);
  await page.clickInCard("Crimestopper");
  await page.frames(1000);
  const s = await state("after show on map");
  note(JSON.stringify(s));
  const loc = await page.eval(`(() => { const e = document.querySelector("#mapPop .locline"); return e ? e.textContent.trim() : null; })()`);
  note("popup locline: " + loc);
  note("popup note: " + s.popupNote);
  await shot("show-on-map-result");

  check("view is map", s.view === "map", s.view);
  check("selName is Crimestopper", s.selName === "Crimestopper", s.selName);
  check("exactly 1 selected pin", s.selectedPins === 1, s.selectedPins);
  check("popup name is Crimestopper", s.popupName === "Crimestopper", s.popupName);
  check("fanPins === 4", s.fanPins === 4, s.fanPins);
  check("popup note says nearby, not in the same spot", (s.popupNote || "").includes("nearby, not in the same spot"), s.popupNote);
  check("popup has 4 chips", s.popupChips.length === 4, JSON.stringify(s.popupChips));
  check("Crimestopper chip is pressed", s.popupChips.includes("Crimestopper [pressed]"), JSON.stringify(s.popupChips));
  check("popup breadcrumb contains Dogtown", (loc || "").includes("Dogtown"), loc);
  check("selected pin in view and not under popup", s.selectedPinInView && !s.selectedPinCoveredByPopup,
    `inView=${s.selectedPinInView} covered=${s.selectedPinCoveredByPopup}`);
}
