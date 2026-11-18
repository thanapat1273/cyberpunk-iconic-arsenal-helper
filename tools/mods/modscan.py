"""Modded iconic weapons: read each installed mod's own files and write one data module per mod.

    python -I tools/mods/modscan.py discover           every iconic weapon any tweak file adds, by mod folder,
                                                       and whether data/mods/registry.json covers it
    python -I tools/mods/modscan.py scan [key ...]     scan the registered mods (all, or the given keys)
                                                       -> data/mods/<key>.json, data/mods/EVIDENCE.md,
                                                          local/mods/<key>/texts.json, img/mods/<id>.webp

Rerun it whenever a mod is added, updated or removed, then `python -I build.py data`. The game folder
and the mods are only read. What each step reads, and the rules it uses, are in tools/mods/README.md.

A module holds facts (record names, types, vendors, positions, level gates) and, for every fact,
where it was read (file, line span or resource, and the file's hash). The mod author's own texts
and icons are written under local/ and img/mods/, which git ignores: they are rebuilt from the
installed mod, never copied into the repo.
"""
import collections
import datetime
import hashlib
import json
import math
import os
import re
import struct
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "tools", "gamefiles"))
import tweakxl as X  # noqa: E402
import stats as ST  # noqa: E402
import wkit  # noqa: E402
import tweakdb as T  # noqa: E402

GAME = r"F:\SteamLibrary\steamapps\common\Cyberpunk 2077"
WORLD = r"D:\Tools\cp77_extract\world\index"          # tools/gamefiles/sector_index.py
REG = os.path.join(REPO, "data", "mods", "registry.json")
OUT = os.path.join(REPO, "data", "mods")
LOCAL = os.path.join(REPO, "local", "mods")
IMG = os.path.join(REPO, "img", "mods")
MAX_W, QUALITY = 400, 82

# the game's item type -> the page's class and type (as weapons.json names them)
TYPES = {"Wea_Handgun": ("Handgun", "Pistol"), "Wea_Revolver": ("Handgun", "Revolver"), "Wea_SubmachineGun": ("SMG", "SMG"),
         "Wea_AssaultRifle": ("Assault Rifle", "Assault Rifle"), "Wea_Rifle": ("Assault Rifle", "Assault Rifle"),
         "Wea_Shotgun": ("Shotgun", "Shotgun"), "Wea_ShotgunDual": ("Shotgun", "Double-barrel shotgun"),
         "Wea_LightMachineGun": ("LMG", "LMG"), "Wea_HeavyMachineGun": ("HMG", "HMG"),
         "Wea_PrecisionRifle": ("Precision Rifle", "Precision Rifle"), "Wea_SniperRifle": ("Sniper Rifle", "Sniper Rifle"),
         "Wea_Katana": ("Blade", "Katana"), "Wea_Sword": ("Blade", "Sword"), "Wea_LongBlade": ("Blade", "Knife"),
         "Wea_ShortBlade": ("Blade", "Knife"), "Wea_Machete": ("Blade", "Machete"), "Wea_Chainsword": ("Blade", "Chainsword"),
         "Wea_Knife": ("Throwable", "Throwing knife"), "Wea_Axe": ("Throwable", "Throwing axe"),
         "Wea_OneHandedClub": ("Blunt", "One-handed club"), "Wea_TwoHandedClub": ("Blunt", "Two-handed club"),
         "Wea_Hammer": ("Blunt", "Hammer"), "Wea_Melee": ("Blunt", "One-handed club"), "Wea_Fists": ("Blunt", "Fists")}
VENDOR_WORD = {"Gunsmith": "gunsmith", "Clothes": "clothing shop", "RipperDoc": "ripperdoc", "Junk": "junk shop",
               "Medical": "medpoint", "Food": "food and drink vendor", "Market": "black market", "SkillTrainer": "trainer",
               "Tech": "tech shop", "Cyberware": "ripperdoc", "Weapons": "weapon shop", "Netrunner": "netrunner shop"}
BADLANDS = {"Northern Badlands", "Southern Badlands"}
SUFFIX_KIND = (("_shop", "shop copy"), ("_pickup", "pickup copy"), ("_loot", "loot copy"), ("_prop", "prop"), ("_off", "variant"))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


# ----------------------------------------------------------------------------- the game's own data
class Game:
    """the vanilla TweakDB, texts, fast travel points and world index, read once"""

    def __init__(self):
        self.ctx = T.Ctx()
        self._loc = None
        self._refs = None
        self.ft = [p for p in json.load(open(os.path.join(REPO, "data", "gamefiles", "fast_travel.json"), encoding="utf-8"))
                   if p.get("onMap") and p.get("name")]

    def exists(self, rec):
        return self.ctx.db.record_type(rec) is not None

    def flat(self, rec, field):
        v = self.ctx.db.flat(rec + "." + field)
        return None if v is None else self.ctx.show(v)

    def text(self, key):
        """the game's English text of a LocKey value ("LocKey#45095" or a number)"""
        if self._loc is None:
            self._loc = T.load_loc()
        m = re.search(r"(\d+)$", str(key or ""))
        return T.loc_text(self._loc, m.group(1)) if m else None

    def referrers(self, rec):
        """the flat names ("Character.x.vendorID") whose value points at a record"""
        if self._refs is None:
            self._refs = self.ctx.db.build_ref_index()
        return [self.ctx.names.fmt(k) for k in self._refs.get(T.tdbid(rec), [])]

    def near(self, x, y):
        """the nearest fast travel point the in-game map shows: (name, metres, district, subdistrict)"""
        p = min(self.ft, key=lambda q: math.hypot(q["x"] - x, q["y"] - y))
        d = p.get("district") or ("Badlands" if p.get("subdistrict") in BADLANDS else p.get("subdistrict") or "")
        sub = p.get("subdistrict") or ""
        return p["name"], round(math.hypot(p["x"] - x, p["y"] - y)), d, ("" if sub == d else sub)

    def job_title(self, job):
        """the journal's title of a job code ("Gig: Tyger and Vulture"), from data/gamefiles/journal_pins.json"""
        if getattr(self, "_jp", None) is None:
            p = os.path.join(REPO, "data", "gamefiles", "journal_pins.json")
            self._jp = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        for k, v in self._jp.items():
            if k == job or k.startswith(job + "_"):
                t = v.get("title") or ""
                if t and not t.startswith(("!", "LocKey")):
                    return t
        return ""

    def around(self, pts, r=30.0, dz=12.0):
        """what the game itself has around each point {name: (x, y, z)}: every named world node within r metres
        on the map and dz metres in height -> {name: {"n", "jobs": [[job, title, nodes]], "nearest": [[m, dz, what]]}}.
        The job of a node is the job code in its NodeRef path (".../loc_sts_wbr_hil_07_.../#hil_07_...").
        One pass over refs.jsonl (1.1 million lines), parsing only the lines inside a point's box."""
        import quest_graph as QG
        out = {k: {"n": 0, "jobs": collections.Counter(), "rows": []} for k in pts}
        p = os.path.join(WORLD, "refs.jsonl")
        if not pts or not os.path.exists(p):
            return {}
        rx = re.compile(r'"x":(-?\d+(?:\.\d+)?),"y":(-?\d+(?:\.\d+)?)')
        box = [(k, x - r, x + r, y - r, y + r) for k, (x, y, z) in pts.items()]
        for line in open(p, encoding="utf-8"):
            m = rx.search(line)
            if not m:
                continue
            x, y = float(m.group(1)), float(m.group(2))
            for k, a, b, c, d in box:
                if a <= x <= b and c <= y <= d:
                    o = json.loads(line)
                    px, py, pz = pts[k]
                    dist = math.hypot(x - px, y - py)
                    if dist > r or abs(o["z"] - pz) > dz:
                        continue
                    ref = o.get("ref") or ""
                    jobs = {j for j in (QG.job_of(re.sub(r"^loc_", "", seg)) for seg in re.split(r"[/#]", ref)) if j}
                    g = out[k]
                    g["n"] += 1
                    for j in jobs:
                        g["jobs"][j] += 1
                    tail = ref.split("/")[-1]
                    if tail.startswith("#") and o.get("nodeType") not in ("worldSmartObjectNode",):
                        g["rows"].append((round(dist, 1), round(o["z"] - pz, 1), tail))
        res = {}
        for k, g in out.items():
            jobs = [[j, self.job_title(j), n] for j, n in g["jobs"].most_common(3) if n >= 5]
            res[k] = {"n": g["n"], "jobs": jobs, "nearest": [list(x) for x in sorted(g["rows"])[:6]]}
        return res

    # --- world index (one pass per file, only the wanted lines)
    def character_spots(self, chars):
        """Character record -> [(x, y, z, phase, spot ref)] from the communities the game spawns it in"""
        out = collections.defaultdict(list)
        p = os.path.join(WORLD, "communities.jsonl")
        if not chars or not os.path.exists(p):
            return out
        for line in open(p, encoding="utf-8"):
            if not any(c in line for c in chars):
                continue
            c = json.loads(line)
            for e in c.get("entries", []):
                if e.get("rec") in chars:
                    for ph in e.get("phases", []):
                        for s in ph.get("spots") or []:
                            out[e["rec"]].append((s[0], s[1], s[2], ph.get("phase") or "", s[3] if len(s) > 3 else ""))
        return out

    def id_nodes(self, ids):
        """TweakDB name -> the placed world nodes that hold it (loot tables on containers, items in the world)"""
        out = collections.defaultdict(list)
        p = os.path.join(WORLD, "ids.jsonl")
        if not ids or not os.path.exists(p):
            return out
        for line in open(p, encoding="utf-8"):
            if not any(i in line for i in ids):
                continue
            n = json.loads(line)
            for i in ids:
                if i in (n.get("ids") or []):
                    out[i].append(n)
        return out


# ----------------------------------------------------------------------------- one mod
class Scan:
    def __init__(self, mod, game, known_ids):
        self.mod, self.game, self.known_ids = mod, game, known_ids
        self.key = mod["key"]
        self.log = []                                   # mod-level notes for the evidence file
        self.files = self.mod_files()
        self.tw = X.Tweaks()
        for f in sorted((f for f in self.files if f["kind"] == "tweak"), key=lambda f: f["path"].lower()):
            self.tw.add_file(os.path.join(GAME, f["path"]), f["path"])
        for rel, err in self.tw.errors:
            self.log.append("could not read %s: %s" % (rel, err))
        self.sha = {f["path"]: f["sha256"] for f in self.files}
        self.loc, self.loc_src = {}, {}
        self.xl = []
        self.work = {}
        self.notes = {}                                 # the notes file's "weapons" (set by cmd_scan)

    def note_of(self, w):
        return self.notes.get(w["name"]) or self.notes.get(w["record"]) or self.notes.get(w.get("console", "")) or {}

    # --- which files are the mod's
    def mod_files(self):
        rows = []
        man = self.mod.get("manifest")
        if man and os.path.exists(man):
            labels = [l.lower() for l in self.mod.get("labels", [])]
            for line in open(man, encoding="utf-8"):
                if line.startswith("#") or "|" not in line:
                    continue
                parts = [p.strip() for p in line.split("|")]
                if len(parts) < 3 or (labels and not any(parts[0].lower().startswith(l) for l in labels)):
                    continue
                rows.append({"path": parts[1].replace("\\", "/"), "expected": parts[2], "label": parts[0]})
        for p in self.mod.get("files", []):
            rows.append({"path": p.replace("\\", "/"), "expected": None, "label": self.mod["name"]})
        out = []
        for r in rows:
            full = os.path.join(GAME, r["path"])
            low = r["path"].lower()
            kind = ("tweak" if low.startswith("r6/tweaks/") and low.endswith((".yaml", ".yml")) else
                    "archive" if low.endswith(".archive") else "xl" if low.endswith(".xl") else
                    "script" if low.endswith((".reds", ".lua", ".script")) else "other")
            if not os.path.exists(full):
                self.log.append("listed but not installed: " + r["path"])
                continue
            h = sha256(full)
            out.append({"path": r["path"], "kind": kind, "sha256": h, "label": r["label"],
                        "asInstalled": (h == r["expected"]) if r["expected"] else None})
        changed = [f["path"] for f in out if f["asInstalled"] is False]
        if changed:
            self.log.append("changed since the install manifest was written: " + ", ".join(changed))
        return out

    def src(self, path, lines=None, what=None):
        """an evidence source: a mod file (with its hash) and, when known, the line span"""
        e = {"file": path}
        if path in self.sha:
            e["sha256"] = self.sha[path][:16]
        if lines:
            e["lines"] = list(lines)
        if what:
            e["at"] = what
        return e

    # --- ArchiveXL files: where the texts and the placed sectors are
    def read_xl(self):
        arcs = {os.path.splitext(os.path.basename(f["path"]))[0].lower(): f for f in self.files if f["kind"] == "archive"}
        for f in self.files:
            if f["kind"] != "xl":
                continue
            try:
                d = yaml.safe_load(open(os.path.join(GAME, f["path"]), encoding="utf-8-sig")) or {}
            except yaml.YAMLError as e:
                self.log.append("could not read %s: %s" % (f["path"], str(e)[:200]))
                continue
            stem = re.sub(r"\.archive$", "", os.path.splitext(os.path.basename(f["path"]))[0].lower())
            self.xl.append({"file": f["path"], "data": d, "archive": (arcs.get(stem) or {}).get("path")})
        return self.xl

    def extract(self):
        """unbundle and convert each archive's data files once per archive hash"""
        for f in self.files:
            if f["kind"] != "archive":
                continue
            name = os.path.splitext(os.path.basename(f["path"]))[0]
            out = os.path.join(wkit.WORK, self.key, name)
            stamp = os.path.join(out, "_archive.sha256")
            if not (os.path.exists(stamp) and open(stamp).read().strip() == f["sha256"]):
                wkit.extract(os.path.join(GAME, f["path"]), out)
                open(stamp, "w").write(f["sha256"])
            self.work[f["path"]] = out

    def res(self, rel):
        """(archive path, extract folder) of the mod archive that holds a resource path"""
        for arc, out in self.work.items():
            if wkit.find_file(out, rel) or wkit.find_file(out, rel + ".json"):
                return arc, out
        return None, None

    def read_texts(self, lang="en-us"):
        for x in self.xl:
            on = ((x["data"].get("localization") or {}).get("onscreens") or {})
            paths = on.get(lang) or on.get("en-us") or []
            for rel in ([paths] if isinstance(paths, str) else paths):
                arc, out = self.res(rel)
                root = wkit.load_json(out, rel) if out else None
                if not root:
                    self.log.append("texts not found in the archives: " + rel)
                    continue
                ents = (((root.get("root") or {}).get("Data") or {}).get("entries")) or []
                for e in ents:
                    txt = e.get("femaleVariant") or e.get("maleVariant") or ""
                    sk = e.get("secondaryKey")
                    # a tweak may name a text by its secondary key, its primary key, or the number the game
                    # makes of the secondary key (FNV-1a 64), e.g. More Iconic Knife's LocKey#1164828636449643598
                    for k in (sk, e.get("primaryKey"), T.fnv1a64(sk) if sk else None):
                        if k and str(k) != "0":
                            self.loc.setdefault(str(k), txt)
                            self.loc_src.setdefault(str(k), "%s :: %s" % (arc, rel))

    def text(self, value):
        """(text, key, where) for a displayName / localizedDescription value: the mod's own text first,
        then the game's"""
        s = str(value or "")
        m = re.match(r'^LocKey\(\s*"(.+?)"\s*\)$', s) or re.match(r"^LocKey#(.+)$", s)
        key = m.group(1) if m else s
        if key in self.loc:
            return self.loc[key], key, self.loc_src[key]
        g = self.game.text(key) if re.fullmatch(r"\d+", key) else None
        return (g, key, "the game's own texts") if g else (None, key, None)

    # --- the mod's iconic weapons
    def vanilla(self, rec, field):
        return self.game.flat(rec, field)

    def weapons(self):
        tw = self.tw
        items = [n for n in tw.defs if n.startswith("Items.") and isinstance(tw.defs[n][0]["body"], dict)]
        roots = []
        for n in items:
            if not tw.own(n, "displayName"):
                continue
            it = str(tw.resolve(n, "itemType", self.vanilla) or "")
            tags = [str(t) for t in (tw.resolve(n, "tags", self.vanilla) or [])]
            mods = [str(t) for t in (tw.resolve(n, "statModifiers", self.vanilla) or []) if isinstance(t, str)]
            if not it.startswith("ItemType.Wea_"):
                continue
            if "IconicWeapon" not in tags and "Quality.IconicItem" not in mods:
                self.log.append("weapon with its own name but not iconic, left out: " + n)
                continue
            roots.append(n)
        fam = {r: [] for r in roots}
        self.templates = set()
        for n in items:
            ch = tw.chain(n)
            r = next((c for c in ch if c in fam), None)
            if r and n != r:
                fam[r].append(n)
            if n in fam:                                # a named weapon another named weapon is cloned from
                self.templates |= {c for c in ch[1:] if c in fam}
        return [self.weapon(r, sorted(fam[r])) for r in roots]

    def drop_templates(self, weapons, notes):
        """a named iconic record that other weapons are cloned from and that nothing hands out is the mod's own
        template (More Iconic Knife's MIK_Knife_Base, named "test"), not a weapon to list. Notes can keep one."""
        keep = []
        for w in weapons:
            n = notes.get(w["name"]) or notes.get(w["record"]) or {}
            if w["record"] in self.templates and not w["sources"] and not n.get("include"):
                self.log.append("left out as a template other weapons are cloned from: %s (\"%s\")" % (w["record"], w["name"]))
            else:
                keep.append(w)
        return keep

    def console_code(self, w):
        """the record to spawn it with: the family record named most like the weapon; of equals, a later alias
        the author added (Items.SJ_Dice for Items.SND_Dice) over the first record. Copies a source hands out
        (shop, pickup) and props are not codes."""
        tw = self.tw
        used = {s.get("item") for s in w["sources"]}
        d = norm(w["name"])
        best = None
        for r in w["records"]:
            low = r.lower()
            if r != w["record"] and (r in used or any(tw.own(r, "quality")) or any(low.endswith(s) for s, _ in SUFFIX_KIND)):
                continue
            n = norm(r.split(".", 1)[1])
            score = (2 if n.endswith(d) else 1 if d in n else 0, r != w["record"], -len(r))
            if best is None or score > best[0]:
                best = (score, r)
        return best[1] if best else w["record"]

    def weapon(self, root, members):
        tw = self.tw
        d0 = tw.defs[root][0]
        ev = []
        name_v = tw.own(root, "displayName")[-1]
        name, name_key, name_src = self.text(name_v[1])
        ev.append({"claim": "its own iconic weapon record %s" % root, "from": self.src(d0["file"], (d0["line"], d0["end"]))})
        if name:
            ev.append({"claim": "name \"%s\" (text key %s)" % (name, name_key), "from": {"file": name_src}})
        else:
            self.log.append("no text for %s's name key %s" % (root, name_key))
            name = root.split(".", 1)[1]
        it = str(tw.resolve(root, "itemType", self.vanilla) or "").replace("ItemType.", "")
        cat, typ = TYPES.get(it, ("", it.replace("Wea_", "")))
        evo = str(tw.resolve(root, "evolution", self.vanilla) or "").replace("WeaponEvolution.", "")
        if evo == "Throwable" and cat == "Blade":       # a blade the game throws (More Iconic Knife's cleaver)
            cat, typ = "Throwable", "Throwing knife"
        tech = evo if evo in ("Power", "Tech", "Smart") and cat not in ("Blade", "Blunt", "Throwable") else "n/a"
        chain = tw.chain(root)
        base = chain[-1] if chain[-1] not in tw.defs else None
        base_name = self.game.text(self.game.flat(base, "displayName")) if base else None
        own_type = [d for d, _ in tw.own(root, "itemType")]
        ev.append({"claim": "type %s%s, cloned from the game's %s%s" % (
            it, " (set by the mod)" if own_type else "", base, " (\"%s\")" % base_name if base_name else ""),
            "from": self.src(d0["file"], (d0["line"], d0["end"]))})
        # family: every record that is this weapon (aliases, shop and pickup copies); a copy that drops the
        # IconicWeapon tag (a photo-mode prop) is listed but isn't the weapon
        recs, props = [root], []
        for m in members:
            tags = [str(t) for t in (tw.resolve(m, "tags", self.vanilla) or [])]
            (recs if "IconicWeapon" in tags or not tags else props).append(m)
        w = {"name": name, "record": root, "console": root, "records": recs, "props": props,
             "items": sorted({X.tdb_hex(r) for r in recs}), "category": cat, "type": typ, "tech": tech,
             "base": {"record": base, "name": base_name}, "keys": {"name": name_key}, "evidence": ev, "sources": []}
        # texts: the item's description, and the iconic effect's (through its weapon mod's ability)
        desc = tw.own(root, "localizedDescription")
        if desc:
            w["keys"]["description"] = self.text(desc[-1][1])[1]
        eff = self.effect_keys(root)
        if eff:
            w["keys"]["effect"] = eff
        w["icon"] = self.icon_of(root, ev)
        # plain numbers (guns): the sum of the stat modifiers on the record and its iconic mod (tools/mods/stats.py)
        if cat not in ("Blade", "Blunt", "Throwable"):
            num, used = ST.Reader(self.vanilla, tw).numbers(root)
            w["numbers"] = num
            said = ST.words(num)
            if said:
                ev.append({"claim": "numbers: %s%s (the sum of its stat modifiers: %s)" % (
                    said, "; not sure of: " + ", ".join(num["unsure"]) if num.get("unsure") else "",
                    "; ".join("%s %s" % (k, " ".join("%s %g" % (kind[:3].lower() if kind != "AdditiveMultiplier" else "addmul", v) for kind, v in vs))
                              for k, vs in sorted(used.items()))),
                    "from": {"file": "the mod's tweak records laid over the game's TweakDB (tools/mods/stats.py; the same sum gives the "
                                     "game's own 83 iconic guns their known magazine and fire rate)"}})
        return w

    def effect_keys(self, root):
        """text keys of the iconic effect: localizedDescription under a UIData, reached from the weapon through
        the mod's own records (weapon -> slot preset -> weapon mod -> OnAttach ability -> UIData)"""
        tw, keys, seen = self.tw, [], set()
        stack = [d["body"] for d in tw.defs[root]]
        stack += [d["body"] for r in tw.chain(root)[1:] if r in tw.defs for d in tw.defs[r]]
        while stack:
            x = stack.pop()
            if isinstance(x, X.Op):
                stack.append(x.value)
            elif isinstance(x, dict):
                ui = x.get("UIData")
                ui = X.unwrap(ui)
                if isinstance(ui, dict) and ui.get("localizedDescription"):
                    k = self.text(ui["localizedDescription"])[1]
                    if k not in keys:
                        keys.append(k)
                elif isinstance(ui, str):
                    stack.append(ui)
                stack.extend(v for k, v in x.items() if k not in ("UIData", "displayName", "localizedDescription"))
            elif isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, str) and x in tw.defs and x not in seen and not x.startswith("Vendors."):
                seen.add(x)
                stack.extend(d["body"] for d in tw.defs[x])
        return keys

    def icon_of(self, root, ev):
        tw = self.tw
        ic = tw.resolve(root, "icon", lambda r, f: None)
        d = None
        if isinstance(ic, dict):
            d = ic
        elif isinstance(ic, str) and ic in tw.defs:
            d = {k: X.unwrap(v) for dd in tw.defs[ic] for k, v in dd["body"].items()}
        if not d or not d.get("atlasResourcePath") or not d.get("atlasPartName"):
            return None
        out = {"atlas": str(d["atlasResourcePath"]).replace("/", "\\").lower(), "part": str(d["atlasPartName"])}
        ev.append({"claim": "icon part \"%s\" of %s" % (out["part"], out["atlas"]),
                   "from": self.src(tw.defs[root][0]["file"], (tw.defs[root][0]["line"], tw.defs[root][0]["end"]))})
        return out

    # --- where each weapon comes from
    def level_of(self, prereqs):
        """(minimum level, other prereq names) of a vendor entry's generationPrereqs"""
        lvl, other = 0, []
        for p in prereqs or []:
            p = str(X.unwrap(p))
            if self.game.flat(p, "statType") == "Level" and self.game.flat(p, "valueToCheck") is not None:
                lvl = max(lvl, int(self.game.flat(p, "valueToCheck")))
            else:
                other.append(p)
        return lvl, other

    def find_sources(self, weapons):
        tw, game = self.tw, self.game
        by_rec = {r: w for w in weapons for r in w["records"]}
        vendors, tables = {}, {}
        for name, defs in tw.defs.items():
            for d in defs:
                body = d["body"]
                if not isinstance(body, dict):
                    continue
                if name.startswith("Vendors."):
                    for it in body.get("itemStock") or []:
                        e = X.unwrap(it)
                        if isinstance(e, dict) and str(X.unwrap(e.get("item"))) in by_rec:
                            vendors.setdefault(name, []).append((d, e))
                elif name.startswith("LootTables."):
                    for it in body.get("lootItems") or []:
                        e = X.unwrap(it)
                        if isinstance(e, dict) and str(X.unwrap(e.get("itemID"))) in by_rec:
                            tables.setdefault(name, []).append((d, e))
        # vendor -> the character(s) that run it -> where the game spawns them
        chars = {}
        for v in vendors:
            chars[v] = sorted({f.rsplit(".", 1)[0] for f in game.referrers(v) if f.endswith(".vendorID")})
        spots = game.character_spots({c for cs in chars.values() for c in cs})
        for v, rows in vendors.items():
            vt = str(game.flat(v, "vendorType") or "").replace("VendorType.", "")
            vname = game.text(game.flat(v, "localizedName"))
            pos, pos_ev = None, None
            for c in chars[v]:
                sp = [s for s in spots.get(c, []) if s[3] in ("default", "", "A")] or spots.get(c, [])
                if sp:
                    pos = sp[0]
                    pos_ev = {"claim": "the vendor is %s, who stands at (%.1f, %.1f, %.1f) (spot %s, phase \"%s\"%s)" % (
                        c, pos[0], pos[1], pos[2], pos[4], pos[3] or "default",
                        "; %d other spots in quest phases" % (len(spots[c]) - 1) if len(spots[c]) > 1 else ""),
                        "from": {"file": "the game's world index (communities) + TweakDB %s.vendorID" % c}}
                    break
            for d, e in rows:
                item = str(X.unwrap(e.get("item")))
                w = by_rec[item]
                lvl, other = self.level_of(e.get("generationPrereqs"))
                qty = [str(X.unwrap(q)) for q in (e.get("quantity") or [])]
                s = {"kind": "vendor", "vendor": v, "vendorType": vt, "vendorName": vname, "item": item, "minLevel": lvl,
                     "always": "Vendors.Always_Present" in qty, "characters": chars[v]}
                if d["body"].get("$dlc"):
                    s["dlc"] = str(d["body"]["$dlc"])
                if other:
                    s["otherPrereqs"] = other
                if pos:
                    s.update({"x": pos[0], "y": pos[1], "z": pos[2]})
                w["sources"].append(s)
                w["evidence"].append({"claim": "sold by %s%s: stock entry for %s%s%s%s" % (
                    v, " (\"%s\", %s)" % (vname, vt) if vname else "", item,
                    ", from level %d" % lvl if lvl else ", at any level",
                    ", always in stock" if s["always"] else "", ", only with %s" % s["dlc"] if s.get("dlc") else ""),
                    "from": self.src(d["file"], (e.line, e.end))})
                if pos_ev:
                    w["evidence"].append(pos_ev)
                elif not chars[v]:
                    self.log.append("%s: no character runs %s, so no spot for it" % (w["name"], v))
                else:
                    self.log.append("%s: %s (%s) has no spot in the world index" % (w["name"], v, ", ".join(chars[v])))
        # loot tables -> the containers in the world that use them
        nodes = game.id_nodes(set(tables))
        for t, rows in tables.items():
            for d, e in rows:
                item = str(X.unwrap(e.get("itemID")))
                w = by_rec[item]
                w["evidence"].append({"claim": "added to the loot table %s (drop chance %s)" % (t, X.unwrap(e.get("dropChance"))),
                                      "from": self.src(d["file"], (e.line, e.end))})
                if not nodes.get(t):
                    w["sources"].append({"kind": "loot", "table": t, "item": item})
                    self.log.append("%s: nothing in the world index uses %s" % (w["name"], t))
                for n in nodes.get(t, []):
                    p = (n.get("pos") or [[None, None, None]])[0]
                    ref = (n.get("refs") or [""])[0]
                    s = {"kind": "loot", "table": t, "item": item, "x": p[0], "y": p[1], "z": p[2], "template": n.get("tpl"),
                         "ref": ref.split("/")[-1], "sector": n.get("sector"), "holder": holder_word(n.get("tpl"))}
                    w["sources"].append(s)
                    w["evidence"].append({"claim": "that loot table is on %s at (%.1f, %.1f, %.1f): %s" % (
                        s["holder"], p[0], p[1], p[2], ref.split("/")[-1] or n.get("debugName")),
                        "from": {"file": "the game's world index (ids), sector %s, %s" % (n.get("sector"), n.get("tpl"))}})
        self.placed(weapons, by_rec)
        self.surroundings(weapons)
        self.other_refs(weapons, by_rec, set(vendors) | set(tables))
        self.scripts(weapons)

    def surroundings(self, weapons):
        """what the game has around each pickup and loot spot: the job site it lies in, and the nearest named
        things. A job site is a lead, not a gate: whether the job limits access is for the notes to say."""
        pts = {}
        for w in weapons:
            for i, s in enumerate(w["sources"]):
                if s["kind"] in ("placed", "loot") and s.get("x") is not None:
                    pts[(w["record"], i)] = (s["x"], s["y"], s["z"])
        ar = self.game.around(pts)
        src = {"file": "the game's world index (refs.jsonl: every placed node that has a NodeRef)"}
        for w in weapons:
            for i, s in enumerate(w["sources"]):
                a = ar.get((w["record"], i))
                if not a:
                    continue
                s["around"] = a
                if a["jobs"]:
                    j, title, n = a["jobs"][0]
                    nt = self.note_of(w)
                    gate = any(r.get("id") == j for r in nt.get("requires") or [])
                    s["site"] = {"job": j, "title": title, "nodes": n, "gate": gate}
                    w["evidence"].append({"claim": "it lies inside a job's site: %d of the %d named world nodes within 30 m belong to %s%s" % (
                        n, a["n"], j, " (%s)" % title if title else ""), "from": src})
                    if gate:
                        w["evidence"].append({"claim": "the notes make that job its requirement", "from": {"file": "data/mods/notes/%s.json" % self.key}})
                    elif nt.get("site"):
                        w["evidence"].append({"claim": "the notes on that site: " + nt["site"], "from": {"file": "data/mods/notes/%s.json" % self.key}})
                    else:
                        self.log.append("%s lies inside the site of %s%s: check whether that job limits access, then say so in the notes "
                                        "(\"requires\", or \"site\": \"not a gate: why\")" % (w["name"], j, " (%s)" % title if title else ""))
                if a["nearest"]:
                    w["evidence"].append({"claim": "nearest named things: " + "; ".join(
                        "%s %.1f m away%s" % (t, d, ", %.1f m %s" % (abs(dz), "higher" if dz > 0 else "lower") if abs(dz) >= 1.5 else "")
                        for d, dz, t in a["nearest"][:4]), "from": src})

    def placed(self, weapons, by_rec):
        """items the mod places in the world: the sectors its streaming blocks load, read node by node"""
        ids = {X.tdbid(r): r for r in by_rec}
        for x in self.xl:
            for blk in ((x["data"].get("streaming") or {}).get("blocks") or []):
                arc, out = self.res(blk)
                root = wkit.load_json(out, blk) if out else None
                if not root:
                    self.log.append("streaming block not found in the archives: " + blk)
                    continue
                listed = set()
                for desc in root.get("descriptors") or []:
                    sec = (((desc.get("data") or {}).get("DepotPath") or {}).get("$value") or "").lower()
                    listed.add(sec)
                    cond = []
                    if str(((desc.get("questPrefabNodeRef") or {}).get("$value")) or "0") != "0":
                        cond.append("quest prefab %s" % desc["questPrefabNodeRef"]["$value"])
                    if desc.get("variants"):
                        cond.append("%d variants" % len(desc["variants"]))
                    s_root = wkit.load_json(out, sec)
                    if not s_root:
                        self.log.append("sector not found or not readable: " + sec)
                        continue
                    for hit in sector_items(s_root, ids):
                        w = by_rec[hit["item"]]
                        s = {"kind": "placed", "item": hit["item"], "x": hit["x"], "y": hit["y"], "z": hit["z"], "sector": sec,
                             "template": hit["template"], "always": not cond, "others": hit["others"]}
                        if cond:
                            s["condition"] = cond
                        w["sources"].append(s)
                        w["evidence"].append({"claim": "placed in the world at (%.1f, %.1f, %.1f): %s holding %s%s%s" % (
                            hit["x"], hit["y"], hit["z"], os.path.basename(hit["template"] or "a node"), hit["item"],
                            "; loaded always (no quest condition)" if not cond else "; loaded only with " + ", ".join(cond),
                            "; placed with it: " + ", ".join(hit["others"]) if hit["others"] else ""),
                            "from": {"file": "%s :: %s" % (arc, sec), "sha256": self.sha.get(arc, "")[:16],
                                     "at": "node %d of %d (%s); listed in %s, which %s registers" % (
                                         hit["node"], hit["nodes"], hit["how"], blk, x["file"])}})
                # sectors shipped in the archive but not listed: not loaded by the game
                arc_dir = out
                extra = []
                for r, _, fs in os.walk(arc_dir):
                    for f in fs:
                        if f.endswith(".streamingsector"):
                            rel = os.path.relpath(os.path.join(r, f), arc_dir).lower()
                            if rel not in listed:
                                extra.append(rel)
                if extra:
                    self.log.append("sectors in %s that no streaming block lists (the game doesn't load them): %s" % (arc, ", ".join(sorted(extra))))

    def other_refs(self, weapons, by_rec, handled):
        """any other record of the mod that names a weapon record: logged, so a new way of handing out a weapon
        (a recipe, a quest reward, a crafting book) is seen instead of silently missed"""
        tw = self.tw
        fam = set(by_rec)
        parts = set()
        for w in weapons:                               # the weapon's own records and what they are built from
            parts |= set(w["records"]) | set(w["props"])
        for name, defs in tw.defs.items():
            if name in handled or name in parts:
                continue
            for d in defs:
                hit = tw.refs_in(d["body"], fam)
                if hit:
                    kind = ("crafting recipe" if any(k in d["body"] for k in ("craftingResult", "CraftingResult")) else
                            "reward" if name.startswith(("QuestRewards.", "RewardSets.", "Rewards.")) else
                            "crafting book" if "craftbook" in name.lower() or "CraftBook" in name else "record")
                    for r in sorted(hit):
                        w = by_rec[r]
                        if kind != "record":
                            w["sources"].append({"kind": "recipe" if kind.startswith("crafting") else "reward", "record": name, "item": r})
                        w["evidence"].append({"claim": "also named by the mod's %s %s" % (kind, name),
                                              "from": self.src(d["file"], (d["line"], d["end"]))})

    def scripts(self, weapons):
        """scripts that name a weapon record: a Virtual Atelier store, or code that hands the item out"""
        names = {r: w for w in weapons for r in w["records"]}
        short = {r.split(".", 1)[1]: r for r in names}
        for f in self.files:
            if f["kind"] != "script":
                continue
            try:
                text = open(os.path.join(GAME, f["path"]), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            store = bool(re.search(r"VirtualShopRegistration|VirtualAtelier|AtelierStore", text))
            for i, line in enumerate(text.splitlines(), 1):
                for s, r in short.items():
                    if re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(s), line):
                        w = names[r]
                        gives = bool(re.search(r"GiveItem|AddItem|AddToInventory", line))
                        if store and not any(x["kind"] == "store" and x.get("file") == f["path"] for x in w["sources"]):
                            w["sources"].append({"kind": "store", "file": f["path"], "item": r})
                        w["evidence"].append({"claim": "named in a script%s%s" % (
                            " that registers a Virtual Atelier store" if store else "", " (hands the item out)" if gives else " (its effect code)"),
                            "from": self.src(f["path"], (i, i))})

    # --- icons and texts (local, never committed)
    def cut_icons(self, weapons):
        try:
            from PIL import Image
        except ImportError:
            self.log.append("Pillow not installed: no icons cut")
            return
        import icons as IC
        os.makedirs(IMG, exist_ok=True)
        need = collections.defaultdict(list)
        for w in weapons:
            if w.get("icon"):
                need[w["icon"]["atlas"]].append(w)
        cache = {}
        for atlas, ws in need.items():
            arc, out = self.res(atlas)
            root = wkit.load_json(out, atlas) if out else None
            if not root:
                # not in the mod: a picture of the game's own (Extra Iconics' Tzijimura reuses a Shingen icon).
                # tools/gamefiles/icons.py keeps the game's atlases it has extracted in its work folder
                graw = os.path.join(IC.WORK, "raw")
                if wkit.load_json(graw, atlas):
                    arc, out, root = "the game's archives", graw, wkit.load_json(graw, atlas)
                    for w in ws:
                        w["icon"]["game"] = True
                else:
                    self.log.append("icon atlas not in the mod's archives nor in the game icons already extracted: " + atlas)
                    continue
            tex = {((s.get("texture") or {}).get("DepotPath") or {}).get("$value") for s in (root.get("slots") or {}).get("Elements") or []}
            tex = {t for t in tex if t}
            if arc in self.work and any(not wkit.find_file(out, os.path.splitext(t)[0] + ".png") for t in tex):
                wkit.export_textures(os.path.join(GAME, arc), out, tex)
            for w in ws:
                best = None
                for png, parts in IC.atlas_parts(out, atlas):
                    part = next((k for k in parts if k and k.lower() == w["icon"]["part"].lower()), None)
                    if part:
                        if png not in cache:
                            cache[png] = Image.open(png).convert("RGBA")
                        if best is None or cache[png].width > best[0].width:
                            best = (cache[png], parts[part], png)
                if not best:
                    self.log.append("%s: icon part %s not in %s" % (w["name"], w["icon"]["part"], atlas))
                    continue
                im, (l, t, r, b), png = best
                crop = im.crop((round(l * im.width), round(t * im.height), round(r * im.width), round(b * im.height)))
                box = crop.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
                if box:
                    crop = crop.crop(box)
                if crop.width > MAX_W:
                    crop = crop.resize((MAX_W, max(1, round(crop.height * MAX_W / crop.width))), Image.LANCZOS)
                dst = os.path.join(IMG, w["id"] + ".webp")
                crop.save(dst, "WEBP", quality=QUALITY, method=6)
                w["icon"]["cut"] = "img/mods/%s.webp" % w["id"]
                w["icon"]["texture"] = os.path.relpath(png, out).replace("\\", "/")

    def local_texts(self, weapons):
        def tidy(s):                                    # the texts mark a line break with a literal backslash-n
            return re.sub(r"\s+", " ", (s or "").replace("\\n", " ").replace("\n", " ")).strip()
        out = {}
        for w in weapons:
            k = w["keys"]
            eff = [self.loc.get(x) or self.game.text(x) for x in k.get("effect", [])]
            out[w["id"]] = {"name": w["name"], "description": tidy(self.loc.get(k.get("description", ""))),
                            "effect": " ".join(tidy(e) for e in eff if e)}
        d = os.path.join(LOCAL, self.key)
        os.makedirs(d, exist_ok=True)
        json.dump(out, open(os.path.join(d, "texts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return out


def holder_word(tpl):
    t = (tpl or "").lower()
    return ("a body" if "corpse" in t or "bodies" in t else "a crate" if "crate" in t else
            "a container" if "container" in t else "a loot spot")


def sector_items(root, ids):
    """[{item, x, y, z, template, node, nodes, how, others}] for each sector node that holds one of the ids
    (TweakDBIDs as numbers, or record names), with the other entities placed next to it"""
    nodes = root.get("nodes") or []
    nd = root.get("nodeData") or []
    nd = (nd.get("Data") if isinstance(nd, dict) else nd) or []
    pos = {}

    def usable(idx):                                    # every placement names a node, and no node is left without one
        return bool(idx) and all(0 <= i < len(nodes) for i in idx) and len(set(idx)) == min(len(nodes), len(idx))

    idx = [int(e.get("nodeIdx", -1)) if str(e.get("nodeIdx", "")).lstrip("-").isdigit() else -1 for e in nd]
    # Sectors saved in an older layout (version 62, as mods built before game 2.3 ship them) come out of WolvenKit 10
    # one field off: nodeIdx is garbage and the real index sits in the low 16 bits of the float
    # "secondaryRefPointDistance" (Extra Iconics' raijin sector: 0x04000000..0x04000003 for its 4 nodes)
    alt = []
    for e in nd:
        try:
            alt.append(struct.unpack("<I", struct.pack("<f", float(e.get("secondaryRefPointDistance"))))[0] & 0xFFFF)
        except (TypeError, ValueError, struct.error, OverflowError):
            alt.append(-1)
    if usable(idx):
        how, use = "by its node index", idx
    elif usable(alt):
        how, use = "by its node index, read from the field the older sector layout keeps it in", alt
    elif len(nd) == len(nodes):
        how, use = "by node order (no readable node index)", list(range(len(nodes)))
    else:
        how, use = "position unknown: %d nodes, %d placements" % (len(nodes), len(nd)), []
    for e, i in zip(nd, use):
        pos.setdefault(i, (e.get("transform") or {}).get("position") or {})
    out = []
    names = []
    for i, n in enumerate(nodes):
        d = n.get("Data", n) if isinstance(n, dict) else {}
        tpl = ((d.get("entityTemplate") or {}).get("DepotPath") or {}).get("$value")
        names.append(os.path.basename(tpl) if tpl else d.get("$type", "?"))
    for i, n in enumerate(nodes):
        d = n.get("Data", n) if isinstance(n, dict) else {}
        found = set()
        stack = [d]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                if x.get("$type") == "TweakDBID":
                    v = x.get("$value")
                    if str(v).isdigit() and int(v) in ids:
                        found.add(ids[int(v)])
                    elif v in ids.values():
                        found.add(v)
                    continue
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, str) and x in ids.values():
                found.add(x)
        for item in sorted(found):
            p = pos.get(i) or {}
            tpl = ((d.get("entityTemplate") or {}).get("DepotPath") or {}).get("$value")
            out.append({"item": item, "x": round(p.get("X", 0), 2), "y": round(p.get("Y", 0), 2), "z": round(p.get("Z", 0), 2),
                        "template": tpl, "node": i, "nodes": len(nodes), "how": how,
                        "others": [names[j] for j in range(len(nodes)) if j != i]})
    return out


# ----------------------------------------------------------------------------- the page's weapon entry
def area_requirement(district, dlc):
    """a weapon with no job of its own opens with its area, as build.py does for the game's world loot"""
    if dlc == "PL" or district == "Dogtown":
        return {"id": "q301", "state": "open"}, "Phantom Liberty"
    if district == "Watson":
        return {"id": "q001", "state": "done"}, "Prologue"
    return {"id": "q101", "state": "open"}, "Act 2"


def place_words(game, s):
    """where a source is, in words, from the game's own fast travel names"""
    ft, dist, district, sub = game.near(s["x"], s["y"])
    return {"ft": ft, "ftDist": dist, "district": district, "subdistrict": sub}


GENERIC_NAME = re.compile(r"vendor$|^netrunner$|^ripperdoc$|^gunsmith$", re.I)


def vendor_words(s):
    """("Straight Shooters (the gunsmith)", "Straight Shooters"): the game's name for the shop when it has one of
    its own, else the kind of vendor"""
    word = VENDOR_WORD.get(s.get("vendorType"), "vendor")
    name = s.get("vendorName") or ""
    if name and not GENERIC_NAME.search(name):
        return "%s (the %s)" % (name, word), name
    return "the %s" % word, "the %s%s" % (word, " near " + s["ft"] if s.get("ft") else "")


def where_words(s):
    """("in Kabuki, Watson", "near the Allen Street fast travel point (42 m)")"""
    if s.get("x") is None:
        return "", ""
    sub, d = s.get("subdistrict") or "", s.get("district") or ""
    area = sub if (sub and d and d in sub) else ", ".join(x for x in (sub, d) if x)
    area = ("in the " if area.endswith("Badlands") else "in ") + area if area else ""
    ft = ("near the %s fast travel point%s" % (s["ft"], " (%d m)" % s["ftDist"] if s["ftDist"] >= 40 else "") if s["ftDist"] <= 300
          else "%d m from the %s fast travel point" % (s["ftDist"], s["ft"]))
    return area, ft


def source_sentence(s):
    area, ft = where_words(s)
    place = ", ".join(x for x in (area, ft) if x)
    site = (s.get("site") or {}).get("title") if (s.get("site") or {}).get("gate") else None
    if s["kind"] == "vendor":
        return "Buy it from %s%s. %s%s" % (vendor_words(s)[0], " " + place if place else "",
                                          "In stock from level %d." % s["minLevel"] if s["minLevel"] else "In stock at any level.",
                                          " Needs Phantom Liberty." if s.get("dlc") else "")
    if s["kind"] == "placed":
        return "Pick it up %s: the mod places a single pickup there%s.%s" % (
            place or "in the world", "" if s["always"] else " (only under a quest condition)",
            " It lies at the site of %s." % site if site else "")
    if s["kind"] == "loot":
        return "Loot it from %s %s.%s" % (s.get("holder", "a container"), place or "in the world",
                                         " It lies at the site of %s." % site if site else "")
    if s["kind"] == "store":
        return "The mod registers a Virtual Atelier store that sells it."
    if s["kind"] == "recipe":
        return "Craftable: the mod adds a recipe (%s)." % s["record"]
    return "A reward the mod adds (%s)." % s["record"]


def page_entry(scan, w, notes, game):
    """the weapon as the page's cards and map read it (same fields as weapons.json), from the scanned
    sources plus the notes file. The primary source is the kind the notes name, else placed > loot > vendor."""
    mod = scan.mod
    n = scan.note_of(w)
    order = {"placed": 0, "loot": 1, "vendor": 2, "recipe": 3, "reward": 4, "store": 5}
    srcs = sorted(w["sources"], key=lambda s: (s["kind"] != n.get("primary", ""), order.get(s["kind"], 9), s.get("minLevel", 0)))
    for s in srcs:
        if s.get("x") is not None:
            s.update(place_words(game, s))
    located = [s for s in srcs if s.get("x") is not None]
    prim = located[0] if located else (srcs[0] if srcs else None)
    # nothing hands it out: the card still shows what it is and does, and says plainly that only the console gives it
    console_only = not srcs
    how = [source_sentence(prim)] if prim else [
        "It can't be found or bought anywhere in the game: nothing in the mod's files places it in the world, a shop or a "
        "loot table. Get it with the console command below." + (" " + n["storeNote"] if n.get("storeNote") else "")]
    alts = [source_sentence(s) for s in srcs if s is not prim]
    if prim and prim.get("x") is None:
        prim = None
    # the gate: the notes' own, else the primary source's area and level
    dlc = "PL" if prim and (prim.get("dlc") or prim.get("district") == "Dogtown") else "Base"
    district = (prim or {}).get("district", "")
    req, phase = area_requirement(district, dlc) if prim else (None, "")
    requires = [dict(r) for r in n["requires"]] if n.get("requires") is not None else ([req] if req else [])
    min_level = n.get("minLevel", (prim or {}).get("minLevel", 0) if (prim or {}).get("kind") == "vendor" else 0)
    note = " ".join(x for x in (n.get("hint"), n.get("caveat")) if x)
    blank = {"job": "", "line": [], "conf": "high", "notes": "", "approx": False, "sameSpotAs": [], "spot": "", "place": n.get("place", ""), "note": note}
    if prim:
        label = n.get("pointName") or (vendor_words(prim)[1] if prim["kind"] == "vendor"
                                       else "the mod's pickup" if prim["kind"] == "placed" else prim.get("holder", "the container"))
        src_text = {"vendor": "the vendor's spot in the game's world data; the stock entry is in the mod's tweak file",
                    "placed": "the pickup in the mod's own sector file",
                    "loot": "the game's container whose loot table the mod adds it to"}[prim["kind"]]
        loc = dict(blank, act={"vendor": "Vendor"}.get(prim["kind"], "World loot"), oneAndDone=prim["kind"] != "vendor",
                   district=prim["district"], subdistrict=prim["subdistrict"], ft=prim["ft"], x=prim["x"], y=prim["y"],
                   prec="exact spot (%s)" % label, precision="spot", pointName=label, kind="no_job",
                   modsrc={"source": src_text, "z": prim.get("z")})
    else:
        loc = dict(blank, act="Console", oneAndDone=False, district="", subdistrict="", ft="", x=None, y=None, prec="", precision="",
                   pointName="", kind="no_pin")
    e = {"id": w["id"], "name": w["name"], "category": w["category"], "type": w["type"], "tech": w["tech"], "damageType": "",
         "manufacturer": "", "effect": n.get("effect", ""),
         "stats": " · ".join(x for x in (w["type"], ST.words(w.get("numbers") or {}),
                                         "built on the %s" % w["base"]["name"] if w["base"].get("name") else "") if x),
         "howToGet": n.get("get") or " ".join(how),
         "location": ", ".join(x for x in (loc.get("place"), loc.get("subdistrict"), loc.get("district")) if x),
         "requires": requires, "unlockSummary": "" if requires else ("Nothing in the game: the console command" if console_only else "Nothing: any time"),
         "phase": n.get("phase", phase or "Any time"), "missable": bool(n.get("missable")), "missableNote": n.get("missableNote", ""),
         "choiceDependent": "", "dlc": dlc, "playstyle": n.get("playstyle", ""), "build": "", "sources": [], "confidence": "high",
         "gate": "", "verified": False, "img": "", "loc": loc, "items": w["items"],
         "modded": True,
         "mod": {"key": mod["key"], "name": mod["name"], "author": mod.get("author", ""), "version": mod.get("version", ""),
                 "url": mod.get("url", ""), "console": w["console"], "consoleOnly": console_only, "also": alts,
                 "page": n.get("page", ""), "proof": [proof_line(x) for x in w["evidence"]]}}
    if district and n.get("requires") is None:          # opened by its area, not by a job of its own
        e["areaGate"] = district
    if min_level:
        e["minLevel"] = min_level
    return e


def proof_line(ev):
    f = ev.get("from") or {}
    where = f.get("file", "")
    if f.get("lines"):
        where += " lines %d-%d" % tuple(f["lines"]) if f["lines"][0] != f["lines"][1] else " line %d" % f["lines"][0]
    if f.get("at"):
        where += ", " + f["at"]
    return ev["claim"] + (" [" + where + "]" if where else "")


# ----------------------------------------------------------------------------- commands
def load_registry():
    return json.load(open(REG, encoding="utf-8"))


def vanilla_ids():
    W = json.load(open(os.path.join(REPO, "weapons.json"), encoding="utf-8"))
    return {w["id"] for w in W if not w.get("modded")}


def cmd_scan(keys):
    reg = load_registry()
    game = Game()
    taken = vanilla_ids()
    report = []
    for mod in reg["mods"]:
        if keys and mod["key"] not in keys:
            continue
        sc = Scan(mod, game, taken)
        sc.read_xl()
        sc.extract()
        sc.read_texts()
        npath = os.path.join(OUT, "notes", mod["key"] + ".json")
        notes = json.load(open(npath, encoding="utf-8")) if os.path.exists(npath) else {}
        wn = notes.get("weapons", {})
        sc.notes = wn
        weapons = sc.weapons()
        sc.find_sources(weapons)
        weapons = sc.drop_templates(weapons, wn)
        for w in weapons:
            w["console"] = (wn.get(w["name"]) or {}).get("console") or sc.console_code(w)
            wid = slug(w["name"])
            w["id"] = wid if wid not in taken else "%s-%s" % (wid, mod["key"])
            taken.add(w["id"])
        sc.cut_icons(weapons)
        texts = sc.local_texts(weapons)
        for name in wn:
            if not any(name in (w["name"], w["record"], w["console"]) for w in weapons):
                sc.log.append("notes name a weapon the scan didn't find: " + name)
        for w in weapons:
            if not w["sources"]:
                w["evidence"].append({"claim": "nothing hands it out: no vendor stock entry, loot table, placed pickup, recipe, reward or store "
                                               "script in the mod's %d files names any of its records, so the console command is the only way" % len(sc.files),
                                      "from": {"file": "every file of the mod (the list is in the module's \"files\")"}})
                sc.log.append("%s: no source in the mod's files (console code %s%s)" % (
                    w["name"], w["console"], "; the notes name a store" if (wn.get(w["name"]) or {}).get("store") else ""))
        pages = [page_entry(sc, w, wn, game) for w in weapons]
        module = {"mod": {k: mod.get(k) for k in ("key", "name", "author", "version", "nexus", "url")},
                  "scanned": datetime.date.today().isoformat(),
                  "files": [{k: f[k] for k in ("path", "kind", "sha256", "asInstalled")} for f in sc.files],
                  "tweakFiles": sc.tw.files, "records": len(sc.tw.defs),
                  "weapons": weapons, "page": pages, "log": sc.log,
                  "notes": {"file": os.path.relpath(npath, REPO).replace("\\", "/") if os.path.exists(npath) else None,
                            "page": notes.get("page"), "checks": notes.get("checks") or [],
                            "weapons": {w["name"]: sc.note_of(w) for w in weapons if sc.note_of(w)}}}
        json.dump(module, open(os.path.join(OUT, mod["key"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        report.append((mod, module, texts))
        print("%-20s weapons %2d | with a pin %2d | sources %s | icons %d | log %d" % (
            mod["key"], len(weapons), sum(1 for p in pages if p["loc"] and p["loc"]["x"] is not None),
            dict(collections.Counter(s["kind"] for w in weapons for s in w["sources"])),
            sum(1 for w in weapons if (w.get("icon") or {}).get("cut")), len(sc.log)))
        for line in sc.log:
            print("   log:", line.encode("ascii", "replace").decode())
    if not keys:
        write_evidence([m for _, m, _ in report])
    else:                                                # a partial scan: rebuild the evidence file from every module on disk
        mods = []
        for mod in reg["mods"]:
            p = os.path.join(OUT, mod["key"] + ".json")
            if os.path.exists(p):
                mods.append(json.load(open(p, encoding="utf-8")))
        write_evidence(mods)


def write_evidence(modules):
    """data/mods/EVIDENCE.md: for every weapon, each fact and where it was read"""
    L = ["# Modded weapons: what was read, and where", "",
         "Written by `tools/mods/modscan.py scan`. Don't edit by hand: rerun the scan.", "",
         "Every line is one fact and the place it was read from. File paths are relative to the game folder; `archive :: path` is a file "
         "inside a mod archive; the 16 characters after a file are the start of its SHA-256 at scan time.", ""]
    for m in modules:
        mod = m["mod"]
        L += ["## %s %s (%s)" % (mod["name"], mod.get("version") or "", mod.get("url") or "no page"), "",
              "- Scanned %s: %d files (%d tweak files, %d records), %d iconic weapons." % (
                  m["scanned"], len(m["files"]), len(m["tweakFiles"]), m["records"], len(m["weapons"]))]
        ch = [f["path"] for f in m["files"] if f["asInstalled"] is False]
        L.append("- Files vs the install manifest: %s." % ("all unchanged" if not ch and any(f["asInstalled"] for f in m["files"]) else
                                                       "changed: " + ", ".join(ch) if ch else "no manifest to compare"))
        if (m.get("notes") or {}).get("page"):
            pg = m["notes"]["page"]
            L.append("- Mod page (`%s`): read %s; %s." % (m["notes"]["file"], pg.get("read", "?"), pg.get("how", "")))
            for s in pg.get("says") or []:
                L.append("  - Page: %s" % s)
        for c in (m.get("notes") or {}).get("checks") or []:
            L.append("- Checked in the game files (%s): **%s.** %s Where: %s.%s" % (
                c.get("date", "?"), c["what"], c["found"], c["where"], " In game: %s." % c["inGame"] if c.get("inGame") else ""))
        for line in m["log"]:
            L.append("- Scan note: %s" % line)
        L.append("")
        for w, p in zip(m["weapons"], m["page"]):
            L += ["### %s (`%s`)" % (w["name"], w["console"]), "",
                  "- Records: %s%s" % (", ".join("`%s`" % r for r in w["records"]), "; not the weapon: " + ", ".join("`%s`" % r for r in w["props"]) if w["props"] else ""),
                  "- Page entry: %s, %s%s; needs %s%s." % (
                      p["type"], p["phase"], ", level %d+" % p["minLevel"] if p.get("minLevel") else "",
                      ", ".join("%s %s" % (r["id"], r["state"]) for r in p["requires"]) or "nothing",
                      "; pin (%.1f, %.1f)" % (p["loc"]["x"], p["loc"]["y"]) if p["loc"] and p["loc"]["x"] is not None else "; no pin")]
            for e in w["evidence"]:
                f = e.get("from") or {}
                where = "`%s`" % f["file"] if f.get("file") else ""
                if f.get("lines"):
                    where += " lines %d-%d" % (f["lines"][0], f["lines"][1]) if f["lines"][0] != f["lines"][1] else " line %d" % f["lines"][0]
                if f.get("sha256"):
                    where += " (%s)" % f["sha256"]
                if f.get("at"):
                    where += ", " + f["at"]
                L.append("- %s%s" % (e["claim"], " — " + where if where else ""))
            nt = ((m.get("notes") or {}).get("weapons") or {}).get(w["name"]) or {}
            for k, label in (("page", "mod page"), ("hint", "notes, hint"), ("caveat", "notes, caveat"), ("missableNote", "notes, why it can be missed")):
                if nt.get(k):
                    L.append("- %s — `%s` (%s)" % (nt[k], m["notes"]["file"], label))
            L.append("")
    open(os.path.join(OUT, "EVIDENCE.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
    print("evidence ->", os.path.join(OUT, "EVIDENCE.md"))


def guess_files(rels, weapons, top):
    """the other installed files that go with a group of tweak files, found without any list:
      - ArchiveXL files (archive/pc/mod/*.xl) that name a resource in the folder the weapons' icon atlases are in
        (seijax\\iconic_weapons\\icons\\icons.inkatlas -> anything under seijax\\iconic_weapons\\), and the archive beside each;
      - the script folder named like the tweak folder, and any script that names one of the weapon records.
    Returns game-relative paths. A mod that ships more than that (an input file, a plugin) needs its files listed."""
    out = set(rels)
    pre = set()
    for w in weapons:
        at = (w.get("icon") or {}).get("atlas") or ""
        parts = at.split("\\")
        if len(parts) >= 3 and parts[0] not in ("base", "ep1"):
            pre.add("\\".join(parts[:-2]) + "\\")
    mdir = os.path.join(GAME, "archive", "pc", "mod")
    for f in sorted(os.listdir(mdir)) if os.path.isdir(mdir) else []:
        if not f.lower().endswith(".xl"):
            continue
        try:
            text = open(os.path.join(mdir, f), encoding="utf-8-sig", errors="replace").read().lower().replace("/", "\\")
        except OSError:
            continue
        if any(p in text for p in pre):
            out.add("archive/pc/mod/" + f)
            arc = re.sub(r"(\.archive)?\.xl$", ".archive", f, flags=re.I)
            if os.path.exists(os.path.join(mdir, arc)):
                out.add("archive/pc/mod/" + arc)
    sdir = os.path.join(GAME, "r6", "scripts")
    names = [r.split(".", 1)[1] for w in weapons for r in w["records"]]
    want = norm(os.path.splitext(top)[0])
    for r, _, fs in os.walk(sdir):
        rel_dir = os.path.relpath(r, GAME).replace("\\", "/")
        same = any(norm(seg) == want for seg in rel_dir.split("/")[2:])
        for f in fs:
            if not f.lower().endswith((".reds", ".lua")):
                continue
            if same:
                out.add(rel_dir + "/" + f)
                continue
            try:
                text = open(os.path.join(r, f), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if any(re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(n), text) for n in names):
                out.add(rel_dir + "/" + f)
    return sorted(out)


def cmd_discover():
    """every iconic weapon any installed tweak file adds, grouped by its file or top folder under r6/tweaks; for each
    group, the files that seem to belong with it, compared with the registry's list when it has one"""
    reg = load_registry() if os.path.exists(REG) else {"mods": []}
    game = Game()
    covered, listed = {}, {}
    for mod in reg["mods"]:
        sc = Scan(mod, game, set())
        listed[mod["key"]] = {f["path"] for f in sc.files}
        for f in sc.files:
            if f["kind"] == "tweak":
                covered[f["path"].lower()] = mod["key"]
    root = os.path.join(GAME, "r6", "tweaks")
    groups = collections.defaultdict(list)
    for r, _, fs in os.walk(root):
        for f in sorted(fs):
            if f.lower().endswith((".yaml", ".yml")):
                rel = os.path.relpath(os.path.join(r, f), GAME).replace("\\", "/")
                top = rel.split("/")[2]
                groups[top].append(rel)
    for top, rels in sorted(groups.items(), key=lambda kv: kv[0].lower()):
        mod = {"key": "_discover", "name": top, "files": rels}
        sc = Scan(mod, game, set())
        sc.loc, sc.xl = {}, []
        ws = []
        try:
            ws = sc.weapons()
        except Exception as e:                          # a shape this reader doesn't know yet: say so, go on
            print("%-28s could not be read: %s" % (top, str(e)[:120]))
            continue
        keys = sorted({covered.get(r.lower(), "-") for r in rels})
        print("%-28s %2d tweak files | %2d iconic weapon records | registry: %s%s" % (
            top, len(rels), len(ws), ", ".join(keys), "" if not ws or keys != ["-"] else "   <-- not registered"))
        if not ws:
            continue
        for w in ws:
            print("      %s (%s)%s" % (w["record"], w["type"], "  template: other weapons are cloned from it" if w["record"] in sc.templates else ""))
        guess = guess_files(rels, ws, top)
        for k in keys:
            if k in listed:
                more, less = sorted(listed[k] - set(guess)), sorted(set(guess) - listed[k])
                print("      files found without a list: %d | the registry's list: %d | %s" % (
                    len(guess), len(listed[k]), "the same files" if not more and not less else
                    "only in the registry: %s; only found: %s" % (more or "-", less or "-")))
        if keys == ["-"]:
            print("      a registry entry for it:")
            print("      " + json.dumps({"key": slug(os.path.splitext(top)[0]), "name": os.path.splitext(top)[0], "author": "", "version": "",
                                         "nexus": None, "url": "", "files": guess}))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "scan"
    if cmd == "discover":
        cmd_discover()
    elif cmd == "scan":
        cmd_scan(set(sys.argv[2:]))
    else:
        sys.exit(__doc__)
