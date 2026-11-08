"""Every job's map pins with world positions, read from the game's own files.

usage: python -I tools/gamefiles/journal_pins.py <extract_dir> <world_index_dir> <out.json>

(2026-11-09: positions now come from the full world index of sector_index.py. The earlier quest-sector
refindex paired nodeRefs[i] with nodeData[i], which is wrong for game 2.31: a node's globalNodeId is the
FNV-1a 64 hash of its ref without '#'. The text below describes the old approach.)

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


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from worldpos import World, centre   # noqa: E402  (world index from sector_index.py; refpath = its folder)

W = World(refpath if os.path.isdir(refpath) else os.environ.get("WORLD_INDEX", r"D:\Tools\cp77_extract\world\index"), load_ids=False)


def _prefix(quest):
    m = re.match(r"^(sts_ep1_\d+|sts_[a-z]+_[a-z]+_\d+|ma_[a-z]+_[a-z]+_\d+|[a-z]+\d+)", quest or "")
    return m.group(1) if m else None


def _phase(detail):
    if " @" in detail: return detail.split(" @", 1)[1]
    if ":" in detail: return detail.split(":", 1)[1]
    return ""


def position(ref, quest=None):
    """Position of the node a pin names. A story NPC (community) has spots in many quest phases: keep the spots in
    phases of this job (phase names start with the job's key, e.g. sq011_...), then take their median."""
    hits = W.ref(ref)
    if not hits:
        return None
    if len(hits) == 1 or hits[0][3] in ("tail",) or (hits[0][3] == "ref" and ":" not in hits[0][4]):
        h = hits[0]
        return [round(h[0], 2), round(h[1], 2), round(h[2], 2)]
    pre = _prefix(quest)
    mine = [h for h in hits if pre and _phase(h[4]).lower().startswith(pre)]
    if not mine:
        return None            # an NPC with no spot in this job: no honest position
    c, spread = centre(mine)
    if spread > 100:
        return None            # the NPC stands in several places during this job: we can't tell which one this pin means
    return [round(c[0], 2), round(c[1], 2), round(c[2], 2)]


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
            p = position(ref, quest)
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
