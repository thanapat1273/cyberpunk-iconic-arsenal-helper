// Scenario s14: the search. Words match whole words from the start (names: anywhere, one typo forgiven), results rank by
// where they matched (name first) in one grid with the words highlighted and a "Matched in" line on cards matched outside
// the name; a search looks through every status; every match drops down under the box with where it matched.
export const meta = { title: "Search: ranked by where it matched, name first; Matched in notes; every status; the match list", viewport: { width: 1440, height: 900 } };

export default async function ({ page, shot, check, note }) {
  await page.goto();
  const search = async q => {
    await page.eval(`(() => { const s = $("#search"); s.focus(); s.value = ${JSON.stringify(q)}; s.dispatchEvent(new Event("input", {bubbles: true})); })()`);
    await page.frames(120);
    return page.eval(`({ count: $("#count").textContent, headings: document.querySelectorAll("#cards .sgroup").length,
      names: [...document.querySelectorAll("#cards .card h3")].map(h => h.textContent),
      notes: [...document.querySelectorAll("#cards .card")].map(c => { const m = c.querySelector(".matched"); return m ? m.querySelector("i").textContent.replace(/^Matched in /, "") + ": " + m.textContent.replace(/^Matched in \\S+( style)?\\s*/, "") : null; }),
      empty: (document.querySelector("#cards .empty") || {}).textContent || "" })`);
  };
  const before = await page.eval(`+$("#count").textContent.split(" ")[0]`);

  // "side": no iconic has it in its name; Northside / outside no longer count, Side Jobs and "south side" do
  const side = await search("side");
  note("side: " + JSON.stringify({ first: side.names.slice(0, 3), notes: side.notes.slice(0, 3), n: side.names.length }));
  check("side: one grid, no group headings", side.headings === 0 && side.names.length > 10, side.headings);
  check("side: Agaou first, its card says Matched in Where (south side of the spa)", side.names[0] === "Agaou" && /^Where: .*South side/i.test(side.notes[0] || ""), side.notes[0]);
  check("side: the rest say Matched in Quests (Side Jobs), and no card matched by name", side.notes.slice(1).every(n => /^Quests: /.test(n || "")) && side.notes.every(Boolean), side.notes.slice(1, 4));
  const noisy = await page.eval(`WEAPONS.filter(w => !/(^| )side/.test(searchIndex(w).levels.slice(1).flat().join(" "))).map(w => w.name)`);
  check("side: nothing found only inside another word (Northside, outside)", side.names.every(n => !noisy.includes(n)), side.names.filter(n => noisy.includes(n)));
  check("a search says it looks through every status", /every status/.test(side.count) && await page.eval(`$("#statusChips").classList.contains("searching")`), side.count);
  await shot("search-side");

  // "sat": name, then effect, then where; highlighted; notes only off the name
  const sat = await search("sat");
  check("sat: Satori (name, no note), Nehan (Matched in Effect), Tsumetogi (Matched in Where)", sat.names.join() === "Satori,Nehan,Tsumetogi"
    && sat.notes[0] === null && /^Effect: .*Satori/.test(sat.notes[1] || "") && /^Where: .*Sato's/.test(sat.notes[2] || ""), sat);
  const marks = await page.eval(`({ name: (document.querySelector("#cards .card h3 mark.hit") || {}).textContent, effect: [...document.querySelectorAll("#cards .card .effect mark.hit")].map(m => m.textContent),
    note: [...document.querySelectorAll("#cards .card .matched mark.hit")].map(m => m.textContent) })`);
  check("sat: the matched words are highlighted (name, effect, and in the notes)", marks.name === "Sat" && marks.effect.includes("Sat") && marks.note.length >= 2, marks);
  await shot("search-sat");

  // a match the card doesn't otherwise show is explained by its note
  const jac = await search("jac");
  const kong = jac.notes[jac.names.indexOf("Kongou")] || "";
  check("jac: Kongou explained: Matched in Quests, The Ripperdoc starts with Jackie Welles", jac.names.includes("Kongou") && /^Quests: .*The Ripperdoc · starts with Jackie Welles/.test(kong), kong);
  await shot("search-jac");

  // forgiving spelling and punctuation
  const typo = await search("satory");
  check("satory (typo): Satori first, matched by name", typo.names[0] === "Satori" && typo.notes[0] === null, typo);
  const ofive = await search("o five");
  check("o five: O'Five first", ofive.names[0] === "O'Five", ofive.names.slice(0, 3));
  const mod = await search("xmod2");
  check("xmod2: the x-MOD2 weapons by name", mod.names.length >= 2 && mod.names.every(n => /x-MOD2/i.test(n)) && mod.notes.every(n => n === null), mod.names);

  // labels people type: type and maker before effects; several words
  const ara = await search("arasaka");
  check("arasaka: the Arasaka-made first (Matched in Type), places after", /^Type: .*Arasaka/.test(ara.notes[0] || "") && ara.names.length >= 20 && ara.notes.some(n => /^Where: /.test(n || "")), { first: ara.notes[0], n: ara.names.length });
  const sp = await search("silenced pistol");
  check("silenced pistol: Pariah first, more than the old single hit", sp.names[0] === "Pariah" && sp.names.length >= 3, sp.names);
  const syn = await search("silencer");
  check("silencer finds the silenced ones (synonym)", syn.names.includes("Pariah"), syn.names.slice(0, 5));

  // every status: a locked iconic shows while "Available now" is picked
  const status = await page.eval(`S.filter.status`);
  const ya = await search("black unicorn");          // a GOG promo item: locked on a first visit
  const yaPill = await page.eval(`(document.querySelector("#cards .card .pill") || {}).textContent`);
  check("a search shows locked iconics too, though Show is on Available now", status === "available" && ya.names[0] === "Black Unicorn" && yaPill === "Locked", { status, names: ya.names, yaPill });
  const none = await search("zzqx");
  check("no match: says so and suggests another spelling", none.names.length === 0 && /No iconic matches/.test(none.empty), none.empty);
  const clear = await search("");
  check("clearing the search brings the status filter back", !/every status/.test(clear.count) && +clear.count.split(" ")[0] === before && !(await page.eval(`$("#statusChips").classList.contains("searching")`)), clear.count);

  // the list under the box: every match, in the cards' order, each with where it matched
  await page.click("#search");
  await page.type("jac");
  await page.frames(150);
  const list = await page.eval(`({ open: !$("#suggest").hidden, expanded: $("#search").getAttribute("aria-expanded"), head: $("#suggest .head").textContent,
    rows: [...document.querySelectorAll("#suggest [data-sug]")].map(li => ({ name: li.querySelector("b").textContent, tag: li.querySelector("em").textContent, text: li.querySelector(".r2").textContent, marks: li.querySelectorAll(".r2 mark.hit").length })),
    cards: [...document.querySelectorAll("#cards .card h3")].map(h => h.textContent) })`);
  note("list for jac: " + list.rows.map(r => `${r.name} [${r.tag}]`).join(", "));
  check("typing shows every match under the box, with a count", list.open && list.expanded === "true" && /^5 matches/.test(list.head) && list.rows.length === 5, list.head);
  check("the list is in the same order as the cards", list.rows.map(r => r.name).join() === list.cards.join(), { list: list.rows.map(r => r.name), cards: list.cards });
  check("each row says where it matched, with the words highlighted", list.rows[0].tag === "Where" && list.rows.slice(1).every(r => r.tag === "Quests") && list.rows.every(r => r.marks >= 1), list.rows);
  await shot("list-jac");
  await page.eval(`(() => { const s = $("#search"); s.value = ""; s.dispatchEvent(new Event("input", {bubbles: true})); })()`);
  await page.click("#search"); await page.type("sa");
  await page.frames(150);
  const sa = await page.eval(`[...document.querySelectorAll("#suggest [data-sug]")].map(li => ({ name: li.querySelector("b").textContent, tag: li.querySelector("em").textContent }))`);
  check("name matches come first in the list, tagged Name", sa[0] && sa[0].tag === "Name" && sa.slice(0, 2).map(r => r.name).join() === "Sasquatch's Hammer,Satori" && sa.length > 10, sa.slice(0, 4));
  await page.key("ArrowDown"); await page.key("ArrowDown");
  const sel = await page.eval(`({ at: [...document.querySelectorAll("#suggest [data-sug]")].findIndex(li => li.getAttribute("aria-selected") === "true"), act: $("#search").getAttribute("aria-activedescendant") })`);
  check("arrow keys move through the list", sel.at === 1 && sel.act === "sug-1", sel);
  await page.key("Enter");
  await page.frames(400);
  const picked = await page.eval(`({ value: $("#search").value, open: !$("#suggest").hidden, first: (document.querySelector("#cards .card h3") || {}).textContent, flash: !!document.querySelector("#cards .card.flash") })`);
  check("Enter picks it: the box holds the name, its card comes first and flashes", picked.value === "Satori" && !picked.open && picked.first === "Satori" && picked.flash, picked);
  await page.eval(`(() => { const s = $("#search"); s.value = ""; s.dispatchEvent(new Event("input", {bubbles: true})); })()`);
  await page.click("#search"); await page.type("tsume");
  await page.frames(150);
  await page.key("Escape");
  check("Esc closes the list", await page.eval(`$("#suggest").hidden`));
  await page.key("ArrowDown");
  await page.click("#suggest [data-sug]");
  await page.frames(300);
  check("a click on a row picks it", (await page.eval(`$("#search").value`)) === "Tsumetogi");

  // phone: the list fits
  await page.viewport({ width: 390, height: 844, dpr: 2, mobile: true });
  await page.goto();
  await page.click("#search"); await page.type("jac");
  await page.frames(200);
  const ph = await page.eval(`(() => { const r = $("#suggest").getBoundingClientRect(); return { open: !$("#suggest").hidden, left: Math.round(r.left), right: Math.round(r.right), vw: innerWidth, sw: document.documentElement.scrollWidth,
    keys: getComputedStyle($("#suggest .head .keys")).display }; })()`);
  check("phone: the list fits the screen (no keyboard hint on touch)", ph.open && ph.left >= 0 && ph.right <= ph.vw && ph.sw <= ph.vw && ph.keys === "none", ph);
  await shot("list-phone");
}
