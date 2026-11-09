// Renders the tab icon's PNG fallbacks from img/favicon.svg, in a background Chrome (same driver as the page tests):
//   img/favicon-32.png         browsers that don't take an SVG tab icon
//   img/apple-touch-icon.png   180 px, full-bleed on the icon's dark ground (iOS rounds the corners itself)
// Run: node tools/favicon.mjs   (then python -I build.py data, which embeds all three)
import fs from "node:fs";
import path from "node:path";
import { launch } from "../tests/e2e/driver.mjs";

const IMG = path.resolve(import.meta.dirname, "..", "img");
const svg = fs.readFileSync(path.join(IMG, "favicon.svg"), "utf8");
const page = await launch({ width: 400, height: 300 });
try {
  await page.goto();
  const render = (px, bleed) => page.eval(`new Promise((ok, bad) => {
    const im = new Image(); im.onerror = bad;
    im.onload = () => {
      const c = document.createElement("canvas"); c.width = c.height = ${px};
      const g = c.getContext("2d");
      if (${bleed}) { g.fillStyle = "#0b1014"; g.fillRect(0, 0, ${px}, ${px}); const m = ${px} * 0.09; g.drawImage(im, m, m, ${px} - 2 * m, ${px} - 2 * m); }
      else g.drawImage(im, 0, 0, ${px}, ${px});
      ok(c.toDataURL("image/png").split(",")[1]);
    };
    im.src = "data:image/svg+xml;base64," + ${JSON.stringify(Buffer.from(svg).toString("base64"))};
  })`);
  for (const [name, px, bleed] of [["favicon-32.png", 32, false], ["apple-touch-icon.png", 180, true]]) {
    const buf = Buffer.from(await render(px, bleed), "base64");
    fs.writeFileSync(path.join(IMG, name), buf);
    console.log(name, buf.length, "bytes");
  }
} finally {
  await page.close();
}
