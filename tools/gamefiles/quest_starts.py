"""Where each weapon's job starts, from the game's quest journal.

usage: python -I tools/gamefiles/quest_starts.py [--out data/gamefiles/quest_starts.json]

For every weapon whose job we can name (crosscheck.json keys):
  start        the job's first objective that has a map position ("the first place the job sends you")
  phone        True when pin-less objectives come first (a call or message starts the job); caller = who
  drop         where the weapon itself is: the applied game-data pin, else our researched pin
  weapon_step  the job objective the weapon belongs to: from the quest/scene hand-over events, else the objective
               whose pin is nearest the drop spot
  show_start   a separate start pin is worth showing: the start is more than 100 m from the drop spot and the
               weapon's step does not come before the start (e.g. Skippy's job starts when you pick Skippy up)
  marker       (since 2026-11-12) the game's own map marker for the weapon's activity (data/gamefiles/poi_pins.json,
               tools/gamefiles/poi_pins.py): where the in-game map shows it. When there is one, it is the start: the
               pin goes there, and the weapon's own spot is shown as the gold diamond if it is more than 30 m away.
               A weapon is linked to an activity by exact id only: the activity code in the world node path of the
               item, its container or its boss (e.g. ...we_ep1_01_prefab.../#we_ep1_01_loot), or its journal job when
               the weapon is one of that job's steps. Only markers the game shows by default count (an activity's
               entrance, not the loot marker it shows while you are inside), within 300 m of the weapon's spot or
               100 m of the job's first located objective.
"""
import json, math, os, re, sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "data", "gamefiles", "quest_starts.json")
G = lambda n: json.load(open(os.path.join(ROOT, "data", "gamefiles", n), encoding="utf-8"))
J, CC = G("journal_pins.json"), {r["id"]: r for r in G("crosscheck.json")}
GP = {r["id"]: r for r in G("game_pins.json")}
EV = G("quest_item_events.json")["events"] + G("scene_item_events.json")["events"]
W = json.load(open(os.path.join(ROOT, "weapons.json"), encoding="utf-8"))
W = W["weapons"] if isinstance(W, dict) else W
NEAR = 100.0
MARKER_NEAR, MARKER_RANGE, MARKER_TO_START = 30.0, 300.0, 100.0

# --- the game's map markers, and each weapon's activity codes (where the game places it) ---
POI = [m for m in G("poi_pins.json")["markers"] if m["default"] and m["x"] is not None and m["kind"]]
POI_BY = defaultdict(list)
for m in POI:
    POI_BY[m["activity"]].append(m)
CODE = re.compile(r"(we_ep1_\d+|sa_ep1_\d+|ma_[a-z]+_[a-z0-9]+_\d+|mq\d{3}(?:_[a-z0-9]+)?|sq\d{3}(?:_[a-z0-9]+)?|"
                  r"sts_ep1_\d+|sts_[a-z]+_[a-z]+_\d+|wst_ep1_\d+|mws_[a-z]+_\d+)")
TDB = G("tweakdb_iconics.json")
REC = {r["record"]: r for r in TDB["records"]}
RECS = defaultdict(set)
for m in TDB["our_weapons"]["mapping"]:
    for r in m["records"]:
        RECS[m["id"]].add(r)
        for a in (REC.get(r) or {}).get("referenced_by") or []:       # the loot tables that hold it (two levels)
            for b in [a] + (a.get("referenced_by") or []):
                if b["record"].startswith("LootTables."):
                    RECS[m["id"]].add(b["record"])
WIDX = os.path.join(r"D:\Tools\cp77_extract\world\index", "ids.jsonl")
PLACED = defaultdict(list)
if os.path.exists(WIDX):
    want = {r for rs in RECS.values() for r in rs}
    for line in open(WIDX, encoding="utf-8"):
        o = json.loads(line)
        for i in o.get("ids", []):
            if i in want:
                PLACED[i].extend(o.get("refs", []))


def placed_codes(wid):
    """activity codes in the world node paths of the item, its loot tables' containers, and its boss"""
    cs = set()
    for r in RECS.get(wid, ()):
        for ref in PLACED.get(r, []):
            cs |= set(CODE.findall(ref))
    cs |= set(CODE.findall((GP.get(wid) or {}).get("label") or ""))   # a boss: Character.we_ep1_05_mini_boss
    return cs


def marker_for(wid, drop, job_keys, jstart):
    """the default map marker of the weapon's activity, nearest the weapon; None if there is none in range"""
    cands = []
    for code in placed_codes(wid) | set(job_keys):
        for m in POI_BY.get(code, []):
            d = math.hypot(m["x"] - drop[0], m["y"] - drop[1])
            ds = math.hypot(m["x"] - jstart["x"], m["y"] - jstart["y"]) if jstart else 1e9
            if d <= MARKER_RANGE or ds <= MARKER_TO_START:
                cands.append((d, m))
    return min(cands, key=lambda c: c[0]) if cands else None


def use_marker(row, mk, drop):
    """make the game's map marker the start: one pin if the weapon lies within 30 m of it, else marker + diamond"""
    d, m = mk
    row["marker"] = {"id": m["id"], "path": m["path"], "kind": m["kind"], "variant": m["variant"], "node": m["node"], "why": m["why"]}
    row["start"] = {"x": m["x"], "y": m["y"], "z": m["z"], "objective": None, "text": "The game's map marker for this " + m["kind"],
                    "ref": m["node"], "marker": True}
    row["start_to_drop_m"] = round(d)
    if d <= MARKER_NEAR:
        row["show_start"], row["why"] = False, "the weapon lies at the game's map marker (%d m): one pin" % d
    else:
        row["show_start"], row["why"] = True, "the game's map marker for the %s is %d m from the weapon's spot" % (m["kind"], d)


steps = defaultdict(set)
for e in EV:
    if e.get("our_weapon_id") and e.get("journal_objective") and (e.get("hand_over") or e.get("gives_to_player")):
        steps[e["our_weapon_id"]].add(e["journal_objective"])


def caller(texts):
    for t in texts:
        for pat in (r"message from ([A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*)", r"[Cc]all (?:from )?([A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*)",
                    r"[Aa]nswer ([A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*)", r"^Talk to ([A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*)",
                    r"^Wait for ([A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*)"):
            m = re.search(pat, t or "")
            if m:
                return m.group(1).rstrip(".")
    return None


def pos_of(ob):
    for p in ob["pins"]:
        if p.get("pos"):
            return p
    return None


out = []
for w in W:
    loc = w.get("loc") or {}
    keys = (CC.get(w["id"]) or {}).get("keys") or []
    g = GP.get(w["id"]) or {}
    here = loc.get("drop") or ({"x": loc["x"], "y": loc["y"]} if loc.get("x") is not None else None)   # the weapon's own spot
    drop = [g["x"], g["y"], g.get("z")] if g.get("apply") and g.get("x") is not None else (
        [here["x"], here["y"], None] if here else None)
    row = {"id": w["id"], "name": w["name"], "job": loc.get("job"), "drop": drop}
    if not keys or drop is None:
        row["show_start"], row["why"] = False, "no job" if not keys else "no drop spot"
        mk = marker_for(w["id"], drop, [], None) if drop else None    # an activity with no journal job (world encounter, NCPD)
        if mk:
            use_marker(row, mk, drop)
        out.append(row); continue
    # the job key that holds the weapon's own step, else the first
    key = next((k for k in keys if steps[w["id"]] & set(J[k]["objectives"])), keys[0])
    obs = list(J[key]["objectives"].items())
    idx = {o: i for i, (o, _) in enumerate(obs)}
    MSG = re.compile(r"^(Read the message|Answer|Call |Wait for (a |the )?call|Read .*'s message)", re.I)
    first = next(((i, o, ob, pos_of(ob)) for i, (o, ob) in enumerate(obs) if pos_of(ob) and not MSG.match(ob.get("text") or "")), None)
    row.update({"job_key": key, "job_title": J[key]["title"]})
    if not first:
        row["show_start"], row["why"] = False, "job has no located objective"
        mk = marker_for(w["id"], drop, keys, None)
        if mk:
            use_marker(row, mk, drop)
        out.append(row); continue
    i0, o0, ob0, p0 = first
    before = [ob["text"] for o, ob in obs[:i0] if ob.get("text")]
    phone = bool(before)
    start = {"x": p0["pos"][0], "y": p0["pos"][1], "z": p0["pos"][2], "objective": o0, "text": ob0["text"], "ref": p0["ref"]}
    d = math.hypot(start["x"] - drop[0], start["y"] - drop[1])
    # the weapon's own step
    ws = [idx[o] for o in steps[w["id"]] if o in idx]
    dm = 0
    if ws:
        wi, basis = min(ws), "hand-over event"
    else:
        located = [(math.hypot(p["pos"][0] - drop[0], p["pos"][1] - drop[1]), i) for i, (o, ob) in enumerate(obs) for p in ob["pins"] if p.get("pos")]
        dm, wi = min(located)
        basis = "nearest objective pin (%d m from the drop spot)" % dm
    row.update({"start": start, "phone": phone, "caller": caller(before) if phone else None, "opening": before[:3],
                "start_to_drop_m": round(d), "start_index": i0, "weapon_step": {"index": wi, "objective": obs[wi][0], "text": obs[wi][1]["text"], "basis": basis}})
    if d <= NEAR:
        row["show_start"], row["why"] = False, "start and drop spot within %d m: one pin" % NEAR
    elif not ws and dm > 300:
        row["show_start"], row["why"] = False, "the weapon lies away from all of the job's steps (finding it starts the job)"
    elif wi < i0 or (wi == i0 and g.get("source") == "placed"):
        row["show_start"], row["why"] = False, "the weapon comes before the job's first place (the job starts with it)"
    else:
        row["show_start"], row["why"] = True, "start %d m from the drop spot; the weapon is at step %d, after the start (step %d)" % (d, wi, i0)
    # the game's map marker wins over the first objective pin; the job may link it only when the weapon is one of its steps
    part_of_job = not row["why"].startswith(("the weapon lies away", "the weapon comes before"))
    mk = marker_for(w["id"], drop, keys if part_of_job else [], start)
    if mk:
        use_marker(row, mk, drop)
    out.append(row)

json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(Counter(r["why"].split(":")[0].split(" (")[0] if not r["show_start"] else "show start pin" for r in out))
for r in out:
    if r.get("start"):
        ws = r.get("weapon_step")
        print(f"{'START ' if r['show_start'] else '      '}{'MARK ' if r.get('marker') else '     '}{r['name']:24s} {(r.get('job_title') or r.get('job') or '')[:26]:26s} "
              f"{('phone/' + (r.get('caller') or '?')) if r.get('phone') else '':20s} {r['start']['text'][:44]:44s} {r['start_to_drop_m']:5d} m"
              + (f"  step {ws['index']}>{r['start_index']}" if ws else ""))
