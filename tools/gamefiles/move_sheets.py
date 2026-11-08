"""Before/after images for pins the game-data pass moves more than N metres.

usage: python -I tools/gamefiles/move_sheets.py [<min_m>=50] [<out_dir>=data/gamefiles/moves]
Each tile: our map around both points, old pin = red X, new pin = green circle, with the source.
"""
import json, math, os, sys
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "wiki"))
import locate  # noqa: E402

MIN = float(sys.argv[1]) if len(sys.argv) > 1 else 50.0
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "data", "gamefiles", "moves")
os.makedirs(OUT, exist_ok=True)
rows = [r for r in json.load(open(os.path.join(ROOT, "data", "gamefiles", "game_pins.json"), encoding="utf-8"))
        if r.get("apply") and r.get("current") and (r.get("moved_m") or 0) > MIN]
rows.sort(key=lambda r: -r["moved_m"])
T, HDR = 380, 54
tiles = []
for r in rows:
    (ox, oy), nx, ny = r["current"], r["x"], r["y"]
    d = math.hypot(nx - ox, ny - oy)
    width = min(4000.0, max(260.0, d * 2.4))
    cx, cy = (ox + nx) / 2, (oy + ny) / 2
    mpp = width / T
    x0, y1 = cx - width / 2, cy + width / 2
    img = Image.fromarray(locate.ours_rgb(locate.render(x0, y1, mpp, T, T)))
    dr = ImageDraw.Draw(img)
    to = lambda x, y: ((x - x0) / mpp, (y1 - y) / mpp)
    u, v = to(ox, oy)
    dr.line([u - 9, v - 9, u + 9, v + 9], fill=(255, 70, 70), width=4); dr.line([u - 9, v + 9, u + 9, v - 9], fill=(255, 70, 70), width=4)
    u2, v2 = to(nx, ny)
    dr.ellipse([u2 - 10, v2 - 10, u2 + 10, v2 + 10], outline=(70, 255, 90), width=4)
    dr.line([u, v, u2, v2], fill=(255, 255, 255), width=1)
    dr.text((6, T - 16), f"{width:.0f} m across", fill=(255, 255, 255))
    tile = Image.new("RGB", (T, T + HDR), (16, 20, 24))
    tile.paste(img, (0, HDR))
    t = ImageDraw.Draw(tile)
    t.text((6, 4), f"{r['name']}  moved {r['moved_m']} m", fill=(255, 220, 90))
    t.text((6, 20), f"new: {r['source']} - {r.get('pointName', '')}"[:62], fill=(140, 255, 160))
    t.text((6, 36), (r.get("label") or "")[:62], fill=(200, 210, 215))
    tiles.append(tile)
per = 9
for s in range(0, len(tiles), per):
    chunk = tiles[s:s + per]
    cols = 3; rws = math.ceil(len(chunk) / cols)
    sheet = Image.new("RGB", (cols * (T + 6) + 6, rws * (T + HDR + 6) + 6), (40, 44, 48))
    for i, t in enumerate(chunk):
        sheet.paste(t, (6 + (i % cols) * (T + 6), 6 + (i // cols) * (T + HDR + 6)))
    p = os.path.join(OUT, f"moves_{s // per + 1}.png")
    sheet.save(p)
    print(p)
print(len(tiles), "moves over", MIN, "m")
