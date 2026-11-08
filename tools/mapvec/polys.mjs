// Stage 2: union each layer's triangle soup per tile (Clipper, integer grid),
// clean/simplify, re-triangulate (earcut), weld, write mapvec.json.
// usage: node polys.mjs <toolsDir> <mapvecDir> [configJson]
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const [toolsDir, root, cfgArg] = process.argv.slice(2);
const require = createRequire(path.join(toolsDir, 'package.json'));
const ClipperLib = require('clipper-lib');
const earcut = (await import(pathToFileURL(path.join(toolsDir, 'node_modules', 'earcut', 'src', 'earcut.js')).href)).default;

const SOUPS = path.join(root, 'soups');
const TILE = 2048;                       // grid units (~500 m)
const NT = Math.ceil(65536 / TILE);

const LAYERS = JSON.parse(fs.readFileSync(cfgArg, 'utf8'));

function readSoup(name) {
  const b = fs.readFileSync(path.join(SOUPS, `soup_${name}.i32`));
  return new Int32Array(b.buffer, b.byteOffset, b.byteLength / 4);
}

// bucket triangles (CCW-normalised Clipper paths) into tiles by bbox
function bucket(soup) {
  const tiles = new Map();
  for (let t = 0; t < soup.length; t += 6) {
    let x0 = soup[t], y0 = soup[t + 1], x1 = soup[t + 2], y1 = soup[t + 3], x2 = soup[t + 4], y2 = soup[t + 5];
    const cr = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0);
    if (cr === 0) continue;
    const tri = cr > 0
      ? [{ X: x0, Y: y0 }, { X: x1, Y: y1 }, { X: x2, Y: y2 }]
      : [{ X: x0, Y: y0 }, { X: x2, Y: y2 }, { X: x1, Y: y1 }];
    const tx0 = Math.floor(Math.min(x0, x1, x2) / TILE), tx1 = Math.floor(Math.max(x0, x1, x2) / TILE);
    const ty0 = Math.floor(Math.min(y0, y1, y2) / TILE), ty1 = Math.floor(Math.max(y0, y1, y2) / TILE);
    for (let ty = ty0; ty <= ty1; ty++) for (let tx = tx0; tx <= tx1; tx++) {
      const k = ty * NT + tx;
      let a = tiles.get(k); if (!a) tiles.set(k, (a = []));
      a.push(tri);
    }
  }
  return tiles;
}

function tileRect(k) {
  const tx = k % NT, ty = Math.floor(k / NT);
  const x0 = tx * TILE, y0 = ty * TILE, x1 = Math.min(x0 + TILE, 65535), y1 = Math.min(y0 + TILE, 65535);
  return [[{ X: x0, Y: y0 }, { X: x1, Y: y0 }, { X: x1, Y: y1 }, { X: x0, Y: y1 }]];
}

const NZ = ClipperLib.PolyFillType.pftNonZero;
function clip(subject, clipPaths, type = ClipperLib.ClipType.ctIntersection) {
  const c = new ClipperLib.Clipper();
  c.AddPaths(subject, ClipperLib.PolyType.ptSubject, true);
  c.AddPaths(clipPaths, ClipperLib.PolyType.ptClip, true);
  const out = new ClipperLib.Paths();
  c.Execute(type, out, NZ, NZ);
  return out;
}

function offset(paths, d) {
  const co = new ClipperLib.ClipperOffset(2, 0.25);
  co.AddPaths(paths, ClipperLib.JoinType.jtMiter, ClipperLib.EndType.etClosedPolygon);
  const out = new ClipperLib.Paths();
  co.Execute(out, d);
  return out;
}

// Ramer-Douglas-Peucker on a closed ring (keeps ring closed, never < 3 pts).
// Vertices lying on the tile border are always kept so neighbouring tiles still meet.
function rdp(ring, eps, rect) {
  const n = ring.length;
  if (n <= 4 || eps <= 0) return ring;
  const [bx0, by0, bx1, by1] = rect;
  const keep = new Uint8Array(n);
  let far = 0, fd = -1;
  for (let i = 0; i < n; i++) {
    const p = ring[i];
    if (p.X === bx0 || p.X === bx1 || p.Y === by0 || p.Y === by1) keep[i] = 1;
    const dx = p.X - ring[0].X, dy = p.Y - ring[0].Y, d = dx * dx + dy * dy;
    if (d > fd) { fd = d; far = i; }
  }
  keep[0] = keep[far] = 1;
  const anchors = [];
  for (let i = 0; i < n; i++) if (keep[i]) anchors.push(i);
  const stack = [];
  for (let a = 0; a < anchors.length; a++) stack.push([anchors[a], a + 1 < anchors.length ? anchors[a + 1] : n + anchors[0]]);
  const e2 = eps * eps;
  while (stack.length) {
    const [a, b] = stack.pop();
    const A = ring[a % n], Bp = ring[b % n];
    const dx = Bp.X - A.X, dy = Bp.Y - A.Y, L2 = dx * dx + dy * dy;
    let best = -1, bd = e2;
    for (let i = a + 1; i < b; i++) {
      const P = ring[i % n];
      let d;
      if (L2 === 0) { const ex = P.X - A.X, ey = P.Y - A.Y; d = ex * ex + ey * ey; }
      else { const cr = dx * (P.Y - A.Y) - dy * (P.X - A.X); d = cr * cr / L2; }
      if (d > bd) { bd = d; best = i; }
    }
    if (best >= 0) { keep[best % n] = 1; stack.push([a, best], [best, b]); }
  }
  const out = [];
  for (let i = 0; i < n; i++) if (keep[i]) out.push(ring[i]);
  return out.length >= 3 ? out : ring;
}

function polyTree(paths) {
  const c = new ClipperLib.Clipper();
  c.StrictlySimple = true;
  c.AddPaths(paths, ClipperLib.PolyType.ptSubject, true);
  const tree = new ClipperLib.PolyTree();
  c.Execute(ClipperLib.ClipType.ctUnion, tree, NZ, NZ);
  return tree;
}

function triangulateTree(tree, emit) {
  const visitOuter = (node) => {
    const rings = [node.Contour(), ...node.Childs().map((h) => h.Contour())];
    const flat = [], holes = [];
    for (let r = 0; r < rings.length; r++) {
      if (r > 0) holes.push(flat.length / 2);
      for (const p of rings[r]) flat.push(p.X, p.Y);
    }
    const tri = earcut(flat, holes, 2);
    emit(flat, tri);
    for (const h of node.Childs()) for (const o of h.Childs()) visitOuter(o);
  };
  for (const o of tree.Childs()) visitOuter(o);
}

function buildLayer(L) {
  const t0 = Date.now();
  const verts = [], vmap = new Map(), idx = [];
  const addV = (x, y) => {
    const k = x * 65536 + y;
    let i = vmap.get(k);
    if (i === undefined) { i = verts.length / 2; verts.push(x, y); vmap.set(k, i); }
    return i;
  };
  const emit = (flat, tri) => {
    for (let t = 0; t < tri.length; t += 3) {
      const a = tri[t], b = tri[t + 1], c = tri[t + 2];
      const ax = flat[2 * a], ay = flat[2 * a + 1], bx = flat[2 * b], by = flat[2 * b + 1], cx = flat[2 * c], cy = flat[2 * c + 1];
      const cr = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
      if (cr === 0) continue;
      const ia = addV(ax, ay), ib = addV(bx, by), ic = addV(cx, cy);
      if (cr > 0) idx.push(ia, ib, ic); else idx.push(ia, ic, ib);   // all CCW (x east, y north)
    }
  };
  if (L.raw) {   // pass-through (e.g. the terrain square): no union, no tiling
    const s = readSoup(L.src);
    for (let t = 0; t < s.length; t += 6) emit(Array.from(s.subarray(t, t + 6)), [0, 1, 2]);
    return { pos: Uint16Array.from(verts), ind: Uint32Array.from(idx) };
  }
  const subj = bucket(readSoup(L.src));
  const clipT = L.clipWith ? bucket(readSoup(L.clipWith)) : null;
  let rings = 0;
  for (const [k, tris] of subj) {
    const rect = tileRect(k);
    let mask = rect;
    if (clipT) {
      const w = clipT.get(k);
      if (!w) continue;
      mask = clip(w, rect);
      if (!mask.length) continue;
    }
    let paths = clip(tris, mask);
    if (!paths.length) continue;
    // morphological closing / opening (grid units): fills notches & gaps < 2*close,
    // removes slivers thinner than 2*open; re-clipped to the tile afterwards
    if (L.close) paths = clip(offset(offset(paths, L.close), -L.close), mask);
    if (L.open) paths = clip(offset(offset(paths, -L.open), L.open), mask);
    if (!paths.length) continue;
    if (L.clean) paths = ClipperLib.Clipper.CleanPolygons(paths, L.clean);
    if (L.rdp) {
      const r0 = rect[0][0], r2 = rect[0][2];
      paths = paths.map((r) => rdp(r, L.rdp, [r0.X, r0.Y, r2.X, r2.Y]));
    }
    if (L.minArea) paths = paths.filter((r) => Math.abs(ClipperLib.Clipper.Area(r)) >= L.minArea);
    paths = paths.filter((r) => r.length >= 3);
    rings += paths.length;
    triangulateTree(polyTree(paths), emit);
  }
  const pos = Uint16Array.from(verts);
  const ind = Uint32Array.from(idx);
  console.log(`${L.id}: tiles ${subj.size}, rings ${rings}, verts ${pos.length / 2}, tris ${ind.length / 3}, ${Date.now() - t0} ms`);
  return { pos, ind };
}

function b64LE(typed) {
  const bytes = Buffer.alloc(typed.length * typed.BYTES_PER_ELEMENT);
  if (typed instanceof Uint16Array) typed.forEach((v, i) => bytes.writeUInt16LE(v, 2 * i));
  else typed.forEach((v, i) => bytes.writeUInt32LE(v, 4 * i));
  return bytes.toString('base64');
}

const out = { frame: 'world metres, X east, Y north', quant: { min: -8000, span: 16000, max: 65535 }, layers: [] };
const stats = [];
LAYERS.forEach((L, order) => {
  const { pos, ind } = buildLayer(L);
  const layer = { id: L.id, color: L.color, alpha: L.alpha, order, verts: pos.length / 2, tris: ind.length / 3, pos: b64LE(pos), idx: b64LE(ind) };
  if (L.outline) layer.outline = true;
  out.layers.push(layer);
  stats.push({ id: L.id, verts: layer.verts, tris: layer.tris, rawBytes: pos.byteLength + ind.byteLength, b64Bytes: layer.pos.length + layer.idx.length, color: L.color, alpha: L.alpha });
  // also keep binary for preview tooling
  fs.writeFileSync(path.join(SOUPS, `out_${L.id}.pos.u16`), Buffer.from(pos.buffer));
  fs.writeFileSync(path.join(SOUPS, `out_${L.id}.idx.u32`), Buffer.from(ind.buffer));
});
const target = path.join(root, 'mapvec.json');
fs.writeFileSync(target, JSON.stringify(out));
fs.writeFileSync(path.join(SOUPS, 'out_stats.json'), JSON.stringify({ size: fs.statSync(target).size, layers: stats }, null, 1));
console.table(stats);
console.log('mapvec.json bytes', fs.statSync(target).size);
