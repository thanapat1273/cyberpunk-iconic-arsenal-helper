// Scenario s13: a first visit with no save. Everything shows as available; the Journal is greyed out under
// "Custom progression search" until asked for (and that choice is remembered); the "How to load your saves?" guide
// opens with its drawn pictures (desktop and phone); the chat shows its connect bar at the top.
export const meta = { title: "First visit: all available, custom progression, save guide, chat connect bar", viewport: { width: 1440, height: 900 } };

export default async function ({ page, shot, check, note }) {
  await page.goto();
  const first = await page.eval(`({ avail: +$("#nAvail").textContent, locked: +$("#nLocked").textContent, cards: document.querySelectorAll("#cards .card").length,
    free: document.querySelector(".log").classList.contains("free"), boxes: document.querySelectorAll("#questGroups input:not([disabled])").length,
    btn: !!$("#customOn"), chip: $("#saveChip").textContent, total: WEAPONS.length,
    // gated promo items stay locked, except one Herold Lowe sells with no condition (Yasha)
    gated: WEAPONS.filter(w => w.gate && !(w.lowe && w.herold && !w.herold.rule.length)).map(w => w.name) })`);
  note("first visit " + JSON.stringify(first));
  check("everything available on a first visit (GOG promo items locked, Yasha sold by Herold)",
    first.avail >= 110 && first.avail + first.locked === first.total && first.locked === first.gated.length && !first.gated.includes("Yasha"), first);
  check("the cards show without picking All", first.cards === first.avail, first.cards);
  check("Journal greyed out with no tickable jobs", first.free && first.boxes === 0, first);
  check("Custom progression button shown", first.btn);
  check("save line explains why everything is available", /every iconic shows as available/i.test(first.chip), first.chip);
  await shot("first-visit");

  // custom progression: the Journal unlocks and the statuses follow the ticks
  await page.click("#customOn");
  await page.frames(300);
  const on = await page.eval(`({ avail: +$("#nAvail").textContent, free: document.querySelector(".log").classList.contains("free"),
    boxes: document.querySelectorAll("#questGroups input:not([disabled])").length, off: !!$("#customOff"), next: !$("#nextBox").hidden })`);
  check("custom progression unlocks the Journal", !on.free && on.boxes > 20 && on.off, on);
  check("with nothing ticked most iconics are locked", on.avail < first.avail / 2 && on.next, on);
  // tick Main Jobs in story order until iconics unlock (the prologue alone unlocks none)
  const nextBefore = await page.eval(`$("#nextList").textContent`);
  let ticked = on.avail, n = 0;
  for (; n < 8 && ticked === on.avail; n++) {
    await page.eval(`(() => { const box = [...document.querySelectorAll("#questGroups .qgroup")][0].querySelector("input:not(:checked)"); box.click(); })()`);
    await page.frames(150);
    ticked = await page.eval(`+$("#nAvail").textContent`);
  }
  const nextAfter = await page.eval(`$("#nextList").textContent`);
  check("ticking Main Jobs moves Finish next and unlocks iconics", ticked > on.avail && nextAfter !== nextBefore, { ticks: n, before: on.avail, after: ticked });
  await shot("custom-progression");

  // remembered after a reload
  await page.goto();
  const back = await page.eval(`({ free: document.querySelector(".log").classList.contains("free"), avail: +$("#nAvail").textContent })`);
  check("custom progression is remembered", !back.free && back.avail === ticked, back);
  await page.click("#customOff");
  await page.frames(200);
  const off = await page.eval(`({ free: document.querySelector(".log").classList.contains("free"), avail: +$("#nAvail").textContent })`);
  check("Show everything again goes back to all available", off.free && off.avail === first.avail, off);

  // the save guide
  await page.click("#saveHelpBtn");
  await page.frames(300);
  const dlg = await page.eval(`({ open: $("#saveHelp").open, svgs: document.querySelectorAll("#saveHelp figure svg").length,
    marks: document.querySelectorAll("#saveHelp figure circle").length, text: $("#saveHelp").textContent })`);
  check("guide opens with three drawn pictures", dlg.open && dlg.svgs === 3 && dlg.marks >= 5, { open: dlg.open, svgs: dlg.svgs, marks: dlg.marks });
  check("guide walks through Copy, Load saves folder, address bar, Upload", ["Copy", "Load saves folder", "address bar", "Upload", "Pick save files", "metadata.9.json", "sav.dat"].every(t => dlg.text.includes(t)));
  check("pictures use made-up names only", /YourName/.test(dlg.text + await page.eval(`$("#mockFolder").innerHTML`)) && !/\\\\Users\\\\User\\\\/.test(await page.eval(`$("#saveHelp").innerHTML`)));
  await shot("save-guide-top");
  await page.eval(`$("#mockPrompt").scrollIntoView({block: "center"})`); await page.frames(200);
  await shot("save-guide-prompt");
  await page.eval(`$("#mockFile").scrollIntoView({block: "center"})`); await page.frames(200);
  await shot("save-guide-one-save");
  await page.click("#saveHelp [data-close]");
  await page.frames(200);
  check("guide closes", !(await page.eval(`$("#saveHelp").open`)));

  // the chat on a file copy: connect bar says where AI answers work
  await page.click("#askOpen");
  await page.waitFor(`ASK.mode !== "pending"`);
  const bar = await page.eval(`({ state: $("#aiBox").dataset.state, text: $("#aiBox").textContent, row: $("#connectBar").hidden })`);
  check("chat's AI box says AI answers work on the website copy", bar.state === "na" && /website/.test(bar.text) && bar.row, bar);
  await shot("chat-file-copy");

  // phone: the guide fits
  await page.viewport({ width: 390, height: 844, dpr: 2, mobile: true });
  await page.goto();
  await page.click("#saveHelpBtn");
  await page.frames(300);
  const ph = await page.eval(`(() => { const r = $("#saveHelp").getBoundingClientRect(); return { w: r.width, vw: innerWidth, sw: document.documentElement.scrollWidth }; })()`);
  check("guide fits a phone screen", ph.w <= ph.vw && ph.sw <= ph.vw, ph);
  await shot("save-guide-phone");
}
