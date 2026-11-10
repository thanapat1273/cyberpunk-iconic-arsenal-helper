// The map popup says what the weapon does (its iconic effect), not only where it is.
// Uses Satori, which has the longest effect text, so the popup is at its tallest.
export const meta = { title: "Popup shows the iconic effect (desktop)", viewport: { width: 1440, height: 900, dpr: 1 } };

export async function quirkFlow({ page, shot, check, note, state }, name) {
  await page.goto();
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type(name);
  await page.frames(300);
  await page.clickInCard(name);
  await page.frames(900);
  const s = await state("after show on map");
  const q = await page.eval(`(() => {
    const w = WEAPONS.find(x => x.name === ${JSON.stringify(name)}), el = document.querySelector("#mapPop .quirk");
    const pop = document.querySelector("#mapPop"), r = pop.getBoundingClientRect(), v = document.querySelector("#mapView").getBoundingClientRect();
    return {effect: w.effect, type: w.type, text: el ? el.textContent : null, label: el ? el.querySelector("span").textContent : null,
      popupInsideMap: r.top >= v.top - 1 && r.bottom <= v.bottom + 1 && r.left >= v.left - 1 && r.right <= v.right + 1,
      popupBeside: r.left >= v.right - 1 && r.top >= v.top - 1 && r.bottom <= v.bottom + 1,
      popupScrolls: pop.scrollHeight > pop.clientHeight + 1};
  })()`);
  note(`label "${q.label}", effect "${q.effect}"`);
  check(`${name} is selected with its popup open`, s.selName === name && s.popupName === name, s.selName);
  check("popup has an Iconic effect block", !!q.text);
  check("block shows the weapon's effect text in full", q.text && q.text.includes(q.effect));
  check("block label names the weapon type", q.label === `Iconic effect · ${q.type}`, q.label);
  check("details sit beside the map or inside it, never past its edges", q.popupBeside || q.popupInsideMap, {beside: q.popupBeside, inside: q.popupInsideMap});
  check("selected pin is in view and not under the popup", s.selectedPinInView && !s.selectedPinCoveredByPopup);
  note(q.popupScrolls ? "popup content scrolls inside the popup" : "popup content fits without scrolling");
  await shot("popup-with-iconic-effect");
  return s;
}

export default async function (h) {
  await quirkFlow(h, "Satori");
  // Weapons with no single map spot are listed under the map; their rows show the effect too.
  const off = await h.page.eval(`document.querySelectorAll("#offmap .row .quirk").length`);
  const rows = await h.page.eval(`document.querySelectorAll("#offmap .row").length`);
  h.check("every off-map row shows its effect", rows > 0 && off === rows, `${off}/${rows}`);
  await h.page.eval(`document.querySelector("#offmap").scrollIntoView({block: "start"})`);
  await h.shot("off-map-list-with-effects");
}
