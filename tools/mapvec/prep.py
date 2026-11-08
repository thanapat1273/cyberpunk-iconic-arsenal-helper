"""Stage 1: decoded meshes / DDS boxes -> flat 2D triangle soups on the 16-bit grid.

Writes <out>/soup_<name>.i32  (int32 [x0,y0,x1,y1,x2,y2] per triangle, grid units)
and <out>/soups.json with counts. Stage 2 (polys.mjs) unions + re-triangulates.
usage: python -I prep.py <mapvecDir>
"""
import json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshlib as M
import buildings as B
import heightfield as HF

ROOT = sys.argv[1]
OUT = os.path.join(ROOT, 'soups')
os.makedirs(OUT, exist_ok=True)
QMIN, QSPAN, QMAX = -8000.0, 16000.0, 65535
WATER_Z = -3.0          # water_mesh: local y=-1, entity z=-2  (Transform2736)
MIN_RATIO = 0.05        # |projected area| / 3D area below this = vertical wall
MIN_AREA = 0.02         # m^2, projected
info = {}


def q(v):
    return np.clip(np.round((v - QMIN) / QSPAN * QMAX), 0, QMAX).astype(np.int64)


def flat_filter(w, idx):
    a, b, c = w[idx[:, 0]], w[idx[:, 1]], w[idx[:, 2]]
    cr = np.cross(b - a, c - a)
    A3 = 0.5 * np.linalg.norm(cr, axis=1)
    A2 = 0.5 * np.abs(cr[:, 2])
    keep = (A2 >= MIN_AREA) & (A2 >= MIN_RATIO * np.maximum(A3, 1e-12))
    return idx[keep], int((~keep).sum())


def write_soup(name, tris_xy, note=''):
    """tris_xy: (n,3,2) float world metres."""
    t = q(tris_xy.reshape(-1, 2)).reshape(-1, 3, 2)
    # drop triangles degenerate on the grid
    ax, ay = t[:, 1, 0] - t[:, 0, 0], t[:, 1, 1] - t[:, 0, 1]
    bx, by = t[:, 2, 0] - t[:, 0, 0], t[:, 2, 1] - t[:, 0, 1]
    cross = ax * by - ay * bx
    t = t[cross != 0]
    t.astype('<i4').tofile(os.path.join(OUT, 'soup_%s.i32' % name))
    info[name] = dict(tris=int(len(t)), note=note)
    print(name, len(t), note)


TOPZ = HF.build()
HIDE_TOL = 2.0   # m below the terrain / cliff / water surface = hidden from above


def hidden_mask(w, idx):
    z = w[:, 2] - HF.sample(TOPZ, w[:, :2])
    return (z[idx] < -HIDE_TOL).all(1)


def mesh_soup(name, mesh, select=None, hidden=None):
    """hidden: None = keep all; 'drop' = drop parts under terrain/water;
    '<layer>' = drop them here and write them to soup <layer>."""
    p, idx, ex = M.load(mesh)
    w = M.to_world(mesh, p)
    if select is not None:
        idx = idx[select(idx, ex)]
    n0 = len(idx)
    idx, dropped = flat_filter(w, idx)
    note = 'src tris %d, dropped vertical/tiny %d' % (n0, dropped)
    if hidden:
        hm = hidden_mask(w, idx)
        if hidden != 'drop':
            write_soup(hidden, w[idx[hm]][:, :, :2], 'parts of %s more than %.0f m under terrain/water (tunnels)' % (mesh, HIDE_TOL))
        note += ', hidden under terrain/water %d (%s)' % (hm.sum(), hidden)
        idx = idx[~hm]
    write_soup(name, w[idx][:, :, :2], note)
    return w, idx


# ---- terrain: whole 16 km square (top-down silhouette of terrain_mesh) ----
sq = np.array([[[-8000, -8000], [8000, -8000], [8000, 8000]],
               [[-8000, -8000], [8000, 8000], [-8000, 8000]]], dtype=float)
write_soup('terrain', sq, 'terrain_mesh covers the full square')

# ---- water: water_mesh  AND  (terrain clipped to Z <= WATER_Z) ----
pw, iw, _ = M.load('3dmap_water')
ww = M.to_world('3dmap_water', pw)
write_soup('water_mesh', ww[iw][:, :, :2], 'water plane z=%.1f' % ww[:, 2].mean())

pt, it, _ = M.load('3dmap_terrain')
wt = M.to_world('3dmap_terrain', pt)
it, _ = flat_filter(wt, it)
T = wt[it]                                   # (n,3,3)
below = T[:, :, 2] <= WATER_Z
nb = below.sum(1)
pieces = [T[nb == 3][:, :, :2]]


def lerp(a, b):
    t = (WATER_Z - a[2]) / (b[2] - a[2])
    return a[:2] + t * (b[:2] - a[:2])


extra = []
for tri, bl in zip(T[(nb == 1) | (nb == 2)], below[(nb == 1) | (nb == 2)]):
    # rotate so the polygon is walked in order, Sutherland-Hodgman keep Z<=WATER_Z
    poly = []
    for k in range(3):
        a, b = tri[k], tri[(k + 1) % 3]
        ia, ib = a[2] <= WATER_Z, b[2] <= WATER_Z
        if ia:
            poly.append(a[:2])
        if ia != ib:
            poly.append(lerp(a, b))
    for k in range(1, len(poly) - 1):
        extra.append([poly[0], poly[k], poly[k + 1]])
if extra:
    pieces.append(np.array(extra))
under = np.concatenate(pieces)
write_soup('terrain_under', under, 'terrain parts below water level (%d full, %d clipped pieces)' % ((nb == 3).sum(), len(extra)))

# ---- cliffs / roads / borders ----
mesh_soup('cliffs', '3dmap_cliffs')
mesh_soup('roads', '3dmap_roads', hidden='roads_tunnel')
mesh_soup('road_borders', '3dmap_roads_borders', hidden='drop')

# ---- metro: vertex colour selects zoom band (materials.ts experimentalMetroMaterial) ----
for band, bit in (('metro_far', 1), ('metro_mid', 2), ('metro_near', 4)):
    def sel(idx, ex, bit=bit):
        key = (ex['color'] > 0.5).astype(int) @ np.array([4, 2, 1])
        return key[idx[:, 0]] == bit
    mesh_soup(band, '3dmap_metro', sel, hidden='drop')

# ---- buildings ----
ds = B.load_all(os.path.join(ROOT, 'raw'), os.path.join(ROOT, 'decoded', 'mapdata.json'))
C = np.concatenate([d['center'] for d in ds])
H = np.concatenate([d['half'] for d in ds])
Q = np.concatenate([d['q'] for d in ds])
R = B.quat_matrix(Q)
AX = R * H[:, None, :]                       # columns = scaled local axes, (n,3,3)
top = C[:, 2] + np.abs(AX[:, 2, :]).sum(1)
vz = np.abs(R[:, 2, :])
kv = vz.argmax(1)
upright = vz.max(1) > 0.99
fp_tris = []
fp_top = []
# upright boxes: rectangle from the two horizontal axes
for k in range(3):
    m = upright & (kv == k)
    i, j = [x for x in range(3) if x != k]
    a = AX[m][:, :2, i]; b = AX[m][:, :2, j]; c = C[m][:, :2]
    p0, p1, p2, p3 = c - a - b, c + a - b, c + a + b, c - a + b
    fp_tris.append(np.stack([p0, p1, p2], 1)); fp_top.append(top[m])
    fp_tris.append(np.stack([p0, p2, p3], 1)); fp_top.append(top[m])
# tilted boxes: convex hull of the 8 projected corners, fan-triangulated
signs = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], float)
tilt_tris, tilt_top = [], []
for n in np.nonzero(~upright)[0]:
    pts = C[n, :2] + signs @ AX[n, :2, :].T
    # monotone chain hull
    P = sorted(map(tuple, np.round(pts, 4)))
    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    hull = half(P)[:-1] + half(P[::-1])[:-1]
    for k in range(1, len(hull) - 1):
        tilt_tris.append([hull[0], hull[k], hull[k + 1]]); tilt_top.append(top[n])
if tilt_tris:
    fp_tris.append(np.array(tilt_tris)); fp_top.append(np.array(tilt_top))
FT = np.concatenate(fp_tris); FTop = np.concatenate(fp_top)
print('boxes', len(C), 'upright', int(upright.sum()), 'tilted', int((~upright).sum()))
print('top z percentiles 10/25/50/75/90/99:', np.percentile(top, [10, 25, 50, 75, 90, 99]).round(1))
np.save(os.path.join(OUT, 'bld_top.npy'), FTop)
BANDS = [('buildings_low', -1e9), ('buildings_mid', 40.0), ('buildings_tall', 120.0)]
for name, zmin in BANDS:
    m = FTop > zmin
    write_soup(name, FT[m], 'footprints of boxes with top Z > %s m (nested: drawn over lower bands)' % zmin)
info['_bands'] = BANDS
info['_boxes'] = dict(total=int(len(C)), upright=int(upright.sum()), tilted=int((~upright).sum()))
json.dump(info, open(os.path.join(OUT, 'soups.json'), 'w'), indent=1)
