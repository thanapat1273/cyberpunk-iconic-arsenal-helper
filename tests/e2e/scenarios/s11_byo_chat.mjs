// Scenario s11: the chat on the visitor's own AI. Serves index.html over http (OpenRouter's sign-in needs a web
// address, not a file) and stands in for openrouter.ai with DevTools request interception, so nothing leaves the machine.
// Covers: the AI menu, the switched-off own-key slot, connecting OpenRouter (same-tab sign-in, PKCE), a streamed answer
// with the trimmed prompt, the free-limit and expired-key errors, the sign-in window hand-over, and disconnecting.
import http from "node:http";
import fs from "node:fs";
import crypto from "node:crypto";
import { PAGE_FILE } from "../driver.mjs";

export const meta = { title: "Chat: connect your own OpenRouter, ask, errors; own-key slot switched off", viewport: { width: 1440, height: 900 } };

const MODELS = [
  { id: "google/gemma-4-31b-it:free", name: "Google: Gemma 4 31B (free)", created: 2, context_length: 262144, architecture: { input_modalities: ["text", "image"], output_modalities: ["text"] } },
  { id: "liquid/tiny:free", name: "Liquid: Tiny (free)", created: 3, context_length: 16000, architecture: { input_modalities: ["text"], output_modalities: ["text"] } },
  { id: "anthropic/claude-sonnet-5.5", name: "Anthropic: Claude Sonnet 5.5", created: 5, context_length: 1000000, architecture: { input_modalities: ["text"], output_modalities: ["text"] } },
  { id: "google/gemini-nano-banana-2.1", name: "Google: Nano Banana 2.1", created: 6, context_length: 32000, architecture: { input_modalities: ["text"], output_modalities: ["image", "text"] } },
  { id: "openai/gpt-6.1-terra", name: "OpenAI: GPT-6.1 Terra", created: 4, context_length: 400000, architecture: { input_modalities: ["text"], output_modalities: ["text"] } },
];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const b64url = buf => buf.toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

export default async function ({ page, shot, check, note }) {
  const html = fs.readFileSync(PAGE_FILE);
  const srv = http.createServer((req, res) => { res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); res.end(html); });
  await new Promise(r => srv.listen(0, "127.0.0.1", r));
  const ORIGIN = `http://127.0.0.1:${srv.address().port}`;

  // ---- stand-in for openrouter.ai ----
  const seen = { auth: null, keys: [], chats: [], preflights: 0 };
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
    const bar = await page.eval(`({ shown: !$("#connectBar").hidden, btn: !!document.querySelector("#connectBar [data-orconnect]"), text: $("#connectBar").textContent })`);
    check("Connect OpenRouter button right in the chat panel", bar.shown && bar.btn, bar);
    await shot("chat-connect-bar");

    // ---- the AI menu ----
    await page.click("#askMode");
    await page.frames(200);
    const menu = await page.eval(`({
      open: !$("#askSetup").hidden, connect: !$("#orConnect").disabled, claudeSlot: $("#optClaude").hidden,
      keyBox: $("#keyBox").disabled, keyFields: [...document.querySelectorAll("#keyBox select,#keyBox input,#keyBox button")].map(e => e.matches(":disabled")),
      why: $("#optKey .why").textContent, providers: $("#keyProvider").options.length })`);
    check("AI menu opens", menu.open);
    check("Connect OpenRouter is enabled on a web address", menu.connect);
    check("no Claude edition slot on the website (it can't be shared publicly)", menu.claudeSlot === true, menu.claudeSlot);
    check("own-key slot is switched off", menu.keyBox && menu.keyFields.length === 4 && menu.keyFields.every(Boolean), menu.keyFields);
    check("own-key slot says the site owner turned it off", /site owner/.test(menu.why) && /isn't trustworthy enough/.test(menu.why), menu.why);
    check("own-key code is built (providers listed)", menu.providers === 4, menu.providers);
    await shot("ai-menu");
    const forced = await page.eval(`(() => { $("#keyBox").disabled = false; $("#keyInput").value = "sk-test"; $("#keyUse").click();
      const r = {key: KEY.key, mode: ASK.mode}; $("#keyInput").value = ""; $("#keyBox").disabled = true; return r; })()`);
    check("own key can't be used even with the slot forced open", forced.key === null && forced.mode === "local", forced);

    // ---- connect (same-tab sign-in: no popup allowed) ----
    await page.eval(`window.open = () => null`);
    await page.click("#connectBar [data-orconnect]");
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
      chat: !$("#chat").hidden, bar: $("#connectBar").hidden, msg: ${lastBot}.textContent, mode: $("#askMode").textContent })`);
    check("key stored in this browser", after.stored === JSON.stringify("sk-or-v1-test"));
    check("PKCE verifier cleaned up", after.pkce === null);
    check("chat reopens with a connected message", after.chat && /Connected to your OpenRouter account/.test(after.msg), after.msg);
    check("connect bar goes away once connected", after.bar === true);
    note("mode line: " + after.mode);
    await shot("connected");

    // ---- model menu ----
    await page.click("#askMode");
    await settle(`$("#orModel").options.length > 1`);
    const models = await page.eval(`({ value: $("#orModel").value, ids: [...$("#orModel").options].map(o => o.value),
      groups: [...$("#orModel").querySelectorAll("optgroup")].map(g => g.label), state: $("#orState").textContent })`);
    check("default model is OpenRouter's free router", models.value === "openrouter/free", models.value);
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
    note(`stand-in answered ${seen.preflights} CORS preflights and ${seen.chats.length} chat requests`);
  } finally {
    try { await page.send("Fetch.disable"); } catch { }
    srv.close();
  }
}
