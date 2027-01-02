"""Exploratory, run after the test set was opened: loss r_M when links have finite capacity (three-tier, F1, lambda = 1, L0 against L1).
Usage: python post_lock/run_contention.py dev  WFINSTANCES_ROOT OUT     (checks T1, T3, T4 and model M1 on the development set)
       python post_lock/run_contention.py test INSTANCES_DIR OUT        (M1, M2, D1, D10 on the 17 unseen applications)
The rule and its threshold are the locked ones. D1 and D10 are M1 plus a start-up delay of 1 s or 10 s, illustrative values without a source."""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / "post_lock")]
import numpy as np, pandas as pd
import n03sim as X
from analysis import runs as Q, stats as S
from contention import replay, schedule
from run_development import files

TAU, LIMIT = 0.0195, 300.0
MODELS = {"M1": ("M1", 0.0), "M2": ("M2", 0.0), "D1": ("M1", 1.0), "D10": ("M1", 10.0)}


def job(a):
    path, name, app, models, limit = a; I = X.load(path)
    if not Q.usable(I): return []
    out = []; t0 = time.time(); skip = False
    for mb in Q.MB:
        R = mb * X.MBPS; P = X.platform("3T", R); r = dict(file=name, app=app, mbps=mb, ccrE=X.ccr_e(I, R)); mk = {}
        for l in ("L0", "L1"):
            m, s = schedule(X.simulate, I, P, l); mk["base", l] = m; r[f"mk_base_{l}"] = m
            z = replay(I, P, R, s, "none")[0]; r[f"T1_{l}"] = abs(z - m) / m if m else abs(z - m)                       # T1: no sharing = locked simulator
            node = dict(s); U = P[2]
            want = sum(I["entry"][i] for i, v in s if v) + sum(I["exit"][i] for i, v in s if v) + sum(d for i, v in s for p, d in I["par"][i] if U[node[p]][v] > 0)
            for k in models:
                if skip: continue
                try: c, snt, dlv = replay(I, P, R, s, *MODELS[k], deadline=t0 + limit if limit else None)
                except TimeoutError: skip = True; continue
                mk[k, l] = c; r[f"mk_{k}_{l}"] = c; r[f"T3_{k}_{l}"] = (c - m) / m if m else c - m                         # T3: must not be negative
                r[f"T4_{k}_{l}"] = max(abs(snt - want), abs(dlv - want)) / max(want, 1.0)                                     # T4: bytes delivered = bytes sent
        for k in ("base",) + tuple(models):
            if (k, "L0") in mk and (k, "L1") in mk: r[f"rM_{k}"] = mk[k, "L0"] / mk[k, "L1"] - 1
        out.append(r)
    for r in out: r["timed_out"] = skip; r["seconds"] = time.time() - t0
    return out


def checks(d):
    c = lambda p: d[[x for x in d if x.startswith(p)]]
    return dict(rows=len(d), instances=int(d.file.nunique()), T1_max_rel_error=float(c("T1_").max().max()), T3_min_rel_change=float(c("T3_").min().min()), T4_max_rel_error=float(c("T4_").max().max()),
                timed_out=sorted(d[d.timed_out].file.unique()))


def run(jobs):
    with ProcessPoolExecutor(7) as ex: return pd.DataFrame([r for q in ex.map(job, jobs, chunksize=1) for r in q]).sort_values(["app", "file", "mbps"], kind="stable").reset_index(drop=True)


def dev(root, out):
    d = run([(str(root / f), f, X.app_key(f), ("M1",), LIMIT) for f in files(root)]); d.to_csv(out / "contention_dev.csv", index=False); c = checks(d)
    g = pd.read_csv(ROOT / "results/development/dev_grid.csv"); g = g[g.plat == "3T"].set_index(["file", "mbps"]).rM_L0_F1; b = d.set_index(["file", "mbps"]).rM_base
    c["max_abs_diff_to_dev_grid"] = float((b - g).abs().max()); c["same_cells_as_dev_grid"] = bool(set(b.index) == set(g.index))
    c["pass"] = bool(c["T1_max_rel_error"] <= 1e-9 and c["T3_min_rel_change"] >= -1e-9 and c["T4_max_rel_error"] <= 1e-9)
    json.dump(c, open(out / "contention_dev_checks.json", "w"), indent=1); print(json.dumps(c, indent=1))
    h = d[~d.timed_out].copy(); h["w"] = 1 / h.groupby(["app", "mbps"]).file.transform("size"); T = []
    for k in ("base", "M1"):
        y, f = h[f"rM_{k}"] >= .05, h.ccrE >= TAU; W = lambda m: h.w[m].sum()
        T.append(dict(model=k, mbps="all", share_harmed=W(y) / W(h.w > 0), miss=W(y & ~f) / W(y), specificity=W(~y & ~f) / W(~y)))
        for m in Q.MB: q = h.mbps == m; v = h[q].sort_values(f"rM_{k}"); cw = v.w.cumsum() / v.w.sum(); T.append(dict(model=k, mbps=m, share_harmed=W(y & q) / W(q), median_rM=float(v[f"rM_{k}"].iloc[int((cw < .5 - 1e-12).sum())]), miss=W(y & ~f & q) / W(y & q), specificity=W(~y & ~f & q) / W(~y & q)))
    T = pd.DataFrame(T); T.to_csv(out / "contention_dev_summary.csv", index=False); print(T.round(4).to_string())
    print("seconds: max per instance", round(d.seconds.max(), 1))


def test(inst, out):
    conf = json.load(open(ROOT / "convert/apps.json"))["confirmation"]; ks = tuple(MODELS)
    d = run([(str(inst / f"{a}.json"), a, a, ks, None) for a in conf]); d.to_csv(out / "contention_test.csv", index=False); c = checks(d)
    o = pd.read_csv(ROOT / "results/confirmation/conf_time.csv"); o = o[o.plat == "3T"].set_index(["app", "mbps"]); b = d.set_index(["app", "mbps"])
    c["max_abs_diff_to_locked_rM"] = float((b.rM_base - o.rM_L0_F1.reindex(b.index)).abs().max()); c["max_abs_diff_to_locked_ccrE"] = float((b.ccrE - o.ccrE.reindex(b.index)).abs().max())
    A = list(conf); V = lambda col: d.pivot(index="app", columns="mbps", values=col).loc[A, list(Q.MB)].to_numpy(); f = V("ccrE") >= TAU; y0 = V("rM_base") >= .05; res = dict(checks=c, models={})
    for k in ("base",) + ks:
        r = V(f"rM_{k}"); y = r >= .05; s = S.screen_test(y, f); ch = 100 * (r - V("rM_base")); q = np.percentile(ch, [25, 50, 75])
        res["models"][k] = dict(harmed_at_100=int(y[:, 2].sum()), harmed_by_bandwidth=dict(zip(map(str, Q.MB), map(int, y.sum(0)))), median_rM_100=float(np.median(r[:, 2])), missed=int((y & ~f).sum()), recognised=int((~y & ~f).sum()), **s,
                                to_harmful=int((y & ~y0).sum()), to_harmless=int((~y & y0).sum()), change_pp_q1=float(q[0]), change_pp_median=float(q[1]), change_pp_q3=float(q[2]), change_pp_min=float(ch.min()), change_pp_max=float(ch.max()))
    json.dump(res, open(out / "contention_test_results.json", "w"), indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v))
    pd.DataFrame(res["models"]).T.to_csv(out / "contention_test_summary.csv", index_label="model")
    w = d.pivot(index="app", columns="mbps", values=["rM_base"] + [f"rM_{k}" for k in ks]).loc[A]; w.columns = [f"{a}_{m}" for a, m in w.columns]; w.to_csv(out / "contention_test_apps.csv")
    print(json.dumps(c, indent=1)); print(pd.DataFrame(res["models"]).to_string()); print((100 * w).round(1).to_string())


if __name__ == "__main__":
    out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True); {"dev": dev, "test": test}[sys.argv[1]](Path(sys.argv[2]), out)
