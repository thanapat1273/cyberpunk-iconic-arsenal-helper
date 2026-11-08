"""Compare our weapon pins with the game's own job pin positions (data/gamefiles/journal_pins.json).

usage: python -I tools/gamefiles/crosscheck.py [--out data/gamefiles/crosscheck.json]

Each weapon's job (loc.job, e.g. "Gig: On a Tight Leash") is matched to a journal job by its in-game title
(also via data/quest-ids.md). The distance is from our pin to the NEAREST resolved pin of that job, since a job
has several objectives (meet the fixer, the target, the drop point...) and the weapon is at one of them.
  <= 100 m  agrees     100-300 m  near     > 300 m  far: worth a look     no positions: the job's nodes are
  in sectors we can't read yet.
"""
import json, math, os, re, sys, unicodedata

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "data", "gamefiles", "crosscheck.json")
jobs = json.load(open(os.path.join(ROOT, "data", "gamefiles", "journal_pins.json"), encoding="utf-8"))
W = json.load(open(os.path.join(ROOT, "weapons.json"), encoding="utf-8"))
W = W["weapons"] if isinstance(W, dict) else W

PREFIX = r"^(main job|side job|gig|ncpd scanner|suspected organized crime activity|cyberpsycho sighting|assault in progress|" \
         r"reported crime|hidden gem|airdrop|fixer|contract|ncpd|organized crime|crime)\s*:\s*"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", "", s)
    for _ in range(2):
        s = re.sub(PREFIX, "", s.strip())
    return re.sub(r"[^a-z0-9]", "", s)


titles = {}
for k, j in jobs.items():
    if j.get("title") and not j["title"].startswith("!"):
        titles.setdefault(norm(j["title"]), set()).add(k)
for line in open(os.path.join(ROOT, "data", "quest-ids.md"), encoding="utf-8"):
    m = re.search(r"/([a-z0-9_]+) = (.+)$", line.strip())
    if m and m.group(1) in jobs:
        titles.setdefault(norm(m.group(2)), set()).add(m.group(1))

rows = []
for w in W:
    l = dict(w.get("loc") or {})
    if l.get("drop"):                       # pinned at the quest start: compare the weapon's own spot
        l["x"], l["y"] = l["drop"]["x"], l["drop"]["y"]
    if l.get("x") is None:
        continue
    keys = sorted(titles.get(norm(l.get("job")), set())) if l.get("job") else []
    pins = [(k, o, p["id"], p["pos"]) for k in keys for o, ob in jobs[k]["objectives"].items() for p in ob["pins"] if p["pos"]]
    row = {"id": w["id"], "name": w["name"], "job": l.get("job"), "keys": keys, "ours": [round(l["x"], 1), round(l["y"], 1)],
           "precision": l.get("precision"), "pins_with_pos": len(pins)}
    if pins:
        d, k, o, pid, p = min((math.hypot(p[0] - l["x"], p[1] - l["y"]), k, o, pid, p) for k, o, pid, p in pins)
        row.update({"nearest_m": round(d), "nearest": {"job": k, "objective": o, "objective_text": jobs[k]["objectives"][o]["text"],
                                                       "pin": pid, "pos": p},
                    "verdict": "agrees" if d <= 100 else "near" if d <= 300 else "far"})
    else:
        row["verdict"] = "no job match" if not keys else "no positions"
    rows.append(row)

json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(Counter(r["verdict"] for r in rows), "of", len(rows), "pinned weapons")
for r in sorted(rows, key=lambda r: -(r.get("nearest_m") or -1)):
    if "nearest_m" in r:
        n = r["nearest"]
        print(f"{r['verdict']:7s} {r['nearest_m']:5d} m  {r['name']:26s} {n['job']:18s} {n['objective']}: {n['objective_text'][:60]}")
