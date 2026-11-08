// S2: map already open with another pin selected, then Show on map from a card.
export const meta = { title: "S2: Show on map while map already open with another pin selected", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  // default filter "Available now" has 0 weapons with no save, so show All first or the map has no pins
  await page.click("#statusChips .chip", "All");
  await page.click("#viewRow .chip", "Map");
  await page.frames(800);
  await shot("whole-city-map");
  await state("map opened");

  // zoom in a bit
  await page.click("#zIn");
  await page.click("#zIn");
  await page.frames(500);

  // find a single-weapon pin well inside the map view and not hidden under a control
  const target = await page.eval(`(() => {
    const vr = document.querySelector("#mapView").getBoundingClientRect();
    const pins = [...document.querySelectorAll("#pins .pin")].filter(p => !p.classList.contains("cluster") && !p.classList.contains("stack"));
    const c = pins.map(p => { const r = p.getBoundingClientRect(); return {p, x: r.left + r.width / 2, y: r.top + r.height / 2}; })
      .filter(o => o.x > vr.left + 80 && o.x < vr.right - 80 && o.y > vr.top + 80 && o.y < vr.bottom - 80)
      .filter(o => { const e = document.elementFromPoint(o.x, o.y); return e && (e === o.p || o.p.contains(e)); });
    const cx = (vr.left + vr.right) / 2, cy = (vr.top + vr.bottom) / 2;
    c.sort((a, b) => Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy));
    return c[0] ? {x: c[0].x, y: c[0].y, label: c[0].p.getAttribute("aria-label")} : null;
  })()`);
  note("pin candidate: " + JSON.stringify(target));
  check("found a single-weapon pin to click", !!target);
  await page.click({ x: target.x, y: target.y });
  await page.frames(500);
  const s1 = await state("hand-selected pin");
  note("step2 selected: " + s1.selName + " (label: " + target.label + ")");
  check("step 2: a weapon got selected by hand", !!s1.selName && s1.selectedPins === 1, s1.selName);
  await shot("hand-selected-pin");
  const first = s1.selName;

  // back to cards
  await page.click("#viewRow .chip", "Cards");
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type("Skippy");
  await page.frames(300);
  await shot("cards-search-skippy");
  await page.clickInCard("Skippy");
  await page.frames(1000);
  const s = await state("after show on map");
  note(JSON.stringify(s));
  await shot("show-on-map-result");

  check("view is map", s.view === "map" && s.mapVisible, s.view);
  check("selName is Skippy", s.selName === "Skippy", s.selName);
  check("selName is not the step-2 weapon", s.selName !== first, first);
  check("exactly 1 selected pin", s.selectedPins === 1, s.selectedPins);
  check("popupName is Skippy", s.popupName === "Skippy", s.popupName);
  check("selected pin in view and not covered by popup", s.selectedPinInView && !s.selectedPinCoveredByPopup,
    `inView=${s.selectedPinInView} covered=${s.selectedPinCoveredByPopup}`);
  check("renderer is webgl", s.renderer.startsWith("webgl"), s.renderer);
  const stale = await page.eval(`(() => {
    const id = ${JSON.stringify(first)};
    const w = WEAPONS.find(w => w.name === id);
    return [...document.querySelectorAll("#pins .pin.sel")].map(p => p.getAttribute("aria-label")).filter(l => l && l.includes(id)).length
      + (MV.sel === (w && w.id) ? 1 : 0);
  })()`);
  check("previous weapon's pin no longer selected", stale === 0, stale);
}
