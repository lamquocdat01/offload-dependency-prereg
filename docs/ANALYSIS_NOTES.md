# Analysis choices that PREREG.md leaves open
Fixed before the confirmation set was opened. None changes a hypothesis, threshold, data set or criterion.

1. **Thresholds** are applied as printed in PREREG.md (0.0195, 0.0129, 0.0049, 0.0603, 0.0098, 0.0562). A case is flagged "cannot be ignored" if the index is at or above the threshold.
2. **P1** counts applications with r_M >= 5 %. A missing application cannot count towards the 5 needed.
3. **Permutation test:** 9,999 permutations; p = (1 + number with J at least as large) / 10,000.
4. **Holm correction** covers all eight secondary tests together: S1 (F2, L0star, 2-tier), S2 (three differences), S3 (CCR_eff, idxM). S1 and S3 pass if the adjusted permutation p is <= 0.05, the miss rate is <= 20 % and specificity is >= 50 %.
5. **S2** compares the mean of the four per-bandwidth AUCs, because the DAG-shape model is trained per bandwidth. Bandwidths without both classes are left out. The p-value is two-sided, from 10,000 paired bootstrap resamples of applications.
6. **DAG-shape model:** one random forest per bandwidth (3-tier, F1), ten features, all development instances with equal weight.
7. **Energy** uses family F1, both platforms, levels L0 and L0star against L1. E0 has its own transmit and receive power and is run once. E1 to E3 are run with increments of 0, 0.5 and 1.26 W for both transmitting and receiving. Compute power for E2 is 5.545 W, the middle of the measured 5.41 to 5.68 W.
8. **Sensitivity runs** use 3-tier, F1, L0 against L1 and the locked threshold. With unequal links, `ccrE` uses the uplink.
9. **RQ3** (development data): mean = mean edge bytes / mean runtime; median = median edge bytes / median runtime; total = all edge bytes / total runtime. Each is used (i) to scale every instance to CCR 0.2, 1 and 5 and (ii) as a predictor at fixed bandwidth. Split comparison: five random folds against leave-one-application-out.
10. Any analysis not listed in PREREG.md or here is labelled exploratory.
11. **taskvine-dv3 is expected to be missing** (no task runtimes in the log; see CONVERSION.md).
