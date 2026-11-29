# Statistical contract

The unit displayed is a **headline-and-image package**, with aggregate clicks and impressions from one archived experiment. The reported rate is clicks divided by impressions. A contrast is the observed package rate minus a declared comparator’s rate, in percentage points. Image IDs are retained; the archive does not supply the actual images here. Identical headlines with different image IDs remain different packages.

These are retrospective **nominal** calculations. Their usual repeated-sampling interpretation assumes independent binomial observations and a fixed sampling/stopping design. The archive does not contain participant identities, assignment logs, interim looks or stopping rules. The app cannot establish those assumptions. Impressions are not asserted to be unique people, particularly across experiments. This is not a production experiment platform or an automatic launch recommendation.

## Source-quality gate

An experiment is withheld from outcome inference if any arm’s creation calendar date falls inclusively between **2013-06-25 and 2014-01-10**, following the [publisher’s 2024 warning](https://upworthy.natematias.com/2024-06-upworthy-archive-update.html). This date-window flag is project-derived. The downloaded OSF files are version 1 from May 2021 and contain no 2024 problem flag. The timestamp timezone is unknown; no conversion to UTC or participant event time is made.

The whole experiment is flagged when any arm is in the window. Of 712 multi-date experiments, four straddle a window boundary; all four are flagged. This yields 7,019 warning-window experiments. Missing headline/image identifiers, zero impressions and fewer than two arms are additional project exclusion reasons. Invalid dates, malformed counts or changed publisher bytes abort the complete import rather than disappearing from its denominator.

All original rows remain available. **25,424 of 32,487** tests pass these rules; eligibility does not prove sound original randomization. A blocked experiment shows descriptive rates/counts without rate intervals or outcome contrasts. An equal-allocation diagnostic may still be displayed, explicitly conditional on its assumption.

## Intervals and comparisons

The default comparator is the first original CSV row of the experiment, not a claimed experimental control, editor-selected package or highest observed rate. A user may choose a different package. All other packages form one declared family; no selected-pair pruning occurs.

1. Each eligible rate gets a pointwise Wilson score interval.
2. Each difference gets a Newcombe independent-Wilson interval without continuity correction. For B minus A, the lower distance is the root-sum-square of B’s lower Wilson distance and A’s upper distance; the upper distance uses the opposite sides.
3. Family intervals use the same method with per-comparison alpha divided by the number of contrasts. Bonferroni allocation controls the sum of marginal error allowances; the underlying Newcombe intervals remain approximate nominal intervals.
4. Two-sided p-values use a pooled two-proportion z test when all four expected counts are at least five. Otherwise they use SciPy’s two-sided Fisher exact test on the 2×2 count table. All-zero/all-success tables remain finite.
5. Holm step-down adjusted p-values cover the entire declared comparator family. Ties retain source order. A nominal rejection is adjusted p ≤ alpha.

**Holm decisions and Bonferroni intervals are different procedures.** A Holm p-value can be below alpha while the Bonferroni interval contains zero. The app displays both with their names and does not imply they are inversions of one another. Alpha is limited to 0.01, 0.05 or 0.10; there are at most 20 packages and 19 contrasts.

No correction covers searching many experiments, changing comparators after seeing results, or optional stopping in the original platform. A saved/frozen specification is explicitly retrospective, not preregistration. The publisher’s `winner` is an editorial selection; its `significance` field is not used as a p-value.

## Allocation diagnostic

Pearson’s chi-square goodness-of-fit statistic compares package impressions to equal expected allocation, with k−1 degrees of freedom. The approximation is withheld if expected or observed counts are below five. A p-value below 0.001 marks this **diagnostic**. Equal allocation is an explicit hypothesis, not inferred from a balanced result. A low p-value does not prove a cache defect or identify its cause; a high p-value does not validate original randomization.

## Verification and limits

[The independent oracle](../scripts/verify_archive.py) imports no app modules. It checks every original CSV field against SQLite, every experiment projection, and 413 deterministic real-data analysis cases containing 1,308 contrasts. It uses SciPy’s separate binomial Wilson implementation, vector arithmetic for Newcombe, and chi-square contingency probabilities to check the normal z calculation. Fisher uses the same established SciPy library; that part is not an independent Fisher implementation. Exact case selection is checked, so missing/duplicated cases cannot silently pass.

The maximum observed discrepancy in the first full numerical reconciliation was 2.51×10⁻¹⁴. This is floating-point agreement, not evidence that the observational archive meets causal assumptions. There is no participant-level effect estimation, uplift model, sequential test, meta-analysis or extrapolation to banking customers.

Primary method references: [SciPy Fisher exact](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.fisher_exact.html), [SciPy Pearson chi-square](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chisquare.html), [Newcombe’s original comparison of independent proportions](https://doi.org/10.1002/(SICI)1097-0258(19980430)17:8%3C873::AID-SIM779%3E3.0.CO;2-I).
