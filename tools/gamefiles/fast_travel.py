"""Fast travel points from the game files: positions from the world index, names and districts from TweakDB.

usage: python -I tools/gamefiles/fast_travel.py [--out data/gamefiles/fast_travel.json]

Every data terminal (and metro entrance) placed in the world sectors carries
linkedFastTravelPoint.pointRecord = FastTravelPoints.<id>. Its TweakDB record gives the in-game name
(displayName, a LocKey), the subdistrict (district -> Districts.<x>, whose parentDistrict is the district),
SubwayStation and showOnWorldMap. Needs the world index (sector_index.py) and the TweakDB/localization
files that tweakdb.py reads.
"""
import json, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import tweakdb as T

OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "data", "gamefiles", "fast_travel.json")
IDS = os.path.join(os.environ.get("WORLD_INDEX", r"D:\Tools\cp77_extract\world\index"), "ids.jsonl")

ctx, loc = T.Ctx(), T.load_loc()


def text(v):
    v = ctx.show(v) if isinstance(v, tuple) else v
    if isinstance(v, str) and v.startswith("LocKey#"):
        return T.loc_text(loc, v[7:])
    return v or None


def flat(rec, f):
    v = ctx.flats_of(rec).get(f)
    return ctx.show(v) if v else None


spots = defaultdict(list)
with open(IDS, encoding="utf-8") as fh:
    for line in fh:
        if "linkedFastTravelPoint" not in line:
            continue
        o = json.loads(line)
        rec = (o.get("f") or {}).get("linkedFastTravelPoint.pointRecord")
        for p in o.get("pos") or []:
            if rec:
                spots[rec].append((p, o.get("sector"), o.get("debugName")))

out = []
for rec, ss in sorted(spots.items()):
    xs = sorted(s[0][0] for s in ss); ys = sorted(s[0][1] for s in ss); zs = sorted(s[0][2] for s in ss)
    m = len(xs) // 2
    x, y, z = xs[m], ys[m], zs[m]
    spread = max(((s[0][0] - x) ** 2 + (s[0][1] - y) ** 2) ** 0.5 for s in ss)
    sub = flat(rec, "district")
    dist = flat(sub, "parentDistrict") if sub else None
    out.append({"record": rec, "name": text(ctx.flats_of(rec).get("displayName")),
                "x": round(x, 2), "y": round(y, 2), "z": round(z, 2),
                "subdistrict": text(ctx.flats_of(sub).get("localizedName")) if sub else None, "subdistrictRecord": sub,
                "district": text(ctx.flats_of(dist).get("localizedName")) if dist else None, "districtRecord": dist,
                "metro": bool(flat(rec, "SubwayStation")), "onMap": bool(flat(rec, "showOnWorldMap")),
                "nodes": len(ss), "spread_m": round(spread, 1)})

json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "fast travel points |", sum(o["metro"] for o in out), "metro |", sum(not o["onMap"] for o in out), "hidden on the map |",
      sum(not o["name"] for o in out), "without a name | spread > 20 m:", [o["record"] for o in out if o["spread_m"] > 20])
