"""Confirmation set: conversion, primary, secondary, descriptive and sensitivity analyses, in the order of PREREG.md.
Usage: python run_confirmation.py --raw RAW --dev-grid dev_grid.csv --out OUT
       python run_confirmation.py --instances DIR --manifest FILE --dev-grid ... --out OUT     (skips conversion; used for the rehearsal on development data)"""
import argparse, json, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
import n03sim as X
from analysis import runs as Q, stats as S
from convert.convert import convert

TAU = {"P2": 0.0195, "F2": 0.0129, "L0star": 0.0049, "2T": 0.0603, "ccrEff": 0.0098, "idxM": 0.0562}


def job(a):
    path, app, part, k = a
    try:
        I = X.load(path)
        if not Q.usable(I): raise ValueError("no edge or no runtime")
        if part == "time": r = [Q.time_cell(I, *k)]
        elif part == "energy": r = Q.energy_cell(I, *k)
        elif part == "sens": r = Q.sensitivity_cells(I)
        else: r = [X.shape_features(I)]
        return part, [dict(app=app, **x) for x in r], None
    except Exception as e: return part, [], (app, f"{type(e).__name__}: {str(e)[:80]}")


def main():
    p = argparse.ArgumentParser()
    for a in ("--raw", "--instances", "--manifest", "--dev-grid", "--out"): p.add_argument(a)
    a = p.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    man = json.load(open(a.manifest or Path(__file__).parent / "convert/apps.json")); conf, extra = man["confirmation"], man["sensitivity_only"]; both = {**conf, **extra}
    if a.instances: inst, log = Path(a.instances), {}
    else: inst = out / "instances"; log = convert(a.raw, inst, both)
    jobs = [(str(inst / f"{x}.json"), x, part, k) for x in both for part, k in [("time", (k, m)) for k in ("3T", "2T") for m in Q.MB] + [("energy", (k, m)) for k in ("3T", "2T") for m in Q.MB] + [("sens", None), ("shape", None)] if (inst / f"{x}.json").exists()]
    jobs.sort(key=lambda j: -Path(j[0]).stat().st_size); R = {"time": [], "energy": [], "sens": [], "shape": []}; bad = {x: log[x]["error"] if "error" in log.get(x, {}) else "no instance file" for x in both if not (inst / f"{x}.json").exists()}
    with ProcessPoolExecutor(7) as ex:
        for part, rows, e in ex.map(job, jobs):
            R[part] += rows
            if e: bad[e[0]] = e[1]
    D = {k: pd.DataFrame([r for r in v if r["app"] not in bad]) for k, v in R.items()}
    for k, v in D.items(): v.to_csv(out / f"conf_{k}.csv", index=False)
    d = D["time"]; A = [x for x in conf if x in set(d.app)]; res = dict(applications=len(conf), run=len(A), missing=bad, conversion=log)
    res["task_count_mismatch"] = [x for x in A if conf[x].get("n_tasks") not in (None, int(D["shape"].set_index("app").n_tasks[x]))]
    def V(col, plat="3T", apps=A): return d[d.plat == plat].pivot(index="app", columns="mbps", values=col).loc[apps, list(Q.MB)].to_numpy()
    def screen(col, ix, tau, plat="3T", apps=A, thr=.05): return S.screen_test(V(col, plat, apps) >= thr, V(ix, plat, apps) >= tau)
    # --- primary
    y = V("rM_L0_F1") >= .05; k = int(y[:, 2].sum()); res["P1"] = dict(count=k, n=len(A), binomial_p=S.binom_tail(k, len(A), .10), ci=S.boot_apps([v for v in y[:, 2:3].astype(float)], lambda v: float(np.mean(v)), 10000)); res["P1"]["pass"] = k >= 5
    res["P2"] = screen("rM_L0_F1", "ccrE", TAU["P2"]); res["P2"]["status"] = "tested" if res["P1"]["pass"] else "descriptive only, P1 failed"
    # --- secondary
    s1 = {"S1 F2": screen("rM_L0_F2", "ccrE", TAU["F2"]), "S1 L0star": screen("rM_L0star_F1", "ccrE", TAU["L0star"]), "S1 2T": screen("rM_L0_F1", "ccrE", TAU["2T"], "2T")}
    s3 = {"S3 CCR_eff": screen("rM_L0_F1", "ccrEff", TAU["ccrEff"]), "S3 idxM": screen("rM_L0_F1", "idxM", TAU["idxM"])}
    from sklearn.ensemble import RandomForestClassifier
    g = pd.read_csv(a.dev_grid); g = g[g.plat == "3T"]; sh = D["shape"].set_index("app"); rf = []
    for m in Q.MB: h = g[g.mbps == m]; rf.append(RandomForestClassifier(200, min_samples_leaf=5, random_state=0).fit(h[S.FEAT], (h.rM_L0_F1 >= .05).astype(float)).predict_proba(sh.loc[A, S.FEAT])[:, 1])
    ix = {c: V(c) for c in ("ccrE", "ccrEff", "idxM")}; ix["shapeRF"] = np.array(rf).T; auc, boot = S.auc_cells(y, ix); s2 = {}
    for c in ("ccrEff", "idxM", "shapeRF"): q, ci = S.boot_diff(boot["ccrE"], boot[c]); s2[f"S2 ccrE - {c}"] = dict(diff=auc["ccrE"]["mean"] - auc[c]["mean"], ci=ci, p=q)
    adj = S.holm({**{k: v["perm_p"] for k, v in {**s1, **s3}.items()}, **{k: v["p"] for k, v in s2.items()}})
    for k, v in {**s1, **s3}.items(): v["holm_p"] = adj[k]; v["pass"] = bool(adj[k] <= .05 and v["b_miss"] and v["c_spec"])
    for k, v in s2.items(): v["holm_p"] = adj[k]
    for v in auc.values(): v["per_bandwidth"] = {Q.MB[b]: x for b, x in v["per_bandwidth"].items()}
    res["secondary"] = {**s1, **s2, **s3}; res["auc"] = auc
    # --- descriptive
    dd = d[d.app.isin(A)]; res["tail"] = [dict(plat=pl, mbps=int(m), compare=c, family=f, share_ge5=float((h[f"{c}_{f}"] >= .05).mean()), median=float(h[f"{c}_{f}"].median()), q90=float(h[f"{c}_{f}"].quantile(.9))) for (pl, m), h in dd.groupby(["plat", "mbps"]) for c in ("rM_L0", "rM_L0star", "rL1_L2") for f in Q.FAMS]
    e = D["energy"]; e = e[e.app.isin(A)]; res["energy"] = [dict(plat=pl, mbps=int(m), power=s, compare=c, mean=float(h[c].mean()), median=float(h[c].median()), saves=int((h[c] < -1e-6).sum()), costs=int((h[c] > 1e-6).sum())) for (pl, m, s), h in e.groupby(["plat", "mbps", "power"]) for c in ("dE_L0", "dE_L0star")]
    # --- sensitivity
    n = sh.n_tasks; sub = {"with three near-complete applications": A + [x for x in extra if x in set(d.app)], "without applications under 10 tasks": [x for x in A if n[x] >= 10], "without taskvine-dv3": [x for x in A if x != "taskvine-dv3"], "biomedical only": [x for x in A if conf[x].get("domain") == "biomedical"], "other domains only": [x for x in A if conf[x].get("domain") != "biomedical"]}
    z = {}
    def rec(name, t, q, i100=2): z[name] = dict(P1_count=int(t[:, i100].sum()) if i100 is not None else None, **S.screen_test(t, q))
    for name, B in sub.items():
        if B: rec(name, V("rM_L0_F1", apps=B) >= .05, V("ccrE", apps=B) >= TAU["P2"])
    for thr in (.02, .10): rec(f"loss threshold {thr:.0%}", V("rM_L0_F1") >= thr, V("ccrE") >= TAU["P2"])
    s = D["sens"]; s = s[s.app.isin(A)]
    for name, h in s.groupby("scenario"): c = sorted(h.mbps.unique()); t = h.pivot(index="app", columns="mbps", values="rM").loc[A, c].to_numpy() >= .05; rec(name, t, h.pivot(index="app", columns="mbps", values="ccrE").loc[A, c].to_numpy() >= TAU["P2"], 2 if len(c) == 4 else 0)
    res["sensitivity"] = z
    # --- per application
    T = []; ce, rm = V("ccrE"), V("rM_L0_F1")
    for i, x in enumerate(A):
        r = dict(app=x, n_tasks=int(n[x]), domain=conf[x].get("domain"))
        for b, m in enumerate(Q.MB): fl = ce[i, b] >= TAU["P2"]; r.update({f"rM_{m}": rm[i, b], f"positive_{m}": bool(y[i, b]), f"ccrE_{m}": ce[i, b], f"rule_{m}": "keep" if fl else "ignore", f"correct_{m}": bool(fl == y[i, b])})
        T.append(r)
    pd.DataFrame(T).to_csv(out / "conf_applications.csv", index=False); json.dump(res, open(out / "conf_results.json", "w"), indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v))
    print("applications run", len(A), "of", len(conf), "| missing", bad, "| seconds", round(time.time() - t0))


if __name__ == "__main__": main()
