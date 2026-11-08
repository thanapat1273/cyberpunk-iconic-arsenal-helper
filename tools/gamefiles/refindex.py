"""Index quest-sector node refs -> world positions. usage: python -I refindex.py <sectors_dir> <out.json>"""
import json, os, sys, glob
root, out = sys.argv[1], sys.argv[2]
idx, stats = {}, {"files": 0, "refs": 0, "aligned_ok": 0, "nodeData_shorter": 0}
for f in glob.glob(os.path.join(root, "**", "*.streamingsector.json"), recursive=True):
    if os.path.getsize(f) == 0: continue
    try: rc = json.load(open(f, encoding="utf-8"))["Data"]["RootChunk"]
    except Exception: continue
    stats["files"] += 1
    refs = [r.get("$value") if isinstance(r, dict) else r for r in rc.get("nodeRefs") or []]
    nd = rc.get("nodeData") or {}
    data = nd.get("Data") if isinstance(nd, dict) else nd
    if not isinstance(data, list): continue
    if len(data) < len(refs): stats["nodeData_shorter"] += 1
    for i, r in enumerate(refs):
        if not r or r == "0" or i >= len(data): continue
        p = data[i].get("Position") or {}
        idx.setdefault(r, []).append([round(p.get("X", 0), 2), round(p.get("Y", 0), 2), round(p.get("Z", 0), 2), os.path.basename(f).split(".")[0]])
        stats["refs"] += 1
json.dump(idx, open(out, "w", encoding="utf-8"))
print(stats, "unique refs:", len(idx))
