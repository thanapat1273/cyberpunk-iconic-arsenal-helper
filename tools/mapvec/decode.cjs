// Decode Draco meshes to raw binaries with Google's draco3d decoder.
// usage: node decode.cjs <toolsDir> <rawDir> <outDir> name1 name2 ...
const path = require('path');
const fs = require('fs');
const [toolsDir, rawDir, outDir, ...names] = process.argv.slice(2);
const draco3d = require(path.join(toolsDir, 'node_modules', 'draco3d'));

(async () => {
  const dm = await draco3d.createDecoderModule({});
  fs.mkdirSync(outDir, { recursive: true });
  const summary = {};
  for (const name of names) {
    const buf = fs.readFileSync(path.join(rawDir, name + '.drc'));
    const decoder = new dm.Decoder();
    const db = new dm.DecoderBuffer();
    db.Init(new Int8Array(buf.buffer, buf.byteOffset, buf.byteLength), buf.byteLength);
    const gtype = decoder.GetEncodedGeometryType(db);
    if (gtype !== dm.TRIANGULAR_MESH) throw new Error(name + ': not a triangular mesh ' + gtype);
    const mesh = new dm.Mesh();
    const st = decoder.DecodeBufferToMesh(db, mesh);
    if (!st.ok()) throw new Error(name + ': ' + st.error_msg());
    const nv = mesh.num_points(), nf = mesh.num_faces();
    const info = { verts: nv, faces: nf, attrs: [] };
    const nattr = mesh.num_attributes();
    for (let a = 0; a < nattr; a++) {
      const attr = decoder.GetAttribute(mesh, a);
      const type = attr.attribute_type();
      const nc = attr.num_components();
      const typeName = { [dm.POSITION]: 'POSITION', [dm.NORMAL]: 'NORMAL', [dm.COLOR]: 'COLOR', [dm.TEX_COORD]: 'TEX_COORD', [dm.GENERIC]: 'GENERIC' }[type] || String(type);
      const n = nv * nc;
      const ptr = dm._malloc(n * 4);
      decoder.GetAttributeDataArrayForAllPoints(mesh, attr, dm.DT_FLOAT32, n * 4, ptr);
      const arr = new Float32Array(dm.HEAPF32.buffer, ptr, n).slice();
      dm._free(ptr);
      const fn = `${name}.${typeName.toLowerCase()}${a}.f32`;
      fs.writeFileSync(path.join(outDir, fn), Buffer.from(arr.buffer));
      const mins = [], maxs = [];
      for (let c = 0; c < nc; c++) { let lo = Infinity, hi = -Infinity; for (let i = c; i < n; i += nc) { const v = arr[i]; if (v < lo) lo = v; if (v > hi) hi = v; } mins.push(lo); maxs.push(hi); }
      info.attrs.push({ id: a, unique_id: attr.unique_id(), type: typeName, comps: nc, file: fn, min: mins, max: maxs });
    }
    const ni = nf * 3;
    const iptr = dm._malloc(ni * 4);
    decoder.GetTrianglesUInt32Array(mesh, ni * 4, iptr);
    const idx = new Uint32Array(dm.HEAPU32.buffer, iptr, ni).slice();
    dm._free(iptr);
    fs.writeFileSync(path.join(outDir, name + '.idx.u32'), Buffer.from(idx.buffer));
    info.idx = name + '.idx.u32';
    summary[name] = info;
    dm.destroy(mesh); dm.destroy(db); dm.destroy(decoder);
    console.log(name, JSON.stringify(info));
  }
  fs.writeFileSync(path.join(outDir, 'summary.json'), JSON.stringify(summary, null, 1));
})().catch(e => { console.error(e); process.exit(1); });
