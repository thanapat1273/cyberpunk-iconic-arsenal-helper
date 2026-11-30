"""Pick each iconic's map pin from the game's own data, with the chain of records that justifies it.

usage: python -I tools/gamefiles/resolve_pins.py [--out data/gamefiles/game_pins.json]

Sources, most direct first (a later one is used only when no earlier one gives a position):
  placed   the item, or the loot table that holds it, sits on a placed world object (container, airdrop, pickup)
  pickup   a quest or scene puts it into / unlocks a specific container or pickup node
  boss     the item or its crafting spec is in a character's lootDrop: that character's spawn spot(s)
  scene    a scene hands it to V: the scene's world anchor (sceneLocation)
  quest    a quest script hands it to V: the active objective's map pin
  holder   a character carries it (primary/secondary equipment) and the job is that character's: their spot
  vendor   only for weapons we list as bought from a vendor: the vendor's spot
Several positions within one source are narrowed with the weapon's own job pins (journal_pins.json) when the job
is known; if they still spread more than 120 m the weapon is marked ambiguous and its pin is left alone.
Inputs: weapons.json, data/gamefiles/{tweakdb_iconics,quest_item_events,scene_item_events,journal_pins,crosscheck}.json
and the world index (worldpos.py).
"""
import json, math, os, re, sys, unicodedata, zlib
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from worldpos import World, centre  # noqa: E402

OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "data", "gamefiles", "game_pins.json")
G = lambda n: json.load(open(os.path.join(ROOT, "data", "gamefiles", n), encoding="utf-8"))
WEAP = json.load(open(os.path.join(ROOT, "weapons.json"), encoding="utf-8"))
WEAP = WEAP["weapons"] if isinstance(WEAP, dict) else WEAP
TDB, QE, SE, JP = G("tweakdb_iconics.json"), G("quest_item_events.json")["events"], G("scene_item_events.json")["events"], G("journal_pins.json")
CC = {r["id"]: r for r in G("crosscheck.json")}
world = World()
# entity templates that name an item or loot table (template_items.py index). Not the stash wall's display copies
# (mq000 stash_weapons, "fake" props) or test templates: they show what V already owns, they don't give it
TPL_INDEX = r"D:\Tools\cp77_extract\investigate\template_items.json"
TPL_SKIP = re.compile(r"stash_weapons|_fake_|\\test\\|_test\b|debug|showcase", re.I)
TPL_OF = defaultdict(list)
for t_, ids_ in (json.load(open(TPL_INDEX, encoding="utf-8")).items() if os.path.exists(TPL_INDEX) else []):
    if not TPL_SKIP.search(t_):
        for i_ in ids_:
            TPL_OF[i_].append(t_)

PREFIX = r"^(main job|side job|gig|ncpd scanner|suspected organized crime activity|cyberpsycho sighting|reported crime|airdrop)\s*:\s*"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", "", s)
    for _ in range(2):
        s = re.sub(PREFIX, "", s.strip())
    return re.sub(r"[^a-z0-9]", "", s)


def tdb_hash(name):
    return "tdb:0x%x" % ((len(name) << 32) | zlib.crc32(name.encode("utf-8")))


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


# ---- item records per weapon, and the terminal records that reference them ----
recs = {r["record"]: r for r in TDB["records"]}
by_name = defaultdict(list)
for r in TDB["records"]:
    en = ((r.get("displayName") or {}).get("en") or "").lower()
    if en: by_name[en].append(r["record"])


def terminals(node, chain, out):
    rb = node.get("referenced_by") or []
    here = chain + ["%s.%s" % (node.get("record"), node.get("field"))]
    if not rb:
        out.append((node.get("record"), node.get("field"), node.get("type") or "", node.get("en_full") or node.get("en") or "", here))
    for x in rb:
        terminals(x, here, out)


def crafting_recipes(r):
    """the recipes that make this item: <recipe>.craftingResult -> <recipe>_inline.item -> the item. A recipe that only
    names it in hideOnItemsAdded is another item's recipe, hidden once V has this one (Erebus or the Canto deck in
    Somewhat Damaged: the deck's spec is not where Erebus's is)"""
    out = set()
    for x in r.get("referenced_by") or []:
        for y in x.get("referenced_by") or []:
            if y.get("field") == "craftingResult":
                out.add(y.get("record"))
    return out


def weapon_sources(m):
    names = set(m["records"]) | set(by_name.get((m.get("game_name") or m["name"]).lower(), []))
    items, tables, terms = set(), set(), []
    for rid in names:
        r = recs.get(rid)
        if not r: continue
        items.add(rid)
        makes = crafting_recipes(r)
        for rc in r.get("recipes") or []:
            if rc["record"] not in makes:
                continue
            items.add(rc["record"])
            for x in rc.get("referenced_by") or []: terminals(x, [rid, rc["record"]], terms)
        for x in r.get("referenced_by") or []:
            if "Recipe" not in (x.get("record") or ""): terminals(x, [rid], terms)
    for rec, field, typ, en, chain in terms:
        for step in chain:
            if step.startswith(("LootTables.", "Loot.")): tables.add(step.rsplit(".", 1)[0] if step.count(".") > 1 else step)
    return items, tables, terms


def job_anchors(w):
    """Resolved pins of the weapon's own job (if we can name it)."""
    keys = (CC.get(w["id"]) or {}).get("keys") or []
    return [p["pos"] for k in keys for o in JP[k]["objectives"].values() for p in o["pins"] if p.get("pos")]


def narrow(cands, anchors, limit=120.0):
    """cands: [(x, y, z, label)]. Returns (point, spread, label, note) or None if ambiguous."""
    if not cands: return None
    if anchors:
        best = min(cands, key=lambda c: min(dist(c, a) for a in anchors))
        d = min(dist(best, a) for a in anchors)
        near = [c for c in cands if dist(c, best) <= limit]
        c, spread = centre(near)
        return (c, spread, best[3], "nearest of %d to the job's own pins (%d m)" % (len(cands), d))
    c, spread = centre(cands)
    if spread is not None and spread <= limit:
        return (c, spread, cands[0][3], "%d place(s), spread %d m" % (len(cands), spread))
    return None


JOB_SEG = re.compile(r"^(q\d{3}|sq\d{3}|mq\d{3}|sts_[a-z0-9]+_[a-z]+_\d+|ma_[a-z]+_[a-z]+_\d+|we_ep1_\d+)(?:_|$)")


def path_place(path):
    """the job and the place a world path names, from its prefabs: '.../north_oaks/loc_q113_arasaka_estate_prefabAJP5NXA/
    ...' -> ('q113', 'arasaka estate'). The innermost job code wins (a gig's token inside a story location)"""
    job, place = "", ""
    for seg in (path or "").split("/"):
        s = re.sub(r"_prefab[A-Z0-9]{7}$", "", seg).strip("{}#")
        s = re.sub(r"^(loc_pr_|loc_)", "", s)
        m = JOB_SEG.match(s)
        if m:
            job = m.group(1)
            rest = s[len(m.group(1)):].strip("_")
            if rest and not re.search(r"(^|_)(gameplay|loot|lt|token|prefab)(_|$)", rest) and not place:
                place = rest.replace("_", " ")
    return job, place


def appearances(cands, limit=120.0):
    """a weapon placed in several places far apart (Genjiroh: the Arasaka Estate and Play It Safe's parade; Death and
    Taxes: Clouds and Judy's apartment) is not ambiguous: each place is an occasion of its own. Groups within 120 m,
    each with its centre, the job and place its world path names, and its label"""
    groups = []
    for c in cands:
        g = next((g for g in groups if dist(g[0], c) <= limit), None)
        if g: g.append(c)
        else: groups.append([c])
    out = []
    for g in groups:
        (x, y, z), spread = centre(g)
        job, place = path_place(g[0][4] if len(g[0]) > 4 else "")
        out.append({"x": round(x, 2), "y": round(y, 2), "z": round(z, 2), "spread_m": round(spread or 0), "job": job, "place": place,
                    "label": g[0][3], "path": re.sub(r"_prefab[A-Z0-9]{7}", "", g[0][4] if len(g[0]) > 4 else "")[:300]})
    return out


def job_prefixes(w):
    """Quest-phase name prefixes of the weapon's own job: 'q304_deal' -> 'q304', 'sts_ep1_08' -> 'sts_ep1_08'."""
    out = set()
    for k in (CC.get(w["id"]) or {}).get("keys") or []:
        m = re.match(r"^(sts_ep1_\d+|sts_[a-z]+_[a-z]+_\d+|ma_[a-z]+_[a-z]+_\d+|[a-z]+\d+)", k)
        if m: out.add(m.group(1))
    return out


def in_job(phase, prefixes, community=""):
    """A story NPC's spot counts when its phase or its community belongs to the weapon's own job."""
    p, c = (phase or "").lower(), (community or "").lower().lstrip("#")
    return any(p.startswith(x) or c.startswith(x) or ("_" + x + "_") in ("_" + c) for x in prefixes)


def phase_of(detail):
    """Phase from a world.ref() detail: community lines are 'tail @phase', spawn-set lines 'entry:phase'."""
    if " @" in detail: return detail.split(" @", 1)[1]
    if ":" in detail: return detail.split(":", 1)[1]
    return ""


def readable_tpl(t):
    b = os.path.splitext(os.path.basename((t or "").replace("\\", "/")))[0]
    return b.replace("_", " ")


# a loot table that holds 3+ of our weapons is a random pool (e.g. LootTables.Treasure_Airdrop_Loot), not a place
table_users = defaultdict(set)
for m_ in TDB["our_weapons"]["mapping"]:
    for t_ in weapon_sources(m_)[1]:
        table_users[t_].add(m_["id"])
POOLS = {t for t, u in table_users.items() if len(u) >= 3}

results = []
for m in TDB["our_weapons"]["mapping"]:
    w = next(x for x in WEAP if x["id"] == m["id"])
    loc = w.get("loc") or {}
    if "before_game" in loc:                    # weapons.json already holds an earlier game pass: compare with the pin before it
        cur = tuple(loc["before_game"]) if loc["before_game"] else None
    else:
        cur = (loc.get("x"), loc.get("y")) if loc.get("x") is not None else None
    jobn = norm(loc.get("job"))
    anchors = job_anchors(w)
    items, tables, terms = weapon_sources(m)
    picks = {}

    # placed: item records or their loot tables on a world object, or in the entity template a node places
    # (template_items.py: Lizzie's q105_mox_gun_token.ent holds Items.Preset_Omaha_Suzie)
    pl = []

    def add_placed(h, label):
        ref = h[7] if len(h) > 7 else ""
        x, y, z, moved = world.checked(h[0], h[1], h[2], ref)
        pl.append((x, y, z, label + (" (position from its prefab's other nodes)" if moved else ""), ref))
    for i in sorted(items | (tables - POOLS)):
        for h in world.tdb(i) + world.tdb(tdb_hash(i)):
            add_placed(h, "%s holding %s" % (readable_tpl(h[5]) or h[4] or h[3], i))
        for t in TPL_OF.get(i, []):
            for h in world.tpl_nodes(t):
                add_placed(h, "%s holding %s" % (readable_tpl(t), i))
    if pl: picks["placed"] = narrow(pl, anchors)
    apps = appearances(pl)

    # pickups / containers from quest and scene events; NPC carriers only in phases of the weapon's own job
    pre = job_prefixes(w)
    pk, sc, qo, npc = [], [], [], []
    for e in QE:
        if e.get("our_weapon_id") != w["id"] or not e.get("hand_over"): continue
        good = e.get("job_matches_ours") is not False or not jobn   # no job on file: any job may be ours
        t = e.get("event_type")
        if t in ("inject_into_container", "add_to_container") and good:
            for h in world.ref(e.get("target_ref")):
                pk.append((h[0], h[1], h[2], "%s (%s, %s)" % (h[4] or e["target_ref"], e.get("journal_quest_title") or "", e.get("objective_text") or "")))
        elif t in ("inject_into_npc", "add_to_npc") and good:
            hits = world.ref(e.get("target_ref"))
            for h in hits:
                phase = phase_of(h[4])
                if len(hits) == 1 or in_job(phase, pre, e.get("target_ref")):
                    npc.append((h[0], h[1], h[2], "%s carries it (%s, phase %s)" % (e["target_ref"], e.get("journal_quest_title") or "", phase or "-")))
        elif t == "give_to_player" and good:
            for p in e.get("objective_pins") or []:
                if p.get("pos"): qo.append((p["pos"][0], p["pos"][1], p["pos"][2], "objective: %s (%s)" % (e.get("objective_text") or e.get("journal_objective"), e.get("journal_quest_title") or "")))
    for e in SE:
        if e.get("our_weapon_id") != w["id"] or not (e.get("gives_to_player") or e.get("hand_over")): continue
        if e.get("event_type") in ("equip_npc", "equip_player", "inventory_check", "equipped_check", "set_item_tags", "remove", "remove_from_player", "remove_loot", "scene_prop"):
            continue
        if jobn and norm(e.get("journal_quest_title")) and norm(e.get("journal_quest_title")) != jobn:
            continue                            # a later give-back in another job (e.g. Malorian in Run This Town)
        if e.get("target_pos"):
            hits = world.ref(e.get("target_ref")) if e.get("target_ref") not in (None, "", "player") else []
            if len(hits) > 1:                   # the target is a story NPC with several spots: job phases only
                for h in hits:
                    phase = phase_of(h[4])
                    if in_job(phase, pre, e.get("target_ref")):
                        npc.append((h[0], h[1], h[2], "%s carries it (%s, phase %s)" % (e["target_ref"], e.get("journal_quest_title") or "", phase)))
            else:
                p = e["target_pos"]; pk.append((p[0], p[1], p[2], "%s (%s)" % (e.get("target_ref") or "pickup", e.get("journal_quest_title") or "")))
        elif e.get("scene_location_pos"):
            p = e["scene_location_pos"]; sc.append((p[0], p[1], p[2], "scene %s (%s: %s)" % (os.path.basename((e.get("scene_file") or "").replace("\\", "/")), e.get("journal_quest_title") or "", e.get("objective_text") or "")))
    if pk: picks["pickup"] = narrow(pk, anchors)
    if sc: picks["scene"] = narrow(sc, anchors)
    if qo: picks["quest"] = narrow(qo, anchors)

    # bosses that drop it (or its spec), holders, vendors. A boss with one spawn spot (NCPD/gig bosses) is exact;
    # a story character with spots in many phases only counts in phases of the weapon's own job (like carriers).
    bo, ve = [], []
    for rec, field, typ, en, chain in terms:
        if "Character" not in typ: continue
        spots = world.character(rec)
        if field == "lootDrop":
            c, spread = centre(spots)
            if spots and (spread or 0) <= 60:
                bo += [(s[0], s[1], s[2], "%s (%s), boss drop" % (en or rec, rec)) for s in spots]
            else:
                npc += [(s[0], s[1], s[2], "%s drops it (%s, phase %s)" % (en or rec, s[3], s[5])) for s in spots if in_job(s[5], pre, s[3])]
        elif field in ("primaryEquipment", "secondaryEquipment") and not rec.lower().endswith(("_tests", "_test")):
            npc += [(s[0], s[1], s[2], "%s carries it (%s, phase %s)" % (en or rec, s[3], s[5])) for s in spots if in_job(s[5], pre, s[3])]
        elif field == "vendorID":
            ve += [(s[0], s[1], s[2], "%s sells it" % (en or rec)) for s in spots]
    if bo: picks["boss"] = narrow(bo, anchors)
    if npc: picks["npc"] = narrow(npc, anchors, limit=80)
    if ve and (loc.get("act") or "").lower().startswith("vendor"): picks["vendor"] = narrow(ve, anchors)

    order = ["placed", "pickup", "boss", "scene", "quest", "npc", "vendor"]
    chosen = next((k for k in order if picks.get(k)), None)
    row = {"id": w["id"], "name": w["name"], "job": loc.get("job"), "current": [round(cur[0], 1), round(cur[1], 1)] if cur else None,
           "current_precision": loc.get("precision"), "sources_found": {k: bool(v) for k, v in picks.items()},
           "ambiguous": [k for k, v in picks.items() if v is None]}
    if len(apps) > 1:
        row["appearances"] = apps
    if chosen:
        (x, y, z), spread, label, note = picks[chosen]
        prec = "spot" if chosen in ("placed", "pickup", "boss") and (spread or 0) <= 15 else "building" if (spread or 0) <= 60 else "street"
        row.update({"source": chosen, "x": round(x, 2), "y": round(y, 2), "z": round(z, 2), "precision": prec,
                    "label": label, "note": note, "spread_m": round(spread or 0),
                    "moved_m": round(dist((x, y), cur)) if cur else None})
        row["others"] = {k: [round(v[0][0], 1), round(v[0][1], 1)] for k, v in picks.items() if v and k != chosen}
        if anchors:                                 # how far from the job's own map pins (journal_pins.json)
            row["anchor_m"] = round(min(dist((x, y), a) for a in anchors))
    results.append(row)

# ---- which results to apply, and a readable pin label ----
DIRECT = {"placed", "pickup", "boss", "scene", "quest", "vendor"}
picks_file = {}
for f in ("pick_north.json", "pick_south.json", "pick_dogtown.json"):
    p = os.path.join(ROOT, "data", "locations", f)
    if os.path.exists(p):
        for r in json.load(open(p, encoding="utf-8")): picks_file[r["name"]] = r
by_id = {r["id"]: r for r in results}
by_wname = {r["name"]: r for r in results}


def point_name(r):
    s, lab = r["source"], r.get("label") or ""
    if s == "placed":
        if lab.startswith("airdrop container"): return "Airdrop container that holds it"
        if "token" in lab or "single item" in lab: return "Where the weapon itself lies"
        if any(k in lab for k in ("crate", "case", "suitcase", "container", "file")): return "The container that holds it"
        return "Where the game places it (" + lab.split(" holding ")[0] + ")"
    if s == "pickup":
        return "The loot container or pickup the job uses"
    if s == "boss":
        return lab.split(" (")[0] + "'s spawn point (drops it)"
    if s == "scene":
        obj = lab.split(": ", 1)[1].rstrip(")") if ": " in lab else ""
        return "Where the hand-over scene plays" + (" (" + obj + ")" if obj else "")
    if s == "quest":
        return lab.replace("objective: ", "Job objective: ")
    if s == "npc":
        return lab.split(" (")[0].replace(" carries it", "").replace(" drops it", "") + " during the job"
    if s == "vendor":
        return lab.replace(" sells it", "'s stall")
    return lab


for r in results:
    if not r.get("source"):
        continue
    r["pointName"] = point_name(r)
    if r["source"] in DIRECT:
        r["apply"], r["apply_reason"] = True, "direct game reference"
        continue
    # npc: follow a same-spot partner that has a direct source, else only confirm small moves
    partner = next((by_wname[n] for n in (picks_file.get(r["name"]) or {}).get("sameSpotAs") or []
                    if n in by_wname and by_wname[n].get("source") in DIRECT), None)
    if partner:
        r.update({"x": partner["x"], "y": partner["y"], "z": partner["z"], "precision": partner["precision"],
                  "pointName": partner["pointName"], "apply": True,
                  "apply_reason": "same spot as %s (%s)" % (partner["name"], partner["source"])})
        r["moved_m"] = round(dist((r["x"], r["y"]), r["current"])) if r["current"] else None
    elif r.get("anchor_m") is not None and r["anchor_m"] <= 50 and (picks_file.get(r["name"]) or {}).get("precision") == "area":
        # our pin is only a rough area (Widow Maker: "Rocky Ridge"), and the job's own map pins (game files) confirm the
        # NPC's spot. A precise pin of ours that disagrees stays for review: a story NPC's spot in one phase of the job
        # isn't always where you get the weapon (#kruger in Firestarter's deal phase, not the market where you loot Murphy)
        r["apply"], r["apply_reason"] = True, "NPC spot in the job's own phase, %d m from the job's own map pins; our pin was a rough area" % r["anchor_m"]
    elif r.get("moved_m") is not None and r["moved_m"] <= 80:
        r["apply"], r["apply_reason"] = True, "NPC spot in the job's own phase, within 80 m of our pin"
    else:
        r["apply"], r["apply_reason"] = False, "NPC spot only; left for review"

print("random loot pools skipped:", ", ".join(sorted(POOLS)) or "none")
json.dump(results, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("to apply:", sum(1 for r in results if r.get("apply")), "| left for review:", ", ".join(r["name"] for r in results if r.get("source") and not r.get("apply")) or "none")
from collections import Counter
print("source used:", Counter(r.get("source") or "none" for r in results))
moved = sorted((r for r in results if r.get("moved_m") is not None), key=lambda r: -r["moved_m"])
print("moved > 50 m:", sum(1 for r in moved if r["moved_m"] > 50), "| 15-50 m:", sum(1 for r in moved if 15 < r["moved_m"] <= 50),
      "| <= 15 m:", sum(1 for r in moved if r["moved_m"] <= 15), "| new (no pin before):", sum(1 for r in results if r.get("source") and not r["current"]))
for r in moved:
    print(f"{r['moved_m']:6d} m  {r['name']:26s} {r['source']:7s} {r['precision']:8s} {r['label'][:70]}")
print("no game source:", ", ".join(r["name"] for r in results if not r.get("source")))
print("new pins:", ", ".join(r["name"] for r in results if r.get("source") and not r["current"]))
