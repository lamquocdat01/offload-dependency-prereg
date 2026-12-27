"""WfFormat -> graph. Adds 'out' (total bytes of all outputs) and the declared parent-child pairs needed by CCR_eff."""
import json


def app_key(rel):
    p = rel.split("/")
    if len(p) == 2: return p[0] + "/(root)"
    if p[0] == "nextflow" and p[1] == "legacy": return "nextflow/legacy/" + p[-1].split("-")[0]
    return "/".join(p[:-1])


def make(w, edges, entry, exit_, out=None):
    """edges: {(parent, child): bytes}. Checks for cycles; returns the instance dict."""
    n = len(w); par = [[] for _ in w]; chi = [[] for _ in w]
    for (p, c), d in edges.items(): par[c].append((p, d)); chi[p].append((c, d))
    deg = [len(x) for x in par]; q = [i for i in range(n) if not deg[i]]; topo = []
    while q:
        i = q.pop(); topo.append(i)
        for c, _ in chi[i]:
            deg[c] -= 1
            if not deg[c]: q.append(c)
    if len(topo) != n: raise ValueError("cycle")
    return dict(n=n, w=[float(x) for x in w], par=par, chi=chi, entry=list(entry), exit=list(exit_), topo=topo, n_edges=len(edges), out=list(out) if out else None)


def load(path):
    j = json.load(open(path, encoding="utf-8"))["workflow"]; T = j["specification"]["tasks"]
    ix = {t["id"]: i for i, t in enumerate(T)}; rt = {t["id"]: t.get("runtimeInSeconds") for t in j["execution"]["tasks"]}
    sz = {f["id"]: float(f.get("sizeInBytes") or 0) for f in j["specification"].get("files", [])}
    w = [max(float(rt.get(t["id"]) or 0), 0.0) for t in T]; prod = {}
    for i, t in enumerate(T):
        for f in t.get("outputFiles") or []: prod.setdefault(f, i)
    E = {}; en = [0.0] * len(T); used = set()
    for c, t in enumerate(T):
        for f in t.get("inputFiles") or []:
            p = prod.get(f)
            if p is None: en[c] += sz.get(f, 0.0)
            elif p != c: used.add(f); E[(p, c)] = E.get((p, c), 0.0) + sz.get(f, 0.0)
        for q in t.get("parents") or []:
            if q in ix and ix[q] != c: E.setdefault((ix[q], c), 0.0)
    ex = [sum(sz.get(f, 0.0) for f in t.get("outputFiles") or [] if prod.get(f) == i and f not in used) for i, t in enumerate(T)]
    I = make(w, E, en, ex, [sum(sz.get(f, 0.0) for f in t.get("outputFiles") or []) for t in T])
    # inputs of CCR_eff (definition of the IoTCCT artifact)
    inp = [set(t.get("inputFiles") or []) for t in T]; ne = 0; by = 0.0
    for i, t in enumerate(T):
        o = set(t.get("outputFiles") or [])
        for c in t.get("children") or []:
            if c in ix: ne += 1; by += sum(sz.get(f, 0.0) for f in o & inp[ix[c]])
    I["ccr_parts"] = (ne, by, sum(max(x, 1e-3) for x in w) / len(w))
    return I


def shape_features(I):
    n, par, chi, w = I["n"], I["par"], I["chi"], I["w"]; lev = [0] * n; cp = [0.0] * n; wd = {}
    for i in I["topo"]:
        lev[i] = 1 + max((lev[p] for p, _ in par[i]), default=0); cp[i] = w[i] + max((cp[p] for p, _ in par[i]), default=0.0); wd[lev[i]] = wd.get(lev[i], 0) + 1
    s = sum(w); m = s / n
    return dict(n_tasks=n, depth=max(lev), max_width=max(wd.values()), parallelism=n / max(lev), edge_density=I["n_edges"] / n,
                chain_ratio=sum(len(par[i]) <= 1 and len(chi[i]) <= 1 for i in range(n)) / n, max_fan_in=max(map(len, par)), max_fan_out=max(map(len, chi)),
                runtime_cv=(sum((x - m) ** 2 for x in w) / n) ** .5 / m if m > 0 else 0.0, cp_ratio=max(cp) / s if s > 0 else 1.0)
