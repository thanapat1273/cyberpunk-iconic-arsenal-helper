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
  check("zoom k >= 3.2", s.k >= 3.2, s.k);
  await shot("map-result");
}
