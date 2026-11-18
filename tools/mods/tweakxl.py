"""TweakXL tweak files (r6/tweaks/**/*.yaml), read with where every record is defined.

TweakXL applies the files in path order on top of the game's TweakDB. A top-level key is a record
(`Items.SJ_Dice:`), its body a mapping of fields. `$base` clones another record (the game's or the
mod's), `$type` makes a new one. A list item tagged !append / !append-once / !prepend / !remove
changes the inherited list instead of replacing it. The same record can be patched again later
(Extra Iconics' zzz_mods.yaml changes blueprints of records its other files made).

This reader keeps, for every definition, the file and the line span, so each fact the scanner
writes down can say where it comes from. Nothing in a tweak file is executed.
"""
import collections
import re
import zlib

import yaml

OPS = ("!append", "!append-once", "!append-from", "!prepend", "!prepend-once", "!prepend-from", "!remove", "!merge")


class Op:
    """a tagged list item or value: !append X -> Op("append", X)"""
    __slots__ = ("op", "value")

    def __init__(self, op, value):
        self.op, self.value = op, value

    def __repr__(self):
        return "Op(%s, %r)" % (self.op, self.value)


class Map(dict):
    """a YAML mapping with its line span (1-based, inclusive)"""
    line = 0
    end = 0


class _Loader(yaml.SafeLoader):
    """YAML as TweakXL's parser reads it: only true/false are booleans (PyYAML would turn the visual tag `Off`
    into False), and nothing is a date"""


_Loader.yaml_implicit_resolvers = {k: [(t, r) for t, r in v if t not in ("tag:yaml.org,2002:bool", "tag:yaml.org,2002:timestamp")]
                                   for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))


def tdbid(name):
    """TweakDBID of a record name: CRC32 | length << 32"""
    return (zlib.crc32(name.encode("utf-8")) & 0xFFFFFFFF) | (len(name) << 32)


def tdb_hex(name):
    """the 5 bytes a save stores an item id in (CRC32 little-endian, then the length), as hex"""
    return ((zlib.crc32(name.encode("utf-8")) & 0xFFFFFFFF).to_bytes(4, "little") + bytes([len(name) & 0xFF])).hex()


def _scalar(node, loader):
    if node.tag.startswith("tag:yaml.org"):
        return loader.construct_object(node, deep=True)
    if node.style in ("'", '"'):
        return node.value
    tag = loader.resolve(yaml.ScalarNode, node.value, (True, False))
    return loader.construct_object(yaml.ScalarNode(tag, node.value, node.start_mark, node.end_mark, node.style), deep=True)


def _conv(node, loader):
    op = node.tag[1:] if node.tag in OPS else None
    if isinstance(node, yaml.MappingNode):
        val = Map()
        val.line, val.end = node.start_mark.line + 1, max(node.start_mark.line + 1, node.end_mark.line)
        for k, v in node.value:
            val[str(_scalar(k, loader)) if isinstance(k, yaml.ScalarNode) else str(k)] = _conv(v, loader)
    elif isinstance(node, yaml.SequenceNode):
        val = [_conv(v, loader) for v in node.value]
    else:
        val = _scalar(node, loader)
    return Op(op, val) if op else val


def load_file(path):
    """[(record name, body, first line, last line)] in file order; body is a Map, or a plain value for
    a one-line patch. Raises yaml.YAMLError on a file PyYAML can't read."""
    text = open(path, encoding="utf-8-sig", errors="replace").read()
    loader = _Loader(text)
    try:
        root = loader.get_single_node()
        out = []
        if root is None or not isinstance(root, yaml.MappingNode):
            return out
        for k, v in root.value:
            name = str(_scalar(k, loader))
            first = k.start_mark.line + 1
            last = max(first, v.end_mark.line if v.end_mark.column == 0 else v.end_mark.line + 1)
            out.append((name, _conv(v, loader), first, last))
        return out
    finally:
        loader.dispose()


def unwrap(v):
    """the value without its op tag"""
    return v.value if isinstance(v, Op) else v


def plain(v):
    """a parsed value as plain JSON-able data (ops become {"$op": ...})"""
    if isinstance(v, Op):
        return {"$op": v.op, "value": plain(v.value)}
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, list):
        return [plain(x) for x in v]
    return v


class Tweaks:
    """every record definition of a set of tweak files, in load order"""

    def __init__(self):
        self.defs = collections.OrderedDict()      # record -> [{"file", "line", "end", "body"}]
        self.errors = []                           # (file, message) for files that could not be read
        self.files = []

    def add_file(self, path, rel):
        self.files.append(rel)
        try:
            rows = load_file(path)
        except yaml.YAMLError as e:
            self.errors.append((rel, str(e).replace("\n", " ")[:300]))
            return
        for name, body, first, last in rows:
            self.defs.setdefault(name, []).append({"file": rel, "line": first, "end": last, "body": body})

    def has(self, name):
        return name in self.defs

    def base_of(self, name):
        for d in self.defs.get(name, []):
            b = d["body"].get("$base") if isinstance(d["body"], dict) else None
            if b:
                return str(b)
        return None

    def own(self, name, field):
        """[(definition, value)] for each definition of the record that sets the field itself"""
        return [(d, d["body"][field]) for d in self.defs.get(name, []) if isinstance(d["body"], dict) and field in d["body"]]

    def chain(self, name):
        """the record and the records it is cloned from, nearest first; ends with the first one this set of
        files doesn't define (the game's, or another mod's)"""
        out, seen = [], set()
        while name and name not in seen:
            seen.add(name)
            out.append(name)
            if name not in self.defs:
                break
            name = self.base_of(name)
        return out

    def resolve(self, name, field, vanilla):
        """the field's value after the game's record, the clone chain and every patch are applied.
        vanilla(record, field) gives the game's own value (None if the game has no such record/field).
        Lists are resolved item by item; a mapping or a scalar replaces what was inherited."""
        chain = self.chain(name)
        val = None
        for rec in reversed(chain):
            v = vanilla(rec, field)
            if v is not None and rec not in self.defs:
                val = v
            elif v is not None and val is None:
                val = v                                # a patched game record: its own value first
            for d, x in self.own(rec, field):
                val = self._apply(val, x)
        return val

    @staticmethod
    def _apply(cur, x):
        if isinstance(x, list):
            if not any(isinstance(i, Op) for i in x):
                return [unwrap(i) for i in x]
            out = list(cur) if isinstance(cur, list) else []
            for i in x:
                if not isinstance(i, Op):
                    out.append(i)
                elif i.op == "remove":
                    out = [o for o in out if o != i.value]
                elif i.op in ("append-once", "prepend-once"):
                    if i.value not in out:
                        out.insert(0, i.value) if i.op.startswith("prepend") else out.append(i.value)
                elif i.op.startswith("prepend"):
                    out.insert(0, i.value)
                else:                                  # append, append-from, merge
                    out.append(i.value)
            return out
        return unwrap(x)

    def refs_in(self, body, names):
        """the record names of `names` that a body mentions anywhere (any depth)"""
        hit = set()
        stack = [body]
        while stack:
            x = stack.pop()
            if isinstance(x, Op):
                stack.append(x.value)
            elif isinstance(x, dict):
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, str) and x in names:
                hit.add(x)
        return hit
