# Threshold procedure and confirmation criterion (translation)
Written on 27 December 2026, 13:01, before any threshold or power was computed. Known at that time: the AUCs of the check of 25 December.

**Main cell:** 3-tier, family F1, L0 against L1, time objective, four bandwidths pooled. Positive ("cannot be ignored"): r_M >= 5 %. Each application has weight 1, shared equally by its instances.

**Threshold:** for a in {0.00, 0.01, ..., 0.10}, tau(a) is the largest value on a log grid (100 points per decade, 1e-6 to 1e3) whose weighted miss rate (positive but index < tau) is <= a. Leave one application out: choose tau(a) on 31 applications, measure on the one left out, pool. Take the largest a whose held-out miss rate is <= 10 %; the locked tau is tau(a) on all 32. If no a passes, take a = 0 and say so.

**Criterion, first in this order with power >= 0.80 and false-pass rate <= 0.05:**
- T1: application permutation test (one-sided) for J = sensitivity + specificity - 1 with p <= 0.05, AND miss rate <= 20 %, AND specificity >= 50 %.
- T2: p <= 0.05 AND miss rate <= 20 %.
- T3: p <= 0.05.

Permutations keep the four bandwidth labels of an application together. **Power:** 2,000 draws of K applications with replacement from 32, one random instance each, each predicted with the threshold chosen on the other 31. **False passes:** the same with label vectors permuted among the drawn applications. A draw without positives does not pass.

**Addition, 13:06:** K = 18 (taskvine-dv3 added); K = 17 became a sensitivity case. Procedure and criteria unchanged. T1 was selected.

**Addition, version 1.1:** taskvine-dv3 excluded, K = 17 again. T1 still has power 0.962 and false-pass rate 0.018. Procedure and criteria unchanged.
