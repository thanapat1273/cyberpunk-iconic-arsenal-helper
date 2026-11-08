// S1: first map open from a card at high DPI (dpr 2): selection must survive, map must be sharp.
export const meta = { title: "S1: first map open from card, dpr 2", viewport: { width: 1440, height: 900, dpr: 2 } };

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type("Pariah");
  await page.frames(400);
  await shot("cards-pariah");
  await page.clickInCard("Pariah");
  await page.frames(1000);
  const s = await state("after show on map");
  note(JSON.stringify(s));
  check("view is map", s.view === "map" && s.mapVisible, s.view);
  check("renderer is webgl", s.renderer.startsWith("webgl"), s.renderer);
  check("selName is Pariah", s.selName === "Pariah", s.selName);
  check("exactly 1 selected pin", s.selectedPins === 1, s.selectedPins);
  check("popup open and named Pariah", s.popupOpen && s.popupName === "Pariah", s.popupName);
  check("selected pin in view", s.selectedPinInView);
  check("selected pin not covered by popup", !s.selectedPinCoveredByPopup);
  check("map scrolled into window", s.mapInWindow, "mapTop=" + s.mapTop);
  // Pariah is a missable quest weapon: the view frames its quest start and the gold drop pin (2.4 km apart)
  const fr = await page.eval(`(() => { const v = document.querySelector("#mapView").getBoundingClientRect(), d = document.querySelector("#pins .pin.drop");
    if (!d) return {drop: false}; const r = d.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    return {drop: true, inView: x >= v.left && x <= v.right && y >= v.top && y <= v.bottom}; })()`);
  check("quest start and drop pin both framed", fr.drop && fr.inView && s.selectedPinInView, fr);
  await shot("map-result");
}
