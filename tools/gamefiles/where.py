"""Look up world positions in the sector index built by sector_index.py.

usage: python -I tools/gamefiles/where.py <query> [--exact] [--limit N] [--kinds refs,ids,templates,communities]
                                          [--json] [--index DIR]

<query> is matched case-insensitively as a substring against whole index lines, so it can be a full
NodeRef ("$/03_night_city/.../#ma_wbr_jpn_20_tr_map"), a ref tail ("#ma_wbr_jpn_20_tr_map"), a debug
name, a TweakDB id or part of one ("Character.paco", "LootTables.", "Items.Preset_"), an entity
template path, or a community spawn-set / entry name ("#paco").
--exact   only refs whose full ref or tail equals the query, ids lines holding exactly that id,
          communities whose ref/tail/set equals it (fast way to resolve a journal pin ref).
Positions are CET world metres: x = east, y = north, z = up.
Index files (default D:\\Tools\\cp77_extract\\world\\index): refs.jsonl, ids.jsonl, templates.jsonl,
communities.jsonl; see sector_index.py for their formats.
"""
import argparse
import json
import os
import sys

DEF_INDEX = r'D:\Tools\cp77_extract\world\index'
KINDS = ('refs', 'communities', 'ids', 'templates')


def fmt_pos(x, y, z):
    return '(%9.2f, %9.2f, %7.2f)' % (x or 0, y or 0, z or 0) if x is not None else '(no position)'


def exact_hit(kind, o, q):
    if kind == 'refs':
        return o.get('ref') == q or o.get('tail') == q
    if kind == 'ids':
        return q in o.get('ids', []) or q in o.get('refs', [])
    if kind == 'templates':
        return o.get('tpl') == q or o.get('ref') == q or (o.get('ref') or '').rsplit('/', 1)[-1] == q
    if kind == 'communities':
        return q in (o.get('ref'), o.get('tail'), o.get('set')) or q.lstrip('#') == o.get('name')
    return False


def show(kind, o, q):
    if kind == 'refs':
        extra = ' via=%s (%s)' % (o['via'], o.get('debugName')) if o.get('via') else ''
        print('  %s %-34s %s  %s%s' % (fmt_pos(o['x'], o['y'], o['z']), o.get('nodeType'), o.get('sector'),
                                      o.get('ref'), extra))
    elif kind == 'templates':
        print('  %s %-22s %s  %s [%s]  ref=%s' % (fmt_pos(o['x'], o['y'], o['z']), o.get('nodeType'), o.get('sector'),
                                                 o.get('tpl'), o.get('app'), o.get('ref')))
    elif kind == 'ids':
        p = o.get('pos') or [[None, None, None]]
        more = ' (+%d positions)' % (len(p) - 1) if len(p) > 1 else ''
        ids = [i for i in o.get('ids', []) if q.lower() in i.lower()] or o.get('ids', [])[:6]
        print('  %s%s %s %s %s  ids=%s  refs=%s' % (fmt_pos(*p[0]), more, o.get('nodeType'), o.get('sector'),
                                                    o.get('debugName'), ids[:8], o.get('refs', [])[:2]))
        if o.get('tpl'):
            print('      tpl=%s' % o['tpl'])
    elif kind == 'communities':
        print('  %s %s set=%s type=%s name=%s  %s' % (fmt_pos(o.get('x'), o.get('y'), o.get('z')), o.get('sector'),
                                                    o.get('set'), o.get('type'), o.get('name'), o.get('ref')))
        ql = q.lower()
        whole = (ql in (o.get('ref') or '').lower() or ql == (o.get('set') or '').lower()
                 or ql.lstrip('#') == (o.get('name') or '').lower())
        for e in o.get('entries', []):
            if not whole and ql not in json.dumps(e).lower():
                continue
            print('      entry %s rec=%s' % (e.get('name'), e.get('rec')))
            for ph in e.get('phases', [])[:12]:
                sp = ph.get('spots') or []
                txt = ', '.join('(%.1f, %.1f, %.1f) %s' % (s[0], s[1], s[2], s[3] or '') for s in sp[:3])
                if len(sp) > 3:
                    txt += ' +%d' % (len(sp) - 3)
                print('        %-28s %s%s' % (ph.get('phase'), txt or '-',
                                              '  [%d unresolved]' % ph['unresolved'] if ph.get('unresolved') else ''))


def main():
    ap = argparse.ArgumentParser(description='Find world positions of nodes, refs, TweakDB ids, communities.')
    ap.add_argument('query')
    ap.add_argument('--exact', action='store_true')
    ap.add_argument('--limit', type=int, default=25, help='max hits shown per index file')
    ap.add_argument('--kinds', default=','.join(KINDS))
    ap.add_argument('--json', action='store_true', help='print matching index lines as JSON')
    ap.add_argument('--index', default=DEF_INDEX)
    a = ap.parse_args()
    q, ql = a.query, a.query.lower()
    try:
        sys.stdout.reconfigure(errors='replace')
    except AttributeError:
        pass
    for kind in a.kinds.split(','):
        fn = os.path.join(a.index, kind + '.jsonl')
        if not os.path.exists(fn):
            continue
        n = 0
        with open(fn, encoding='utf-8') as fh:
            for line in fh:
                if (q not in line) if a.exact else (ql not in line.lower()):
                    continue
                o = json.loads(line)
                if a.exact and not exact_hit(kind, o, q):
                    continue
                n += 1
                if n == 1:
                    print('== %s' % kind)
                if n <= a.limit:
                    print(line.rstrip()) if a.json else show(kind, o, q)
        if n > a.limit:
            print('  ... %d hits in %s (use --limit)' % (n, kind))
        elif n:
            print('  %d hit(s)' % n)


if __name__ == '__main__':
    main()
