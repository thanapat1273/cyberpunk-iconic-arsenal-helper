// Scenario s12: the public site (site/), served the way Cloudflare Pages will serve it: over http with the response
// headers from site/_headers, so the Content-Security-Policy is live. openrouter.ai is a stand-in (DevTools interception).
// Checks: no wiki screenshots and no map in the public copy, the fan-work notice and footer, the chat working under
// the CSP, the CSP blocking any other AI host, and no other CSP violations.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";

export const meta = { title: "Public site: no wiki shots or map, fan notice, chat under the CSP", viewport: { width: 1440, height: 900 } };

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

export default async function ({ page, shot, check, note }) {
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
    { name: "Access-Control-Allow-Headers", value: "Authorization,Content-Type,X-Title" }];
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
    const base = await page.eval(`({ map: MAP, viewRow: $("#viewRow").hidden, shots: WEAPONS.filter(w => w.loc && w.loc.shot).length,
      notice: document.querySelector(".brand .unofficial").textContent, foot: document.querySelector(".sitefoot").textContent })`);
    check("no map in the public copy", base.map === null && base.viewRow === true, base.map === null);
    check("no wiki screenshots in the data", base.shots === 0, base.shots);
    check("fan-work notice under the title", /unofficial fan work and is not approved or endorsed by CD PROJEKT RED/.test(base.notice), base.notice);
    check("footer: fan notice, credits, privacy", /CD PROJEKT S\.A\./.test(base.foot) && /Cyberpunk Wiki/.test(base.foot) && /never uploaded/.test(base.foot));

    // every card: no screenshots, no map buttons
    await page.click("#statusChips .chip", "All");
    await page.frames(400);
    const cards = await page.eval(`({ shots: document.querySelectorAll(".wshot").length, cards: document.querySelectorAll("#cards .card").length,
      mapBtns: document.querySelectorAll("[data-map]").length, pics: document.querySelectorAll("#cards .card img").length })`);
    note("cards " + JSON.stringify(cards));
    check("all cards render, with weapon pictures", cards.cards === 115 && cards.pics > 100, cards);
    check("cards show no screenshots", cards.shots === 0, cards.shots);
    check("no Show on map buttons without a map", cards.mapBtns === 0, cards.mapBtns);
    await page.eval(`document.querySelector("#cards .card").scrollIntoView({block: "start"})`);
    await page.frames(300);
    await shot("cards");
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

    // the CSP stops the page from talking to any other AI host
    const other = await page.eval(`fetch("https://api.openai.com/v1/models").then(() => "reached", () => "blocked")`);
    await sleep(200);
    const v = await page.eval(`window.__csp`);
    check("CSP blocks other AI hosts", other === "blocked" && v.some(x => /^connect-src https:\/\/api\.openai\.com/.test(x)), { other, v });
    const unexpected = v.filter(x => !/api\.openai\.com/.test(x));
    check("no other CSP violations", unexpected.length === 0, unexpected);
  } finally {
    try { await page.send("Fetch.disable"); } catch { }
    srv.close();
  }
}
