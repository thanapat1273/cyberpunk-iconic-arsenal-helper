"""Where scenes (.scene) hand over iconic weapons: scene event -> questphase scene node that plays the scene ->
sceneLocation (world anchor) + active journal objective -> map pins.

usage: python -I tools/gamefiles/scene_items.py [<scenes_root>] [<questphase_root>] [<out.json>]
  <scenes_root>      WolvenKit (nightly) JSON of every *.scene, next to the .scene files (default D:\\Tools\\cp77_extract\\scenes\\raw)
  <questphase_root>  WolvenKit JSON of every *.questphase (default D:\\Tools\\cp77_extract\\questphase)
  <out.json>         default data/gamefiles/scene_item_events.json
Also reads data/gamefiles/tweakdb_iconics.json, journal_pins.json, weapons.json (through quest_items.py) and, when
present, the world index D:\\Tools\\cp77_extract\\world\\index\\{refs,ids}.jsonl and D:\\Tools\\cp77_extract\\refindex_quest.json
(node ref -> position). Game files are only read.

How it works
1. Scan every scene JSON for TweakDB ids of iconic weapons (any record tweakdb_iconics.json lists for one of our
   weapons, its quality copies and its crafting specs) and for loot-token nodes. Old copies under scenes\\versions\\
   are skipped unless a quest plays them.
2. In each hit, classify every place the item appears:
     scene graph scnQuestNode -> quest node (same classification as quest_items.py: questAddRemoveItem AddItem /
       Remove, questInjectLoot, questTransferItem, questSetItemTags, questEquipItem, inventory/equipped conditions)
     questLootTokenManager_NodeType (enables / unseals a world pickup; the item is read from the world index, or
       inferred from the same scene when the token's name says weapon)
     questDropItemFromSlot_NodeType (an NPC drops what is in its weapon slot; item inferred from an equip of that NPC)
     scnChoiceNode option conditions, scnSectionNode events (equip to performer, workspot item overrides),
     scnPropDef (spawned prop / prop taken from a performer's inventory)
   gives_to_player is true only for an item put into V's inventory (AddItem to the player, transfer to the player).
   hand_over says how V gets it: direct | loot (injected into a container / NPC) | world_pickup (loot token, NPC drop)
   | v_stash | null.
3. Every questphase questSceneNodeDefinition is indexed by its sceneFile (path, or FNV1a64 hash when WolvenKit wrote a
   number). For each scene node that plays a hit scene, take its sceneLocation NodeRef and walk the quest graph back
   to the active journal objective with quest_items.py (walk / choose / journal_lookup).
4. NodeRefs (sceneLocation, loot tokens, objective pins without a position) are resolved through the world index:
   exact ref first, then the global part after the last '#' segment.
"""
import collections
import json
import os
import re
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
SCENES = sys.argv[1] if len(sys.argv) > 1 else r"D:\Tools\cp77_extract\scenes\raw"
QP_ROOT = sys.argv[2] if len(sys.argv) > 2 else r"D:\Tools\cp77_extract\questphase"
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(REPO, "data", "gamefiles", "scene_item_events.json")
TDB = os.path.join(REPO, "data", "gamefiles", "tweakdb_iconics.json")
# questphase files the main root lacks (2.x additions such as mq061, mq062, jackie_gun_fix), converted with the
# WolvenKit nightly; used only for files missing from QP_ROOT
QP_EXTRA = r"D:\Tools\cp77_extract\scenes\qp_extra"
WORLD = r"D:\Tools\cp77_extract\world\index"
QUEST_REFIDX = r"D:\Tools\cp77_extract\refindex_quest.json"

ITEM_RE = re.compile(r'"((?:Items|Weapons)\.[A-Za-z0-9_]+)"')
TOKEN_RE = re.compile(r'"tokenNodeRef":\s*\{[^{}]*?"\$value":\s*"([^"]+)"')
PHASE_RES_RE = re.compile(r'"phaseResource":\s*\{\s*"DepotPath":\s*\{[^{}]*?"\$value":\s*"([^"]+)"')
SCENE_FILE_RE = re.compile(r'"sceneFile":\s*\{\s*"DepotPath":\s*\{[^{}]*?"\$value":\s*"([^"]+)"')
WEAPON_WORDS = re.compile(r"gun|rifle|sniper|pistol|revolver|shotgun|smg|lmg|weapon|katana|knife|blade|sword|bat|"
                          r"hammer|machete|loot|reward|precision", re.I)


def iconic_records():
    """record -> (weapon id, how): iconic items, their tier/NPC copies and their crafting specs"""
    tdb = json.load(open(TDB, encoding="utf-8"))
    rec = {}
    for m in tdb["our_weapons"]["mapping"]:
        for r in m.get("primary_records") or []:
            rec[r] = (m["id"], "item")
        for r in m.get("records") or []:
            rec.setdefault(r, (m["id"], "item (npc/tier copy)"))
    for r in tdb["records"]:
        w = rec.get(r["record"])
        for rc in r.get("recipes") or []:
            if w:
                rec.setdefault(rc["record"], (w[0], "crafting spec"))
        for rc in r.get("unlinked_recipe_records") or []:
            rc = rc if isinstance(rc, str) else (rc or {}).get("record")
            if w and rc:
                rec.setdefault(rc, (w[0], "crafting spec (unlinked)"))
        rec.setdefault(r["record"], (None, "iconic record, not one of our weapons"))
    return rec


_REC = None


def scan_scene(path):
    """worker: iconic ids and loot-token refs named in one scene JSON"""
    global _REC
    if _REC is None:
        _REC = iconic_records()
    s = open(path, encoding="utf-8").read()
    hits = sorted({i for i in ITEM_RE.findall(s) if i in _REC})
    toks = sorted(set(TOKEN_RE.findall(s)))
    return path, hits, toks


def scan_qp(path):
    """worker: phase files a questphase loads, and scene files it plays"""
    s = open(path, encoding="utf-8").read()
    kids = sorted({re.sub(r"\\+", "/", p) + ".json" for p in PHASE_RES_RE.findall(s)})
    scenes = sorted({re.sub(r"\\+", "\\\\", p).lower() for p in SCENE_FILE_RE.findall(s)})
    return path, kids, scenes


def fnv1a64(s):
    h = 0xcbf29ce484222325
    for b in s.lower().encode():
        h = ((h ^ b) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h


FAR = 500          # m: an objective pin this far from the scene's own location is flagged (other stage or name clash)
TARGET_FAR = 300   # m: a loot target resolved this far from the scene is dropped (a same-named node elsewhere)


def dist2d(a, b):
    if not a or not b or None in a[:2] or None in b[:2]:
        return None
    return round(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)


def ref_tail(ref):
    """global part of a NodeRef: from the last '#' segment on ('$/a/#b/c/#d' -> '#d')"""
    segs = (ref or "").split("/")
    idx = [i for i, s in enumerate(segs) if s.startswith("#")]
    return "/".join(segs[idx[-1]:]) if idx else ref


# ----------------------------------------------------------------------------- world positions
class World:
    def __init__(self):
        self.by_ref, self.by_tail = {}, collections.defaultdict(list)
        self.ids_by_tail = collections.defaultdict(list)
        self.sources = []
        p = os.path.join(WORLD, "refs.jsonl")
        if os.path.exists(p):
            self.sources.append(p)
            for line in open(p, encoding="utf-8"):
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                pos = [o.get("x"), o.get("y"), o.get("z")]
                self.by_ref.setdefault(o["ref"], pos)
                self.by_tail[o.get("tail") or ref_tail(o["ref"])].append((pos, "world index"))
        if os.path.exists(QUEST_REFIDX):
            self.sources.append(QUEST_REFIDX)
            for r, lst in json.load(open(QUEST_REFIDX, encoding="utf-8")).items():
                if lst:
                    pos = lst[0][:3]
                    self.by_ref.setdefault(r, pos)
                    self.by_tail[ref_tail(r)].append((pos, "quest sectors"))
        p = os.path.join(WORLD, "ids.jsonl")
        if os.path.exists(p):
            self.sources.append(p)
            for line in open(p, encoding="utf-8"):
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if not o.get("ids"):
                    continue
                pos = (o.get("pos") or [None])[0]
                for r in o.get("refs") or []:
                    self.ids_by_tail[ref_tail(r)].append((o["ids"], pos, o.get("debugName"), o.get("tpl")))

    def resolve(self, ref):
        """-> (pos or None, note)"""
        if not ref or ref in ("0", "None"):
            return None, None
        if ref in self.by_ref:
            return self.by_ref[ref], "exact ref"
        hits = self.by_tail.get(ref_tail(ref)) or []
        if not hits:
            return None, "not in world index"
        hits = [h for h in hits if h[0] and None not in h[0][:2]] or hits
        far = [h for h in hits if h[0] and hits[0][0] and None not in h[0][:2] + hits[0][0][:2]
               and max(abs(a - b) for a, b in zip(h[0][:2], hits[0][0][:2])) > 50]
        return hits[0][0], "matched by '%s'%s" % (ref_tail(ref), " (ambiguous: %d places)" % len(hits) if far else "")


# ----------------------------------------------------------------------------- scene events
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv
    sys.argv = [os.path.join(HERE, "quest_items.py"), QP_ROOT]
    sys.path.insert(0, HERE)
    import quest_items as qi   # graph walking, journal lookup, quest-node classification (module reads QP_ROOT)
    sys.argv = argv
    REC = iconic_records()
    W_BY_ID = qi.W_BY_ID

    # 1. scan scenes ------------------------------------------------------------------------------------------
    paths = sorted(os.path.join(r, f) for r, _, fs in os.walk(SCENES) for f in fs if f.endswith(".scene.json"))
    with Pool(min(8, os.cpu_count() or 2)) as pool:
        res = pool.map(scan_scene, paths, chunksize=16)
    hit_scenes = {}
    token_scenes = {}
    for p, hits, toks in res:
        rel = os.path.relpath(p, SCENES)[:-len(".json")]
        if hits:
            hit_scenes[rel] = hits
        if toks:
            token_scenes[rel] = toks
    print("scene files %d | with iconic ids %d (%d outside versions\\) | with loot tokens %d" % (
        len(paths), len(hit_scenes), sum(1 for r in hit_scenes if "\\versions\\" not in r), len(token_scenes)))

    # 2. questphase scan: phase parents (for quest_items' graph walk) and scene nodes ---------------------------
    qroot = {}    # questphase rel -> root it is read from
    for root in (QP_ROOT, QP_EXTRA):
        if os.path.isdir(root):
            for r, _, fs in os.walk(root):
                for x in fs:
                    if x.endswith(".questphase.json"):
                        qroot.setdefault(os.path.relpath(os.path.join(r, x), root).replace("\\", "/"), root)
    qrels = sorted(qroot)
    n_extra = sum(1 for v in qroot.values() if v != QP_ROOT)

    def qfile_any_root(rel):
        """quest_items.qfile, reading each file from the root that has it"""
        if rel not in qi.FILES:
            root = qroot.get(rel)
            if root:
                keep, qi.ROOT = qi.ROOT, root
                try:
                    qi.FILES[rel] = qi.QFile(rel)
                finally:
                    qi.ROOT = keep
            else:
                qi.FILES[rel] = None
        return qi.FILES[rel]

    qi.qfile = qfile_any_root
    with Pool(min(8, os.cpu_count() or 2)) as pool:
        qres = pool.map(scan_qp, [os.path.join(qroot[r], r) for r in qrels], chunksize=8)
    plays = collections.defaultdict(set)     # scene path (lower) or str(hash) -> questphase rels
    for (p, kids, scenes), rel in zip(qres, qrels):
        for k in kids:
            qi.PARENTS[k].add(rel)
        for s in scenes:
            plays[s].add(rel)
    world = World()
    print("questphase files %d (%d from %s) | scene files played %d | world index: %d refs, %d tails with ids" % (
        len(qrels), n_extra, QP_EXTRA, len(plays), len(world.by_ref), len(world.ids_by_tail)))

    def played_by(rel):
        return sorted(plays.get(rel.lower(), set()) | plays.get(str(fnv1a64(rel)), set()))

    # loot tokens whose world entity holds an iconic id
    token_items = {}
    for toks in token_scenes.values():
        for t in toks:
            for ids, pos, dn, tpl in world.ids_by_tail.get(ref_tail(t), []):
                for i in ids:
                    if i in REC:
                        token_items.setdefault(t, (i, pos, dn))
    scenes_todo = {r for r in hit_scenes if "\\versions\\" not in r or played_by(r)}
    scenes_todo |= {r for r, toks in token_scenes.items() if any(t in token_items for t in toks)}

    def deref(o, H):
        return qi.deref(o, H) if isinstance(o, dict) else o

    def weapon_of(item):
        w = REC.get(item)
        return (w[0], w[1]) if w else (None, None)

    events = []
    for rel in sorted(scenes_todo):
        d = json.load(open(os.path.join(SCENES, rel + ".json"), encoding="utf-8"))
        H = {}
        qi.register(d, H)
        rc = d["Data"]["RootChunk"]
        npc_refs = set()
        for e in qi.find_all(rc.get("actors"), lambda o: o.get("$type") == "gameEntityReference", H, []):
            r = qi.val(e.get("reference"))
            if r and r != "0":
                npc_refs.add(r)
        ff = type("SceneFile", (), {})()
        ff.H, ff.npc_refs = H, npc_refs
        props = {}
        for pd in rc.get("props") or []:
            pd = deref(pd, H) or {}
            props[(pd.get("propId") or {}).get("id")] = pd.get("propName")
        evs = []
        iconic_in_scene = collections.Counter()
        npc_equips = collections.defaultdict(set)    # npc ref / name -> iconic items equipped on it in this scene

        def add(item, etype, node, target="0", names=(), qty=None, detail="", inferred=False):
            if item in REC:
                evs.append({"item": item, "event_type": etype, "scene_graph_node": node, "target_ref": target,
                            "target_names": list(names), "quantity": qty, "detail": detail, "item_inferred": inferred})
                iconic_in_scene[item] += 1

        graph = (deref(rc.get("sceneGraph"), H) or {}).get("graph") or []
        drops, tokens = [], []
        for gn in graph:
            n = deref(gn, H) or {}
            t = n.get("$type")
            nid = (n.get("nodeId") or {}).get("id")
            if t == "scnQuestNode":
                qn = deref(n.get("questNode"), H) or {}
                for e in qi.events_of(ff, None, qn):
                    add(e["item"], e["event_type"], nid, e["target_ref"], e["target_names"], e["quantity"], e["detail"])
                    if e["event_type"] == "equip_npc":
                        npc_equips[e["target_ref"]].add(e["item"])
                        for nm in e["target_names"]:
                            npc_equips[nm].add(e["item"])
                if qn.get("$type") == "questItemManagerNodeDefinition":
                    ty = deref(qn.get("type"), H) or {}
                    for p in ty.get("params") or []:
                        p = deref(p, H) or {}
                        if ty.get("$type") == "questLootTokenManager_NodeType":
                            tokens.append((nid, qi.val(p.get("tokenNodeRef")), p.get("lootTokenState")))
                        elif ty.get("$type") == "questDropItemFromSlot_NodeType":
                            r, nm, _ = qi.ent_ref(deref(p.get("objectRef"), H))
                            drops.append((nid, r, nm, qi.val(p.get("slotId"))))
            elif t == "scnChoiceNode":
                for i, op in enumerate(n.get("options") or []):
                    op = deref(op, H) or {}
                    for c in qi.find_all(op, lambda o: o.get("$type") in ("questInventory_ConditionType",
                                         "questCharacterEquippedItem_ConditionType", "questCharacterEquippedWeapon_ConditionType"), H, []):
                        it = qi.val(c.get("itemID") or c.get("weaponID"))
                        add(it, "choice_" + ("inventory_check" if "Inventory" in c["$type"] else "equipped_check"), nid,
                            "player", (), c.get("quantity"), "dialogue choice option %d: %s %s" % (i, c.get("comparisonType") or "", c.get("quantity") or ""))
            elif t == "scnSectionNode":
                for ev in n.get("events") or []:
                    ev = deref(ev, H) or {}
                    for o in qi.find_all(ev, lambda o: o.get("$type") == "TweakDBID" and o.get("$value") in REC, H, []):
                        et = ev.get("$type", "")
                        perf = ev.get("performerId") or ev.get("performer")
                        perf = perf.get("id") if isinstance(perf, dict) else perf
                        add(o["$value"], "scene_equip_performer" if "EquipItemToPerformer" in et else "scene_anim_item",
                            nid, "performer %s" % perf, (), None, et)
        for pd in rc.get("props") or []:
            pd = deref(pd, H) or {}
            plan = pd.get("entityAcquisitionPlan")
            seen = set()
            for o in qi.find_all(pd, lambda o: o.get("$type") == "TweakDBID" and o.get("$value") in REC, H, []):
                if o["$value"] in seen:
                    continue
                seen.add(o["$value"])
                fe = pd.get("findEntityInEntityParams") or {}
                ot = fe.get("ownershipTransferOptions") or {}
                det = "prop '%s' (%s)" % (pd.get("propName"), plan)
                if plan == "findInEntity":
                    det += ", taken from performer %s%s" % ((fe.get("performerId") or {}).get("id"),
                                                             ", removed from its inventory" if ot.get("removeFromInventory") else "")
                add(o["$value"], "scene_prop", "prop:%s" % (pd.get("propId") or {}).get("id"), "0", (), None, det)
        # loot tokens: world pickups switched on by the scene. Without the token's entity in the world index, the item
        # is inferred only when the scene switches on one weapon-named token and names exactly one iconic weapon that
        # it does not already hand over another way (a scene opening a whole armory says nothing).
        on = [(nid, tref, state) for nid, tref, state in tokens if state in ("Enabled", "Unsealed")]
        weapon_tokens = {tref for _, tref, _ in on if tref not in token_items and WEAPON_WORDS.search(tref or "")}
        handed = {e["item"] for e in evs if e["event_type"] in ("give_to_player", "transfer", "inject_into_container",
                                                                "inject_into_npc", "add_to_container", "add_to_npc")}
        cands = [i for i in iconic_in_scene if weapon_of(i)[0] and i not in handed]
        cand_w = {weapon_of(i)[0] for i in cands}
        guess = None
        if len(weapon_tokens) == 1 and len(cand_w) == 1:
            prim = [i for i in cands if REC[i][1] == "item"]
            guess = sorted(prim or cands)[0]
        for nid, tref, state in on:
            if tref in token_items:
                it, pos, dn = token_items[tref]
                add(it, "loot_token_enable", nid, tref, (), None, "loot token %s set %s; world entity %s holds %s" % (tref, state, dn, it))
            elif guess and tref in weapon_tokens:
                add(guess, "loot_token_enable", nid, tref, (), None,
                    "loot token %s set %s; item inferred: the token's world entity is not in the world index, "
                    "and %s is the only iconic the scene names" % (tref, state, guess), inferred=True)
        for nid, r, nm, slot in drops:
            items = set(npc_equips.get(r, set()))
            for x in nm:
                items |= npc_equips.get(x, set())
            for it in sorted(items):
                add(it, "drop_from_npc_slot", nid, r, nm, None,
                    "NPC drops what is in %s; item inferred from an equip of that NPC in this scene" % slot, inferred=True)
        # one row per distinct event
        seen = set()
        for e in evs:
            k = (e["item"], e["event_type"], e["scene_graph_node"], e["target_ref"], e["detail"])
            if k not in seen:
                seen.add(k)
                e["scene_file"] = rel
                events.append(e)
    print("iconic events in scenes:", len(events))

    # 3. scene nodes in questphases --------------------------------------------------------------------------------
    need = collections.defaultdict(set)   # questphase rel -> scene rels it plays
    for rel in {e["scene_file"] for e in events}:
        for q in played_by(rel):
            need[q].add(rel)
    scene_nodes = collections.defaultdict(list)   # scene rel -> [(key, location ref, location type)]
    for q, rels in sorted(need.items()):
        f = qi.qfile(q)
        if not f:
            continue
        want = {r.lower(): r for r in rels}
        want.update({str(fnv1a64(r)): r for r in rels})
        raw = json.load(open(os.path.join(qroot[q], q), encoding="utf-8"))
        H = {}
        qi.register(raw, H)

        def walk_graph(g, gp):
            for nh in (g or {}).get("nodes", []):
                n = qi.deref(nh, H)
                if not isinstance(n, dict):
                    continue
                t = n.get("$type", "")
                if t == "questPhaseNodeDefinition" and n.get("phaseGraph"):
                    walk_graph(qi.deref(n.get("phaseGraph"), H), gp + (n.get("id"),))
                elif t == "questSceneNodeDefinition":
                    sf = str(qi.val(n.get("sceneFile")) or "")
                    sf = re.sub(r"\\+", "\\\\", sf).lower()
                    if sf in want:
                        loc = n.get("sceneLocation") or {}
                        scene_nodes[want[sf]].append(((q, gp, n.get("id")), qi.val(loc.get("nodeRef")), loc.get("type"),
                                                      qi.val(loc.get("tag"))))

        walk_graph(qi.deref(raw["Data"]["RootChunk"].get("graph"), H), ())

    # 4. journal objective per scene node (cached) ----------------------------------------------------------------
    jcache = {}

    def journal(key):
        if key not in jcache:
            back, _, _ = qi.walk(key, True)
            fwd, _, _ = qi.walk(key, False)
            back.sort(key=lambda h: h[0])
            fwd.sort(key=lambda h: h[0])
            path, cls, basis, jkey, conf = qi.choose(key, back, fwd)
            q, obj = qi.journal_lookup(path, cls) if path else (None, None)
            jcache[key] = (path, basis, conf, q, obj)
        return jcache[key]

    HAND = {"give_to_player": "direct", "transfer": "direct", "inject_into_container": "loot", "inject_into_npc": "loot",
            "add_to_npc": "loot", "add_to_container": "loot", "loot_token_enable": "world_pickup",
            "drop_from_npc_slot": "world_pickup", "add_to_v_stash": "v_stash"}
    rows = []
    for e in events:
        wid, how = weapon_of(e["item"])
        w = W_BY_ID.get(wid) if wid else None
        gives = e["event_type"] == "give_to_player" or (e["event_type"] == "transfer" and e["target_ref"] == "player")
        hand = "direct" if gives else HAND.get(e["event_type"]) if e["event_type"] != "transfer" else "loot"
        nodes = scene_nodes.get(e["scene_file"]) or [(None, None, None, None)]
        for key, lref, ltype, ltag in nodes:
            notes = [e["detail"]] if e["detail"] else []
            if how and how != "item":
                notes.append(how)
            if "\\versions\\" in e["scene_file"]:
                notes.append("old scene version copy")
            if "\\debug\\" in e["scene_file"] or "_test" in e["scene_file"]:
                notes.append("debug/test scene, not shipped gameplay")
            if e["event_type"] == "add_to_v_stash":
                notes.append("V's stash: not a pickup location")
            row = {
                "item": e["item"],
                "our_weapon": w["name"] if w else None,
                "our_weapon_id": wid,
                "scene_file": e["scene_file"],
                "scene_graph_node": e["scene_graph_node"],
                "event_type": e["event_type"],
                "gives_to_player": gives,
                "hand_over": hand,
                "item_inferred": e["item_inferred"],
                "target_ref": e["target_ref"],
                "target_names": e["target_names"],
                "target_pos": world.resolve(e["target_ref"])[0] if hand in ("loot", "world_pickup") else None,
                "quantity": e["quantity"],
                "questphase_file": None, "scene_node_id": None,
                "scene_location_ref": None, "scene_location_pos": None, "scene_location_pos_basis": None,
                "journal_quest": None, "journal_quest_title": None, "journal_objective": None, "objective_text": None,
                "objective_pins": [], "journal_path": None, "journal_basis": None, "journal_confidence": None,
                "notes": "",
            }
            if key is None:
                notes.append("no questphase scene node plays this scene (open-world, vendor or default-dialogue scene)")
            else:
                path, basis, conf, q, obj = journal(key)
                qinfo = qi.PINS_J.get(q) or {}
                oinfo = (qinfo.get("objectives") or {}).get(obj) or {}
                lpos, lnote = world.resolve(lref) if ltype in ("NodeRef", None) else (None, "sceneLocation type %s" % ltype)
                pins = []
                for p in oinfo.get("pins") or []:
                    pos = p.get("pos")
                    pos = pos if pos and any(pos[:3]) else None     # [0, 0, 0]: placed at runtime / not resolved
                    src = "journal_pins.json" if pos else None
                    if not pos:
                        pos, src = world.resolve(p.get("ref"))
                        src = ("world index: " + src) if pos else ("journal pin at the world origin (placed at runtime)"
                                                                   if p.get("pos") else None)
                    dd = dist2d(pos, lpos)
                    if dd is not None and dd > FAR:
                        src += " (%d m from the scene location: another stage, or a same-named node elsewhere)" % dd
                    pins.append({"ref": p.get("ref"), "pos": pos, "pos_basis": src})
                dd = dist2d(row["target_pos"], lpos)
                if dd is not None and dd > TARGET_FAR:
                    notes.append("target ref %s resolved %d m from the scene location (likely a same-named node); "
                                 "target_pos dropped" % (row["target_ref"], dd))
                    row["target_pos"] = None
                if "bugfix" in key[0]:
                    notes.append("played from a bugfix script")
                if "/test/" in key[0] or "/debug/" in key[0]:
                    notes.append("played from a test/debug script")
                row.update({
                    "questphase_file": key[0],
                    "scene_node_id": "/".join(str(x) for x in key[1] + (key[2],)),
                    "scene_location_ref": lref if lref not in (None, "0") else (("tag:" + ltag) if ltag and ltag != "None" else None),
                    "scene_location_pos": lpos,
                    "scene_location_pos_basis": lnote,
                    "journal_quest": q, "journal_quest_title": qinfo.get("title"),
                    "journal_objective": obj, "objective_text": oinfo.get("text"),
                    "objective_pins": pins, "journal_path": path, "journal_basis": basis, "journal_confidence": conf,
                })
            row["notes"] = "; ".join(notes)
            rows.append(row)
    rows.sort(key=lambda r: (r["our_weapon"] is None, r["our_weapon"] or "", not r["gives_to_player"], r["hand_over"] is None,
                             r["scene_file"], str(r["scene_graph_node"]), r["questphase_file"] or ""))

    # 5. per weapon summary ----------------------------------------------------------------------------------------
    rank = {"high": 0, "medium": 1, "low": 2, None: 3}
    by_weapon = {}
    for wid in sorted({r["our_weapon_id"] for r in rows if r["our_weapon_id"]}):
        rs = [r for r in rows if r["our_weapon_id"] == wid]
        ho = [r for r in rs if r["hand_over"] and r["hand_over"] != "v_stash" and "debug/test" not in r["notes"]]
        ho.sort(key=lambda r: (not r["gives_to_player"], r["item_inferred"], {"direct": 0, "loot": 1}.get(r["hand_over"], 2),
                               r["questphase_file"] is None, "bugfix" in (r["questphase_file"] or ""),
                               r["scene_location_pos"] is None, rank[r["journal_confidence"]]))
        best = ho[0] if ho else None
        by_weapon[wid] = {
            "name": W_BY_ID[wid]["name"] if wid in W_BY_ID else wid,
            "our_job": (W_BY_ID.get(wid) or {}).get("loc", {}).get("job"),
            "scenes": sorted({r["scene_file"] for r in rs}),
            "events": dict(sorted(collections.Counter(r["event_type"] for r in rs).items())),
            "best_hand_over": {k: best[k] for k in ("item", "scene_file", "event_type", "gives_to_player", "hand_over", "item_inferred",
                                                    "target_ref", "target_pos", "questphase_file", "scene_node_id", "scene_location_ref", "scene_location_pos",
                                                    "journal_quest", "journal_quest_title", "journal_objective", "objective_text",
                                                    "objective_pins", "journal_confidence", "notes")} if best else None,
        }
    ho_w = {k: v for k, v in by_weapon.items() if v["best_hand_over"]}
    out = {
        "source": {
            "scenes_root": SCENES,
            "questphase_root": QP_ROOT,
            "questphase_extra_root": "%s (%d files missing from questphase_root)" % (QP_EXTRA, n_extra) if n_extra else None,
            "world_index": world.sources,
            "script": "tools/gamefiles/scene_items.py",
            "items": "every record tweakdb_iconics.json lists for one of our weapons (incl. tier/NPC copies) and their crafting specs",
            "event_types": {
                "give_to_player": "scnQuestNode AddItem to the player (gives_to_player)",
                "transfer": "scnQuestNode questTransferItem (gives_to_player when the receiver is the player)",
                "inject_into_container / inject_into_npc / add_to_npc / add_to_container": "loot V can take from a container or NPC",
                "loot_token_enable": "questLootTokenManager Enabled/Unsealed: a world pickup is switched on",
                "drop_from_npc_slot": "questDropItemFromSlot: an NPC drops the weapon it holds",
                "add_to_v_stash": "AddItem to V's stash",
                "equip_player / equip_npc": "questEquipItem (equip/unequip; not a hand-over)",
                "inventory_check / equipped_check / choice_*": "conditions only",
                "set_item_tags": "adds/removes tags such as Quest on an item V holds",
                "scene_prop / scene_equip_performer / scene_anim_item": "cinematic props, not inventory items",
                "remove / remove_from_player": "RemoveByItemID / RemoveByTag / RemoveAll",
            },
            "hand_over": "direct (into V's inventory) | loot | world_pickup | v_stash | null",
            "journal_basis": "quest_items.py choose(): nearest objective set Active before / closed after / parallel branch",
            "scene_location_pos": "sceneLocation NodeRef resolved through the world index (exact ref, else the part after the last '#')",
        },
        "summary": {
            "scene_files": len(paths),
            "scenes_with_iconic_ids": len(hit_scenes),
            "scenes_with_iconic_ids_outside_versions": sum(1 for r in hit_scenes if "\\versions\\" not in r),
            "scenes_examined": len(scenes_todo),
            "events": len(events),
            "rows": len(rows),
            "by_event_type": dict(sorted(collections.Counter(e["event_type"] for e in events).items())),
            "events_giving_to_player": sum(1 for e in events if e["event_type"] == "give_to_player"),
            "scenes_giving_to_player": len({e["scene_file"] for e in events if e["event_type"] == "give_to_player"}),
            "scenes_with_hand_over": len({r["scene_file"] for r in rows if r["hand_over"]}),
            "our_weapons_named_in_scenes": len(by_weapon),
            "our_weapons_with_scene_hand_over": len(ho_w),
            "our_weapons_hand_over_with_quest_step": sum(1 for v in ho_w.values() if v["best_hand_over"]["journal_objective"]),
            "our_weapons_hand_over_with_position": sum(1 for v in ho_w.values() if v["best_hand_over"]["scene_location_pos"]
                                                       or any(p["pos"] for p in v["best_hand_over"]["objective_pins"])),
            "rows_with_questphase_node": sum(1 for r in rows if r["questphase_file"]),
            "rows_with_scene_location_pos": sum(1 for r in rows if r["scene_location_pos"]),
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
