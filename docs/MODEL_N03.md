# Model (translation)
## 1. Environment, identical at every level
- **3-tier:** 1 device, 4 edge, 4 cloud nodes; speeds 1/6/50; device-edge and device-cloud links R; edge-edge and edge-cloud R*100/60; cloud-cloud infinite (PISA 2025, p. 6). **2-tier:** 1 device, 1 server; speeds 1/10 (Thair 2026, p. 5).
- R = 10, 50, 100, 500 Mbps.
- A node runs one task at a time; tasks are appended to its queue. Transfers are parallel, without contention.
- A transfer starts at max(parent finish, decision time of the child). Entry data are on the device; outputs that no task reads return to the device.
- **L0star** also changes execution: every output returns to the device and every input leaves from it. It is a model variant, not a pure information level.

## 2. What each level sees
| Policy sees | L0 | L1 | L2 |
|---|---|---|---|
| Work of the current task, node speeds, bandwidth, current queues | yes | yes | yes |
| Total input bytes of the task | yes | yes | yes |
| Which items make up the input and where they are | **no**: believes one block on the device | yes | yes |
| Whether outputs must return to the device | yes | yes | yes |
| Children, bytes to children, the rest of the DAG | no | no | **yes** |
| Decision time | when ready | when ready | t = 0 (a consequence of knowing the DAG) |
| Cost function, tie-breaking, queueing rule, transfer physics | same | same | same |

## 3. Two policy families
| | F1: list scheduling | F2: each task picks its own tier |
|---|---|---|
| Rule | Node with the earliest finish time, queues included | Tier by the task's own cost (transfer + compute + return), **ignoring queues**; then the earliest-finishing node in that tier |
| L1, L0 | In order of readiness | In order of readiness |
| L2 | HEFT, upward rank | Adds an optimistic cost table by tier (PEFT style) |
| Energy objective | Smallest increase of device energy | Same |

F2 stands for the common part of learning-based and game-based offloading papers: each task decides by its own cost. The grouping of papers is a coarse keyword reading of first pages.

## 4. Power
E = P_compute*t_compute + P_tx*t_tx + P_rx*t_rx + P_idle*(makespan - t_compute). P_tx and P_rx are increments over idle.

| Setting (W) | Compute | Tx / rx | Idle | Source |
|---|---|---|---|---|
| E0 | 6.4 | 1.258 / 1.181 | 0 | Thair 2026, pp. 4-5; model constants, **not measurements** |
| E1 | 2.87 | grid | 2.25 | Raspberry Pi 3B, measured (Kaup 2018, p. 7, Table II); WiFi measured up to 6 Mbps only |
| E2 | 5.41-5.68 | grid | 2.52 | Raspberry Pi 4, measured (arXiv 2611.09490, p. 11, Table 5) |
| E3 | 4.3 | grid | 1.6 | Jetson Nano, measured locally and while offloading over WiFi (arXiv 2201.02693, p. 8) |

No source measured compute, transmit, receive and idle power on one device at 10 to 500 Mbps. The increment is therefore swept over 0, 0.5 and 1.26 W.

## 5. Hand-computed graphs (2-tier, R = 1)
- **A** (two tasks, w = 10, 20; edge 4; entry 2; exit 1). L1: send 2, compute 1 + 2, return 1 = 6. L0star: 2 + 1 + 4 (return) + 4 (send) + 2 + 1 = 14.
- **B** (w = 10, 5; edge 50). L0: the first task runs on the server (1). The second believes the server costs 51.5 and the device 6, picks the device, and must fetch 50: 1 + 50 + 5 = 56. L1 keeps it on the server: 1.5. L0star: both on the device, 15.
- **C** (w = 2, 10, 8, 4; edges 3, 3, 2, 30; entry 1; exit 1). L0star makespan 14.
- A at L1 with idle power: 2*0.5 + 0.25 + 6*2.2525.
