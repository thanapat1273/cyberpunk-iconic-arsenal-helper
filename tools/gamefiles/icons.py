"""Weapon pictures from the game's own files: each iconic's inventory icon, as the game shows it.

How the game names an item icon (checked against the TweakDB, game 2.31):
  weapon record (Items.Preset_...)  appearanceResourceName, appearanceName, visualTags[0]
  -> record UIIcon.weapon_<appearanceResourceName>_<appearanceName>__<visualTag or Default>
  -> atlasResourcePath (FNV-1a 64 of the .inkatlas path) + atlasPartName
  -> the .inkatlas lists each part's rectangle on its texture (.xbm)

Steps (python -I tools/gamefiles/icons.py <step>):
  find      TweakDB -> data/gamefiles/icons.json (weapon -> icon record, atlas path, part name)
  extract   WolvenKit 10: the needed atlases (as JSON) and their textures (as PNG) into D:/Tools/cp77_extract/icons
  cut       crop each part, trim the empty border, scale to at most 400 px wide, save img/<id>.webp (lossy, alpha kept)

Game files are only read. Needs WolvenKit 10 nightly + .NET 10 (see sector_index.py) for `extract`, Pillow for `cut`.
"""
import glob
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tweakdb as T  # noqa: E402

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(REPO, "data", "gamefiles", "icons.json")
WORK = r"D:\Tools\cp77_extract\icons"
GAME = r"F:\SteamLibrary\steamapps\common\Cyberpunk 2077\archive\pc"
WK = r"D:\Tools\WolvenKit-10.0.0-beta.2-nightly.2026-11-07\WolvenKit.CLI.exe"
DOTNET = r"D:\Tools\dotnet-10.0.14"
MAX_W, QUALITY = 400, 82


def wk(*args):
    env = dict(os.environ, DOTNET_ROOT=DOTNET, DOTNET_MULTILEVEL_LOOKUP="0")
    r = subprocess.run([WK, *args, "-v", "Minimal"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit("WolvenKit %s failed:\n%s" % (args[0], (r.stdout + r.stderr)[-3000:]))
    return r.stdout


def atlas_paths():
    """every .inkatlas path in the game archives (listed once with WolvenKit), by FNV-1a 64 hash"""
    lst = os.path.join(WORK, "all_atlases.txt")
    if not os.path.exists(lst):
        os.makedirs(WORK, exist_ok=True)
        out = wk("archive", os.path.join(GAME, "content"), os.path.join(GAME, "ep1"), "-l", "-r", r"\.inkatlas$")
        open(lst, "w", encoding="utf-8").write("\n".join(sorted({l.strip() for l in out.splitlines() if l.strip().endswith(".inkatlas")})))
    return {T.fnv1a64(p.strip().lower()): p.strip() for p in open(lst, encoding="utf-8") if p.strip()}


def cmd_find():
    ctx = T.Ctx()
    by_hash = atlas_paths()
    icons = {s for s in ctx.names.records if s.startswith("UIIcon.weapon_")}
    mapping = json.load(open(os.path.join(REPO, "data", "gamefiles", "tweakdb_iconics.json"), encoding="utf-8"))["our_weapons"]["mapping"]
    out, missing = {}, []
    for m in mapping:
        rec = (m.get("primary_records") or m.get("records") or [None])[0]
        if not rec:
            missing.append((m["id"], "no record")); continue
        f = {k: ctx.show(v) for k, v in ctx.flats_of(rec).items()}
        tags = f.get("visualTags") or []
        name = "UIIcon.weapon_%s_%s__%s" % (f.get("appearanceResourceName"), f.get("appearanceName") or "None", tags[0] if tags else "Default")
        how = "rule"
        if name not in icons:                                   # same model, the visual tag anywhere in the name
            alt = sorted(s for s in icons if tags and s.endswith("__" + tags[0]))
            name, how = (alt[0], "visual tag") if alt else (name, "not found")
        if name not in icons:                                   # e.g. a boss copy without visual tags: the weapon's name in an icon's tag
            words = [w for w in re.findall(r"[a-z]+", m["name"].lower()) if len(w) >= 5]
            alt = sorted(s for s in icons if "__" in s and words and all(w in s.split("__")[1].lower() for w in words))
            if alt:
                name, how = alt[0], "name in tag"
        if name not in icons:
            missing.append((m["id"], name)); continue
        fl = {k: ctx.show(v) for k, v in ctx.flats_of(name).items()}
        path = by_hash.get(int(fl.get("atlasResourcePath") or 0))
        if not path:
            missing.append((m["id"], "atlas %s not listed" % fl.get("atlasResourcePath"))); continue
        out[m["id"]] = {"name": m["name"], "record": rec, "icon": name, "how": how, "atlas": path, "part": fl.get("atlasPartName")}
    # items added by the guide cross-check (data/gamefiles/guide_check.json), e.g. a grenade: their record's iconPath
    # names the icon directly (UIIcon.<iconPath>)
    gc = json.load(open(os.path.join(REPO, "data", "gamefiles", "guide_check.json"), encoding="utf-8")).get("_new") or {}
    for wname, v in gc.items():
        wid = re.sub(r"[^a-z0-9]+", "-", wname.lower()).strip("-")
        rec = (v.get("records") or [None])[0]
        ip = ctx.show(ctx.flats_of(rec).get("iconPath", ("String", ""))) if rec else ""
        name = "UIIcon." + ip if ip else ""
        fl = {k: ctx.show(x) for k, x in ctx.flats_of(name).items()} if name else {}
        path = by_hash.get(int(fl.get("atlasResourcePath") or 0))
        if not path:
            missing.append((wid, name or "no iconPath")); continue
        out[wid] = {"name": wname, "record": rec, "icon": name, "how": "iconPath", "atlas": path, "part": fl.get("atlasPartName")}
    json.dump({"source": "TweakDB (game 2.31) UIIcon records; atlases listed from the game archives with WolvenKit 10",
               "icons": out, "missing": missing}, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("icons: %d found, %d missing -> %s" % (len(out), len(missing), OUT))
    for x in missing:
        print("  missing:", x)


def cmd_extract(ids=None):
    icons = {k: v for k, v in json.load(open(OUT, encoding="utf-8"))["icons"].items() if not ids or k in ids}
    atlases = sorted({v["atlas"] for v in icons.values()})
    raw = os.path.join(WORK, "raw")
    os.makedirs(raw, exist_ok=True)
    rx = "|".join(re.escape(a) for a in atlases)
    wk("extract", os.path.join(GAME, "content"), os.path.join(GAME, "ep1"), "-o", raw, "-r", "^(%s)$" % rx)
    for a in atlases:                                            # atlas -> JSON, to read its parts and texture
        wk("convert", "s", os.path.join(raw, a))
    textures = set()
    for a in atlases:
        j = json.load(open(os.path.join(raw, a + ".json"), encoding="utf-8"))["Data"]["RootChunk"]
        for slot in j["slots"]["Elements"]:
            t = slot.get("texture", {}).get("DepotPath", {}).get("$value")
            if t:
                textures.add(t)
    rx = "|".join(re.escape(t) for t in sorted(textures))
    wk("uncook", os.path.join(GAME, "content"), os.path.join(GAME, "ep1"), "-o", raw, "-r", "^(%s)$" % rx, "--uext", "png")
    print("atlases %d, textures %d -> %s" % (len(atlases), len(textures), raw))


def atlas_parts(raw, atlas):
    """[(texture png, {part: (l, t, r, b) in 0..1})] for each slot of an atlas, biggest texture first"""
    j = json.load(open(os.path.join(raw, atlas + ".json"), encoding="utf-8"))["Data"]["RootChunk"]
    out = []
    for slot in j["slots"]["Elements"]:
        tex = slot.get("texture", {}).get("DepotPath", {}).get("$value")
        if not tex:
            continue
        png = os.path.join(raw, os.path.splitext(tex)[0] + ".png")
        if not os.path.exists(png):
            continue
        parts = {}
        for p in slot.get("parts", []):
            r = p.get("clippingRectInUVCoords") or {}
            parts[p.get("partName", {}).get("$value")] = (r.get("Left", 0), r.get("Top", 0), r.get("Right", 0), r.get("Bottom", 0))
        out.append((png, parts))
    return out


def cmd_cut(ids=None):
    from PIL import Image
    icons = {k: v for k, v in json.load(open(OUT, encoding="utf-8"))["icons"].items() if not ids or k in ids}
    raw = os.path.join(WORK, "raw")
    cache, sizes, bad = {}, [], []
    for wid, v in sorted(icons.items()):
        best = None
        for png, parts in atlas_parts(raw, v["atlas"]):
            if v["part"] in parts:
                if png not in cache:
                    cache[png] = Image.open(png).convert("RGBA")
                im = cache[png]
                if best is None or im.width > best[0].width:
                    best = (im, parts[v["part"]])
        if not best:
            bad.append(wid); continue
        im, (l, t, r, b) = best
        crop = im.crop((round(l * im.width), round(t * im.height), round(r * im.width), round(b * im.height)))
        box = crop.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        if box:
            crop = crop.crop(box)
        if crop.width > MAX_W:
            crop = crop.resize((MAX_W, max(1, round(crop.height * MAX_W / crop.width))), Image.LANCZOS)
        dst = os.path.join(REPO, "img", wid + ".webp")
        crop.save(dst, "WEBP", quality=QUALITY, method=6)
        sizes.append((os.path.getsize(dst), wid, crop.size))
    total = sum(s for s, _, _ in sizes)
    print("cut %d icons, %d KB total, avg %.1f KB, largest %s" % (len(sizes), total // 1024, total / max(1, len(sizes)) / 1024, max(sizes)[:2] if sizes else None))
    if bad:
        print("no part found:", bad)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "find"
    if cmd == "find":
        cmd_find()
    else:                                                        # extract / cut [weapon ids...]: only those weapons
        {"extract": cmd_extract, "cut": cmd_cut}[cmd](set(sys.argv[2:]) or None)
