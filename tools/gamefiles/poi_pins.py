"""The game's own map markers (points of interest): where the in-game map shows each activity, job and service.

usage: python -I tools/gamefiles/poi_pins.py      -> data/gamefiles/poi_pins.json

A map marker is two things in the game files:
  - a journal entry gameJournalPointOfInterestMappin under points_of_interest/... (base and ep1 cooked_journal):
    its icon (mappinData.typedVariant, e.g. Zzz12_WorldEncounterVariant = the three skulls of an Increased Criminal
    Activity) and the world node it hangs on (staticNodeRef);
  - its position, cooked into base/worlds/03_night_city/_compiled/default/03_night_city.poimappins: one entry per
    marker, keyed by the Murmur3 hash (seed 0x5EEDBA5E) of the journal path. Phantom Liberty's archive ships its own
    copy of that file, which replaces the base one in game, so it is read last.
Quest scripts switch markers on and off (questJournalNode on the marker's path). Activities with an entrance have a
pair: "<id>_entry_mappin" at the entrance and "<id>" on the loot. The game shows the entrance marker until you go in
(the Phantom Liberty encounter manager switches it on; the encounter's loop swaps to the loot marker only while you
are inside its area), so the entrance is the default and the loot marker is not.

Game files are only read. Needs the cooked journal JSON (see tools/gamefiles/README.md) and WolvenKit 10 to extract
and convert the .poimappins files (done once, into D:/Tools/cp77_extract/mappins).
"""
import glob
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tweakdb as T  # noqa: E402
import icons as I    # noqa: E402  (WolvenKit paths and helper)

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(REPO, "data", "gamefiles", "poi_pins.json")
EXTRACT = r"D:\Tools\cp77_extract"
WORK = os.path.join(EXTRACT, "mappins")
QINDEX = os.path.join(EXTRACT, "investigate", "quest_index.json")
POI_FILE = r"base\worlds\03_night_city\_compiled\default\03_night_city.poimappins"
ARCHIVES = ("content", "ep1")                      # later replaces earlier
ENTRY = "_entry_mappin"

# what the icon stands for, for the activities a weapon can come from (other markers keep their variant name)
KIND = {"Zzz12_WorldEncounterVariant": "Increased Criminal Activity", "OutpostVariant": "Suspected Organized Crime Activity",
        "GangWatchVariant": "NCPD Scanner job", "HuntForPsychoVariant": "Cyberpsycho Sighting", "DefaultQuestVariant": "Side Job",
        "ClientInDistressVariant": "Gig", "BountyHuntVariant": "Gig", "SabotageVariant": "Gig", "ThieveryVariant": "Gig",
        "RetrievingVariant": "Gig", "HiddenStashVariant": "Hidden stash", "Zzz09_CourierSandboxActivityVariant": "Courier job",
        "Zzz18_RacingVariant": "Race", "ExclamationMarkVariant": "Job", "QuestionMarkVariant": "Job"}


def extract():
    """the .poimappins of each archive, converted to JSON (once)"""
    env = dict(os.environ, DOTNET_ROOT=I.DOTNET, DOTNET_MULTILEVEL_LOOKUP="0")
    rx = "^%s$" % re.escape(POI_FILE)
    out = []
    for arch in ARCHIVES:
        dst = os.path.join(WORK, arch)
        js = os.path.join(dst, POI_FILE + ".json")
        if not os.path.exists(js):
            os.makedirs(dst, exist_ok=True)
            for args in (["extract", os.path.join(I.GAME, arch), "-o", dst, "-r", rx], ["convert", "s", os.path.join(dst, POI_FILE)]):
                r = subprocess.run([I.WK, *args, "-v", "Minimal"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
                if r.returncode:
                    sys.exit("WolvenKit %s failed for %s" % (args[0], arch))
        if os.path.exists(js):
            out.append((arch, js))
    return out


def journal_markers():
    """journal path -> (icon variant, phase, node ref, active), from both cooked journals"""
    rows = {}
    for src in ("base", "ep1"):
        d = json.load(open(os.path.join(EXTRACT, src, "journal", "cooked_journal.journal.json"), encoding="utf-8"))

        def walk(o, path):
            if isinstance(o, dict):
                data = o.get("Data") if isinstance(o.get("Data"), dict) else o
                t = data.get("$type", "")
                if t.startswith("gameJournal"):
                    np = path + ([data["id"]] if data.get("id") else [])
                    if t == "gameJournalPointOfInterestMappin":
                        md = data.get("mappinData") or {}
                        tv = (md.get("typedVariant") or {}).get("Data") or {}
                        rows["/".join(np)] = (tv.get("variant"), tv.get("phase"), (data.get("staticNodeRef") or {}).get("$value"), md.get("active"))
                    for k, v in data.items():
                        if k != "$type":
                            walk(v, np)
                    return
                for v in o.values():
                    walk(v, path)
            elif isinstance(o, list):
                for v in o:
                    walk(v, path)
        walk(d["Data"]["RootChunk"], [])
    return rows


def main():
    pos, srcs = {}, []
    for arch, js in extract():
        for e in json.load(open(js, encoding="utf-8"))["Data"]["RootChunk"]["cookedData"]:
            p = e["position"]
            pos[e["journalPathHash"]] = (round(p["X"], 2), round(p["Y"], 2), round(p["Z"], 2))
        srcs.append(os.path.relpath(js, EXTRACT))
    switched = defaultdict(set)
    if os.path.exists(QINDEX):
        for rel, v in json.load(open(QINDEX, encoding="utf-8")).items():
            for p in v["paths"]:
                if "points_of_interest/" in p:
                    switched[p].add(rel)
    jm = journal_markers()
    ids = {path.rsplit("/", 1)[-1] for path in jm}
    out = []
    for path, (variant, phase, node, active) in sorted(jm.items()):
        h = T.murmur3_32(path.encode(), 0x5EEDBA5E)
        mid = path.rsplit("/", 1)[-1]
        act = mid[:-len(ENTRY)] if mid.endswith(ENTRY) else mid
        paired = mid.endswith(ENTRY) or (mid + ENTRY) in ids
        default = not (paired and not mid.endswith(ENTRY))
        p = pos.get(h)
        out.append({"id": mid, "activity": act, "path": path, "group": path.split("/")[-2] if "/" in path else "",
                    "variant": variant, "kind": KIND.get(variant, ""), "node": node, "x": p and p[0], "y": p and p[1], "z": p and p[2],
                    "default": default and bool(active),
                    "why": ("the entrance marker: shown until you go in" if mid.endswith(ENTRY) else
                            "shown only while you are inside (the entrance marker shows otherwise)" if paired else ""),
                    "switched_in": sorted(switched.get(path, set()) | switched.get(path.replace("ep1/", "", 1), set()))})
    json.dump({"source": {"journal": "base and ep1 cooked_journal.journal.json, gameJournalPointOfInterestMappin",
                          "positions": srcs, "hash": "Murmur3_32(journal path, seed 0x5EEDBA5E) = journalPathHash in the .poimappins",
                          "default": "an <id>_entry_mappin / <id> pair shows the entrance until you go in"},
               "markers": out}, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("map markers: %d (with a position %d, paired entrance/loot %d) -> %s" % (
        len(out), sum(1 for r in out if r["x"] is not None), sum(1 for r in out if r["why"]), OUT))
    print(Counter(r["kind"] or r["variant"] for r in out).most_common(12))


if __name__ == "__main__":
    main()
