"""Review images for weapons pinned at their quest start: start (cyan), where you get it (gold), old pin (red X).

usage: python -I tools/gamefiles/start_sheets.py [<out_dir>=data/gamefiles/moves]
"""
import json, math, os, sys
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "wiki"))
import locate  # noqa: E402
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "gamefiles", "moves")
os.makedirs(OUT, exist_ok=True)
W = json.load(open(os.path.join(ROOT, "weapons.json"), encoding="utf-8")); W = W["weapons"] if isinstance(W, dict) else W
rows = [w for w in W if (w.get("loc") or {}).get("start")]
T, HDR, tiles = 380, 70, []
for w in rows:
    l = w["loc"]; s, d = l["start"], l["drop"]
    pts = [(s["x"], s["y"]), (d["x"], d["y"])]
    dist = math.hypot(s["x"] - d["x"], s["y"] - d["y"]); width = min(5000.0, max(300.0, dist * 1.6))
    cx, cy = (s["x"] + d["x"]) / 2, (s["y"] + d["y"]) / 2; mpp = width / T; x0, y1 = cx - width / 2, cy + width / 2
    img = Image.fromarray(locate.ours_rgb(locate.render(x0, y1, mpp, T, T))); dr = ImageDraw.Draw(img)
    to = lambda x, y: ((x - x0) / mpp, (y1 - y) / mpp)
    (u, v), (u2, v2) = to(s["x"], s["y"]), to(d["x"], d["y"])
    dr.line([u, v, u2, v2], fill=(240, 195, 90), width=2)
    dr.ellipse([u - 10, v - 10, u + 10, v + 10], outline=(83, 225, 230), width=4)
    dr.polygon([(u2, v2 - 11), (u2 + 11, v2), (u2, v2 + 11), (u2 - 11, v2)], outline=(240, 195, 90), fill=(60, 45, 10))
    dr.text((6, T - 16), f"{width:.0f} m across", fill=(255, 255, 255))
    tile = Image.new("RGB", (T, T + HDR), (16, 20, 24)); tile.paste(img, (0, HDR)); t = ImageDraw.Draw(tile)
    t.text((6, 4), f"{w['name']}  ({l['kind']}, {round(dist)} m apart)", fill=(255, 220, 90))
    t.text((6, 20), ("start: " + s["label"])[:62], fill=(140, 235, 240))
    t.text((6, 36), ("get it: " + (d.get("label") or ""))[:62], fill=(240, 205, 120))
    t.text((6, 52), (l.get("job") or "")[:62], fill=(200, 210, 215))
    tiles.append(tile)
for k in range(0, len(tiles), 9):
    chunk = tiles[k:k + 9]; rws = math.ceil(len(chunk) / 3)
    sheet = Image.new("RGB", (3 * (T + 6) + 6, rws * (T + HDR + 6) + 6), (40, 44, 48))
    for i, t in enumerate(chunk): sheet.paste(t, (6 + (i % 3) * (T + 6), 6 + (i // 3) * (T + HDR + 6)))
    p = os.path.join(OUT, f"starts_{k // 9 + 1}.png"); sheet.save(p); print(p)
print(len(tiles), "weapons pinned at their quest start")
