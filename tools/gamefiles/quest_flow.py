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

Since 2026-11-12 (gigs; tools/gamefiles/README.md "Gig gates"):
  - scenes set facts too (quest_graph.py scenes -> scene_facts.json): a step that plays a scene sets what the scene
    sets. q303_hands_scene_done (Mr. Hands at the Pyramid, which opens three Dogtown gigs) is set in a scene. Test
    scenes are skipped like test files (NOISE: sts_ep1_06_chicken_test.scene sets ep1_active);
  - ways are ranked. A way through a check on a fact that only unreached steps set (Regina's orphaned tier_3) or a
    debug_ fact is dead; one through a check on a fact nothing we read sets (no quest file, scene, the exe, the
    compiled scripts or TweakDB: quest_graph.py codefacts), such as sts_ep1_tier_2, is weak. At every merge, and among
    a check's alternatives, only the best-ranked ways count. A fact the code names (wanted_level, ep1_standalone, the
    tutorials') stays free: the game may set it any time;
  - "<x>_finished" (or _done/_completed) set in a job whose code ends in "_<x>" means that job is done
    (kab_107_finished: sts_wat_kab_107);
  - a counter (a fixer's tally: one "+1" step fed by one branch per gig, each waiting on that gig's end facts) checked
    ">= N" means "N of those jobs done": a gate {"count": N, "any": [the jobs]};
  - each job also lists the facts that are true on every way to its start, that nothing ever resets and that only
    other jobs set ("facts"), so a page with a save's facts can check exactly what the game checks.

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
# facts the engine or the game's code sets (no quest script or scene does): a check on one is not a dead way
ENGINE = {"cp77_new_game"}
QUICK_START_ROOT = "ep1/quest/ep1.questphase.json"


def done_job(f, jb):
    """the job a "<x>_finished/_done/_completed" fact marks as done, if it is set inside job jb's files: x is the job's
    code (sts_ep1_04_finished) or the end of it (kab_107_finished in sts_wat_kab_107)"""
    m = DONE_FACT.match(f)
    if not m:
        return None
    x = m.group(1)
    if jb and (x == jb or jb.endswith("_" + x)):
        return jb
    return x if x in Q.KNOWN_JOBS else None


DEAD = ("unset", "")                               # every way here needs some never-set fact (not always the same one)
WEAKM = ("weak", "")                               # every way here needs a fact nothing we read sets


def is_dead(c):
    return any(t[0] == "unset" for t in c)


def rank(c):
    """0: a clean way; 1: through a check on a fact nothing we read sets; 2: through a check on a never-set fact"""
    return 2 if is_dead(c) else 1 if any(t[0] == "weak" for t in c) else 0


def meet(vals):
    """what all these ways in share. Only the best-ranked ways count: one through a check on a fact nothing we read
    sets (sts_ep1_tier_2) only when no clean way exists, one needing a never-set fact only when every way does. The
    result keeps its rank mark (WEAKM, DEAD) even when the ways name different facts: dropping it let an OR of two
    never-set facts pass as free, and made the solver flip between ranks forever. A counter needed on every way keeps
    the smallest count"""
    best = min(rank(c) for c in vals)
    vals = [c for c in vals if rank(c) == best]
    base = frozenset.intersection(*[frozenset(t for t in c if t[0] != "count") for c in vals])
    if best:
        base = base | {(WEAKM, DEAD)[best - 1]}
    counts = None
    for c in vals:
        cc = {}
        for t in c:
            if t[0] == "count":
                cc[t[1]] = max(cc.get(t[1], 0), t[2])
        counts = cc if counts is None else {k: min(v, cc[k]) for k, v in counts.items() if k in cc}
    return base | frozenset(("count", k, v) for k, v in (counts or {}).items())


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
                if jb + "_done" in G[s_].get("sets", []) or f == jb + "_done" or done_job(f, jb) == jb:
                    own.add(("done", jb))
            vals.append(D[s_] | frozenset(own))
        if vals:
            R[f] = meet(vals)                      # setters on dead ways count only if every setter is on one
    return R


def solve(G, PRED, SUCC, entries, R_fixed, NEVER=frozenset(), COUNTERS=None, job_of_file=None, WEAK=frozenset()):
    """what is true on every way to each step (None/missing: not reached), with fact checks read from R_fixed.
    NEVER: facts only unreached steps set (a check on one marks its way as dead); COUNTERS: counter fact -> its jobs;
    WEAK: facts nothing we can read sets (no quest file, scene, code or TweakDB): a way through a check on one counts
    only where no clean way exists (see meet)"""
    D = {}
    DONE_AT = {}
    COUNTERS = COUNTERS or {}
    job_of_file = job_of_file or {}
    for k, v in G.items():
        jb = job_of_file.get(k[0])
        ds = {("done", j) for f in v.get("sets", []) for j in [done_job(f, jb)] if j and j in Q.KNOWN_JOBS}
        if ds:
            DONE_AT[k] = frozenset(ds)

    def r_fact(f):
        if f in R_fixed:
            return R_fixed[f]
        jb = Q.job_of(f)                           # no reached step sets it: read its name, if it names a job
        if jb and jb in Q.KNOWN_JOBS:
            return frozenset([("started" if Q.STARTED_WORDS.search(f[len(jb):]) else "done", jb)])
        if f in NEVER:                             # never set in a normal game: this way only counts if it's the only one
            return frozenset([("unset", f)])
        if f in WEAK:                              # nothing we read sets it: this way counts if no clean way exists
            return frozenset([("weak", f)])
        return frozenset()

    def r_atom(a):
        if a[0] == "fact":
            if a[1] in COUNTERS and len(a) > 3 and a[2] in ("GreaterOrEqual", "Greater"):
                n = int(a[3]) + (1 if a[2] == "Greater" else 0)
                if n >= 1:
                    return frozenset([("count", a[1], n)])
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
            total |= meet([r_atom(a) for a in grp])  # tier_2 OR debug OR the Pyramid scene: the scene is the way in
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
                parts.append(meet(vals))
            return frozenset().union(*parts) if parts else None
        vals = [c for c in cs if c is not None]
        return meet(vals) if vals else None

    work, queued = collections.deque(), set()

    def push(n):
        if n not in queued:
            queued.add(n)
            work.append(n)

    for e in entries:
        D[e] = frozenset()
        for s_ in SUCC.get(e, []):
            push(s_)
    steps, cap = 0, 40 * len(G)                   # a normal solve takes about 2 steps per node
    while work:
        n = work.popleft()
        queued.discard(n)
        steps += 1
        if steps > cap:
            raise RuntimeError("no fixed point after %d steps: a rule here is not monotone" % steps)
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


def solve_rounds(G, PRED, SUCC, entries, job_of_file, rounds=8, COUNTERS=None):
    """fact checks depend on where facts get set, which depends on what is reached: solve, re-read the facts, repeat
    until nothing changes. From round 2, a fact only unreached steps set (or a debug fact) counts as never set"""
    setters, R, NEVER, t = fact_setters(G), {}, frozenset(), time.time()
    checked = {a[1] for v in G.values() for grp in v.get("conds", []) for a in grp if a[0] == "fact"}
    code = json.load(open(Q.CODE_FACTS, encoding="utf-8")) if os.path.exists(Q.CODE_FACTS) else None
    if code is None:
        print("no %s (quest_graph.py codefacts): the alternatives of a check are all kept" % Q.CODE_FACTS)
    WEAK = frozenset(f for f in checked if code is not None and f not in setters and f not in code and f not in ENGINE
                     and not (Q.job_of(f) in Q.KNOWN_JOBS) and not f.startswith("debug_"))
    for r in range(rounds):
        D, steps = solve(G, PRED, SUCC, entries, R, NEVER, COUNTERS, job_of_file, WEAK)
        R2 = fact_reqs(G, D, setters, job_of_file)
        # never set: quest scripts or scenes set it, but only at steps nothing leads to inside graphs the game does run
        # (Regina's orphaned tier chain, next to her reached tier steps), or it's a debug fact. A setter in a graph the
        # reader never enters says nothing: it may be loaded by something outside the scripts we follow
        # (q001_sts_tutorial sets sts_loop_start, which every gig needs, and only persistent_content loads it)
        seen_graphs = {(k[0], k[1]) for k in D}
        N2 = frozenset(f for f in checked if f not in ENGINE and not (Q.job_of(f) in Q.KNOWN_JOBS)
                       and ((f in setters and not any(s_ in D for s_ in setters[f])
                             and all((s_[0], s_[1]) in seen_graphs for s_ in setters[f])) or f.startswith("debug_")))
        moved = sum(1 for f in set(R) | set(R2) if R.get(f) != R2.get(f))
        print("round %d: %d steps, %d of %d steps reached, %d facts traced to their setters (%d changed), %d never set, "
              "%d set by nothing we read (%.0f s)" % (r + 1, steps, len(D), len(G), len(R2), moved, len(N2), len(WEAK), time.time() - t), flush=True)
        if R2 == R and N2 == NEVER:
            break
        R, NEVER = R2, N2
    return D, R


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
            raw[j] = meet(reached)
    # fixers' reward jobs (watson_reward, heywood_reward, ...) have no files of their own: their journal entry
    # (quests/street_stories/<district>/<district>_reward) switches on in the fixer loop, behind its gig counter
    rew = collections.defaultdict(list)
    for k, v in G.items():
        for p in v.get("journal", []):
            segs = re.sub(r"^ep1/", "", p or "").split("/")
            if len(segs) == 4 and segs[0] == "quests" and segs[1] == "street_stories" and segs[3].endswith("_reward"):
                rew[segs[3]].append(k)
    for j, pts in rew.items():
        if j in fam:
            continue
        reached = [D[k] for k in pts if k in D]
        acts[j] = (len(pts), len(reached))
        if reached:
            raw[j] = meet(reached)
    return raw, acts


GATE_KINDS = ("started", "done", "count")


def reduce_gates(raw):
    """drop a job's own tokens and the ones another gate already implies (done X needs what X needs, and X started);
    of several counts on one counter only the largest stays, and a count another gate implies goes"""
    def counts(toks):
        c = {}
        for x in toks:
            if x[0] == "count":
                c[x[1]] = max(c.get(x[1], 0), x[2])
        return c
    out = {}
    for j, toks in raw.items():
        t = {x for x in toks if x[0] in GATE_KINDS and x[1] != j}
        cj = counts(t)
        t = {x for x in t if x[0] != "count" or x[2] == cj[x[1]]}
        t -= {("started", x[1]) for x in t if x[0] == "done"}
        implied, implied_counts = set(), {}
        for x in t:
            if x[0] == "count":
                continue
            sub = raw.get(x[1], ())
            implied |= {y for y in sub if y[0] in ("started", "done") and y[1] != x[1]}
            for c, n in counts(sub).items():
                implied_counts[c] = max(implied_counts.get(c, 0), n)
            if x[0] == "done":
                implied.add(("started", x[1]))
        out[j] = sorted((x for x in t - implied if not (x[0] == "count" and implied_counts.get(x[1], 0) >= x[2])), key=str)
    return out


FINISHED_FACT = re.compile(r"^(.+?)_finished$")      # gigs, NCPD jobs and Dogtown's jobs end with "<x>_finished"


def counter_jobs(G, PRED, job_of_file, increments):
    """counter fact -> the jobs it counts. A fixer's tally (street_stories_new_fixer_loop) is one "+1" step (a fact
    raised with setExactValue 0) fed straight by one branch per gig: a pause on hil_07_finished, on jpn_01's debrief or
    failed facts, on rey_09_finished XOR rey_09_target_died. Each branch is one job: the one whose files set the facts
    it waits on. A raise counts as a tally when a "<x>_finished" check feeds it and at least two branches each name
    one job; facts raised far from such checks are not tallies (carbought, ma_token)"""
    setters = fact_setters(G)
    jobs_of_fact = {}

    def fact_jobs(f):
        if f not in jobs_of_fact:
            js = set()
            for st in setters.get(f, []):
                j = done_job(f, job_of_file.get(st[0])) or job_of_file.get(st[0])
                if j in Q.KNOWN_JOBS:
                    js.add(j)
            jobs_of_fact[f] = js
        return jobs_of_fact[f]

    out = {}
    for c in increments:
        jobs, branches, finished = set(), 0, False
        for s_ in setters.get(c, []):
            for p, _, _, _ in PRED.get(s_, []):
                if p[0] != s_[0] or p[1] != s_[1]:
                    continue
                facts, seen, q = set(), set(), collections.deque([(p, 0)])
                while q:                                    # the branch: back to the graph's input, 4 steps at most
                    x, d = q.popleft()
                    if x in seen or d > 4 or G[x]["t"] == INPUT:
                        continue
                    seen.add(x)
                    facts |= {a[1] for grp in G[x].get("conds", []) for a in grp if a[0] == "fact"}
                    q.extend((src, d + 1) for src, _, _, _ in PRED.get(x, []) if src[0] == x[0] and src[1] == x[1])
                finished |= any(FINISHED_FACT.match(f) for f in facts)
                js = set().union(*[fact_jobs(f) for f in facts]) if facts else set()
                branches += 1
                if len(js) == 1:
                    jobs |= js
        if finished and len(jobs) >= 2:
            out[c] = sorted(jobs)
    return out


def prepare():
    """the graph of the game, with what scenes set, and the counters (shared with the tracing scripts)"""
    idx, files = load()
    fam, job_of_file, main_of = job_maps(files)
    G, PRED, SUCC, entries = build(files, job_of_file, main_of)
    # scenes set facts too: a step that plays a scene sets what the scene sets (quest_graph.py scenes)
    scn = json.load(open(Q.SCENE_INDEX, encoding="utf-8")) if os.path.exists(Q.SCENE_INDEX) else {}
    n_sc = 0
    scn = {k: v for k, v in scn.items() if not Q.NOISE.search(k)}  # test scenes (sts_ep1_06_chicken_test sets ep1_active)
    for v in G.values():
        fs = [f for f, e, val in scn.get(v.get("scene") or "", []) if val > 0]
        if fs:
            v["sets"] = sorted(set(v.get("sets", [])) | set(fs)); n_sc += 1
    sets_all = [s for x in idx.values() for s in x["sets"]] + [tuple(s) for v in scn.values() for s in v]
    increments = {f for f, e, val in sets_all if e == 0 and val > 0}
    resets = {f for f, e, val in sets_all if e == 1 and val == 0}
    counters = counter_jobs(G, PRED, job_of_file, increments)
    print("steps %d | links %d | entrances %d | jobs %d | scene steps that set facts %d | counters %d" % (
        len(G), sum(len(v) for v in PRED.values()), len(entries), len(fam), n_sc, len(counters)), flush=True)
    return dict(idx=idx, files=files, fam=fam, job_of_file=job_of_file, main_of=main_of, G=G, PRED=PRED, SUCC=SUCC,
                entries=entries, counters=counters, resets=resets)


def main():
    P = prepare()
    fam, main_of, G, counters, resets = P["fam"], P["main_of"], P["G"], P["counters"], P["resets"]
    D, R = solve_rounds(G, P["PRED"], P["SUCC"], P["entries"], P["job_of_file"], COUNTERS=counters)
    raw, acts = job_gates(G, D, fam, main_of)
    gates = reduce_gates(raw)
    WHY = "on every way to where it opens (game scripts)"
    setters = fact_setters(G)
    jobs = {}
    for j in sorted(set(fam) | set(acts)):
        own = fam.get(j, set())
        n_pts, n_reached = acts.get(j, (0, 0))
        groups = []
        for x in gates.get(j, []):
            if x[0] == "count":
                groups.append({"any": counters[x[1]], "kind": "done", "count": x[2], "counter": x[1],
                               "why": "the game counts these jobs (%s) and checks it is at least %d" % (x[1], x[2])})
            else:
                groups.append({"any": [x[1]], "kind": x[0], "why": WHY})
        # the facts the page checks in a save: true on every way to its start, never reset, and set inside the jobs its
        # gates name (q303_hands_scene_done, set in Get It Together's Pyramid scene: the gate "q303 started" alone opens
        # too early). Not the job's own (sts_ep1_10_informant_talk is unset until it starts), nor facts from further
        # back (q105_*, ep1_active), which a Phantom Liberty quick start never sets
        gate_files = {rel for x in gates.get(j, []) if x[0] in ("started", "done") for rel in fam.get(x[1], ())}
        facts = sorted(x[1] for x in raw.get(j, ()) if x[0] == "fact" and x[1] in R and x[1] not in resets and x[1] not in ENGINE
                       and not any(s_[0] in own for s_ in setters.get(x[1], []))
                       and any(s_[0] in gate_files for s_ in setters.get(x[1], [])))
        jobs[j] = {"files": len(fam.get(j, ())), "starts": n_pts, "reached": n_reached, "groups": groups, "facts": facts,
                   "all_before": sorted("%s:%s" % (x[1], x[0]) for x in raw.get(j, ()) if x[0] in ("started", "done"))[:400]}
    # Phantom Liberty's quick start (its root script) marks jobs done for its premade V: a save made that way lists
    # them finished without their gates (mq024 without Regina's 13 Watson gigs)
    root = P["idx"].get(QUICK_START_ROOT, {}).get("sets", [])
    quick = sorted({m.group(1) for f, e, val in root for m in [re.match(r"^(.+)_done$", f)] if m and m.group(1) in Q.KNOWN_JOBS})
    json.dump({"source": "full reader of the quest scripts and scenes (quest_flow.py), game 2.31: what is true on every way to where each job opens",
               "counters": counters, "quick_start_done": quick, "jobs": jobs}, open(Q.OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("jobs %d | reached %d | with gates %d | with count gates %d -> %s" % (len(jobs), sum(1 for v in jobs.values() if v["reached"]),
          sum(1 for v in jobs.values() if v["groups"]), sum(1 for v in jobs.values() if any("count" in g for g in v["groups"])), Q.OUT))


def check():
    """how many gates the local saves contradict (only their finished-job lists are read). A job Phantom Liberty's
    quick start marks done is not held to its gates (its premade V never played it)"""
    out = json.load(open(Q.OUT, encoding="utf-8"))
    G, quick = out["jobs"], set(out.get("quick_start_done", []))
    saves = Q.load_saves()
    bad, n = [], 0
    for j, v in G.items():
        if j in quick:                                 # any save may come from the quick start
            continue
        fin = [s for s in saves if j in s]
        for g in v["groups"]:
            if g["kind"] != "done":
                continue
            n += 1
            need = g.get("count") or 1                 # a count gate: that many of its jobs done
            c = sum(1 for s in fin if sum(1 for a in g["any"] if a in s) < need)
            if c:
                bad.append((j, ("%d of " % need if g.get("count") else "") + str(g["any"])[:120], c))
    print("saves %d | 'done' gates %d | contradicted %d" % (len(saves), n, len(bad)))
    for b in sorted(bad, key=lambda x: -x[2])[:40]:
        print("  ", b)


if __name__ == "__main__":
    check() if sys.argv[1:] == ["check"] else main()
