// Scenario s6: phone, ask the fixer, then Show on map from the reply.
export const meta = { title: "Phone: ask the fixer, then Show on map from the reply", viewport: { width: 390, height: 844, dpr: 3, mobile: true } };

export default async function ({ page, shot, check, note, state }) {
  const NAME = "Sir John Phallustiff";
  await page.goto();
  await shot("page-top");
  await page.click("#askOpen");
  await page.click("#askInput");
  await page.type("where do I get Sir John Phallustiff?");
  await page.click("#askSend");
  await page.waitFor(`document.querySelector("#msgs [data-map]")`, 15000);
  await page.frames(500);
  await shot("chat-reply");
  const id = await page.eval(`WEAPONS.find(w => w.name === ${JSON.stringify(NAME)}).id`);
  note("weapon id " + id);
  await page.click(`#msgs [data-map="${id}"]`);
  await page.frames(1000);
  const s = await state("after show on map");
  note(JSON.stringify(s));
  const chatHidden = await page.eval(`(() => { const c = document.querySelector("#chat"); return c.hidden || getComputedStyle(c).display === "none" || getComputedStyle(c).visibility === "hidden" || c.offsetParent === null && getComputedStyle(c).position !== "fixed"; })()`);
  const dock = await page.eval(`document.querySelector("#mapPop").classList.contains("dock")`);
  const hscroll = await page.eval(`({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth})`);
  note("scroll " + JSON.stringify(hscroll));
  check("#chat is hidden", chatHidden);
  check("view is map", s.view === "map", s.view);
  check("selName is " + NAME, s.selName === NAME, s.selName);
  check("exactly 1 selected pin", s.selectedPins === 1, s.selectedPins);
  check("popup name matches", s.popupName === NAME, s.popupName);
  check("popup has dock class", dock);
  check("selected pin in view", s.selectedPinInView);
  check("selected pin not covered by popup", !s.selectedPinCoveredByPopup);
  check("mapInWindow", s.mapInWindow === true, s.mapInWindow);
  check("no horizontal page scroll", hscroll.sw <= hscroll.cw, JSON.stringify(hscroll));
  await shot("show-on-map-result");
}
