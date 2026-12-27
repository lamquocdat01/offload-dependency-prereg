"""Statistics fixed by the pre-registration. The application is the unit everywhere."""
import math
import numpy as np

FEAT = ["n_tasks", "depth", "max_width", "parallelism", "edge_density", "chain_ratio", "max_fan_in", "max_fan_out", "runtime_cv", "cp_ratio"]
GRID, LEVELS = np.logspace(-6, 3, 901), np.arange(0, .1001, .01)


def aucw(t, x, w):
    """Weighted AUC, ties count one half."""
    u, k = np.unique(x, return_inverse=True); p = np.bincount(k, w * t, len(u)); q = np.bincount(k, w * (1 - t), len(u)); P, Q = p.sum(), q.sum()
    return np.nan if P <= 0 or Q <= 0 else (p * (np.cumsum(q) - q / 2)).sum() / P / Q


def binom_tail(k, n, p): return sum(math.comb(n, i) * p**i * (1 - p)**(n - i) for i in range(k, n + 1))


def choose_tau(X, T):
    """TAU_PROCEDURE_P1. X, T: per application, arrays instance x bandwidth (index, positive). Returns (a, tau, held-out miss, held-out specificity, held-out range)."""
    n = len(X); M = np.array([[(t & (x < g)).sum() / len(x) for g in GRID] for x, t in zip(X, T)]); pos = np.array([t.sum() / len(t) for t in T])
    def tau(ids, a):
        ok = np.where(M[ids].sum(0) / max(pos[ids].sum(), 1e-12) <= a + 1e-12)[0]; return ok[-1] if len(ok) else 0
    ids, best = list(range(n)), None
    for a in LEVELS:
        th = [tau([j for j in ids if j != i], a) for i in ids]; m = sum(M[i][th[i]] for i in ids) / max(pos.sum(), 1e-12)
        if best is None or m <= .10 + 1e-12: best = (a, tau(ids, a), m, th)
    a, k, m, th = best; neg = sum((~t).sum() / len(t) for t in T); spec = sum(((x < GRID[h]) & ~t).sum() / len(t) for x, t, h in zip(X, T, th)) / neg
    return float(a), float(GRID[k]), float(m), float(spec), float(GRID[min(th)]), float(GRID[max(th)])


def rates(t, p):
    """t, p: application x case, True = positive / flagged 'cannot be ignored'. Miss rate, specificity."""
    return ((t & ~p).sum() / t.sum() if t.any() else np.nan), ((~t & ~p).sum() / (~t).sum() if (~t).any() else np.nan)


def screen_test(t, p, n_perm=9999, n_boot=10000, seed=1):
    """The P2 criterion: permutation p for J moving whole applications, miss rate, specificity, with bootstrap intervals."""
    K = len(t); r = dict(n_apps=K, positives=int(t.sum()), negatives=int((~t).sum())); mi, sp = rates(t, p); r.update(miss=mi, specificity=sp, J=sp - mi, perm_p=np.nan)
    rng = np.random.default_rng(seed)
    if t.any() and not t.all():
        ge = 0
        for s in range(0, n_perm, 1000):
            m = min(1000, n_perm - s); tt = t[np.argsort(rng.random((m, K)), 1)]
            j = (tt & p).sum((1, 2)) / t.sum() - (~tt & p).sum((1, 2)) / (~t).sum(); ge += int((j >= sp - mi - 1e-12).sum())
        r["perm_p"] = (1 + ge) / (n_perm + 1)
        M = rng.multinomial(K, [1 / K] * K, n_boot)
        with np.errstate(all="ignore"):
            bm = M @ (t & ~p).sum(1) / (M @ t.sum(1)); bs = M @ (~t & ~p).sum(1) / (M @ (~t).sum(1))
        for k, v in (("miss", bm), ("specificity", bs), ("J", bs - bm)): r[k + "_lo"], r[k + "_hi"] = np.nanpercentile(v, [2.5, 97.5])
    r["a_perm"] = bool(r["perm_p"] <= .05); r["b_miss"] = bool(mi <= .20); r["c_spec"] = bool(sp >= .50); r["pass"] = r["a_perm"] and r["b_miss"] and r["c_spec"]
    return r


def auc_cells(t, s, n_boot=10000, seed=2):
    """t: application x bandwidth labels; s: {index: application x bandwidth}. AUC per bandwidth and its mean over bandwidths with both classes, with paired bootstrap."""
    K, B = t.shape; use = [b for b in range(B) if t[:, b].any() and not t[:, b].all()]; M = np.random.default_rng(seed).multinomial(K, [1 / K] * K, n_boot); out, boot = {}, {}
    for k, x in s.items():
        obs = [aucw(t[:, b].astype(float), x[:, b], np.ones(K)) for b in use]; Z = np.full((n_boot, len(use)), np.nan)
        for c, b in enumerate(use):
            pos, neg = np.where(t[:, b])[0], np.where(~t[:, b])[0]; W = (x[pos, b][:, None] > x[neg, b][None]) + .5 * (x[pos, b][:, None] == x[neg, b][None])
            num = np.einsum("ri,ij,rj->r", M[:, pos], W, M[:, neg]); den = M[:, pos].sum(1) * M[:, neg].sum(1)
            Z[:, c] = np.where(den > 0, num / np.maximum(den, 1), np.nan)
        with np.errstate(all="ignore"): boot[k] = np.array([np.nanmean(z) if np.isfinite(z).any() else np.nan for z in Z])
        out[k] = dict(per_bandwidth=dict(zip(use, obs)), mean=float(np.mean(obs)) if obs else np.nan, ci=[float(v) for v in np.nanpercentile(boot[k], [2.5, 97.5])] if obs else None)
    return out, boot


def boot_diff(a, b):
    """Two-sided paired bootstrap p-value and interval for a - b."""
    d = a - b; d = d[np.isfinite(d)]; n = len(d); p = min(1.0, 2 * min((d <= 0).sum() + 1, (d >= 0).sum() + 1) / (n + 1)); return float(p), [float(v) for v in np.percentile(d, [2.5, 97.5])]


def holm(p):
    """Holm-adjusted p-values for {name: p}; a missing p counts as 1."""
    q = sorted(((1.0 if v is None or np.isnan(v) else v), k) for k, v in p.items()); out, run = {}, 0.0
    for i, (v, k) in enumerate(q): run = max(run, min(1.0, (len(q) - i) * v)); out[k] = run
    return out


def boot_apps(values, stat, n_boot=2000, seed=3):
    """Interval for stat(list of per-application arrays) by resampling applications."""
    rng = np.random.default_rng(seed); K = len(values); b = [stat([values[i] for i in rng.integers(K, size=K)]) for _ in range(n_boot)]; return [float(v) for v in np.nanpercentile(b, [2.5, 97.5])]
