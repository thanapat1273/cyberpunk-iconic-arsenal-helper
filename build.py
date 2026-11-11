"""Build Iconic Arsenal: merge researched weapon data + quest data into template.html -> index.html.
Usage: python -I build.py <research_dir>"""
import base64, collections, copy, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
R = sys.argv[1]

def key_of(i):
    seg = str(i or "").split("/")[-1]
    m = re.match(r"^(q\d{3}|sq\d{3}|mq\d{3})", seg)
    return m.group(1) if m else seg

# ---------- quests: names from the modding wiki reference ----------
quests = {}
for line in open(os.path.join(R, "quest-ids.md"), encoding="utf-8"):
    m = re.match(r"^\[(\w+)\]\s+(\S+)\s+=\s+(.+)$", line.strip())
    if not m: continue
    typ, path, name = m.groups()
    if "game_version_tracking" in path or "templates/" in path or name == "NO_TITLE": continue
    k = key_of(path)
    if "/prologue/" in path: act = "Prologue"
    elif "/act_01/" in path: act = "Act 2"
    elif "/epilogues/" in path: act = "Epilogue"
    elif path.startswith("ep1/"): act = "PL"
    else: act = "Act 2"
    t = {"MainQuest": "main", "SideQuest": "side", "MinorQuest": "minor", "StreetStory": "gig", "CyberPsycho": "cyberpsycho", "Contract": "contract"}.get(typ, typ.lower())
    if path.startswith("ep1/"): t = "ep1-" + t
    q = quests.setdefault(k, {"names": [], "type": t, "act": act})
    if name not in q["names"]: q["names"].append(name)

# ---------- quest unlock prerequisites (researched), when available ----------
MAIN_ORDER = ["q000", "q001", "q003", "q004", "q005", "q101", "q103", "q104", "q105", "q110", "q108", "q112", "02_sickness", "q113", "q114", "q115", "q116", "q201", "q202", "q203", "q204"]
PL_ORDER = ["q300", "q301", "q302", "q303", "q304", "q305", "q306", "q307"]
pre_path = os.path.join(R, "quest_prereqs.json")
if os.path.exists(pre_path):
    pre = json.load(open(pre_path, encoding="utf-8"))
    MAIN_ORDER = [k for k in pre.get("_mainOrder", MAIN_ORDER) if k in quests or k in pre]
    PL_ORDER = [k for k in pre.get("_plOrder", PL_ORDER) if k in quests or k in pre]
    for k, v in pre.items():
        if k.startswith("_") or not isinstance(v, dict): continue
        q = quests.setdefault(k, {"names": v.get("names") or [k], "type": v.get("type", ""), "act": v.get("act", "")})
        q["prereqs"] = [key_of(p) for p in (v.get("prereqs") or [])]
        if v.get("otherGates"): q["otherGates"] = v["otherGates"]
        if v.get("act"): q["act"] = v["act"]
        if v.get("type"): q["type"] = v["type"]
else:
    # minimal fallback chain so the page still works
    chain = {"q001": ["q000"], "q003": ["q001"], "q004": ["q003"], "q005": ["q004"], "q101": ["q005"], "q103": ["q101"], "q104": ["q103"],
             "q105": ["q101"], "q110": ["q105"], "q108": ["q105"], "q112": ["q101"], "q300": ["q101"], "q301": ["q300"], "q302": ["q301"],
             "q303": ["q302"], "q304": ["q303"], "q305": ["q304"], "q306": ["q305"], "q307": ["q306"]}
    for k, p in chain.items():
        if k in quests: quests[k]["prereqs"] = p
quests.setdefault("02_sickness", {"names": ["Nocturne Op55N1"], "type": "main", "act": "Act 3"})
MAIN_ORDER = [k for k in MAIN_ORDER if k in quests]
PL_ORDER = [k for k in PL_ORDER if k in quests]

# ---------- when each job opens: the game's own quest scripts, checked against real saves ----------
# data/gamefiles/unlocks.json (tools/gamefiles/quest_graph.py): per job, groups of prerequisite jobs ("any" of them,
# "done" or just "started"). Story gates come from the scripts; side gates only when saves confirm them; a gate that a
# save contradicts is dropped. Where the scripts give no story gate: Watson content after the prologue, Dogtown with
# Phantom Liberty's first job, the rest with Act 2, flagged as a rule.
UNL_PATH = os.path.join(HERE, "data", "gamefiles", "unlocks.json")
UNL = json.load(open(UNL_PATH, encoding="utf-8"))["jobs"] if os.path.exists(UNL_PATH) else {}
JP_PATH = os.path.join(HERE, "data", "gamefiles", "journal_pins.json")
JPINS = json.load(open(JP_PATH, encoding="utf-8")) if os.path.exists(JP_PATH) else {}
FIXER = {"regina_jones": "Regina Jones", "sebastian_padre_perez": "Padre", "mr_hands": "Mr. Hands", "wakako_okada": "Wakako",
         "dakota_smith": "Dakota", "dino_dinovic": "Dino", "muamar_reyes": "El Capitán", "muamar_el_capitan_reyes": "El Capitán",
         "ncpd_dispatcher": "the NCPD scanner",
         "mr_hands_ep1": "Mr. Hands", "rogue": "Rogue"}
REWARD_FIXER = {"watson": "Regina Jones", "westbrook": "Wakako", "heywood": "Padre", "santo_domingo": "El Capitán",
                "pacifica": "Mr. Hands", "badlands": "Dakota", "city_center": "Dino"}
STORY_CODES = MAIN_ORDER + PL_ORDER

def job_title(k):
    for jk, v in JPINS.items():
        if jk == k or jk.startswith(k + "_"):
            return v.get("title") or k
    return k

def story_prev(k):
    for order in (MAIN_ORDER, PL_ORDER):
        if k in order and order.index(k) > 0:
            return order[order.index(k) - 1]
    return None

def rule_gate(k):
    if re.match(r"^(we|wst|sa|cbj)_ep1|^q30\d|^mq30\d", k) or "_ep1_" in k:
        return [{"any": ["q301"], "kind": "started"}], True
    if re.match(r"^ma_wat_|^sq_q001_", k):           # NCPD jobs and Wilson's gun: while the prologue's main job runs
        return [{"any": ["q001"], "kind": "started"}], True
    if re.match(r"^sts_wat_|^watson_", k):
        return [{"any": ["q001"], "kind": "done"}], True
    return [{"any": ["q101"], "kind": "started"}], True

# The endings come after the point of no return (Nocturne Op55N1, which has no job code of its own in a save: the page
# counts it as done once any ending is). Their scripts' own checks are about which ending runs, not when it opens.
ENDINGS = ["q113", "q114", "q115", "q116", "q201", "q202", "q203", "q204"]
PONR = "02_sickness"
def story_rank(k):
    return (0, MAIN_ORDER.index(k)) if k in MAIN_ORDER else (1, PL_ORDER.index(k)) if k in PL_ORDER else None

def story_fallback(k):
    """when the scripts give a story job no gate: Act 2's jobs open after Playing for Time (its three lines run side
    by side), the point of no return after Search and Destroy, the rest after the job before them"""
    if k in ENDINGS: return [{"any": [PONR], "kind": "started"}]
    if k == PONR: return [{"any": ["q112"], "kind": "done"}]
    if re.match(r"^q1\d\d$", k) and k != "q101": return [{"any": ["q101"], "kind": "done"}]
    prev = story_prev(k)
    return [{"any": [prev], "kind": "done"}] if prev else []

def story_ok(k, j):
    """a story job can't wait on itself, on a later story job, or (for the base game) on Phantom Liberty"""
    if j == k: return False
    rk, rj = story_rank(k), story_rank(j)
    if rk and rj and rk[0] == rj[0] and rj[1] > rk[1]: return False
    if rk and rk[0] == 0 and (rj and rj[0] == 1 or "ep1" in j or re.match(r"^mq30\d", j)): return False
    return True

def drop_implied(pre):
    """drop a gate another one already covers ("done X" covers "started X"; a smaller "any" covers a bigger one).
    A count gate ("N of these done") neither covers nor is covered: its jobs are a tally, not alternatives"""
    out = []
    for i, g in enumerate(pre):
        cover = not g.get("count") and any(
            not h.get("count") and set(h["any"]) <= set(g["any"]) and (h["kind"] == "done" or g["kind"] == "started")
            and (set(h["any"]) != set(g["any"]) or h["kind"] != g["kind"] or j < i)
            for j, h in enumerate(pre) if j != i)
        if not cover: out.append(g)
    return out

DISTRICT_OF = {"wat": "Watson", "wbr": "Westbrook", "hey": "Heywood", "std": "Santo Domingo", "cct": "City Center",
               "pac": "Pacifica", "bls": "Badlands", "ep1": "Dogtown"}
def count_label(g):
    """a count gate's jobs in words: "Regina Jones's Watson gigs". The district comes from the counter's name
    (wat_sts_counter), else the one most of its jobs share; the fixer is the one on most of them (a fixer's tally can
    hold a gig over a district line, like Wakako's rey_09 in Heywood, and a gig can list a second contact)"""
    m = re.match(r"^([a-z0-9]+)_sts_counter$", g.get("counter", ""))
    dc = collections.Counter((re.match(r"^sts_([a-z0-9]+)_", j) or [None, ""])[1] for j in g["any"])
    d = DISTRICT_OF.get(m.group(1) if m else dc.most_common(1)[0][0], "")
    fc = collections.Counter(c for j in g["any"] for c in (UNL.get(j) or {}).get("contacts", []) if c in FIXER and c != "ncpd_dispatcher")
    top = fc.most_common(1)
    f = FIXER[top[0][0]] if top and top[0][1] * 2 > len(g["any"]) else ""
    kind = "gigs" if all(j.startswith("sts_") for j in g["any"]) else "jobs"
    return " ".join(x for x in ((f + "'s") if f else "", d, kind) if x)

def job_how(k, u):
    """a short note on how the job comes to you, for gigs, NCPD activities and fixers' reward gigs"""
    d, sub = (u or {}).get("district", ""), (u or {}).get("subdistrict", "")
    place = ", ".join(x for x in (sub, d) if x)
    fx = [FIXER.get(c, c.replace("_", " ").title()) for c in (u or {}).get("contacts", []) if c != "ncpd_dispatcher"]
    m = re.match(r"^(watson|westbrook|heywood|santo_domingo|pacifica|badlands|city_center)_reward$", k)
    if m:
        f = REWARD_FIXER.get(m.group(1), "the fixer")
        return f"A gig from {f}: offered later in {f}'s list, so keep doing {f}'s gigs until it comes."
    if k.startswith("sts_"):
        return f"A gig from {fx[0] if fx else 'the district fixer'}" + (f" in {place}" if place else "") + ": once it's open, the fixer calls or texts you, or it shows on your map."
    if k.startswith("ma_"):
        return "An NCPD Scanner job" + (f" in {place}" if place else "") + ": it shows on your map once you're in the area."
    return ""

def apply_unlocks(k, q):
    u = UNL.get(k)
    pre = [dict({"any": g["any"], "kind": g["kind"]}, **({"count": g["count"], "label": count_label(g)} if g.get("count") else {}))
           for g in (u or {}).get("pre", [])]
    est = any(g.get("basis") == "rule" for g in (u or {}).get("pre", []))
    if k in STORY_CODES or k == PONR:          # story jobs: the scripts' gate, else story_fallback
        pre = [] if k in ENDINGS else [g for g in pre if g.get("basis") != "rule"]
        pre = [dict(g, any=[j for j in g["any"] if story_ok(k, j)]) for g in pre]
        pre = [g for g in pre if g["any"]] or story_fallback(k)
        est = False                            # endings and the point of no return: their note says when
    elif not pre:
        pre, est = rule_gate(k)
    q["pre"] = drop_implied(pre)
    if est: q["est"] = True
    if (u or {}).get("facts"): q["facts"] = u["facts"]   # what the game checks: the page reads them from a save's sav.dat
    soft = sorted({a for g in (u or {}).get("soft", []) for a in g["any"]})
    if soft: q["soft"] = soft
    how = job_how(k, u)
    if k in ENDINGS: how = "An ending: it opens once you reach the point of no return (Nocturne Op55N1), so save before you start it."
    if k == PONR: how = "The point of no return: it opens once Search and Destroy is done. A save counts it as done once you've finished an ending."
    if k == PONR: q["doneIf"] = [e for e in ENDINGS if e in quests]
    if how: q["how"] = how
    q.pop("prereqs", None); q.pop("otherGates", None)

for k, q in quests.items():
    apply_unlocks(k, q)

# ---------- weapons ----------
weapons = []
for f in ["weapons_handguns.json", "weapons_auto.json", "weapons_long.json", "weapons_melee.json", "weapons_pl.json"]:
    weapons += json.load(open(os.path.join(R, f), encoding="utf-8"))

FIX = {  # verified on the Cyberpunk Wiki (Fandom) page for each weapon, 2026-11-08
    "Satori": {"effect": "Lets you leap at distant enemies. Sheathed, hold attack for a Quickdraw that always causes Bleeding; on a target already bleeding from Nehan it causes Hemorrhaging, which drains their Health and heals you.",
               "stats": "Katana · 133 dmg/hit · 2.1 attacks/s · 25% armor pen", "manufacturer": "Arasaka",
               "howToGet": "The Heist: leaning against a seat in Saburo Arasaka's AV on the Konpeki Plaza roof pad.",
               "missable": False, "missableNote": "If you missed it, Herold Lowe sells it at EBM Petrochem Stadium in Dogtown (Phantom Liberty).",
               "confidence": "high", "sources": ["https://cyberpunk.fandom.com/wiki/Satori"]},
    "Mox": {"effect": "Judy's mods make it lighter and more precise (better handling, faster reload). With an enemy close by, Shock and Knockdown chances jump.",
            "stats": "Shotgun · 8 shells · 6 pellets · 404 dmg/hit · 0.9 shots/s · uniform spread", "manufacturer": "Budget Arms", "baseWeapon": "Carnage",
            "howToGet": "Judy gives it to V after Pyramid Song.", "requires": [{"id": "sq030_judy_romance", "name": "Pyramid Song", "state": "done"}],
            "unlockSummary": "After Pyramid Song (Judy)", "phase": "Act 2", "confidence": "high", "sources": ["https://cyberpunk.fandom.com/wiki/Mox"]},
}

GATES = {  # not unlocked by story progress
    "Yasha": "Promo item: a Twitch drop from 2023 that has ended",
    "Black Unicorn": "Promo item: reward for linking a GOG account",
}

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

seen = set(); out = []
for w in weapons:
    name = w["name"].strip()
    if name.lower() in seen: continue
    seen.add(name.lower())
    w.update(FIX.get(name, {}))
    reqs = []
    for r in (w.get("requires") or []):
        k = key_of(r.get("id"))
        if not k: continue
        nm = r.get("name") or (quests.get(k, {}).get("names") or [k])[0]
        reqs.append({"id": r.get("id"), "name": nm, "state": "active" if r.get("state") == "active" else "done"})
    dlc = "PL" if str(w.get("dlc", "")).upper().startswith("PL") or w.get("phase") == "Phantom Liberty" else "Base"
    if not reqs:
        if dlc == "PL": reqs = [{"id": "q301_crash", "name": "Dog Eat Dog", "state": "done"}]
        elif w.get("phase") in ("Act 2", "Act 3", "Post-game") and name not in ("Black Unicorn", "Yasha"):
            reqs = [{"id": "q101_resurrection", "name": "Playing for Time", "state": "done"}]
    tech = w.get("tech") or "n/a"
    if w.get("category") in ("Blade", "Blunt") and tech in ("Power", ""): tech = "n/a"
    out.append({
        "id": slug(name), "name": name, "category": w.get("category", ""), "type": w.get("type", ""), "tech": tech,
        "damageType": w.get("damageType", ""), "manufacturer": w.get("manufacturer", "") if w.get("manufacturer", "").lower() != "unverified" else "",
        "effect": w.get("effect", ""), "stats": w.get("stats", ""), "howToGet": w.get("howToGet", ""), "location": w.get("location", ""),
        "requires": reqs, "unlockSummary": w.get("unlockSummary", ""), "phase": w.get("phase", ""),
        "missable": bool(w.get("missable")), "missableNote": w.get("missableNote", ""),
        "choiceDependent": w.get("choiceDependent") if w.get("choiceDependent") not in (None, "null", "") else "",
        "dlc": dlc, "playstyle": w.get("playstyle", ""), "build": w.get("build", ""),
        "sources": w.get("sources") or [], "confidence": w.get("confidence", "medium"),
        "gate": GATES.get(name, ""),
    })

# ---------- wiki-verified overrides + iconics the first research pass missed ----------
ver_path = os.path.join(R, "verified.json")
CAT_BY_TYPE = {"pistol": "Handgun", "revolver": "Handgun", "smg": "SMG", "assault rifle": "Assault Rifle", "shotgun": "Shotgun",
               "double-barrel shotgun": "Shotgun", "lmg": "LMG", "hmg": "HMG", "precision rifle": "Precision Rifle", "sniper rifle": "Sniper Rifle",
               "katana": "Blade", "sword": "Blade", "machete": "Blade", "chainsword": "Blade", "knife": "Blade",
               "one-handed club": "Blunt", "two-handed club": "Blunt", "hammer": "Blunt", "throwing knife": "Throwable", "throwing axe": "Throwable"}
MELEE = {"Blade", "Blunt", "Throwable"}

def qname(qid):
    k = key_of(qid)
    return (quests.get(k, {}).get("names") or [k])[0]

def apply_ver(w, v, is_new=False):
    if v.get("wiki"):
        w["sources"] = ["https://cyberpunk.fandom.com/wiki/" + v["wiki"]]
    if v.get("type"): w["type"] = v["type"]
    cat = v.get("cat") or CAT_BY_TYPE.get(str(v.get("type", "")).lower())
    if cat: w["category"] = cat
    if w.get("category") in MELEE: w["tech"] = "n/a"
    elif v.get("tech"): w["tech"] = v["tech"]
    if v.get("mfr"): w["manufacturer"] = v["mfr"]
    if v.get("dph"):
        melee = w.get("category") in MELEE
        parts = [w.get("type", ""), f"{v['dph']:g} dmg/hit", f"{v['aps']:g} {'attacks' if melee else 'shots'}/s"]
        if v.get("mag"): parts.append(f"{v['mag']} rds")
        if v.get("proj") and v["proj"] > 1: parts.append(f"{v['proj']} pellets")
        w["stats"] = " · ".join(p for p in parts if p)
    for src, dst in (("eff", "effect"), ("get", "howToGet"), ("loc", "location"), ("phase", "phase"), ("dlc", "dlc"),
                     ("play", "playstyle"), ("build", "build"), ("gate", "gate"), ("minLevel", "minLevel")):
        if v.get(src) not in (None, ""): w[dst] = v[src]
    if "miss" in v: w["missable"] = bool(v["miss"])
    if v.get("lowe"): w["lowe"] = True
    if v.get("choice"): w["choiceDependent"] = v["choice"]
    if "req" in v:
        w["requires"] = [{"id": i, "name": qname(i), "state": s} for i, s in v["req"]]
        w["unlockSummary"] = ""
    if v.get("missable") is False: w["missable"] = False
    w["confidence"] = v.get("confidence") or ("high" if v.get("wiki") else w.get("confidence", "medium"))
    w["verified"] = bool(v.get("wiki"))
    if v.get("gate") and "missableNote" in w: w["missableNote"] = ""
    return w

if os.path.exists(ver_path):
    ver = json.load(open(ver_path, encoding="utf-8"))
    by_name = {w["name"].lower(): w for w in out}
    for name, v in ver.items():
        if name.startswith("_"): continue
        if name.lower() in by_name: apply_ver(by_name[name.lower()], v)
        else: print("verified entry with no match:", name)
    for name, v in (ver.get("_new") or {}).items():
        w = {"id": slug(name), "name": name, "category": "", "type": "", "tech": "", "damageType": "", "manufacturer": "", "effect": "", "stats": "",
             "howToGet": "", "location": "", "requires": [], "unlockSummary": "", "phase": "", "missable": False, "missableNote": "",
             "choiceDependent": "", "dlc": "Base", "playstyle": "", "build": "", "sources": [], "confidence": "high", "gate": ""}
        out.append(apply_ver(w, v, is_new=True))

# ---------- corrections from the Steam-guide cross-check (data/gamefiles/guide_check.json), each settled in the game files ----------
GC_PATH = os.path.join(HERE, "data", "gamefiles", "guide_check.json")
GC = json.load(open(GC_PATH, encoding="utf-8")) if os.path.exists(GC_PATH) else {}
for name, v in (GC.get("_new") or {}).items():
    w = {"id": slug(name), "name": name, "category": "", "type": "", "tech": "", "damageType": "", "manufacturer": "", "effect": "", "stats": "",
         "howToGet": "", "location": "", "requires": [], "unlockSummary": "", "phase": "", "missable": False, "missableNote": "",
         "choiceDependent": "", "dlc": "Base", "playstyle": "", "build": "", "sources": [], "confidence": "high", "gate": ""}
    apply_ver(w, {"type": v.get("type"), "cat": v.get("category"), "eff": v.get("effect"), "get": v.get("get"), "req": v.get("req"),
                  "phase": v.get("phase"), "dlc": v.get("dlc"), "miss": v.get("miss", False), "confidence": "high"}, is_new=True)
    w["tech"], w["damageType"] = v.get("tech", "n/a"), v.get("damageType", "")
    out.append(w)
by_id = {w["id"]: w for w in out}
n_gc = 0
for wid, v in GC.items():
    if wid.startswith("_"): continue
    w = by_id.get(wid)
    if not w: print("guide_check entry with no match:", wid); continue
    if "get" in v: w["howToGet"] = v["get"]
    if "miss" in v: w["missable"] = bool(v["miss"])
    if "choice" in v: w["choiceDependent"] = v["choice"]
    for k in ("missableNote", "confidence", "lostIf"):
        if k in v: w[k] = v[k]
    n_gc += 1
print(f"guide cross-check corrections: {n_gc} | new: {len(GC.get('_new') or {})}")

# Build advice: only the 2.x attribute trees and the weapon class each covers (no perk names that aren't verified)
TREE = {"Handgun": ("Cool", "pistols and revolvers"), "SMG": ("Reflexes", "SMGs"), "Assault Rifle": ("Reflexes", "assault rifles"),
        "Shotgun": ("Body", "shotguns"), "LMG": ("Body", "heavy weapons"), "HMG": ("Body", "heavy weapons"),
        "Precision Rifle": ("Cool", "precision rifles"), "Sniper Rifle": ("Cool", "sniper rifles"), "Blade": ("Reflexes", "blades"),
        "Blunt": ("Body", "blunt weapons"), "Throwable": ("Cool", "throwing weapons")}
def build_text(w):
    t = TREE.get(w.get("category"))
    if not t: return ""
    parts = [f"{t[0]} tree ({t[1]})"]
    if w.get("tech") == "Tech": parts.append("Technical Ability tree (charged Tech shots)")
    if w.get("tech") == "Smart": parts.append("Intelligence tree (Smart weapons)")
    return " + ".join(parts)

# damage type and manufacturer from the first pass were often guessed: drop the guessed damage type on verified entries
for w in out:
    if w.get("verified"): w["damageType"] = ""
    w["build"] = build_text(w) if w.get("type") != "Grenade" else ""   # grenades aren't thrown weapons: no tree advice
    w["playstyle"] = " ".join(s for s in re.split(r"(?<=[.!?])\s+", w.get("playstyle", "")) if not re.search(r"smart ?link|gunslinger|dead ?eye|artisan", s, re.I)).strip()
    img = os.path.join(HERE, "img", w["id"] + ".webp")
    if os.path.exists(img):  # embed so index.html is one self-contained file
        import base64
        w["img"] = "data:image/webp;base64," + base64.b64encode(open(img, "rb").read()).decode("ascii")
    else:
        w["img"] = ""

# ---------- map locations: research results + coordinate datasets ----------
LOCDIR = os.path.join(R, "locations")
def norm(s): return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())
places = []
for f in ("locations.json", "dogtown.json"):
    p = os.path.join(LOCDIR, f)
    if os.path.exists(p):
        for e in json.load(open(p, encoding="utf-8")):
            e["dt"] = f == "dogtown.json"
            places.append(e)
by_name = {norm(p["name"]): p for p in places}
ft_by = {norm(p["name"]): p for p in places if p.get("kind") == "fast-travel"}

def pretty(n):
    n = re.sub(r"\s*\(.*?\)", "", n); n = re.sub(r"^(LS|TC|BS)\s+", "", n)
    n = re.sub(r"\s+(EXT|INT)(?=\s|$)", "", n).replace("_", " ").strip()
    return n[:1].upper() + n[1:]

def lmkeys(n):
    n = re.sub(r"\(.*?\)", "", n)
    n = re.sub(r"^(LS|TC|BS)\s+", "", n)
    n = re.sub(r"(?<![A-Za-z])(EXT|INT|interior|exterior|lobby|2nd [Ff]loor|bldg|view)(?![A-Za-z])", "", n)
    k = norm(n); ks = {k}
    for pre in ("metro", "the"):
        if k.startswith(pre): ks.add(k[len(pre):])
    for suf in ("club", "bar"):
        for x in list(ks):
            if x.endswith(suf): ks.add(x[:-len(suf)])
    return {x for x in ks if len(x) >= 6}

lm = []
for p in places:
    if p.get("kind") not in ("landmark", "vendor", "fast-travel"): continue
    if re.match(r"(Relic|Tarot)\b", p["name"]) or re.match(r"[A-Z]{2}_[A-Z]{2}_\d", p["name"]): continue
    for k in lmkeys(p["name"]): lm.append((k, p))
lm.sort(key=lambda kp: -len(kp[0]))
# hand-checked aliases: wording the job texts use -> a place in the coordinate data
ALIAS = {"dvebunike": "Ebunike Docks", "konpekiplaza": "Konpeki Plaza - Plaza Exterior", "aldecaldocamp": "Nomad Camp",
         "wraiths": "Wraith Camp", "montezuma": "Montezuma's EXT boxing (No Easy Way Out)", "xenakis": "LS Alex safehouse INT"}
# Dogtown entries name the job they belong to in brackets, e.g. "Hasan's Pad (Go Your Own Way)"
by_job = {}
for p in places:
    for q in re.findall(r"\(([^)]+)\)", p["name"]):
        by_job.setdefault(norm(q), p)
sub_c = {norm(re.sub(r"\s*\(.*\)$", "", p["name"])): p for p in places if p.get("kind") in ("subdistrict-center", "area-center")}
dist_c = {norm(re.sub(r"\s*\(.*\)$", "", p["name"])): p for p in places if p.get("kind") == "district-center"}
dft = [p for p in places if p["dt"] and p.get("kind") == "fast-travel"]
if dft: dist_c["dogtown"] = {"name": "Dogtown", "x": sum(p["x"] for p in dft) / len(dft), "y": sum(p["y"] for p in dft) / len(dft)}
NCPD = ("Assault in Progress", "Reported Crime", "Suspected Organized Crime Activity", "Increased Criminal Activity", "Cyberpsycho Sighting")
locres = {}
for i in range(1, 6):
    p = os.path.join(LOCDIR, f"result_{i}.json")
    if os.path.exists(p):
        for r in json.load(open(p, encoding="utf-8")): locres[r["name"].lower()] = r

def clean(s):
    s = re.sub(r"\((?:[^)]*unverif[^)]*|[^)]*unconfirm[^)]*)\)", "", str(s or ""), flags=re.I)
    return "" if re.search(r"^\s*(unverified|unknown|n/?a|none)\b", s, re.I) else s.strip(" ;,")

def first(s): return norm(re.split(r"[(,/]", s or "")[0])

def resolve(w):
    r = locres.get(w["name"].lower())
    if not r: return None
    act = r.get("actionType") or ""
    job = r.get("jobName") or ""
    for t in NCPD:
        if job.startswith(t): act = t
    sub = clean(r.get("subdistrict")); dist = clean(r.get("district")); spot = clean(r.get("spot")); ft = clean(r.get("nearestFastTravel"))
    if norm(dist).startswith("dogtown"): dist = "Dogtown"  # the game's map calls it Dogtown, not "Dogtown (Pacifica)"
    dog = "dogtown" in norm(dist)
    # where the weapon should be, roughly: used to reject a same-named place on the other side of the map
    anchor = sub_c.get(first(sub)); lim = 1600
    if not anchor: anchor = dist_c.get(first(dist)); lim = 3200
    def ok(p):
        if p["dt"] != dog: return False
        return not anchor or math.hypot(p["x"] - anchor["x"], p["y"] - anchor["y"]) <= lim
    x = y = None; prec = ""
    c = r.get("coords")
    if isinstance(c, dict) and c.get("x") is not None: x, y, prec = c["x"], c["y"], "exact"
    if x is None and spot:
        ns = norm(re.sub(r"\([^)]*\)", "", spot))  # bracketed asides name other places ("job starts at ...")
        for k, name in ALIAS.items():
            p = by_name.get(norm(name))
            if k in ns and p: x, y, prec = p["x"], p["y"], f"at {pretty(p['name'])}"; break
        if x is None:
            for k, p in lm:
                if k in ns and ok(p): x, y, prec = p["x"], p["y"], f"at {pretty(p['name'])}"; break
    if x is None and ft:
        for part in re.split(r"/|\bor\b|\balt:", re.sub(r"\((?!alt:)[^)]*\)", "", ft)):
            p = ft_by.get(norm(part)) or by_name.get(norm(part))
            if p and ok(p): x, y, prec = p["x"], p["y"], f"near {'fast travel ' if p.get('kind') == 'fast-travel' else ''}{pretty(p['name'])}"; break
    if x is None and job:
        p = by_job.get(norm(re.sub(r"^(Gig|Side Job|Main Job):\s*", "", job)))
        if p and ok(p): x, y, prec = p["x"], p["y"], f"at {pretty(p['name'])} (a spot from this job)"
    if x is None and sub:
        p = sub_c.get(first(sub))
        if not p and dog:
            p = next((q for k, q in lm if q["dt"] and first(sub) and (k == first(sub) or k.startswith(first(sub)))), None)
        if p: x, y, prec = p["x"], p["y"], f"somewhere in {re.split(r'[(,/]', sub)[0].strip()} (approximate)"
    if x is None and dist and dog:  # a whole district is too vague to pin, except small Dogtown
        p = dist_c.get(first(dist))
        if p: x, y, prec = p["x"], p["y"], f"somewhere in {re.split(r'[(,/]', dist)[0].strip()} (approximate)"
    if act == "Promo" or re.search(r"\bvarious\b|\brandom\b", sub + " " + spot[:40], re.I): x = y = None; prec = ""
    return {"act": act, "job": job, "oneAndDone": bool(r.get("oneAndDone")), "district": dist, "subdistrict": sub, "spot": spot,
            "ft": ft, "x": x, "y": y, "prec": prec, "approx": "approximate" in prec,
            "line": [q.get("job", "") + (f" — starts: {clean(q.get('startsAt'))}" if clean(q.get("startsAt")) else "") for q in (r.get("questLine") or [])][:8],
            "conf": r.get("confidence", "low"), "notes": r.get("notes", "")[:300]}

# per-weapon precise picks (data/locations/pick_*.json): a dataset point chosen by hand for each weapon
picks = {}
for f in sorted(os.listdir(LOCDIR)) if os.path.isdir(LOCDIR) else []:
    if f.startswith("pick_") and f.endswith(".json"):
        for r in json.load(open(os.path.join(LOCDIR, f), encoding="utf-8")): picks[r["name"].lower()] = r
PREC_LABEL = {"spot": "exact spot", "building": "the building", "street": "nearby street or fast travel point", "area": "rough area only"}

def precision_of(loc):
    if loc["x"] is None: return "", ""
    if loc["approx"]: return "area", ""
    m = re.match(r"(at|near(?: fast travel)?) (.+?)(?: \(a spot from this job\))?$", loc["prec"])
    if m: return ("street" if m.group(1).startswith("near") else "building"), m.group(2)
    return "building", ""

n_pick = 0
for w in out:
    loc = resolve(w)
    w["loc"] = loc
    if not loc: continue
    loc["precision"], loc["pointName"] = precision_of(loc)
    loc["place"] = ""; loc["sameSpotAs"] = []
    pk = picks.get(w["name"].lower())
    if pk:
        loc["place"] = clean(pk.get("place"))
        loc["sameSpotAs"] = [n for n in (pk.get("sameSpotAs") or []) if isinstance(n, str)]
        if pk.get("x") is not None and pk.get("y") is not None and loc["act"] != "Promo":
            loc["x"], loc["y"] = float(pk["x"]), float(pk["y"])
            loc["precision"] = pk.get("precision") if pk.get("precision") in PREC_LABEL else "building"
            loc["pointName"] = pretty(pk.get("pointName") or "")
            loc["approx"] = loc["precision"] == "area"
            loc["prec"] = PREC_LABEL[loc["precision"]] + (f" ({loc['pointName']})" if loc["pointName"] else "")
            n_pick += 1
        elif "x" in pk and pk.get("x") is None:
            # the spot pass decided there is no honest pin (V's stash, random airdrop): drop the fallback pin
            loc["x"] = loc["y"] = None; loc["precision"] = ""; loc["pointName"] = ""; loc["approx"] = False; loc["prec"] = ""
    if loc["subdistrict"] or loc["district"]:
        w["location"] = ", ".join(x for x in (loc["place"], loc["subdistrict"], loc["district"]) if x)
print(f"precise picks applied: {n_pick}")

# weapons added by the guide cross-check have no location research: their pin is the job's own map pin (guide_check.json)
for name, v in (GC.get("_new") or {}).items():
    p, w = v.get("pin"), by_id.get(slug(name))
    if not p or not w or w.get("loc"): continue
    w["loc"] = {"act": "Side Job", "job": "", "oneAndDone": False, "district": p["district"], "subdistrict": p["subdistrict"], "spot": "",
                "ft": p.get("ft", ""), "x": float(p["x"]), "y": float(p["y"]), "prec": PREC_LABEL["building"], "approx": False, "line": [],
                "conf": "high", "notes": "", "precision": "building", "pointName": "", "place": "", "sameSpotAs": [],
                "game": {"source": "the job objective's map pin", "ref": clean(p["label"])[:160]}}
    w["location"] = ", ".join(x for x in (p["subdistrict"], p["district"]) if x)

# game-data pass (data/gamefiles/game_pins.json, from tools/gamefiles/resolve_pins.py): positions read from the game's
# own files (where the item is placed, the container or boss that has it, the scene that hands it over). It wins over
# every earlier source; rows with "apply": false are left for review.
GP = os.path.join(HERE, "data", "gamefiles", "game_pins.json")
SRC_TEXT = {"placed": "the item placed in the world", "pickup": "the job's loot container or pickup", "boss": "the boss's spawn point",
            "scene": "the hand-over scene's location", "quest": "the job objective's map pin", "npc": "the NPC's spot in the job",
            "vendor": "the vendor's spot"}
n_game = n_new = 0
if os.path.exists(GP):
    game = {r["id"]: r for r in json.load(open(GP, encoding="utf-8"))}
    for w in out:
        loc, g = w.get("loc"), game.get(w["id"])
        if not loc or not g or not g.get("apply") or g.get("x") is None or loc["act"] == "Promo":
            continue
        loc["before_game"] = [round(loc["x"], 2), round(loc["y"], 2)] if loc["x"] is not None else None
        n_new += loc["x"] is None
        loc["x"], loc["y"] = float(g["x"]), float(g["y"])
        loc["precision"] = g["precision"] if g.get("precision") in PREC_LABEL else "building"
        loc["pointName"] = clean(g.get("pointName") or "")
        loc["approx"] = loc["precision"] == "area"
        loc["prec"] = PREC_LABEL[loc["precision"]] + (f" ({loc['pointName']})" if loc["pointName"] else "")
        loc["game"] = {"source": SRC_TEXT.get(g["source"], g["source"]), "ref": clean(g.get("label") or "")[:160]}
        n_game += 1
print(f"game-data pins applied: {n_game} (new: {n_new})")

# hand-picked game-data pins (data/gamefiles/anchor_pins.json) for the few weapons the automatic pass can't place:
# a job objective's journal pin, or the placed world object the weapon lies next to
AP = os.path.join(HERE, "data", "gamefiles", "anchor_pins.json")
SRC_TEXT["landmark"] = "a placed spot next to it"
n_anchor = 0
for a in json.load(open(AP, encoding="utf-8"))["pins"] if os.path.exists(AP) else []:
    w = next((x for x in out if x["id"] == a["id"]), None); loc = w and w.get("loc")
    if not loc: continue
    loc["before_game"] = [round(loc["x"], 2), round(loc["y"], 2)] if loc["x"] is not None else None
    loc["x"], loc["y"] = float(a["x"]), float(a["y"])
    loc["precision"] = a["precision"] if a.get("precision") in PREC_LABEL else "building"
    loc["pointName"] = a.get("pointName", ""); loc["approx"] = loc["precision"] == "area"; loc["sameSpotAs"] = []
    loc["prec"] = PREC_LABEL[loc["precision"]] + (f" ({loc['pointName']})" if loc["pointName"] else "")
    loc["game"] = {"source": SRC_TEXT.get(a["source"], a["source"]), "ref": clean(a["label"])[:160]}
    n_anchor += 1
print(f"hand-picked game-data pins applied: {n_anchor}")

# a blank subdistrict: the game's own, from the nearest fast travel point (data/gamefiles/fast_travel.json) within 300 m of
# where you get the weapon, if it lies in the same district
FTP = os.path.join(HERE, "data", "gamefiles", "fast_travel.json")
ft_pts = [p for p in json.load(open(FTP, encoding="utf-8")) if p.get("subdistrict")] if os.path.exists(FTP) else []
BADLANDS = {"Northern Badlands", "Southern Badlands"}
n_sub = 0
for w in out:
    loc = w.get("loc")
    if not loc or loc.get("subdistrict") or not loc.get("district") or not ft_pts: continue
    src = loc["drop"] if (loc.get("drop") or {}).get("x") is not None else loc
    if src.get("x") is None: continue
    p = min(ft_pts, key=lambda q: math.hypot(q["x"] - src["x"], q["y"] - src["y"]))
    pd = p.get("district") or ("Badlands" if p["subdistrict"] in BADLANDS else None)
    if math.hypot(p["x"] - src["x"], p["y"] - src["y"]) <= 300 and pd == loc["district"]:
        loc["subdistrict"] = p["subdistrict"]; n_sub += 1
        w["location"] = ", ".join(x for x in (loc["place"], loc["subdistrict"], loc["district"]) if x)
print(f"subdistricts filled from the game's fast travel points: {n_sub}")

# quest-start pass (data/gamefiles/quest_starts.json + data/gamefiles/obtain_notes/*.json): weapons tied to a job are
# pinned where the job starts (its first located objective, or the first place a call/message sends you). Weapons you
# could miss ("missable") keep their real spot as loc.drop, shown and linked when selected. Notes say how to get them.
QS = os.path.join(HERE, "data", "gamefiles", "quest_starts.json")
ND = os.path.join(HERE, "data", "gamefiles", "obtain_notes")
notes = {}
for f in sorted(os.listdir(ND)) if os.path.isdir(ND) else []:
    if f.endswith(".json"):
        for r in json.load(open(os.path.join(ND, f), encoding="utf-8")):
            notes[r["id"]] = r
for name, v in (GC.get("_new") or {}).items():       # the guide cross-check's new weapons: what their job does, from the game files
    if v.get("pin"): notes.setdefault(slug(name), {"id": slug(name), "kind": "missable" if v.get("miss") else "guaranteed", "note": v["pin"].get("note", "")})
starts ={r["id"]: r for r in json.load(open(QS, encoding="utf-8"))} if os.path.exists(QS) else {}
OV = os.path.join(HERE, "data", "gamefiles", "obtain_overrides.json")
over = {k: v for k, v in (json.load(open(OV, encoding="utf-8")).items() if os.path.exists(OV) else []) if not k.startswith("_")}
named = []                                    # fast travel points and landmarks, to name where a quest starts
for f in ("locations.json", "dogtown.json"):
    fp = os.path.join(LOCDIR, f)
    for r in (json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else []):
        if r.get("x") is not None and r.get("kind") in ("fast-travel", "landmark"):
            named.append((pretty(r["name"]), r["x"], r["y"]))


def near_name(x, y, limit=200.0):
    best = min(named, key=lambda n: (n[1] - x) ** 2 + (n[2] - y) ** 2, default=None)
    return best[0] if best and math.hypot(best[1] - x, best[2] - y) <= limit else ""


kinds = {}
for w in out:
    loc = w.get("loc")
    if not loc: continue
    n, q, o = notes.get(w["id"]) or {}, starts.get(w["id"]) or {}, over.get(w["id"]) or {}
    gsrc = (loc.get("game") or {}).get("source", "")
    for k in ("district", "subdistrict"):
        if o.get(k): loc[k] = o[k]
    if o.get("drop"):
        loc["x"], loc["y"] = float(o["drop"][0]), float(o["drop"][1])
        loc["precision"] = o.get("precision", loc.get("precision"))
    kind = n.get("kind") or ("no_pin" if loc["x"] is None else "no_job" if not q.get("job_key") else
                             "guaranteed" if gsrc.startswith("the hand-over") and not w.get("missable") and not w.get("choiceDependent") else "missable")
    loc["kind"] = kind; kinds[kind] = kinds.get(kind, 0) + 1
    if n.get("note"): loc["note"] = clean(n["note"])
    if kind == "missable" and n.get("miss_how"): loc["missHow"] = clean(n["miss_how"])
    gc = GC.get(w["id"]) or {}                        # the guide cross-check's corrections win over the research notes
    if gc.get("where"): loc["note"] = gc["where"]
    if kind == "missable" and gc.get("missHow"): loc["missHow"] = gc["missHow"]
    drop_label = gc.get("pointName") or n.get("drop_label")      # a correction names the spot too (Erebus's repair bay)
    if drop_label and loc["x"] is not None:
        loc["pointName"] = clean(drop_label)
        loc["prec"] = PREC_LABEL.get(loc.get("precision") or "building", "") + f" ({loc['pointName']})"
    # the game's own map marker for the weapon's activity (quest_starts.json "marker", from data/gamefiles/poi_pins.json)
    # is where the in-game map shows it: it becomes the pin for any weapon, and the weapon's spot the gold diamond once
    # it lies more than 30 m away. Without a marker, the job's first located objective (missable/guaranteed jobs only).
    mk = q.get("marker")
    show = q.get("show_start") and o.get("show_start", True) and (mk or kind in ("guaranteed", "missable")) and loc["x"] is not None
    if show and math.hypot(q["start"]["x"] - loc["x"], q["start"]["y"] - loc["y"]) <= (30 if mk else 100):
        show = False                          # an override moved the drop next to the start: one pin
    if show:
        st = q["start"]
        place, word = near_name(st["x"], st["y"]), "near"
        if not place:
            place, word = near_name(st["x"], st["y"], 1000.0), "around"
        text = st["text"]
        if mk:                                # name the activity the marker stands for, as the game's map calls it
            what = re.sub(r"^(Side Job|Main Job):\s*", "", re.sub(r"\s*\(.*?\)\s*$", "", loc.get("job") or q.get("job_title") or "")) or mk["kind"]
            # the journal's own titles: gigs carry "Gig:", side jobs only their name; activities without a journal job
            # (Increased Criminal Activity, NCPD) get the marker's kind in front, as the game's map tooltip does
            text = what if what.startswith((mk["kind"], "Gig", "Side Job", "Main Job")) or mk["kind"] == "Side Job" else f"{mk['kind']}: {what}"
            # and where it is by the game's own fast travel names (the in-game map's), not a dataset point's name
            fts = [p for p in ft_pts if p.get("onMap") and p.get("name")]
            fp = min(fts, key=lambda p: math.hypot(p["x"] - st["x"], p["y"] - st["y"])) if fts else None
            fd = math.hypot(fp["x"] - st["x"], fp["y"] - st["y"]) if fp else 1e9
            place, word = (fp["name"], "near") if fd <= 300 else ((fp.get("subdistrict") or ""), "in") if fp and fd <= 1000 else ("", "")
        label = text.rstrip(".") + (f" ({word} {place})" if place and place.lower() not in text.lower() else "")
        loc["drop"] = {"x": loc["x"], "y": loc["y"], "label": clean(n.get("drop_label") or loc.get("pointName") or "")}
        loc["start"] = {"x": st["x"], "y": st["y"], "label": label, "text": text, "phone": bool(q.get("phone")), "caller": q.get("caller")}
        if mk:
            loc["start"].update({"marker": True, "kind": mk["kind"]})
        loc["x"], loc["y"] = float(st["x"]), float(st["y"])
        loc["precision"], loc["approx"] = "building", False
        loc["pointName"] = label
        loc["prec"] = ("the game's map marker (" if mk else "where the quest starts (") + label + ")"
    if loc["subdistrict"] or loc["district"]:
        w["location"] = ", ".join(x for x in (loc["place"], loc["subdistrict"], loc["district"]) if x)
print("quest-start pass:", kinds, "| start pins:", sum(1 for w in out if (w.get("loc") or {}).get("start")), "| notes:", len(notes))
# check: every weapon whose activity has a game map marker is pinned on it (or lies within 30 m of it)
n_mk = off_mk = 0
for w in out:
    q, loc = starts.get(w["id"]) or {}, w.get("loc") or {}
    if not q.get("marker") or loc.get("x") is None: continue
    n_mk += 1
    d = math.hypot(q["start"]["x"] - loc["x"], q["start"]["y"] - loc["y"])
    if d > 30:
        off_mk += 1; print(f"  {w['id']}: pinned {d:.0f} m from its game map marker ({q['marker']['id']})")
print(f"weapons on their game map marker: {n_mk - off_mk} of {n_mk} | with the weapon's own spot as a diamond: {sum(1 for w in out if (w.get('loc') or {}).get('start', {}).get('marker'))}")

MAP = None
mp = os.path.join(HERE, "img", "_map.webp")
if os.path.exists(mp):
    import base64
    MAP = {"img": "data:image/webp;base64," + base64.b64encode(open(mp, "rb").read()).decode("ascii"), "size": 1536, "world": 16000}
    MAP["lowe"] = [-1400.66, -2007.36]   # Herold Lowe's stall: spawn of Character.cz_stadium_black_market_01 (world index)
    # labels drawn on the map, all from the game files (data/gamefiles/fast_travel.json, tools/gamefiles/fast_travel.py):
    # every fast travel point the in-game map shows, with its in-game name; subdistrict and district names sit at the
    # median of their fast travel points (Dogtown and the Badlands get district-size labels, as on the in-game map).
    gft = [g for g in json.load(open(os.path.join(HERE, "data", "gamefiles", "fast_travel.json"), encoding="utf-8")) if g["onMap"] and g["name"]]
    def med(ps): xs = sorted(p["x"] for p in ps); ys = sorted(p["y"] for p in ps); return xs[len(xs) // 2], ys[len(ys) // 2]
    groups_d, groups_s = {}, {}
    for g in gft:
        d = g["district"] or ("Badlands" if "Badlands" in (g["subdistrict"] or "") else g["subdistrict"])
        if d: groups_d.setdefault(d, []).append(g)
        if g["district"] and g["subdistrict"] and g["subdistrict"] != g["district"]: groups_s.setdefault(g["subdistrict"], []).append(g)
        elif "Badlands" in (g["subdistrict"] or ""): groups_s.setdefault(g["subdistrict"], []).append(g)
    labels = [{"n": n, "t": "d", "x": round(med(ps)[0]), "y": round(med(ps)[1])} for n, ps in sorted(groups_d.items())]
    labels += [{"n": n, "t": "s", "x": round(med(ps)[0]), "y": round(med(ps)[1])} for n, ps in sorted(groups_s.items())]
    labels += [{"n": g["name"], "t": "ft", "x": round(g["x"], 1), "y": round(g["y"], 1)} for g in gft]
    MAP["labels"] = labels
    print(f"map labels from the game files: {len(groups_d)} districts, {len(groups_s)} subdistricts, {len(gft)} fast travel points")
    # vector map (img/_mapvec.json): drawn with WebGL so it stays sharp at any zoom
    vp = os.path.join(HERE, "img", "_mapvec.json")
    if os.path.exists(vp):
        MAP["vec"] = json.load(open(vp, encoding="utf-8"))
        # page styling on top of the game colours: darker buildings so pins stay readable; metro has 3 zoom versions,
        # only one is drawn at a time (k = zoom; metres per pixel = 1 / (k * 0.096))
        STYLE = {"buildings_low": ("#3b1824", 1), "buildings_mid": ("#4f1d2c", 1), "buildings_tall": ("#6a2236", 1),
                 "roads": ("#09b3f9", 0.42), "road_borders": ("#09b3f9", 0.55), "roads_tunnel": ("#09b3f9", 0.14),
                 "metro_far": ("#ffffff", 0.5), "metro_mid": ("#ffffff", 0.5), "metro_near": ("#ffffff", 0.55)}
        LOD = {"metro_far": (0, 6.5), "metro_mid": (6.5, 20.8), "metro_near": (20.8, 1e9)}
        for L in MAP["vec"]["layers"]:
            if L["id"] in STYLE: L["color"], L["alpha"] = STYLE[L["id"]]
            if L["id"] in LOD: L["minK"], L["maxK"] = LOD[L["id"]]
            for k in ("verts", "tris", "outline"): L.pop(k, None)
        MAP["vec"]["bg"] = "#020925"
        print(f"vector map: {len(MAP['vec']['layers'])} layers, {os.path.getsize(vp) // 1024} KB")

# mq keys are minor quests: the journal files them under Side Jobs, never Main Jobs
for k, q in quests.items():
    if k.startswith("mq") and q.get("type", "").endswith("main"): q["type"] = q["type"][:-4] + "side"

# weapons: the job the game hands each one out in (quest_starts.json, or the NCPD boss's own activity), replacing a
# generic "after Act 1/2"; weapons with no job of their own (world loot, vendors, airdrops) are opened by their area:
# requirement state "open" = the job has started (or is open), which never turns into "Job done"
QS_PATH = os.path.join(HERE, "data", "gamefiles", "quest_starts.json")
QSTART = {r["id"]: r for r in json.load(open(QS_PATH, encoding="utf-8"))} if os.path.exists(QS_PATH) else {}
GPIN = {r["id"]: r for r in json.load(open(GP, encoding="utf-8"))} if os.path.exists(GP) else {}
GENERIC = {"q001", "q101", "q301", "q302"}
n_game_req = n_area = 0
for w in out:
    if not w["requires"] or w.get("gate"): continue
    cur = key_of(w["requires"][0]["id"])
    if cur not in GENERIC: continue
    gk = key_of((QSTART.get(w["id"]) or {}).get("job_key") or "")
    gk = re.sub(r"^(ma_[a-z]+_[a-z0-9]+_\d+|mq\d{3}|sq\d{3}|q\d{3}).*$", r"\1", gk) if gk else ""
    boss = re.search(r"Character\.(ma_[a-z]+_[a-z0-9]+_\d+)_", (GPIN.get(w["id"]) or {}).get("label") or "")
    newk = gk if gk and gk not in GENERIC else (boss.group(1) if boss else "")
    if newk:
        nm = job_title(newk)
        if nm == newk or nm.startswith(("!", "LocKey")):   # no usable journal title: the job text the game data gives
            nm = re.sub(r"\s*\(.*?\)\s*$", "", (GPIN.get(w["id"]) or {}).get("job") or (QSTART.get(w["id"]) or {}).get("job_title") or newk)
        w["requires"] = [{"id": newk, "name": nm, "state": "active"}]; n_game_req += 1
        continue
    d = (w.get("loc") or {}).get("district") or ""
    k, s = ("q301", "open") if (w.get("dlc") == "PL" or d == "Dogtown") else ("q001", "done") if d == "Watson" else ("q101", "open")
    w["requires"] = [{"id": k, "name": qname(k), "state": s}]
    w["areaGate"] = d or "Night City"; n_area += 1
print(f"weapon jobs from the game data: {n_game_req} | opened by their area: {n_area}")

# each weapon's item IDs (TweakDBID = CRC32 of the record name + its length), as the 5 bytes a save stores them in
# (CRC32 little-endian, then the length), so the page can find the weapon in a save's inventory (sav.dat).
# Player items and their quality-tier copies count; NPC test loadouts and crafting specs don't.
TDB_PATH = os.path.join(HERE, "data", "gamefiles", "tweakdb_iconics.json")
if os.path.exists(TDB_PATH):
    TDB = json.load(open(TDB_PATH, encoding="utf-8"))
    REC = {r["record"]: r for r in TDB["records"]}
    ITEM_IDS = {}
    for m in TDB["our_weapons"]["mapping"]:
        keys = []
        for r in m["records"]:
            rr = REC.get(r)
            if rr and rr["kind"] in ("item", "quality_tier_variant"):
                v = int(rr["id"], 16)
                keys.append(((v & 0xFFFFFFFF).to_bytes(4, "little") + bytes([v >> 32])).hex())
        ITEM_IDS[m["id"]] = sorted(set(keys))
    import zlib
    for name, v in (GC.get("_new") or {}).items():    # not in tweakdb_iconics.json (not an IconicWeapon): IDs from the record names
        ITEM_IDS[slug(name)] = sorted({((zlib.crc32(r.encode()) & 0xFFFFFFFF).to_bytes(4, "little") + bytes([len(r)])).hex() for r in v.get("records", [])})
    for w in out:
        if ITEM_IDS.get(w["id"]): w["items"] = ITEM_IDS[w["id"]]
    print(f"weapons with item IDs for the save inventory: {sum(1 for w in out if w.get('items'))} ({sum(len(w.get('items', [])) for w in out)} IDs)")

# Herold Lowe's black market (data/gamefiles/herold.json, tools/gamefiles/herold.py): the game's own rule for when he sells
# each iconic (all facts must hold when the shop opens, and V mustn't hold one). With a save's sav.dat the page checks the
# rule against the save's facts; without one it shows the rule in words. Jobs read as "<job> is done" (the page names the
# job); the other facts are worded here, each checked in the quest scripts.
FACT_WORDS = {
    "q003_dumdum_dead": "Dum Dum died in The Pickup (in the fight with Militech)",          # set only in q003_militech_combat
    "q003_royce_bossfight_avoided": "you didn't fight Royce in The Pickup",                  # q003_end / q003_royce_bossfight
    "q003_stout_sex_done": "you spent the night with Meredith Stout (Venus in Furs)",
    "q304_songbirds_path": "you sided with Songbird in Firestarter",
    "mq301_bebe_black_market": "Balls to the Wall ended with Paco's rifle going to the black market",  # mq301_04_frame / 07_ending
    "sts_ep1_03_wagner_dead": "Rinder died in Gig: The Man Who Killed Jason Foreman",         # killed #sts_ep1_03_wagner_com = Rinder
    "sa_ep1_33_bespoke_done": "its airdrop is done", "sa_ep1_38_bespoke_done": "its airdrop is done",
    "sa_ep1_304_bm_conditions_met": "its airdrop is over (claimed or not)",                   # sa_ep1_304_finished or _ignored
    "sa_ep1_306_bm_conditions_met": "its airdrop is over (claimed or not)",
    "mws_arr_07_done": "Hugo Selvig's crashed-AV event is done",                              # Character.mws_arr_07_lost
}
HER = os.path.join(HERE, "data", "gamefiles", "herold.json")
n_her = 0
for r in (json.load(open(HER, encoding="utf-8"))["items"] if os.path.exists(HER) else []):
    w = by_id.get(r["id"])
    if not w: continue
    if any(f == "ep1_standalone" for f, _, _ in r["rule"]):   # only on Phantom Liberty's quick start, never in a normal run
        w["lowe"] = False; continue
    words = []
    for f, op, val in r["rule"]:
        m = re.match(r"^(.+)_done$", f)
        if f in FACT_WORDS: words.append(FACT_WORDS[f])
        elif m and op == ">=" and val == 1 and key_of(m.group(1)) in quests: words.append({"job": key_of(m.group(1))})
        else: raise SystemExit(f"herold.json: no wording for {f} {op} {val} ({r['id']})")
    w["herold"] = {"rule": r["rule"], "owned": r["owned_fact"], "words": words}
    w["lowe"] = w["id"] != "order"                             # Order is his own stock, not a backup
    n_her += 1
for w in out:
    if w.get("lowe") and not w.get("herold"):
        print(f"  {w['id']}: marked as a Herold backup, but he doesn't stock it: flag dropped"); w["lowe"] = False
print(f"Herold Lowe's rules: {n_her} weapons | backups: {sum(1 for w in out if w.get('lowe'))}")

# iconics the game puts in more than one place (game_pins.json "appearances", from tools/gamefiles/resolve_pins.py:
# placed copies more than 120 m apart, each with the job and place its world path names) get one occasion per place
# (data/gamefiles/occasions.json: order, words, needs). The page shows a toggle; the card, the pin and "Show on map"
# follow the chosen occasion. Occasion 0 is the weapon's own fields (the same objects), so every other view sees it.
OCP = os.path.join(HERE, "data", "gamefiles", "occasions.json")
OCC_SPEC = {k: v for k, v in (json.load(open(OCP, encoding="utf-8")).items() if os.path.exists(OCP) else []) if not k.startswith("_")}
OCC_KEYS = ("howToGet", "requires", "missable", "missableNote", "areaGate", "loc", "location")
onmap_ft = [p for p in ft_pts if p.get("onMap")]
n_occ = 0
for w in out:
    apps = (GPIN.get(w["id"]) or {}).get("appearances") or []
    spec = OCC_SPEC.get(w["id"])
    if apps and not spec:
        print(f"  {w['id']}: the game places it in {len(apps)} places ({', '.join(a['place'] or a['job'] for a in apps)}), "
              "but data/gamefiles/occasions.json has no entry for it: one pin only")
    if not spec or not w.get("loc"):
        continue
    occ = []
    for i, o in enumerate(spec):
        a = next((a for a in apps if o["match"] in (a["job"], a["place"])), None)
        if not a:
            raise SystemExit(f"occasions.json: {w['id']} '{o['match']}' matches none of the places the game puts it: "
                             f"{[(a['job'], a['place']) for a in apps]}")
        loc = copy.deepcopy(w["loc"])
        loc.update({"x": float(a["x"]), "y": float(a["y"]), "precision": "spot" if a.get("spread_m", 0) <= 15 else "building",
                    "approx": False, "game": {"source": SRC_TEXT["placed"], "ref": clean(a["label"])[:160]},
                    "start": None, "drop": None, "sameSpotAs": [], "line": []})
        for k in ("pointName", "place", "note", "kind", "missHow"):
            if k in o: loc[k] = o[k]
        if "missHow" not in o and o.get("kind") and o["kind"] != "missable": loc.pop("missHow", None)
        loc["prec"] = PREC_LABEL[loc["precision"]] + (f" ({loc['pointName']})" if loc.get("pointName") else "")
        p = min(onmap_ft, key=lambda q: math.hypot(q["x"] - a["x"], q["y"] - a["y"])) if onmap_ft else None
        if p and math.hypot(p["x"] - a["x"], p["y"] - a["y"]) <= 300 and p.get("subdistrict"):
            loc["subdistrict"] = p["subdistrict"]
            loc["district"] = p.get("district") or ("Badlands" if p["subdistrict"] in BADLANDS else loc.get("district"))
        v = {"tab": o["tab"], "loc": loc,
             "location": ", ".join(x for x in (loc.get("place"), loc.get("subdistrict"), loc.get("district")) if x)}
        for k in ("howToGet", "requires", "missable", "missableNote", "areaGate"):
            v[k] = copy.deepcopy(o[k]) if k in o else (w.get(k) if i == 0 else copy.deepcopy(w.get(k)))
        occ.append(v)
    for k in OCC_KEYS:                          # occasion 0 is the weapon itself: the same objects
        w[k] = occ[0][k]
    w["occ"] = occ
    n_occ += 1
print(f"weapons with several occasions (places the game puts them): {n_occ}")

# audit: a pin that comes neither from the game files nor from a game map marker, and sits on a fast travel point or a
# named landmark (within 5 m), is a stand-in, not where the weapon is (Genjiroh was the "Arasaka Estate" fast travel
# point at the gate, 270 m from its desk). Listed on every build until the game files place it.
# A landmark recorded as the exact spot (Rasetsu: the sniper nest's AMM point, z 344) is a real spot, not a stand-in.
named_pts = [(p["name"], p["x"], p["y"], True) for p in ft_pts] + [(n, x, y, False) for n, x, y in named]
stand_in = []
for w in out:
    l = w.get("loc") or {}
    if l.get("x") is None or l.get("game") or l.get("start"):
        continue
    hit = min(named_pts, key=lambda q: math.hypot(q[1] - l["x"], q[2] - l["y"]), default=None)
    if hit and math.hypot(hit[1] - l["x"], hit[2] - l["y"]) <= 5 and (hit[3] or l.get("precision") != "spot"):
        stand_in.append(f"{w['id']} (on {hit[0]})")
print(f"pins standing in on a named point, not from the game files: {len(stand_in)}" + (": " + ", ".join(stand_in) if stand_in else ""))

def all_reqs(w):
    """the weapon's requirements and those of its other occasions"""
    return w["requires"] + [r for o in (w.get("occ") or [])[1:] for r in o["requires"]]

# requirement labels: the game's own journal title for the exact journal entry a requirement names
n_lab = 0
for w in out:
    for r in all_reqs(w):
        t = (JPINS.get(r["id"]) or {}).get("title") or ""
        if t and not t.startswith(("!", "LocKey")) and t != r["name"]:
            print(f"  label {w['id']}: {r['name']} -> {t}".encode("ascii", "replace").decode()); r["name"] = t; n_lab += 1
print(f"requirement labels set to the journal title: {n_lab}")

# keep only quests that exist; make sure every referenced key has a name and an unlock gate
for w in out:
    for r in all_reqs(w):
        k = key_of(r["id"])
        if k not in quests:
            t = "gig" if k.startswith("sts_") or k.endswith("_reward") else "ncpd" if k.startswith("ma_") else "other"
            jt = job_title(k)
            quests[k] = {"names": [jt if jt != k and not jt.startswith(("!", "LocKey")) else r["name"]], "type": t, "act": ""}
            apply_unlocks(k, quests[k])

# a job can't wait on a job that itself (through its own gates) waits on it: e.g. Dog Eat Dog's "Phantom Liberty is
# on" fact is also set by a later Phantom Liberty side job, which only opens after Dog Eat Dog
def waits_on(j, k, seen=None):
    seen = seen if seen is not None else set()
    if j in seen: return False
    seen.add(j)
    return any(a == k or waits_on(a, k, seen) for g in quests.get(j, {}).get("pre", []) if not g.get("count") for a in g["any"])
n_cyc = 0
for k, q in quests.items():
    for g in q.get("pre", []):
        if g.get("count"):                    # a tally: its jobs aren't alternatives, so none is dropped
            continue
        keep = [a for a in g["any"] if not waits_on(a, k)]
        if keep and len(keep) < len(g["any"]): n_cyc += len(g["any"]) - len(keep); g["any"] = keep
print(f"job gates: {sum(1 for q in quests.values() if q.get('pre'))} jobs | best guesses {sum(1 for q in quests.values() if q.get('est'))} | circular options dropped {n_cyc}")

tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
def js(o): return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
# the page links only the Cyberpunk Wiki (CC BY-SA), where its facts were checked; research notes may cite other sites
for w in out:
    w["sources"] = [s for s in w.get("sources") or [] if s.startswith("https://cyberpunk.fandom.com/wiki/")][:1]
# tab icon (img/favicon.svg, PNGs from tools/favicon.mjs): embedded so the page stays one file; the CSP allows data: images
def data_uri(name, mime):
    p = os.path.join(HERE, "img", name)
    return f"data:{mime};base64," + base64.b64encode(open(p, "rb").read()).decode("ascii") if os.path.exists(p) else ""
ICONS = chr(10).join(f'<link rel="{rel}"{extra} href="{u}">' for rel, extra, u in (
    ("icon", ' sizes="32x32"', data_uri("favicon-32.png", "image/png")),
    ("icon", ' type="image/svg+xml"', data_uri("favicon.svg", "image/svg+xml")),
    ("apple-touch-icon", "", data_uri("apple-touch-icon.png", "image/png"))) if u)
tpl = tpl.replace("<!--__ICONS__-->", ICONS)
html = (tpl.replace("/*__WEAPONS__*/[]", js(out)).replace("/*__QUESTS__*/{}", js(quests))
           .replace("/*__MAIN_ORDER__*/[]", js(MAIN_ORDER)).replace("/*__PL_ORDER__*/[]", js(PL_ORDER))
           .replace("/*__MAP__*/null", js(MAP)))
# A full HTML document: the template is a fragment (meta, title, styles, then the page), which browsers render in
# quirks mode and which gives Cloudflare Web Analytics no </head> or </body> to add its beacon to.
head_end = html.index("</style>\n") + len("</style>\n")
html = ('<!doctype html>\n<html lang="en">\n<head>\n' + html[:head_end] + "</head>\n<body>\n"
        + html[head_end:].lstrip("\n") + "</body>\n</html>\n")
print(f"located {sum(1 for w in out if w.get('loc'))} | pinned {sum(1 for w in out if w.get('loc') and w['loc']['x'] is not None)} | approx {sum(1 for w in out if w.get('loc') and w['loc']['approx'])}")
open(os.path.join(HERE, "index.html"), "w", encoding="utf-8", newline="\n").write(html)
json.dump(out, open(os.path.join(HERE, "weapons.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"verified {sum(1 for w in out if w.get('verified'))} | images {sum(1 for w in out if w.get('img'))} | lowe {sum(1 for w in out if w.get('lowe'))} |")
print(f"weapons {len(out)} | quests {len(quests)} | main {len(MAIN_ORDER)} | pl {len(PL_ORDER)} | prereqs file {'yes' if os.path.exists(pre_path) else 'NO (fallback)'} | html {len(html)//1024} KB")

# ---- public site (site/): the copy that may go on the open web (Cloudflare Pages serves this folder) ----
# Same page as index.html: the map, its labels and the pins all come from the game files now (tools/mapvec/fromgame.py,
# tools/gamefiles/), and no wiki screenshots are kept. What the public copy adds is site/_headers.
import hashlib
SITE = os.path.join(HERE, "site")
PUB_MAP = MAP
site_html = html
scripts = re.findall(r"<script>([\s\S]*?)</script>", site_html)
assert len(scripts) == 1, "the CSP below allows exactly one inline script"
script_sha = base64.b64encode(hashlib.sha256(scripts[0].encode("utf-8")).digest()).decode("ascii")
os.makedirs(SITE, exist_ok=True)
open(os.path.join(SITE, "index.html"), "w", encoding="utf-8", newline="\n").write(site_html)
# Response headers for Cloudflare Pages. The page may only run its own script (by hash), load Google Fonts, show
# data: images, and talk to OpenRouter (the visitor's own AI account) or, under the "I know what I'm doing" cover, the
# four pasted-key providers in template.html's KEY_PROVIDERS. Any other host is blocked.
# Cloudflare Web Analytics (turned on in the Pages project's Metrics tab) injects its beacon script from
# static.cloudflareinsights.com and reports page views to this site's own /cdn-cgi/rum ('self'); the manual setup
# reports to cloudflareinsights.com. No cookies; the saves are never part of it.
KEY_HOSTS = ["https://api.openai.com", "https://api.anthropic.com", "https://generativelanguage.googleapis.com", "https://api.groq.com"]
for h in KEY_HOSTS: assert h in site_html, "KEY_PROVIDERS and KEY_HOSTS disagree: " + h
ANALYTICS_SCRIPT, ANALYTICS_CONNECT = "https://static.cloudflareinsights.com", "'self' https://cloudflareinsights.com"
CSP = "; ".join([
    "default-src 'none'", f"script-src 'sha256-{script_sha}' {ANALYTICS_SCRIPT}", "style-src 'unsafe-inline' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com", "img-src data:", "connect-src https://openrouter.ai " + " ".join(KEY_HOSTS) + " " + ANALYTICS_CONNECT,
    "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'"])
open(os.path.join(SITE, "_headers"), "w", encoding="utf-8", newline="\n").write(
    "# Written by build.py: Cloudflare Pages response headers for the public site. Don't edit by hand.\n"
    "/*\n"
    f"  Content-Security-Policy: {CSP}\n"
    "  X-Content-Type-Options: nosniff\n"
    "  Referrer-Policy: strict-origin-when-cross-origin\n"
    "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()\n")
print(f"public site: site/index.html {len(site_html)//1024} KB | map {'yes' if PUB_MAP else 'left out'} | site/_headers with the script hash")
