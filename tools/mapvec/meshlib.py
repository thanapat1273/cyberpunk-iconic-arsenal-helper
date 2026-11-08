"""Shared helpers: load the decoded map meshes and convert to world coordinates.

Mesh (glTF-style, Y-up) -> three.js scene -> world (CET X east, Y north, Z up).
three.js scene = game frame with axes (X, Z, -Y)  (utils.ts rotateCoordinates [x, z, -y, w]).
So world X = threeX, world Y = -threeZ, world Z = threeY.
The work folder is $MAPVEC_DIR (fromgame.py's <workDir>), else the folder above these scripts.
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('MAPVEC_DIR') or os.path.dirname(HERE)
DEC = os.path.join(ROOT, 'decoded')

# Per-mesh placement from 3dmap_view.json (see mapdata.py):
#   name -> (game position [x,y,z], 180deg-about-Z flag)
PLACEMENT = {
    '3dmap_terrain': ((0.0, 0.0, -2.0), False),
    '3dmap_water': ((0.0, 0.0, -2.0), False),
    '3dmap_roads': ((0.0, 0.0, 0.0), True),
    '3dmap_roads_borders': ((0.0, 0.0, 0.0), True),
    '3dmap_metro': ((0.0, 0.0, 0.0), True),
    '3dmap_cliffs': ((-2254.9999923706055, -3050.0, 0.0), False),
}


def load(name):
    summ = json.load(open(os.path.join(DEC, 'summary.json')))[name]
    pos_file = [a for a in summ['attrs'] if a['type'] == 'POSITION'][0]['file']
    p = np.fromfile(os.path.join(DEC, pos_file), dtype='<f4').reshape(-1, 3).astype(np.float64)
    idx = np.fromfile(os.path.join(DEC, summ['idx']), dtype='<u4').reshape(-1, 3).astype(np.int64)
    extra = {}
    for a in summ['attrs']:
        if a['type'] == 'COLOR':
            extra['color'] = np.fromfile(os.path.join(DEC, a['file']), dtype='<f4').reshape(-1, a['comps'])
    return p, idx, extra


def to_world(name, p):
    """mesh-local (mx, my, mz) -> world (X, Y, Z)."""
    (gx, gy, gz), rot180 = PLACEMENT[name]
    mx, my, mz = p[:, 0], p[:, 1], p[:, 2]
    # mesh-local in three axes; rotation quaternion (i,j,k,r)=(0,0,1,0) in game frame
    # becomes (0,1,0,0) in three frame = 180deg about three Y: (x,y,z)->(-x,y,-z)
    if rot180:
        mx, mz = -mx, -mz
    tx = mx + gx          # three X = game X
    ty = my + gz          # three Y = game Z
    tz = mz - gy          # three Z = -game Y
    return np.stack([tx, -tz, ty], axis=1)
