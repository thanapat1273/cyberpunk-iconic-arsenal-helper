// s4: a weapon whose pin now comes from the game files sits on its own spot, and a pair that the game puts on one
// spot still fans out. Crimestopper used to share Heavy Hearts' entrance point with three others; the game files put
// it in its own suitcase (LootTables.sts_ep1_06_gun_loot_table). Volkodav and Rosco share their gig's map marker, and
// both are picked up in the old NCPD station (one gold ◆).
export const meta = { title: "S4: Crimestopper on its own suitcase; Volkodav + Rosco fan", viewport: { width: 1280, height: 800, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type("Crimestopper");
  await page.frames(400);
  await page.clickInCard("Crimestopper");
  await page.frames(1000);
  let s = await state("crimestopper");
  const src = await page.eval(`(() => { const e = document.querySelector("#mapPop .src"); return e ? e.textContent.trim() : null; })()`);
  const loc = await page.eval(`(() => { const e = document.querySelector("#mapPop .locline"); return e ? e.textContent.trim() : null; })()`);
  note("popup source line: " + src);
  await shot("crimestopper-own-spot");
  check("Crimestopper selected", s.selName === "Crimestopper", s.selName);
  check("no fan: it no longer shares a point", s.fanPins === 0 && s.popupChips.length === 0, JSON.stringify(s.popupChips));
  check("popup says the pin is from the game files", /game files/i.test(src || ""), src);
  check("popup breadcrumb contains Dogtown", (loc || "").includes("Dogtown"), loc);
  check("selected pin in view and not under popup", s.selectedPinInView && !s.selectedPinCoveredByPopup);

  await page.click("#viewRow .chip", "Cards");
  await page.click("#search");
  await page.eval(`document.querySelector("#search").value = ""`);
  await page.type("Volkodav");
  await page.frames(400);
  await page.clickInCard("Volkodav");
  await page.frames(1000);
  s = await state("volkodav");
  note("popup note: " + s.popupNote);
  await shot("volkodav-rosco-fan");
  check("Volkodav selected", s.selName === "Volkodav", s.selName);
  check("fan of 2 (Volkodav + Rosco)", s.fanPins === 2, s.fanPins);
  // since 2026-11-12 both sit on their gig's map marker (Waiting for Dodger) and share the ◆ in the old NCPD station
  check("note says Rosco is from the same gig and picked up in the same spot", /Rosco comes from the same quest, and you get both in the same spot/.test(s.popupNote || ""), s.popupNote);
  check("selected pin in view and not under popup", s.selectedPinInView && !s.selectedPinCoveredByPopup);
}
