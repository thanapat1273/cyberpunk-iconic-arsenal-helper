// checks that triangles inside each layer do not overlap: sum(tri area) vs area(union of tris)
const fs = require('fs'), path = require('path');
const [tools, file] = process.argv.slice(2);
const ClipperLib = require(path.join(tools, 'node_modules', 'clipper-lib'));
const j = JSON.parse(fs.readFileSync(file, 'utf8'));
for (const L of j.layers) {
  const p = Buffer.from(L.pos, 'base64'), i = Buffer.from(L.idx, 'base64');
  const pos = new Uint16Array(p.buffer, p.byteOffset, p.length / 2), idx = new Uint32Array(i.buffer, i.byteOffset, i.length / 4);
  const paths = []; let sum = 0;
  for (let t = 0; t < idx.length; t += 3) {
    const tri = [idx[t], idx[t + 1], idx[t + 2]].map((v) => ({ X: pos[2 * v], Y: pos[2 * v + 1] }));
    sum += Math.abs(ClipperLib.Clipper.Area(tri)); paths.push(tri);
  }
  const c = new ClipperLib.Clipper(); c.AddPaths(paths, ClipperLib.PolyType.ptSubject, true);
  const out = new ClipperLib.Paths(); c.Execute(ClipperLib.ClipType.ctUnion, out, ClipperLib.PolyFillType.pftNonZero, ClipperLib.PolyFillType.pftNonZero);
  let ua = 0; for (const r of out) ua += ClipperLib.Clipper.Area(r);
  const m2 = (16000 / 65535) ** 2;
  console.log(L.id.padEnd(15), 'sum tri area %s m2, union %s m2, overlap %s%%'.replace(/%s/g, () => ''), (sum * m2).toFixed(0), (ua * m2).toFixed(0), (100 * (sum - ua) / ua).toFixed(4));
}
