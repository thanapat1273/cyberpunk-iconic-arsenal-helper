// Minimal browser driver for Iconic Arsenal page tests.
// Talks to Chrome (or Edge) over the DevTools protocol. No npm packages: needs Node 22+ (global WebSocket and fetch).
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";

const BROWSERS = [process.env.IA_BROWSER,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe"];
export const PAGE_FILE = path.resolve(import.meta.dirname, "../../index.html");
export const PAGE_URL = pathToFileURL(PAGE_FILE).href;
export const SAVES_DIR = path.join(os.homedir(), "Saved Games", "CD Projekt Red", "Cyberpunk 2077");
const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function launch({ width = 1440, height = 900, dpr = 1, mobile = false, headless = true } = {}) {
  const exe = BROWSERS.find(p => p && fs.existsSync(p));
  if (!exe) throw new Error("No Chrome or Edge found (set IA_BROWSER)");
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), "ia-e2e-"));
  const args = [`--user-data-dir=${prof}`, "--remote-debugging-port=0", "--no-first-run", "--no-default-browser-check",
    "--disable-extensions", "--disable-sync", "--mute-audio", "--hide-scrollbars",
    "--use-angle=swiftshader", "--enable-unsafe-swiftshader",            // software WebGL, same result on any machine
    `--window-size=${width},${height}`, "about:blank"];
  if (headless) args.unshift("--headless=new");
  const proc = spawn(exe, args, { stdio: "ignore" });
  const portFile = path.join(prof, "DevToolsActivePort");
  let port = 0;
  for (let i = 0; i < 300 && !port; i++) {
    try { port = parseInt(fs.readFileSync(portFile, "utf8").split("\n")[0], 10) || 0; } catch { }
    if (!port) await sleep(50);
  }
  if (!port) { proc.kill(); throw new Error("Browser did not open a DevTools port"); }
  let tgt;
  for (let i = 0; i < 50 && !tgt; i++) {
    try { tgt = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === "page"); } catch { }
    if (!tgt) await sleep(100);
  }
  const page = new Page(tgt.webSocketDebuggerUrl, proc, prof, exe);
  await page.connect();
  await page.viewport({ width, height, dpr, mobile });
  return page;
}

export class Page {
  constructor(ws, proc, prof, exe) { Object.assign(this, { wsUrl: ws, proc, prof, exe, id: 0, wait: new Map(), on: new Map(), console: [], errors: [] }); }
  connect() {
    return new Promise((res, rej) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.onopen = async () => {
        await this.send("Page.enable"); await this.send("Runtime.enable"); await this.send("DOM.enable");
        res();
      };
      this.ws.onerror = e => rej(new Error("DevTools socket error"));
      this.ws.onmessage = ev => {
        const m = JSON.parse(ev.data);
        if (m.id && this.wait.has(m.id)) {
          const { res, rej, method } = this.wait.get(m.id); this.wait.delete(m.id);
          m.error ? rej(new Error(`${method}: ${m.error.message}`)) : res(m.result);
        } else if (m.method) {
          if (m.method === "Runtime.consoleAPICalled") {
            const text = m.params.args.map(a => a.value ?? a.description ?? "").join(" ");
            this.console.push(`${m.params.type}: ${text}`);
            if (m.params.type === "error") this.errors.push(text);
          }
          if (m.method === "Runtime.exceptionThrown") {
            const d = m.params.exceptionDetails;
            this.errors.push((d.exception && d.exception.description) || d.text);
          }
          (this.on.get(m.method) || []).forEach(f => f(m.params));
        }
      };
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((res, rej) => { this.wait.set(id, { res, rej, method }); this.ws.send(JSON.stringify({ id, method, params })); });
  }
  once(event, ms = 30000) {
    return new Promise((res, rej) => {
      const t = setTimeout(() => rej(new Error("Timed out waiting for " + event)), ms);
      const list = this.on.get(event) || []; this.on.set(event, list);
      const f = p => { clearTimeout(t); list.splice(list.indexOf(f), 1); res(p); };
      list.push(f);
    });
  }
  async viewport({ width, height, dpr = 1, mobile = false }) {
    this.size = { width, height, dpr, mobile };
    await this.send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: dpr, mobile });
    if (mobile) await this.send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
  }
  /** Open the page (index.html by default) and wait until it has rendered its cards. */
  async goto(url = PAGE_URL) {
    const loaded = this.once("Page.loadEventFired", 60000);
    await this.send("Page.navigate", { url });
    await loaded;
    await this.waitFor(`document.querySelector("#count") && document.querySelector("#count").textContent.includes(" of ")`, 30000);
    await this.frames();
  }
  /** Run JS in the page and return the value. Top-level page variables (MV, S, WEAPONS, MAP) are reachable. */
  async eval(expression) {
    const r = await this.send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true, userGesture: true });
    if (r.exceptionDetails) throw new Error("Page JS error: " + ((r.exceptionDetails.exception && r.exceptionDetails.exception.description) || r.exceptionDetails.text));
    return r.result.value;
  }
  async waitFor(expression, ms = 10000) {
    const end = Date.now() + ms;
    for (; ;) {
      if (await this.eval(`!!(${expression})`)) return true;
      if (Date.now() > end) throw new Error("Timed out waiting for: " + expression);
      await sleep(100);
    }
  }
  /** Let the page draw: two animation frames plus a short pause. */
  async frames(ms = 150) { await this.eval(`new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))`); await sleep(ms); }
  /** Centre of the first visible element matching the selector (optionally containing text), scrolled into view. */
  async box(selector, text) {
    const b = await this.eval(`(() => {
      const els = [...document.querySelectorAll(${JSON.stringify(selector)})].filter(e => e.offsetParent !== null || getComputedStyle(e).position === "fixed")
        .filter(e => ${JSON.stringify(text ?? null)} === null || e.textContent.toLowerCase().includes(${JSON.stringify((text ?? "").toLowerCase())}));
      const e = els[0]; if (!e) return null;
      e.scrollIntoView({block: "center", inline: "center", behavior: "instant"});
      const r = e.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height};
    })()`);
    if (!b) throw new Error(`No visible element: ${selector}${text ? ` containing "${text}"` : ""}`);
    return b;
  }
  /** Real mouse click (mouse move, press, release) on an element or a point. */
  async click(selectorOrPoint, text) {
    const p = typeof selectorOrPoint === "string" ? await this.box(selectorOrPoint, text) : selectorOrPoint;
    await this.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: p.x, y: p.y });
    await this.send("Input.dispatchMouseEvent", { type: "mousePressed", x: p.x, y: p.y, button: "left", clickCount: 1 });
    await this.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: p.x, y: p.y, button: "left", clickCount: 1 });
    await this.frames();
    return p;
  }
  /** Click a button inside the card whose title is exactly `name` (e.g. "[data-map]" = Show on map). */
  async clickInCard(name, buttonSelector = "[data-map]") {
    const ok = await this.eval(`(() => {
      document.querySelectorAll("[data-e2e]").forEach(e => e.removeAttribute("data-e2e"));
      const c = [...document.querySelectorAll("#cards .card")].find(c => c.querySelector("h3").textContent.trim() === ${JSON.stringify(name)});
      const b = c && c.querySelector(${JSON.stringify(buttonSelector)}); if (!b) return false; b.setAttribute("data-e2e", "1"); return true;
    })()`);
    if (!ok) throw new Error(`No card titled "${name}" with ${buttonSelector} (is it filtered out?)`);
    return this.click("[data-e2e]");
  }
  async wheel(x, y, deltaY) { await this.send("Input.dispatchMouseEvent", { type: "mouseWheel", x, y, deltaX: 0, deltaY }); await this.frames(); }
  async type(text) { await this.send("Input.insertText", { text }); await this.frames(50); }
  async key(key) {
    const codes = { Enter: 13, Escape: 27, Tab: 9, ArrowDown: 40, ArrowUp: 38 };
    for (const type of ["keyDown", "keyUp"])
      await this.send("Input.dispatchKeyEvent", { type, key, code: key, windowsVirtualKeyCode: codes[key] || 0, text: type === "keyDown" && key === "Enter" ? "\r" : undefined });
    await this.frames();
  }
  /** Put files into an <input type=file> and fire its change event (like picking them in the file dialog). */
  async setFiles(selector, files) {
    const { root } = await this.send("DOM.getDocument", { depth: 0 });
    const { nodeId } = await this.send("DOM.querySelector", { nodeId: root.nodeId, selector });
    await this.send("DOM.setFileInputFiles", { nodeId, files: files.map(f => path.resolve(f)) });
    await this.frames(300);
  }
  async scrollTo(y) { await this.eval(`window.scrollTo(0, ${y})`); await this.frames(); }
  /** Save a PNG of the viewport (or the whole page with full: true). */
  async shot(file, { full = false } = {}) {
    await this.frames();
    const opt = { format: "png" };
    if (full) {
      const h = await this.eval(`document.documentElement.scrollHeight`);
      opt.clip = { x: 0, y: 0, width: this.size.width, height: h, scale: 1 }; opt.captureBeyondViewport = true;
    }
    const { data } = await this.send("Page.captureScreenshot", opt);
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, Buffer.from(data, "base64"));
    return file;
  }
  /** What the map is showing right now: view, zoom, selection, popup, selected pin and whether it is in view and not covered. */
  mapState() {
    return this.eval(`(() => {
      const pop = document.querySelector("#mapPop"), sel = document.querySelector("#pins .pin.sel");
      const vr = document.querySelector("#mapView").getBoundingClientRect();
      const r = sel && sel.getBoundingClientRect(), pr = pop && !pop.hidden ? pop.getBoundingClientRect() : null;
      const cx = r && r.left + r.width / 2, cy = r && r.top + r.height / 2;
      const inView = !!r && cx >= vr.left && cx <= vr.right && cy >= vr.top && cy <= vr.bottom;
      const covered = !!(r && pr && cx >= pr.left && cx <= pr.right && cy >= pr.top && cy <= pr.bottom);
      const b = MV.base || {};
      return {
        view: MV.view, mapVisible: !document.querySelector("#mapWrap").hidden,
        renderer: b.gl ? (typeof WebGL2RenderingContext !== "undefined" && b.gl instanceof WebGL2RenderingContext ? "webgl2" : "webgl1") : (b.ctx ? "2d picture" : "none"),
        k: +MV.k.toFixed(2), sel: MV.sel, selName: MV.sel ? (WEAPONS.find(w => w.id === MV.sel) || {}).name : null, openSite: MV.open,
        popupOpen: !!pr, popupName: pr ? (pop.querySelector(".pw b") || {}).textContent : null,
        popupNote: pr ? ((pop.querySelector(".note") || {}).textContent || "") : null,
        popupChips: pr ? [...pop.querySelectorAll(".popnav .chip")].map(c => c.textContent + (c.getAttribute("aria-pressed") === "true" ? " [pressed]" : "")) : [],
        selectedPins: document.querySelectorAll("#pins .pin.sel").length,
        selectedPinLabel: sel ? sel.getAttribute("aria-label") : null,
        selectedPinInView: inView, selectedPinCoveredByPopup: covered,
        selectedPinSize: r ? Math.round(r.width) + "x" + Math.round(r.height) : null,
        dimmedPins: document.querySelector("#pins").classList.contains("has-sel") ? document.querySelectorAll("#pins .pin:not(.sel)").length : 0,
        fanPins: document.querySelectorAll("#pins .pin.fan").length,
        mapInWindow: vr.top < innerHeight && vr.bottom > 0, mapTop: Math.round(vr.top)
      };
    })()`);
  }
  async close() {
    try { await Promise.race([this.send("Browser.close"), sleep(2000)]); } catch { }   // the browser may exit before it replies
    try { this.ws.close(); } catch { }
    await sleep(500);
    try { this.proc.kill(); } catch { }
    for (let i = 0; i < 10; i++) { try { fs.rmSync(this.prof, { recursive: true, force: true }); break; } catch { await sleep(300); } }
  }
}

/** Newest save folders (by metadata file time). Returns paths to their metadata.9.json files. */
export function newestSaves(n = 3) {
  return fs.readdirSync(SAVES_DIR).map(d => path.join(SAVES_DIR, d, "metadata.9.json")).filter(f => fs.existsSync(f))
    .map(f => ({ f, t: fs.statSync(f).mtimeMs })).sort((a, b) => b.t - a.t).slice(0, n).map(x => x.f);
}
