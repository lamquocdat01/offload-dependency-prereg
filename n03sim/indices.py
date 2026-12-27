def ccr_e(I, R):
    """Total edge bytes / R / total runtime."""
    return sum(d for p in I["par"] for _, d in p) / R / sum(I["w"])


def ccr_eff(I, R, L=0.005):
    """IoTCCT 2026: mean over edges of (L + bytes/R) / mean runtime (1 ms floor)."""
    ne, by, mw = I["ccr_parts"]
    return (L + by / ne / R) / mw if ne else 0.0


def idx_m(I, R, s):
    """Ratio of two contention-free longest paths, minus 1. The denominator combines the best choice of EACH task, not an optimal schedule; it can be negative."""
    w, par, en, ex = I["w"], I["par"], I["entry"], I["exit"]; a = [0.0] * I["n"]; b = a[:]; loc = [False] * I["n"]
    for i in I["topo"]:
        D = [d for _, d in par[i]]; loc[i] = w[i] * (1 - 1 / s) < (en[i] + sum(D) + ex[i]) / R
        x = w[i] + max([d for p, d in par[i] if not loc[p]], default=0.) / R if loc[i] else w[i] / s + (max([en[i]] + [d for p, d in par[i] if loc[p]]) + ex[i]) / R
        y = min(w[i] / s + (en[i] + ex[i]) / R, w[i] + max(D, default=0.) / R)
        a[i] = max((a[p] for p, _ in par[i]), default=0.) + x; b[i] = max((b[p] for p, _ in par[i]), default=0.) + y
    return max(a) / max(b) - 1 if max(b) > 0 else 0.0
