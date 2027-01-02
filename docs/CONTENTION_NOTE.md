# Rules of the link-contention replay (exploratory)

The rules were written on 2 January 2027, **after** the confirmation set had been opened (27 December 2026) and before any code or result with contention existed. They are not part of the pre-registration and change none of its verdicts. The original notes are in Vietnamese; this file is a translation. The hashes below are of the originals and of the code. They were recorded locally and were not published before the run, so they are weaker evidence than the commit that locked the registration.

| Item | SHA-256 | Recorded (UTC+7) |
|---|---|---|
| Rules (original) | `251b7da29304f630689aaba3ad120cc58511c906164673f564fe31eb9466c84e` | 2027-01-02 16:56:25, before the code was written |
| Choices left open by the rules (original) | `97a236602bd35a198f1e557d0a6cf53c80b99a5e427254074efc56f6edf80979` | 2027-01-02 16:59:54, before the 17 applications were run |
| `post_lock/contention.py` | `ec961969e84063a8db7dab97ce38b32309a7f4ce62d46952d5e28783100543af` | same |
| `post_lock/run_contention.py` | `190bcd02da04a405146a492d82779c023bf2e423bbc8037a8da364a68f0d1664` | same |
| `post_lock/test_contention.py` | `8d965d8a43a7b5ea912eaba4e022094671d5fc3e8623e8baa1b870d02714a762` | same |

## Rules (three tiers, F1, lambda = 1, L0 and L1, 10/50/100/500 Mbps)
1. Take the node and the queue order from `simulate(..., trace=...)`. The policy does not know about contention, at L0 or at L1. Only the physics changes.
2. Replay with an event-driven simulation. When all parents of task i have finished (root tasks: t = 0), `entry[i]` bytes from the device and the data of each parent start towards the node of i at the same time; on the same node the transfer takes 0 seconds.
3. A task runs when its data have arrived and every task before it in the queue of its node has finished. The queue order is kept.
4. `exit[i]` goes to the device as soon as the task has finished. Makespan = the time at which all tasks and all returns have finished.
5. **M1 (main):** the uplink of the device has capacity R and its downlink has capacity R; the active flows in each direction share it equally. Other links keep their own rate.
6. **M2 (secondary):** every node has one output port and one input port, with capacity R at the device and R/0.6 at edge and cloud nodes; the rate of a flow is min(share at the output port, share at the input port), and unused share is not redistributed. Cloud-cloud links stay unlimited and use no port.
7. **D (secondary):** M1 plus a start-up delay of 1 s and of 10 s for every task that runs off the device. Illustrative levels without a source.
8. Report for M1, M2 and D: the number of applications that lose at least 5 % at 100 Mbps; miss rate, specificity and permutation p of the rule `ccrE` >= 0.0195 (with the locked `screen_test`); the number of cases whose label changes, in each direction; the median and quartiles of the change of r_M; a table for each application.

## Choices left open by the rules, fixed before the 17 applications were run
1. Every parent-child edge, every `entry` and every `exit` is a flow of its own, as in `simulate` (one file sent to two children = two flows).
2. D: the start-up delay occupies the node and is added to the running time of the task, after its data have arrived.
3. "Label changes" are relative to the label r_M >= 5 % without contention, over 68 cases. The "change of r_M" is in percentage points, over 68 cases.
4. A case in which no byte has to move takes 0 seconds. Two flows that finish together are processed one after the other at the same instant.
5. The main reading is M1, with the three conditions of `screen_test` and the number of applications that lose at least 5 % at 100 Mbps. The permutation p is reported.
