// s3: Show on map for a weapon on a shared point (truly same spot), Wild Dog.
export const meta = { title: "S3: Wild Dog, Show on map, same-spot fan", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type("Wild Dog");
  await page.frames(400);
  await shot("search-wild-dog-card");
  await page.clickInCard("Wild Dog");
  await page.frames(1000);
  const s = await state("after show on map");
  note(JSON.stringify(s));
  await shot("show-on-map-fan");
  check("view is map", s.view === "map", s.view);
  check("selName is Wild Dog", s.selName === "Wild Dog", s.selName);
  check("exactly 1 selected pin", s.selectedPins === 1, s.selectedPins);
  check("popupName is Wild Dog", s.popupName === "Wild Dog", s.popupName);
  check("fanPins === 5", s.fanPins === 5, s.fanPins);
  const n = s.popupNote || "";
  note("popupNote: " + n);
  check("note has 'Same spot as' + Bald Eagle + Fang",
    /Same spot as/i.test(n) && n.includes("Bald Eagle") && n.includes("Fang"), n);
  check("note says Murphy's Law and Order only share the point",
    n.includes("Murphy's Law") && n.includes("Order") && /share/i.test(n), n);
  const chips = s.popupChips || [];
  note("popupChips: " + JSON.stringify(chips));
  check("popupChips has 5 entries", chips.length === 5, chips.length);
  check("chips include 'Wild Dog [pressed]'", chips.some(c => c.includes("Wild Dog [pressed]")), JSON.stringify(chips));
  check("selected pin in view and not under popup", s.selectedPinInView && !s.selectedPinCoveredByPopup);
}
