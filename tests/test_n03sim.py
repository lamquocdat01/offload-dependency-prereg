"""Simulator tests. Run: python tests/test_n03sim.py [hand|info|inv WFINSTANCES_ROOT]"""
import sys, math, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import n03sim as X
from n03sim.graph import make
from n03sim.core import simulate
ROOT = Path(sys.argv[2]) if len(sys.argv) > 2 else None
eq = lambda a, b: math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
def sample(k, mx=400_000, seed=7):
    f = sorted(p for p in ROOT.rglob("*.json") if "helloworld" not in str(p) and p.stat().st_size < mx); random.seed(seed); return random.sample(f, k)

def hand():
    """2-tier, R = 1, speeds 1/10. Values worked out by hand; derivations in docs/MODEL_N03.md."""
    P = X.platform("2T", 1.0)
    A = make([10, 20], {(0, 1): 4.}, [2., 0.], [0., 1.], [4., 1.]); B = make([10, 5], {(0, 1): 50.}, [0., 0.], [0., 0.], [50., 0.])
    C = make([2, 10, 8, 4], {(0, 1): 3., (0, 2): 3., (1, 3): 2., (2, 3): 30.}, [1., 0, 0, 0], [0, 0, 0, 1.], [3., 2., 30., 1.])
    t = [("A L0star M", simulate(A, P, "L0star")[0], 14.0), ("A L0star E (lam=1)", simulate(A, P, "L0star", 1.0)[1], 13.453),
         ("B L0star M", simulate(B, P, "L0star")[0], 15.0), ("C L0star M", simulate(C, P, "L0star")[0], 14.0), ("C L0star E (lam=1)", simulate(C, P, "L0star", 1.0)[1], 95.736),
         # A: both tasks on the server: 2+1=3; L1: child on the same server: 3+2+1 (return) = 6. L0 also picks the server => 6
         ("A L1 M", simulate(A, P, "L1")[0], 6.0), ("A L0 M", simulate(A, P, "L0")[0], 6.0),
         # B: L0: t0 on the server (1); t1 believes server = 1+50+.5, device = 1+5 => device; truth: 1+50+5 = 56. L1: server, 1.5
         ("B L0 M", simulate(B, P, "L0")[0], 56.0), ("B L1 M", simulate(B, P, "L1")[0], 1.5), ("B L2 M", simulate(B, P, "L2")[0], 1.5),
         ("B F2 L0 M", simulate(B, P, "L0", fam="F2")[0], 56.0), ("B F2 L1 M", simulate(B, P, "L1", fam="F2")[0], 1.5), ("B F2 L2 M", simulate(B, P, "L2", fam="F2")[0], 1.5),
         ("B ccrE", X.ccr_e(B, 1.0), 50 / 15), ("B idxM", X.idx_m(B, 1.0, 10.0), 56 / 1.5 - 1), ("C idxM", X.idx_m(C, 1.0, 10.0), 36.2 / 3.6 - 1)]
    # with idle power: A at L1, lam=1: both tasks on the server, 2 sent, 1 received, makespan 6 => 2*tx + 1*rx + 6*idle
    t += [("A L1 E with idle", simulate(A, P, "L1", 1.0, power=X.Power(2.872, 0.5, 0.25, 2.2525))[1], 2 * .5 + .25 + 6 * 2.2525),
          ("B L0star E with idle", simulate(B, P, "L0star", 1.0, power=X.Power(2.872, 0.5, 0.25, 2.2525))[1], 15 * 2.872)]
    for k, a, b in t: assert eq(a, b), (k, a, b)
    return len(t)

def inv():
    """Physical invariants for every family and level: precedence, no overlap, makespan above the lower bound, determinism."""
    m = 0
    for f in sample(24, seed=11):
        I = X.load(f); cp = [0.0] * I["n"]
        for i in I["topo"]: cp[i] = I["w"][i] + max((cp[p] for p, _ in I["par"][i]), default=0.)
        for k, s in (("3T", 50.), ("2T", 10.)):
            P = X.platform(k, 1.25e7)
            for fam in ("F1", "F2"):
                for lv in ("L0", "L1", "L2", "L0star"):
                    for lam in (1., 0.):
                        t = []; a = simulate(I, P, lv, lam, fam, trace=t); assert a == simulate(I, P, lv, lam, fam); assert a[0] >= max(cp) / s * (1 - 1e-9); assert len({x[0] for x in t}) == I["n"]
                        for v in range(len(P[0])):
                            z = sorted(x[2:] for x in t if x[1] == v); assert all(q[0] >= p[1] - 1e-6 * (1 + p[1]) for p, q in zip(z, z[1:]))
                        m += 1
    return m

def info():
    """Levels are information only: when the information adds nothing, levels must coincide.
    (a) zero-byte edges, no leaf output: L0 = L1. (b) independent tasks with one input: L0 = L1 = L0star, and F2 L2 = L1."""
    random.seed(3); m = 0
    for _ in range(300):
        n = random.randint(2, 14); w = [random.uniform(.1, 50) for _ in range(n)]
        E0 = {(i, j): 0.0 for i in range(n) for j in range(i + 1, n) if random.random() < .3}
        for k in ("3T", "2T"):
            P = X.platform(k, random.choice([1., 10., 100.])); en = [random.uniform(0, 80) if random.random() < .6 else 0. for _ in range(n)]; z = [0.0] * n
            A = make(w, E0, en, z, z); B = make(w, {}, en, z, z)
            for lam in (1., 0.):
                for fam in ("F1", "F2"):
                    assert simulate(A, P, "L0", lam, fam) == simulate(A, P, "L1", lam, fam); assert simulate(B, P, "L0", lam, fam) == simulate(B, P, "L1", lam, fam) == simulate(B, P, "L0star", lam, fam); m += 2
                assert simulate(B, P, "L2", lam, "F2")[:2] == simulate(B, P, "L1", lam, "F2")[:2]; m += 1
    return m

if __name__ == "__main__":
    for k in sys.argv[1:2] or ["hand", "info"]: print(k, "PASS", globals()[k]())
