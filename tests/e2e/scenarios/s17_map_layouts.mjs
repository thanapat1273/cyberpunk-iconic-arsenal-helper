// s17: where a weapon's details go, and that the map keeps the whole pin group in view. Wide (map area 900 px or more):
// the details sit beside the map, which narrows while they're open. Medium (720 to 900 px): a panel docked to the
// map's left edge that folds to a strip. Uses Wild Dog: three weapons on one point (a fan) plus a gold ◆ drop pin.
export const meta = { title: "S17: map details beside the map (wide) or docked in it (medium); pin group stays clear", viewport: { width: 1440, height: 900, dpr: 1 } };

const groupState = page => page.eval(`(() => {
  const v = document.querySelector("#mapView").getBoundingClientRect(), p = document.querySelector("#mapPop"), pr = p.hidden ? null : p.getBoundingClientRect();
  const box = el => [el, ...el.querySelectorAll("*")].map(e => e.getBoundingClientRect()).filter(r => r.width && r.height)
    .reduce((a, r) => ({l: Math.min(a.l, r.left), t: Math.min(a.t, r.top), r: Math.max(a.r, r.right), b: Math.max(a.b, r.bottom)}), {l: 1e9, t: 1e9, r: -1e9, b: -1e9});
  const pins = [...document.querySelectorAll("#pins .pin.fan, #pins .pin.sel, #pins .pin.drop")].map(box);
  const inView = pins.every(b => b.l >= v.left - 1 && b.r <= v.right + 1 && b.t >= v.top - 1 && b.b <= v.bottom + 1);
  const clearOfPanel = !pr || pins.every(b => b.r <= pr.left + 1 || b.l >= pr.right - 1 || b.b <= pr.top + 1 || b.t >= pr.bottom - 1);
  return {mode: popLayout(), stage: document.querySelector("#mapStage").clientWidth, mapW: Math.round(v.width), pins: pins.length, inView, clearOfPanel,
    panel: pr ? {l: Math.round(pr.left), r: Math.round(pr.right), w: Math.round(pr.width)} : null, mapL: Math.round(v.left), mapR: Math.round(v.right)};
})()`);

export default async function ({ page, shot, check, note }) {
  await page.goto();
  const id = await page.eval(`WEAPONS.find(w => w.name === "Wild Dog").id`);
  await page.eval(`showOnMap(${JSON.stringify(id)})`);
  await page.frames(900);
  let s = await groupState(page);
  note("wide: " + JSON.stringify(s));
  check("wide page: the details sit beside the map", s.mode === "beside" && s.panel && s.panel.l >= s.mapR, s);
  check("wide page: the fan, the selected pin and the gold ◆ (with labels) are all in view and clear of the details", s.pins >= 4 && s.inView && s.clearOfPanel, s);
  await shot("wide-beside");
  const openW = s.mapW;
  await page.eval(`document.querySelector("#mapPop [data-close]").click()`);
  await page.frames(500);
  s = await groupState(page);
  check("closing the details gives the map its full width back", s.mapW > openW + 300 && !s.panel, {open: openW, closed: s.mapW});

  // medium: narrow the window until the map area is 720 to 900 px wide
  let w = 0;
  for (const width of [1240, 1200, 1160, 1120, 1080, 980, 900, 860, 820]) {
    await page.send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
    await page.frames(300);
    const st = await page.eval(`document.querySelector("#mapStage").clientWidth`);
    if (st >= 720 && st < 900) { w = width; break; }
  }
  note("medium window width: " + w);
  check("found a window width with a 720-900 px map area", w > 0, w);
  if (!w) return;
  await page.eval(`showOnMap(${JSON.stringify(id)})`);
  await page.frames(900);
  s = await groupState(page);
  note("medium: " + JSON.stringify(s));
  check("medium page: the details dock on the map's left edge", s.mode === "side" && s.panel && Math.abs(s.panel.l - s.mapL) <= 2, s);
  check("medium page: the whole pin group is in view and clear of the panel", s.pins >= 4 && s.inView && s.clearOfPanel, s);
  await shot("medium-docked");
  await page.eval(`document.querySelector("#mapPop [data-fold]").click()`);
  await page.frames(700);
  s = await groupState(page);
  check("folding shrinks the panel to a strip, and the group stays clear", s.panel && s.panel.w < 60 && s.inView && s.clearOfPanel, s);
  await shot("medium-folded");
}
