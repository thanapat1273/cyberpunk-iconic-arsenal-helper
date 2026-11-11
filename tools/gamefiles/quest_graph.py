"""When does each job become available? Shared reading of the game's quest scripts, and the unlock step.

usage: python -I tools/gamefiles/quest_graph.py index      index every questphase (facts set/checked, phases loaded)
       python -I tools/gamefiles/quest_graph.py scenes     the facts each scene sets
       python -I tools/gamefiles/quest_graph.py codefacts  the fact names the game's code and TweakDB name
       python -I tools/gamefiles/quest_flow.py             the full reader -> data/gamefiles/quest_graph.json
       python -I tools/gamefiles/quest_graph.py unlocks    quest_graph.json + stage rules -> data/gamefiles/unlocks.json
       python -I tools/gamefiles/quest_flow.py check       test the gates against your saves (finishedQuests)

Reads the WolvenKit JSON of every *.questphase (D:/Tools/cp77_extract/questphase, see quest_items.py). Game files and
saves are only read. QFile below turns one file into a graph (steps, links with their sockets, what each step checks
and sets, which phase loads which file); quest_flow.py joins all of them into one graph of the game and works out
what is true on every way to where each job opens. No save data goes into the result.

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


SCENES = r"D:\Tools\cp77_extract\scenes\raw"
SCENE_INDEX = os.path.join(WORK, "scene_facts.json")


def _scan_scene(p):
    t = open(p, encoding="utf-8").read()
    return os.path.relpath(p, SCENES)[:-len(".json")].replace("\\", "/").lower(), sorted({(f, int(e), int(v)) for f, e, v in SET_RE.findall(t)})


def cmd_scenes():
    """the facts each scene sets (its quest nodes use the same questSetVar_NodeType as quest scripts): a quest's scene
    step sets them too. All 7,639 scenes of game 2.31, WolvenKit JSON under D:/Tools/cp77_extract/scenes/raw"""
    paths = glob.glob(os.path.join(SCENES, "**", "*.scene.json"), recursive=True)
    with Pool() as pool:
        out = {k: v for k, v in pool.imap_unordered(_scan_scene, paths, chunksize=8) if v}
    os.makedirs(WORK, exist_ok=True)
    json.dump(out, open(SCENE_INDEX, "w", encoding="utf-8"))
    print("scenes %d | that set facts %d | facts %d -> %s" % (len(paths), len(out), len({f for v in out.values() for f, _, _ in v}), SCENE_INDEX))


GAME = r"F:\SteamLibrary\steamapps\common\Cyberpunk 2077"
CODE_FILES = [r"bin\x64\Cyberpunk2077.exe", r"r6\cache\final.redscripts", r"r6\cache\tweakdb.bin", r"r6\cache\tweakdb_ep1.bin"]
CODE_FACTS = os.path.join(WORK, "code_facts.json")


def cmd_codefacts():
    """the quest fact names the game's own code and data name (the exe, the compiled scripts, TweakDB): a fact no quest
    file or scene sets but the code names (wanted_level, ep1_standalone) may be set by the code. Plain strings only, so
    a fact set by a device or a world object is missed: quest_flow.py uses this only to choose between the
    alternatives of one check, never to call a way dead. The vanilla final.redscripts is read (redscript writes the
    modded copy next to it)"""
    idx = json.load(open(INDEX, encoding="utf-8"))
    names = {s[0] for x in idx.values() for s in x["sets"]} | {c[1] for x in idx.values() for c in x["conds"]}
    tok = re.compile(rb"[A-Za-z0-9_#.]{3,}")
    found = collections.defaultdict(list)
    for rel in CODE_FILES:
        b = open(os.path.join(GAME, rel), "rb").read()
        toks = {m.decode("ascii") for m in tok.findall(b)}
        if rel.endswith(".exe"):                   # UTF-16 strings too
            toks |= {m.decode("ascii") for m in tok.findall(b.replace(b"\x00", b""))}
        for n in names & toks:
            found[n].append(os.path.basename(rel))
        print("%-28s %4d MB  %d fact names" % (os.path.basename(rel), len(b) >> 20, len(names & toks)))
    json.dump(dict(sorted(found.items())), open(CODE_FACTS, "w", encoding="utf-8"), indent=0)
    print("fact names the game's code names: %d of %d -> %s" % (len(found), len(names), CODE_FACTS))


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
                if res and res != "0":
                    # a phase that names a file loads that file; its embedded graph is only a copy of the sockets
                    # (the root's phase for minorquests carries both)
                    rel = res.replace("\\", "/") + ".json"
                    info["child"] = ("ext", rel)
                    self.ext[rel].append(key)
                elif pg:
                    info["child"] = ("inline", gp + (n.get("id"),))
                    self._graph(pg, gp + (n.get("id"),), owner, conns)
            elif t == "questJournalNodeDefinition":
                for p in find_all(n.get("type"), lambda o: o.get("$type") == "gameJournalPath", H, []):
                    info["journal"].append(p.get("realPath") or val(p.get("editorPath")))
            elif t == "questSceneNodeDefinition":                 # the scene it plays (scenes set facts too: see cmd_scenes)
                sf = val(n.get("sceneFile"))
                if sf and sf != "0":
                    info["scene"] = str(sf).replace("\\", "/").lower()
            if t in ("questConditionNodeDefinition", "questPauseConditionNodeDefinition"):
                info["conds"] = self._reqs(n.get("condition"))
            # facts this step sets above 0 (the full reader traces a fact check back to the steps that set it)
            sets = [str(val(x.get("factName"))) for x in find_all(n.get("type"), lambda o: o.get("$type") == "questSetVar_NodeType", H, [])
                    if int(val(x.get("value")) or 0) > 0]
            if sets:
                info["sets"] = sets
            self.nodes[key] = info

    def _reqs(self, c, depth=0):
        """What a condition requires, read with its logic: a list of groups that must all hold, each group a list of
        alternatives (any one is enough). AND joins its parts; OR becomes one group only when every branch needs
        something; NOT-style operators (NAND, NOR, XOR) and negative comparisons need nothing we can call a job."""
        H = self.H
        c = deref(c, H) if isinstance(c, dict) else c
        if not isinstance(c, dict) or depth > 30:
            return []
        t = c.get("$type", "")
        if t == "questLogicalCondition":
            op = c.get("operation")
            kids = [self._reqs(x, depth + 1) for x in c.get("conditions") or []]
            if op == "AND":
                return [g for k in kids for g in k]
            if op == "OR" and kids and all(len(k) == 1 for k in kids):
                return [[a for k in kids for a in k[0]]]
            return []
        if t == "questVarComparison_ConditionType":
            ok = positive(c.get("comparisonType"), c.get("value"))
            return [[("fact", str(val(c.get("factName"))), c.get("comparisonType"), c.get("value"))]] if ok else []
        if t == "questJournalEntryState_ConditionType":
            p = deref(c.get("path"), H) or {}
            return [[("journal", p.get("realPath"), c.get("state"), c.get("inverted"))]] if p.get("realPath") and not c.get("inverted") else []
        sub = c.get("type")                            # wrappers such as questFactsDBCondition hold the real check in "type"
        return self._reqs(sub, depth + 1) if isinstance(sub, dict) else []


FILES = {}


def qfile(rel):
    if rel not in FILES:
        try:
            FILES[rel] = QFile(rel) if os.path.exists(os.path.join(ROOT, rel)) else None
        except Exception:
            FILES[rel] = None
    return FILES[rel]


# ----------------------------------------------------------------------------- start conditions per job
# test and debug files (CDPR's test setups are "chicken tests": mq018_00_chickentest, sts_ep1_06_chicken_test.scene)
NOISE = re.compile(r"bugfix|/test/|_test\b|/tests/|chicken|performance|_perf\b|gamedef|debug|cheat|showcase|/demo|"
                   r"^ep1/quest/ep1\.questphase|persistent_content|loading_screen", re.I)
STARTED_WORDS = re.compile(r"start|active|enable|available|unlock|ready|met\b|_met_|call|meet|intro|began|begin|known|hook", re.I)


def positive(cmp, v):
    v = int(v or 0)
    return (cmp == "Greater" and v >= 0) or (cmp == "GreaterOrEqual" and v >= 1) or (cmp == "Equal" and v >= 1)


KNOWN_JOBS = set()                                   # filled by quest_flow.py: codes that have quest files of their own


ALT_ENTRY = re.compile(r"standalone|handson|demo|debug|test|skip|jump|cheat|^to_|CYB-\d+|CP77-\d+", re.I)   # incl. bug-ticket entrances


# ----------------------------------------------------------------------------- unlocks.json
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
    """per job: its gates from the full reader (game scripts only); a job it gives no gate gets its stage rule
    (default_gate, marked basis "rule"); plus district and fixer for gigs and NCPD jobs. Saves play no part here:
    they only test the result (quest_flow.py check, tests/e2e/scenarios/s15_unlocks.mjs)"""
    G = json.load(open(OUT, encoding="utf-8"))["jobs"]
    idx = json.load(open(INDEX, encoding="utf-8"))
    out, stats = {}, collections.Counter()
    for job in sorted(G):
        v = G[job]
        keep = [dict({"any": g["any"], "kind": g["kind"], "why": g["why"], "basis": "game scripts"},
                     **({"count": g["count"], "counter": g["counter"]} if g.get("count") else {})) for g in v.get("groups", [])]
        stats["script gates"] += len(keep)
        if not keep and job not in STORY:
            keep.append(default_gate(job))
            stats["rule gates"] += 1
        d, sub = area_of(job)
        out[job] = {"pre": keep, "facts": v.get("facts", []), "reached": bool(v.get("reached")), "district": d, "subdistrict": sub,
                    "contacts": contacts_of(job, idx) if job.startswith(("sts_", "ma_", "sa_", "wst_")) else []}
        stats["jobs"] += 1
    json.dump({"source": "quest_graph.json: the full reader of the game's quest scripts (tools/gamefiles/quest_flow.py); "
                         "a job it gives no gate gets its stage rule. No save data is used.",
               "story_order": {"main": MAIN, "pl": PL}, "jobs": out}, open(UNLOCKS, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("jobs %d | gates from the game scripts %d | stage rules %d -> %s" % (stats["jobs"], stats["script gates"], stats["rule gates"], UNLOCKS))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "index"
    if cmd == "index":
        cmd_index()
    elif cmd == "scenes":
        cmd_scenes()
    elif cmd == "codefacts":
        cmd_codefacts()
    elif cmd == "unlocks":
        cmd_unlocks()
    else:
        print("graph and check moved to tools/gamefiles/quest_flow.py (the full reader)")
