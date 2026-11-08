"""Pull the world map's source files out of your own game install, into a mapvec work folder.

usage: python -I fromgame.py <workDir> [--game PATH] [--wk PATH] [--dotnet PATH]

The in-game world map (the 3D map) is built from these game files; this script needs WolvenKit 10 (CLI):
  base\\entities\\cameras\\3dmap\\3dmap_{terrain,water,roads,roads_borders,metro,cliffs}.mesh   map meshes
  base\\entities\\cameras\\3dmap\\3dmap_view.ent              where each mesh and district sits
  base\\entities\\cameras\\3dmap\\3dmap_triangle_soup.mesh    per-district materials (building box textures, bounds)
  base\\fx\\textures\\3dmap\\static\\<district>_data.xbm        building boxes, one texture per district

It writes:
  <work>/raw/<district>_data.dds, 3dmap_view.json, 3dmap_triangle_soup.json   (JSON = WolvenKit's RootChunk)
  <work>/decoded/summary.json + <mesh>.position0.f32 / .color0.f32 / .idx.u32   (all LOD_1 submeshes merged)
which is what mapdata.py, prep.py and buildings.py read (decode.cjs wrote the same layout from Draco files).
Game files are only read; nothing is written into the game folder.
"""
import argparse, glob, json, os, shutil, struct, subprocess, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('work')
ap.add_argument('--game', default=r'F:\SteamLibrary\steamapps\common\Cyberpunk 2077')
ap.add_argument('--wk', default=r'D:\Tools\WolvenKit-10.0.0-beta.2-nightly.2026-11-07\WolvenKit.CLI.exe')
ap.add_argument('--dotnet', default=r'D:\Tools\dotnet-10.0.14')
a = ap.parse_args()

MESHES = ['3dmap_terrain', '3dmap_water', '3dmap_roads', '3dmap_roads_borders', '3dmap_metro', '3dmap_cliffs']
ARC = os.path.join(a.game, 'archive', 'pc', 'content')
RAW, DEC, TMP = (os.path.join(a.work, d) for d in ('raw', 'decoded', '_wk'))
for d in (RAW, DEC, TMP):
    os.makedirs(d, exist_ok=True)
env = dict(os.environ, DOTNET_ROOT=a.dotnet, DOTNET_MULTILEVEL_LOOKUP='0')


def wk(*args):
    r = subprocess.run([a.wk, *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    bad = [l for l in out.splitlines() if 'Error' in l and 'Depot path' not in l]
    if r.returncode or bad:
        sys.exit('WolvenKit %s failed:\n%s' % (args[0], '\n'.join(bad) or out[-2000:]))


# 1. raw game files: the layout entity, the soup mesh and the district textures
for arc in ('basegame_1_engine', 'basegame_4_gamedata'):
    wk('unbundle', os.path.join(ARC, arc + '.archive'), '-o', os.path.join(TMP, 'unb'),
       '-r', r'3dmap.(3dmap_view[.]ent|3dmap_triangle_soup[.]mesh|static.[a-z0-9_]+_data[.]xbm)$')
cam = os.path.join(TMP, 'unb', 'base', 'entities', 'cameras', '3dmap')
tex = sorted(glob.glob(os.path.join(TMP, 'unb', 'base', 'fx', 'textures', '3dmap', 'static', '*_data.xbm')))

# 2. district textures -> DDS (16-bit RGBA, read by buildings.py)
wk('export', *tex, '-o', RAW, '--uext', 'dds', '-gp', a.game)

# 3. layout entity and soup mesh -> JSON
js = os.path.join(TMP, 'json'); os.makedirs(js, exist_ok=True)
for f in ('3dmap_view.ent', '3dmap_triangle_soup.mesh'):
    shutil.copy(os.path.join(cam, f), js)
wk('convert', 's', js)
for f, out in (('3dmap_view.ent.json', '3dmap_view.json'), ('3dmap_triangle_soup.mesh.json', '3dmap_triangle_soup.json')):
    root = json.load(open(os.path.join(js, f), encoding='utf-8'))['Data']['RootChunk']
    json.dump(root, open(os.path.join(RAW, out), 'w', encoding='utf-8'))

# 4. map meshes -> glTF (geometry only) -> flat binaries
glb = os.path.join(TMP, 'glb')
wk('uncook', os.path.join(ARC, 'basegame_1_engine.archive'), '-o', glb, '-gp', a.game,
   '-r', r'3dmap.(%s)[.]mesh$' % '|'.join(MESHES), '--mesh-export-type', 'MeshOnly',
   '--mesh-export-material-repo', os.path.join(glb, 'matrepo'))

DT = {5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def read_glb(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'glTF', path
    jl = struct.unpack_from('<I', b, 12)[0]
    J = json.loads(b[20:20 + jl])
    bl = struct.unpack_from('<I', b, 20 + jl)[0]
    B = b[28 + jl:28 + jl + bl]

    def acc(i):
        x = J['accessors'][i]; v = J['bufferViews'][x['bufferView']]
        dt = np.dtype(DT[x['componentType']]); n = NC[x['type']]
        stride = v.get('byteStride') or dt.itemsize * n
        arr = np.ndarray((x['count'], n), dt, B, v.get('byteOffset', 0) + x.get('byteOffset', 0), (stride, dt.itemsize)).copy()
        if x.get('normalized'):
            arr = arr.astype(np.float64) / np.iinfo(dt).max
        return arr
    return J, acc


summary = {}
for name in MESHES:
    J, acc = read_glb(glob.glob(os.path.join(glb, '**', name + '.glb'), recursive=True)[0])
    nodes = [n for n in J['nodes'] if 'mesh' in n]
    lod1 = [n for n in nodes if n.get('name', '').endswith('LOD_1')] or nodes
    P, C, I, base = [], [], [], 0
    for n in lod1:
        assert not any(k in n for k in ('matrix', 'translation', 'rotation', 'scale')), (name, n)
        for p in J['meshes'][n['mesh']]['primitives']:
            pos = acc(p['attributes']['POSITION']).astype(np.float32)
            col = acc(p['attributes']['COLOR_0'])[:, :3] if 'COLOR_0' in p['attributes'] else np.ones((len(pos), 3))
            idx = acc(p['indices']).reshape(-1, 3).astype(np.uint32)
            P.append(pos); C.append(col.astype(np.float32)); I.append(idx + base); base += len(pos)
    P, C, I = np.concatenate(P), np.concatenate(C), np.concatenate(I)
    P.tofile(os.path.join(DEC, name + '.position0.f32'))
    C.tofile(os.path.join(DEC, name + '.color0.f32'))
    I.tofile(os.path.join(DEC, name + '.idx.u32'))
    summary[name] = {'verts': len(P), 'faces': len(I), 'idx': name + '.idx.u32', 'submeshes': len(lod1),
                     'attrs': [{'type': 'POSITION', 'comps': 3, 'file': name + '.position0.f32',
                                'min': P.min(0).tolist(), 'max': P.max(0).tolist()},
                               {'type': 'COLOR', 'comps': 3, 'file': name + '.color0.f32'}]}
    print('%-20s %2d submeshes %7d verts %7d triangles' % (name, len(lod1), len(P), len(I)))
json.dump(summary, open(os.path.join(DEC, 'summary.json'), 'w'), indent=1)
print('textures:', ', '.join(os.path.basename(t)[:-4] for t in tex))
shutil.rmtree(TMP, ignore_errors=True)
