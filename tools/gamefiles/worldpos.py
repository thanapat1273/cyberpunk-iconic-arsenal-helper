"""Resolve world positions from the sector index built by sector_index.py.

    from worldpos import World
    w = World()                      # loads D:\\Tools\\cp77_extract\\world\\index (or WORLD_INDEX env / argument)
    w.ref("#ma_wbr_jpn_20_tr_map")   # -> [(x, y, z, how, detail), ...]  full ref, then tail, then community
    w.character("Character.ma_hey_spr_11_outpost_miniboss")  # community spawn spots of a character record
    w.tdb("LootTables.mq007_loot_skippy")                     # placed nodes that hold this TweakDB id

Positions are CET world metres (x east, y north, z up). See sector_index.py for the index formats.
"""
import json
import os
from collections import defaultdict

DEF = os.environ.get("WORLD_INDEX", r"D:\Tools\cp77_extract\world\index")


class World:
    def __init__(self, index=DEF, load_ids=True):
        self.index = index
        self.by_ref, self.by_tail = defaultdict(list), defaultdict(list)
        with open(os.path.join(index, "refs.jsonl"), encoding="utf-8") as f:
            for line in f:
                o = json.loads(line)
                p = (o["x"], o["y"], o["z"], o.get("nodeType") or "", o.get("debugName") or "", o.get("sector") or "")
                self.by_ref[o["ref"]].append(p)
                if o.get("tail"):
                    self.by_tail[o["tail"]].append(p)
        self.comm_key, self.char = defaultdict(list), defaultdict(list)
        with open(os.path.join(index, "communities.jsonl"), encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                spots = [(s[0], s[1], s[2], "spot", s[3] if len(s) > 3 else "", ph.get("phase") or "")
                         for e in c.get("entries") or [] for ph in e.get("phases") or [] for s in ph.get("spots") or []]
                if not spots and c.get("x") is not None:
                    spots = [(c["x"], c["y"], c["z"], "community area", c.get("name") or "", "")]
                for k in (c.get("ref"), c.get("tail"), c.get("set"), "#" + c["name"] if c.get("name") else None):
                    if k:
                        self.comm_key[k].extend(spots)
                for e in c.get("entries") or []:
                    if e.get("rec"):
                        for ph in e.get("phases") or []:
                            for s in ph.get("spots") or []:
                                self.char[e["rec"]].append((s[0], s[1], s[2], c.get("set") or c.get("tail") or c.get("name") or "",
                                                            e.get("name") or "", ph.get("phase") or ""))
        self.ids = defaultdict(list)
        if load_ids:
            with open(os.path.join(index, "ids.jsonl"), encoding="utf-8") as f:
                for line in f:
                    o = json.loads(line)
                    if o.get("nodeType", "").startswith("worldCommunityRegistryNode"):
                        continue                  # communities are handled above
                    for i in o.get("ids") or []:
                        for k, p in enumerate(o.get("pos") or []):
                            refs = o.get("refs") or []
                            self.ids[i].append((p[0], p[1], p[2], o.get("nodeType") or "", o.get("debugName") or "",
                                                o.get("tpl") or "", (o.get("f") or {}), refs[k] if k < len(refs) else (refs[0] if refs else "")))

    def ref(self, ref):
        """[(x, y, z, how, detail)] for a NodeRef: exact full ref, else tail, else a community name."""
        if not ref or ref == "0":
            return []
        if ref in self.by_ref:
            return [(p[0], p[1], p[2], "ref", p[4]) for p in self.by_ref[ref]]
        tail = ref.rsplit("/", 1)[-1]
        if tail in self.by_tail:
            return [(p[0], p[1], p[2], "tail", p[4]) for p in self.by_tail[tail]]
        for k in (ref, tail):
            if k in self.comm_key:
                return [(p[0], p[1], p[2], "community", p[4] + (" @" + p[5] if p[5] else "")) for p in self.comm_key[k]]
        return []

    def character(self, rec):
        """Community spawn spots of a character record: [(x, y, z, community, entry, phase)]."""
        return self.char.get(rec, [])

    def siblings(self, ref):
        """Positions of the other nodes in the same prefab (the ref's parent path), from refs.jsonl"""
        if not hasattr(self, "by_parent"):
            self.by_parent = defaultdict(list)
            for r, ps in self.by_ref.items():
                for p in ps:
                    self.by_parent[r.rsplit("/", 1)[0]].append((r, p[0], p[1], p[2]))
        return [(x, y, z) for r, x, y, z in self.by_parent.get((ref or "").rsplit("/", 1)[0], []) if r != ref]

    def checked(self, x, y, z, ref, limit=300.0):
        """A node's position, checked against its prefab siblings: where the sector index paired a node with another
        row's spot (mq301_paco_gun_token in ep1/exterior_-12_8_0_1, all 11 nodes on one point in Little China while
        its prefab's other nodes sit in Dogtown), the siblings' median. Returns (x, y, z, moved)"""
        sib = self.siblings(ref) if ref else []
        if len(sib) < 2:
            return x, y, z, False
        c, _ = centre(sib)
        if ((x - c[0]) ** 2 + (y - c[1]) ** 2) ** 0.5 > limit:
            return c[0], c[1], c[2], True
        return x, y, z, False

    def tpl_nodes(self, tpl):
        """Placed nodes of an entity template: [(x, y, z, nodeType, debugName, template, {}, world path)]. Read from
        templates.jsonl on first use (template_items.py says which templates hold which items)"""
        if not hasattr(self, "by_tpl"):
            self.by_tpl = defaultdict(list)
            with open(os.path.join(self.index, "templates.jsonl"), encoding="utf-8") as f:
                for line in f:
                    o = json.loads(line)
                    if o.get("tpl") and o.get("x") is not None:
                        self.by_tpl[o["tpl"]].append((o["x"], o["y"], o["z"], o.get("nodeType") or "", o.get("debugName") or "",
                                                      o["tpl"], {}, o.get("ref") or ""))
        return self.by_tpl.get(tpl, [])

    def tdb(self, tid):
        """Placed nodes holding a TweakDB id: [(x, y, z, nodeType, debugName, template, fields, world path)]. The world
        path names the prefabs it sits in ($/03_night_city/c_westbrook/north_oaks/loc_q113_arasaka_estate_prefab.../)"""
        return self.ids.get(tid, [])


def centre(points):
    """Median point and spread (max distance from it) of [(x, y, ...)]."""
    if not points:
        return None, None
    xs = sorted(p[0] for p in points); ys = sorted(p[1] for p in points); zs = sorted(p[2] for p in points)
    m = len(xs) // 2
    c = (xs[m], ys[m], zs[m])
    spread = max(((p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2) ** 0.5 for p in points)
    return c, spread
