"""One environment (physics), two policy families, three information levels.

PHYSICS, identical at every level:
  - a data item starts moving at max(parent finish, decision time of the child); items move in parallel, without contention;
  - a node runs one task at a time, tasks are appended to its queue; results of leaf outputs always return to the device.
The LEVEL only decides the VIEW handed to the policy:
  L0: all input is one block on the device; no parents, children or locations. Decided when the task is ready.
  L1: every input with its true location. Decided when the task is ready. No children.
  L2: L1 plus the whole DAG, so decisions can be made from t = 0, with ordering and look-ahead.
L0star: the L0 view, and the model really returns every output to the device and ships every input from it.
FAMILIES: F1 = list scheduling by earliest finish time (L2 is HEFT). F2 = each task picks a tier by its own cost, ignoring queues (L2 adds a PEFT-style optimistic cost table).
"""
import heapq
from .platforms import THAIR
EPS = 1e-9


def _rank(I, sp, U, saga):
    """Upward rank; saga=True averages links including self-links (SAGA convention)."""
    V = len(sp); n = I["n"]; tot = sum(U[a][b] for a in range(V) for b in range(V) if a != b)
    ub = tot / (V * (V + 1)) if saga else tot / (V * (V - 1)); ue = sum(U[v][0] for v in range(V)) / V; sb = sum(1 / s for s in sp) / V; r = [0.0] * n
    for i in reversed(I["topo"]): r[i] = I["w"][i] * sb + max([I["_ex"][i] * ue] + [d * ub + r[c] for c, d in I["chi"][i]])
    return r


def _oct(I, sp, tier, U, lam, P):
    """Optimistic cost table by tier: remaining cost after task i if i runs in tier t (PEFT style). lam=1: seconds; lam=0: device energy."""
    T = sorted(set(tier)); rep = {t: tier.index(t) for t in T}; n = I["n"]; O = [None] * n; np_ = [max(len(p), 1) for p in I["par"]]
    for i in reversed(I["topo"]):
        O[i] = {}
        for t in T:
            a = rep[t]
            if lam == 1.0:
                O[i][t] = max([I["_ex"][i] * U[a][0]] + [min((0.0 if t == u else d * U[a][rep[u]]) + I["w"][c] / sp[rep[u]] + O[c][u] for u in T) for c, d in I["chi"][i]])
            else:
                e = P.rx * I["_ex"][i] * U[a][0]
                for c, d in I["chi"][i]:
                    e += min((0.0 if t == u else P.tx * d * U[0][rep[u]] if t == 0 else P.rx * d * U[a][0] if u == 0 else 0.0) + (((P.comp - P.idle) * I["w"][c] if u == 0 else 0.0) + O[c][u]) / np_[c] for u in T)
                O[i][t] = e
    return O


def simulate(I, plat, level, lam=1.0, fam="F1", power=THAIR, io=True, l0agg="sum", insertion=False, saga_rank=False, trace=None):
    """level: 'L0' | 'L1' | 'L2' | 'L0star'. lam=1 minimises time, lam=0 minimises energy. Returns (makespan, device energy, share of local tasks)."""
    sp, tier, U = plat; n, w, par, chi = I["n"], I["w"], I["par"], I["chi"]; V = len(sp); P = power
    en = I["entry"] if io else [0.0] * n; ex = I["exit"] if io else [0.0] * n; I["_ex"] = ex
    star = level == "L0star"; L2 = level == "L2"; back = I["out"] if star else ex
    av = [0.0] * V; slots = [[] for _ in range(V)]; loc = [-1] * n; fin = [0.0] * n; dev = tx = rx = mk = 0.0; nl = 0
    order = O = heap = None
    if L2 and fam == "F1":
        r = _rank(I, sp, U, saga_rank); pos = {t: k for k, t in enumerate(I["topo"])}; order = iter(sorted(range(n), key=lambda i: (-r[i], pos[i])))
    else:
        rem = [len(p) for p in par]; tr = [0.0] * n; heap = [(0.0, -w[i], i) for i in range(n) if not rem[i]]; heapq.heapify(heap)
        if L2: O = _oct(I, sp, tier, U, lam, P)
    for _ in range(n):
        if order: i = next(order); tref = max((fin[p] for p, _ in par[i]), default=0.0)
        else: tref, _, i = heapq.heappop(heap)
        wi, wn, tdec = w[i], max(w[i], EPS), 0.0 if L2 else tref
        # TRUE data: (transfer start, location, bytes)
        real = [(0.0 if L2 else tref, 0, en[i])] + [(max(fin[p], tdec), 0 if star else loc[p], d) for p, d in par[i]]
        # VIEW of the policy
        if level in ("L0", "L0star"): d = [x[2] for x in real]; view = [(tref, 0, sum(d) if l0agg == "sum" else max(d))]; vtot = sum(d)
        else: view = real; vtot = None
        best = None
        cand = []
        for v in range(V):
            est = max(t + b * U[l][v] for t, l, b in view); ret = back[i] * U[v][0]
            up = vtot if vtot is not None else sum(b for _, l, b in view if l == 0)
            e = (P.comp - P.idle) * wi + P.rx * sum(b * U[l][0] for _, l, b in view if l) if v == 0 else P.tx * up * U[0][v] + P.rx * ret
            if insertion: s = _slot(slots[v], est, wi / sp[v])
            else: s = max(av[v], est)
            F = s + wi / sp[v] + ret; cand.append((v, est, ret, e, F))
        if fam == "F2":                                 # step 1: tier, by the task's own cost, ignoring queues
            bt = None
            for t in sorted(set(tier)):
                c = min(((x[1] - tref + wi / sp[x[0]] + (O[i][t] if O else x[2])) if lam == 1.0 else (x[3] + (O[i][t] - P.rx * x[2] if O else 0.0))) for x in cand if tier[x[0]] == t)
                k = (c, -sp[tier.index(t)], t); bt = k if bt is None or k < bt else bt
            cand = [x for x in cand if tier[x[0]] == bt[2]]
        for v, est, ret, e, F in cand:
            k = (lam * (F - tref) / wn + (1 - lam) * e / (P.comp * wn), F, -sp[v], v) if fam == "F1" else (F, -sp[v], v)
            if best is None or k < best[0]: best = (k, v)
        v = best[1]; rdy = max(t + b * U[l][v] for t, l, b in real); d = wi / sp[v]
        s = _slot(slots[v], rdy, d) if insertion else max(av[v], rdy); f = s + d; ret = back[i] * U[v][0]
        if insertion: slots[v].append((s, f)); slots[v].sort()
        av[v] = max(av[v], f); loc[i] = v; fin[i] = f + ret if star else f; mk = max(mk, f + ret)
        if any(s < fin[p] - 1e-6 * (1 + fin[p]) for p, _ in par[i]): raise AssertionError("precedence")
        if v == 0: nl += 1; dev += wi; rx += sum(b * U[l][0] for _, l, b in real if l)
        else: tx += sum(b * U[0][v] for _, l, b in real if l == 0); rx += ret
        if trace is not None: trace.append((i, v, s, f))
        if heap is not None:
            for c, _ in chi[i]:
                tr[c] = max(tr[c], fin[i]); rem[c] -= 1
                if not rem[c]: heapq.heappush(heap, (tr[c], -w[c], c))
    return mk, P.comp * dev + P.tx * tx + P.rx * rx + P.idle * max(mk - dev, 0.0), nl / n


def _slot(S, rdy, d):
    """Earliest gap (HEFT insertion)."""
    if not S or rdy + d <= S[0][0]: return rdy
    for (_, e), (b, _) in zip(S, S[1:]):
        if max(rdy, e) + d <= b: return max(rdy, e)
    return max(rdy, S[-1][1])


def regret(I, plat, level, fam="F1", power=THAIR, base="L1", **k):
    """r_M (lam=1) and dE (lam=0) of a level against base; dE is divided by the energy of running everything on the device."""
    a, b = simulate(I, plat, level, 1.0, fam, power, **k)[0], simulate(I, plat, base, 1.0, fam, power, **k)[0]
    x, y = simulate(I, plat, level, 0.0, fam, power, **k)[1], simulate(I, plat, base, 0.0, fam, power, **k)[1]
    return a / b - 1 if b > 0 else 0.0, (x - y) / ((power.comp) * sum(I["w"]))
