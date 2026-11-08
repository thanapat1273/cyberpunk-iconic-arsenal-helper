// Run one scenario: node tests/e2e/run.mjs tests/e2e/scenarios/<name>.mjs [results-folder]
// A scenario exports `meta` ({title, viewport}) and a default async function ({page, shot, check, note, state}).
// Writes numbered screenshots plus result.json into the results folder and prints a summary.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { launch } from "./driver.mjs";

const file = path.resolve(process.argv[2] || "");
if (!fs.existsSync(file)) { console.error("Usage: node run.mjs <scenario.mjs> [results-folder]"); process.exit(2); }
const name = path.basename(file, ".mjs");
const stamp = new Date().toISOString().slice(0, 16).replace(/[-:T]/g, "").replace(/^(\d{8})/, "$1_");
const out = path.resolve(process.argv[3] || path.join(import.meta.dirname, "..", "results", `${stamp}_${name}`));
fs.mkdirSync(out, { recursive: true });

const mod = await import(pathToFileURL(file).href);
const meta = mod.meta || {};
const result = { scenario: name, title: meta.title || name, viewport: meta.viewport || {}, started: new Date().toISOString(), steps: [], checks: [], notes: [], shots: [], states: [] };
let n = 0, page;
const shot = async (label, opt) => {
  const f = path.join(out, `${String(++n).padStart(2, "0")}_${label.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}.png`);
  await page.shot(f, opt); result.shots.push({ file: f, label }); console.log("shot  ", path.basename(f)); return f;
};
const check = (label, ok, detail) => { result.checks.push({ label, ok: !!ok, detail }); console.log(ok ? "PASS  " : "FAIL  ", label, detail !== undefined ? "-> " + JSON.stringify(detail) : ""); return !!ok; };
const note = (text) => { result.notes.push(text); console.log("note  ", text); };
const state = async (label) => { const s = await page.mapState(); result.states.push({ label, ...s }); return s; };

try {
  page = await launch(meta.viewport || {});
  result.browser = page.exe;
  await mod.default({ page, shot, check, note, state });
} catch (e) {
  result.crash = String(e && e.stack || e);
  console.log("CRASH ", result.crash);
  try { if (page) await shot("crash"); } catch { }
} finally {
  if (page) { result.consoleErrors = page.errors; result.console = page.console.slice(-40); await page.close(); }
  result.passed = !result.crash && result.checks.length > 0 && result.checks.every(c => c.ok) && !(result.consoleErrors || []).length;
  fs.writeFileSync(path.join(out, "result.json"), JSON.stringify(result, null, 2));
  console.log(`\n${result.passed ? "PASSED" : "FAILED"}: ${result.checks.filter(c => c.ok).length}/${result.checks.length} checks, ${(result.consoleErrors || []).length} console errors`);
  console.log("results:", out);
  process.exit(result.passed ? 0 : 1);
}
