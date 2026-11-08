"""Render mapvec.json with PIL, overlay fast-travel points, measure how far they sit from the roads, and compare with
raw/full_map.png when there is one.
usage: python -I preview.py <mapvecDir> <locations.json>
"""
import base64, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageChops

ROOT, LOC = sys.argv[1], sys.argv[2]
MV = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3].endswith('.json') else os.path.join(ROOT, 'mapvec.json')
Image.MAX_IMAGE_PIXELS = None
mv = json.load(open(MV))
QMIN, QSPAN, QMAX = mv['quant']['min'], mv['quant']['span'], mv['quant']['max']

layers = []
for L in mv['layers']:
    pos = np.frombuffer(base64.b64decode(L['pos']), dtype='<u2').reshape(-1, 2).astype(np.float64)
    idx = np.frombuffer(base64.b64decode(L['idx']), dtype='<u4').reshape(-1, 3)
    assert len(pos) == L['verts'] and len(idx) == L['tris'], L['id']
    assert idx.max() < len(pos)
    world = QMIN + pos / QMAX * QSPAN
    layers.append((L, world, idx))

locs = [r for r in json.load(open(LOC, encoding='utf-8')) if r.get('kind') == 'fast-travel']
FT = np.array([[r['x'], r['y']] for r in locs])
print('fast travel points', len(FT))


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def render(bbox, W, H, ss=2, skip=(), only=None):
    x0, x1, y0, y1 = bbox
    Ws, Hs = W * ss, H * ss
    sx, sy = Ws / (x1 - x0), Hs / (y1 - y0)
    base = np.zeros((Hs, Ws, 3), np.float32)
    for L, w, idx in layers:
        if L['id'] in skip or (only and L['id'] not in only):
            continue
        px = (w[:, 0] - x0) * sx
        py = (y1 - w[:, 1]) * sy              # north up
        tri = np.stack([px[idx], py[idx]], -1)  # (n,3,2)
        inb = (tri[:, :, 0].max(1) >= 0) & (tri[:, :, 0].min(1) <= Ws) & (tri[:, :, 1].max(1) >= 0) & (tri[:, :, 1].min(1) <= Hs)
        mask = Image.new('L', (Ws, Hs), 0)
        d = ImageDraw.Draw(mask)
        for t in tri[inb]:
            d.polygon([tuple(t[0]), tuple(t[1]), tuple(t[2])], fill=255)
        m = np.asarray(mask, np.float32)[:, :, None] / 255.0 * L['alpha']
        col = np.array(hexrgb(L['color']), np.float32)
        base = base * (1 - m) + col * m
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), 'RGB')
    if ss != 1:
        img = img.resize((W, H), Image.LANCZOS)
    return img


def dots(img, bbox, r):
    x0, x1, y0, y1 = bbox
    W, H = img.size
    d = ImageDraw.Draw(img)
    for x, y in FT:
        px, py = (x - x0) / (x1 - x0) * W, (y1 - y) / (y1 - y0) * H
        d.ellipse([px - r - 1, py - r - 1, px + r + 1, py + r + 1], fill=(0, 0, 0))
        d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 0, 0))
    return img


FULL = (-8000, 8000, -8000, 8000)
CORE = (-3300, 1300, -3400, 3300)

def main():
    # optional: a reference picture of the in-game map (raw/full_map.png, 1536 px over the 16 km square) to compare with
    ref_path = os.path.join(ROOT, 'raw', 'full_map.png')
    ref = Image.open(ref_path).convert('RGB') if os.path.exists(ref_path) else None

    # --- (a) whole world, 1536 px
    # metro: only the mid zoom band, as in the reference capture (captureFlatMap.ts zoom 1 -> cameraZoom 5)
    MSKIP = ('metro_far', 'metro_near')
    BLD = ('buildings_low', 'buildings_mid', 'buildings_tall')
    full_all = render(FULL, 1536, 1536, ss=2, skip=MSKIP)
    dots(full_all, FULL, 3).save(os.path.join(ROOT, 'preview_full_vector_1536.png'))
    vec = render(FULL, 1536, 1536, ss=2, skip=MSKIP + BLD)      # same content as the PNG (no buildings)
    dots(vec.copy(), FULL, 3).save(os.path.join(ROOT, 'preview_full_vector_nobuildings_1536.png'))
    if ref is not None:
        side = Image.new('RGB', (1536 * 2 + 8, 1536), (255, 255, 255))
        side.paste(dots(ref.copy(), FULL, 3), (0, 0)); side.paste(dots(vec.copy(), FULL, 3), (1536 + 8, 0))
        side.save(os.path.join(ROOT, 'preview_full_side_by_side.png'))
        Image.blend(ref, vec, 0.5).save(os.path.join(ROOT, 'preview_full_blend.png'))

        # overlay check: reference in blue channel, vector roads in red channel
        roads_only = render(FULL, 1536, 1536, ss=2, only=('roads', 'road_borders', 'metro_mid'))
        rv = np.asarray(roads_only.convert('L'), np.float32)
        rr = np.asarray(ref, np.float32)
        refroad = np.clip((rr[:, :, 2] - rr[:, :, 0]) - 60, 0, 255)       # blue-ish road pixels in the PNG
        ov = np.zeros((1536, 1536, 3), np.uint8)
        ov[:, :, 0] = np.clip(rv * 2, 0, 255); ov[:, :, 1] = np.clip(refroad * 2, 0, 255); ov[:, :, 2] = np.clip(refroad * 2, 0, 255)
        dots(Image.fromarray(ov), FULL, 2).save(os.path.join(ROOT, 'preview_full_overlay_red_vector_cyan_png.png'))

        # cross-correlation of road masks: best integer pixel shift
        a = (rv > 40).astype(np.float32); b = (refroad > 20).astype(np.float32)
        best = None
        for dy in range(-6, 7):
            for dx in range(-6, 7):
                s = (np.roll(np.roll(a, dy, 0), dx, 1) * b).sum()
                if best is None or s > best[0]:
                    best = (s, dx, dy)
        s0 = (a * b).sum()
        print('road-mask overlap: shift(0,0) score %.0f, best shift dx=%d dy=%d px score %.0f (%.1f%% of ref road px covered at 0 shift)' % (
            s0, best[1], best[2], best[0], 100 * s0 / b.sum()))
        print('  precision: %.1f%% of vector road px land on PNG road px' % (100 * s0 / a.sum()))

    # --- (b) city core, 4096 px on the long side
    cw, ch = CORE[1] - CORE[0], CORE[3] - CORE[2]
    H = 4096; W = int(round(H * cw / ch))
    core = render(CORE, W, H, ss=1, skip=MSKIP)
    dots(core, CORE, 7).save(os.path.join(ROOT, 'preview_core_4096.png'))
    print('core preview', W, 'x', H, '%.3f m/px' % (ch / H))

    # --- distance of fast-travel points to road surface (roads + borders)
    segs = []
    for L, w, idx in layers:
        if L['id'] in ('roads', 'road_borders'):
            segs.append(w[idx])
    T = np.concatenate(segs)   # (n,3,2)


    def pt_tri_dist(p, tri):
        # distance from p to each triangle (0 if inside)
        a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
        def cross(u, v): return u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        s1 = cross(b - a, p - a); s2 = cross(c - b, p - b); s3 = cross(a - c, p - c)
        inside = ((s1 >= 0) & (s2 >= 0) & (s3 >= 0)) | ((s1 <= 0) & (s2 <= 0) & (s3 <= 0))
        def segd(u, v):
            d = v - u; t = np.clip(((p - u) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
            return np.linalg.norm(u + d * t[:, None] - p, axis=1)
        dd = np.minimum(np.minimum(segd(a, b), segd(b, c)), segd(c, a))
        dd[inside] = 0
        return dd


    cen = T.mean(1)
    def dist_all(shift=(0.0, 0.0)):
        out = []
        for p in FT + np.array(shift):
            near = np.abs(cen - p).max(1) < 400
            out.append(pt_tri_dist(p, T[near]).min() if near.any() else np.inf)
        return np.array(out)


    D = dist_all()
    fin = D[np.isfinite(D)]
    print('FT->road distance m: on-road(0) %d, <=5 %d, <=10 %d, <=25 %d, <=50 %d, >50 %d, none within 400 m %d' % (
        (fin == 0).sum(), (fin <= 5).sum(), (fin <= 10).sum(), (fin <= 25).sum(), (fin <= 50).sum(), (fin > 50).sum(), (~np.isfinite(D)).sum()))
    print('median %.1f m, mean %.1f m, p90 %.1f m, max %.1f m' % (np.median(fin), fin.mean(), np.percentile(fin, 90), fin.max()))
    for i in np.argsort(-np.where(np.isfinite(D), D, 1e9))[:8]:
        print('  far: %-40s (%.0f, %.0f) %.1f m' % (locs[i]['name'], FT[i, 0], FT[i, 1], D[i]))
    # shift search: does any translation / mirror fit better?
    for name, f in (('identity', lambda P: P), ('mirror X', lambda P: P * [-1, 1]), ('mirror Y', lambda P: P * [1, -1]), ('rot180', lambda P: -P)):
        P0 = FT.copy()
        FT[:] = f(P0)
        Dm = dist_all(); FT[:] = P0
        print('%-9s median %.1f m, within 10 m: %d' % (name, np.median(Dm[np.isfinite(Dm)]) if np.isfinite(Dm).any() else -1, (Dm <= 10).sum()))
    res = []
    for dx in range(-10, 11, 2):
        for dy in range(-10, 11, 2):
            Dm = dist_all((dx, dy)); res.append((np.mean(np.minimum(Dm, 100)), dx, dy))
    res.sort()
    print('best translation (mean dist capped 100 m):', res[0], ' at zero:', [r for r in res if r[1] == 0 and r[2] == 0][0])
    json.dump(dict(dist=D.tolist(), names=[r['name'] for r in locs]), open(os.path.join(ROOT, 'soups', 'ft_dist.json'), 'w'))


if __name__ == '__main__':
    main()
