"""Decode the per-district instance textures (*_data.dds) into world-space boxes.

Follows processDDS.ts decodeImageData + transforms.ts unclampTransform +
createDistrictMesh.ts (mesh origin = district.position + transMin).
Returns per box: center (X,Y,Z world), half extents (hx,hy,hz), unit quaternion (x,y,z,w) in game frame.
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

HEADER_U16 = (31 + 1) * 2 + 5 * 2  # 74 uint16 = 148 bytes (DDS header + DX10 header)


def decode_dds(path):
    d = np.fromfile(path, dtype='<u2')
    height = int(d[6]); width = int(d[8])
    assert width == 3 * height, (width, height)
    px = d[HEADER_U16:HEADER_U16 + width * height * 4].reshape(height, width, 4).astype(np.float64) / 65535.0
    pos = px[:, 0:height]              # [y, x]
    rot = px[:, height:2 * height] * 2 - 1
    scl = px[:, 2 * height:3 * height]
    # instance index = x*height + y  -> transpose to [x, y] then flatten
    pos = pos.transpose(1, 0, 2).reshape(-1, 4)
    rot = rot.transpose(1, 0, 2).reshape(-1, 4)
    scl = scl.transpose(1, 0, 2).reshape(-1, 4)
    # game skips first column (index < height)
    return pos[height:], rot[height:], scl[height:]


def load_all(rawdir, mapdata_path):
    md = json.load(open(mapdata_path))
    out = []
    for name, dist in md['soup'].items():
        tex = dist['texture'].replace('.xbm', '.dds')
        pos, rot, scl = decode_dds(os.path.join(rawdir, tex))
        tmin = np.array(dist['transMin'][:3]); tmax = np.array(dist['transMax'][:3])
        minmax = tmax - tmin
        origin = np.array(dist['position']) + tmin
        center = origin + pos[:, :3] * minmax
        half = scl[:, :3] * dist['cubeSize']  # full size = scale*cubeSize*2
        q = rot.copy()
        n = np.linalg.norm(q, axis=1, keepdims=True)
        valid = (half.min(axis=1) > 0) & (n[:, 0] > 0.5)
        q = q / np.maximum(n, 1e-9)
        out.append(dict(name=name, center=center[valid], half=half[valid], q=q[valid],
                        count=len(pos), valid=int(valid.sum()), origin=origin, minmax=minmax,
                        cubeSize=dist['cubeSize']))
    return out


def quat_matrix(q):
    x, y, z, w = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    R = np.empty((len(q), 3, 3))
    R[:, 0, 0] = 1 - 2 * (y * y + z * z); R[:, 0, 1] = 2 * (x * y - z * w); R[:, 0, 2] = 2 * (x * z + y * w)
    R[:, 1, 0] = 2 * (x * y + z * w); R[:, 1, 1] = 1 - 2 * (x * x + z * z); R[:, 1, 2] = 2 * (y * z - x * w)
    R[:, 2, 0] = 2 * (x * z - y * w); R[:, 2, 1] = 2 * (y * z + x * w); R[:, 2, 2] = 1 - 2 * (x * x + y * y)
    return R
