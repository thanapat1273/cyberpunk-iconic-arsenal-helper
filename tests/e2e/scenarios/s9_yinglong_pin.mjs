// Show on map from Yinglong's card selects its pin, which sits on Denzel Cryer's game-data spawn point.
export const meta = { title: "Yinglong pin on the boss's spawn point", viewport: { width: 1440, height: 900, dpr: 1 } };

export default async function ({ page, shot, check, note, state }) {
  const name = "Yinglong";
  await page.goto();
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type(name);
  await page.frames(300);
  await shot("card-yinglong");
  await page.clickInCard(name);
  await page.frames(900);
  const s = await state("after show on map");
  check(`${name} selected`, s.selName === name, s.selName);
  // game data: Denzel Cryer (Character.ma_hey_spr_11_outpost_miniboss, drops the Yinglong spec) spawns at -2056.1, -1325.4
  const d = await page.eval(`(() => { const l = WEAPONS.find(w => w.name === ${JSON.stringify(name)}).loc; return Math.round(Math.hypot(l.x + 2056.1, l.y + 1325.4)); })()`);
  check("pin is on the boss's game-data spawn point (within 30 m)", d <= 30, d + " m");
  await shot("popup-yinglong");
}
