"""Every job's map pins with world positions, read from the game's own files.

usage: python -I tools/gamefiles/journal_pins.py <extract_dir> <refindex.json> <out.json>

<extract_dir> holds what WolvenKit unbundled and converted to JSON (see tools/gamefiles/README.md):
  base/journal/cooked_journal.journal.json, ep1/journal/cooked_journal.journal.json
  base/localization/en-us/onscreens/onscreens.json.json, ep1_lang/ep1/localization/en-us/onscreens/onscreens.json.json
<refindex.json> comes from refindex.py: node ref -> [[x, y, z, sector], ...] from the quest streaming sectors.

A journal map pin names a world node ("#ma_wbr_jpn_20_tr_map" or a full "$/03_night_city/..." path); the quest
sectors list node refs in nodeRefs[i] with the node's position in nodeData[i]. Pins whose node lives in other
sector types (exterior/interior, which WolvenKit 9.1.0 can't read for game 2.31) stay unresolved.
"""
import json, os, re, sys
from collections import defaultdict

ext, refpath, out = sys.argv[1], sys.argv[2], sys.argv[3]


def loc_table():
    t = {}
    for p in ("base/localization/en-us/onscreens/onscreens.json.json", "ep1_lang/ep1/localization/en-us/onscreens/onscreens.json.json"):
        fp = os.path.join(ext, p)
        if not os.path.exists(fp):
            continue
        def walk(o):
            if isinstance(o, dict):
                if "primaryKey" in o and ("femaleVariant" in o or "maleVariant" in o):
                    t[str(o["primaryKey"])] = o.get("femaleVariant") or o.get("maleVariant") or ""
                else:
                    for v in o.values(): walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
        walk(json.load(open(fp, encoding="utf-8")))
    return t


TXT = loc_table()


def text(v):
    if isinstance(v, dict):
        v = v.get("value", "")
    m = re.match(r"LocKey#(\d+)", v or "")
    return TXT.get(m.group(1), "") if m else (v or "")


idx = json.load(open(refpath, encoding="utf-8"))
by_tail = defaultdict(list)
for full, ps in idx.items():
    by_tail[full.rsplit("/", 1)[-1]].append(ps[0])


def position(ref):
    if not ref or ref == "0":
        return None
    hits = idx.get(ref) or by_tail.get(ref.rsplit("/", 1)[-1]) or []
    hits = [h[0] if isinstance(h[0], list) else h for h in hits]
    return hits[0][:3] if len(hits) == 1 or ref in idx else (hits[0][:3] if hits else None)


jobs = {}


def walk(o, src, quest=None, obj=None):
    if isinstance(o, dict):
        t = o.get("$type")
        if t == "gameJournalQuest":
            quest = o.get("id")
            jobs.setdefault(quest, {"title": text(o.get("title")), "type": o.get("type"), "district": o.get("districtID"),
                                    "source": src, "objectives": {}})
        elif t == "gameJournalQuestObjective" and quest:
            obj = o.get("id")
            jobs[quest]["objectives"].setdefault(obj, {"text": text(o.get("description")), "pins": []})
        elif t == "gameJournalQuestMapPin" and quest:
            ref = ((o.get("reference") or {}).get("reference") or {}).get("$value", "0")
            p = position(ref)
            o_ = jobs[quest]["objectives"].setdefault(obj or "?", {"text": "", "pins": []})
            o_["pins"].append({"id": o.get("id"), "ref": ref, "pos": p})
        for v in o.values():
            walk(v, src, quest, obj)
    elif isinstance(o, list):
        for v in o:
            walk(v, src, quest, obj)


for src in ("base", "ep1"):
    fp = os.path.join(ext, src, "journal", "cooked_journal.journal.json")
    walk(json.load(open(fp, encoding="utf-8"))["Data"]["RootChunk"], src)

n_pins = sum(len(o["pins"]) for j in jobs.values() for o in j["objectives"].values())
n_pos = sum(1 for j in jobs.values() for o in j["objectives"].values() for p in o["pins"] if p["pos"])
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
json.dump(jobs, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"jobs {len(jobs)} | pins {n_pins} | with position {n_pos} | titles resolved {sum(1 for j in jobs.values() if j['title'])}")
