"""Herold Lowe's black market (EBM Petrochem Stadium, Dogtown): which iconics he sells, and when.

usage: python -I tools/gamefiles/herold.py      -> data/gamefiles/herold.json

Reads the TweakDB vendor record Vendors.BlackMarketer_HUB (Herold, Character.cz_stadium_black_market_01). Each of
its itemStock entries names an item and its generationPrereqs: FactValuePrereq checks on quest facts. The game's
vendor script (vendor.script, Vendor.PlayerCanBuy) checks those prereqs every time the shop opens and hides the item
if any fails; for an IconicWeapon it also hides it while V has one in the backpack or stash. Most entries pair a
"missed it" fact (the job is done, or a choice that loses it) with "<item>_owned <= 0". A save keeps those facts
(sav.dat, FactsDB, names hashed with FNV-1a 32), so the page can tell whether Herold sells a weapon on that save.

Game files are only read.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tweakdb as T  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(REPO, "data", "gamefiles", "herold.json")
ICONICS = os.path.join(REPO, "data", "gamefiles", "tweakdb_iconics.json")
VENDOR = "Vendors.BlackMarketer_HUB"
OPS = {"GreaterOrEqual": ">=", "LessOrEqual": "<=", "Equal": "==", "Greater": ">", "Less": "<", "NotEqual": "!="}


def main():
    ctx = T.Ctx(T.TDB_EP1)
    rec2id = {r: m["id"] for m in json.load(open(ICONICS, encoding="utf-8"))["our_weapons"]["mapping"] for r in m["records"]}
    stock = ctx.show(ctx.flats_of(VENDOR)["itemStock"])
    items, other = [], 0
    for entry in stock:
        f = ctx.flats_of(entry)
        rec = ctx.show(f["item"]) if "item" in f else None
        if rec not in rec2id:
            other += 1
            continue
        rule, owned, odd = [], None, []
        for p in ctx.show(f["generationPrereqs"]) if "generationPrereqs" in f else []:
            pf = {k: ctx.show(v) for k, v in ctx.flats_of(p).items()}
            if pf.get("prereqClassName") != "FactValuePrereq":
                odd.append(p)
                continue
            fact, op, val = pf["fact"], OPS[pf["comparisonType"]], int(pf["value"])
            if fact.endswith("_owned") and op == "<=" and val == 0:
                owned = fact
            else:
                rule.append([fact, op, val])
        avail = ctx.show(f["availabilityPrereq"]) if "availabilityPrereq" in f else None
        items.append({"id": rec2id[rec], "record": rec, "entry": entry, "rule": rule, "owned_fact": owned,
                      "other_prereqs": odd, "availability_prereq": avail or None})
    items.sort(key=lambda r: r["id"])
    json.dump({"source": {"tweakdb": T.TDB_EP1, "vendor": VENDOR, "seller": "Character.cz_stadium_black_market_01 (Herold Lowe)",
                          "script": "vendor.script, Vendor.PlayerCanBuy: generationPrereqs must all hold when the shop opens; "
                                    "an IconicWeapon V holds (backpack or stash) is not offered",
                          "facts": "rule = the facts besides <item>_owned; owned_fact = the game's own 'V has had it' flag"},
               "items": items}, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("iconics in Herold's stock: %d (other stock entries %d) -> %s" % (len(items), other, OUT))
    for r in items:
        print("  %-22s %s%s" % (r["id"], " AND ".join("%s %s %d" % tuple(c) for c in r["rule"]) or "(always)",
                                "  [also: %s]" % r["other_prereqs"] if r["other_prereqs"] else ""))


if __name__ == "__main__":
    main()
