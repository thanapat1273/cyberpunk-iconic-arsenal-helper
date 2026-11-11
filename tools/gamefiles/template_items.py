"""Which TweakDB items and loot tables each placed entity template names (.ent), so a weapon that sits in a template
(Lizzie: q105_mox_gun_token.ent holds Items.Preset_Omaha_Suzie, placed in Lizzie's Bar's loot) is found where the
template is placed. The world index (sector_index.py) only sees what a node's own data names, not its template's.

usage: python -I tools/gamefiles/template_items.py extract    unbundle every placed template (WolvenKit) and convert it
       python -I tools/gamefiles/template_items.py index      -> D:/Tools/cp77_extract/investigate/template_items.json

Game files are only read; the templates go to D:/Tools/cp77_extract/templates (outside git).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sector_index as SI  # noqa: E402
import quest_graph as Q  # noqa: E402

IDX = r"D:\Tools\cp77_extract\world\index"
OUT = r"D:\Tools\cp77_extract\templates"
INDEX = os.path.join(Q.WORK, "template_items.json")
ARCS = [os.path.join(SI.DEF_GAME, "archive", "pc", "content"), os.path.join(SI.DEF_GAME, "archive", "pc", "ep1")]
IDS = re.compile(r'"((?:Items|LootTables)\.[A-Za-z0-9_]+)"')


def placed_templates():
    out = set()
    for fn in ("templates.jsonl", "ids.jsonl"):
        with open(os.path.join(IDX, fn), encoding="utf-8") as f:
            for line in f:
                if '"tpl"' in line:
                    t = json.loads(line).get("tpl") or ""
                    if t.endswith(".ent"):
                        out.add(t)
    return sorted(out)


def cmd_extract():
    env = SI.wk_env(SI.DEF_DOTNET)
    paths = placed_templates()
    todo = [p for p in paths if not os.path.exists(os.path.join(OUT, p))]
    print("placed templates %d | to unbundle %d" % (len(paths), len(todo)), flush=True)
    for i in range(0, len(todo), 60):                 # Windows caps a command line, so 60 paths per regex
        chunk = todo[i:i + 60]
        rx = "^(" + "|".join(re.escape(p).replace("\\\\", "[\\\\/]") for p in chunk) + ")$"
        for arc in ARCS:
            subprocess.run([SI.DEF_WK, "unbundle", arc, "-o", OUT, "-r", rx], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if (i // 60) % 10 == 0:
            print("unbundled %d of %d" % (min(i + 60, len(todo)), len(todo)), flush=True)
    subprocess.run([SI.DEF_WK, "convert", "s", OUT], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("in the archives: %d | converted: %d" % (sum(os.path.exists(os.path.join(OUT, p)) for p in paths),
                                                   sum(os.path.exists(os.path.join(OUT, p) + ".json") for p in paths)))


def cmd_index():
    out, n = {}, 0
    for p in placed_templates():
        j = os.path.join(OUT, p) + ".json"
        if not os.path.exists(j):
            continue
        n += 1
        ids = sorted(set(IDS.findall(open(j, encoding="utf-8", errors="replace").read())))
        if ids:
            out[p] = ids
    json.dump(out, open(INDEX, "w", encoding="utf-8"), indent=0, sort_keys=True)
    print("templates read %d | naming items or loot tables %d -> %s" % (n, len(out), INDEX))


if __name__ == "__main__":
    {"extract": cmd_extract, "index": cmd_index}[sys.argv[1] if len(sys.argv) > 1 else "index"]()
