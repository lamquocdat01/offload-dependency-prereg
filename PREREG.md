# When Can Edge Offloading Ignore Task Dependencies? Pre-registration

**Status:** version 1.1, locked on 27 December 2026, 17:44 (UTC+7) by SHA-256 hashes and a git commit made before the confirmation set was opened. It replaces version 1.0 (same day, 17:11, commit e1325de); Section 9 gives the reason. Not deposited in any registry. Every threshold below comes from the development set; no byte, runtime, index or makespan statistic has been computed on the confirmation set. File names refer to the project folder `P1\`.

## 1. Questions
- **RQ1.** How often, and by how much, does treating dependent tasks as independent (level L0) lengthen the makespan, and what does it cost in device energy?
- **RQ2.** Does a one-division index, computed before scheduling, identify unseen workflows for which dependencies can be ignored?
- **RQ3.** Do the answers depend on how CCR is normalised and on whether data are split by application?

## 2. Hypotheses
**Primary, tested in this fixed order at one-sided α = 0.05; P2 is tested only if P1 passes.**

- **P1 (a tail exists).** On the 3-tier platform at 100 Mbps with policy family F1, more than 10 % of unseen applications lose at least 5 % makespan under L0. *Pass:* at least 5 of 17 applications (exact binomial, P = 0.022 under a 10 % rate). Development rate: 49.7 % (`results\dev_tail.csv`).
- **P2 (the screen works).** On the 3-tier platform with F1, pooling four bandwidths, the locked rule "`ccrE` < τ ⇒ dependencies can be ignored" separates unseen applications. *Pass, all three:* (a) permutation p ≤ 0.05 for J = sensitivity + specificity − 1; (b) miss rate ≤ 20 %; (c) specificity ≥ 50 %.

**Secondary (Holm-corrected within the group; never used to rescue a failed primary).**
- S1. The P2 criterion for F2 (τ = 0.0129), for L0star (τ = 0.0049), and for the 2-tier platform (τ = 0.0603).
- S2. Paired AUC differences: `ccrE` − CCR_eff, `ccrE` − `idxM`, `ccrE` − DAG-shape features. **We do not expect `ccrE` to beat CCR_eff** (Section 6). The title and abstract will not call `ccrE` a new index unless S2 shows that it beats CCR_eff.
- S3. The rule with CCR_eff (τ = 0.0098) and with `idxM` (τ = 0.0562), same criterion.

**Descriptive only:** median and 90th percentile of r_M, dE under every power setting, and L1 against L2.

## 3. Data
**Development:** 366 instances of 32 applications, WfInstances commit b7f6dff7.

**Confirmation: 17 applications, one instance each.**

| Application | Run | Application | Run |
|---|---|---|---|
| abotyper | work-aee78d1b6c12b9fa1070fb42dd9113715c34b966 | phyloplace | work-69781f663a62e0c331f63fd5df4142b71bbc478c |
| deepmutscan | work-dev | pixelator | work-709e32e3eaf98285af4bc4edde7a48fd8d5e40bc |
| magmap | work-72b95d0db7808f304310fcd56547ab269956b6b2 | proteinfamilies | work-76cf0db8e30fd96c89b9b7856a6cb18efd7f1807 |
| metaboigniter | work-e0e612cb24a674bdc637df95cf4d5bfc2ec4ebc8 | spatialvi | work-6e1cc0bb82acfac65acd1be29f58cfb157a91940-test_full |
| metatdenovo | work-3c068ef3db13d6f72e94e73ec79fbe1554a30efd | taxmarker | work-ee7f9580d41ec00c93e43194660123e88642c57c |
| nascent | dev-dc2d8b5 | topmed-alignment | Zenodo 2632836 |
| pacvar | work-41a757129a8772947cd2c783fcd6724e0e49a39f | topmed-rnaseq | Zenodo 2838898 |
| **sebs-ml** | Zenodo 14907321, AWS 2024 warm_1024, request 002ac349 | tissue-tumor | Zenodo 7911906 |
| **sebs-vid** | Zenodo 14907321, AWS 2024 warm_2048, request 010406cc | | |

The first twelve names without a Zenodo record are nf-core runs from the public nf-core-awsmegatests bucket. Bold: not biomedical (machine learning, video); there are two, with 3 and 4 tasks. Selection used structure only: bytes on every file-carrying edge, a runtime with a real value for every task, edges for every task, and an application absent from the development set (`results\new_data_p1.csv`). Real value means: non-negative, below 30 days, not the same for all tasks, and zero only in processes whose clock counts whole seconds. All 17 applications and the three sensitivity applications pass this check, which prints true or false only (`convert/check_values.py`).

**Task counts (structure only):** abotyper 137, deepmutscan 35, magmap 61, metaboigniter 257, metatdenovo 108, nascent 137, pacvar 11, phyloplace 8, pixelator 30, proteinfamilies 239, spatialvi 36, taxmarker 25, sebs-ml 3, sebs-vid 4, topmed-alignment 20, topmed-rnaseq 7 and tissue-tumor 3. The smallest development instance has 11 tasks, so five applications (sebs-ml, sebs-vid, tissue-tumor, topmed-rnaseq, phyloplace) lie outside the range on which the rule was developed.

**Sensitivity only:** oncoanalyser, scdownstream, diseasemodulediscovery (some runtimes missing).
**Excluded:** ampliseq, because one task's runtime was seen by accident during P0; one of its edges also lacks bytes. taskvine-dv3 (high-energy physics, Zenodo 12583626), because its log gives a start time of 0 for every task, so no task runtime exists, and the first recorded size of every temporary file is the same placeholder. The fault was found while testing the converter, before the set was opened. It is not replaced.
**Known gaps:** sebs-vid passes its last results as inline JSON of unrecorded size (set to 0, as for control edges). sebs-ml, sebs-vid and tissue-tumor have 3 or 4 tasks. The bucket states no licence.

**Conversion.** The converter to WfFormat will be written and tested on structure alone and hashed together with this document, before the set is opened. An instance that fails conversion counts as missing and is reported; it is not replaced.

## 4. Model, policies and grid
Details and the table of what each level sees: `MODEL_N03.md`.

- **Platforms:** 3-tier (speeds 1/6/50; device links R, edge links R·100/60, cloud–cloud infinite); 2-tier (1/10).
- **Bandwidth R:** 10, 50, 100, 500 Mbps.
- **Levels:** L0 believes that all input is one block on the device; L1 sees where each input is; L2 sees the whole DAG. Within a family all levels use the same decision function, queueing rule and transfer physics. L0star, a model variant, also returns every output to the device.
- **Families:** F1, list scheduling by earliest finish time (L2 is HEFT). F2, each task picks a tier by its own cost, ignoring queues (L2 adds an optimistic cost table).
- **Validation:** HEFT makespans match SAGA 2.0.2 within 0.19 % on 24 of 24 instances (runtimes floored at 1 ms on both sides).

## 5. Definitions
- **r_M** = makespan(L0) / makespan(L1) − 1, both optimising time. A case is *positive* (dependencies cannot be ignored) if r_M ≥ 0.05.
- **dE** = (E(L0) − E(L1)) / E(all tasks on the device), both optimising device energy.
- **`ccrE`** = Σ edge bytes / R / Σ task runtime.
- **CCR_eff** (IoTCCT 2026, doi 10.1109/iotcct71357.2026.11781077) = mean over edges of (5 ms + bytes/R) / mean task runtime. Our reimplementation matches all 819 cells of the authors' artifact (largest relative error 5·10⁻⁶).
- **`idxM`** = ratio of two contention-free longest paths, L0 placement over per-task best choices, minus 1. The denominator is not an optimal schedule, so `idxM` can be negative.
- **Miss rate** = share of positive cases that the rule calls ignorable. **Specificity** = share of negative cases that it calls ignorable.

## 6. Threshold and development evidence
**τ = 0.0195 for `ccrE`** (3-tier, F1). Procedure, written before it was run (`TAU_PROCEDURE_P1.md`): for each training level a ∈ {0, 0.01, …, 0.10}, take the largest τ whose application-weighted miss rate is ≤ a; keep the largest a whose leave-one-application-out miss rate is ≤ 10 %; refit on all 32 applications. Result: a = 0.10, held-out miss rate 9.4 %, specificity 80.4 %, held-out τ between 0.0178 and 0.0219 (`results\tau.csv`).

Development AUC, one vote per application, 95 % application bootstrap (3-tier, F1; full table `results\auc_table.csv`):

| R (Mbps) | `ccrE` | CCR_eff | `idxM` | DAG shape |
|---|---|---|---|---|
| 10 | 0.84 (0.65–0.96) | 0.84 (0.64–0.97) | 0.95 (0.86–1.00) | 0.59 (0.39–0.78) |
| 50 | 0.92 (0.83–0.98) | 0.93 (0.84–0.98) | 0.97 (0.92–1.00) | 0.29 (0.13–0.47) |
| 100 | 0.89 (0.78–0.97) | 0.88 (0.75–0.96) | 0.93 (0.84–0.99) | 0.25 (0.12–0.41) |
| 500 | 0.92 (0.84–0.99) | 0.90 (0.79–0.98) | 0.94 (0.85–1.00) | 0.45 (0.27–0.64) |

`ccrE` and CCR_eff are indistinguishable here, and `idxM` has the higher point estimate. `ccrE` stays primary because it was fixed at CP0 and is the simplest.

**Power of P2** (2,000 draws of 17 applications with replacement, one random instance each, held-out τ; `results\power.csv`): 0.962; false-pass rate with permuted labels 0.018. 
- Threshold learned only from applications that were not drawn: 0.878 (`logs\k17\power_k17.csv`).
- 2-tier platform (secondary, S1): 0.766, below 0.80.

If a quarter of the applications carry another application's labels: 0.739 (`logs\k17\power_stress.log`, added after the main power result). **P1:** 0.974 at the development rate.

## 7. Analysis
1. Hash and lock this file, the code and the converter. Rerun the development set with the locked code.
2. Open the confirmation set once. Report P1, then P2, then the secondary and descriptive results.
3. The unit is the application. Intervals: 10,000 bootstrap resamples of applications. Permutations: 9,999, moving each application's four bandwidth labels together.
4. DAG-shape model: random forest (200 trees, minimum leaf 5, seed 0) trained on all development data.
5. RQ3 uses development data only: CCR normalised by mean, median or total; random against application-wise splits.

**Sensitivity (none can change a primary verdict):** 1 Gbps; downlink 497 Mbps with uplink 52 Mbps; cloud–cloud at 1 Gbps; L0 using the largest input instead of the sum; loss thresholds of 2 % and 10 %; power settings E0–E3 with extra transmit power of 0, 0.5 and 1.26 W; adding the three near-complete applications; dropping applications with fewer than 10 tasks; biomedical and other applications separately.

## 8. What counts as negative
- **P1 fails:** we report that ignoring dependencies rarely matters on unseen workflows, and P2 becomes descriptive.
- **P2 fails:** we report that the screen did not transfer, say which of (a)–(c) failed, and make no claim of a usable rule. τ is not retuned.
- **`ccrE` does not beat CCR_eff:** we write that CCR_eff suffices, and the contribution is its extension to the L0 question and to energy.
- **Energy conclusions differ between E0 and E1–E3:** we report both and claim neither as general.
- **No positive or no negative case:** P2 cannot be evaluated and counts as failed.

Deviations will be listed with date and reason. The paper will report the result whatever its direction.

## 9. Earlier looks at the data
| When | What was seen |
|---|---|
| S0, 24 Dec 2026 | Development set: regret at normalised CCR 0.2, 1, 5 |
| Check, 25 Dec | Development set: same instances at 10 Mbps, 100 Mbps, 1 Gbps; `ccrE` and `idxM` were devised on these data |
| P0, 27 Dec | Development set: replication. Confirmation candidates: structure only, **except one ampliseq task's runtime, printed by accident** |
| P1, 27 Dec | Development set: r_M for two families on the full grid, AUC, τ, power. New confirmation sources: structure, coverage counts and byte-conservation checks (true/false only). taskvine-dv3 was added after a first power run with 17 applications (0.963), which had already passed |
| P2, 27 Dec, before opening | Converter tests on structure and true/false value checks on all candidates. They showed that the taskvine-dv3 log holds no runtimes and placeholder sizes. Version 1.0 had been locked with this application counted as missing; version 1.1 excludes it, sets K = 17 and states the value check. τ, the P2 criterion and the simulator are unchanged. No value of the 17 applications was printed |

The SeBS-Flow source code was read to establish the edges. It states the array dimensions of the sebs-ml data set, so the size of that edge could be inferred; it was not computed. File sizes of ROOT inputs in the taskvine-dv3 package (a different, scaled-down run) appeared in a directory listing.

## 10. Limits
Claims are made for biomedical workflows only. The two other applications are too few and too small to support a wider claim; they stay in the primary analysis and are also reported separately. Results come from simulation, with one recorded run per confirmation application.
