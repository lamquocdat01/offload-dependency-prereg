"""Exploratory, written after the test set was opened: replay of locked schedules on links with finite capacity.

Placement and queue order come from n03sim.core.simulate; the policy does not know about contention at L0 or at L1. Only the physics changes.
  - When all parents of task i have finished (roots: t = 0), its workflow input (from the device) and the data of every parent start together towards its node.
    Data already on the node, empty items and cloud-cloud data take no time.
  - A task starts when its data have arrived and every task before it in the queue of its node has finished.
  - Final outputs return to the device as soon as the task has finished. Makespan = last task or last return.
Every parent-child item, workflow input and final output is one flow, as in the locked simulator.
Models:
  none  every flow has its own link (must reproduce the locked simulator)
  M1    device uplink and device downlink have capacity R each, shared equally by the active flows; other links keep their own rate
  M2    every node has one output and one input port (device R, edge and cloud R/0.6); rate = min(share at output, share at input), unused share is not redistributed
delay: seconds added on the node before every task that does not run on the device (start-up, node occupied).
"""
import heapq, time
from collections import deque

INF = float("inf")


def replay(I, plat, R, sched, model="M1", delay=0.0, log=None, deadline=None):
    """sched: [(task, node)] in decision order. Returns (makespan, bytes sent, bytes delivered). log: dict filled with start, finish, arrival, returned. deadline: time.time() after which TimeoutError is raised."""
    sp, tier, U = plat; n, V = I["n"], len(sp); par, chi, en, ex = I["par"], I["chi"], I["entry"], I["exit"]
    node = [-1] * n; queue = [deque() for _ in range(V)]
    for i, v in sched: node[i] = v; queue[v].append(i)
    dur = [I["w"][i] / sp[node[i]] + (delay if node[i] else 0.0) for i in range(n)]
    left = [len(p) for p in par]; need = [0] * n; released = [False] * n; busy = [False] * V
    start, fin, arr, ret = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n
    heap = []; seq = 0; t = 0.0; sent = delivered = 0.0
    # Sharing classes: all flows of a class have the same rate, so attained service S[c] and a heap of completion levels are enough.
    S, Q, rate = {}, {}, {}; nout, nin = [0] * V, [0] * V
    cap = [R] + [R / 0.6] * (V - 1)

    def set_rates():
        for c in Q:
            if model == "M1": rate[c] = R / len(Q[c])
            else: rate[c] = min(cap[c[0]] / nout[c[0]], cap[c[1]] / nin[c[1]])

    def push(time, kind, i):
        nonlocal seq; seq += 1; heapq.heappush(heap, (time, seq, kind, i))

    def send(a, b, size, kind, i):
        """Start one flow; True if it takes time."""
        nonlocal seq, sent, delivered
        if a == b or size <= 0 or U[a][b] == 0.0: return False
        sent += size
        if model == "none" or (model == "M1" and a and b): push(t + size * U[a][b], kind, i); delivered += size; return True
        c = ("up" if a == 0 else "down") if model == "M1" else (a, b)
        if c not in Q: Q[c] = []; S[c] = 0.0
        seq += 1; heapq.heappush(Q[c], (S[c] + size, seq, kind, i)); nout[a] += 1; nin[b] += 1; ends[seq] = (a, b); return True

    ends = {}

    def try_start(v):
        if not busy[v] and queue[v] and released[queue[v][0]] and need[queue[v][0]] == 0:
            i = queue[v].popleft(); busy[v] = True; start[i] = t; push(t + dur[i], "task", i)

    def release(i):
        v = node[i]; released[i] = True
        need[i] = sum([send(0, v, en[i], "data", i)] + [send(node[p], v, d, "data", i) for p, d in par[i]])
        if not need[i]: arr[i] = t; try_start(v)

    def handle(kind, i):
        if kind == "data":
            need[i] -= 1
            if not need[i]: arr[i] = t; try_start(node[i])
        elif kind == "ret": ret[i] = t
        else:
            fin[i] = ret[i] = t; busy[node[i]] = False; send(node[i], 0, ex[i], "ret", i)
            for c, _ in chi[i]:
                left[c] -= 1
                if not left[c]: release(c)
            try_start(node[i])

    for i in range(n):
        if not left[i]: release(i)
    set_rates(); steps = 0
    while heap or Q:
        steps += 1
        if deadline and steps % 2048 == 0 and time.time() > deadline: raise TimeoutError
        tn, cn = (heap[0][0], None) if heap else (INF, None)
        for c in Q:
            x = t + max(Q[c][0][0] - S[c], 0.0) / rate[c]
            if x < tn: tn, cn = x, c
        dt = tn - t
        for c in Q:
            g = rate[c] * dt if c != cn else max(Q[c][0][0] - S[c], 0.0); S[c] += g; delivered += g * len(Q[c])
        t = tn
        if cn is None: _, _, kind, i = heapq.heappop(heap)
        else:
            _, s, kind, i = heapq.heappop(Q[cn]); a, b = ends.pop(s); nout[a] -= 1; nin[b] -= 1
            if not Q[cn]: del Q[cn], S[cn], rate[cn]
        k = seq; handle(kind, i)
        if cn is not None or seq != k: set_rates()
    if any(queue) or any(busy): raise AssertionError("tasks left in a queue")
    if log is not None: log.update(start=start, finish=fin, arrival=arr, returned=ret)
    return max(ret), sent, delivered


def schedule(simulate, I, plat, level):
    """Locked policy: (makespan without contention, [(task, node)] in decision order)."""
    q = []; m = simulate(I, plat, level, 1.0, "F1", trace=q)[0]; return m, [(i, v) for i, v, _, _ in q]
