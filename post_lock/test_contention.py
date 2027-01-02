"""Checks of contention.py. T2: three graphs worked out by hand. T2b: random small graphs against a slow, separate implementation in exact fractions. Run: python post_lock/test_contention.py"""
import math, random, sys
from fractions import Fraction as Fr
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import n03sim as X
from n03sim.graph import make
from contention import replay, schedule

P = X.platform("3T", 1.0)          # R = 1 byte/s; device 0, edge 1-4 (speed 6), cloud 5-8 (speed 50); edge links 1/0.6
close = lambda a, b: math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def check(name, got, want): assert all(close(a, b) for a, b in zip(got, want)) and len(got) == len(want), (name, got, want); print("  ok", name, [round(x, 6) for x in got])


def hand():
    # G1: two uplink flows of 100 bytes start together: 2b/R = 200 s each, then 1 s and 2 s of work.
    G = make([6, 12], {}, [100., 100.], [0., 0.]); s = [(0, 1), (1, 2)]
    for m, d, want in (("none", 0, [101, 102, 102]), ("M1", 0, [201, 202, 202]), ("M2", 0, [201, 202, 202]), ("M1", 10, [211, 212, 212])):
        L = {}; mk = replay(G, P, 1.0, s, m, d, L)[0]; check(f"G1 {m} delay {d}", L["finish"] + [mk], want)
    # G2: staggered uplink. Task 0 (edge, 100 bytes) from t = 0; task 1 runs on the device until 50 and sends 100 bytes to task 2 in the cloud.
    # 0-50: 50 bytes of flow 0. 50-150: both at 1/2, flow 0 done at 150. Flow 2 has 50 left, alone, done at 200. Returns: 151+30 = 181, 201+10 = 211.
    G = make([6, 50, 50], {(1, 2): 100.}, [100., 0., 0.], [30., 0., 10.]); s = [(0, 1), (1, 0), (2, 5)]
    for m, arr, ret in (("none", [100, 0, 150], [131, 50, 161]), ("M1", [150, 0, 200], [181, 50, 211]), ("M2", [150, 0, 200], [181, 50, 211])):
        L = {}; mk = replay(G, P, 1.0, s, m, 0, L)[0]; check(f"G2 {m}", L["arrival"] + L["returned"] + [mk], arr + ret + [max(ret)])
    # G3: downlink, queue and ports. a(edge1, 1 s), b(edge2, 2 s), c(device, 4 s) reads a:10 and b:30, d(edge2, 1 s) reads a:5 and returns 8.
    # M1: a->d 1-4, d 4-5. Downlink: 2-5 two flows at 1/2 (8.5, 28.5 left); from 5 three flows at 1/3: d's return done at 29 (0.5, 20.5 left); a at 30; b at 50; c 50-54.
    # M2: a->d at 5/3 until 2, then 5/6 (edge1 output shared): done at 6, d 6-7. From 7: 7.5, 27.5 and 8 at 1/3: a at 29.5; d's return at 30.5; b at 50; c 50-54.
    G = make([6, 12, 4, 6], {(0, 2): 10., (1, 2): 30., (0, 3): 5.}, [0.] * 4, [0., 0., 0., 8.]); s = [(0, 1), (1, 2), (3, 2), (2, 0)]
    for m, want in (("none", [32, 36, 4, 5, 13, 36]), ("M1", [50, 54, 4, 5, 29, 54]), ("M2", [50, 54, 6, 7, 30.5, 54])):
        L = {}; mk = replay(G, P, 1.0, s, m, 0, L)[0]; check(f"G3 {m}", [L["arrival"][2], L["finish"][2], L["arrival"][3], L["finish"][3], L["returned"][3], mk], want)


def slow(I, sched, model, delay):
    """Separate implementation: all flows in one list, remaining bytes updated at every event, exact fractions. R = 1."""
    sp = [1] + [6] * 4 + [50] * 4; n = I["n"]; node = dict(sched); order = {v: [i for i, u in sched if u == v] for v in range(9)}; F = Fr
    left = {i: len(I["par"][i]) for i in range(n)}; flows = []; run = {}; wait = {i: None for i in range(n)}; fin = {}; last = F(0); t = F(0); started = set()
    def add(a, b, x, tag):
        if a == b or x <= 0 or (a > 4 and b > 4): return 0
        flows.append([a, b, F(x), tag]); return 1
    def rel(i): wait[i] = add(0, node[i], I["entry"][i], ("d", i)) + sum(add(node[p], node[i], x, ("d", i)) for p, x in I["par"][i])
    def rates():
        out = []
        for a, b, _, _ in flows:
            own = F(1) if 0 in (a, b) else F(5, 3)
            if model == "none" or (model == "M1" and a and b): out.append(own)
            elif model == "M1": out.append(F(1, sum((f[0] == 0) if a == 0 else (f[1] == 0) for f in flows)))
            else: out.append(min((F(1) if a == 0 else F(5, 3)) / sum(f[0] == a for f in flows), (F(1) if b == 0 else F(5, 3)) / sum(f[1] == b for f in flows)))
        return out
    for i in range(n):
        if not left[i]: rel(i)
    while len(fin) < n or flows:
        for v in range(9):
            q = [i for i in order[v] if i not in fin]
            if q and q[0] not in started and wait[q[0]] == 0: started.add(q[0]); run[q[0]] = t + F(I["w"][q[0]]) / sp[v] + (F(delay) if v else 0)
        r = rates(); dt = min([x - t for x in run.values()] + [f[2] / k for f, k in zip(flows, r)]); t += dt
        for f, k in zip(flows, r): f[2] -= k * dt
        done = [f for f in flows if f[2] == 0]; flows[:] = [f for f in flows if f[2] > 0]
        for f in done:
            last = max(last, t)
            if f[3][0] == "d": wait[f[3][1]] -= 1
        for i in [i for i, x in run.items() if x == t]:
            del run[i]; fin[i] = t; last = max(last, t); add(node[i], 0, I["exit"][i], ("r", i))
            for c, _ in I["chi"][i]:
                left[c] -= 1
                if not left[c]: rel(c)
    return float(last), {i: float(x) for i, x in fin.items()}


def rand(m=400, seed=4):
    rng = random.Random(seed); k = 0
    for _ in range(m):
        n = rng.randint(2, 10); w = [rng.choice([0, rng.randint(1, 60)]) for _ in range(n)]
        I = make(w, {(i, j): float(rng.choice([0, 7, 7, rng.randint(1, 80)])) for i in range(n) for j in range(i + 1, n) if rng.random() < .35}, [float(rng.choice([0, 9, rng.randint(1, 60)])) for _ in range(n)], [float(rng.choice([0, 9, rng.randint(1, 40)])) for _ in range(n)])
        S = [schedule(X.simulate, I, P, l)[1] for l in ("L0", "L1")]; S.append([(i, rng.randrange(9)) for i in I["topo"]])
        for s in S:
            base = replay(I, P, 1.0, s, "none")[0]
            for mo, d in (("none", 0), ("M1", 0), ("M2", 0), ("M1", 3)):
                L = {}; mk, snt, dlv = replay(I, P, 1.0, s, mo, d, L); a, f = slow(I, s, mo, d)
                assert close(mk, a) and all(close(L["finish"][i], f[i]) for i in f), (mo, mk, a); assert close(snt, dlv) and mk >= base - 1e-9; k += 1
    print("  ok random graphs, runs compared:", k)


if __name__ == "__main__": hand(); rand(); print("T2 PASS")
