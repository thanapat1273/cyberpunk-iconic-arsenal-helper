"""Find where a wiki screenshot of the in-game map sits on our vector map.

The in-game world map is drawn from the same map meshes as img/_mapvec.json (red buildings, cyan roads,
north up), so a screenshot can be matched against our own render: roads +1, buildings -1, search over
position and zoom with normalised cross-correlation.

usage:
  python -I tools/wiki/locate.py view X,Y <width_m> <out.png> [--point X,Y]
      Our map around X,Y with a metre grid, fast travel points, landmarks, our current weapon pins,
      and an optional candidate point. The main tool for finding a wiki shot's place by eye.
  python -I tools/wiki/locate.py grid <image> <out.png>
      Upscaled copy with a labelled pixel grid, to read the marker's pixel position.
  python -I tools/wiki/locate.py match <image> --hint X,Y [--radius 1500] [--marker PX,PY] [--out overlay.png]
      Prints JSON: metres per screenshot pixel, world position of the screenshot centre and of the marker,
      match score and how clearly it beats the next-best place. With --out, saves a check image:
      the screenshot | our map at the matched place | both blended, with the marker drawn.
Coordinates are CET world metres (x east, y north).
"""
import base64, json, os, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAPVEC = os.path.join(ROOT, "img", "_mapvec.json")
BUILD = ("buildings_low", "buildings_mid", "buildings_tall")
ROAD = ("roads", "road_borders")
COL = {"terrain": (2, 9, 37), "water": (0, 22, 57), "cliffs": (6, 17, 47), "buildings_low": (154, 45, 63),
       "buildings_mid": (198, 49, 75), "buildings_tall": (252, 55, 89), "roads": (9, 179, 249), "road_borders": (9, 179, 249)}

_layers = None


def layers():
    global _layers
    if _layers is None:
        mv = json.load(open(MAPVEC))
        q = mv["quant"]
        _layers = []
        for L in mv["layers"]:
            pos = np.frombuffer(base64.b64decode(L["pos"]), dtype="<u2").reshape(-1, 2).astype(np.float64)
            idx = np.frombuffer(base64.b64decode(L["idx"]), dtype="<u4").reshape(-1, 3)
            _layers.append((L["id"], q["min"] + pos / q["max"] * q["span"], idx))
    return _layers


def render(x0, y1, mpp, W, H):
    """Masks for the world box with top-left (x0, y1) at mpp metres per pixel: dict id -> uint8 mask."""
    out = {}
    for lid, w, idx in layers():
        if lid not in COL:
            continue
        px = (w[:, 0] - x0) / mpp
        py = (y1 - w[:, 1]) / mpp
        tri = np.stack([px[idx], py[idx]], -1)
        inb = (tri[:, :, 0].max(1) >= 0) & (tri[:, :, 0].min(1) <= W) & (tri[:, :, 1].max(1) >= 0) & (tri[:, :, 1].min(1) <= H)
        m = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(m)
        for t in tri[inb]:
            d.polygon([tuple(t[0]), tuple(t[1]), tuple(t[2])], fill=255)
        out[lid] = np.asarray(m)
    return out


def ours_feature(masks):
    b = np.zeros_like(next(iter(masks.values())), np.float32)
    for k in BUILD:
        b = np.maximum(b, masks[k] / 255.0)
    r = np.maximum(masks["roads"], masks["road_borders"]) / 255.0
    return np.where(r > 0.5, 1.0, -b).astype(np.float32)


def ours_rgb(masks):
    img = np.zeros(next(iter(masks.values())).shape + (3,), np.float32)
    for lid in ("terrain", "water", "cliffs") + BUILD + ROAD:
        if lid in masks:
            a = masks[lid][:, :, None] / 255.0 * (0.7 if lid in ROAD else 1.0)
            img = img * (1 - a) + np.array(COL[lid], np.float32) * a
    return img.astype(np.uint8)


def shot_feature(rgb):
    """Screenshot -> roads +1, buildings -1, everything else 0 (icons, text and panels count as nothing)."""
    f = rgb.astype(np.float32)
    R, G, B = f[:, :, 0], f[:, :, 1], f[:, :, 2]
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    h, s, v = hsv[:, :, 0] * 2, hsv[:, :, 1] / 255, hsv[:, :, 2] / 255
    # measured on wiki shots: roads are dark teal (hue ~180-210, V 0.2-0.45), the ground is navy (hue 210-240,
    # V < 0.2), buildings are red (hue 345-15). Icons and panel text are brighter and mostly fall outside these.
    road = (h >= 176) & (h < 212) & (s > 0.5) & (v > 0.2) & (v < 0.75)
    build = ((h > 335) | (h < 16)) & (s > 0.45) & (v > 0.2) & (v < 0.8)
    return np.where(road, 1.0, np.where(build, -1.0, 0.0)).astype(np.float32)


def blur(a, px):
    k = max(1, int(round(px))) | 1
    return cv2.GaussianBlur(a, (k, k), 0) if k > 1 else a


_regions = {}


def region(cx, cy, radius, mpp):
    """Our map's feature image around (cx, cy), cached by place, size and resolution."""
    key = (round(cx), round(cy), round(radius), mpp)
    if key not in _regions:
        n = int(2 * radius / mpp)
        _regions[key] = (cx - radius, cy + radius, ours_feature(render(cx - radius, cy + radius, mpp, n, n)))
    return _regions[key]


def search(feat_shot, cx, cy, radius, scales, tw):
    """Slide the screenshot (resized to tw px wide) over our map rescaled for each zoom s (metres per screenshot px).
    The template keeps one size, so scores are comparable across zoom levels."""
    sh, sw = feat_shot.shape
    th = max(8, int(round(sh * tw / sw)))
    t = blur(cv2.resize(feat_shot, (tw, th), interpolation=cv2.INTER_AREA), 3)
    if t.std() < 1e-3:
        return []
    hits = []
    for s in scales:
        mpp = s * sw / tw                                  # metres per pixel at which the template fits 1:1
        r = max(radius, 0.75 * s * max(sw, sh))            # big screenshots need room around them
        base = next(b for b in (0.5, 1, 2, 4, 8, 16, 32, 64) if b * 2 >= mpp or b == 64)
        base = min(base, mpp)
        while 2 * r / base > 4200:                         # keep renders a sensible size
            base *= 2
        x0, y1, feat = region(cx, cy, r, base)
        f = base / mpp
        reg = cv2.resize(feat, None, fx=f, fy=f, interpolation=cv2.INTER_AREA) if f < 0.999 else feat
        reg = blur(reg, 3)
        if reg.shape[0] <= th + 2 or reg.shape[1] <= tw + 2:
            continue
        res = cv2.matchTemplate(reg, t, cv2.TM_CCOEFF_NORMED)
        # empty places (sea, terrain) have no variance and give meaningless scores: rule them out
        m1 = cv2.boxFilter(reg, -1, (tw, th), anchor=(0, 0), normalize=True, borderType=cv2.BORDER_CONSTANT)
        m2 = cv2.boxFilter(reg * reg, -1, (tw, th), anchor=(0, 0), normalize=True, borderType=cv2.BORDER_CONSTANT)
        var = (m2 - m1 * m1)[:res.shape[0], :res.shape[1]]
        res[(var < 0.05) | ~np.isfinite(res)] = -1
        step = base / f if f < 0.999 else base             # metres per pixel of reg
        for _ in range(3):                                 # a few distinct peaks per zoom level
            _, mx, _, loc = cv2.minMaxLoc(res)
            hits.append((float(mx), s, x0 + loc[0] * step, y1 - loc[1] * step))
            rr = max(tw, th) // 2
            cv2.rectangle(res, (max(0, loc[0] - rr), max(0, loc[1] - rr)), (loc[0] + rr, loc[1] + rr), -1, -1)
    hits.sort(key=lambda h: -h[0])
    return hits


def match(path, hint, radius=1500.0, marker=None, out=None):
    rgb = np.asarray(Image.open(path).convert("RGB"))
    feat = shot_feature(rgb)
    sh, sw = feat.shape
    coarse = search(feat, hint[0], hint[1], radius, np.geomspace(0.5, 30.0, 44), min(sw, 160))
    if not coarse:
        return {"error": "nothing to match (image has no map colours?)"}
    best = coarse[0]
    # refine around the best coarse hit with a sharper template and finer zoom steps
    s0, tlx, tly = best[1], best[2], best[3]
    ccx, ccy = tlx + sw * s0 / 2, tly - sh * s0 / 2
    rr = max(sw, sh) * s0 * 0.8 + 60
    fine = search(feat, ccx, ccy, rr, np.geomspace(s0 / 1.15, s0 * 1.15, 11), min(sw, 360))
    top = fine[0] if fine and fine[0][0] >= best[0] - 0.02 else best
    score, s, tlx, tly = top
    # how clearly the best place beats other places (a different spot more than one screenshot away)
    other = next((h for h in coarse if abs((h[2] + sw * h[1] / 2) - (tlx + sw * s / 2)) > sw * s or abs((h[3] - sh * h[1] / 2) - (tly - sh * s / 2)) > sh * s), None)
    res = {"image": os.path.basename(path), "score": round(score, 3), "next_best_elsewhere": round(other[0], 3) if other else None,
           "metres_per_px": round(s, 3), "centre": [round(tlx + sw * s / 2, 1), round(tly - sh * s / 2, 1)],
           "top_left": [round(tlx, 1), round(tly, 1)], "size_m": [round(sw * s), round(sh * s)]}
    if marker:
        res["marker"] = [round(tlx + marker[0] * s, 1), round(tly - marker[1] * s, 1)]
    res["confidence"] = ("high" if score > 0.35 and (not other or score - other[0] > 0.06) else
                         "medium" if score > 0.25 and (not other or score - other[0] > 0.03) else "low")
    if out:
        k = 2 if sw < 500 else 1
        Wv, Hv = sw * k, sh * k
        ours = ours_rgb(render(tlx, tly, s / k, Wv, Hv))
        shot = cv2.resize(rgb, (Wv, Hv), interpolation=cv2.INTER_CUBIC)
        blend = (shot.astype(np.float32) * 0.5 + ours.astype(np.float32) * 0.5).astype(np.uint8)
        canvas = Image.new("RGB", (Wv * 3 + 20, Hv + 26), (20, 20, 20))
        for i, a in enumerate((shot, ours, blend)):
            canvas.paste(Image.fromarray(a), (i * (Wv + 10), 26))
        d = ImageDraw.Draw(canvas)
        d.text((4, 6), "wiki screenshot", fill=(230, 230, 230))
        d.text((Wv + 14, 6), f"our map at the match ({res['size_m'][0]} m wide)", fill=(230, 230, 230))
        d.text((2 * Wv + 24, 6), f"blend, score {res['score']} ({res['confidence']})", fill=(230, 230, 230))
        if marker:
            for i in range(3):
                mx, my = i * (Wv + 10) + marker[0] * k, 26 + marker[1] * k
                d.ellipse([mx - 7, my - 7, mx + 7, my + 7], outline=(255, 255, 0), width=2)
                d.line([mx - 11, my, mx + 11, my], fill=(255, 255, 0)); d.line([mx, my - 11, mx, my + 11], fill=(255, 255, 0))
        canvas.save(out)
        res["check_image"] = out
    return res


def named_points():
    pts = []
    for f in ("locations.json", "dogtown.json"):
        p = os.path.join(ROOT, "data", "locations", f)
        if os.path.exists(p):
            for r in json.load(open(p, encoding="utf-8")):
                if r.get("x") is not None and r.get("kind") in ("fast-travel", "landmark", "vendor"):
                    pts.append((r["kind"], r["name"], r["x"], r["y"]))
    p = os.path.join(ROOT, "weapons.json")
    if os.path.exists(p):
        ws = json.load(open(p, encoding="utf-8"))
        for w in (ws["weapons"] if isinstance(ws, dict) else ws):
            l = w.get("loc") or {}
            if l.get("x") is not None:
                pts.append(("pin", w["name"], l["x"], l["y"]))
    return pts


def view(cx, cy, width, out, point=None, px=1000):
    """Our map around (cx, cy), `width` metres across, with a metre grid, fast travel points (cyan diamonds),
    landmarks (white dots), our current weapon pins (yellow squares) and an optional point (green cross)."""
    mpp = width / px
    x0, y1 = cx - width / 2, cy + width / 2
    img = Image.fromarray(ours_rgb(render(x0, y1, mpp, px, px)))
    d = ImageDraw.Draw(img)
    step = next(s for s in (10, 25, 50, 100, 200, 250, 500, 1000, 2000) if width / s <= 12)
    g0 = int(np.floor(x0 / step) * step)
    for gx in range(g0, int(x0 + width) + step, step):
        x = (gx - x0) / mpp
        d.line([x, 0, x, px], fill=(110, 110, 40)); d.text((x + 2, 2), str(gx), fill=(255, 255, 120))
    g0 = int(np.floor((y1 - width) / step) * step)
    for gy in range(g0, int(y1) + step, step):
        y = (y1 - gy) / mpp
        d.line([0, y, px, y], fill=(110, 110, 40)); d.text((2, y + 2), str(gy), fill=(255, 255, 120))
    to = lambda x, y: ((x - x0) / mpp, (y1 - y) / mpp)
    for kind, name, x, y in named_points():
        u, v = to(x, y)
        if not (0 <= u < px and 0 <= v < px):
            continue
        if kind == "fast-travel":
            d.polygon([(u, v - 6), (u + 6, v), (u, v + 6), (u - 6, v)], fill=(0, 40, 50), outline=(80, 240, 255))
            col = (140, 245, 255)
        elif kind == "pin":
            d.rectangle([u - 5, v - 5, u + 5, v + 5], outline=(255, 210, 0), width=2); col = (255, 220, 60)
        else:
            d.ellipse([u - 3, v - 3, u + 3, v + 3], fill=(240, 240, 240)); col = (235, 235, 235)
        d.text((u + 8, v - 6), name[:40], fill=(0, 0, 0)); d.text((u + 7, v - 7), name[:40], fill=col)
    if point:
        u, v = to(*point)
        d.ellipse([u - 9, v - 9, u + 9, v + 9], outline=(60, 255, 60), width=3)
        d.line([u - 14, v, u + 14, v], fill=(60, 255, 60), width=2); d.line([u, v - 14, u, v + 14], fill=(60, 255, 60), width=2)
    d.text((6, px - 16), f"{width:.0f} m across, grid {step} m, centre ({cx:.0f}, {cy:.0f})", fill=(255, 255, 255))
    img.save(out)
    print(json.dumps({"view_image": out, "metres_per_px": round(mpp, 3), "top_left": [round(x0, 1), round(y1, 1)],
                      "how_to_read": "world x = top_left_x + px * metres_per_px; world y = top_left_y - py * metres_per_px"}))


def grid(path, out):
    img = Image.open(path).convert("RGB")
    w, h = img.size
    k = max(1, min(4, 1200 // max(w, 1)))
    big = img.resize((w * k, h * k), Image.NEAREST)
    d = ImageDraw.Draw(big)
    step = 10 if w <= 400 else 25 if w <= 1000 else 50
    for x in range(0, w, step):
        major = x % (step * 5) == 0
        d.line([x * k, 0, x * k, h * k], fill=(255, 255, 0) if major else (90, 90, 0), width=1)
        if major:
            d.text((x * k + 2, 2), str(x), fill=(255, 255, 0))
    for y in range(0, h, step):
        major = y % (step * 5) == 0
        d.line([0, y * k, w * k, y * k], fill=(255, 255, 0) if major else (90, 90, 0), width=1)
        if major:
            d.text((2, y * k + 2), str(y), fill=(255, 255, 0))
    big.save(out)
    print(json.dumps({"grid_image": out, "image_size": [w, h], "scale": k, "grid_step_px": step}))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("grid", "match", "view"):
        print(__doc__); sys.exit(2)
    if a[0] == "grid":
        grid(a[1], a[2])
    elif a[0] == "view":
        opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
        c = [float(v) for v in a[1].split(",")]
        pt = [float(v) for v in opt("--point").split(",")] if opt("--point") else None
        view(c[0], c[1], float(a[2]), a[3], pt)
    else:
        opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
        hint = [float(v) for v in opt("--hint").split(",")]
        mk = [float(v) for v in opt("--marker").split(",")] if opt("--marker") else None
        print(json.dumps(match(a[1], hint, float(opt("--radius", 1500)), mk, opt("--out")), ensure_ascii=False))
