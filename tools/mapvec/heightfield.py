"""Rasterise the top surface (max Z) of terrain + cliffs + water plane into a grid,
so road/metro triangles hidden underneath (tunnels, underwater) can be found.
"""
import os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meshlib as M

CELL = 4.0
N = int(16000 / CELL)


def build():
    top = np.full((N, N), -1e9, np.float32)
    for name in ('3dmap_terrain', '3dmap_cliffs'):
        p, idx, _ = M.load(name)
        w = M.to_world(name, p)
        T = w[idx]
        a2 = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])
        T = T[np.abs(a2) > 1e-6]
        g = (T[:, :, :2] + 8000) / CELL                      # grid coords
        for t, gg in zip(T, g):
            x0, y0 = np.floor(gg.min(0)).astype(int); x1, y1 = np.ceil(gg.max(0)).astype(int)
            x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, N - 1), min(y1, N - 1)
            if x1 < x0 or y1 < y0:
                continue
            xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            (ax, ay), (bx, by), (cx, cy) = gg
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            l1 = ((by - cy) * (xs - cx) + (cx - bx) * (ys - cy)) / d
            l2 = ((cy - ay) * (xs - cx) + (ax - cx) * (ys - cy)) / d
            l3 = 1 - l1 - l2
            ins = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            if not ins.any():
                continue
            z = l1 * t[0, 2] + l2 * t[1, 2] + l3 * t[2, 2]
            sub = top[y0:y1 + 1, x0:x1 + 1]
            np.maximum(sub, np.where(ins, z, -1e9).astype(np.float32), out=sub)
    # water plane: constant Z, rasterise its (large) triangles as a mask with PIL
    from PIL import Image, ImageDraw
    p, idx, _ = M.load('3dmap_water')
    w = M.to_world('3dmap_water', p)
    mask = Image.new('L', (N, N), 0); d = ImageDraw.Draw(mask)
    for t in w[idx]:
        d.polygon([tuple((v[:2] + 8000) / CELL) for v in t], fill=255)
    m = np.asarray(mask) > 0
    wz = float(w[:, 2].mean())
    top[m] = np.maximum(top[m], wz)
    return top


def sample(top, xy):
    gx = np.clip(((xy[:, 0] + 8000) / CELL).astype(int), 0, N - 1)
    gy = np.clip(((xy[:, 1] + 8000) / CELL).astype(int), 0, N - 1)
    return top[gy, gx]


if __name__ == '__main__':
    out = sys.argv[1]
    top = build()
    np.save(out, top)
    print('heightfield', top.shape, 'min', top[top > -1e8].min(), 'max', top.max(), 'empty cells', int((top < -1e8).sum()))
