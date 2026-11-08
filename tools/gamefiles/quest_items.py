"""Where quest scripts hand over iconic weapons: item node -> target ref -> active journal objective -> map pins.

usage: python -I tools/gamefiles/quest_items.py [<questphase_root>] [<out.json>]
  <questphase_root>  WolvenKit JSON of every *.questphase (default D:\\Tools\\cp77_extract\\questphase)
  <out.json>         default data/gamefiles/quest_item_events.json
Also reads data/gamefiles/journal_pins.json, weapons.json and, when present, data/gamefiles/tweakdb_iconics.json
(record -> our weapon). Game files are only read.

How it works
1. Scan every questphase: which files carry a candidate item (Items.Preset_*, any *Recipe*, any record that
   tweakdb_iconics.json lists for an iconic), and which questphase files each phase node loads (phaseResource),
   so a phase can be followed up into the phase that runs it.
2. In each candidate file, find the nodes that use the item:
     questItemManagerNodeDefinition  questAddRemoveItem (AddItem/RemoveItem), questInjectLoot, questSetItemTags,
                                     questTransferItem
     questEquipItemNodeDefinition, questCharacterManagerCombat_EquipWeapon
     questConditionNodeDefinition / questPauseConditionNodeDefinition with questInventory_ConditionType or
                                     questCharacterEquipped*_ConditionType (checks only)
     questCheckpointNodeDefinition.additionalEndGameRewardsTweak
3. Walk the quest graph from that node through socket connections, backwards and forwards, entering and leaving
   phases (inline phaseGraph or phaseResource files) through their input/output nodes. Journal nodes
   (questJournalNodeDefinition) met on the way say which entry is set to which state; the state is the name of
   the journal node's input socket (Active / Inactive / Succeeded / Failed).
   Candidates for the objective active at the hand-over:
     a. an objective set Active before the node (and not closed again before it),
     b. an objective closed (Succeeded/Failed/Inactive) after the node,
     c. an objective set Active in the same questphase file (or the file that runs it) on a branch that does not
        lead to the node, found by an undirected walk from the node.
   The cheapest wins: cost = steps + 15 x questphase files climbed + (a 0, b 3, c 8). Walks climb at most 2 files,
   and only within the same quest folder once they leave the item's file. Bugfix scripts get no c candidates.
   Without any candidate, the nearest quest-level journal entry gives the quest only.
4. Map the journal path to data/gamefiles/journal_pins.json (quest key + objective id) and copy its pins. A path
   whose objective sits under another quest in the cooked journal is re-homed by its phase + objective ids.
5. Hand-overs with no objective (bugfix copies) borrow the one of the regular hand-over of the same item to the same
   target. target_pinned_by lists journal pins whose node ref is the target itself (e.g. #bree, #paco).
"""
import collections
import json
import os
import re
import sys
from multiprocessing import Pool

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ROOT = sys.argv[1] if len(sys.argv) > 1 else r"D:\Tools\cp77_extract\questphase"
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "data", "gamefiles", "quest_item_events.json")
PINS = os.path.join(REPO, "data", "gamefiles", "journal_pins.json")
WEAPONS = os.path.join(REPO, "weapons.json")
TDB_ICONICS = os.path.join(REPO, "data", "gamefiles", "tweakdb_iconics.json")

MAX_HOPS = 80          # graph steps searched each way
MAX_VISIT = 6000       # nodes visited each way
QUALITY_SUFFIX = re.compile(r"_(Common|Uncommon|Rare|Epic|Legendary|Iconic)(Plus|PlusPlus)?$")
ITEM_RE = re.compile(r'"(Items\.[A-Za-z0-9_]+)"')
PHASE_RES_RE = re.compile(r'"phaseResource":\s*\{\s*"DepotPath":\s*\{[^{}]*?"\$value":\s*"([^"]+)"')
# items the TweakDB report does not tag as iconic but that are the iconic in the quest (checked by name)
MANUAL = {"Items.Preset_Hammer_Sasquatch": "sasquatch-s-hammer"}
CONTAINER_WORDS = re.compile(r"loot|stash|container|box|crate|locker|case|chest|bag|safe|cabinet|drawer|table|shelf|"
                             r"trunk|dumpster|wardrobe|fridge|desk|rack|cache|drop|vending|pickup|item|weapon|gun|"
                             r"_dvc|device|ofrenda|altar|grave|coffin|car_|vehicle|corpse|body", re.I)
V_STASH = re.compile(r"v_room_stash|#v_.*stash|player_stash|stash_v\b|v_stash", re.I)
HAND_OVER = {"give_to_player", "inject_into_container", "inject_into_npc", "add_to_npc", "add_to_container",
             "add_to_object", "transfer"}
NPC_NODE_TYPES = ("questCharacterManager", "questEquipItem", "questUseWorkspot", "questMoveOnSpline",
                  "questTeleportPuppet", "questPuppetAIManager", "questTriggerCondition_Puppet")

# ----------------------------------------------------------------------------- items -> our weapons
weapons = json.load(open(WEAPONS, encoding="utf-8"))
weapons = weapons["weapons"] if isinstance(weapons, dict) else weapons
W_BY_ID = {w["id"]: w for w in weapons}
REC2W = {}        # record -> (weapon id, basis)
ICONIC_RECORDS = set()
if os.path.exists(TDB_ICONICS):
    tdb = json.load(open(TDB_ICONICS, encoding="utf-8"))
    for m in tdb.get("our_weapons", {}).get("mapping", []):
        for r in m.get("primary_records") or []:
            REC2W[r] = (m["id"], "tweakdb")
        for r in m.get("records") or []:
            REC2W.setdefault(r, (m["id"], "tweakdb (npc/tier copy)"))
    ICONIC_RECORDS = {r["record"] for r in tdb.get("records", [])}
for r, wid in MANUAL.items():
    REC2W.setdefault(r, (wid, "manual (not tagged iconic in TweakDB)"))


def our_weapon(item):
    hit = REC2W.get(item)
    if not hit:
        base = QUALITY_SUFFIX.sub("", item)
        if base != item and base in REC2W:
            hit = (REC2W[base][0], REC2W[base][1] + ", tier suffix stripped")
    return hit


def is_candidate(item):
    if not isinstance(item, str):
        return False
    return item.startswith("Items.Preset_") or "recipe" in item.lower() or item in ICONIC_RECORDS or item in REC2W


# ----------------------------------------------------------------------------- journal pins
PINS_J = json.load(open(PINS, encoding="utf-8"))
# Quest scripts sometimes name an objective under another quest than the cooked journal does (e.g. the scripts say
# q304_stadium/07a_songbird_escape/04_escape_the_stadium, the journal has it under q304_deal). Index the journal
# tree (quest > phase > objective) so such paths can be re-homed by their phase + objective ids.
JOURNALS = [os.path.join(os.path.dirname(ROOT.rstrip("\\/")), p) for p in
            ("base/journal/cooked_journal.journal.json", "ep1/journal/cooked_journal.journal.json")]
PHASE_OBJ = collections.defaultdict(set)   # (phase id, objective id) -> quest ids
OBJ_QUESTS = collections.defaultdict(set)  # objective id -> quest ids
for q_, qv_ in PINS_J.items():
    for o_ in qv_.get("objectives") or {}:
        OBJ_QUESTS[o_].add(q_)


def _index_journal(o, quest=None, phase=None):
    if isinstance(o, dict):
        t = o.get("$type")
        if t == "gameJournalQuest":
            quest, phase = o.get("id"), None
        elif t == "gameJournalQuestPhase":
            phase = o.get("id")
        elif t == "gameJournalQuestObjective" and quest:
            PHASE_OBJ[(phase, o.get("id"))].add(quest)
        for v in o.values():
            _index_journal(v, quest, phase)
    elif isinstance(o, list):
        for v in o:
            _index_journal(v, quest, phase)


for _jf in JOURNALS:
    if os.path.exists(_jf):
        _index_journal(json.load(open(_jf, encoding="utf-8"))["Data"]["RootChunk"])


def journal_lookup(path, cls):
    """journal realPath -> (quest key, objective id or None)"""
    segs = [s for s in path.split("/") if s]
    qi = max((i for i, s in enumerate(segs) if s in PINS_J), default=None)
    if qi is None:
        return None, None
    q = segs[qi]
    objs = PINS_J[q].get("objectives", {})
    rest = segs[qi + 1:]
    if cls == "gameJournalQuestObjective" and rest and rest[-1] in objs:
        return q, rest[-1]
    if cls == "gameJournalQuestMapPin" and len(rest) >= 2 and rest[-2] in objs:
        return q, rest[-2]
    if cls in ("gameJournalQuestObjective", "gameJournalQuestMapPin"):
        oi = len(rest) - (1 if cls == "gameJournalQuestObjective" else 2)
        if oi >= 0:
            obj, phase = rest[oi], rest[oi - 1] if oi >= 1 else None
            homes = [h for h in PHASE_OBJ.get((phase, obj), ()) if obj in (PINS_J.get(h) or {}).get("objectives", {})]
            if len(homes) != 1:
                homes = [h for h in OBJ_QUESTS.get(obj, ()) if h.split("_")[0] == q.split("_")[0]]
            if len(homes) == 1:
                return homes[0], obj
    for s in reversed(rest):
        if s in objs and cls not in ("gameJournalQuestPhase", "gameJournalQuest", "gameJournalQuestDescription"):
            return q, s
    return q, None


# ----------------------------------------------------------------------------- helpers on WolvenKit JSON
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
    """every dict under o (handles resolved) for which pred(dict) is true; does not enter phaseGraph"""
    if depth > 40:
        return out
    if isinstance(o, dict):
        o = deref(o, H) if ("HandleRefId" in o or ("Data" in o and "HandleId" in o)) else o
        if not isinstance(o, dict):
            return out
        if pred(o):
            out.append(o)
        for k, v in o.items():
            if k in ("phaseGraph", "sockets"):
                continue
            find_all(v, pred, H, out, depth + 1)
    elif isinstance(o, list):
        for v in o:
            find_all(v, pred, H, out, depth + 1)
    return out


def ent_ref(u):
    """questUniversalRef / gameEntityReference / NodeRef -> (ref, names, is_player)"""
    if u is None:
        return "0", [], False
    if isinstance(u, str):
        return u, [], False
    t = u.get("$type")
    if t == "NodeRef":
        return val(u) or "0", [], False
    if t in ("questUniversalRef", "questObservableUniversalRef"):
        pl = bool(u.get("mainPlayerObject")) or bool(u.get("refLocalPlayer"))
        r, n, _ = ent_ref(u.get("entityReference"))
        return r, n, pl
    if t == "gameEntityReference":
        names = [val(x) for x in u.get("names") or []]
        return val(u.get("reference")) or "0", [n for n in names if n and n != "None"], False
    return "0", [], False


# ----------------------------------------------------------------------------- per-file graph
class QFile:
    """Compact quest graph of one questphase file. Node key = (file, graph path tuple, node id)."""

    def __init__(self, rel):
        self.rel = rel
        d = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))
        H = {}
        register(d, H)
        self.H = H
        self.nodes = {}                      # key -> info dict
        self.preds = collections.defaultdict(list)   # key -> [(src key, src sock, dst sock)]
        self.succs = collections.defaultdict(list)
        self.io = collections.defaultdict(lambda: {"in": [], "out": []})   # gpath -> input/output node keys
        self.ext_phase = collections.defaultdict(list)  # child rel -> [phase node keys]
        self.item_nodes = []                 # (key, raw node)
        self.npc_refs = set()
        sock_owner, conns = {}, {}
        rc = d["Data"]["RootChunk"]
        g = deref(rc.get("graph"), H)
        self._graph(g, (), sock_owner, conns)
        for c in conns.values():
            s = c.get("source") or {}
            t = c.get("destination") or {}
            sid = s.get("HandleId") or s.get("HandleRefId")
            tid = t.get("HandleId") or t.get("HandleRefId")
            if sid in sock_owner and tid in sock_owner:
                (sk, sn), (tk, tn) = sock_owner[sid], sock_owner[tid]
                self.preds[tk].append((sk, sn, tn))
                self.succs[sk].append((tk, sn, tn))
        for k, n in self.nodes.items():
            n["in_connected"] = sorted({tn for (_, _, tn) in self.preds.get(k, [])})

    def _graph(self, g, gp, sock_owner, conns):
        H = self.H
        for nh in (g or {}).get("nodes", []):
            n = deref(nh, H)
            if not isinstance(n, dict):
                continue
            key = (self.rel, gp, n.get("id"))
            t = n.get("$type", "")
            info = {"t": t, "sock": val(n.get("socketName")), "journal": [], "jcond": [], "scene": None, "child": None}
            for s in n.get("sockets") or []:
                sid = s.get("HandleId") or s.get("HandleRefId")
                sd = H.get(sid) or {}
                sock_owner[sid] = (key, val(sd.get("name")))
                for c in sd.get("connections") or []:
                    cid = c.get("HandleId") or c.get("HandleRefId")
                    cd = H.get(cid)
                    if cd:
                        conns[cid] = cd
            if t == "questInputNodeDefinition":
                self.io[gp]["in"].append(key)
            elif t == "questOutputNodeDefinition":
                self.io[gp]["out"].append(key)
            elif t == "questPhaseNodeDefinition":
                pg = deref(n.get("phaseGraph"), H) if n.get("phaseGraph") else None
                res = val(n.get("phaseResource"))
                if pg:
                    info["child"] = ("inline", gp + (n.get("id"),))
                    self._graph(pg, gp + (n.get("id"),), sock_owner, conns)
                elif res and res != "0":
                    rel = res.replace("\\", "/") + ".json"
                    info["child"] = ("ext", rel)
                    self.ext_phase[rel].append(key)
            elif t == "questJournalNodeDefinition":
                for p in find_all(n.get("type"), lambda o: o.get("$type") == "gameJournalPath", H, []):
                    info["journal"].append((val(p.get("className")), p.get("realPath") or val(p.get("editorPath"))))
                jt = deref(n.get("type"), H) or {}
                info["jtype"] = jt.get("$type")
                if jt.get("newEntryState"):          # questJournalBulkUpdate_NodeType: state is a field, not a socket
                    info["jstate"] = str(val(jt["newEntryState"]))
            elif t == "questSceneNodeDefinition":
                info["scene"] = val(n.get("sceneFile"))
            if t in ("questConditionNodeDefinition", "questPauseConditionNodeDefinition"):
                for c in find_all(n.get("condition"), lambda o: o.get("$type") == "questJournalEntryState_ConditionType", H, []):
                    p = deref(c.get("path"), H) or {}
                    info["jcond"].append((val(p.get("className")), p.get("realPath"), c.get("state"), c.get("inverted")))
            if t.startswith(NPC_NODE_TYPES) or "questCharacter" in json.dumps(n.get("condition") or {})[:200]:
                for e in find_all(n, lambda o: o.get("$type") == "gameEntityReference", H, []):
                    r = val(e.get("reference"))
                    if r and r != "0":
                        self.npc_refs.add(r)
            body = json.dumps({k: v for k, v in n.items() if k not in ("phaseGraph", "sockets")})
            if t != "questPhaseNodeDefinition" and any(is_candidate(i) for i in ITEM_RE.findall(body)):
                self.item_nodes.append((key, n))
            self.nodes[key] = info


FILES = {}
PARENTS = collections.defaultdict(set)   # child rel -> parent rels


def qfile(rel):
    if rel not in FILES:
        FILES[rel] = QFile(rel) if os.path.exists(os.path.join(ROOT, rel)) else None
    return FILES[rel]


def node(key):
    f = qfile(key[0])
    return f.nodes.get(key) if f else None


def owners(key):
    """phase nodes that run the graph holding key"""
    rel, gp, _ = key
    if gp:
        return [(rel, gp[:-1], gp[-1])]
    out = []
    for p in sorted(PARENTS.get(rel, ())):
        pf = qfile(p)
        if pf:
            out.extend(pf.ext_phase.get(rel, []))
    return out


def enter(key, sock, side):
    """key is a phase node reached on socket sock: step into its graph ('out' = from its outputs, going back)"""
    info = node(key)
    if not info or not info.get("child"):
        return [key]
    kind, ref = info["child"]
    if kind == "inline":
        io = qfile(key[0]).io.get(ref, {"in": [], "out": []})
    else:
        cf = qfile(ref)
        if not cf:
            return [key]
        io = cf.io.get((), {"in": [], "out": []})
    cand = io[side]
    match = [k for k in cand if node(k).get("sock") == sock]
    return match or cand or [key]


def step(key, back):
    """neighbours of key against (back=True) or along the flow: [(node, file depth change at end, lowest file depth
    change on the way)]. Entering a phase stored in another questphase file = +1; leaving a file's root graph through
    its input/output node to the phase node (in a parent file) that runs it = -1. Inline phases do not count."""
    f = qfile(key[0])
    info = f.nodes[key]
    res = []

    def ent(o, s_src, s_dst, base):
        ks = enter(o, s_src, "out") if back else enter(o, s_dst, "in")
        return [(k, base + (1 if k[0] != o[0] else 0), min(base, 0)) for k in ks]

    edges = f.preds.get(key, []) if back else f.succs.get(key, [])
    for (o, s_src, s_dst) in edges:
        res += ent(o, s_src, s_dst, 0)
    boundary = "questInputNodeDefinition" if back else "questOutputNodeDefinition"
    if info["t"] == boundary:
        for p in owners(key):
            pf = qfile(p[0])
            pe = pf.preds.get(p, []) if back else pf.succs.get(p, [])
            sel = [e for e in pe if (e[2] if back else e[1]) == info["sock"]] or pe
            for (o, s_src, s_dst) in sel:
                res += ent(o, s_src, s_dst, -1 if p[0] != key[0] else 0)
    return res


def walk(start, back):
    """BFS; returns journal hits [(dist, key, entries, states, up)], journal-condition hits, scenes.
    up = how many questphase files above the item's own file the walk had climbed to reach the node"""
    seen = {start: (0, 0, 0)}     # node -> (distance, relative depth, levels climbed)
    q = collections.deque([start])
    hits, conds, scenes = [], [], []
    while q and len(seen) < MAX_VISIT:
        k = q.popleft()
        d, rel, up = seen[k]
        if d >= MAX_HOPS:
            continue
        for n, dend, dmin in step(k, back):
            if n in seen or node(n) is None:
                continue
            nup = max(up, -(rel + dmin))
            seen[n] = (d + 1, rel + dend, nup)
            q.append(n)
            info = node(n)
            if info["journal"]:
                if info.get("jstate"):
                    states = [info["jstate"]]
                elif back:
                    states = [s for s in info["in_connected"] if s not in ("CutDestination", "In")] or ["?"]
                else:
                    states = (sorted({tn for (sk, _, tn) in qfile(n[0]).preds.get(n, []) if sk == k})
                              or [s for s in info["in_connected"] if s not in ("CutDestination", "In")] or ["?"])
                hits.append((d + 1, n, info["journal"], states, nup))
            if info["jcond"]:
                conds.append((d + 1, n, info["jcond"]))
            if info["scene"]:
                scenes.append((d + 1, n, info["scene"]))
    return hits, conds, scenes


CLOSE = {"Succeeded", "Failed", "Inactive"}
MAX_UP = 2           # journal nodes more than this many questphase files above the item's file are ignored
# ranking: cost = steps + UP_COST * files climbed + KIND_COST[kind]
UP_COST = 15
KIND_COST = {"before": 0, "after": 3, "parallel": 8}


def family(rel):
    """quest folder of a questphase file: up to the first qNNN/sqNNN/mqNNN segment, else the first 4 segments"""
    segs = rel.split("/")
    for i, s in enumerate(segs[:-1]):
        if re.match(r"^(q|sq|mq)\d{3}", s):
            return "/".join(segs[:i + 1])
    return "/".join(segs[:4])


def scope_objectives(start, scope_rel, scope_gp):
    """journal objectives set Active inside one phase graph (and its inline sub-phases), nearest first by an
    undirected walk from start that stays inside that graph"""
    seen = {start: 0}
    q = collections.deque([start])
    out = []
    while q and len(seen) < MAX_VISIT:
        k = q.popleft()
        for back in (True, False):
            for n, _, _ in step(k, back):
                if n in seen or n[0] != scope_rel or n[1][:len(scope_gp)] != scope_gp:
                    continue
                seen[n] = seen[k] + 1
                q.append(n)
                info = node(n)
                if info["journal"] and ("Active" in info["in_connected"] or info.get("jstate") == "Active"):
                    for cls, p in info["journal"]:
                        if cls == "gameJournalQuestObjective" and journal_lookup(p, cls)[1]:
                            out.append((seen[n], n, p, cls))
    return out


def choose(item_key, back, fwd):
    """pick the objective active at the item node: (path, class, basis, journal node key, confidence)"""
    fam = family(item_key[0])

    def ok(k, up):
        return up <= MAX_UP and (up == 0 or family(k[0]) == fam)

    cands = []   # (cost, kind, distance, files up, path, class, basis, key)

    def add(kind, d, up, p, cls, basis, k):
        cands.append((d + UP_COST * up + KIND_COST[kind], kind, d, up, p, cls, basis, k))

    closed_before = {}
    for d, k, ents, st, up in back:
        for cls, p in ents:
            if CLOSE & set(st) and "Active" not in st:
                closed_before.setdefault(p, d)
    for d, k, ents, st, up in back:
        for cls, p in ents:
            if ok(k, up) and cls == "gameJournalQuestObjective" and "Active" in st and closed_before.get(p, 1e9) > d:
                add("before", d, up, p, cls, "objective set Active %d steps before (%d files up)" % (d, up), k)
    for d, k, ents, st, up in fwd:
        for cls, p in ents:
            if ok(k, up) and cls == "gameJournalQuestObjective" and CLOSE & set(st):
                add("after", d, up, p, cls, "objective %s %d steps after (%d files up)" % ("/".join(st), d, up), k)
    # same questphase file (or the phase file that runs it), on a branch that does not lead to the item
    level, starts = 0, [item_key]
    while starts and level <= MAX_UP:
        for s in starts:
            # bugfix scripts bundle fixes for many quests: a parallel branch there says nothing
            if (level and family(s[0]) != fam) or "bugfix" in s[0]:
                continue
            for d, k, p, cls in scope_objectives(s, s[0], ())[:1]:
                add("parallel", d, level, p, cls, "objective set Active on a parallel branch %d steps away (%d files up)" % (d, level), k)
        starts = sorted({o for s in starts for o in owners((s[0], (), s[2]))})
        level += 1
    if cands:
        cost, kind, d, up, p, cls, basis, k = min(cands, key=lambda c: c[:3])
        conf = "high" if kind != "parallel" and up == 0 and d <= 20 else "medium" if cost <= 45 else "low"
        return p, cls, basis, k, conf
    allhits = sorted([(d, 0, k, e, up) for d, k, e, _, up in back] + [(d, 1, k, e, up) for d, k, e, _, up in fwd], key=lambda x: (x[4], x[0], x[1]))
    for d, side, k, ents, up in allhits:
        if not ok(k, up):
            continue
        for cls, p in ents:
            q, _ = journal_lookup(p, cls)
            if q:
                return p, cls, "nearest journal entry, quest only (%s, %d steps %s, %d files up)" % (
                    cls, d, "after" if side else "before", up), k, "low"
    return None, None, "no journal node within %d questphase files up" % MAX_UP, None, None


# ----------------------------------------------------------------------------- item node -> events
def target_kind(ref, names, is_player, f, inject):
    if is_player:
        return "player"
    if V_STASH.search(ref or ""):
        return "v_stash"
    if ref in f.npc_refs or names or (ref or "").endswith("_com"):
        return "npc"
    tail = (ref or "").rsplit("/", 1)[-1]
    if CONTAINER_WORDS.search(tail):
        return "container"
    if inject:
        return "npc?"    # short person-like ref, e.g. #paco, #kruger
    return "object?"


def events_of(f, key, n):
    H = f.H
    t = n.get("$type")
    out = []

    def add(item, etype, ref="0", names=(), qty=None, extra=""):
        if is_candidate(item):
            out.append({"item": item, "event_type": etype, "target_ref": ref, "target_names": list(names),
                        "quantity": qty, "detail": extra})

    kept = set()    # items only named in "ignore" lists (kept through a remove-all / transfer-all): no event
    if t == "questItemManagerNodeDefinition":
        ty = deref(n.get("type"), H) or {}
        tt = ty.get("$type")
        for p in ty.get("params") or []:
            p = deref(p, H) or {}
            if tt == "questAddRemoveItem_NodeType":
                # nodeType: AddItem | RemoveByItemID | RemoveByTag | RemoveAll
                nt = str(val(p.get("nodeType")))
                item = val(p.get("itemID"))
                kept.update(val(x) for x in p.get("itemIDsToIgnoreOnRemove") or [])
                r, nm, pl = ent_ref(deref(p.get("entityRef"), H))
                if r == "0" and not pl:
                    r, nm, _ = ent_ref(p.get("objectRef"))
                pl = pl or bool(p.get("isPlayer"))
                k = target_kind(r, nm, pl, f, False)
                if nt != "AddItem":
                    et = "remove_from_player" if k == "player" else "remove"
                else:
                    et = {"player": "give_to_player", "v_stash": "add_to_v_stash", "npc": "add_to_npc",
                          "container": "add_to_container"}.get(k, "add_to_object")
                add(item, et, "player" if k == "player" else r, nm, p.get("quantity"),
                    nt + (", notify" if p.get("sendNotification") else ", silent") + (" (target kind guessed)" if k.endswith("?") else ""))
            elif tt == "questInjectLoot_NodeType":
                r, nm, pl = ent_ref(deref(p.get("objectRef"), H))
                k = target_kind(r, nm, pl, f, True)
                for op in p.get("lootOperations") or []:
                    op = deref(op, H) or {}
                    item = val(op.get("itemTDBID"))
                    if op.get("operationType") not in (None, "Inject"):
                        et = "remove_loot"
                    else:
                        et = {"player": "give_to_player", "v_stash": "add_to_v_stash", "npc": "inject_into_npc",
                              "npc?": "inject_into_npc", "container": "inject_into_container"}.get(k, "inject_into_container")
                    add(item, et, r, nm, op.get("quantity"), "inject loot" + (" (NPC/container guessed from the ref name)" if k.endswith("?") else ""))
            elif tt == "questSetItemTags_NodeType":
                r, nm, pl = ent_ref(deref(p.get("objectRef"), H))
                add(val(p.get("itemId")), "set_item_tags", "player" if pl else r, nm, None,
                    ("add" if p.get("addTags") else "remove") + " tags " + str(val(p.get("tags"))))
            elif tt == "questTransferItem_NodeType":
                gr = ent_ref(deref(p.get("giver"), H))
                rr = ent_ref(deref(p.get("receiver"), H))
                for op in p.get("itemOperations") or []:
                    op = deref(op, H) or {}
                    add(val(op.get("itemID") or op.get("itemTDBID")), "transfer", rr[0] if not rr[2] else "player", rr[1], op.get("quantity"),
                        "from %s" % ("player" if gr[2] else gr[0]))
                # items only named in transferAllOperation.itemIDsToIgnore stay where they are: not an event
                ta = deref(p.get("transferAllOperation"), H) or {}
                kept.update(val(x) for x in ta.get("itemIDsToIgnore") or [])
    elif t == "questEquipItemNodeDefinition":
        prm = deref(n.get("params"), H) or {}
        r, nm, pl = ent_ref(deref(n.get("entityReference"), H))
        pl = pl or bool(prm.get("isPlayer"))
        add(val(prm.get("itemId")), "equip_player" if pl else "equip_npc", "player" if pl else r, nm, None, str(prm.get("type")))
    elif t == "questCharacterManagerNodeDefinition":
        for s in find_all(n.get("type"), lambda o: o.get("$type") == "questCharacterManagerCombat_EquipWeapon", H, []):
            r, nm, pl = ent_ref(deref(n.get("puppetRef") or (deref(n.get("type"), H) or {}).get("puppetRef"), H))
            add(val(s.get("weaponID")), "equip_npc", r, nm, None, "combat equip" if s.get("equip") else "combat unequip")
    elif t in ("questConditionNodeDefinition", "questPauseConditionNodeDefinition"):
        for c in find_all(n.get("condition"), lambda o: o.get("$type") in ("questInventory_ConditionType",
                          "questCharacterEquippedWeapon_ConditionType", "questCharacterEquippedItem_ConditionType"), H, []):
            item = val(c.get("itemID") or c.get("weaponID"))
            r, nm, pl = ent_ref(c.get("objectRef") or c.get("puppetRef"))
            # questCharacterEquippedWeapon_ConditionType has no target field: it checks the player
            pl = pl or bool(c.get("isPlayer")) or ("puppetRef" not in c and "objectRef" not in c)
            if c["$type"] == "questInventory_ConditionType":
                add(item, "inventory_check", "player" if pl else r, nm, c.get("quantity"),
                    "%s %s" % (c.get("comparisonType"), c.get("quantity")))
            else:
                add(item, "equipped_check", "player" if pl else r, nm, None, c["$type"].replace("_ConditionType", ""))
    elif t == "questCheckpointNodeDefinition":
        for i in n.get("additionalEndGameRewardsTweak") or []:
            add(val(i), "endgame_reward", "player", (), None, "end-game save reward")
    if not out:
        body = json.dumps({k: v for k, v in n.items() if k not in ("phaseGraph", "sockets")})
        for i in sorted(set(ITEM_RE.findall(body)) - kept):
            add(i, "other", "0", (), None, t)
    return out


# ----------------------------------------------------------------------------- scan
def scan(rel):
    s = open(os.path.join(ROOT, rel), encoding="utf-8").read()
    # raw JSON text: path separators are escaped ("ep1\\quest\\...")
    kids = sorted({re.sub(r"\\+", "/", p) + ".json" for p in PHASE_RES_RE.findall(s)})
    return rel, kids, any(is_candidate(i) for i in set(ITEM_RE.findall(s)))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rels = sorted(os.path.relpath(os.path.join(r, x), ROOT).replace("\\", "/")
                  for r, _, fs in os.walk(ROOT) for x in fs if x.endswith(".questphase.json"))
    with Pool(min(8, os.cpu_count() or 2)) as pool:
        res = pool.map(scan, rels, chunksize=8)
    cand = []
    for rel, kids, has in res:
        for k in kids:
            PARENTS[k].add(rel)
        if has:
            cand.append(rel)
    print("questphase files %d | with candidate items %d | phase links %d" % (len(rels), len(cand), sum(len(v) for v in PARENTS.values())))

    pin_by_ref = collections.defaultdict(list)    # pin node ref (and its last #segment) -> objectives pinning it
    for qk, qv in PINS_J.items():
        for ok_, ov in (qv.get("objectives") or {}).items():
            for p in ov.get("pins") or []:
                r = p.get("ref")
                if r and r != "0":
                    e = {"quest": qk, "objective": ok_, "text": ov.get("text"), "ref": r, "pos": p.get("pos")}
                    pin_by_ref[r].append(e)
                    if "/#" in r:
                        pin_by_ref[r.rsplit("/", 1)[-1]].append(e)

    def keystr(k):
        return ("%s#%s" % (k[0], "/".join(str(x) for x in k[1] + (k[2],)))) if k else None

    rows = []
    for rel in cand:
        f = qfile(rel)
        for key, n in f.item_nodes:
            evs = events_of(f, key, n)
            if not evs:
                continue
            back, bconds, bscenes = walk(key, True)
            fwd, _, fscenes = walk(key, False)
            back.sort(key=lambda h: h[0])
            fwd.sort(key=lambda h: h[0])
            path, cls, basis, jkey, conf = choose(key, back, fwd)
            q, obj = journal_lookup(path, cls) if path else (None, None)
            qinfo = PINS_J.get(q) or {}
            oinfo = (qinfo.get("objectives") or {}).get(obj) or {}
            ctx = {
                "before": [{"steps": d, "levels_up": up, "path": p, "class": c, "state": st} for d, _, ents, st, up in back[:4] for c, p in ents][:4],
                "after": [{"steps": d, "levels_up": up, "path": p, "class": c, "state": st} for d, _, ents, st, up in fwd[:3] for c, p in ents][:3],
                "conditions_before": [{"steps": d, "path": p, "state": s, "inverted": inv} for d, _, cs in bconds[:3] for (_, p, s, inv) in cs][:3],
                "scene_before": [{"steps": d, "scene": s} for d, _, s in bscenes[:2]],
                "scene_after": [{"steps": d, "scene": s} for d, _, s in fscenes[:2]],
            }
            for e in evs:
                ow = our_weapon(e["item"])
                w = W_BY_ID.get(ow[0]) if ow else None
                notes = [e["detail"]] if e["detail"] else []
                if "bugfix" in rel:
                    notes.append("bugfix script (re-gives/repairs state for old saves)")
                if "/test/" in rel or "/debug/" in rel:
                    notes.append("test/debug script, not shipped gameplay")
                if e["event_type"] == "add_to_v_stash":
                    notes.append("V's stash: not a pickup location")
                # "Side Job: Shoot to Thrill" vs journal title "Shoot to Thrill"; "Gig: X" vs "Gig: X"
                ours = (w["loc"].get("job") or "").split(" (")[0].split(": ", 1)[-1].strip().lower() if w else ""
                theirs = (qinfo.get("title") or "").split(": ", 1)[-1].strip().lower()
                job_match = bool(ours and theirs and ours == theirs)
                if w and q and qinfo.get("title") and w["loc"].get("job") and not job_match:
                    notes.append("journal job differs from our job (%s)" % w["loc"]["job"])
                tr = e["target_ref"]
                pinned = pin_by_ref.get(tr, []) if tr not in ("player", "0", None) else []
                rows.append({
                    "item": e["item"],
                    "our_weapon": w["name"] if w else None,
                    "our_weapon_id": w["id"] if w else None,
                    "item_mapping": ow[1] if ow else None,
                    "event_type": e["event_type"],
                    "hand_over": e["event_type"] in HAND_OVER,
                    "questphase_file": rel,
                    "node": "/".join(str(x) for x in key[1] + (key[2],)),
                    "target_ref": tr,
                    "target_names": e["target_names"],
                    "quantity": e["quantity"],
                    "journal_quest": q,
                    "journal_quest_title": qinfo.get("title"),
                    "job_matches_ours": job_match,
                    "journal_objective": obj,
                    "objective_text": oinfo.get("text"),
                    "objective_pins": [{"ref": p["ref"], "pos": p["pos"]} for p in oinfo.get("pins", [])],
                    "journal_path": path,
                    "journal_basis": basis,
                    "journal_confidence": conf,
                    "journal_node": keystr(jkey),
                    "target_pinned_by": pinned[:8],
                    "journal_context": ctx,
                    "notes": "; ".join(notes),
                })
    # a hand-over with no objective found, or a bugfix copy with a weak one, borrows the objective of the regular
    # script hand-over of the same item to the same target
    for r in rows:
        weak = not r["journal_objective"] or ("bugfix" in r["questphase_file"] and r["journal_confidence"] == "low")
        if not weak or not r["hand_over"] or r["target_ref"] in ("player", "0", None):
            continue
        for o in rows:
            if (o is not r and o["journal_objective"] and o["item"] == r["item"] and o["target_ref"] == r["target_ref"]
                    and "bugfix" not in o["questphase_file"] and o["journal_confidence"] in ("high", "medium")):
                for k in ("journal_quest", "journal_quest_title", "journal_objective", "objective_text", "objective_pins", "journal_path"):
                    r[k] = o[k]
                r["journal_basis"] = "same item and target as %s node %s" % (o["questphase_file"], o["node"])
                r["journal_confidence"] = "medium" if o["journal_confidence"] in ("high", "medium") else "low"
                break
    # a give that the same script guards with an inventory check of the same item is usually a give-back
    checked = {(r["questphase_file"], r["item"]) for r in rows if r["event_type"] == "inventory_check"}
    for r in rows:
        if r["event_type"] == "give_to_player" and (r["questphase_file"], r["item"]) in checked:
            r["notes"] = "; ".join(x for x in (r["notes"], "same script also checks V's inventory for this item (a give-back, or a guard against giving it twice)") if x)
        if r["questphase_file"] == "ep1/quest/ep1.questphase.json":
            r["notes"] = "; ".join(x for x in (r["notes"], "Phantom Liberty start hub (skip-ahead / standalone start loadout)") if x)
    rows.sort(key=lambda r: (r["our_weapon"] is None, r["our_weapon"] or "", r["item"], not r["hand_over"], r["questphase_file"], r["node"]))
    by_type = collections.Counter(r["event_type"] for r in rows)
    covered = sorted({r["our_weapon_id"] for r in rows if r["our_weapon_id"]})

    # per weapon: what the scripts do with it, and the best hand-over to pin (regular script, best confidence)
    rank = {"high": 0, "medium": 1, "low": 2, None: 3}
    by_weapon = {}
    for wid in covered:
        rs = [r for r in rows if r["our_weapon_id"] == wid]
        # test/debug scripts never count; prefer the job we list, then regular scripts, then confidence
        ho = [r for r in rs if r["hand_over"] and "/test/" not in r["questphase_file"] and "/debug/" not in r["questphase_file"]]
        ho.sort(key=lambda r: (not r["job_matches_ours"], "bugfix" in r["questphase_file"], "give-back" in r["notes"],
                               rank[r["journal_confidence"]], r["questphase_file"]))
        best = ho[0] if ho else None
        by_weapon[wid] = {
            "name": W_BY_ID[wid]["name"],
            "our_job": W_BY_ID[wid]["loc"].get("job"),
            "events": dict(sorted(collections.Counter(r["event_type"] for r in rs).items())),
            "best_hand_over": {k: best[k] for k in ("item", "event_type", "questphase_file", "node", "target_ref", "journal_quest",
                                                    "journal_quest_title", "job_matches_ours", "journal_objective", "objective_text", "objective_pins",
                                                    "journal_confidence", "notes")} if best else None,
        }
    out = {
        "source": {
            "questphase_root": ROOT,
            "journal_pins": "data/gamefiles/journal_pins.json",
            "item_mapping": "data/gamefiles/tweakdb_iconics.json" if os.path.exists(TDB_ICONICS) else "manual only",
            "script": "tools/gamefiles/quest_items.py",
            "candidates": "Items.Preset_*, *Recipe*, and every record tweakdb_iconics.json lists for an iconic",
            "event_types": {
                "give_to_player": "AddItem to the player (or loot injected into the player)",
                "inject_into_container / inject_into_npc": "questInjectLoot into a world container / an NPC's loot",
                "add_to_npc / add_to_container / add_to_object": "AddItem to an NPC's or object's inventory",
                "add_to_v_stash": "AddItem to #v_room_stash (V's stash, not a pickup place)",
                "remove / remove_from_player / remove_loot": "RemoveByItemID / RemoveByTag / RemoveAll, or a loot Remove operation",
                "inventory_check / equipped_check": "conditions only",
                "equip_player / equip_npc": "equip node or combat equip-weapon",
                "set_item_tags": "adds/removes tags such as Quest (makes the item sellable/droppable or not)",
                "transfer": "questTransferItem item operation",
                "endgame_reward": "questCheckpointNodeDefinition.additionalEndGameRewardsTweak",
            },
            "journal_basis": "nearest objective by cost = steps + 15 x questphase files climbed + kind (set Active before: 0, "
                             "closed after: 3, set Active on a parallel branch of the same file: 8); else the nearest quest-level "
                             "entry. Confidence high = connected, same file, <= 20 steps; medium = cost <= 45.",
            "target_pinned_by": "journal map pins whose node ref is the hand-over target (e.g. #bree, #paco)",
        },
        "summary": {
            "events": len(rows),
            "by_event_type": dict(sorted(by_type.items())),
            "hand_overs": sum(1 for r in rows if r["hand_over"]),
            "events_with_our_weapon": sum(1 for r in rows if r["our_weapon_id"]),
            "our_weapons_covered": len(covered),
            "our_weapons_with_hand_over": sum(1 for v in by_weapon.values() if v["best_hand_over"]),
            "with_objective": sum(1 for r in rows if r["journal_objective"]),
            "with_objective_pin_ref": sum(1 for r in rows if any(p["ref"] not in ("0", None) for p in r["objective_pins"])),
            "with_objective_pin_pos": sum(1 for r in rows if any(p["pos"] for p in r["objective_pins"])),
        },
        "by_weapon": by_weapon,
        "events": rows,
    }
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(json.dumps(out["summary"], indent=1, ensure_ascii=False))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
