// Smoke test for the driver: open the page, search a weapon, click its Show on map button.
export const meta = { title: "Smoke: search Satori, Show on map", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  await shot("page-loaded");
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type("Satori");
  await page.frames(300);
  await shot("search-satori");
  await page.clickInCard("Satori");
  await page.frames(800);
  const s = await state("after show on map");
  note(JSON.stringify(s));
  check("map view is showing", s.view === "map" && s.mapVisible);
  check("map is drawn with WebGL", s.renderer.startsWith("webgl"), s.renderer);
  check("Satori is selected", s.selName === "Satori", s.selName);
  check("one pin is highlighted", s.selectedPins === 1, s.selectedPins);
  check("popup shows Satori", s.popupName === "Satori", s.popupName);
  check("selected pin is in view and not under the popup", s.selectedPinInView && !s.selectedPinCoveredByPopup);
  await shot("show-on-map-result");
}
