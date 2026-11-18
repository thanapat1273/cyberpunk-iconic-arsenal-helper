// Scenario s11: the chat on the visitor's own AI. Serves index.html over http (OpenRouter's sign-in needs a web
// address, not a file) and stands in for openrouter.ai with DevTools request interception, so nothing leaves the machine.
// Also stands in for api.openai.com and api.anthropic.com for the own-API-key option.
// Covers: the connect bar (Connect OpenRouter beside the covered own-key option), the "How to connect?" guide, the AI
// menu, connecting OpenRouter (same-tab sign-in, PKCE), a streamed answer with the trimmed prompt, the free-limit and
// expired-key errors, the sign-in window hand-over, disconnecting; then "I know what I'm doing", pasting an OpenAI key
// (memory only), a rejected key, an Anthropic key with its own headers, Forget key; and the bar and guide on a phone.
import http from "node:http";
import fs from "node:fs";
import crypto from "node:crypto";
import { PAGE_FILE } from "../driver.mjs";

export const meta = { title: "Chat: the AI box (Connect OpenRouter, free), the guide, and your own API key under a cover", viewport: { width: 1440, height: 900 } };

const T = ["text"], price = (i, o) => ({ prompt: String(i / 1e6), completion: String(o / 1e6) });
const MODELS = [
  { id: "google/gemma-4-31b-it:free", name: "Google: Gemma 4 31B (free)", created: 2, context_length: 262144, pricing: price(0, 0), architecture: { input_modalities: ["text", "image"], output_modalities: T } },
  { id: "liquid/tiny:free", name: "Liquid: Tiny (free)", created: 3, context_length: 16000, pricing: price(0, 0), architecture: { input_modalities: T, output_modalities: T } },
  { id: "anthropic/claude-sonnet-5.5", name: "Anthropic: Claude Sonnet 5.5", created: 5, context_length: 1000000, pricing: price(2, 10), architecture: { input_modalities: T, output_modalities: T } },
  { id: "anthropic/claude-haiku-5.5", name: "Anthropic: Claude Haiku 5.5", created: 7, context_length: 1000000, pricing: price(0.1, 0.5), architecture: { input_modalities: T, output_modalities: T } },
  { id: "google/gemini-nano-banana-2.1", name: "Google: Nano Banana 2.1", created: 6, context_length: 32000, pricing: price(1, 1), architecture: { input_modalities: T, output_modalities: ["image", "text"] } },
  { id: "openai/gpt-6.1-terra", name: "OpenAI: GPT-6.1 Terra", created: 4, context_length: 400000, pricing: price(1, 5), architecture: { input_modalities: T, output_modalities: T } },
  { id: "openai/gpt-6.1-terra-pro", name: "OpenAI: GPT-6.1 Terra Pro", created: 8, context_length: 400000, pricing: price(0.01, 0.01), architecture: { input_modalities: T, output_modalities: T } },
  { id: "openai/gpt-5-nano", name: "OpenAI: GPT-5 Nano", created: 1, context_length: 400000, pricing: price(0.05, 0.4), architecture: { input_modalities: T, output_modalities: T } },
];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const b64url = buf => buf.toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

export default async function ({ page, shot, check, note }) {
  const html = fs.readFileSync(PAGE_FILE);
  // modded fork: index.html may load local/mods-local.js (the mods' own icons and texts); serve it, or an empty script
  const localJs = PAGE_FILE.replace(/index\.html$/, "local/mods-local.js");
  const srv = http.createServer((req, res) => {
    if (/\/local\/mods-local\.js/.test(req.url)) { res.writeHead(200, { "Content-Type": "text/javascript; charset=utf-8" }); return res.end(fs.existsSync(localJs) ? fs.readFileSync(localJs) : ""); }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); res.end(html);
  });
  await new Promise(r => srv.listen(0, "127.0.0.1", r));
  const ORIGIN = `http://127.0.0.1:${srv.address().port}`;

  // ---- stand-in for openrouter.ai ----
  const seen = { auth: null, keys: [], chats: [], keyChats: [], preflights: 0 };
  let chatMode = "ok", keyMode = "ok", satori = "";
  const CORS = [{ name: "Access-Control-Allow-Origin", value: "*" }, { name: "Access-Control-Allow-Methods", value: "GET,POST,OPTIONS" },
    { name: "Access-Control-Allow-Headers", value: "Authorization,Content-Type,X-Title,HTTP-Referer,X-OpenRouter-Title,X-OpenRouter-App-Visibility,x-api-key,anthropic-version,anthropic-dangerous-direct-browser-access" }];
  page.on.set("Fetch.requestPaused", [async ev => {
    const { requestId, request } = ev, u = new URL(request.url);
    const reply = (status, body, type = "application/json", extra = []) => page.send("Fetch.fulfillRequest", {
      requestId, responseCode: status, responseHeaders: [{ name: "Content-Type", value: type }, ...CORS, ...extra], body: Buffer.from(body).toString("base64") });
    try {
      if (request.method === "OPTIONS") { seen.preflights++; return await reply(204, "", "text/plain"); }
      if (u.pathname === "/auth") {
        seen.auth = u;
        const back = new URL(u.searchParams.get("callback_url"));
        back.searchParams.set("code", "TESTCODE"); back.searchParams.set("state", u.searchParams.get("state"));
        return await reply(302, "", "text/html", [{ name: "Location", value: back.href }]);
      }
      if (u.pathname === "/api/v1/auth/keys") { seen.keys.push(JSON.parse(request.postData || "{}")); return await reply(200, JSON.stringify({ key: "sk-or-v1-test" })); }
      if (u.pathname === "/api/v1/models") return await reply(200, JSON.stringify({ data: MODELS }));
      if (u.pathname === "/api/v1/chat/completions") {
        seen.chats.push({ headers: request.headers, body: JSON.parse(request.postData || "{}") });
        if (chatMode === "429") return await reply(429, JSON.stringify({ error: { code: 429, message: "Rate limit exceeded: free-models-per-day" } }));
        if (chatMode === "401") return await reply(401, JSON.stringify({ error: { code: 401, message: "User not found." } }));
        const chunk = c => "data: " + JSON.stringify({ id: "gen-1", choices: [{ index: 0, delta: { content: c } }] }) + "\n\n";
        const sse = ": OPENROUTER PROCESSING\n\n" + chunk("<think>checking the list</think>") + chunk("**Satori** is a katana you get during ")
          + chunk("Main Job: Play It Safe, in Arasaka's waterfront warehouse.\n") + chunk(`SHOW: ${satori}`)
          + "data: " + JSON.stringify({ id: "gen-1", choices: [{ index: 0, delta: { content: "" }, finish_reason: "stop" }], usage: { total_tokens: 1 } }) + "\n\n"
          + "data: [DONE]\n\n";
        return await reply(200, sse, "text/event-stream");
      }
      // ---- stand-ins for the pasted-key providers ----
      if (u.pathname === "/v1/chat/completions" || u.pathname === "/v1/messages") {
        seen.keyChats.push({ host: u.host, headers: request.headers, body: JSON.parse(request.postData || "{}") });
        if (keyMode === "401") return await reply(401, JSON.stringify({ error: { type: "authentication_error", message: "Incorrect API key provided." } }));
        if (u.host === "api.anthropic.com") {
          const ev = (t, d) => `event: ${t}\ndata: ${JSON.stringify({ type: t, ...d })}\n\n`;
          const txt = c => ev("content_block_delta", { index: 0, delta: { type: "text_delta", text: c } });
          return await reply(200, ev("message_start", { message: { id: "msg_1" } }) + ev("content_block_start", { index: 0, content_block: { type: "text", text: "" } })
            + txt("**Satori** is a katana from Main Job: Play It Safe.\n") + txt(`SHOW: ${satori}`) + ev("content_block_stop", { index: 0 })
            + ev("message_delta", { delta: { stop_reason: "end_turn" } }) + ev("message_stop", {}), "text/event-stream");
        }
        const chunk = c => "data: " + JSON.stringify({ choices: [{ index: 0, delta: { content: c } }] }) + "\n\n";
        return await reply(200, chunk("**Satori** is a katana from Main Job: Play It Safe.\n") + chunk(`SHOW: ${satori}`) + "data: [DONE]\n\n", "text/event-stream");
      }
      return await reply(404, JSON.stringify({ error: { code: 404, message: "not in the test stand-in" } }));
    } catch (e) { note("interception error " + e.message); }
  }]);
  await page.send("Fetch.enable", { patterns: ["https://openrouter.ai/*", "https://api.openai.com/*", "https://api.anthropic.com/*"].map(urlPattern => ({ urlPattern })) });
  const hdr = (h, n) => h[Object.keys(h).find(k => k.toLowerCase() === n)];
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
    const box = await page.eval(`(() => { const b = $("#aiBox"), r = b.getBoundingClientRect(), cs = getComputedStyle(b);
      return { state: b.dataset.state, title: $("#aiTitle").textContent, sub: $("#aiSub").textContent, bg: cs.backgroundColor, w: Math.round(r.width), h: Math.round(r.height),
        panel: Math.round($("#chat").getBoundingClientRect().width) }; })()`);
    check("offline: a cyan box under the title says Connect OpenRouter (free) to use the chatbot", box.state === "off" && box.title === "Connect OpenRouter (free) to use the chatbot"
      && /no card/.test(box.sub) && box.bg === "rgb(83, 225, 230)" && box.w > box.panel - 40 && box.h >= 44, box);
    const bar = await page.eval(`({ shown: !$("#connectBar").hidden, text: $("#connectBar").textContent, guide: !!document.querySelector("#connectBar [data-orhelp]"),
      covered: !!document.querySelector("#connectBar [data-keycover]:not(.lifted) [data-keylift]"), keyBtnOff: document.querySelector("#connectBar [data-keyopen]").disabled,
      cover: document.querySelector("#connectBar .cover").innerText.replace(/\\s+/g, " ") })`);
    check("under it: How to connect? and the covered own-key option", bar.shown && bar.guide && bar.covered && bar.keyBtnOff === true, bar);
    check("the cover says what it opens: Use my own API key, I know what I'm doing", /use my own api key/i.test(bar.cover) && /I know what I'm doing/.test(bar.cover), bar.cover);
    await shot("chat-ai-box");

    // ---- the OpenRouter guide ----
    await page.click("#connectBar [data-orhelp]");
    await page.frames(300);
    const g = await page.eval(`({ open: $("#orHelp").open, svgs: document.querySelectorAll("#orHelp figure svg").length, marks: document.querySelectorAll("#orHelp figure circle").length,
      text: $("#orHelp").textContent, auth: $("#mockOrAuth").textContent })`);
    check("How to connect? opens the guide with three drawn pictures", g.open && g.svgs === 3 && g.marks >= 6, { open: g.open, svgs: g.svgs, marks: g.marks });
    check("guide walks through sign-in, the credit limit and Authorize", ["Connect OpenRouter (free)", "Sign up or sign in", "GitHub", "Credit limit", "Expiration", "orange box", "Authorize", "Disconnect"].every(t => g.text.includes(t)), g.text.slice(0, 160));
    check("the authorize picture matches OpenRouter's page and shows this site's own address", g.auth.includes(new URL(ORIGIN).host)
      && ["Iconic Arsenal requests access to your account", "Key label (optional)", "Expiration", "Reset limit every", "Deny", "Authorize"].every(t => g.auth.includes(t)), g.auth.slice(0, 300));
    await shot("guide-top");
    await page.eval(`$("#mockOrSignup").scrollIntoView({block: "center"})`); await page.frames(200);
    await shot("guide-sign-in");
    await page.eval(`$("#mockOrAuth").scrollIntoView({block: "center"})`); await page.frames(200);
    await shot("guide-authorize");
    await page.click("#orHelp [data-close]"); await page.frames(150);
    check("guide closes", !(await page.eval(`$("#orHelp").open`)));

    // ---- the AI menu ----
    await page.click("#askMode");
    await page.frames(200);
    const menu = await page.eval(`({
      open: !$("#askSetup").hidden, connect: !$("#orConnect").disabled, claudeSlot: $("#optClaude").hidden,
      keyBox: $("#keyBox").disabled, keyFields: [...document.querySelectorAll("#keyBox select,#keyBox input,#keyBox button")].map(e => e.matches(":disabled")),
      why: $("#optKey .why").textContent, providers: $("#keyProvider").options.length, covered: !$("#optKey [data-keycover]").classList.contains("lifted") })`);
    check("AI menu opens", menu.open);
    check("Connect OpenRouter is enabled on a web address", menu.connect);
    check("no Claude edition slot on the website (it can't be shared publicly)", menu.claudeSlot === true, menu.claudeSlot);
    check("own-key form is greyed out under its cover", menu.covered && menu.keyBox && menu.keyFields.length === 7 && menu.keyFields.every(Boolean), menu);
    check("own-key slot says the site owner doesn't recommend it", /site owner/.test(menu.why) && /isn't trustworthy enough/.test(menu.why) && /never saved/.test(menu.why), menu.why);
    check("own-key code is built (providers listed)", menu.providers === 4, menu.providers);
    await shot("ai-menu");
    check("the bar steps aside while the menu (with the same options) is open", await page.eval(`$("#connectBar").hidden`));
    await page.eval(`$("#optKey").scrollIntoView({block: "nearest"})`); await page.frames(200);
    await shot("ai-menu-key-cover");
    const forced = await page.eval(`(() => { $("#keyBox").disabled = false; $("#keyInput").value = "sk-test"; $("#keyUse").click();
      const r = {key: KEY.key, mode: ASK.mode}; $("#keyInput").value = ""; $("#keyBox").disabled = true; return r; })()`);
    check("own key can't be used with the form forced open while covered", forced.key === null && forced.mode === "local", forced);
    await page.click("#askMode");

    // ---- connect (same-tab sign-in: no popup allowed) ----
    await page.eval(`window.open = () => null`);
    await page.click("#aiMain");
    await settle(`location.search === "" && typeof ASK !== "undefined" && ASK.mode === "openrouter" && document.querySelector("#count") && $("#count").textContent.includes(" of ")`);
    await page.frames(300);
    const a = seen.auth, k = seen.keys[0] || {};
    check("sign-in went to openrouter.ai/auth", !!a);
    if (a) {
      check("callback is this page", a.searchParams.get("callback_url") === ORIGIN + "/", a.searchParams.get("callback_url"));
      check("PKCE S256 with a state", a.searchParams.get("code_challenge_method") === "S256" && /^t\./.test(a.searchParams.get("state") || ""), a.search);
      check("code challenge matches the verifier sent with the code", k.code === "TESTCODE" && k.code_challenge_method === "S256"
        && b64url(crypto.createHash("sha256").update(k.code_verifier || "").digest()) === a.searchParams.get("code_challenge"), { k: Object.keys(k) });
    }
    const after = await page.eval(`({ stored: localStorage.getItem("iconic-arsenal:or-key"), pkce: localStorage.getItem("iconic-arsenal:or-pkce"),
      chat: !$("#chat").hidden, bar: $("#connectBar").hidden, msg: ${lastBot}.textContent, state: $("#aiBox").dataset.state, mode: $("#aiBox").textContent })`);
    check("key stored in this browser", after.stored === JSON.stringify("sk-or-v1-test"));
    check("PKCE verifier cleaned up", after.pkce === null);
    check("chat reopens with a connected message", after.chat && /Connected to your OpenRouter account/.test(after.msg), after.msg);
    check("connected: the box turns green and says what answers", after.bar === true && after.state === "on" && /Free models/.test(after.mode) && /your OpenRouter account/.test(after.mode), after);
    await shot("connected");

    // ---- model menu ----
    await page.click("#askMode");
    await settle(`$("#orModel").options.length > 1`);
    const models = await page.eval(`({ value: $("#orModel").value, ids: [...$("#orModel").options].map(o => o.value),
      groups: [...$("#orModel").querySelectorAll("optgroup")].map(g => g.label), state: $("#orState").textContent })`);
    check("default model is OpenRouter's free router (the cheapest)", models.value === "openrouter/free", models.value);
    const claudeOrder = await page.eval(`[...$("#orModel").options].filter(o => o.value.startsWith("anthropic/")).map(o => o.textContent)`);
    check("paid models cheapest first, each with a price", claudeOrder.length === 2 && /Haiku/.test(claudeOrder[0]) && /Sonnet/.test(claudeOrder[1]) && claudeOrder.every(t => /¢ a question/.test(t)), claudeOrder);
    check("free and paid models listed, tiny-context and image models left out",
      models.ids.includes("google/gemma-4-31b-it:free") && models.ids.includes("anthropic/claude-sonnet-5.5") && !models.ids.includes("liquid/tiny:free") && !models.ids.includes("google/gemini-nano-banana-2.1"), models);
    check("shows Connected", /Connected/.test(models.state), models.state);
    await shot("model-menu");
    await page.click("#askMode");

    // ---- ask ----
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
    check("names the site to OpenRouter (attribution, kept out of public rankings)", hdr(c.headers, "http-referer") === "https://iconic-arsenal.pages.dev" && hdr(c.headers, "x-openrouter-app-visibility") === "hidden",
      { referer: hdr(c.headers, "http-referer"), visibility: hdr(c.headers, "x-openrouter-app-visibility") });
    check("streams from the chosen model", c.body.model === "openrouter/free" && c.body.stream === true, { model: c.body.model, stream: c.body.stream });
    check("system prompt first, then the question", sys.role === "system" && (c.body.messages || []).at(-1).content === "where do I get Satori?");
    check("prompt is trimmed to well under half", sizes.sent > 0 && sizes.sent < sizes.full * 0.5, sizes);
    check("Satori keeps its full line in the trimmed prompt", new RegExp("^" + satori + " \\| Satori \\|[^\\n]*\\|[^\\n]*\\|[^\\n]*\\|[^\\n]*\\|[^\\n]*\\|", "m").test(sys.content || ""));
    check("answer shown without the think block or SHOW line", /Satori is a katana/.test(ans) && !/checking the list|SHOW:/.test(ans), ans);
    await shot("answer");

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
    await page.eval(`window.dispatchEvent(new StorageEvent("storage", {key: "iconic-arsenal:or-key", newValue: JSON.stringify("sk-or-v1-popup")}))`);
    await page.frames(300);
    const pop = await page.eval(`({ mode: ASK.mode, key: OR.key, msg: ${lastBot}.textContent })`);
    check("sign-in window's key is picked up", pop.mode === "openrouter" && pop.key === "sk-or-v1-popup" && /Connected/.test(pop.msg), pop);

    // ---- disconnect ----
    await page.click("#askMode");
    await page.click("#orDisconnect");
    await page.frames(200);
    const off = await page.eval(`({ mode: ASK.mode, note: $("#orNote").textContent, connectShown: !$("#orOff").hidden })`);
    check("disconnect: offline again, says how to delete the key on OpenRouter", off.mode === "local" && off.connectShown && /Keys in your OpenRouter account/.test(off.note), off);
    await shot("disconnected");
    await page.click("#askMode");

    // ---- own API key: lift the cover, paste an OpenAI key, ask ----
    await page.click("#connectBar [data-keylift]");
    await settle(`$("#keyModel").options.length > 2 && /GPT-5 Nano/.test($("#keyModel").options[0].textContent)`);
    await page.frames(300);
    const lift = await page.eval(`({ lifted: document.querySelector("#connectBar [data-keycover]").classList.contains("lifted"), btnOff: document.querySelector("#connectBar [data-keyopen]").disabled,
      box: $("#keyBox").disabled, menuLifted: $("#optKey [data-keycover]").classList.contains("lifted"), menu: !$("#askSetup").hidden, view: $("#askSetup").dataset.view,
      orShown: !!$("#optOR").offsetParent, keyShown: !!$("#optKey").offsetParent, focus: document.activeElement === $("#keyInput") })`);
    check("one click on the cover lifts it and opens the key form on its own, ready to paste", lift.lifted && lift.btnOff === false && lift.box === false && lift.menuLifted
      && lift.menu && lift.view === "key" && !lift.orShown && lift.keyShown && lift.focus, lift);
    const form = await page.eval(`({ get: $("#keyGet").href, getText: $("#keyGet").textContent, model: $("#keyModel").value, first: $("#keyModel").options[0].textContent,
      opts: [...$("#keyModel").options].map(o => o.value), other: $("#keyOtherRow").hidden })`);
    check("model is a dropdown, cheapest first and picked (Pro builds left out), with a price and a Get a key link", /platform\.openai\.com/.test(form.get) && /Get an OpenAI key/.test(form.getText)
      && form.model === "gpt-5-nano" && /GPT-5 Nano · cheapest · <0\.1¢ a question/.test(form.first) && !form.opts.includes("gpt-6.1-terra-pro") && form.opts.at(-1) === "__other" && form.other, form);
    await shot("key-form");
    await page.type("sk-test-openai");
    await page.click("#keyUse");
    await page.frames(200);
    const using = await page.eval(`({ mode: ASK.mode, line: $("#aiBox").textContent, state: $("#aiBox").dataset.state, menu: !$("#askSetup").hidden, input: $("#keyInput").value, msg: ${lastBot}.textContent,
      saved: [localStorage, sessionStorage].some(st => Object.keys(st).some(k => String(st.getItem(k)).includes("sk-test-openai"))) })`);
    check("key in use: the box turns green with the model and the key; nothing saved in the browser", using.mode === "key" && using.state === "on" && /GPT-5 Nano/.test(using.line) && /your OpenAI key/.test(using.line)
      && !using.menu && !using.saved && using.input === "" && /stays in this tab only/.test(using.msg), using);
    await shot("key-in-use");
    await page.click("#askInput"); await page.type("where do I get Satori?"); await page.click("#askSend");
    await settle(`${lastBot}.querySelector('[data-goto="${satori}"]') && !ASK.busy`);
    const kc = seen.keyChats.at(-1) || { headers: {}, body: {} };
    check("asks OpenAI directly with the pasted key", kc.host === "api.openai.com" && hdr(kc.headers, "authorization") === "Bearer sk-test-openai" && kc.body.model === "gpt-5-nano"
      && kc.body.stream === true && (kc.body.messages || [])[0].role === "system", { host: kc.host, model: kc.body.model });
    await shot("key-answer");

    // ---- a rejected key is forgotten ----
    keyMode = "401";
    await page.click("#askInput"); await page.type("silenced pistols"); await page.click("#askSend");
    await settle(`!ASK.busy && /didn't accept that key/.test(${lastBot}.textContent)`);
    const bad = await page.eval(`({ mode: ASK.mode, key: KEY.key, text: ${lastBot}.querySelector(".note").textContent })`);
    check("rejected key: says so, forgets it, offline finder meanwhile", bad.mode === "local" && bad.key === null && /OpenAI didn't accept that key/.test(bad.text), bad);
    keyMode = "ok";

    // ---- an Anthropic key: its own headers and answer format ----
    await page.click("#askMode");
    await page.eval(`$("#keyProvider").value = "gemini"; $("#keyProvider").dispatchEvent(new Event("change"))`);
    const gem = await page.eval(`({ model: $("#keyModel").value, first: $("#keyModel").options[0].textContent })`);
    check("Gemini (not in the price list here): the built-in list, cheapest first: Gemini 2.5 Flash Lite", gem.model === "gemini-2.5-flash-lite" && /cheapest/.test(gem.first), gem);
    await page.eval(`$("#keyModel").value = "__other"; $("#keyModel").dispatchEvent(new Event("change"))`);
    check("Other model shows a name box", await page.eval(`!$("#keyOtherRow").hidden && document.activeElement === $("#keyModelOther")`));
    await page.eval(`$("#keyProvider").value = "anthropic"; $("#keyProvider").dispatchEvent(new Event("change"))`);
    const ant = await page.eval(`({ get: $("#keyGet").href, model: $("#keyModel").value, other: $("#keyOtherRow").hidden })`);
    check("Anthropic: its own key link, cheapest model (Haiku 5.5, in Anthropic's own naming)", /platform\.claude\.com/.test(ant.get) && ant.model === "claude-haiku-5-5" && ant.other, ant);
    await page.click("#keyInput"); await page.type("sk-ant-test"); await page.click("#keyUse");
    await page.click("#askInput"); await page.type("where do I get Satori?"); await page.click("#askSend");
    await settle(`${lastBot}.querySelector('[data-goto="${satori}"]') && !ASK.busy`);
    const ac = seen.keyChats.at(-1) || { headers: {}, body: {} };
    check("Anthropic key: x-api-key, the browser-access header, system prompt apart", ac.host === "api.anthropic.com" && hdr(ac.headers, "x-api-key") === "sk-ant-test"
      && hdr(ac.headers, "anthropic-dangerous-direct-browser-access") === "true" && typeof ac.body.system === "string" && (ac.body.messages || [])[0].role === "user" && ac.body.model === "claude-haiku-5-5",
      { host: ac.host, model: ac.body.model });
    const antAns = await page.eval(`${lastBot}.querySelector(".txt").textContent`);
    check("Anthropic's streamed answer shows", /Satori is a katana/.test(antAns), antAns);

    // ---- Forget key ----
    await page.click("#askMode");
    await page.click("#keyForget");
    await page.frames(200);
    const forgot = await page.eval(`({ mode: ASK.mode, key: KEY.key, state: $("#keyState").textContent, forgetShown: !$("#keyForget").hidden })`);
    check("Forget key: gone, back to the offline finder", forgot.mode === "local" && forgot.key === null && !forgot.state && !forgot.forgetShown, forgot);
    await page.eval(`$("#keyProvider").value = "openai"; $("#keyProvider").dispatchEvent(new Event("change")); $("#keyInput").value = "sk-test-2"; $("#keyUse").click()`);
    note(`stand-ins answered ${seen.preflights} CORS preflights, ${seen.chats.length} OpenRouter and ${seen.keyChats.length} own-key chat requests`);

    // ---- phone: reloading forgets the key and puts the cover back; the bar and the guide fit ----
    await page.viewport({ width: 390, height: 844, dpr: 2, mobile: true });
    await page.goto(ORIGIN + "/");
    await page.click("#askOpen");
    await settle(`ASK.mode !== "pending"`);
    await page.frames(200);
    const ph = await page.eval(`(() => { const a = $("#aiBox").getBoundingClientRect(), c = document.querySelector("#connectBar [data-keycover]").getBoundingClientRect(),
      l = document.querySelector("#connectBar [data-orhelp]").getBoundingClientRect(), sp = document.querySelector("#connectBar .cover>span");
      return { mode: ASK.mode, key: KEY.key, state: $("#aiBox").dataset.state, covered: !document.querySelector("#connectBar [data-keycover]").classList.contains("lifted"),
        boxRight: Math.round(a.right), right: Math.round(c.right), sameRow: Math.abs((l.top + l.bottom) / 2 - (c.top + c.bottom) / 2) < 12, vw: innerWidth, sw: document.documentElement.scrollWidth,
        label: sp.scrollWidth <= sp.clientWidth + 1 && sp.getBoundingClientRect().right <= c.right + 1 }; })()`);
    check("after a reload the key is gone and the cover is back", ph.mode === "local" && ph.key === null && ph.covered && ph.state === "off", ph);
    check("phone: the box, the guide link and the cover fit, cover label not cut", ph.boxRight <= ph.vw && ph.right <= ph.vw && ph.sw <= ph.vw && ph.sameRow && ph.label, ph);
    await shot("phone-connect-bar");
    await page.click("#connectBar [data-orhelp]");
    await page.frames(300);
    const pg = await page.eval(`(() => { const r = $("#orHelp").getBoundingClientRect(); return { open: $("#orHelp").open, w: Math.round(r.width), vw: innerWidth, sw: document.documentElement.scrollWidth }; })()`);
    check("phone: the guide fits the screen", pg.open && pg.w <= pg.vw && pg.sw <= pg.vw, pg);
    await shot("phone-guide");
  } finally {
    try { await page.send("Fetch.disable"); } catch { }
    srv.close();
  }
}
