"""The full reader: when each job opens, from the game's quest scripts alone.

Every non-noise .questphase file (WolvenKit 10 JSON, see quest_graph.py) is joined into one graph of the game:
  - inside a file: the script's own connections (a check's "True"/"False" outputs kept apart);
  - a phase node "calls" what it loads: its inline graph, or another file's top inputs (not the side entrances that
    skip ahead, such as "Q005" next to "Q000 Kid", "EP1_Standalone" or "to_mq025");
  - a phase that runs a job's main file and moves on means that job is done.

Then, for every step, what is true on EVERY way of reaching it (a must-analysis, solved to its fixpoint):
  - entering a job's file: that job has started; leaving a job's main phase: that job is done;
  - past a pause, or out of a check's True output: what its condition needs. AND needs all parts, OR only what every
    alternative needs, NOT-style operators need nothing. A fact check needs what is true wherever the fact is set
    (a fact set in the same step as "<job>_done" means that job is done): ep1_active is set as Transmission ends,
    so Phantom Liberty waits for Transmission without anyone naming it;
  - an AND join waits for all of its inputs, every other merge for any one of them.

A job opens where its journal entry switches on (or, without one, where its main file starts): its gates are what is
true at every such point, reduced to the jobs not already implied by others. Saves play no part here; they only test
the result (tests/e2e/scenarios/s15_unlocks.mjs, and `python -I quest_flow.py check`).

Usage: python -I tools/gamefiles/quest_flow.py            -> data/gamefiles/quest_graph.json
       python -I tools/gamefiles/quest_flow.py check      -> how many gates the local saves contradict
"""
import collections
import glob
import json
import os
import re
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quest_graph as Q  # noqa: E402

AND = "questLogicalAndNodeDefinition"
PAUSE = "questPauseConditionNodeDefinition"
COND = "questConditionNodeDefinition"
INPUT = "questInputNodeDefinition"
OUTPUT = "questOutputNodeDefinition"
PHASE = "questPhaseNodeDefinition"
MANAGERS_OK = {"ep1/quest/ep1.questphase.json"}
DONE_FACT = re.compile(r"^(.+?)_(?:done|finished|completed)$")   # noise for who-sets-what, but its checks as a manager count


def compact(rel):
    try:
        g = Q.QFile(rel)
    except Exception as e:
        return rel, None
    return rel, {"nodes": g.nodes, "preds": dict(g.preds)}


def alt_entries(rel, nodes, preds):
    """a file's side entrances (see side_inputs), for its top inputs"""
    return side_inputs([k for k, v in nodes.items() if v["t"] == INPUT and not k[1]], nodes, preds)


def side_inputs(keys, nodes, preds):
    """side entrances among one graph's inputs, which are not a way in even where something is wired into them:
      - named after a special start or a bug ticket ("Testing", "EP1_Standalone", "Handson_2020", "to_mq025",
        "CYB-656199_In");
      - named after a job and only a shortcut: what it leads to is also reached by the graph's own flow ("Q003" in
        the prologue joins the flow from The Rescue; "Q110" in Act 2 joins the flow from Evelyn's line). The root's
        "start at chapter" selector is wired into those. Phantom Liberty's manager instead gives each chapter an
        input that is its only way in ("q302"), and those stay. Inputs named after the file's own job or after the
        graph's first input's job (the lifepaths: "Q000 Kid", "Q000 Corpo") stay too"""
    name = lambda k: str(nodes[k]["sock"] or "")
    ins = sorted(keys, key=lambda k: k[2] or 0)
    out = {k for k in ins if Q.ALT_ENTRY.search(name(k))}
    normal = [k for k in ins if k not in out]
    first = Q.job_of(name(normal[0]).lower().split(" ")[0]) if normal else None
    own = Q.job_of_path(ins[0][0]) if ins else None
    succ = collections.defaultdict(list)
    for dst, lst in preds.items():
        for src, _, _ in lst:
            succ[src].append(dst)
    for k in normal[1:]:
        jb = Q.job_of(name(k).lower().split(" ")[0])
        if not jb or jb == first or jb == own:
            continue
        reach, frontier = {k}, [k]
        for _ in range(6):
            nxt = []
            for n in frontier:
                for m in succ.get(n, []):
                    if m[1] == k[1] and m not in reach:
                        reach.add(m)
                        nxt.append(m)
            frontier = nxt
        if any(src not in reach for m in reach if m != k for src, _, _ in preds.get(m, []) if src[1] == k[1]):
            out.add(k)
    return out


def load():
    idx = json.load(open(Q.INDEX, encoding="utf-8"))
    rels = [r for r in idx if not Q.NOISE.search(r) or r in MANAGERS_OK]
    t = time.time()
    files = {}
    with Pool() as pool:
        for rel, d in pool.imap_unordered(compact, rels, chunksize=16):
            if d:
                files[rel] = d
    print("files read: %d of %d (%.0f s)" % (len(files), len(rels), time.time() - t), flush=True)
    return idx, files


def build(files, job_of_file, main_of):
    """one graph of the game. A connection into a phase's socket goes into its sub-graph's input of that name, and a
    connection out of a phase's socket leaves from the sub-graph's output of that name, so side entrances are only
    used where the script really wires them (each edge carries the jobs it starts or finishes)"""
    G, PRED, SUCC = {}, collections.defaultdict(list), collections.defaultdict(list)
    for rel, d in files.items():
        G.update(d["nodes"])
    ins, outs = collections.defaultdict(dict), collections.defaultdict(dict)   # (file, graph) -> socket name -> nodes
    by_graph = collections.defaultdict(list)
    for k, v in G.items():
        if v["t"] == INPUT:
            ins[(k[0], k[1])].setdefault(str(v["sock"]), []).append(k)
            by_graph[(k[0], k[1])].append(k)
        elif v["t"] == OUTPUT:
            outs[(k[0], k[1])].setdefault(str(v["sock"]), []).append(k)
    SIDE = set()
    for g_, ks in by_graph.items():
        SIDE |= side_inputs(ks, G, files[g_[0]]["preds"])

    def sub(k):
        ch = G[k].get("child") if k in G else None
        if not ch:
            return None
        if ch[0] == "inline":
            return (k[0], ch[1])
        return (ch[1], ()) if ch[1] in files else None

    def start_tok(src, g):
        jb = job_of_file.get(g[0]) if g[1] == () else None
        return frozenset([("started", jb)]) if jb and g[0] != src[0] else frozenset()

    def done_tok(src, g):
        jb = main_of.get(g[0]) if g[1] == () else None
        return frozenset([("done", jb)]) if jb and jb != job_of_file.get(src[0]) else frozenset()

    def link(src, dst, sock, tok, into=None):
        PRED[dst].append((src, sock, tok, into))  # into: the socket it arrives at (an AND join waits per socket)
        SUCC[src].append(dst)

    called, fallback_in, n_routed, n_plain = set(), set(), 0, 0
    has_in = {dst for d in files.values() for dst in d["preds"]}     # steps something leads into
    for rel, d in files.items():
        for dst, lst in d["preds"].items():
            for src, sn, tn in lst:
                froms = [(src, sn, frozenset())]
                g = sub(src)
                if g:                                    # leaving a phase: from the sub-graph's output of that name
                    # (an output nothing leads to, as in an empty phase, means the phase just passes through)
                    o = [x for x in outs.get(g, {}).get(str(sn), []) if x in has_in]
                    froms = [(x, sn, done_tok(src, g)) for x in o] if o else [(src, sn, done_tok(src, g))]
                g2 = sub(dst)
                targets = None
                if g2:                                   # entering a phase: into the sub-graph's input of that name
                    i_ = ins.get(g2, {}).get(str(tn))
                    if i_:
                        targets = [(x, start_tok(src, g2)) for x in i_ if x not in SIDE]
                        if not targets:                  # wired into a side entrance only: not a way in
                            continue
                        if g2[1] == ():
                            called.add(g2[0])
                    else:
                        fallback_in.add(dst)
                for f, fs, ft in froms:
                    if targets:
                        for t_, tt in targets:
                            link(f, t_, fs, ft | tt)
                        link(f, dst, fs, ft, tn)         # the phase itself too, for when it only passes through
                        n_routed += 1
                    else:
                        link(f, dst, fs, ft, tn)
                        n_plain += 1
    # phases entered through a socket their sub-graph has no input for: into its normal inputs
    for k in fallback_in:
        g = sub(k)
        alt = alt_entries(g[0], {x: G[x] for x in G if x[0] == g[0] and x[1] == g[1]}, files[g[0]]["preds"]) if g[1] == () else set()
        for name, ks in ins.get(g, {}).items():
            for x in ks:
                if x not in alt and x not in SIDE:
                    link(k, x, "call", start_tok(k, g))
                    if g[1] == ():
                        called.add(g[0])
    # where the game begins: the root files nothing loads (cyberpunk2077, ep1, the tutorials). Other files nothing
    # loads (about 500: parts loaded only by test files, or by systems outside the quest scripts) stay unreached, so
    # their jobs fall back to the build's rules instead of looking open from the start
    entries = set()
    for rel, d in files.items():
        if rel not in called and rel.count("/") <= 2:
            alt = alt_entries(rel, d["nodes"], d["preds"])
            entries |= {k for k, v in d["nodes"].items() if v["t"] == INPUT and not k[1] and k not in alt and k not in SIDE}
    print("links routed through sub-graph sockets %d | plain %d | phases entered without a matching input %d" % (n_routed, n_plain, len(fallback_in)), flush=True)
    return G, PRED, SUCC, entries


def job_maps(files):
    fam = collections.defaultdict(set)
    for rel in files:
        j = Q.job_of_path(rel)
        if j:
            fam[j].add(rel)
    Q.KNOWN_JOBS.clear()
    Q.KNOWN_JOBS.update(fam)
    job_of_file = {rel: j for j, fs in fam.items() for rel in fs}
    main_of = {}                                   # a job's main file: named after it (q003.questphase)
    for j, fs in fam.items():
        named = [f for f in fs if os.path.basename(f).split(".")[0] == j]
        for f in named:
            main_of[f] = j
    return fam, job_of_file, main_of


def fact_setters(G):
    setters = collections.defaultdict(list)
    for k, v in G.items():
        for f in v.get("sets", []):
            setters[f].append(k)
    return setters


def fact_reqs(G, D, setters, job_of_file):
    """what a fact check needs, from the last round: what is true at every reached step that sets the fact (a fact set
    in the same step as "<job>_done", or named "<job>_done", means that job is done). Facts no reached step sets are
    left out: the engine may set them (cp77_new_game), so they block nothing"""
    R = {}
    for f, ss in setters.items():
        vals = []
        for s_ in ss:
            if s_ not in D or ("fact", f) in D[s_]:  # not reached, or only after a check on this very fact
                continue
            jb = job_of_file.get(s_[0])
            own = set()
            if jb:
                own.add(("started", jb))
                if jb + "_done" in G[s_].get("sets", []) or f == jb + "_done":
                    own.add(("done", jb))
            vals.append(D[s_] | frozenset(own))
        if vals:
            R[f] = frozenset.intersection(*vals)
    return R


def solve(G, PRED, SUCC, entries, R_fixed):
    """what is true on every way to each step (None/missing: not reached), with fact checks read from R_fixed"""
    D = {}
    DONE_AT = {}
    for k, v in G.items():
        ds = {("done", m.group(1)) for f in v.get("sets", []) for m in [DONE_FACT.match(f)] if m and m.group(1) in Q.KNOWN_JOBS}
        if ds:
            DONE_AT[k] = frozenset(ds)

    def r_fact(f):
        if f in R_fixed:
            return R_fixed[f]
        jb = Q.job_of(f)                           # no reached step sets it: read its name, if it names a job
        if jb and jb in Q.KNOWN_JOBS:
            return frozenset([("started" if Q.STARTED_WORDS.search(f[len(jb):]) else "done", jb)])
        return frozenset()

    def r_atom(a):
        if a[0] == "fact":
            return r_fact(a[1])
        if a[0] == "journal" and a[1]:
            js = [Q.job_of(x) for x in a[1].split("/") if Q.job_of(x) in Q.KNOWN_JOBS]
            if not js or a[2] == "Inactive":
                return frozenset()
            return frozenset([("done" if a[2] in ("Succeeded", "Failed") else "started", js[0])])
        return frozenset()

    def r_conds(v):
        total = set()
        for grp in v.get("conds", []):             # AND of groups; a group needs only what all its alternatives need
            total |= frozenset.intersection(*[r_atom(a) for a in grp])
            if len(grp) == 1 and grp[0][0] == "fact":
                total.add(("fact", grp[0][1]))     # remember the check, so a step that sets it again later isn't its setter
        return frozenset(total)

    def contrib(src, sock, tok):
        d = D.get(src)
        if d is None:
            return None
        v = G[src]
        if v["t"] == PAUSE or (v["t"] == COND and sock == "True"):
            tok = tok | r_conds(v)
        if src in DONE_AT:                         # a step that sets "<job>_done": that job is done from here on
            tok = tok | DONE_AT[src]
        return d | tok if tok else d

    def evaluate(n):
        if n in entries:
            return frozenset()
        ps = PRED.get(n, [])
        cs = [contrib(s_, sock, tok) for s_, sock, tok, _ in ps]
        if G[n]["t"] == AND:                       # an AND join waits for each socket; any link into a socket will do
            by_sock = collections.defaultdict(list)
            for (_, _, _, into), c in zip(ps, cs):
                by_sock[into].append(c)
            parts = []
            for vals in by_sock.values():
                vals = [c for c in vals if c is not None]
                if not vals:
                    return None
                parts.append(frozenset.intersection(*vals))
            return frozenset().union(*parts) if parts else None
        vals = [c for c in cs if c is not None]
        return frozenset.intersection(*vals) if vals else None

    work, queued = collections.deque(), set()

    def push(n):
        if n not in queued:
            queued.add(n)
            work.append(n)

    for e in entries:
        D[e] = frozenset()
        for s_ in SUCC.get(e, []):
            push(s_)
    steps = 0
    while work:
        n = work.popleft()
        queued.discard(n)
        steps += 1
        new = evaluate(n)
        if new == D.get(n):
            continue
        if new is None:
            D.pop(n, None)
        else:
            D[n] = new
        for s_ in SUCC.get(n, []):
            push(s_)
    return D, steps


def solve_rounds(G, PRED, SUCC, entries, job_of_file, rounds=8):
    """fact checks depend on where facts get set, which depends on what is reached: solve, re-read the facts, repeat
    until nothing changes"""
    setters, R, t = fact_setters(G), {}, time.time()
    for r in range(rounds):
        D, steps = solve(G, PRED, SUCC, entries, R)
        R2 = fact_reqs(G, D, setters, job_of_file)
        print("round %d: %d steps, %d of %d steps reached, %d facts traced to their setters (%.0f s)" % (
            r + 1, steps, len(D), len(G), len(R2), time.time() - t), flush=True)
        if R2 == R:
            break
        R = R2
    return D


def job_gates(G, D, fam, main_of):
    raw, acts = {}, {}
    # switch-on points: journal steps that name the job's top entry (quests/<kind>/<job...>)
    by_file = collections.defaultdict(list)
    for k, v in G.items():
        by_file[k[0]].append(k)
    for j, fs in fam.items():
        pts = []
        for rel in fs:
            for k in by_file.get(rel, []):
                for p in G[k].get("journal", []):
                    segs = re.sub(r"^ep1/", "", p or "").split("/")
                    if segs[0] == "quests" and Q.job_of(segs[-1]) == j:      # the job's own entry, not an objective
                        pts.append(k)
                        break
        if not pts:                                # no journal entry: where its main file (else any of its files) starts
            mains = [rel for rel in fs if main_of.get(rel) == j] or list(fs)
            pts = [k for rel in mains for k in by_file.get(rel, []) if G[k]["t"] == INPUT and not k[1]]
        reached = [D[k] for k in pts if k in D]
        acts[j] = (len(pts), len(reached))
        if reached:
            raw[j] = frozenset.intersection(*reached)
    return raw, acts


def reduce_gates(raw):
    """drop a job's own tokens and the ones another gate already implies (done X needs what X needs, and X started)"""
    out = {}
    for j, toks in raw.items():
        t = {x for x in toks if x[1] != j and x[0] != "fact"}
        t -= {("started", x[1]) for x in t if x[0] == "done"}
        implied = set()
        for x in t:
            implied |= {y for y in raw.get(x[1], ()) if y[1] != x[1] and y[0] != "fact"}
            if x[0] == "done":
                implied.add(("started", x[1]))
        out[j] = sorted(t - implied)
    return out


def main():
    idx, files = load()
    fam, job_of_file, main_of = job_maps(files)
    G, PRED, SUCC, entries = build(files, job_of_file, main_of)
    print("steps %d | links %d | entrances %d | jobs %d" % (len(G), sum(len(v) for v in PRED.values()), len(entries), len(fam)), flush=True)
    D = solve_rounds(G, PRED, SUCC, entries, job_of_file)
    raw, acts = job_gates(G, D, fam, main_of)
    gates = reduce_gates(raw)
    jobs = {}
    for j in sorted(fam):
        n_pts, n_reached = acts.get(j, (0, 0))
        jobs[j] = {"files": len(fam[j]), "starts": n_pts, "reached": n_reached,
                   "groups": [{"any": [x[1]], "kind": x[0], "why": "on every way to where it opens (game scripts)"} for x in gates.get(j, [])],
                   "all_before": sorted("%s:%s" % (x[1], x[0]) for x in raw.get(j, ()) if x[0] != "fact")[:400]}
    json.dump({"source": "full reader of the quest scripts (quest_flow.py), game 2.31: what is true on every way to where each job opens",
               "jobs": jobs}, open(Q.OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("jobs %d | reached %d | with gates %d -> %s" % (len(jobs), sum(1 for v in jobs.values() if v["reached"]),
          sum(1 for v in jobs.values() if v["groups"]), Q.OUT))


def check():
    """how many gates the local saves contradict (only their finished-job lists are read)"""
    G = json.load(open(Q.OUT, encoding="utf-8"))["jobs"]
    saves = Q.load_saves()
    bad, n = [], 0
    for j, v in G.items():
        fin = [s for s in saves if j in s]
        for g in v["groups"]:
            if g["kind"] != "done":
                continue
            n += 1
            c = sum(1 for s in fin if not any(a in s for a in g["any"]))
            if c:
                bad.append((j, g["any"], c))
    print("saves %d | 'done' gates %d | contradicted %d" % (len(saves), n, len(bad)))
    for b in sorted(bad, key=lambda x: -x[2])[:40]:
        print("  ", b)


if __name__ == "__main__":
    check() if sys.argv[1:] == ["check"] else main()
