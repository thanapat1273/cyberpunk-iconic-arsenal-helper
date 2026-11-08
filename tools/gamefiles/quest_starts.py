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
    out.append(row)

json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(Counter(r["why"].split(":")[0].split(" (")[0] if not r["show_start"] else "show start pin" for r in out))
for r in out:
    if r.get("start"):
        print(f"{'START ' if r['show_start'] else '      '}{r['name']:24s} {r['job_title'][:26]:26s} {('phone/' + (r['caller'] or '?')) if r['phone'] else '':20s} {r['start']['text'][:44]:44s} {r['start_to_drop_m']:5d} m  step {r['weapon_step']['index']}>{r['start_index']}")
