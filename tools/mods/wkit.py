"""WolvenKit helpers for reading a mod's .archive files (read-only on the game folder).

A mod archive is unbundled into a work folder outside the game and the repo
(D:/Tools/cp77_extract/mods/<mod key>/<archive name>/), its CR2W files are converted to JSON,
and the textures its icon atlases name are exported as PNG. Mod files are untrusted data: nothing
from them is executed, and the scripts that read them run with `python -I` from the repo.

Needs the WolvenKit 10 nightly CLI + the portable .NET 10 runtime (same as tools/gamefiles/sector_index.py).
"""
import json
import os
import re
import subprocess
import sys

WK = r"D:\Tools\WolvenKit-10.0.0-beta.2-nightly.2026-11-07\WolvenKit.CLI.exe"
DOTNET = r"D:\Tools\dotnet-10.0.14"
WORK = r"D:\Tools\cp77_extract\mods"

# what the scanner reads from an archive: texts, icon atlases, placed sectors, factories
TEXT_KINDS = r"\.(json|inkatlas|streamingsector|streamingblock|csv)$"


def wk(*args, check=True):
    env = dict(os.environ, DOTNET_ROOT=DOTNET, DOTNET_MULTILEVEL_LOOKUP="0")
    r = subprocess.run([WK, *args, "-v", "Minimal"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode and check:
        sys.exit("WolvenKit %s failed:\n%s" % (args[0], (r.stdout + r.stderr)[-3000:]))
    return r.stdout


def list_archive(archive):
    """every resource path in an archive (WolvenKit resolves the names a packed mod carries)"""
    return sorted(l.strip().replace("/", "\\").lower() for l in wk("archive", archive, "-l").splitlines()
                  if l.strip() and not l.lstrip().startswith("["))


def extract(archive, out_dir, regex=TEXT_KINDS):
    """unbundle the files matching regex and convert them to JSON (<file>.json next to each)"""
    os.makedirs(out_dir, exist_ok=True)
    wk("extract", archive, "-o", out_dir, "-r", regex)
    wk("convert", "s", out_dir, check=False)       # a file WolvenKit can't convert stays raw; the scan says so
    return out_dir


def export_textures(archive, out_dir, textures):
    """the given .xbm paths as PNG"""
    if not textures:
        return
    rx = "|".join(re.escape(t) for t in sorted(textures))
    wk("uncook", archive, "-o", out_dir, "-r", "^(%s)$" % rx, "--uext", "png")


def find_file(root, rel):
    """a resource path inside an extract folder, whatever its letter case"""
    rel = rel.replace("/", "\\").lower()
    p = os.path.join(root, rel)
    if os.path.exists(p):
        return p
    cur = root
    for seg in rel.split("\\"):
        try:
            hit = next(n for n in os.listdir(cur) if n.lower() == seg)
        except (StopIteration, OSError):
            return None
        cur = os.path.join(cur, hit)
    return cur


def load_json(root, rel):
    """the converted JSON of a resource (root chunk), or None"""
    p = find_file(root, rel + ".json")
    if not p:
        return None
    try:
        return json.load(open(p, encoding="utf-8"))["Data"]["RootChunk"]
    except (ValueError, KeyError):
        return None
