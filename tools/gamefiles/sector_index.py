"""World-node index for Cyberpunk 2077 streaming sectors (game 2.31, sector format version 68).

Builds a compact, searchable index of every placed world node (entities, devices, containers,
NPC spawners, AI spots, communities, triggers ...) with its world position in CET metres
(x = east, y = north, z = up).

Usage (Python 3.7+, standard library only; run with `python -I`):

    python -I sector_index.py all      [--jobs 5] [--work DIR]   # extract + convert + merge
    python -I sector_index.py extract                            # list + unbundle raw sectors
    python -I sector_index.py convert  [--jobs 5] [--limit N]    # WolvenKit -> JSON -> parts (resumable)
    python -I sector_index.py convert --retry-failed             # failed sectors again, one per batch,
                                                                 # so each gets its own WolvenKit error
    python -I sector_index.py merge                              # parts -> index files + stats.json
    python -I sector_index.py dump <file.streamingsector.json>   # debug: parse one converted sector

Paths (override with --wk, --dotnet, --game, --work):
    WolvenKit CLI  D:\\Tools\\WolvenKit-10.0.0-beta.2-nightly.2026-11-07\\WolvenKit.CLI.exe
    .NET runtime   D:\\Tools\\dotnet-10.0.14 (DOTNET_ROOT, DOTNET_MULTILEVEL_LOOKUP=0 are set for it)
    Game           F:\\SteamLibrary\\steamapps\\common\\Cyberpunk 2077   (read only, nothing is written there)
    Work folder    D:\\Tools\\cp77_extract\\world
        raw_ep1/, raw_base/   unbundled .streamingsector files
        selection.json        which archive each sector is taken from
        tmp/<batch>/          batch folder while WolvenKit converts it (deleted afterwards)
        logs/<batch>.log      WolvenKit output per batch
        parts/<batch>.jsonl.gz  parsed sectors, one JSON line per sector (kept, so merge can be rerun)
        index/                the outputs below

Which sectors: every exterior_*, interior_*, quest_* and always_loaded_* sector of
basegame_3_nightcity.archive and ep1/ep1_1_nightcity.archive (navigation_* = navmesh only, skipped).
Phantom Liberty ships its own copy of almost every base sector (plus the Dogtown ones under
_compiled/default/ep1/); with PL installed that copy is the one the game loads, so it wins.
Sectors that exist only in the base archive are taken from there.

Sector format facts this relies on (checked on game 2.31 with the WolvenKit 10 nightly):
  * Data.RootChunk.nodes[k].Data       node object ("$type", debugName, entityTemplate, ...)
  * Data.RootChunk.nodeData.Data[i]    worldCompiledNodeInstanceSetupInfo: nodeIdx -> nodes[k],
                                       transform.position {X,Y,Z}, globalNodeId.hash, dataGroup
    nodeData = persistentNodes + variantNodes (variantIndices gives the start of each variant group).
  * Data.RootChunk.nodeRefs[]          NodeRef strings. They are NOT index-aligned with nodeData in
    this format. globalNodeId.hash == FNV-1a 64 of the NodeRef string with every '#' removed
    (verified on all 2,470 refs of 30 sample sectors). In ordinary sectors every non-zero
    globalNodeId has its ref in the same sector. always_loaded_* sectors also carry refs of
    nodes that live elsewhere (community sources, AI spots); those are resolved globally.
  * worldCompiledCommunityAreaNode (always_loaded_*): area.entriesData[] (entryName -> phases ->
    time periods -> spotNodeIds = globalNodeIds of AI spot / marker nodes, usually in other
    sectors); sourceObjectId.hash = the community id = hash of the community's NodeRef.
    Areas of spawn-set communities ("SpawnSet_#paco") sit at (0,0,0) and carry no position.
  * worldCommunityRegistryNode (always_loaded_1, one node, ~10k communities): per community the
    template (often a shared handle, HandleRefId) with entries -> characterRecordId, phases ->
    appearances, spotNodeRefs (short refs like "#mq301_ws_paco_eats"); spawnSetNameToCommunityID
    maps quest-facing names ("#paco", "#panam") to community ids; workspotsPersistentData holds
    world positions of ~123k AI spots (FixedPoint Bits / 2^17).

Outputs in <work>/index/ (JSON Lines, UTF-8, one object per line, positions rounded to 0.01 m):
  refs.jsonl       one line per placed node that has a NodeRef:
                   {"ref","tail","x","y","z","sector","nodeType","debugName"}
                   (+ "v": variant group and "dg": dataGroup when not "Base"). tail = last "/" segment.
                   Extra lines: "via":"sourceObjectId" = community area placed under the community's
                   ref; "via":"spawnSet" (nodeType communitySpawnSet) = one line per spot of a
                   spawn-set community under its name, e.g. ref "#paco", debugName "entry:phase";
                   "via":"areaDebugName" = community whose NodeRef is in no sector, filed as
                   "#<area debugName without braces>" (e.g. "#mq027_com_crew_kiroshi"; this naming
                   agrees with the real ref tail for every community whose ref is known, see stats).
  ids.jsonl        one line per node object that holds a TweakDB id (any non-zero TweakDBID value, or a
                   string like Character./LootTables./Items./Vendors./Containers./QuestRewards./Loot.):
                   {"sector","nodeType","debugName","ids":[...],"f":{field: value(s)},"pos":[[x,y,z],..],
                    "refs":[...],"tpl","app","data"}  f = where each id sits (short field path);
                   data = compact non-geometry fields for spawner nodes. Each registry community with
                   character records gets its own line (nodeType worldCommunityRegistryNode.community,
                   pos = community area or spot positions, data = entries [name, record, phases]).
                   Unresolved TweakDBIDs (hash only) are written as "tdb:0x<hex>".
  templates.jsonl  one line per placed entity-like node (any node with an entityTemplate, i.e.
                   worldEntityNode, worldDeviceNode, ...; mesh/decal/collision/proxy nodes skipped):
                   {"tpl","app","x","y","z","ref","sector","nodeType","debugName"}
  communities.jsonl one line per community (registry + compiled areas joined on the community id):
                   {"id","ref","tail","name","set","type","x","y","z","sector","areas":[[x,y,z,sector,debugName]..],
                    "entries":[{"name","rec","active","init","phases":[{"phase","app":[..],
                                "spots":[[x,y,z,tail],..],"spotRefs":[..],"unresolved":n}]}]}
                   name = area debugName without braces; set = spawn-set name ("#paco") if any;
                   x,y,z = first placed area, else first resolved spot. Spots are resolved from the
                   phase's spotNodeRefs (by ref tail) or from the area's spotNodeIds.
  stats.json       counts per sector kind, failures (with the error), node types seen, ref matching.

The sector id ("sector") is the file name without extension, prefixed with "ep1/" for sectors in
_compiled/default/ep1/ (e.g. "exterior_-10_6_0_0", "ep1/quest_eac382f7000d0a28").
"""
import argparse
import collections
import concurrent.futures
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import time
from bisect import bisect_right

DEF_WK = r'D:\Tools\WolvenKit-10.0.0-beta.2-nightly.2026-11-07\WolvenKit.CLI.exe'
DEF_DOTNET = r'D:\Tools\dotnet-10.0.14'
DEF_GAME = r'F:\SteamLibrary\steamapps\common\Cyberpunk 2077'
DEF_WORK = r'D:\Tools\cp77_extract\world'
# (tag, archive path relative to the game folder) in priority order: first one wins.
ARCHIVES = [('ep1', r'archive\pc\ep1\ep1_1_nightcity.archive'),
            ('base', r'archive\pc\content\basegame_3_nightcity.archive')]
KINDS_RE = r'(exterior|interior|quest|always)_[^\\/]+\.streamingsector$'
SECTOR_PREFIX = 'base\\worlds\\03_night_city\\_compiled\\default\\'

# ----------------------------------------------------------------------------- hashing
_P, _M, _OFF = 0x100000001b3, 0xFFFFFFFFFFFFFFFF, 0xcbf29ce484222325
_prefix_cache = {}


def _fnv(s, h=_OFF):
    for b in s.encode('utf-8'):
        h = ((h ^ b) * _P) & _M
    return h


def noderef_hash(ref):
    """globalNodeId / entEntityID hash of a NodeRef: FNV-1a 64 of the ref without '#'."""
    s = ref.replace('#', '')
    cut = s.rfind('/')
    if cut <= 0:
        return _fnv(s)
    parent = s[:cut]
    h = _prefix_cache.get(parent)
    if h is None:
        h = noderef_hash(parent) if '/' in parent else _fnv(parent)
        if len(_prefix_cache) > 200000:
            _prefix_cache.clear()
        _prefix_cache[parent] = h
    return _fnv(s[cut:], h)


# ----------------------------------------------------------------------------- JSON helpers
_DEC = json.JSONDecoder()
_SKIP = re.compile(r'[\s,]*')
_HAS_ID = re.compile(r'"TweakDBID"|"(?:Character|LootTables|Loot|Items|Vendors|Containers|QuestRewards)\.')
TDB_STR = re.compile(r'^(?:Character|LootTables|Loot|Items|Vendors|Containers|QuestRewards)\.[\w.\-]+$')


def _iter_array(text, pos):
    """Yield (obj, start, end) for each element of the JSON array starting at text[pos] == '['."""
    if text[pos] != '[':
        raise ValueError('array expected at %d' % pos)
    pos += 1
    while True:
        pos = _SKIP.match(text, pos).end()
        if text[pos] == ']':
            return
        obj, end = _DEC.raw_decode(text, pos)
        yield obj, pos, end
        pos = end


def _key_pos(text, key, start=0, indent=6):
    """Position of the value of a RootChunk-level key (WolvenKit pretty-prints with 2-space indent)."""
    tag = '\n' + ' ' * indent + '"' + key + '": '
    i = text.find(tag, start)
    return -1 if i < 0 else i + len(tag)


def sv(x):
    """Plain value of a WolvenKit typed value ({"$value": ..} / {"DepotPath": ..})."""
    if isinstance(x, dict):
        if '$value' in x:
            return x['$value']
        if 'DepotPath' in x:
            return sv(x['DepotPath'])
    return x


def tdb_value(o):
    """TweakDBID dict -> name, 'tdb:0x..' for an unresolved hash, None for empty."""
    v = o.get('$value')
    if o.get('$storage') == 'uint64':
        try:
            n = int(v)
        except (TypeError, ValueError):
            return None
        return None if n == 0 else 'tdb:0x%x' % n
    return v or None


_GENERIC = {'', 'Data', 'buffer', 'Chunks', 'instanceData', 'persistentState', '$value', 'Elements'}


def _short(path):
    toks = [t for t in path.split('.') if t.replace('[]', '') not in _GENERIC]
    toks = [t.replace('[]', '') for t in toks]
    return '.'.join(toks[-2:]) if toks else '?'


def collect_ids(o, path, out):
    """Collect (short_path, id) for TweakDBIDs and TweakDB-looking strings anywhere inside o."""
    if isinstance(o, dict):
        t = o.get('$type')
        if t == 'TweakDBID':
            v = tdb_value(o)
            if v:
                out.append((_short(path), v))
            return
        if t == 'CName' or t == 'NodeRef':
            v = o.get('$value')
            if isinstance(v, str) and TDB_STR.match(v):
                out.append((_short(path), v))
            return
        for k, v in o.items():
            if k != '$type':
                collect_ids(v, path + '.' + k, out)
    elif isinstance(o, list):
        for v in o:
            collect_ids(v, path + '[]', out)
    elif isinstance(o, str):
        if TDB_STR.match(o):
            out.append((_short(path), o))


_GEOM = {'outline', 'buffer', 'points', 'transform', 'position', 'orientation', 'bounds', 'boundingBox',
         'mesh', 'meshes', 'shapes', 'Bits', 'proxyScale', 'sourcePrefabHash', 'tag', 'tagExt',
         'isHostOnly', 'isVisibleInGame', 'debugName', '$type', 'HandleId', 'ioPriority', 'entityLod',
         'streamingDistance', 'cookedPrefabData', 'splineData'}


def compact(o, depth=0):
    """Non-geometry fields of a node, with typed wrappers flattened and empty/default values dropped."""
    if depth > 12:
        return None
    if isinstance(o, dict):
        t = o.get('$type')
        if t == 'TweakDBID':
            return tdb_value(o)
        if '$value' in o:
            v = o['$value']
            return None if v in ('', 'None', '0', 0, None) else v
        if 'DepotPath' in o:
            return compact(o['DepotPath'], depth + 1)
        if 'HandleId' in o and 'Data' in o:
            return compact(o['Data'], depth + 1)
        if t in ('worldGlobalNodeID', 'entEntityID') and 'hash' in o:
            return None if str(o['hash']) == '0' else str(o['hash'])
        r = {}
        for k, v in o.items():
            if k in _GEOM:
                continue
            c = compact(v, depth + 1)
            if c not in (None, '', [], {}, 0, 'None', False):
                r[k] = c
        return r
    if isinstance(o, list):
        r = [compact(v, depth + 1) for v in o]
        return [v for v in r if v not in (None, '', [], {})]
    return o


def _cap(o, limit=6000):
    s = json.dumps(o, separators=(',', ':'))
    return o if len(s) <= limit else {'_truncated': s[:limit]}


# ----------------------------------------------------------------------------- sector parsing
SKIP_TPL_TYPES = ('Mesh', 'Decal', 'Collision', 'Foliage', 'Proxy', 'Occluder', 'Terrain')
DATA_TYPES = ('worldPopulationSpawnerNode', 'worldCommunityRegistryNode', 'worldCompiledSmartObjectsNode',
              'gameKurtzSpawner')


FIXED = 131072.0  # FixedPoint.Bits / 2^17 = metres


def parse_registry(d):
    """worldCommunityRegistryNode (always_loaded): every community, its spawn-set name ("#paco"),
    entries with character record, phases, appearances and spot refs; crowd character records;
    AI-spot persistent positions (globalNodeId -> world position)."""
    handles = {}
    stack = [d]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if 'HandleId' in x and 'Data' in x:
                handles[str(x['HandleId'])] = x['Data']
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(v for v in x if isinstance(v, (dict, list)))

    def H(x):
        if isinstance(x, dict):
            if 'HandleRefId' in x:
                return handles.get(str(x['HandleRefId'])) or {}
            if 'HandleId' in x:
                return x.get('Data') or {}
        return x or {}

    sets = {}
    for e in (H(d.get('spawnSetNameToCommunityID')) or {}).get('entries') or []:
        cid = str(((e.get('communityId') or {}).get('entityId') or {}).get('hash'))
        sets[cid] = sv(e.get('nameReference'))
    comms = []
    for it in d.get('communitiesData') or []:
        cid = str(((it.get('communityId') or {}).get('entityId') or {}).get('hash'))
        td = H(it.get('template'))
        init = {}
        for s in it.get('entriesInitialState') or []:
            init[sv(s.get('entryName'))] = [bool(s.get('entryActiveOnStart')), sv(s.get('initialPhaseName'))]
        ents = []
        for e in td.get('entries') or []:
            ed = H(e)
            name = sv(ed.get('entryName'))
            phases = []
            for p in ed.get('phases') or []:
                pd = H(p)
                spots, hours = [], []
                for tp in pd.get('timePeriods') or []:
                    for r in tp.get('spotNodeRefs') or []:
                        r = sv(r)
                        if r and r not in spots:
                            spots.append(r)
                    hours.append(sv(tp.get('hour')))
                phases.append([sv(pd.get('phaseName')), [sv(a) for a in pd.get('appearances') or []], spots,
                               sv(pd.get('alwaysSpawned'))])
            st = init.get(name) or [None, None]
            ents.append({'n': name, 'rec': tdb_value(ed.get('characterRecordId') or {}), 'act': st[0],
                         'init': st[1], 'ph': phases})
        crowd = []
        collect_ids(td.get('crowdEntries') or [], '', crowd)
        set_name = sets.get(cid) or sv(td.get('spawnSetReference'))
        c = {'id': cid, 'type': it.get('communityAreaType'), 'e': ents}
        if set_name and set_name != 'None':
            c['set'] = set_name
        if crowd:
            c['crowd'] = sorted({v for _, v in crowd})
        comms.append(c)
    crowd_ids = []
    collect_ids(d.get('crowdCreationRegistry') or {}, '', crowd_ids)
    wsp = []
    for w in d.get('workspotsPersistentData') or []:
        g = str((w.get('globalNodeId') or {}).get('hash') or 0)
        wp = w.get('worldPosition') or {}
        try:
            wsp.append([g, round(wp['x']['Bits'] / FIXED, 2), round(wp['y']['Bits'] / FIXED, 2),
                        round(wp['z']['Bits'] / FIXED, 2)])
        except (KeyError, TypeError):
            pass
    out = {'reg': comms, 'wsp': wsp}
    if crowd_ids:
        out['ids'] = sorted({v for _, v in crowd_ids})
        out['f'] = {'crowdCreationRegistry.characterRecordId': out['ids']}
    return out


def _load_root(text):
    """Return (meta, nodeData iterator, nodeRefs list, nodes iterator) using targeted raw_decode."""
    p_nd = _key_pos(text, 'nodeData')
    p_refs = _key_pos(text, 'nodeRefs', max(p_nd, 0))
    p_nodes = _key_pos(text, 'nodes', max(p_refs, 0))
    if min(p_nd, p_refs, p_nodes) < 0:
        return None
    meta = {}
    for k in ('category', 'version', 'variantIndices'):
        p = _key_pos(text, k)
        if p >= 0:
            meta[k] = _DEC.raw_decode(text, p)[0]
    p_data = text.find('"Data": ', p_nd, p_refs)
    data_iter = (o for o, _, _ in _iter_array(text, p_data + 8)) if p_data >= 0 and text[p_data + 8] == '[' else iter(())
    refs = [sv(o) for o, _, _ in _iter_array(text, p_refs)] if text[p_refs] == '[' else []
    nodes_iter = _iter_array(text, p_nodes) if text[p_nodes] == '[' else iter(())
    return meta, data_iter, refs, nodes_iter


def _load_root_full(text):
    rc = json.loads(text)['Data']['RootChunk']
    nd = rc.get('nodeData') or {}
    data = nd.get('Data') if isinstance(nd, dict) else nd
    meta = {k: rc.get(k) for k in ('category', 'version', 'variantIndices')}
    refs = [sv(r) for r in rc.get('nodeRefs') or []]
    nodes = rc.get('nodes') or []
    return meta, iter(data or []), refs, ((n, None, None) for n in nodes)


def parse_sector(path, sector):
    """Parse one converted sector JSON into a compact record (see merge() for how it is used)."""
    with open(path, encoding='utf-8') as fh:
        text = fh.read()
    loaded = _load_root(text)
    if loaded is None:
        loaded = _load_root_full(text)
    meta, data_iter, refs, nodes_iter = loaded
    vi = meta.get('variantIndices') or [0]

    # node instances
    by_node = collections.defaultdict(list)
    n_entries = 0
    old_format = False
    for i, e in enumerate(data_iter):
        n_entries += 1
        if 'nodeIdx' in e:
            idx = int(e['nodeIdx'])
            p = (e.get('transform') or {}).get('position') or {}
            gid = int((e.get('globalNodeId') or {}).get('hash') or 0)
        else:  # pre-2.3 layout: NodeIndex/Position, refs index-aligned
            old_format = True
            idx = int(e.get('NodeIndex', 0))
            p = e.get('Position') or {}
            gid = -(i + 1)
        dg = e.get('dataGroup')
        v = bisect_right(vi, i) - 1 if len(vi) > 1 else 0
        by_node[idx].append([gid, round(p.get('X', 0), 2), round(p.get('Y', 0), 2), round(p.get('Z', 0), 2),
                             None, v, dg if dg and dg != 'Base' else None])

    # local ref table
    if old_format:
        local = {-(i + 1): r for i, r in enumerate(refs) if r and r != '0'}
    else:
        local = {}
        for r in refs:
            if r and r != '0':
                local[noderef_hash(r)] = r
    used = set()
    for rows in by_node.values():
        for row in rows:
            if row[0] and row[0] in local:
                row[4] = local[row[0]]
                used.add(row[0])
    unmatched = [[str(h), r] for h, r in local.items() if h not in used and h > 0]

    types = collections.Counter()
    nodes_out = {}
    rows_out = []
    n_nodes = 0
    area_handles = {}
    for k, (obj, start, end) in enumerate(nodes_iter):
        n_nodes += 1
        rows = by_node.get(k)
        if not rows:
            continue
        d = obj.get('Data') if isinstance(obj, dict) and 'Data' in obj else obj
        if not isinstance(d, dict):
            continue
        t = d.get('$type', '?')
        types[t] += len(rows)
        info = {'t': t, 'd': sv(d.get('debugName'))}
        keep = any(r[0] for r in rows)
        if 'entityTemplate' in d and not any(s in t for s in SKIP_TPL_TYPES):
            info['tpl'] = sv(d.get('entityTemplate'))
            app = sv(d.get('appearanceName'))
            if app and app not in ('None', 'default'):
                info['app'] = app
            keep = True
        if t == 'worldCommunityRegistryNode':
            info.update(parse_registry(d))
            nodes_out[str(k)] = info
            for row in rows:
                rows_out.append([k] + row)
            continue
        if start is None or _HAS_ID.search(text, start, end):
            found = []
            collect_ids(d, '', found)
            if found:
                f = collections.OrderedDict()
                for pth, val in found:
                    f.setdefault(pth, [])
                    if val not in f[pth]:
                        f[pth].append(val)
                info['ids'] = sorted({v for _, v in found})
                info['f'] = {pth: (vals[0] if len(vals) == 1 else vals) for pth, vals in f.items()}
                keep = True
        if t.startswith('worldCompiledCommunityAreaNode'):
            area = d.get('area')
            if isinstance(area, dict) and 'HandleId' in area:
                area_handles[str(area['HandleId'])] = area.get('Data')
                area = area.get('Data')
            elif isinstance(area, dict) and 'HandleRefId' in area:
                area = area_handles.get(str(area['HandleRefId']))
            ents = []
            for en in (area or {}).get('entriesData') or []:
                name = sv(en.get('entryName'))
                for ph in en.get('phasesData') or []:
                    pn = sv(ph.get('entryPhaseName'))
                    for tp in ph.get('timePeriodsData') or []:
                        spots = [str(s.get('hash')) for s in tp.get('spotNodeIds') or [] if str(s.get('hash')) != '0']
                        ents.append([name, pn, sv(tp.get('periodName')), spots])
            info['c'] = {'src': str((d.get('sourceObjectId') or {}).get('hash') or 0), 'e': ents}
            keep = True
        if any(t.startswith(x) for x in DATA_TYPES):
            info['data'] = _cap(compact(d))
            keep = True
        if not keep:
            continue
        nodes_out[str(k)] = info
        for row in rows:
            rows_out.append([k] + row)
    return {'s': sector, 'cat': meta.get('category'), 'ver': meta.get('version'), 'nn': n_nodes,
            'ne': n_entries, 'nr': len(refs), 'nm': len(used), 'old': old_format or None,
            'ty': dict(types), 'um': unmatched, 'rows': rows_out, 'N': nodes_out}


# ----------------------------------------------------------------------------- extract
def wk_env(dotnet):
    env = dict(os.environ)
    env['DOTNET_ROOT'] = dotnet
    env['DOTNET_MULTILEVEL_LOOKUP'] = '0'
    return env


def sector_id(relpath):
    """'base\\worlds\\...\\default\\ep1\\quest_x.streamingsector' -> 'ep1/quest_x'."""
    p = relpath.replace('/', '\\')
    if p.lower().startswith(SECTOR_PREFIX):
        p = p[len(SECTOR_PREFIX):]
    return p[:-len('.streamingsector')].replace('\\', '/')


def cmd_extract(a):
    env = wk_env(a.dotnet)
    os.makedirs(a.work, exist_ok=True)
    chosen = {}
    for tag, rel in ARCHIVES:
        arc = os.path.join(a.game, rel)
        lst = os.path.join(a.work, 'list_%s.txt' % tag)
        out = subprocess.run([a.wk, 'archive', arc, '-l', '-r', r'\.streamingsector$'], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode('utf-8', 'replace')
        with open(lst, 'w', encoding='utf-8') as fh:
            fh.write(out)
        names = [l.strip() for l in out.splitlines() if re.search(KINDS_RE, l.strip())]
        rawdir = os.path.join(a.work, 'raw_' + tag)
        missing = [n for n in names if sector_id(n) not in chosen and not os.path.exists(os.path.join(rawdir, n))]
        print('%s: %d non-navigation sectors, %d not yet unbundled' % (tag, len(names), len(missing)))
        if missing:
            subprocess.run([a.wk, 'unbundle', arc, '-o', rawdir, '-r', KINDS_RE], env=env, check=True)
        for n in names:
            sid = sector_id(n)
            if sid not in chosen:
                p = os.path.join(rawdir, n)
                chosen[sid] = {'id': sid, 'src': tag, 'path': p, 'size': os.path.getsize(p) if os.path.exists(p) else 0}
    sel = sorted(chosen.values(), key=lambda r: r['id'])
    with open(os.path.join(a.work, 'selection.json'), 'w', encoding='utf-8') as fh:
        json.dump(sel, fh, indent=0)
    c = collections.Counter((r['src'], r['id'].split('/')[-1].split('_')[0]) for r in sel)
    print('selected %d sectors: %s' % (len(sel), dict(c)))


# ----------------------------------------------------------------------------- convert
def make_batches(sel, max_mb, max_files):
    sel = sorted(sel, key=lambda r: -r['size'])
    batches, cur, cur_size = [], [], 0
    for r in sel:
        if cur and (cur_size + r['size'] > max_mb * 1e6 or len(cur) >= max_files):
            batches.append(cur)
            cur, cur_size = [], 0
        cur.append(r)
        cur_size += r['size']
    if cur:
        batches.append(cur)
    return batches


def run_batch(job):
    """Convert one batch with WolvenKit, parse every sector, write the part file, delete the JSON."""
    name, items, wk, dotnet, work, timeout = job
    t0 = time.time()
    tmp = os.path.join(work, 'tmp', name)
    part = os.path.join(work, 'parts', name + '.jsonl.gz')
    logp = os.path.join(work, 'logs', name + '.log')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    files = []
    for r in items:
        fn = os.path.join(tmp, r['id'].replace('/', '~') + '.streamingsector')
        try:
            os.link(r['path'], fn)
        except OSError:
            shutil.copyfile(r['path'], fn)
        files.append((r, fn))
    err = None
    try:
        with open(logp, 'wb') as lf:
            subprocess.run([wk, 'convert', 's', tmp], env=wk_env(dotnet), stdout=lf, stderr=subprocess.STDOUT,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        err = 'WolvenKit timed out after %ds' % timeout
    with open(logp, 'rb') as lf:
        log = lf.read().decode('utf-8', 'replace').replace('\r', '')
    log_lines = [l for l in re.split(r'[\n%]', log) if l.strip()]
    log_errors = []
    for l in log_lines:
        if re.search(r'\[\s*\d+:\s*Error', l) and l.strip() not in log_errors:
            log_errors.append(l.strip())
    n_missing = sum(1 for _, fn in files if not (os.path.exists(fn + '.json') and os.path.getsize(fn + '.json') > 0))
    ok = fail = 0
    with gzip.open(part + '.tmp', 'wt', encoding='utf-8', compresslevel=3) as out:
        for r, fn in files:
            js = fn + '.json'
            rec = None
            if os.path.exists(js) and os.path.getsize(js) > 0:
                try:
                    rec = parse_sector(js, r['id'])
                except Exception as ex:  # noqa
                    rec = {'s': r['id'], 'error': 'parse: %s: %s' % (type(ex).__name__, ex)}
            else:
                base = os.path.basename(fn)
                msgs = [l.strip() for l in log_lines if base in l and 'Success' not in l]
                if not msgs and log_errors:   # WolvenKit's errors do not name the file
                    msgs = (['(batch of %d files, %d failed) ' % (len(files), n_missing)] if n_missing > 1 else []) \
                        + log_errors
                rec = {'s': r['id'], 'error': ('; '.join(msgs)[:1500] or err or 'no JSON written')}
            rec['src'] = r['src']
            if 'error' in rec:
                fail += 1
            else:
                ok += 1
            out.write(json.dumps(rec, separators=(',', ':')) + '\n')
            for p in (js, fn):
                try:
                    os.remove(p)
                except OSError:
                    pass
    os.replace(part + '.tmp', part)
    shutil.rmtree(tmp, ignore_errors=True)
    return name, ok, fail, round(time.time() - t0, 1)


def cmd_convert(a):
    with open(os.path.join(a.work, 'selection.json'), encoding='utf-8') as fh:
        sel = json.load(fh)
    prefix = 'b'
    if a.only:
        sel = [r for r in sel if re.search(a.only, r['id'])]
        prefix = 'x'
    if a.retry_failed:
        # convert every sector that failed in a multi-file batch again on its own, so its log holds only
        # its own errors; merge prefers a success, else the latest error record of a sector
        best = _best_records(a.work)
        failed = {s for s, (fn, _, ok) in best.items() if not ok and not fn.startswith('r')}
        sel = [r for r in sel if r['id'] in failed]
        a.batch_files, prefix = 1, 'r'
    batches = make_batches(sel, a.batch_mb, a.batch_files)
    if a.limit:
        batches = batches[:a.limit]
    for d in ('tmp', 'parts', 'logs'):
        os.makedirs(os.path.join(a.work, d), exist_ok=True)
    jobs = []
    for i, b in enumerate(batches):
        name = '%s%04d' % (prefix, i)
        if prefix == 'r':
            name = 'r_' + b[0]['id'].replace('/', '~')
        elif prefix == 'x':
            name = 'x%04d_%s' % (i, re.sub(r'\W', '', a.only)[:20])
        if os.path.exists(os.path.join(a.work, 'parts', name + '.jsonl.gz')):
            continue
        jobs.append((name, b, a.wk, a.dotnet, a.work, a.timeout))
    print('%d sectors in %d batches, %d to do, %d workers' % (len(sel), len(batches), len(jobs), a.jobs), flush=True)
    t0 = time.time()
    done = 0
    with concurrent.futures.ProcessPoolExecutor(max_workers=a.jobs) as ex:
        futs = {ex.submit(run_batch, j): j[0] for j in jobs}
        for f in concurrent.futures.as_completed(futs):
            done += 1
            try:
                name, ok, fail, dt = f.result()
                print('[%d/%d %.0fs] %s: %d ok, %d failed, %.0fs' % (done, len(jobs), time.time() - t0, name, ok,
                                                                    fail, dt), flush=True)
            except Exception as e:  # noqa
                print('[%d/%d] %s crashed: %r' % (done, len(jobs), futs[f], e), flush=True)


# ----------------------------------------------------------------------------- merge
def _iter_parts(work, best=None):
    """Yield parsed sector records from all parts; with best (from _best_records) only the chosen
    record of each sector."""
    pdir = os.path.join(work, 'parts')
    for fn in sorted(os.listdir(pdir)):
        if fn.endswith('.jsonl.gz'):
            with gzip.open(os.path.join(pdir, fn), 'rt', encoding='utf-8') as fh:
                for i, line in enumerate(fh):
                    if best is not None:
                        m = re.match(r'\{"s":"([^"]*)"', line)
                        if m and best.get(m.group(1), (fn, i))[:2] != (fn, i):
                            continue
                    yield json.loads(line)


def _best_records(work):
    """sector -> (part file, line, ok): a successful record wins, else the last error record."""
    best = {}
    pdir = os.path.join(work, 'parts')
    for fn in sorted(os.listdir(pdir)):
        if fn.endswith('.jsonl.gz'):
            with gzip.open(os.path.join(pdir, fn), 'rt', encoding='utf-8') as fh:
                for i, line in enumerate(fh):
                    m = re.match(r'\{"s":"([^"]*)"', line)
                    if not m:
                        continue
                    ok = not line.startswith('{"s":"%s","error"' % m.group(1))
                    prev = best.get(m.group(1))
                    if prev is None or ok or not prev[2]:
                        if not (prev and prev[2] and ok):   # keep the first success
                            best[m.group(1)] = (fn, i, ok)
    return best


def _tail(ref):
    return ref.rsplit('/', 1)[-1] if ref else None


def cmd_merge(a):
    t0 = time.time()
    idx_dir = os.path.join(a.work, 'index')
    os.makedirs(idx_dir, exist_ok=True)
    # pass 1: global ref table (refs a sector carries for nodes that live elsewhere), community data,
    #         and the hashes / short refs that must be located
    extra, need, need_tails = {}, set(), set()
    best = _best_records(a.work)
    seen = {}
    areas = collections.defaultdict(list)      # community id -> compiled community areas
    registry, reg_sector, wsp = [], None, {}
    for rec in _iter_parts(a.work, best):
        if 'error' in rec:
            continue
        seen[rec['s']] = seen.get(rec['s'], 0) + 1
        for h, r in rec['um']:
            extra[int(h)] = r
        node_rows = collections.defaultdict(list)
        for row in rec['rows']:
            node_rows[row[0]].append(row)
            if row[1] > 0 and row[5] is None:
                need.add(row[1])
        for k, info in rec['N'].items():
            c = info.get('c')
            if c:
                need.add(int(c['src']))
                for e in c['e']:
                    need.update(int(h) for h in e[3])
                for row in node_rows[int(k)]:
                    areas[c['src']].append({'x': row[2], 'y': row[3], 'z': row[4], 'sector': rec['s'],
                                            'debugName': info.get('d'), 'e': c['e']})
            if 'reg' in info:
                registry, reg_sector = info['reg'], rec['s']
                for g, x, y, z in info.get('wsp') or []:
                    wsp[int(g)] = (x, y, z)
                for cm in registry:
                    need.add(int(cm['id']))
                    for en in cm['e']:
                        for ph in en['ph']:
                            need_tails.update(ph[2])
    # pass 2: positions of the needed nodes (community spots, community nodes) and short refs
    gpos, tailpos = {}, collections.defaultdict(list)
    for rec in _iter_parts(a.work, best):
        if 'error' in rec:
            continue
        for row in rec['rows']:
            g, ref = row[1], row[5] or extra.get(row[1])
            if g in need and g not in gpos:
                gpos[g] = (row[2], row[3], row[4], rec['s'], ref)
            if ref:
                tl = _tail(ref)
                if tl in need_tails and len(tailpos[tl]) < 4:
                    p = [row[2], row[3], row[4], tl]
                    if p not in tailpos[tl]:
                        tailpos[tl].append(p)
    for g, (x, y, z) in wsp.items():
        if g in need and g not in gpos:
            gpos[g] = (x, y, z, None, extra.get(g))
    # pass 3: write outputs
    st = {'sectors': collections.Counter(), 'sectors_by_src': collections.Counter(), 'nodes': collections.Counter(),
          'entries': collections.Counter(), 'refs_in_sectors': collections.Counter(),
          'refs_matched_locally': collections.Counter(), 'node_types': collections.Counter(), 'failures': [],
          'old_format_sectors': 0, 'sectors_retried': sum(1 for v in best.values() if v[0].startswith('r')),
          'lines': collections.Counter(), 'rows_resolved_globally': 0, 'rows_without_ref': 0,
          'communities': len(registry), 'community_areas': sum(len(v) for v in areas.values()),
          'community_ref_resolved': 0, 'community_with_area': 0, 'community_spots_resolved': 0,
          'community_spots_unresolved': 0, 'spawn_sets': 0, 'ai_spot_positions_in_registry': len(wsp)}
    outs = {k: open(os.path.join(idx_dir, k + '.jsonl'), 'w', encoding='utf-8')
            for k in ('refs', 'ids', 'templates', 'communities')}

    def w(kind, obj):
        outs[kind].write(json.dumps(obj, separators=(',', ':'), ensure_ascii=False) + '\n')
        st['lines'][kind] += 1

    def cref_of(cid):
        g = int(cid)
        return extra.get(g) or (gpos.get(g) or (None,) * 5)[4]

    for rec in _iter_parts(a.work, best):
        s = rec['s']
        kind = s.split('/')[-1].split('_')[0]
        if 'error' in rec:
            st['failures'].append({'sector': s, 'src': rec.get('src'), 'error': rec['error']})
            continue
        st['sectors'][kind] += 1
        st['sectors_by_src'][rec.get('src')] += 1
        st['nodes'][kind] += rec['nn']
        st['entries'][kind] += rec['ne']
        st['refs_in_sectors'][kind] += rec['nr']
        st['refs_matched_locally'][kind] += rec['nm']
        if rec.get('old'):
            st['old_format_sectors'] += 1
        st['node_types'].update(rec['ty'])
        per_node = collections.defaultdict(list)
        for row in rec['rows']:
            k, g, x, y, z, ref, v, dg = row
            info = rec['N'][str(k)]
            if not ref and g > 0:
                ref = extra.get(g)
                st['rows_resolved_globally' if ref else 'rows_without_ref'] += 1
            per_node[k].append((x, y, z, ref))
            if not ref and info.get('c'):
                ref = cref_of(info['c']['src'])
                if ref and (x, y, z) != (0, 0, 0):   # spawn-set areas sit at the origin
                    w('refs', {'ref': ref, 'tail': _tail(ref), 'x': x, 'y': y, 'z': z, 'sector': s,
                               'nodeType': info['t'], 'debugName': info.get('d'), 'via': 'sourceObjectId'})
            elif ref:
                o = {'ref': ref, 'tail': _tail(ref), 'x': x, 'y': y, 'z': z, 'sector': s, 'nodeType': info['t'],
                     'debugName': info.get('d')}
                if v:
                    o['v'] = v
                if dg:
                    o['dg'] = dg
                w('refs', o)
            if 'tpl' in info:
                w('templates', {'tpl': info['tpl'], 'app': info.get('app'), 'x': x, 'y': y, 'z': z, 'ref': ref,
                                'sector': s, 'nodeType': info['t'], 'debugName': info.get('d')})
        for k, insts in per_node.items():
            info = rec['N'][str(k)]
            if 'ids' not in info:
                continue
            o = {'sector': s, 'nodeType': info['t'], 'debugName': info.get('d'), 'ids': info['ids'], 'f': info['f'],
                 'pos': [[x, y, z] for x, y, z, _ in insts], 'refs': sorted({r for _, _, _, r in insts if r})}
            for key in ('tpl', 'app', 'data'):
                if key in info:
                    o[key] = info[key]
            w('ids', o)

    # communities: registry (characters, phases, spot refs) + compiled areas (position, spot node ids)
    def spot(h):
        gp = gpos.get(int(h))
        return [gp[0], gp[1], gp[2], _tail(gp[4])] if gp else None

    def area_name(ar_list, ref):
        """Community node name from its compiled area's debugName ("{mq027_com_crew_kiroshi}" ->
        "mq027_com_crew_kiroshi"); used as '#name' when the community's NodeRef is not in any sector."""
        for a_ in ar_list:
            dn = a_.get('debugName') or ''
            if dn and not dn.startswith('SpawnSet_'):
                name = dn.replace('{', '').replace('}', '')
                if ref:
                    st['community_name_checked'] += 1
                    st['community_name_agrees'] += _tail(ref).lstrip('#') == name
                elif (a_['x'], a_['y'], a_['z']) != (0, 0, 0):
                    for b in ar_list:
                        if (b['x'], b['y'], b['z']) != (0, 0, 0):
                            w('refs', {'ref': '#' + name, 'tail': '#' + name, 'x': b['x'], 'y': b['y'], 'z': b['z'],
                                       'sector': b['sector'], 'nodeType': 'worldCompiledCommunityAreaNode',
                                       'debugName': b['debugName'], 'via': 'areaDebugName'})
                return name
        return None

    st['community_name_checked'] = st['community_name_agrees'] = 0
    done_ids = set()
    for cm in registry:
        cid = cm['id']
        done_ids.add(cid)
        ref = cref_of(cid)
        ar_all = areas.get(cid) or []
        ar = [a_ for a_ in ar_all if (a_['x'], a_['y'], a_['z']) != (0, 0, 0)]  # SpawnSet_ areas: no position
        st['community_ref_resolved'] += bool(ref)
        st['community_with_area'] += bool(ar)
        cname = area_name(ar_all, ref)
        area_spots = collections.defaultdict(list)          # (entry, phase) -> spot positions
        for a_ in ar_all:
            for name, phase, period, hs in a_['e']:
                for h in hs:
                    p = spot(h)
                    if p and p not in area_spots[(name, phase)]:
                        area_spots[(name, phase)].append(p)
        entries, recs, first = [], [], None
        for en in cm['e']:
            phases = []
            for pname, apps, srefs, always in en['ph']:
                pts, unres = [], 0
                for r in srefs:
                    hit = tailpos.get(r)
                    if hit:
                        pts.extend(p for p in hit if p not in pts)
                    else:
                        unres += 1
                if not pts:
                    pts = area_spots.get((en['n'], pname), [])
                    if pts:
                        unres = 0
                st['community_spots_resolved'] += len(srefs) - unres
                st['community_spots_unresolved'] += unres
                ph = {'phase': pname, 'app': [x for x in apps if x and x != 'None'], 'spots': pts}
                if srefs:
                    ph['spotRefs'] = srefs
                if unres:
                    ph['unresolved'] = unres
                if always and always != 'default__false_':
                    ph['alwaysSpawned'] = always
                phases.append(ph)
                if first is None and pts:
                    first = pts[0]
            e = {'name': en['n'], 'rec': en['rec'], 'active': en['act'], 'init': en['init'], 'phases': phases}
            entries.append(e)
            if en['rec']:
                recs.append(en['rec'])
        pos = ar[0] if ar else ({'x': first[0], 'y': first[1], 'z': first[2], 'sector': None} if first else None)
        o = {'id': cid, 'ref': ref, 'tail': _tail(ref), 'name': cname, 'set': cm.get('set'), 'type': cm.get('type'),
             'x': pos and pos['x'], 'y': pos and pos['y'], 'z': pos and pos['z'],
             'sector': pos and pos.get('sector'),
             'areas': [[a_['x'], a_['y'], a_['z'], a_['sector'], a_['debugName']] for a_ in ar], 'entries': entries}
        if cm.get('crowd'):
            o['crowd'] = cm['crowd']
        w('communities', o)
        if cm.get('set'):
            # spawn-set names ("#paco") are what quests and journal pins use for story NPCs: one refs line
            # per distinct spot (debugName = entry:phase), active entries and initial phases first,
            # after any placed community area
            st['spawn_sets'] += 1
            pts = [[a_['x'], a_['y'], a_['z'], a_['sector'], a_['debugName']] for a_ in ar]
            for e in sorted(entries, key=lambda e: not e['active']):
                for ph in sorted(e['phases'], key=lambda p: p['phase'] != e['init']):
                    for p in ph['spots']:
                        if not any(abs(p[0] - q[0]) < 0.5 and abs(p[1] - q[1]) < 0.5 for q in pts):
                            pts.append([p[0], p[1], p[2], None, '%s:%s' % (e['name'], ph['phase'])])
            for p in pts[:40]:
                w('refs', {'ref': cm['set'], 'tail': cm['set'], 'x': p[0], 'y': p[1], 'z': p[2], 'sector': p[3],
                           'nodeType': 'communitySpawnSet', 'debugName': p[4], 'via': 'spawnSet'})
        ids = sorted(set(recs) | set(cm.get('crowd') or []))
        if ids:
            allpos = [[a_['x'], a_['y'], a_['z']] for a_ in ar]
            if not allpos:
                for e in entries:
                    for ph in e['phases']:
                        allpos.extend(p[:3] for p in ph['spots'] if p[:3] not in allpos)
            w('ids', {'sector': reg_sector, 'nodeType': 'worldCommunityRegistryNode.community',
                      'debugName': cm.get('set') or _tail(ref) or cname, 'ids': ids, 'f': {'characterRecordId': ids},
                      'pos': allpos[:50],
                      'refs': [r for r in (ref, cm.get('set'), None if ref or not cname else '#' + cname) if r],
                      'data': {'id': cid, 'set': cm.get('set'), 'type': cm.get('type'),
                               'entries': [[e['name'], e['rec'], [p['phase'] for p in e['phases']]] for e in entries]}})
    for cid, ar in areas.items():          # compiled areas with no registry entry
        if cid in done_ids:
            continue
        ref = cref_of(cid)
        ar = sorted(ar, key=lambda a_: (a_['x'], a_['y'], a_['z']) == (0, 0, 0))
        cname = area_name(ar, ref)
        ents = collections.OrderedDict()
        for a_ in ar:
            for name, phase, period, hs in a_['e']:
                e = ents.setdefault(name, {'name': name, 'phases': []})
                pts = [p for p in (spot(h) for h in hs) if p]
                e['phases'].append({'phase': '%s:%s' % (phase, period), 'spots': pts,
                                    'unresolved': len(hs) - len(pts)})
        w('communities', {'id': cid, 'ref': ref, 'tail': _tail(ref), 'name': cname, 'set': None, 'type': None,
                          'x': ar[0]['x'], 'y': ar[0]['y'], 'z': ar[0]['z'], 'sector': ar[0]['sector'],
                          'areas': [[a_['x'], a_['y'], a_['z'], a_['sector'], a_['debugName']] for a_ in ar],
                          'entries': list(ents.values())})
    for fh in outs.values():
        fh.close()
    st['global_extra_refs'] = len(extra)
    st['hashes_needed'] = len(need)
    st['hashes_located'] = len(gpos)
    st['spot_refs_needed'] = len(need_tails)
    st['spot_refs_located'] = len(tailpos)
    st['sizes_bytes'] = {k: os.path.getsize(os.path.join(idx_dir, k + '.jsonl')) for k in outs}
    st['merge_seconds'] = round(time.time() - t0, 1)
    st['node_types'] = dict(st['node_types'].most_common())
    st['failure_count'] = len(st['failures'])
    with open(os.path.join(idx_dir, 'stats.json'), 'w', encoding='utf-8') as fh:
        json.dump(st, fh, indent=1)
    print(json.dumps({k: v for k, v in st.items() if k not in ('node_types', 'failures')}, indent=1))
    print('failures:', len(st['failures']))


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=['all', 'extract', 'convert', 'merge', 'dump'])
    ap.add_argument('file', nargs='?')
    ap.add_argument('--wk', default=DEF_WK)
    ap.add_argument('--dotnet', default=DEF_DOTNET)
    ap.add_argument('--game', default=DEF_GAME)
    ap.add_argument('--work', default=DEF_WORK)
    ap.add_argument('--jobs', type=int, default=5)
    ap.add_argument('--batch-mb', type=float, default=30, help='raw MB per WolvenKit batch')
    ap.add_argument('--batch-files', type=int, default=300)
    ap.add_argument('--timeout', type=int, default=7200)
    ap.add_argument('--limit', type=int, default=0, help='convert only the first N batches (testing)')
    ap.add_argument('--only', default='', help='regex on sector id (testing; writes x* parts)')
    ap.add_argument('--retry-failed', action='store_true',
                    help='convert each sector that failed in a multi-file batch again alone (r_* parts)')
    a = ap.parse_args()
    if a.cmd == 'dump':
        rec = parse_sector(a.file, os.path.basename(a.file).split('.')[0])
        print(json.dumps(rec, indent=1)[:200000])
        return
    if a.cmd in ('all', 'extract'):
        cmd_extract(a)
    if a.cmd in ('all', 'convert'):
        cmd_convert(a)
    if a.cmd in ('all', 'merge'):
        cmd_merge(a)


if __name__ == '__main__':
    main()
