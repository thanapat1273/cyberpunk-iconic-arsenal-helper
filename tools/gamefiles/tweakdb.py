"""Read-only reader for Cyberpunk 2077 TweakDB blobs (r6/cache/tweakdb*.bin).

Format follows WolvenKit's TweakDBReader (WolvenKit.RED4/TweakDB/TweakDBReader.cs):

  uint32 magic 0x0BB1DB47
  int32 blobVersion (8), int32 parserVersion (4), uint32 recordsChecksum
  int32 flatsOffset, recordsOffset, queriesOffset, groupTagsOffset
  flats:   int32 nTypes; nTypes x (uint64 FNV1a64(typeName), uint32 nValues,
           uint32 nKeys, uint32 absOffset). At absOffset: uint32 nValues, values,
           uint32 nKeys, nKeys x (uint64 TweakDBID, int32 valueIndex)
  records: int32 n; n x (uint64 TweakDBID, uint32 Murmur3_32(className, 0x5EEDBA5E))
           where className is "gamedata<X>_Record" without prefix/suffix.
  queries: int32 n; n x (uint64 id, uint32 count, count x uint64)
  groupTags: int32 n; n x (uint64 id, uint8)

A TweakDBID is CRC32(name) | len(name) << 32. Names are not stored in the blob;
they come from WolvenKit's tweakdbstr list (embedded resource
WolvenKit.Common.Resources.tweakdbstr.kark, Kraken-compressed; decompressed with
`WolvenKit.CLI oodle decompress`), format: uint32 0x0BB1DB57, int32 version 1,
int32 nRecords, nFlats, nQueries, then length-prefixed strings.

Usage (python -I tweakdb.py ...):
  info                         header and type counts
  record NAME                  print every flat of a record
  refs NAME                    records/fields whose TweakDBID values point at NAME
  iconics                      build data/gamefiles/tweakdb_iconics.json
"""
import json
import os
import re
import struct
import sys
import zlib

import numpy as np

GAME = r"F:\SteamLibrary\steamapps\common\Cyberpunk 2077\r6\cache"
TDB_BASE = os.path.join(GAME, "tweakdb.bin")
TDB_EP1 = os.path.join(GAME, "tweakdb_ep1.bin")
SCRATCH = r"D:\Tools\cp77_extract\tweakdb"
NAMES_BIN = os.path.join(SCRATCH, "tweakdbstr.bin")
RECORD_TYPES_TXT = os.path.join(SCRATCH, "record_types.txt")
LOC_FILES = [
    r"D:\Tools\cp77_extract\base\localization\en-us\onscreens\onscreens.json.json",
    r"D:\Tools\cp77_extract\ep1_lang\ep1\localization\en-us\onscreens\onscreens.json.json",
]
QP_ITEMS = r"D:\Tools\cp77_extract\qp_items.txt"
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEAPONS_JSON = os.path.join(REPO, "weapons.json")
OUT_JSON = os.path.join(REPO, "data", "gamefiles", "tweakdb_iconics.json")

MAGIC = 0x0BB1DB47
NAMES_MAGIC = 0x0BB1DB57
RECORD_SEED = 0x5EEDBA5E


# ---------------------------------------------------------------- hashes

def tdbid(name):
    """TweakDBID of a name: CRC32 | len << 32."""
    b = name.encode("utf-8")
    return (zlib.crc32(b) & 0xFFFFFFFF) | (len(b) << 32)


def fnv1a64(s):
    h = 0xCBF29CE484222325
    for c in s.encode("utf-8"):
        h ^= c
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def murmur3_32(data, seed):
    if isinstance(data, str):
        data = data.encode("utf-8")
    c1, c2 = 0xCC9E2D51, 0x1B873593
    h = seed & 0xFFFFFFFF
    n = len(data) // 4
    for i in range(n):
        k = struct.unpack_from("<I", data, i * 4)[0]
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
        h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF
        h = (h * 5 + 0xE6546B64) & 0xFFFFFFFF
    tail = data[n * 4:]
    k = 0
    if len(tail) >= 3:
        k ^= tail[2] << 16
    if len(tail) >= 2:
        k ^= tail[1] << 8
    if len(tail) >= 1:
        k ^= tail[0]
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
    h ^= len(data)
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0xC2B2AE35) & 0xFFFFFFFF
    h ^= h >> 16
    return h


# ---------------------------------------------------------------- primitives

def read_vlq(buf, pos):
    """WolvenKit ReadVLQInt32: bit7 of first byte = sign, bit6 = more, 6 value bits;
    following bytes: bit7 = more, 7 value bits."""
    b = buf[pos]
    pos += 1
    neg = b & 0x80
    val = b & 0x3F
    if b & 0x40:
        shift = 6
        while True:
            b = buf[pos]
            pos += 1
            val |= (b & 0x7F) << shift
            shift += 7
            if not (b & 0x80):
                break
    return (-val if neg else val), pos


def read_lp_string(buf, pos):
    n, pos = read_vlq(buf, pos)
    if n == 0:
        return "", pos
    if n < 0:
        n = -n
        return bytes(buf[pos:pos + n]).decode("utf-8", "replace"), pos + n
    return bytes(buf[pos:pos + 2 * n]).decode("utf-16-le", "replace"), pos + 2 * n


# element kind -> (struct fmt, size) for fixed-size types; None = string
_SCALAR = {
    "TweakDBID": ("<Q", 8), "raRef:CResource": ("<Q", 8), "gamedataLocKeyWrapper": ("<Q", 8),
    "Float": ("<f", 4), "Bool": ("<B", 1), "Uint8": ("<B", 1), "Uint16": ("<H", 2),
    "Uint32": ("<I", 4), "Uint64": ("<Q", 8), "Int8": ("<b", 1), "Int16": ("<h", 2),
    "Int32": ("<i", 4), "Int64": ("<q", 8), "Color": ("<4B", 4), "EulerAngles": ("<3f", 12),
    "Quaternion": ("<4f", 16), "Vector2": ("<2f", 8), "Vector3": ("<3f", 12),
    "CName": None, "String": None,
}
_NP = {"<Q": "<u8", "<f": "<f4", "<B": "u1", "<H": "<u2", "<I": "<u4", "<b": "i1",
       "<h": "<i2", "<i": "<i4", "<q": "<i8"}
TYPE_BY_HASH = {}
for _t in _SCALAR:
    TYPE_BY_HASH[fnv1a64(_t)] = _t
    TYPE_BY_HASH[fnv1a64("array:" + _t)] = "array:" + _t


def _read_elem(buf, pos, kind):
    spec = _SCALAR[kind]
    if spec is None:
        return read_lp_string(buf, pos)
    fmt, size = spec
    v = struct.unpack_from(fmt, buf, pos)
    return (v[0] if len(v) == 1 else list(v)), pos + size


# ---------------------------------------------------------------- names

class Names:
    """Hash -> name lookup built from WolvenKit's tweakdbstr list plus extras."""

    def __init__(self, path=NAMES_BIN):
        self.map = {}
        self.records = []
        self.flats = []
        self.queries = []
        if os.path.exists(path):
            self._load(path)

    def _load(self, path):
        buf = open(path, "rb").read()
        magic, ver, nr, nf, nq = struct.unpack_from("<Ii3i", buf, 0)
        if magic != NAMES_MAGIC or ver != 1:
            raise ValueError("not a tweakdbstr list")
        pos = 20
        out = []
        for n in (nr, nf, nq):
            lst = []
            for _ in range(n):
                s, pos = read_lp_string(buf, pos)
                lst.append(s)
            out.append(lst)
        self.records, self.flats, self.queries = out
        for lst in out:
            for s in lst:
                self.map[tdbid(s)] = s

    def add(self, name):
        self.map.setdefault(tdbid(name), name)

    def get(self, h, default=None):
        return self.map.get(int(h), default)

    def fmt(self, h):
        h = int(h)
        n = self.map.get(h)
        return n if n is not None else "<0x%010X>" % h


# ---------------------------------------------------------------- database

class TweakDB:
    def __init__(self, path, record_types=RECORD_TYPES_TXT):
        self.path = path
        buf = open(path, "rb").read()
        self.buf = buf
        magic = struct.unpack_from("<I", buf, 0)[0]
        if magic != MAGIC:
            raise ValueError("bad magic %08X" % magic)
        (self.blob_version, self.parser_version, self.checksum, self.flats_offset,
         self.records_offset, self.queries_offset, self.group_tags_offset) = struct.unpack_from("<2iI4i", buf, 4)
        self.rtype_names = {}
        if record_types and os.path.exists(record_types):
            for line in open(record_types, encoding="utf-8"):
                cls = line.strip()
                m = re.match(r"gamedata(.*)_Record$", cls)
                if m:
                    self.rtype_names[murmur3_32(m.group(1), RECORD_SEED)] = cls
        self._read_flats()
        self._read_records()
        self._read_queries()
        self._read_group_tags()

    # -- flats
    def _read_flats(self):
        buf = self.buf
        pos = self.flats_offset
        ntypes = struct.unpack_from("<i", buf, pos)[0]
        pos += 4
        infos = [struct.unpack_from("<QIII", buf, pos + i * 20) for i in range(ntypes)]
        self.types = []  # list of dict(name, values, keys, vidx)
        all_keys, all_t, all_v = [], [], []
        for ti, (th, nval, nkey, off) in enumerate(infos):
            tname = TYPE_BY_HASH.get(th)
            if tname is None:
                raise ValueError("unknown flat type hash %d" % th)
            p = off
            n = struct.unpack_from("<I", buf, p)[0]
            p += 4
            # for array types the header's value count differs from the stored one;
            # WolvenKit trusts the stored count, and so do we
            assert n == nval or tname.startswith("array:"), (tname, n, nval)
            is_arr = tname.startswith("array:")
            kind = tname[6:] if is_arr else tname
            spec = _SCALAR[kind]
            if not is_arr and spec is not None and spec[0] in _NP:
                values = np.frombuffer(buf, dtype=_NP[spec[0]], count=n, offset=p).tolist()
                p += n * spec[1]
            else:
                values = []
                for _ in range(n):
                    if is_arr:
                        cnt, p = read_vlq(buf, p)
                        if spec is not None and spec[0] in _NP:
                            arr = np.frombuffer(buf, dtype=_NP[spec[0]], count=cnt, offset=p).tolist()
                            p += cnt * spec[1]
                        else:
                            arr = []
                            for _ in range(cnt):
                                v, p = _read_elem(buf, p, kind)
                                arr.append(v)
                        values.append(arr)
                    else:
                        v, p = _read_elem(buf, p, kind)
                        values.append(v)
            k = struct.unpack_from("<I", buf, p)[0]
            p += 4
            assert k == nkey, (tname, k, nkey)
            kv = np.frombuffer(buf, dtype=np.dtype([("id", "<u8"), ("i", "<i4")]), count=k, offset=p)
            p += k * 12
            self.types.append({"name": tname, "values": values, "keys": kv["id"].copy(), "vidx": kv["i"].copy(), "end": p})
            all_keys.append(kv["id"])
            all_t.append(np.full(k, ti, dtype=np.int32))
            all_v.append(kv["i"])
        keys = np.concatenate(all_keys)
        order = np.argsort(keys, kind="stable")
        self.flat_keys = keys[order]
        self.flat_t = np.concatenate(all_t)[order]
        self.flat_v = np.concatenate(all_v)[order]

    def flat(self, key, default=None):
        """Value of a flat by name or TweakDBID; returns (typeName, value) or default."""
        h = tdbid(key) if isinstance(key, str) else int(key)
        i = int(np.searchsorted(self.flat_keys, np.uint64(h)))
        if i < len(self.flat_keys) and int(self.flat_keys[i]) == h:
            t = self.types[int(self.flat_t[i])]
            return t["name"], t["values"][int(self.flat_v[i])]
        return default

    def value(self, key, default=None):
        r = self.flat(key)
        return default if r is None else r[1]

    # -- records
    def _read_records(self):
        buf = self.buf
        pos = self.records_offset
        n = struct.unpack_from("<i", buf, pos)[0]
        rv = np.frombuffer(buf, dtype=np.dtype([("id", "<u8"), ("t", "<u4")]), count=n, offset=pos + 4)
        self.records = dict(zip(rv["id"].tolist(), rv["t"].tolist()))

    def record_type(self, key):
        h = tdbid(key) if isinstance(key, str) else int(key)
        t = self.records.get(h)
        if t is None:
            return None
        return self.rtype_names.get(t, "<type 0x%08X>" % t)

    def _read_queries(self):
        buf = self.buf
        pos = self.queries_offset
        n = struct.unpack_from("<i", buf, pos)[0]
        pos += 4
        self.queries = {}
        for _ in range(n):
            qid, cnt = struct.unpack_from("<QI", buf, pos)
            pos += 12
            self.queries[qid] = np.frombuffer(buf, dtype="<u8", count=cnt, offset=pos).tolist()
            pos += 8 * cnt

    def _read_group_tags(self):
        buf = self.buf
        pos = self.group_tags_offset
        n = struct.unpack_from("<i", buf, pos)[0]
        rv = np.frombuffer(buf, dtype=np.dtype([("id", "<u8"), ("b", "u1")]), count=n, offset=pos + 4)
        self.group_tags = dict(zip(rv["id"].tolist(), rv["b"].tolist()))

    # -- references
    def build_ref_index(self):
        """value TweakDBID -> list of flat keys (ids) whose TweakDBID / array:TweakDBID value contains it."""
        idx = {}
        for t in self.types:
            if t["name"] not in ("TweakDBID", "array:TweakDBID"):
                continue
            vals = t["values"]
            arr = t["name"] == "array:TweakDBID"
            for k, vi in zip(t["keys"].tolist(), t["vidx"].tolist()):
                v = vals[vi]
                if arr:
                    for x in v:
                        if x:
                            idx.setdefault(x, []).append(k)
                elif v:
                    idx.setdefault(v, []).append(k)
        self.ref_index = idx
        return idx


# ---------------------------------------------------------------- helpers for the CLI

class Ctx:
    """A database plus names, with record/flat helpers that work by name."""

    def __init__(self, path=TDB_EP1, names=None):
        self.db = TweakDB(path)
        self.names = names if names is not None else Names()
        self._flat_names_by_record = None

    def flats_of(self, record):
        """{field: (type, value)} for every known flat name 'record.field'."""
        if self._flat_names_by_record is None:
            by = {}
            for s in self.names.flats:
                r, _, f = s.rpartition(".")
                by.setdefault(r, []).append(f)
            self._flat_names_by_record = by
        out = {}
        for f in self._flat_names_by_record.get(record, []):
            v = self.db.flat(record + "." + f)
            if v is not None:
                out[f] = v
        return out

    def show(self, v):
        t, val = v
        if t == "TweakDBID":
            return self.names.fmt(val) if val else None
        if t == "array:TweakDBID":
            return [self.names.fmt(x) for x in val]
        return val


def load_loc():
    loc = {}
    for p in LOC_FILES:
        if not os.path.exists(p):
            continue
        d = json.load(open(p, encoding="utf-8"))
        stack = [d]
        while stack:  # find the entries list anywhere in the CR2W json
            x = stack.pop()
            if isinstance(x, dict):
                if "primaryKey" in x and ("femaleVariant" in x or "maleVariant" in x):
                    pk = int(x["primaryKey"])
                    txt = x.get("femaleVariant") or x.get("maleVariant") or ""
                    loc[pk] = txt
                    sk = x.get("secondaryKey")
                    if sk:
                        loc.setdefault(("sk", fnv1a64(sk)), txt)
                    continue
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
    return loc


def loc_text(loc, key):
    if not key:
        return None
    return loc.get(int(key)) or loc.get(("sk", int(key)))


def cmd_info(ctx):
    db = ctx.db
    print(db.path, "blob", db.blob_version, "parser", db.parser_version)
    print("records", len(db.records), "flats", len(db.flat_keys), "queries", len(db.queries), "groupTags", len(db.group_tags))
    for t in db.types:
        print("  %-26s values %7d keys %7d" % (t["name"], len(t["values"]), len(t["keys"])))
    known = sum(1 for r in db.records if r in ctx.names.map)
    print("record names resolved: %d / %d" % (known, len(db.records)))
    kn = int(np.isin(db.flat_keys, np.array(list(ctx.names.map.keys()), dtype=np.uint64)).sum())
    print("flat names resolved: %d / %d" % (kn, len(db.flat_keys)))
    from collections import Counter
    c = Counter(db.rtype_names.get(t, "<0x%08X>" % t) for t in db.records.values())
    unk = sum(v for k, v in c.items() if k.startswith("<"))
    print("record types unresolved:", unk)


def cmd_record(ctx, name):
    print(name, ctx.db.record_type(name))
    for f, v in sorted(ctx.flats_of(name).items()):
        print("  %-28s %-22s %s" % (f, v[0], ctx.show(v)))


def cmd_refs(ctx, name):
    idx = ctx.db.build_ref_index()
    for k in idx.get(tdbid(name), []):
        fn = ctx.names.fmt(k)
        rec = fn.rpartition(".")[0]
        print("  %-70s %s" % (fn, ctx.db.record_type(rec)))


# ---------------------------------------------------------------- iconics report

QUALITY_PREFIX = re.compile(r"^Items\.(Common|Uncommon|Rare|Epic|Legendary)_")
NPC_BUILD = re.compile(r"^Items\.(Weak|Avg|Normal|Hard|VHard)_\d+_")
BASE_FROM_INLINE = re.compile(r"^(Items\.Base_[A-Za-z0-9_]+?)_inline\d+$")
MAX_UP = 4      # levels followed above a direct reference
FANOUT = 25     # referencers kept per node


def short_type(t):
    return (t or "?").replace("gamedata", "").replace("_Record", "")


def classify(name, rtype):
    t = short_type(rtype)
    if name.startswith("ProgressionBuilds.") or name.startswith("Craftbooks.allRecipes") or name.startswith("TEST."):
        return "debug"
    if t in ("Character", "SubCharacter", "WeightedCharacter"):
        return "character"
    if t.startswith("Vendor") or name.startswith("Vendors."):
        return "vendor"
    if t.startswith("Reward") or name.startswith("QuestRewards.") or name.startswith("Rewards."):
        return "quest_reward"
    if t in ("LootTable", "PersistentLootTable", "ControlledLootTable", "LootItem", "LootTableElement"):
        return "loot"
    if t in ("ItemRecipe", "CraftingResult", "Craftable", "RecipeItem", "CraftingPackage"):
        return "crafting"
    if t in ("NPCEquipmentItem", "NPCEquipmentGroup", "NPCEquipmentItemPool", "NPCEquipmentItemsPoolEntry", "InventoryItem", "InventoryItemSet",
             "AISubActionForceEquip", "AIAction"):
        return "npc_equipment"
    return "other"


class IconicReport:
    def __init__(self, ctx):
        self.ctx = ctx
        self.db = ctx.db
        self.N = ctx.names
        self.idx = self.db.build_ref_index()
        self.loc = load_loc()
        self._refcache = {}

    def text(self, rec, field="displayName"):
        f = self.db.flat(rec + "." + field)
        if f and f[0] == "gamedataLocKeyWrapper" and f[1]:
            return loc_text(self.loc, f[1])
        return None

    def referrers(self, name):
        if name in self._refcache:
            return self._refcache[name]
        out, seen = [], set()
        for k in self.idx.get(tdbid(name), []):
            fn = self.N.get(k)
            if fn is None:
                rec, fld = "<flat 0x%010X>" % k, None
            else:
                rec, _, fld = fn.rpartition(".")
            if (rec, fld) not in seen:
                seen.add((rec, fld))
                out.append((rec, fld))
        out.sort()
        self._refcache[name] = out
        return out

    def node(self, rec, fld, depth, trail, paths, path):
        rtype = self.db.record_type(rec)
        d = {"record": rec, "field": fld, "type": rtype}
        en = self.text(rec) if rtype else None
        full = self.text(rec, "fullDisplayName") if rtype else None
        if en:
            d["en"] = en
        if full and full != en:
            d["en_full"] = full
            en = full
        here = path + ["%s.%s [%s]%s" % (rec, fld, short_type(rtype), (" \"%s\"" % en) if en else "")]
        ups = [] if depth >= MAX_UP else [(r, f) for r, f in self.referrers(rec) if r not in trail]
        if ups:
            d["referenced_by"] = [self.node(r, f, depth + 1, trail | {rec}, paths, here) for r, f in ups[:FANOUT]]
            if len(ups) > FANOUT:
                d["more_referencers"] = len(ups) - FANOUT
                paths.append(here + ["... +%d more" % (len(ups) - FANOUT)])
        else:
            if depth < MAX_UP:
                d["no_tweakdb_referencer"] = True
            paths.append(here)
        return d

    def refs_tree(self, name):
        paths = []
        tree = [self.node(r, f, 0, {name}, paths, []) for r, f in self.referrers(name)]
        return tree, paths

    @staticmethod
    def path_kinds(paths, db):
        kinds = set()
        for p in paths:
            for step in p:
                m = re.match(r"^(\S+?)\.[^.\s]* \[([^\]]*)\]", step)
                if m:
                    kinds.add(classify(m.group(1), "gamedata%s_Record" % m.group(2)))
        return sorted(kinds)

    def base_weapon(self, name):
        for fld in ("price", "slotPartList", "statModifierGroups"):
            f = self.db.flat(name + "." + fld)
            if not f:
                continue
            vals = f[1] if isinstance(f[1], list) else [f[1]]
            for v in vals:
                n = self.N.get(v) if v else None
                if not n:
                    continue
                m = BASE_FROM_INLINE.match(n)
                if m and tdbid(m.group(1)) in self.db.records:
                    return m.group(1)
        return None

    def recipes_of(self, name):
        out = []
        for rec, fld in self.referrers(name):
            t = short_type(self.db.record_type(rec))
            if t == "CraftingResult" and fld == "item":
                for r2, f2 in self.referrers(rec):
                    if short_type(self.db.record_type(r2)) == "ItemRecipe" and f2 == "craftingResult":
                        out.append(r2)
            elif t == "ItemRecipe" and fld == "hideOnItemsAdded":
                out.append(rec)
        return sorted(set(out))


def load_qp_items():
    c = {}
    if os.path.exists(QP_ITEMS):
        for line in open(QP_ITEMS, encoding="utf-8", errors="replace"):
            m = re.match(r'\s*(\d+)\s+"([^"]+)"', line)
            if m:
                c[m.group(2)] = int(m.group(1))
    return c


def norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower().replace("’", "'"))


def cmd_iconics(ctx, out_path=OUT_JSON):
    rep = IconicReport(ctx)
    db, N = ctx.db, ctx.names
    qp = load_qp_items()
    for n in qp:
        N.add(n)
    base_ids = set(TweakDB(TDB_BASE).records.keys()) if os.path.exists(TDB_BASE) else set()

    iconic = []
    for rid in db.records:
        name = N.get(rid)
        if name is None:
            continue
        f = db.flat(name + ".tags")
        tagged = bool(f and f[0] == "array:CName" and "IconicWeapon" in f[1])
        sm = db.value(name + ".statModifiers") or []
        iq = tdbid("Quality.IconicItem") in sm if isinstance(sm, list) else False
        if tagged or (iq and short_type(db.record_type(name)) == "WeaponItem"):
            iconic.append((name, tagged, iq))
    iconic.sort()

    records = []
    for name, tagged, iq in iconic:
        dn = db.value(name + ".displayName")
        base = rep.base_weapon(name)
        if NPC_BUILD.match(name):
            kind = "npc_build_loadout"
        elif name.startswith("TEST."):
            kind = "test"
        elif QUALITY_PREFIX.match(name):
            kind = "quality_tier_variant"
        else:
            kind = "item"
        tree, paths = rep.refs_tree(name)
        e = {
            "record": name,
            "id": "0x%010X" % tdbid(name),
            "type": db.record_type(name),
            "kind": kind,
            "displayName": {"lockey": dn, "en": loc_text(rep.loc, dn)},
            "description_en": rep.text(name, "localizedDescription"),
            "tags_iconicweapon": tagged,
            "stat_iconic_quality": iq,
            "quality": N.fmt(db.value(name + ".quality")) if db.value(name + ".quality") else None,
            "itemType": N.fmt(db.value(name + ".itemType")) if db.value(name + ".itemType") else None,
            "base_weapon": {"record": base, "en": rep.text(base) if base else None},
            "friendlyName": db.value(name + ".friendlyName"),
            "in_base_tweakdb": tdbid(name) in base_ids,
            "quest_script_refs": qp.get(name, 0),
            "recipes": [],
            "referenced_by": tree,
            "paths": [" <- ".join(p) for p in paths],
        }
        for r in rep.recipes_of(name):
            rtree, rpaths = rep.refs_tree(r)
            e["recipes"].append({
                "record": r,
                "id": "0x%010X" % tdbid(r),
                "type": db.record_type(r),
                "en": rep.text(r),
                "quality": N.fmt(db.value(r + ".quality")) if db.value(r + ".quality") else None,
                "in_base_tweakdb": tdbid(r) in base_ids,
                "quest_script_refs": qp.get(r, 0),
                "referenced_by": rtree,
                "paths": [" <- ".join(p) for p in rpaths],
                "source_kinds": rep.path_kinds(rpaths, db),
            })
        # recipe records named after the item that do not link to it (e.g. empty craftingResult)
        stub = "Items.Recipe_" + name[len("Items."):]
        linked = {r["record"] for r in e["recipes"]}
        e["unlinked_recipe_records"] = [
            {"record": r, "craftingResult": N.fmt(db.value(r + ".craftingResult")) if db.value(r + ".craftingResult") else None,
             "referencers": [x[0] + "." + str(x[1]) for x in rep.referrers(r)]}
            for r in (stub,) if r not in linked and tdbid(r) in db.records]
        e["source_kinds"] = rep.path_kinds(paths, db)
        records.append(e)

    # ---- our weapons -> records
    wj = json.load(open(WEAPONS_JSON, encoding="utf-8"))
    weapons = wj["weapons"] if isinstance(wj, dict) else wj
    by_exact, by_norm = {}, {}
    for e in records:
        en = e["displayName"]["en"]
        if en:
            by_exact.setdefault(en, []).append(e["record"])
            by_norm.setdefault(norm(en), []).append(e["record"])
    mapping, unmatched = [], []
    used = set()
    for w in weapons:
        nm = w.get("name")
        recs, how = by_exact.get(nm), "exact"
        if not recs:
            recs, how = by_norm.get(norm(nm)), "case_insensitive"
        if not recs:
            unmatched.append({"id": w.get("id"), "name": nm})
            mapping.append({"id": w.get("id"), "name": nm, "match": None, "records": []})
            continue
        en = next(e["displayName"]["en"] for e in records if e["record"] == recs[0])
        used.add(norm(en))
        prim = [r for r in recs if not NPC_BUILD.match(r) and not QUALITY_PREFIX.match(r)]
        mapping.append({"id": w.get("id"), "name": nm, "match": how, "game_name": en,
                        "primary_records": prim, "records": recs})
    not_ours = {}
    for e in records:
        en = e["displayName"]["en"]
        if norm(en) not in used:
            not_ours.setdefault(en or "<no name>", []).append(e["record"])

    out = {
        "source": {
            "tweakdb": TDB_EP1,
            "tweakdb_base": TDB_BASE,
            "reader": "tools/gamefiles/tweakdb.py (format per WolvenKit TweakDBReader.cs)",
            "names": "WolvenKit.Common.dll embedded tweakdbstr.kark (WolvenKit %s)" % "10.0.0-beta.2-nightly.2026-11-07",
            "localization": LOC_FILES,
            "selection": "records with tag IconicWeapon, or WeaponItem records with Quality.IconicItem in statModifiers",
            "reference_search": "every TweakDBID / array:TweakDBID flat whose value is the item or recipe; followed up to %d further levels, %d referencers per node" % (MAX_UP, FANOUT),
            "kinds": {"item": "player item / preset", "quality_tier_variant": "Common_/Uncommon_/Rare_/Epic_/Legendary_ copies (what tiered crafting specs and spec loot tables use)",
                      "npc_build_loadout": "ProgressionBuilds NPC/test loadout copies", "test": "test record"},
        },
        "summary": {
            "records": len(records),
            "by_kind": {k: sum(1 for e in records if e["kind"] == k) for k in sorted(set(e["kind"] for e in records))},
            "distinct_names": len(set(e["displayName"]["en"] for e in records)),
            "ep1_only_records": sum(1 for e in records if not e["in_base_tweakdb"]),
            "with_recipes": sum(1 for e in records if e["recipes"]),
            "our_weapons": len(weapons),
            "our_matched": len(weapons) - len(unmatched),
        },
        "our_weapons": {"mapping": mapping, "unmatched": unmatched, "iconic_names_not_in_our_list": not_ours},
        "records": records,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("wrote", out_path)
    print(json.dumps(out["summary"], indent=1))
    print("unmatched:", [u["name"] for u in unmatched])
    print("not ours:", sorted(not_ours))
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(0)
    cmd = args[0]
    path = TDB_BASE if "--base" in args else TDB_EP1
    args = [a for a in args if a != "--base"]
    ctx = Ctx(path)
    if cmd == "iconics":
        cmd_iconics(ctx)
    elif cmd == "info":
        cmd_info(ctx)
    elif cmd == "record":
        for n in args[1:]:
            cmd_record(ctx, n)
    elif cmd == "refs":
        for n in args[1:]:
            print(n)
            cmd_refs(ctx, n)
    else:
        print(__doc__)
