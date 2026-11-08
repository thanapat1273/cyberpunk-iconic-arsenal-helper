"""Print what we have on a weapon next to what Fextralife says.

usage: python -I tools/wiki/show.py <weapon-id> [<weapon-id> ...]
"""
import glob, json, os, sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
W = json.load(open(os.path.join(ROOT, "weapons.json"), encoding="utf-8"))
W = {w["id"]: w for w in (W["weapons"] if isinstance(W, dict) else W)}
FX = json.load(open(os.path.join(ROOT, "data", "wiki", "fextralife", "extract.json"), encoding="utf-8"))
PICKS = {}
for f in glob.glob(os.path.join(ROOT, "data", "locations", "pick_*.json")):
    for p in json.load(open(f, encoding="utf-8")):
        PICKS[p["name"]] = dict(p, file=os.path.basename(f))

for wid in sys.argv[1:]:
    w = W.get(wid)
    if not w:
        print(f"== {wid}: not one of our weapons"); continue
    l = w.get("loc") or {}
    print(f"== {w['name']} ({wid})")
    print("OURS how to get:", w.get("howToGet"))
    print("OURS location:", json.dumps({k: l.get(k) for k in ("act", "job", "district", "subdistrict", "place", "spot", "ft", "x", "y", "precision", "pointName", "approx", "line") if l.get(k) not in (None, "", [])}, ensure_ascii=False))
    p = PICKS.get(w["name"])
    if p:
        print(f"OURS pick ({p['file']}):", json.dumps({k: p.get(k) for k in ("place", "x", "y", "z", "precision", "pointName", "pointSource", "sameSpotAs", "confidence", "notes")}, ensure_ascii=False))
    f = FX.get(wid) or {}
    if f.get("missing") or not f:
        print("FEXTRALIFE: no page"); print(); continue
    print("FEXTRALIFE page:", f["url"])
    for h, t in f.get("sections", []):
        print(f"FEXTRALIFE [{h}]:", t.replace("\n", " / ")[:1200])
    for im in f.get("images", []):
        if im.get("file"):
            kind = "LOCATION SHOT" if any(k in (im["src"] + im["alt"]).lower() for k in ("map", "location")) else "weapon picture"
            print(f"FEXTRALIFE image ({kind}):", os.path.join(ROOT, "data", "wiki", "fextralife", "img", im["file"]))
    print()
