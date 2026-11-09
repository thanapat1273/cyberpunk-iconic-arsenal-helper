// Scenario s11: the chat on the visitor's own AI. Serves index.html over http (OpenRouter's sign-in needs a web
// address, not a file) and stands in for openrouter.ai with DevTools request interception, so nothing leaves the machine.
// Covers: the Claude / GPT / Free buttons (in the chat and in the AI menu), the switched-off own-key slot, signing in from
// the Claude button (same-tab sign-in, PKCE) and landing on a Claude model, the no-credits answer and its "switch to free
// models" button, a streamed answer with the trimmed prompt, switching to GPT without signing in again, the free-limit and
// expired-key errors, the sign-in window hand-over (with the pick made before it), and disconnecting.
import http from "node:http";
import fs from "node:fs";
import crypto from "node:crypto";
import { PAGE_FILE } from "../driver.mjs";

export const meta = { title: "Chat: Claude / GPT / Free through your own OpenRouter, ask, errors; own-key slot switched off", viewport: { width: 1440, height: 900 } };

const T = ["text"], price = (i, o) => ({ prompt: String(i / 1e6), completion: String(o / 1e6) });
const MODELS = [
  { id: "google/gemma-4-31b-it:free", name: "Google: Gemma 4 31B (free)", created: 2, context_length: 262144, pricing: price(0, 0), architecture: { input_modalities: ["text", "image"], output_modalities: T } },
  { id: "liquid/tiny:free", name: "Liquid: Tiny (free)", created: 3, context_length: 16000, pricing: price(0, 0), architecture: { input_modalities: T, output_modalities: T } },
  { id: "anthropic/claude-opus-5.5", name: "Anthropic: Claude Opus 5.5", created: 4, context_length: 1000000, pricing: price(4, 20), architecture: { input_modalities: T, output_modalities: T } },
  { id: "anthropic/claude-sonnet-5.5", name: "Anthropic: Claude Sonnet 5.5", created: 5, context_length: 1000000, pricing: price(2, 10), architecture: { input_modalities: T, output_modalities: T } },
  { id: "anthropic/claude-haiku-5.5", name: "Anthropic: Claude Haiku 5.5", created: 7, context_length: 1000000, pricing: price(0.1, 0.5), architecture: { input_modalities: T, output_modalities: T } },
  { id: "google/gemini-nano-banana-2.1", name: "Google: Nano Banana 2.1", created: 6, context_length: 32000, pricing: price(1, 1), architecture: { input_modalities: T, output_modalities: ["image", "text"] } },
  { id: "openai/gpt-6.1-terra", name: "OpenAI: GPT-6.1 Terra", created: 4, context_length: 400000, pricing: price(1, 5), architecture: { input_modalities: T, output_modalities: T } },
  { id: "openai/gpt-6.1-terra-pro", name: "OpenAI: GPT-6.1 Terra Pro", created: 8, context_length: 400000, pricing: price(1, 5), architecture: { input_modalities: T, output_modalities: T } },
];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const b64url = buf => buf.toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

export default async function ({ page, shot, check, note }) {
  const html = fs.readFileSync(PAGE_FILE);
  const srv = http.createServer((req, res) => { res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); res.end(html); });
  await new Promise(r => srv.listen(0, "127.0.0.1", r));
  const ORIGIN = `http://127.0.0.1:${srv.address().port}`;

  // ---- stand-in for openrouter.ai ----
  const seen = { auth: null, auths: 0, keys: [], chats: [], preflights: 0 };
  let chatMode = "ok", satori = "";
  const CORS = [{ name: "Access-Control-Allow-Origin", value: "*" }, { name: "Access-Control-Allow-Methods", value: "GET,POST,OPTIONS" },
    { name: "Access-Control-Allow-Headers", value: "Authorization,Content-Type,X-Title" }];
  page.on.set("Fetch.requestPaused", [async ev => {
    const { requestId, request } = ev, u = new URL(request.url);
    const reply = (status, body, type = "application/json", extra = []) => page.send("Fetch.fulfillRequest", {
      requestId, responseCode: status, responseHeaders: [{ name: "Content-Type", value: type }, ...CORS, ...extra], body: Buffer.from(body).toString("base64") });
    try {
      if (request.method === "OPTIONS") { seen.preflights++; return await reply(204, "", "text/plain"); }
      if (u.pathname === "/auth") {
        seen.auth = u; seen.auths++;
        const back = new URL(u.searchParams.get("callback_url"));
        back.searchParams.set("code", "TESTCODE"); back.searchParams.set("state", u.searchParams.get("state"));
        return await reply(302, "", "text/html", [{ name: "Location", value: back.href }]);
      }
      if (u.pathname === "/api/v1/auth/keys") { seen.keys.push(JSON.parse(request.postData || "{}")); return await reply(200, JSON.stringify({ key: "sk-or-v1-test" })); }
      if (u.pathname === "/api/v1/models") return await reply(200, JSON.stringify({ data: MODELS }));
      if (u.pathname === "/api/v1/chat/completions") {
        seen.chats.push({ headers: request.headers, body: JSON.parse(request.postData || "{}") });
        if (chatMode === "402") return await reply(402, JSON.stringify({ error: { code: 402, message: "Insufficient credits. Add more using https://openrouter.ai/settings/credits" } }));
        if (chatMode === "429") return await reply(429, JSON.stringify({ error: { code: 429, message: "Rate limit exceeded: free-models-per-day" } }));
        if (chatMode === "401") return await reply(401, JSON.stringify({ error: { code: 401, message: "User not found." } }));
        const chunk = c => "data: " + JSON.stringify({ id: "gen-1", choices: [{ index: 0, delta: { content: c } }] }) + "\n\n";
        const sse = ": OPENROUTER PROCESSING\n\n" + chunk("<think>checking the list</think>") + chunk("**Satori** is a katana you get during ")
          + chunk("Main Job: Play It Safe, in Arasaka's waterfront warehouse.\n") + chunk(`SHOW: ${satori}`)
          + "data: " + JSON.stringify({ id: "gen-1", choices: [{ index: 0, delta: { content: "" }, finish_reason: "stop" }], usage: { total_tokens: 1 } }) + "\n\n"
          + "data: [DONE]\n\n";
        return await reply(200, sse, "text/event-stream");
      }
      return await reply(404, JSON.stringify({ error: { code: 404, message: "not in the test stand-in" } }));
    } catch (e) { note("interception error " + e.message); }
  }]);
  await page.send("Fetch.enable", { patterns: [{ urlPattern: "https://openrouter.ai/*" }] });
  const settle = async (cond, ms = 30000) => {          // like waitFor, but survives the page reloading underneath
    const end = Date.now() + ms;
    for (; ;) {
      try { if (await page.eval(`!!(${cond})`)) return true; } catch { }
      if (Date.now() > end) throw new Error("Timed out waiting for: " + cond);
      await sleep(150);
    }
  };
  const lastBot = `[...document.querySelectorAll("#msgs .msg.bot")].pop()`;

  try {
    await page.goto(ORIGIN + "/");
    satori = await page.eval(`WEAPONS.find(w => w.name === "Satori").id`);
    await page.click("#askOpen");
    await settle(`ASK.mode !== "pending"`);
    check("starts as the offline finder", (await page.eval(`$("#askMode").textContent`)).includes("Offline finder"), await page.eval(`$("#askMode").textContent`));
    await settle(`OR.models && /¢/.test($("#aiPickBar").textContent)`);      // the model list is public: prices show before signing in
    const tiles = sel => `[...document.querySelectorAll("${sel} [data-ai]")].map(b => ({ ai: b.dataset.ai, on: b.getAttribute("aria-pressed"), off: b.disabled, text: b.innerText.replace(/\\s+/g, " ") }))`;
    const bar = await page.eval(`({ shown: !$("#connectBar").hidden, tiles: ${tiles("#aiPickBar")}, why: $("#aiWhy").textContent })`);
    note("bar " + JSON.stringify(bar.tiles));
    check("Claude, GPT and Free buttons right in the chat panel", bar.shown && bar.tiles.map(t => t.ai).join() === "claude,gpt,free" && bar.tiles.every(t => !t.off && t.on === "false"), bar.tiles);
    check("Claude button names its everyday model and price (not the newest Haiku or the pricier Opus)", /Sonnet 5\.5/.test(bar.tiles[0].text) && /~2¢ a question/.test(bar.tiles[0].text), bar.tiles[0]);
    check("GPT button skips the Pro build", /GPT-6\.1 Terra/.test(bar.tiles[1].text) && !/Pro/.test(bar.tiles[1].text) && /under 1¢/.test(bar.tiles[1].text), bar.tiles[1]);
    check("Free button says no card", /no card/.test(bar.tiles[2].text), bar.tiles[2]);
    check("says why it goes through OpenRouter", /Anthropic doesn't let other websites use a Claude plan/.test(bar.why) && /Sign in with ChatGPT/.test(bar.why), bar.why);
    await page.click("#aiWhy summary");
    await page.frames(150);
    await shot("chat-pick-your-ai");

    // ---- the AI menu ----
    await page.click("#askMode");
    await page.frames(200);
    const menu = await page.eval(`({
      open: !$("#askSetup").hidden, bar: $("#connectBar").hidden, tiles: ${tiles("#aiPickMenu")}, claudeSlot: $("#optClaude").hidden,
      keyBox: $("#keyBox").disabled, keyFields: [...document.querySelectorAll("#keyBox select,#keyBox input,#keyBox button")].map(e => e.matches(":disabled")),
      why: $("#optKey .why").textContent, providers: $("#keyProvider").options.length })`);
    check("AI menu opens with the same three buttons, and the bar steps aside", menu.open && menu.bar && menu.tiles.map(t => t.ai).join() === "claude,gpt,free" && menu.tiles.every(t => !t.off), menu);
    check("no Claude edition slot on the website (it can't be shared publicly)", menu.claudeSlot === true, menu.claudeSlot);
    check("own-key slot is switched off", menu.keyBox && menu.keyFields.length === 4 && menu.keyFields.every(Boolean), menu.keyFields);
    check("own-key slot says the site owner turned it off", /site owner/.test(menu.why) && /isn't trustworthy enough/.test(menu.why), menu.why);
    check("own-key code is built (providers listed)", menu.providers === 4, menu.providers);
    await shot("ai-menu");
    const forced = await page.eval(`(() => { $("#keyBox").disabled = false; $("#keyInput").value = "sk-test"; $("#keyUse").click();
      const r = {key: KEY.key, mode: ASK.mode}; $("#keyInput").value = ""; $("#keyBox").disabled = true; return r; })()`);
    check("own key can't be used even with the slot forced open", forced.key === null && forced.mode === "local", forced);
    await page.click("#askMode");
    await page.frames(150);
    check("bar comes back when the menu closes", await page.eval(`!$("#connectBar").hidden`));

    // ---- sign in from the Claude button (same-tab sign-in: no popup allowed) ----
    await page.eval(`window.open = () => null`);
    await page.click('#aiPickBar [data-ai="claude"]');
    await settle(`location.search === "" && typeof ASK !== "undefined" && ASK.mode === "openrouter" && document.querySelector("#count") && $("#count").textContent.includes(" of ") && /Connected/.test(${lastBot}.textContent)`);
    await page.frames(300);
    const a = seen.auth, k = seen.keys[0] || {};
    check("sign-in went to openrouter.ai/auth", !!a);
    if (a) {
      check("callback is this page", a.searchParams.get("callback_url") === ORIGIN + "/", a.searchParams.get("callback_url"));
      check("PKCE S256 with a state", a.searchParams.get("code_challenge_method") === "S256" && /^t\./.test(a.searchParams.get("state") || ""), a.search);
      check("code challenge matches the verifier sent with the code", k.code === "TESTCODE" && k.code_challenge_method === "S256"
        && b64url(crypto.createHash("sha256").update(k.code_verifier || "").digest()) === a.searchParams.get("code_challenge"), { k: Object.keys(k) });
    }
    const after = await page.eval(`({ stored: localStorage.getItem("iconic-arsenal:or-key"), pkce: localStorage.getItem("iconic-arsenal:or-pkce"), pick: localStorage.getItem("iconic-arsenal:or-pick"),
      model: OR.model, chat: !$("#chat").hidden, bar: $("#connectBar").hidden, msg: ${lastBot}.textContent, mode: $("#askMode").textContent })`);
    check("key stored in this browser", after.stored === JSON.stringify("sk-or-v1-test"));
    check("PKCE verifier and the pick cleaned up", after.pkce === null && after.pick === null, after);
    check("the Claude pick survives the sign-in: Claude Sonnet 5.5", after.model === "anthropic/claude-sonnet-5.5" && /Sonnet 5\.5/.test(after.mode), after);
    check("connected message names the model and the credits it needs", after.chat && /Connected to your OpenRouter account/.test(after.msg) && /Claude Sonnet 5\.5/.test(after.msg) && /No credits yet/.test(after.msg), after.msg);
    check("bar goes away once connected", after.bar === true);
    await shot("connected-claude");

    // ---- model menu ----
    await page.click("#askMode");
    await settle(`$("#orModel").options.length > 1`);
    const models = await page.eval(`({ value: $("#orModel").value, ids: [...$("#orModel").options].map(o => o.value), tiles: ${tiles("#aiPickMenu")}, state: $("#orState").textContent })`);
    check("Claude button shows as in use, exact model picked in the list", models.value === "anthropic/claude-sonnet-5.5" && models.tiles.map(t => t.on).join() === "true,false,false", models);
    check("free and paid models listed, tiny-context and image models left out",
      models.ids.includes("google/gemma-4-31b-it:free") && models.ids.includes("openai/gpt-6.1-terra") && !models.ids.includes("liquid/tiny:free") && !models.ids.includes("google/gemini-nano-banana-2.1"), models.ids);
    check("shows Connected", /Connected/.test(models.state), models.state);
    await shot("model-menu");
    await page.click("#askMode");

    // ---- no credits: says so, and offers free models ----
    chatMode = "402";
    await page.click("#askInput"); await page.type("where do I get Satori?"); await page.click("#askSend");
    await settle(`!ASK.busy && /no credits for/.test(${lastBot}.textContent)`);
    const broke = await page.eval(`({ text: ${lastBot}.querySelector(".note").textContent, btn: !!${lastBot}.querySelector('[data-ai="free"]'), link: !!${lastBot}.querySelector('a[href*="settings/credits"]') })`);
    check("no credits: explains, links to credits, offers free models", broke.btn && broke.link && /Claude Sonnet 5\.5/.test(broke.text), broke);
    check("that question went to Claude", (seen.chats.at(-1) || { body: {} }).body.model === "anthropic/claude-sonnet-5.5");
    await shot("no-credits");
    await page.eval(`${lastBot}.querySelector('[data-ai="free"]').click()`);
    await settle(`OR.model === "openrouter/free"`);
    await page.frames(150);
    check("switch to free models from the answer", /Now answering with free models/.test(await page.eval(`${lastBot}.textContent`)) && /free models/.test(await page.eval(`$("#askMode").textContent`)));
    chatMode = "ok";

    // ---- ask ----
    seen.chats.length = 0;
    await page.click("#askInput");
    await page.type("where do I get Satori?");
    await page.click("#askSend");
    await settle(`${lastBot}.querySelector('[data-goto="${satori}"]') && !ASK.busy`);
    await page.frames(300);
    const c = seen.chats[0] || { headers: {}, body: {} };
    const sys = ((c.body.messages || [])[0] || {});
    const sizes = await page.eval(`({ full: rules().length, sent: ${JSON.stringify(sys.content || "")}.length })`);
    const ans = await page.eval(`${lastBot}.querySelector(".txt").textContent`);
    check("asks with the visitor's key", (c.headers.Authorization || c.headers.authorization) === "Bearer sk-or-v1-test");
    check("streams from the chosen model", c.body.model === "openrouter/free" && c.body.stream === true, { model: c.body.model, stream: c.body.stream });
    check("system prompt first, then the question", sys.role === "system" && (c.body.messages || []).at(-1).content === "where do I get Satori?");
    check("prompt is trimmed to well under half", sizes.sent > 0 && sizes.sent < sizes.full * 0.5, sizes);
    check("Satori keeps its full line in the trimmed prompt", new RegExp("^" + satori + " \\| Satori \\|[^\\n]*\\|[^\\n]*\\|[^\\n]*\\|[^\\n]*\\|[^\\n]*\\|", "m").test(sys.content || ""));
    check("answer shown without the think block or SHOW line", /Satori is a katana/.test(ans) && !/checking the list|SHOW:/.test(ans), ans);
    await shot("answer");

    // ---- switch to GPT in the menu: no second sign-in ----
    const authsBefore = seen.auths;
    await page.click("#askMode");
    await page.click('#aiPickMenu [data-ai="gpt"]');
    await settle(`OR.model === "openai/gpt-6.1-terra"`);
    await page.frames(150);
    const gpt = await page.eval(`({ tiles: ${tiles("#aiPickMenu")}, select: $("#orModel").value, msg: ${lastBot}.textContent })`);
    check("GPT button switches models without signing in again", seen.auths === authsBefore && gpt.select === "openai/gpt-6.1-terra" && gpt.tiles.map(t => t.on).join() === "false,true,false" && /GPT-6\.1 Terra/.test(gpt.msg), gpt);
    await shot("switched-gpt");
    await page.eval(`$("#orModel").value = "anthropic/claude-opus-5.5"; $("#orModel").dispatchEvent(new Event("change"))`);
    await page.click('#aiPickMenu [data-ai="claude"]');
    await page.frames(150);
    const opus = await page.eval(`({ model: OR.model, tiles: ${tiles("#aiPickMenu")} })`);
    check("an exact model from the list lights its button, and stays picked", opus.model === "anthropic/claude-opus-5.5" && opus.tiles[0].on === "true" && /Opus 5\.5/.test(opus.tiles[0].text), opus);
    await page.click('#aiPickMenu [data-ai="free"]');
    await settle(`OR.model === "openrouter/free"`);
    await page.click("#askMode");

    // ---- free-model limit ----
    chatMode = "429";
    await page.click("#askInput"); await page.type("silenced pistols"); await page.click("#askSend");
    await settle(`!ASK.busy && /free-model limit/.test(${lastBot}.textContent)`);
    const lim = await page.eval(`({ cards: ${lastBot}.querySelectorAll(".mini").length, turns: ASK.turns.length })`);
    check("free limit: explains and falls back to the offline finder", lim.cards > 0, lim);
    check("failed question isn't kept in the history", lim.turns === 2, lim.turns);
    await shot("free-limit");

    // ---- key cancelled on OpenRouter ----
    chatMode = "401";
    await page.click("#askInput"); await page.type("Overture"); await page.click("#askSend");
    await settle(`!ASK.busy && /cancelled or has expired/.test(${lastBot}.textContent)`);
    const gone = await page.eval(`({ mode: ASK.mode, stored: localStorage.getItem("iconic-arsenal:or-key") })`);
    check("expired key: forgotten, back to the offline finder", gone.mode === "local" && gone.stored === null, gone);

    // ---- the sign-in window hands the key over through storage ----
    await page.eval(`Store.lsSet("or-pick", {fam: "gpt", t: Date.now()})`);          // as the GPT button does before opening the sign-in window
    await page.eval(`window.dispatchEvent(new StorageEvent("storage", {key: "iconic-arsenal:or-key", newValue: JSON.stringify("sk-or-v1-popup")}))`);
    await settle(`/Connected/.test(${lastBot}.textContent)`);
    const pop = await page.eval(`({ mode: ASK.mode, key: OR.key, model: OR.model, msg: ${lastBot}.textContent })`);
    check("sign-in window's key is picked up, with the GPT pick", pop.mode === "openrouter" && pop.key === "sk-or-v1-popup" && pop.model === "openai/gpt-6.1-terra" && /GPT-6\.1 Terra/.test(pop.msg), pop);

    // ---- disconnect ----
    await page.click("#askMode");
    await page.click("#orDisconnect");
    await page.frames(200);
    const off = await page.eval(`({ mode: ASK.mode, note: $("#orNote").textContent, tiles: ${tiles("#aiPickMenu")}, model: $("#orOn").hidden })`);
    check("disconnect: offline again, buttons ready, says how to delete the key on OpenRouter", off.mode === "local" && off.model && off.tiles.length === 3 && off.tiles.every(t => t.on === "false" && !t.off) && /Keys in your OpenRouter account/.test(off.note), off);
    await shot("disconnected");
    note(`stand-in answered ${seen.preflights} CORS preflights and ${seen.chats.length} chat requests`);

    // ---- phone: the three buttons still fit in one row ----
    await page.viewport({ width: 390, height: 844, dpr: 2, mobile: true });
    await page.goto(ORIGIN + "/");
    await page.click("#askOpen");
    await settle(`ASK.mode === "local" && OR.models && /¢/.test($("#aiPickBar").textContent)`);
    await page.frames(200);
    const ph = await page.eval(`(() => { const bs = [...document.querySelectorAll("#aiPickBar [data-ai]")].map(b => b.getBoundingClientRect());
      return { n: bs.length, minW: Math.round(Math.min(...bs.map(r => r.width))), right: Math.round(Math.max(...bs.map(r => r.right))), vw: innerWidth,
        sw: document.documentElement.scrollWidth, oneRow: new Set(bs.map(r => Math.round(r.top))).size === 1 }; })()`);
    check("phone: Claude, GPT and Free sit in one row and fit the screen", ph.n === 3 && ph.oneRow && ph.right <= ph.vw && ph.sw <= ph.vw && ph.minW > 90, ph);
    await shot("phone-pick-your-ai");
  } finally {
    try { await page.send("Fetch.disable"); } catch { }
    srv.close();
  }
}
