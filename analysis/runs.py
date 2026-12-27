"""Simulation runs for one instance. Every row is one (platform, bandwidth) cell."""
import statistics
import n03sim as X

MB = (10, 50, 100, 500)
SPEED = {"3T": 50.0, "2T": 10.0}
FAMS = ("F1", "F2")
# power settings in W: (compute, transmit increment, receive increment, idle); E0 is used once, E1-E3 with three increments
POWER = {"E0": X.THAIR}
for name, comp, idle in (("E1", 2.87, 2.25), ("E2", 5.545, 2.52), ("E3", 4.3, 1.6)):
    for inc in (0.0, 0.5, 1.26): POWER[f"{name}+{inc:g}"] = X.Power(comp, inc, inc, idle)


def usable(I): return I["n_edges"] > 0 and sum(I["w"]) > 0


def indices(I, kind, R): return dict(ccrE=X.ccr_e(I, R), ccrEff=X.ccr_eff(I, R), idxM=X.idx_m(I, R, SPEED[kind]))


def time_cell(I, kind, mb, fams=FAMS, l2=True):
    """Makespans at lambda = 1 for every level; r_M against L1."""
    R = mb * X.MBPS; P = X.platform(kind, R); r = dict(plat=kind, mbps=mb, **indices(I, kind, R))
    for f in fams:
        m = {l: X.simulate(I, P, l, 1.0, f)[0] for l in ("L0", "L1", "L0star") + (("L2",) if l2 else ())}
        r[f"rM_L0_{f}"] = m["L0"] / m["L1"] - 1; r[f"rM_L0star_{f}"] = m["L0star"] / m["L1"] - 1; r[f"mk_L1_{f}"] = m["L1"]
        if l2: r[f"rL1_L2_{f}"] = m["L1"] / m["L2"] - 1
    return r


def energy_cell(I, kind, mb, fam="F1"):
    """dE at lambda = 0 under every power setting."""
    P = X.platform(kind, mb * X.MBPS); out = []; W = sum(I["w"])
    for s, p in POWER.items():
        e = {l: X.simulate(I, P, l, 0.0, fam, p)[1] for l in ("L0", "L0star", "L1")}
        out.append(dict(plat=kind, mbps=mb, power=s, dE_L0=(e["L0"] - e["L1"]) / (p.comp * W), dE_L0star=(e["L0star"] - e["L1"]) / (p.comp * W), E_L1=e["L1"] / (p.comp * W)))
    return out


def sensitivity_cells(I):
    """3-tier, F1, L0 against L1 under changed physics. ccrE always uses the uplink."""
    out = []
    def add(name, mb, P, **k):
        R = mb * X.MBPS; a, b = X.simulate(I, P, "L0", 1.0, "F1", **k)[0], X.simulate(I, P, "L1", 1.0, "F1")[0]
        out.append(dict(scenario=name, mbps=mb, rM=a / b - 1, ccrE=X.ccr_e(I, R)))
    add("1 Gbps", 1000, X.platform("3T", 1000 * X.MBPS)); add("up 52, down 497 Mbps", 52, X.platform("3T", 52 * X.MBPS, down=497 * X.MBPS))
    for mb in MB:
        add("cloud-cloud 1 Gbps", mb, X.platform("3T", mb * X.MBPS, cc=1000 * X.MBPS)); add("L0 uses largest input", mb, X.platform("3T", mb * X.MBPS), l0agg="max")
    return out


def normalisers(I):
    """Byte-to-runtime ratios (multiply by 1/R to get a CCR): mean, median, total. None when undefined."""
    b = [d for p in I["par"] for _, d in p]; w = I["w"]; mb, mw = statistics.median(b), statistics.median(w)
    return dict(mean=(sum(b) / len(b)) / (sum(w) / len(w)), median=mb / mw if mb > 0 and mw > 0 else None, total=sum(b) / sum(w))


def scaled_cells(I, targets=(0.2, 1.0, 5.0)):
    """RQ3: bandwidth chosen per instance so that the normalised CCR equals the target; 3-tier, F1."""
    out = []
    for k, v in normalisers(I).items():
        for c in targets:
            if not v: out.append(dict(norm=k, target=c, rM=None, mbps=None)); continue
            P = X.platform("3T", v / c); out.append(dict(norm=k, target=c, mbps=v / c / X.MBPS, rM=X.simulate(I, P, "L0", 1.0, "F1")[0] / X.simulate(I, P, "L1", 1.0, "F1")[0] - 1))
    return out
