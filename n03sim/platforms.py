from collections import namedtuple
MBPS = 1e6 / 8                                      # byte/s
Power = namedtuple("Power", "comp tx rx idle")      # W (or relative units)
THAIR = Power(6.4, 1.258, 1.181, 0.0)               # Thair 2026, pp. 4-5; model constants, not measurements


def platform(kind, R, down=None, cc=None):
    """R: device uplink (byte/s). down: downlink (default R). cc: cloud-cloud bandwidth (default infinite).
    3T: 1 device + 4 edge + 4 cloud, speeds 1/6/50; 2T: 1 device + 1 server, 1/10."""
    down = down or R
    if kind == "3T": speed, tier = [1.] + [6.] * 4 + [50.] * 4, [0] + [1] * 4 + [2] * 4
    else: speed, tier = [1., 10.], [0, 1]
    V = len(speed); U = [[0.0] * V for _ in range(V)]
    for a in range(V):
        for b in range(V):
            if a == b: continue
            U[a][b] = 1 / R if tier[a] == 0 else 1 / down if tier[b] == 0 else (1 / cc if cc else 0.0) if tier[a] == tier[b] == 2 else 0.6 / R
    return speed, tier, U
