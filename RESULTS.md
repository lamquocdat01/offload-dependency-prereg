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
| `post_lock/contention.py`, `run_contention.py`, `test_contention.py`, `contention_results/` | Exploratory: replay with link contention and start-up delay; rules in `docs/CONTENTION_NOTE.md` |
| `survey/coding_40_papers.csv` | Preliminary classes, short quotations and page numbers for the 40 surveyed papers. The labels were assigned by a generative AI assistant and have not been checked paper by paper by a human |

`post_lock/explore.py` needs the converted instances: run it from the repository root with the output folder of `run_confirmation.py` as its argument.

## Link contention (exploratory, added 2 January 2027)
Run after the confirmation set had been opened, with separate code. The registered verdicts above do not change. **Under contention the rule does not meet the specificity criterion of 50 %.**

| Model, 17 unseen applications | Harmed at 100 Mbps | Missed | Recognised as harmless | Permutation p |
|---|---|---|---|---|
| No contention (registered) | 8 of 17 | 2 of 31, 6.5 % | 20 of 37, 54.1 % | 0.0016 |
| M1: shared device links (main) | 7 of 17 | 2 of 27, 7.4 % | 20 of 41, 48.8 % | 0.0077 |
| M2: one port per node | 7 of 17 | 2 of 27, 7.4 % | 20 of 41, 48.8 % | 0.0077 |
| M1 + 1 s start-up | 8 of 17 | 2 of 27, 7.4 % | 20 of 41, 48.8 % | 0.0051 |
| M1 + 10 s start-up | 7 of 17 | 2 of 27, 7.4 % | 20 of 41, 48.8 % | 0.0071 |

```
python post_lock/test_contention.py
python post_lock/run_contention.py dev  <WfInstances root, commit b7f6dff7> <out>
python post_lock/run_contention.py test <folder of converted instances> <out>
```

## Notes
**Deviation.** The registration states 10,000 bootstrap resamples for all intervals. The locked code used 2,000 for intervals on development data. No test is affected; recomputing the shares of the development map moves interval ends by at most 0.017.

**Raw data.** Byte sizes and runtimes of the nf-core runs are not included, because the bucket states no licence. `convert/fetch.py` retrieves them.
