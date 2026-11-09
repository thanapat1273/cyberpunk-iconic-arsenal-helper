// Scenario s14: the search. Words match whole words from the start (names: anywhere, one typo forgiven), results rank by
// where they matched (name first) in labelled groups with the words highlighted, a search looks through every status,
// and a list of matching names drops down under the box (mouse and keyboard).
export const meta = { title: "Search: ranked by where it matched, name first; typos; every status; name suggestions", viewport: { width: 1440, height: 900 } };

export default async function ({ page, shot, check, note }) {
  await page.goto();
  const search = async q => {
    await page.eval(`(() => { const s = $("#search"); s.focus(); s.value = ${JSON.stringify(q)}; s.dispatchEvent(new Event("input", {bubbles: true})); })()`);
    await page.frames(120);
    return page.eval(`({ count: $("#count").textContent, groups: [...document.querySelectorAll("#cards .sgroup")].map(g => g.firstChild.textContent.trim()),
      names: [...document.querySelectorAll("#cards .card h3")].map(h => h.textContent), empty: (document.querySelector("#cards .empty") || {}).textContent || "" })`);
  };
  const before = await page.eval(`+$("#count").textContent.split(" ")[0]`);

  // "side": no iconic has it in its name; Northside / outside no longer count, Side Jobs and "south side" do
  const side = await search("side");
  note("side: " + JSON.stringify({ groups: side.groups, first: side.names.slice(0, 4), n: side.names.length }));
  check("side: no name group, and the old first hit (Ba Xing Chong via Northside) isn't first", !side.groups.includes("In the name") && side.names[0] !== "Ba Xing Chong", side.groups);
  check("side: Agaou (south side of the spa) comes before the Side Job matches", side.groups[0] === "Where it is" && side.names[0] === "Agaou" && side.groups.includes("How to get it and quests"), side.groups);
  const noisy = await page.eval(`WEAPONS.filter(w => !/(^| )side/.test(searchIndex(w).levels.slice(1).flat().join(" "))).map(w => w.name)`);
  check("side: nothing found only inside another word (Northside, outside)", side.names.every(n => !noisy.includes(n)), side.names.filter(n => noisy.includes(n)));
  check("a search says it looks through every status", /every status/.test(side.count) && await page.eval(`$("#statusChips").classList.contains("searching")`), side.count);
  await shot("search-side");

  // "sat": name, then effect, then where; highlighted
  const sat = await search("sat");
  check("sat: Satori first (name), then Nehan (effect), then Tsumetogi (where)", sat.names.join() === "Satori,Nehan,Tsumetogi" && sat.groups.join() === "In the name,In the effect,Where it is", sat);
  const marks = await page.eval(`({ name: (document.querySelector("#cards .card h3 mark.hit") || {}).textContent, effect: [...document.querySelectorAll("#cards .card .effect mark.hit")].map(m => m.textContent) })`);
  check("sat: the matched words are highlighted (name and effect)", marks.name === "Sat" && marks.effect.includes("Sat"), marks);
  await shot("search-sat");

  // forgiving spelling and punctuation
  const typo = await search("satory");
  check("satory (typo): Satori first, in the name group", typo.names[0] === "Satori" && typo.groups[0] === "In the name", typo);
  const ofive = await search("o five");
  check("o five: O'Five first", ofive.names[0] === "O'Five", ofive.names.slice(0, 3));
  const mod = await search("xmod2");
  check("xmod2: the x-MOD2 weapons by name", mod.names.length >= 2 && mod.names.every(n => /x-MOD2/i.test(n)) && mod.groups.join() === "In the name", mod.names);

  // labels people type: type and maker before effects; several words
  const ara = await search("arasaka");
  check("arasaka: the Arasaka-made first (Type or maker), places after", ara.groups[0] === "Type or maker" && ara.names.length >= 20 && ara.groups.includes("Where it is"), { groups: ara.groups, n: ara.names.length });
  const sp = await search("silenced pistol");
  check("silenced pistol: Pariah first, more than the old single hit", sp.names[0] === "Pariah" && sp.names.length >= 3, sp.names);
  const syn = await search("silencer");
  check("silencer finds the silenced ones (synonym)", syn.names.includes("Pariah"), syn.names.slice(0, 5));

  // every status: a locked iconic shows while "Available now" is picked
  const status = await page.eval(`S.filter.status`);
  const ya = await search("yasha");
  const yaPill = await page.eval(`(document.querySelector("#cards .card .pill") || {}).textContent`);
  check("a search shows locked iconics too, though Show is on Available now", status === "available" && ya.names[0] === "Yasha" && yaPill === "Locked", { status, names: ya.names, yaPill });
  const none = await search("zzqx");
  check("no match: says so and suggests another spelling", none.names.length === 0 && /No iconic matches/.test(none.empty), none.empty);
  const clear = await search("");
  check("clearing the search brings the status filter back", !/every status/.test(clear.count) && +clear.count.split(" ")[0] === before && !(await page.eval(`$("#statusChips").classList.contains("searching")`)), clear.count);

  // name suggestions: typing shows them; arrows and Enter pick; Esc closes; a click picks
  await page.click("#search");
  await page.type("sa");
  await page.frames(150);
  const sug = await page.eval(`({ open: !$("#suggest").hidden, expanded: $("#search").getAttribute("aria-expanded"), items: [...document.querySelectorAll("#suggest [data-sug] b")].map(b => b.textContent),
    marks: document.querySelectorAll("#suggest mark.hit").length })`);
  note("suggestions for sa: " + sug.items.join(", "));
  check("typing shows matching names under the box, highlighted", sug.open && sug.expanded === "true" && sug.items.length >= 2 && sug.items.includes("Satori") && sug.marks >= 2, sug);
  check("two letters only match the start of a name word (no Chesapeake for sa)", sug.items.every(n => /(^|[^a-z])sa/i.test(n)), sug.items);
  await shot("suggest-sa");
  await page.key("ArrowDown"); await page.key("ArrowDown");
  const sel = await page.eval(`({ at: [...document.querySelectorAll("#suggest [data-sug]")].findIndex(li => li.getAttribute("aria-selected") === "true"), act: $("#search").getAttribute("aria-activedescendant") })`);
  check("arrow keys move through the names", sel.at === 1 && sel.act === "sug-1", sel);
  const want = sug.items[1];
  await page.key("Enter");
  await page.frames(400);
  const picked = await page.eval(`({ value: $("#search").value, open: !$("#suggest").hidden, first: (document.querySelector("#cards .card h3") || {}).textContent, flash: !!document.querySelector("#cards .card.flash") })`);
  check("Enter picks the name: the box holds it, its card comes first and flashes", picked.value === want && !picked.open && picked.first === want && picked.flash, picked);
  await page.eval(`(() => { const s = $("#search"); s.value = ""; s.dispatchEvent(new Event("input", {bubbles: true})); })()`);
  await page.click("#search"); await page.type("tsume");
  await page.frames(150);
  await page.key("Escape");
  check("Esc closes the list", await page.eval(`$("#suggest").hidden`));
  await page.key("ArrowDown");
  await page.click("#suggest [data-sug]");
  await page.frames(300);
  check("a click on a name picks it", (await page.eval(`$("#search").value`)) === "Tsumetogi");

  // phone: the list fits
  await page.viewport({ width: 390, height: 844, dpr: 2, mobile: true });
  await page.goto();
  await page.click("#search"); await page.type("la");
  await page.frames(200);
  const ph = await page.eval(`(() => { const r = $("#suggest").getBoundingClientRect(); return { open: !$("#suggest").hidden, left: Math.round(r.left), right: Math.round(r.right), vw: innerWidth, sw: document.documentElement.scrollWidth }; })()`);
  check("phone: the name list fits the screen", ph.open && ph.left >= 0 && ph.right <= ph.vw && ph.sw <= ph.vw, ph);
  await shot("suggest-phone");
}
