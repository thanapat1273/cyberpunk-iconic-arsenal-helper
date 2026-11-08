# Re-implementation (in Python, reading JSON as data) of the repo's
# scripts/precompile-3dmap-data.js: builds the same "meshes" and "soup" tables.
# usage: python -I mapdata.py <rawDir> <out.json>
import json, sys, os

raw, out = sys.argv[1], sys.argv[2]
view = json.load(open(os.path.join(raw, '3dmap_view.json'), encoding='utf-8'))
soup = json.load(open(os.path.join(raw, '3dmap_triangle_soup.json'), encoding='utf-8'))


def T(o):
    return o.get('$type') if isinstance(o, dict) else None


def V(o):
    t = T(o)
    if t in ('CName', 'ResourcePath'):
        return o['$value']
    if t == 'FixedPoint':
        return o['Bits'] / (1 << 17)
    if t == 'Quaternion':
        return [o['i'], o['j'], o['k'], o['r']]
    if t == 'Vector3':
        return [o['X'], o['Y'], o['Z']]
    if t == 'Vector4':
        return [o['X'], o['Y'], o['Z'], o['W']]
    if t == 'WorldPosition':
        return [V(o['x']), V(o['y']), V(o['z'])]
    return o


def qrot(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    # t = 2 * cross(q.xyz, v)
    tx = 2 * (y * vz - z * vy)
    ty = 2 * (z * vx - x * vz)
    tz = 2 * (x * vy - y * vx)
    return [vx + w * tx + (y * tz - z * ty),
            vy + w * ty + (z * tx - x * tz),
            vz + w * tz + (x * ty - y * tx)]


def apply(v, tr):
    r = qrot(V(tr['Orientation']), v)
    p = V(tr['Position'])
    return [r[0] + p[0], r[1] + p[1], r[2] + p[2]]


supported = {'entMeshComponent', 'entTransformComponent', 'gameStaticTriggerAreaComponent'}
chunks = [c for c in view['compiledData']['Data']['Chunks'] if T(c) in supported]
byname = {V(c['name']): c for c in chunks}
res = {'soup': {}, 'meshes': {}}
for c in chunks:
    if T(c) != 'entMeshComponent':
        continue
    name = V(c['name'])
    pos = V(c['localTransform']['Position'])
    cur = c
    chain = []
    while cur.get('parentTransform'):
        bn = V(cur['parentTransform']['Data']['bindName'])
        parent = byname[bn]
        chain.append(bn)
        pos = apply(pos, parent['localTransform'])
        cur = parent
    depot = V(c['mesh']['DepotPath'])
    ori = V(c['localTransform']['Orientation'])
    vs = V(c['visualScale'])
    if depot.endswith('3dmap_triangle_soup.mesh'):
        app = V(c['meshAppearance'])
        mi = [e for e in soup['materialEntries'] if V(e['name']) == app][0]['index']
        mat = soup['localMaterialBuffer']['materials'][mi]

        def find(key):
            return [v for v in mat['values'] if key in v][0][key]
        res['soup'][name] = {
            'texture': V(find('WorldPosTex')['DepotPath']).split('\\')[-1],
            'position': pos, 'orientation': ori,
            'cubeSize': V(find('CubeSize')), 'transMin': V(find('TransMin')), 'transMax': V(find('TransMax')),
            'chain': chain, 'visualScale': vs,
        }
    else:
        if 'seethrou' in name:
            continue
        res['meshes'][name] = {'model': depot.split('\\')[-1], 'position': pos, 'orientation': ori,
                               'visualScale': vs, 'chain': chain}
json.dump(res, open(out, 'w'), indent=1)
for k, v in res['meshes'].items():
    print('MESH', k, v)
for k, v in res['soup'].items():
    print('SOUP', k, v)
