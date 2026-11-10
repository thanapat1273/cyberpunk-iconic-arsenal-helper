// Scenario s12: the public site (site/), served the way Cloudflare Pages will serve it: over http with the response
// headers from site/_headers, so the Content-Security-Policy is live. openrouter.ai is a stand-in (DevTools interception).
// Checks: the map (built from the game files) and no wiki screenshots in the public copy, the fan-work notice and footer,
// the map and chat working under the CSP, the CSP blocking any other AI host, and no other CSP violations.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";

export const meta = { title: "Public site: game-file map, no wiki shots, fan notice, map and chat under the CSP", viewport: { width: 1440, height: 900 } };

const SITE = path.resolve(import.meta.dirname, "../../../site");
const sleep = ms => new Promise(r => setTimeout(r, ms));

function readHeaders() {        // Cloudflare's _headers format: a path line, then indented "Name: value" lines
  const out = {}; let on = false;
  for (const line of fs.readFileSync(path.join(SITE, "_headers"), "utf8").split(/\r?\n/)) {
    if (!line.trim() || line.startsWith("#")) continue;
    if (!/^\s/.test(line)) { on = line.trim() === "/*"; continue; }
    const m = line.trim().match(/^([^:]+):\s*(.*)$/); if (on && m) out[m[1]] = m[2];
  }
  return out;
}

export default async function ({ page, shot, check, note, state }) {
  const headers = readHeaders();
  check("_headers has a CSP with a script hash", /script-src 'sha256-[A-Za-z0-9+/=]+'/.test(headers["Content-Security-Policy"] || ""), headers["Content-Security-Policy"]);
  const html = fs.readFileSync(path.join(SITE, "index.html"));
  const srv = http.createServer((req, res) => {
    if (req.url === "/" || req.url.startsWith("/?")) { res.writeHead(200, { "Content-Type": "text/html; charset=utf-8", ...headers }); res.end(html); }
    else { res.writeHead(404, headers); res.end(); }
  });
  await new Promise(r => srv.listen(0, "127.0.0.1", r));
  const ORIGIN = `http://127.0.0.1:${srv.address().port}`;

  const CORS = [{ name: "Access-Control-Allow-Origin", value: "*" }, { name: "Access-Control-Allow-Methods", value: "GET,POST,OPTIONS" },
    { name: "Access-Control-Allow-Headers", value: "Authorization,Content-Type,X-Title,HTTP-Referer,X-OpenRouter-Title,X-OpenRouter-App-Visibility" }];
  const chats = [];
  let skippy = "";
  page.on.set("Fetch.requestPaused", [async ev => {
    const { requestId, request } = ev, u = new URL(request.url);
    const reply = (status, body, type = "application/json") => page.send("Fetch.fulfillRequest", {
      requestId, responseCode: status, responseHeaders: [{ name: "Content-Type", value: type }, ...CORS], body: Buffer.from(body).toString("base64") });
    try {
      if (request.method === "OPTIONS") return await reply(204, "", "text/plain");
      if (u.pathname === "/api/v1/models") return await reply(200, JSON.stringify({ data: [] }));
      if (u.pathname === "/api/v1/chat/completions") {
        chats.push(JSON.parse(request.postData || "{}"));
        const chunk = c => "data: " + JSON.stringify({ choices: [{ index: 0, delta: { content: c } }] }) + "\n\n";
        return await reply(200, chunk("**Skippy** is a talking pistol. ") + chunk("SHOW: " + skippy) + "data: [DONE]\n\n", "text/event-stream");
      }
      return await reply(404, "{}");
    } catch (e) { note("interception error " + e.message); }
  }]);
  await page.send("Fetch.enable", { patterns: [{ urlPattern: "https://openrouter.ai/*" }] });
  // collect CSP violations from the first line of every page load (DevTools scripts aren't bound by the page's CSP)
  await page.send("Page.addScriptToEvaluateOnNewDocument", { source:
    `window.__csp = []; document.addEventListener("securitypolicyviolation", e => window.__csp.push(e.effectiveDirective + " " + e.blockedURI));` });

  try {
    await page.goto(ORIGIN + "/");
    skippy = await page.eval(`WEAPONS.find(w => w.name === "Skippy").id`);
    const base = await page.eval(`({ vec: !!(MAP && MAP.vec), layers: MAP && MAP.vec ? MAP.vec.layers.length : 0, labels: MAP ? (MAP.labels || []).length : 0, viewRow: $("#viewRow").hidden, shots: WEAPONS.filter(w => w.loc && w.loc.shot).length,
      notice: document.querySelector(".brand .unofficial").textContent, foot: document.querySelector(".sitefoot").textContent })`);
    check("map in the public copy, with game-file labels", base.vec && base.layers === 12 && base.labels > 150 && base.viewRow === false, { layers: base.layers, labels: base.labels });
    check("no wiki screenshots in the data", base.shots === 0, base.shots);
    const raw = fs.readFileSync(path.join(SITE, "index.html"), "utf8");
    check("full HTML document (standards mode, and a </head> and </body> for Cloudflare's analytics beacon)",
      await page.eval(`document.compatMode`) === "CSS1Compat" && /^<!doctype html>/i.test(raw) && raw.includes("</head>") && raw.includes("</body>"));
    check("fan-work notice under the title", /unofficial fan work and is not approved or endorsed by CD PROJEKT RED/.test(base.notice), base.notice);
    check("footer: fan notice, credits, privacy", /CD PROJEKT S\.A\./.test(base.foot) && /Cyberpunk Wiki/.test(base.foot) && /never uploaded/.test(base.foot));

    // tab icon: SVG plus a 32 px PNG, and a 180 px home-screen PNG, all embedded and loading under the CSP
    const icons = await page.eval(`Promise.all([...document.querySelectorAll('link[rel="icon"], link[rel="apple-touch-icon"]')].map(l =>
      new Promise(ok => { const im = new Image(); im.onload = () => ok(l.rel + " " + (l.type || l.sizes.value || "") + " " + im.naturalWidth); im.onerror = () => ok(l.rel + " failed"); im.src = l.href; })))`);
    check("tab icon: SVG, 32 px and home-screen PNGs load under the CSP", icons.length === 3 && icons.some(x => /^icon image\/svg\+xml [1-9]/.test(x)) &&icons.includes("icon 32x32 32") && icons.includes("apple-touch-icon  180"), icons);

    // every card: no screenshots, Show on map buttons
    await page.click("#statusChips .chip", "All");
    await page.frames(400);
    const cards = await page.eval(`({ shots: document.querySelectorAll(".wshot").length, cards: document.querySelectorAll("#cards .card").length,
      mapBtns: document.querySelectorAll("[data-map]").length, pics: document.querySelectorAll("#cards .card img").length, total: WEAPONS.length })`);
    note("cards " + JSON.stringify(cards));
    check("all cards render, each with its weapon picture", cards.cards === cards.total && cards.total >= 116 && cards.pics === cards.total, cards);
    check("cards show no screenshots", cards.shots === 0, cards.shots);
    check("cards have Show on map buttons", cards.mapBtns > 80, cards.mapBtns);
    await page.eval(`document.querySelector("#cards .card").scrollIntoView({block: "start"})`);
    await page.frames(300);
    await shot("cards");
    await page.clickInCard("Yinglong");
    await page.frames(1200);
    const ms = await state("show Yinglong on map");
    check("map draws with WebGL and selects the pin", /webgl/.test(ms.renderer) && ms.selName === "Yinglong" && ms.selectedPinInView, { renderer: ms.renderer, sel: ms.selName });
    await shot("map");
    await page.eval(`document.querySelector(".sitefoot").scrollIntoView({block: "end"})`);
    await page.frames(300);
    await shot("footer");

    // the chat under the CSP, on a connected OpenRouter account (stand-in)
    await page.eval(`Store.lsSet("or-key", "sk-or-v1-test")`);
    await page.goto(ORIGIN + "/");
    await page.click("#askOpen");
    await page.waitFor(`ASK.mode === "openrouter"`);
    await page.click("#askInput"); await page.type("tell me about Skippy"); await page.click("#askSend");
    await page.waitFor(`!ASK.busy && [...document.querySelectorAll("#msgs .msg.bot")].pop().querySelector('[data-goto="${skippy}"]')`, 15000);
    check("chat answers through openrouter.ai under the CSP", chats.length === 1);
    await shot("chat-under-csp");

    // the CSP lets the page reach OpenRouter and the four own-key providers, and nothing else
    const csp = headers["Content-Security-Policy"] || "";
    const keyHosts = ["https://api.openai.com", "https://api.anthropic.com", "https://generativelanguage.googleapis.com", "https://api.groq.com"];
    check("CSP allows Cloudflare Web Analytics (beacon script, reports to this site)", /script-src [^;]*https:\/\/static\.cloudflareinsights\.com/.test(csp) && /connect-src [^;]*'self'/.test(csp), csp.match(/(script|connect)-src[^;]*/g));
    check("CSP allows OpenRouter and the four own-key providers", /connect-src https:\/\/openrouter\.ai /.test(csp) && keyHosts.every(h => csp.includes(h)), csp.match(/connect-src[^;]*/)?.[0]);
    const other = await page.eval(`fetch("https://api.mistral.ai/v1/models").then(() => "reached", () => "blocked")`);
    await sleep(200);
    const v = await page.eval(`window.__csp`);
    check("CSP blocks any other AI host", other === "blocked" && v.some(x => /^connect-src https:\/\/api\.mistral\.ai/.test(x)), { other, v });
    const unexpected = v.filter(x => !/api\.mistral\.ai/.test(x));
    check("no other CSP violations", unexpected.length === 0, unexpected);
  } finally {
    try { await page.send("Fetch.disable"); } catch { }
    srv.close();
  }
}
