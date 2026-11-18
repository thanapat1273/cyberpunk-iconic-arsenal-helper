"""A weapon's plain numbers from TweakDB: magazine size, attacks per second, pellets per shot.

The game builds a stat from "stat modifiers": the weapon record lists groups of them (statModifierGroups), some of its
own (statModifiers), and its iconic mod (the part preset in the IconicWeaponMod slot) adds more. A constant modifier
is (stat, Additive | Multiplier | AdditiveMultiplier, value). For the stats read here every modifier on the game's
own weapons is constant, so the value is exact:

    total = (sum of Additive) * (1 + sum of AdditiveMultiplier) * (product of Multiplier)

    BaseStats.MagazineCapacityBase   rounds in the magazine, times (1 + BaseStats.MagazineCapacityBonus)
    BaseStats.CycleTimeBase          seconds between shots, times (1 + BaseStats.CycleTimeBonus)
                                     -> attacks per second = 1 / it
    BaseStats.ProjectilesPerShotBase pellets per shot

The two Bonus stats are how iconic mods change them: Problem Solver's mod gives MagazineCapacityBonus +1.25 and
CycleTimeBonus -0.25 on the Saratoga's 40 rounds and 0.066 s: 90 rounds, 20 shots a second.

Damage isn't read: it scales with the weapon's tier and the player's level through curves, not constants.

A mod edits these lists (!append, !remove) and clones the game's modifier templates with a new value
($base: BaseStats.CycleTimeModifier, value: 0.2), so the same sum over the edited lists gives the modded weapon's
numbers. `python -I tools/mods/stats.py check` runs the sum on the game's own iconics and compares it with the numbers
weapons.json has from the wiki.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "tools", "gamefiles"))
import tweakxl as X  # noqa: E402

STATS = {"BaseStats.MagazineCapacityBase": "mag", "BaseStats.CycleTimeBase": "cycle", "BaseStats.ProjectilesPerShotBase": "pellets",
         "BaseStats.NumShotsToFire": "burst", "BaseStats.MagazineCapacityBonus": "magBonus", "BaseStats.CycleTimeBonus": "cycleBonus"}
ICONIC_SLOT = ("IconicWeaponMod", "IconicMeleeWeaponMod")


class Reader:
    """reads modifiers from the game's TweakDB (flat(record, field)) with a mod's tweak records laid over it"""

    def __init__(self, flat, tweaks=None):
        self.flat = flat
        self.tw = tweaks or X.Tweaks()
        self.unknown = []                               # modifiers on the wanted stats that aren't plain constants

    def field(self, rec, name):
        return self.tw.resolve(rec, name, self.flat)

    def modifier(self, m):
        """(stat, kind, value) of a modifier given as a record name or an inline mapping, or None"""
        if isinstance(m, X.Op):
            m = m.value
        if isinstance(m, dict):
            base = m.get("$base")
            get = lambda k: m[k] if k in m else (self.field(str(base), k) if base else None)  # noqa: E731
            typ = str(m.get("$type") or "")
            st, kind, val = get("statType"), get("modifierType"), get("value")
            if st in STATS and (val is None or (typ and "Constant" not in typ)):
                self.unknown.append(str(st))
            return (str(st), str(kind), float(val)) if st is not None and kind is not None and isinstance(val, (int, float)) and (not typ or "Constant" in typ) else None
        if isinstance(m, str):
            st, kind, val = self.field(m, "statType"), self.field(m, "modifierType"), self.field(m, "value")
            if st is None or kind is None:
                return None
            if not isinstance(val, (int, float)) or self.field(m, "refStat") is not None or self.field(m, "opSymbol") is not None:
                if st in STATS:                         # a combined or curve modifier on a stat we report
                    self.unknown.append(str(st))
                return None
            return str(st), str(kind), float(val)
        return None

    def group(self, g):
        if isinstance(g, X.Op):
            g = g.value
        if isinstance(g, dict):                         # an inline group: a clone of a group ($base) with its list edited
            mods = self.field(str(g["$base"]), "statModifiers") if g.get("$base") else None
            if "statModifiers" in g:
                mods = X.Tweaks._apply(mods, g["statModifiers"])
        else:
            mods = self.field(str(g), "statModifiers")
        return [x for x in (self.modifier(m) for m in (mods or [])) if x]

    def weapon(self, rec):
        """every constant modifier that applies to the weapon record"""
        out = []
        for g in self.field(rec, "statModifierGroups") or []:
            out += self.group(g)
        out += [x for x in (self.modifier(m) for m in (self.field(rec, "statModifiers") or [])) if x]
        for p in self.field(rec, "slotPartListPreset") or []:      # the iconic mod's own modifiers
            if isinstance(p, X.Op):
                p = p.value
            if isinstance(p, dict):
                base = p.get("$base")
                slot = p.get("slot") or (self.field(str(base), "slot") if base else None)
                part = p.get("itemPartPreset") or (self.field(str(base), "itemPartPreset") if base else None)
            else:
                slot, part = self.field(str(p), "slot"), self.field(str(p), "itemPartPreset")
            if part and any(s in str(slot or "") for s in ICONIC_SLOT):
                out += [x for x in (self.modifier(m) for m in (self.field(str(part), "statModifiers") or [])) if x]
                for pk in self.field(str(part), "OnAttach") or []:  # and the stats its ability gives the weapon
                    if isinstance(pk, X.Op):
                        pk = pk.value
                    stats = pk.get("stats") if isinstance(pk, dict) else self.field(str(pk), "stats")
                    if isinstance(pk, dict) and stats is None and pk.get("$base"):
                        stats = self.field(str(pk["$base"]), "stats")
                    out += [x for x in (self.modifier(m) for m in (stats or [])) if x]
        return out

    def numbers(self, rec):
        """{"mag", "aps", "pellets", "burst"} for a weapon record (only what its modifiers define), and the modifiers
        behind each"""
        self.unknown = []
        add, mul, addmul, used = {}, {}, {}, {}
        for st, kind, val in self.weapon(rec):
            k = STATS.get(st)
            if not k:
                continue
            used.setdefault(k, []).append((kind, val))
            if kind == "Additive":
                add[k] = add.get(k, 0.0) + val
            elif kind == "Multiplier":
                mul[k] = mul.get(k, 1.0) * val
            elif kind == "AdditiveMultiplier":
                addmul[k] = addmul.get(k, 0.0) + val
        tot = {k: add[k] * (1 + addmul.get(k, 0.0)) * mul.get(k, 1.0) for k in add}
        out = {}
        if tot.get("mag", 0) > 0:
            out["mag"] = max(1, int(round(tot["mag"] * (1 + tot.get("magBonus", 0.0)))))
        cycle = tot.get("cycle", 0) * (1 + tot.get("cycleBonus", 0.0))
        if cycle > 0:
            out["aps"] = round(1.0 / cycle, 2)
            out["cycle"] = round(cycle, 4)
        if tot.get("pellets", 0) > 1.5:
            out["pellets"] = int(round(tot["pellets"]))
        if tot.get("burst", 0) > 1.5:
            out["burst"] = int(round(tot["burst"]))
        out["unsure"] = sorted({STATS[s] for s in self.unknown if s in STATS})
        return out, used


def words(n, melee=False):
    """"3.85 shots/s · 50 rds · 7 pellets" """
    parts = []
    if n.get("aps"):
        parts.append("%g %s/s" % (round(n["aps"], 1 if n["aps"] >= 3 else 2), "attacks" if melee else "shots"))
    if n.get("mag") and not melee:
        parts.append("%d rds" % n["mag"])
    if n.get("pellets"):
        parts.append("%d pellets" % n["pellets"])
    return " · ".join(parts)


def cmd_check():
    """the same sum on the game's own iconics, against the wiki numbers weapons.json carries"""
    import re
    import tweakdb as T
    ctx = T.Ctx()
    flat = lambda r, f: (None if ctx.db.flat(r + "." + f) is None else ctx.show(ctx.db.flat(r + "." + f)))  # noqa: E731
    rd = Reader(flat)
    W = {w["id"]: w for w in json.load(open(os.path.join(REPO, "weapons.json"), encoding="utf-8")) if not w.get("modded")}
    M = json.load(open(os.path.join(REPO, "data", "gamefiles", "tweakdb_iconics.json"), encoding="utf-8"))["our_weapons"]["mapping"]
    ok = bad = skip = 0
    rows = []
    for m in M:
        w = W.get(m["id"])
        rec = (m.get("primary_records") or m.get("records") or [None])[0]
        if not w or not rec or w["category"] in ("Blade", "Blunt", "Throwable"):
            skip += 1
            continue
        mm = re.search(r"([\d.]+) shots/s", w["stats"])
        mg = re.search(r"(\d+) rds", w["stats"])
        if not mm and not mg:
            skip += 1
            continue
        n, _ = rd.numbers(rec)
        dec = len(mm.group(1).split(".")[1]) if mm and "." in mm.group(1) else 0   # the wiki rounds: 12.5 is written 13
        aps_ok = (not mm) or (n.get("aps") and abs(n["aps"] - float(mm.group(1))) <= 0.5 * 10 ** -dec + 0.051)
        mag_ok = (not mg) or n.get("mag") == int(mg.group(1))
        if aps_ok and mag_ok:
            ok += 1
        else:
            bad += 1
            rows.append("%-22s wiki: %-42s ours: %s  (%s)" % (m["id"], w["stats"], words(n), rec))
    print("guns compared: %d | same magazine and fire rate: %d | different: %d | skipped (melee or no wiki numbers): %d" % (ok + bad, ok, bad, skip))
    for r in rows:
        print("  ", r.encode("ascii", "replace").decode())


if __name__ == "__main__":
    cmd_check() if sys.argv[1:] == ["check"] else sys.exit(__doc__)
