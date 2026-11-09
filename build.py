"""Build Iconic Arsenal: merge researched weapon data + quest data into template.html -> index.html.
Usage: python -I build.py <research_dir>"""
import base64, json, math, os, re, sys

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
        w["sources"] = ["https://cyberpunk.fandom.com/wiki/" + v["wiki"]] + [s for s in w.get("sources", []) if "fandom.com" not in s][:1]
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
    w["build"] = build_text(w)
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

# wiki pass (data/wiki/<site>/found/*.json): positions read off the wikis' in-game map shots, checked by hand;
# only high/medium-confidence moves are applied. The map shots themselves are no longer kept.
WIKIDIR = os.path.join(HERE, "data", "wiki")
wiki = {}
for site in sorted(os.listdir(WIKIDIR)) if os.path.isdir(WIKIDIR) else []:
    fd = os.path.join(WIKIDIR, site, "found")
    for f in sorted(os.listdir(fd)) if os.path.isdir(fd) else []:
        if f.endswith(".json"):
            for r in json.load(open(os.path.join(fd, f), encoding="utf-8")):
                wiki.setdefault(r["id"], []).append(dict(r, _site=site))

SITE_NAME = {"fextralife": "Fextralife"}
RANK = {"spot": 0, "building": 1, "street": 2, "area": 3, "": 4}
# review.json: my calls on individual wiki moves: "apply" overrides the rules below, "reject" ignores a move
review = {}
for site in sorted(os.listdir(WIKIDIR)) if os.path.isdir(WIKIDIR) else []:
    rp = os.path.join(WIKIDIR, site, "review.json")
    if os.path.exists(rp):
        for k, v in json.load(open(rp, encoding="utf-8")).items():
            if isinstance(v, list): review.setdefault(k, []).extend(v)
n_wiki = 0
skipped = []
for w in out:
    loc = w.get("loc")
    if not loc: continue
    for r in wiki.get(w["id"], []):
        nw = r.get("new") or {}
        if r.get("verdict") != "moved" or nw.get("x") is None or nw.get("y") is None or loc["act"] == "Promo":
            continue
        # never trade a precise pin for a vaguer one (e.g. a job's start instead of the hand-over spot)
        forced = w["id"] in review.get("apply", [])
        if w["id"] in review.get("reject", []) or not forced and (r.get("confidence") not in ("high", "medium") or
                RANK.get(nw.get("precision"), 4) > RANK.get(loc.get("precision") or "", 4)):
            skipped.append(w["name"]); continue
        if True:
            loc["x"], loc["y"] = float(nw["x"]), float(nw["y"])
            loc["precision"] = nw.get("precision") if nw.get("precision") in PREC_LABEL else "building"
            loc["pointName"] = clean(nw.get("pointName") or "")
            for k in ("district", "subdistrict", "place"):
                if clean(nw.get(k)): loc[k] = clean(nw.get(k))
            loc["approx"] = loc["precision"] == "area"
            loc["prec"] = PREC_LABEL[loc["precision"]] + (f" ({loc['pointName']})" if loc["pointName"] else "")
            loc["sameSpotAs"] = []          # the old shared point no longer applies
            loc["wikiFix"] = SITE_NAME.get(r["_site"], r["_site"])
            n_wiki += 1
            break
    if loc["subdistrict"] or loc["district"]:
        w["location"] = ", ".join(x for x in (loc["place"], loc["subdistrict"], loc["district"]) if x)
print(f"wiki moves applied: {n_wiki} | moves not applied (vaguer or low confidence): {', '.join(skipped) or 'none'}")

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
        loc.pop("wikiFix", None)
        n_game += 1
print(f"game-data pins applied: {n_game} (new: {n_new})")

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
starts = {r["id"]: r for r in json.load(open(QS, encoding="utf-8"))} if os.path.exists(QS) else {}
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
    if n.get("drop_label") and loc["x"] is not None:
        loc["pointName"] = clean(n["drop_label"])
        loc["prec"] = PREC_LABEL.get(loc.get("precision") or "building", "") + f" ({loc['pointName']})"
    show = q.get("show_start") and o.get("show_start", True) and kind in ("guaranteed", "missable") and loc["x"] is not None
    if show and math.hypot(q["start"]["x"] - loc["x"], q["start"]["y"] - loc["y"]) <= 100:
        show = False                          # an override moved the drop next to the start: one pin
    if show:
        st = q["start"]
        place, word = near_name(st["x"], st["y"]), "near"
        if not place:
            place, word = near_name(st["x"], st["y"], 1000.0), "around"
        label = st["text"].rstrip(".") + (f" ({word} {place})" if place and place.lower() not in st["text"].lower() else "")
        loc["drop"] = {"x": loc["x"], "y": loc["y"], "label": clean(n.get("drop_label") or loc.get("pointName") or "")}
        loc["start"] = {"x": st["x"], "y": st["y"], "label": label, "text": st["text"], "phone": bool(q.get("phone")), "caller": q.get("caller")}
        loc["x"], loc["y"] = float(st["x"]), float(st["y"])
        loc["precision"], loc["approx"] = "building", False
        loc["pointName"] = label
        loc["prec"] = "where the quest starts (" + label + ")"
    if loc["subdistrict"] or loc["district"]:
        w["location"] = ", ".join(x for x in (loc["place"], loc["subdistrict"], loc["district"]) if x)
print("quest-start pass:", kinds, "| start pins:", sum(1 for w in out if (w.get("loc") or {}).get("start")), "| notes:", len(notes))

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

# keep only quests that exist; make sure every referenced key has a name
for w in out:
    for r in w["requires"]:
        k = key_of(r["id"])
        quests.setdefault(k, {"names": [r["name"]], "type": "other", "act": ""})

tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
def js(o): return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
html = (tpl.replace("/*__WEAPONS__*/[]", js(out)).replace("/*__QUESTS__*/{}", js(quests))
           .replace("/*__MAIN_ORDER__*/[]", js(MAIN_ORDER)).replace("/*__PL_ORDER__*/[]", js(PL_ORDER))
           .replace("/*__MAP__*/null", js(MAP)))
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
KEY_HOSTS = ["https://api.openai.com", "https://api.anthropic.com", "https://generativelanguage.googleapis.com", "https://api.groq.com"]
for h in KEY_HOSTS: assert h in site_html, "KEY_PROVIDERS and KEY_HOSTS disagree: " + h
CSP = "; ".join([
    "default-src 'none'", f"script-src 'sha256-{script_sha}'", "style-src 'unsafe-inline' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com", "img-src data:", "connect-src https://openrouter.ai " + " ".join(KEY_HOSTS),
    "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'"])
open(os.path.join(SITE, "_headers"), "w", encoding="utf-8", newline="\n").write(
    "# Written by build.py: Cloudflare Pages response headers for the public site. Don't edit by hand.\n"
    "/*\n"
    f"  Content-Security-Policy: {CSP}\n"
    "  X-Content-Type-Options: nosniff\n"
    "  Referrer-Policy: strict-origin-when-cross-origin\n"
    "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()\n")
print(f"public site: site/index.html {len(site_html)//1024} KB | map {'yes' if PUB_MAP else 'left out'} | site/_headers with the script hash")
