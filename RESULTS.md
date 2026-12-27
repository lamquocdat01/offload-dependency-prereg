# Results
Added after the confirmation set was opened. The files locked in commit 63bc3e0 are unchanged. The set was opened once, on 27 December 2026 at 19:22 (UTC+7), after that commit had been pushed at 19:08.

| Test | Result | Verdict |
|---|---|---|
| P1: more than 10 % of unseen applications lose at least 5 % (3-tier, 100 Mbps, F1) | 8 of 17, exact binomial p = 0.0001 | pass |
| P2 (a): permutation p for J | 0.0016 | pass |
| P2 (b): miss rate at most 20 % | 2 of 31, 6.5 % | pass |
| P2 (c): specificity at least 50 % | 20 of 37, 54.1 % | pass, by one case |
| S1 (Holm-adjusted): F2; L0star; 2-tier | specificity 50.0 %; 40.7 %; 65.1 % | pass; fail; pass |
| S2: AUC of `ccrE` minus CCR_eff; `idxM`; DAG shape | -0.001; -0.022; +0.529 | only the last differs from 0 |
| S3: rule with CCR_eff; with `idxM` | specificity 48.6 %; 81.1 % | fail; pass |

| Path | Content |
|---|---|
| `results/confirmation/` | Output of `run_confirmation.py`; `conf_results.json` holds every registered number |
| `results/development/` | Output of `run_development.py` |
| `post_lock/` | Exploratory: independent recount, placement of each case, development intervals with 10,000 resamples |
| `survey/coding_40_papers.csv` | Classes, short quotations and page numbers for the 40 surveyed papers |

`post_lock/explore.py` needs the converted instances: run it from the repository root with the output folder of `run_confirmation.py` as its argument.

**Deviation.** The registration states 10,000 bootstrap resamples for all intervals. The locked code used 2,000 for intervals on development data. No test is affected; recomputing the shares of the development map moves interval ends by at most 0.017.

**Raw data.** Byte sizes and runtimes of the nf-core runs are not included, because the bucket states no licence. `convert/fetch.py` retrieves them.
