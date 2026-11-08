// Quest weapons are pinned where their quest starts. A weapon you could miss shows, when selected, a gold ◆ pin where
// you actually get it, linked to the start pin. A guaranteed hand-over (Malorian Arms 3516) shows only the start; Archangel, handed over where its job starts, is one pin. A weapon whose finding
// starts the job (Skippy) keeps one pin at the weapon.
export const meta = { title: "Quest start pin + linked drop pin", viewport: { width: 1440, height: 900, dpr: 1 } };

async function open(page, name) {
  await page.eval(`(() => { document.querySelector("#search").value = ""; })()`);
  await page.click("#viewRow .chip", "Cards");
  await page.click("#statusChips .chip", "All");
  await page.click("#search");
  await page.type(name);
  await page.frames(300);
  await page.clickInCard(name);
  await page.frames(1000);
}
const info = (page) => page.eval(`(() => {
  const pop = document.querySelector("#mapPop"), v = document.querySelector("#mapView").getBoundingClientRect();
  const drop = document.querySelector("#pins .pin.drop"), link = document.querySelector("#mapLegs line.link");
  const inView = el => { if (!el) return false; const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    return x >= v.left && x <= v.right && y >= v.top && y <= v.bottom; };
  return {drop: !!drop, dropInView: inView(drop), link: !!link, selInView: inView(document.querySelector("#pins .pin.sel")),
          text: pop.hidden ? "" : pop.innerText};
})()`);

export default async function ({ page, shot, check, note, state }) {
  await page.goto();
  await open(page, "Riskit");
  let s = await state("riskit"), i = await info(page);
  note(i.text.slice(0, 400));
  await shot("riskit-start-and-drop");
  check("Riskit selected", s.selName === "Riskit", s.selName);
  check("gold drop pin shown", i.drop, i);
  check("start and drop linked by a line", i.link);
  check("both pins in view", i.selInView && i.dropInView, i);
  check("popup names the quest start", /Quest start:/.test(i.text) && /Bree/.test(i.text), i.text.slice(0, 200));
  check("popup says where you get it", /Where you get it:/.test(i.text));
  check("phone start explained", /message or call from Mr\. Hands/.test(i.text), i.text.slice(0, 300));

  await open(page, "Malorian Arms 3516");
  s = await state("malorian"); i = await info(page);
  await shot("malorian-start-only");
  check("Malorian Arms 3516 selected", s.selName === "Malorian Arms 3516", s.selName);
  check("guaranteed: no drop pin", !i.drop && !i.link, i);
  check("guaranteed: popup names the quest start", /Quest start:/.test(i.text) && /Afterlife/.test(i.text), i.text.slice(0, 260));

  await open(page, "Archangel");
  s = await state("archangel"); i = await info(page);
  check("Archangel: one pin, note says Kerry gives it", s.selName === "Archangel" && !i.drop && /Kerry/.test(i.text), i.text.slice(0, 260));

  await open(page, "Skippy");
  s = await state("skippy"); i = await info(page);
  await shot("skippy-single-pin");
  check("Skippy selected", s.selName === "Skippy", s.selName);
  check("finding Skippy starts the job: one pin, no start line", !i.drop && !/Quest start:/.test(i.text), i.text.slice(0, 200));
}
