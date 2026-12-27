"""Development set (WfInstances): main grid, tau, AUC, tail map, RQ3, energy.
Usage: python run_development.py WFINSTANCES_ROOT OUT [grid|tau|auc|map|rq3|energy ...]   (default: all parts, in this order)"""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
import n03sim as X
from analysis import runs as Q, stats as S


def files(root): return sorted((p.relative_to(root).as_posix() for p in root.rglob("*.json") if not p.relative_to(root).as_posix().startswith("helloworld")), key=lambda r: -(root / r).stat().st_size)


def job(a):
    root, rel, part = a; I = X.load(Path(root) / rel)
    if not Q.usable(I): return []
    h = dict(file=rel, app=X.app_key(rel))
    if part == "grid": F = X.shape_features(I); return [{**h, **Q.time_cell(I, k, m), **F} for k in ("3T", "2T") for m in Q.MB]
    if part == "energy": return [{**h, **r} for k in ("3T", "2T") for m in Q.MB for r in Q.energy_cell(I, k, m)]
    return [{**h, **r} for r in Q.scaled_cells(I)] + [{**h, "norm": k, "ratio": v} for k, v in Q.normalisers(I).items()]


def simulate(root, out, part):
    with ProcessPoolExecutor(7) as ex: rows = [r for q in ex.map(job, [(str(root), f, part) for f in files(root)], chunksize=1) for r in q]
    d = pd.DataFrame(rows); d = d.sort_values([c for c in ("file", "plat", "mbps", "power", "norm", "target") if c in d], kind="stable"); d.to_csv(out / f"dev_{part}.csv", index=False); return len(d)


def tau(out):
    d = pd.read_csv(out / "dev_grid.csv"); R = []
    for pl, ix, y in (("3T", "ccrE", "rM_L0_F1"), ("3T", "ccrE", "rM_L0_F2"), ("3T", "ccrE", "rM_L0star_F1"), ("2T", "ccrE", "rM_L0_F1"), ("3T", "ccrEff", "rM_L0_F1"), ("3T", "idxM", "rM_L0_F1")):
        g = d[d.plat == pl]; A = [h for _, h in g.groupby("app")]; V = lambda h, c: h.pivot(index="file", columns="mbps", values=c)[list(Q.MB)].to_numpy()
        R.append(dict(zip(("plat", "index", "label", "a", "tau", "held_out_miss", "held_out_specificity", "held_out_tau_min", "held_out_tau_max"), (pl, ix, y) + S.choose_tau([V(h, ix) for h in A], [V(h, y) >= .05 for h in A]))))
    pd.DataFrame(R).to_csv(out / "dev_tau.csv", index=False)


def auc_cell(a):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import LeaveOneGroupOut, StratifiedKFold
    out, pl, mb, y = a; d = pd.read_csv(Path(out) / "dev_grid.csv"); g = d[(d.plat == pl) & (d.mbps == mb)].reset_index(drop=True); t = (g[y] >= .05).to_numpy(float); apps, k = np.unique(g.app, return_inverse=True); w = 1 / np.bincount(k)[k]
    def cv(split):
        s = np.full(len(g), .5)
        for tr, te in split:
            if len(set(t[tr])) > 1: s[te] = RandomForestClassifier(200, min_samples_leaf=5, random_state=0).fit(g.loc[tr, S.FEAT], t[tr]).predict_proba(g.loc[te, S.FEAT])[:, 1]
        return s
    s = {c: g[c].to_numpy() for c in ("ccrE", "ccrEff", "idxM")}; s["shapeRF"] = cv(LeaveOneGroupOut().split(g, groups=k)); M = np.random.default_rng(0).multinomial(len(apps), [1 / len(apps)] * len(apps), 2000)
    r = dict(plat=pl, mbps=mb, target=y, share_ge5=(t * w).sum() / w.sum()); bs = {}
    for c, x in s.items(): r[c] = S.aucw(t, x, w); bs[c] = np.array([S.aucw(t, x, w * m[k]) for m in M]); r[c + "_lo"], r[c + "_hi"] = np.nanpercentile(bs[c], [2.5, 97.5])
    for c in ("ccrEff", "idxM", "shapeRF"): z = bs["ccrE"] - bs[c]; r["d_ccrE_" + c] = r["ccrE"] - r[c]; r[f"d_ccrE_{c}_lo"], r[f"d_ccrE_{c}_hi"] = np.nanpercentile(z, [2.5, 97.5])
    if y == "rM_L0_F1" and min(t.sum(), len(t) - t.sum()) >= 5:
        x = cv(StratifiedKFold(5, shuffle=True, random_state=0).split(g, t)); r["shapeRF_random_split"] = S.aucw(t, x, w); r["shapeRF_random_split_unweighted"] = S.aucw(t, x, np.ones(len(t))); r["shapeRF_unweighted"] = S.aucw(t, s["shapeRF"], np.ones(len(t)))
    return r


def auc(out):
    with ProcessPoolExecutor(7) as ex: R = list(ex.map(auc_cell, [(str(out), p, m, y) for y in ("rM_L0_F1", "rM_L0_F2", "rM_L0star_F1") for p in ("3T", "2T") for m in Q.MB]))
    pd.DataFrame(R).to_csv(out / "dev_auc.csv", index=False)


def tail(d, y, thr=.05):
    """Per cell: application-weighted share >= thr, median and 90th percentile of r_M over applications' weighted instances, with application bootstrap."""
    A = [h[y].to_numpy() for _, h in d.groupby("app")]
    def q(v, p):
        x = np.concatenate(v); w = np.concatenate([np.full(len(a), 1 / len(a)) for a in v]); o = np.argsort(x); return float(x[o][np.searchsorted(np.cumsum(w[o]), p * w.sum() - 1e-9)])
    r = {}
    for n, f in (("share", lambda v: float(np.mean([(a >= thr).mean() for a in v]))), ("median", lambda v: q(v, .5)), ("q90", lambda v: q(v, .9))): r[n] = f(A); r[n + "_lo"], r[n + "_hi"] = S.boot_apps(A, f)
    return r


def tail_map(out):
    d = pd.read_csv(out / "dev_grid.csv"); R = [dict(plat=p, mbps=m, compare=c, family=f, **tail(g, f"{c}_{f}")) for (p, m), g in d.groupby(["plat", "mbps"]) for c in ("rM_L0", "rM_L0star", "rL1_L2") for f in Q.FAMS]
    pd.DataFrame(R).to_csv(out / "dev_map.csv", index=False)


def rq3(out):
    d = pd.read_csv(out / "dev_rq3.csv"); g = pd.read_csv(out / "dev_grid.csv"); R = []
    for (n, c), h in d[d.target.notna()].groupby(["norm", "target"]): v = h[h.rM.notna()]; R.append(dict(part="scaled to a target CCR", norm=n, target=c, instances=len(v), undefined=int(h.rM.isna().sum()), apps=v.app.nunique(), median_bandwidth_mbps=v.mbps.median(), **tail(v, "rM"), instance_median=v.rM.median()))
    rat = d[d.target.isna()].pivot(index="file", columns="norm", values="ratio")
    for m in Q.MB:
        h = g[(g.plat == "3T") & (g.mbps == m)].set_index("file").join(rat); w = 1 / h.groupby("app")["mbps"].transform("size"); t = (h.rM_L0_F1 >= .05).astype(float)
        for n in ("mean", "median", "total"): R.append(dict(part="AUC at a fixed bandwidth", norm=n, target=m, instances=int(h[n].notna().sum()), undefined=int(h[n].isna().sum()), auc=S.aucw(t.to_numpy(), h[n].fillna(0).to_numpy(), w.to_numpy())))
    pd.DataFrame(R).to_csv(out / "dev_rq3_table.csv", index=False)


def energy(out):
    d = pd.read_csv(out / "dev_energy.csv"); R = []
    for (p, m, s), g in d.groupby(["plat", "mbps", "power"]):
        for y in ("dE_L0", "dE_L0star"):
            A = [h[y].to_numpy() for _, h in g.groupby("app")]; f = lambda v: float(np.mean([a.mean() for a in v])); lo, hi = S.boot_apps(A, f)
            R.append(dict(plat=p, mbps=m, power=s, compare=y, mean=f(A), lo=lo, hi=hi, share_saves=float(np.mean([(a < -1e-6).mean() for a in A])), share_costs=float(np.mean([(a > 1e-6).mean() for a in A])), share_ge5=float(np.mean([(a >= .05).mean() for a in A]))))
    pd.DataFrame(R).to_csv(out / "dev_energy_table.csv", index=False)


if __name__ == "__main__":
    root, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    for part in sys.argv[3:] or ["grid", "tau", "auc", "map", "rq3", "energy"]:
        t = time.time()
        if part in ("grid", "rq3", "energy"): simulate(root, out, part)
        if part != "grid": {"tau": tau, "auc": auc, "map": tail_map, "rq3": rq3, "energy": energy}[part](out)
        print(part, "done", round(time.time() - t), "s", flush=True)
