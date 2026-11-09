"""When does each job become available? An unlock graph read from the game's own quest scripts.

usage: python -I tools/gamefiles/quest_graph.py index      index every questphase (facts set/checked, phases loaded)
       python -I tools/gamefiles/quest_graph.py graph      per job: start conditions -> prerequisite jobs
       python -I tools/gamefiles/quest_graph.py check      test the graph against your saves (finishedQuests)

Reads the WolvenKit JSON of every *.questphase (D:/Tools/cp77_extract/questphase, see quest_items.py). Game files and
saves are only read.

How the game gates a job
  A manager graph (e.g. base/quest/minor_quests/minorquests.questphase, a fixer's phase, the open-world phases) waits on
  conditions and then loads the job's own questphase, or the job's own root phase waits before setting its journal
  entry Active. The conditions are fact checks (questVarComparison: fact > 0 ...) and journal checks (another job's
  entry Succeeded / Active). Facts are set by other jobs' scripts (questSetVar).
  So: job J's prerequisites = the jobs that set the facts J's start waits on, plus the jobs whose journal state it
  checks. Conditions that no job sets (e.g. set by game code, a district trigger or a call) are kept as notes.

Job codes are the ones the save's finishedQuests uses: q101, sq011, mq025, sts_wat_kab_02, ma_wat_nid_01, ...
"""
import collections
import glob
import json
import os
import re
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
ROOT = r"D:\Tools\cp77_extract\questphase"
WORK = r"D:\Tools\cp77_extract\investigate"
INDEX = os.path.join(WORK, "quest_index.json")
OUT = os.path.join(REPO, "data", "gamefiles", "quest_graph.json")

SET_RE = re.compile(r'"\$type": "questSetVar_NodeType",\s*"factName": "([^"]+)",\s*"setExactValue": (\d),\s*"value": (-?\d+)')
COND_RE = re.compile(r'"\$type": "questVarComparison_ConditionType",\s*"comparisonType": "(\w+)",\s*"factName": "([^"]+)",\s*"value": (-?\d+)')
PHASE_RE = re.compile(r'"phaseResource":\s*\{\s*"DepotPath":\s*\{[^{}]*?"\$value":\s*"([^"]+)"')
PATH_RE = re.compile(r'"realPath": "([^"]+)"')
JOB_RE = re.compile(r"^(q\d{3}|sq\d{3}|mq\d{3}|sq_q001_[a-z]+|(?:sts|ma|we|wst|sa|cbj)_[a-z0-9]+(?:_[a-z0-9]+)*?_\d+[a-z]?)(?:_|$)")


def job_of(seg):
    """job code of a path segment or journal id, as finishedQuests writes it, or None"""
    m = JOB_RE.match(seg or "")
    return m.group(1) if m else None


def job_of_path(rel):
    """the job a questphase file belongs to: the last path segment that is a job code"""
    segs = rel.replace("\\", "/").split("/")
    for s in reversed(segs[:-1]):
        j = job_of(s)
        if j:
            return j
    return job_of(os.path.basename(rel).split(".")[0])


def _scan(rel):
    t = open(os.path.join(ROOT, rel), encoding="utf-8").read()
    return rel, {
        "sets": sorted({(f, int(e), int(v)) for f, e, v in SET_RE.findall(t)}),
        "conds": sorted({(c, f, int(v)) for c, f, v in COND_RE.findall(t)}),
        "loads": sorted({re.sub(r"[\\/]+", "/", p) + ".json" for p in PHASE_RE.findall(t)}),   # JSON text escapes the backslashes
        "paths": sorted(set(PATH_RE.findall(t))),
    }


def cmd_index():
    rels = [os.path.relpath(p, ROOT).replace("\\", "/") for p in glob.glob(os.path.join(ROOT, "**", "*.questphase.json"), recursive=True)]
    with Pool() as pool:
        out = dict(pool.imap_unordered(_scan, rels, chunksize=8))
    os.makedirs(WORK, exist_ok=True)
    json.dump(out, open(INDEX, "w", encoding="utf-8"))
    sets = collections.Counter(f for v in out.values() for f, _, _ in v["sets"])
    print("files %d | facts set %d | fact checks %d | phase loads %d -> %s" % (
        len(out), len(sets), sum(len(v["conds"]) for v in out.values()), sum(len(v["loads"]) for v in out.values()), INDEX))


# ----------------------------------------------------------------------------- graphs (WolvenKit JSON)
def val(o):
    if isinstance(o, dict):
        if "$value" in o:
            return o["$value"]
        if "DepotPath" in o:
            return val(o["DepotPath"])
    return o


def register(o, H):
    if isinstance(o, dict):
        if "HandleId" in o and "Data" in o:
            H[o["HandleId"]] = o["Data"]
        for v in o.values():
            register(v, H)
    elif isinstance(o, list):
        for v in o:
            register(v, H)


def deref(o, H):
    if isinstance(o, dict):
        if "Data" in o and ("HandleId" in o or len(o) == 1):
            return o["Data"]
        if "HandleRefId" in o:
            return H.get(o["HandleRefId"])
    return o


def find_all(o, pred, H, out, depth=0):
    """every dict under o (handles resolved) for which pred(dict) is true; does not enter phaseGraph / sockets"""
    if depth > 40:
        return out
    if isinstance(o, dict):
        o = deref(o, H) if ("HandleRefId" in o or ("Data" in o and "HandleId" in o)) else o
        if not isinstance(o, dict):
            return out
        if pred(o):
            out.append(o)
        for k, v in o.items():
            if k not in ("phaseGraph", "sockets"):
                find_all(v, pred, H, out, depth + 1)
    elif isinstance(o, list):
        for v in o:
            find_all(v, pred, H, out, depth + 1)
    return out


class QFile:
    """One questphase file as a graph. Node key = (file, graph path, node id); conditions recorded per node."""

    def __init__(self, rel):
        self.rel = rel
        d = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))
        H = {}
        register(d, H)
        self.H = H
        self.nodes, self.preds = {}, collections.defaultdict(list)
        self.io = collections.defaultdict(lambda: {"in": [], "out": []})
        self.ext = collections.defaultdict(list)          # child rel -> phase node keys that load it
        owner, conns = {}, {}
        self._graph(deref(d["Data"]["RootChunk"].get("graph"), H), (), owner, conns)
        for c in conns.values():
            s, t = c.get("source") or {}, c.get("destination") or {}
            sid, tid = s.get("HandleId") or s.get("HandleRefId"), t.get("HandleId") or t.get("HandleRefId")
            if sid in owner and tid in owner:
                (sk, sn), (tk, tn) = owner[sid], owner[tid]
                self.preds[tk].append((sk, sn, tn))
        self.H = None                                      # keep memory low: only the compact graph stays

    def _graph(self, g, gp, owner, conns):
        H = self.H
        for nh in (g or {}).get("nodes", []):
            n = deref(nh, H)
            if not isinstance(n, dict):
                continue
            key = (self.rel, gp, n.get("id"))
            t = n.get("$type", "")
            info = {"t": t, "sock": val(n.get("socketName")), "child": None, "conds": [], "journal": []}
            for s in n.get("sockets") or []:
                sid = s.get("HandleId") or s.get("HandleRefId")
                sd = H.get(sid) or {}
                owner[sid] = (key, val(sd.get("name")))
                for c in sd.get("connections") or []:
                    cid = c.get("HandleId") or c.get("HandleRefId")
                    if H.get(cid):
                        conns[cid] = H[cid]
            if t == "questInputNodeDefinition":
                self.io[gp]["in"].append(key)
            elif t == "questOutputNodeDefinition":
                self.io[gp]["out"].append(key)
            elif t == "questPhaseNodeDefinition":
                pg = deref(n.get("phaseGraph"), H) if n.get("phaseGraph") else None
                res = val(n.get("phaseResource"))
                if pg:
                    info["child"] = ("inline", gp + (n.get("id"),))
                    self._graph(pg, gp + (n.get("id"),), owner, conns)
                elif res and res != "0":
                    rel = res.replace("\\", "/") + ".json"
                    info["child"] = ("ext", rel)
                    self.ext[rel].append(key)
            elif t == "questJournalNodeDefinition":
                for p in find_all(n.get("type"), lambda o: o.get("$type") == "gameJournalPath", H, []):
                    info["journal"].append(p.get("realPath") or val(p.get("editorPath")))
            if t in ("questConditionNodeDefinition", "questPauseConditionNodeDefinition"):
                for c in find_all(n.get("condition"), lambda o: o.get("$type") == "questVarComparison_ConditionType", H, []):
                    info["conds"].append(("fact", str(val(c.get("factName"))), c.get("comparisonType"), c.get("value")))
                for c in find_all(n.get("condition"), lambda o: o.get("$type") == "questJournalEntryState_ConditionType", H, []):
                    p = deref(c.get("path"), H) or {}
                    info["conds"].append(("journal", p.get("realPath"), c.get("state"), c.get("inverted")))
            self.nodes[key] = info


FILES = {}


def qfile(rel):
    if rel not in FILES:
        try:
            FILES[rel] = QFile(rel) if os.path.exists(os.path.join(ROOT, rel)) else None
        except Exception:
            FILES[rel] = None
    return FILES[rel]


# ----------------------------------------------------------------------------- start conditions per job
NOISE = re.compile(r"bugfix|/test/|_test\b|performance|_perf\b|gamedef|debug|cheat|showcase|/demo|^ep1/quest/ep1\.questphase|"
                   r"persistent_content|loading_screen", re.I)
MAX_BACK = 24                 # graph steps walked back from a job's start
STARTED_WORDS = re.compile(r"start|active|enable|available|unlock|ready|met\b|_met_|call|meet|intro|began|begin|known|hook", re.I)


def positive(cmp, v):
    v = int(v or 0)
    return (cmp == "Greater" and v >= 0) or (cmp == "GreaterOrEqual" and v >= 1) or (cmp == "Equal" and v >= 1)


def back_walk(start, own):
    """conditions in front of `start` in its file: [(cond, steps)], and the phases of other jobs passed on the way"""
    g = qfile(start[0])
    seen, q, conds, after = {start: 0}, collections.deque([start]), [], []
    while q:
        k = q.popleft()
        d = seen[k]
        info = g.nodes.get(k)
        if info is None:
            continue
        if k != start:
            conds += [(c, d) for c in info["conds"]]
            if info["child"]:
                kind, ref = info["child"]
                j = job_of_path(ref) if kind == "ext" else None
                if j and j != own:
                    after.append(j)
                    continue                                    # the job before this one: stop here
        if d >= MAX_BACK:
            continue
        nxt = [src for (src, _, _) in g.preds.get(k, [])]
        if info["t"] == "questInputNodeDefinition" and k[1]:   # top of an inline phase: carry on in front of it
            nxt.append((k[0], k[1][:-1], k[1][-1]))
        for n in nxt:
            if n not in seen:
                seen[n] = d + 1
                q.append(n)
    return conds, after


def job_starts(job, idx, fam):
    """nodes where the game starts `job`: phase nodes in other (non-noise) files that load one of its files, and
    journal nodes in its own files that name its top entry (quest / point of interest)"""
    out = []
    for rel, v in idx.items():
        if NOISE.search(rel) or rel in fam:
            continue
        hits = [l for l in v["loads"] if l in fam]
        if hits:
            g = qfile(rel)
            if g:
                for l in hits:
                    out += g.ext.get(l, [])
    for rel in fam:
        if NOISE.search(rel):
            continue
        v = idx[rel]
        tops = [p for p in v["paths"] if len(p.split("/")) <= 3 and any(job_of(s) == job for s in p.split("/"))]
        if not tops:
            continue
        g = qfile(rel)
        if g:
            out += [k for k, n in g.nodes.items() if n["journal"] and any(p in tops for p in n["journal"])]
    return out


def cmd_graph(only=None):
    idx = json.load(open(INDEX, encoding="utf-8"))
    by_job = collections.defaultdict(set)
    for rel in idx:
        j = job_of_path(rel)
        if j:
            by_job[j].add(rel)
    setters = collections.defaultdict(set)                  # fact -> jobs whose (non-noise) scripts set it > 0
    at_end = collections.defaultdict(set)                   # fact -> jobs that set it in the step that sets <job>_done
    for rel, v in idx.items():
        j = job_of_path(rel)
        if j and not NOISE.search(rel):
            ends = any(f == j + "_done" and val_ > 0 for f, _, val_ in v["sets"])
            for f, _, val_ in v["sets"]:
                if val_ > 0:
                    setters[f].add(j)
                    if ends:
                        at_end[f].add(j)
    jobs = sorted(only or by_job)
    out = {}
    for n, job in enumerate(jobs, 1):
        fam = by_job.get(job, set())
        groups, notes, seen_g = [], [], set()

        def add(any_jobs, kind, why):
            any_jobs = sorted({x for x in any_jobs if x and x != job})
            if not any_jobs:
                return
            key = (tuple(any_jobs), kind)
            if key in seen_g:
                return
            seen_g.add(key)
            groups.append({"any": any_jobs, "kind": kind, "why": why})

        starts = job_starts(job, idx, fam)
        for s in starts:
            conds, after = back_walk(s, job)
            for a in after:
                add([a], "done", "runs after " + a)
            for c, d in conds:
                if c[0] == "fact":
                    _, f, cmp, v = c
                    if not positive(cmp, v):
                        continue
                    by_name = job_of(f)
                    if by_name and by_name != job:
                        add([by_name], "started" if STARTED_WORDS.search(f[len(by_name):]) else "done", "fact " + f)
                    elif not by_name:
                        js = setters.get(f, set()) - {job}
                        if js and len(js) <= 6:
                            # a fact set together with <job>_done means that job is finished, whatever its name says
                            # (ep1_active is set by q110 as it ends: Phantom Liberty opens once Transmission is done)
                            kind = "done" if js & at_end.get(f, set()) else "started" if STARTED_WORDS.search(f) else "done"
                            add(js, kind, "fact " + f + " (set by " + ", ".join(sorted(js)) + ")")
                        elif f not in notes:
                            notes.append(f)
                elif c[0] == "journal" and not c[3] and c[1]:
                    segs = c[1].split("/")
                    js = [job_of(s) for s in segs if job_of(s)]
                    if js and js[0] != job:
                        add([js[0]], "done" if c[2] == "Succeeded" else "started", "journal " + c[1] + " " + str(c[2]))
        out[job] = {"files": len(fam), "starts": len(starts), "groups": groups, "unresolved_facts": notes[:12]}
        if n % 50 == 0:
            print("  %d / %d jobs" % (n, len(jobs)), flush=True)
            FILES.clear()
    json.dump({"source": "quest scripts (questphase, WolvenKit 10 JSON), game 2.31", "jobs": out},
              open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    have = sum(1 for v in out.values() if v["groups"])
    print("jobs %d | with prerequisites %d | no start found %d -> %s" % (len(out), have, sum(1 for v in out.values() if not v["starts"]), OUT))


# ----------------------------------------------------------------------------- resolve with saves -> unlocks.json
UNLOCKS = os.path.join(REPO, "data", "gamefiles", "unlocks.json")
SAVES = os.path.join(os.path.expanduser("~"), "Saved Games", "CD Projekt Red", "Cyberpunk 2077")
MAIN = ["q000", "q001", "q003", "q004", "q005", "q101", "q103", "q104", "q105", "q110", "q108", "q112", "q113", "q114",
        "q115", "q116", "q201", "q202", "q203", "q204"]
PL = ["q300", "q301", "q302", "q303", "q304", "q305", "q306", "q307"]
STORY = MAIN + PL
DISTRICT = {"wat": "Watson", "wbr": "Westbrook", "cct": "City Center", "hey": "Heywood", "std": "Santo Domingo",
            "pac": "Pacifica", "bls": "the Badlands", "ep1": "Dogtown"}
SUB = {"kab": "Kabuki", "lch": "Little China", "nid": "Northside", "jpn": "Japantown", "hil": "Charter Hill",
       "nok": "North Oak", "cpz": "Corpo Plaza", "dtn": "Downtown", "gle": "the Glen", "rey": "Vista del Rey",
       "spr": "Wellsprings", "arr": "Arroyo", "rcr": "Rancho Coronado", "cvi": "Coastview", "wwd": "West Wind Estate"}


def load_saves(folder=SAVES):
    """finished job codes of every save (only these lists are kept, nothing else of the save)"""
    out = []
    for p in glob.glob(os.path.join(folder, "*", "metadata.9.json")):
        try:
            m = json.load(open(p, encoding="utf-8"))["Data"]["metadata"]
        except Exception:
            continue
        out.append({job_of(q) or q for q in str(m.get("finishedQuests") or "").split()})
    return out


def area_of(job):
    """('Watson', 'Kabuki') from a gig / NCPD code such as sts_wat_kab_02 or ma_wat_nid_01; Dogtown for ep1 content"""
    parts = job.split("_")
    if "ep1" in parts:
        return "Dogtown", ""
    if len(parts) > 2 and parts[1] in DISTRICT:
        return DISTRICT[parts[1]], SUB.get(parts[2], "")
    return "", ""


def default_gate(job):
    """when the scripts give no story gate: Watson content after the prologue's main job (NCPD jobs while it runs), Dogtown content once
    Phantom Liberty's first job starts, the rest of the city with Act 2 (q101 started)"""
    d, _ = area_of(job)
    if d == "Dogtown" or re.match(r"^(we|wst|sa|cbj)_ep1|^q30\d|^mq30\d", job):
        return {"any": ["q301"], "kind": "started", "why": "Dogtown content: opens with Phantom Liberty's first job", "basis": "rule"}
    if d == "Watson" and job.startswith("ma_"):           # a save has Watson NCPD jobs done before q001 is
        return {"any": ["q001"], "kind": "started", "why": "Watson NCPD jobs: open during the prologue", "basis": "rule"}
    if d == "Watson":
        return {"any": ["q001"], "kind": "done", "why": "Watson content: open after the prologue", "basis": "rule"}
    return {"any": ["q101"], "kind": "started", "why": "open-world content: opens with Act 2", "basis": "rule"}


def contacts_of(job, idx):
    """fixers / contacts whose journal entries belong to this job (e.g. regina_jones for sts_wat_kab_02)"""
    out = collections.Counter()
    for rel, v in idx.items():
        if job_of_path(rel) == job:
            for p in v["paths"]:
                s = p.split("/")
                if len(s) > 2 and s[0] == "contacts" and job in s[2:]:
                    out[s[1]] += 1
    return [c for c, _ in out.most_common(2)]


def cmd_unlocks():
    G = json.load(open(OUT, encoding="utf-8"))["jobs"]
    idx = json.load(open(INDEX, encoding="utf-8"))
    saves = load_saves()
    seen_codes = set().union(*saves) if saves else set()
    real = set(G) | seen_codes | set(STORY)
    out, stats = {}, collections.Counter()
    for job in sorted(set(G) | seen_codes):
        fin = [s for s in saves if job in s]
        keep, soft, dropped = [], [], []
        for g in G.get(job, {}).get("groups", []):
            anyj = [a for a in g["any"] if a in real]
            if not anyj:
                continue
            story = all(a in STORY for a in anyj)
            contra = sum(1 for s in fin if not any(a in s for a in anyj))
            if contra and (g["kind"] == "done" or not story):
                dropped.append({"any": anyj, "kind": g["kind"], "why": g["why"], "contradicted_in": contra}); continue
            rec = {"any": anyj, "kind": g["kind"], "why": g["why"],
                   "basis": "scripts, consistent with the %d saves that finished it" % len(fin) if fin else "scripts (story gate)" if story else "scripts"}
            (keep if (fin or story) else soft).append(rec)
        # several story gates: the latest one implies the earlier ones
        story_gates = [g for g in keep if all(a in STORY for a in g["any"]) and len(g["any"]) == 1]
        if len(story_gates) > 1:
            last = max(story_gates, key=lambda g: (STORY.index(g["any"][0]), g["kind"] == "done"))
            keep = [g for g in keep if g not in story_gates or g is last]
        if not any(all(a in STORY for a in g["any"]) for g in keep) and job not in STORY:
            dg = default_gate(job)
            if not any(dg["any"][0] in g["any"] for g in keep):
                keep.append(dg); stats["rule gate"] += 1
        d, sub = area_of(job)
        out[job] = {"pre": keep, "soft": soft, "dropped": dropped, "district": d, "subdistrict": sub,
                    "contacts": contacts_of(job, idx) if job.startswith(("sts_", "ma_", "sa_", "wst_")) else [],
                    "finished_in_saves": len(fin)}
        stats["jobs"] += 1; stats["dropped"] += len(dropped); stats["soft"] += len(soft)
        stats["confirmed"] += sum(1 for g in keep if "consistent" in g["basis"])
    json.dump({"source": "quest_graph.json (game scripts) checked against %d saves' finishedQuests (only the lists of finished job codes were read)" % len(saves),
               "story_order": {"main": MAIN, "pl": PL}, "jobs": out}, open(UNLOCKS, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("saves %d | jobs %d | gates consistent with saves %d | dropped (contradicted) %d | soft (unconfirmed side gates) %d | rule gates %d -> %s" % (
        len(saves), stats["jobs"], stats["confirmed"], stats["dropped"], stats["soft"], stats["rule gate"], UNLOCKS))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "index"
    if cmd == "index":
        cmd_index()
    elif cmd == "graph":
        cmd_graph(sys.argv[2:] or None)
    elif cmd == "unlocks":
        cmd_unlocks()
