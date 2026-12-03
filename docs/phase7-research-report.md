# NEXORA AI — Frozen External Research Evaluation
**Research report · 3 December 2026 · Phase 7 · Research prototype**

## Abstract
We evaluate a previously development-locked two-of-three service evidence rule on 120 previously unused RCAEval recordings across Train Ticket (90 RE2-TT) and Sock Shop (30 RE3-SS). Seven variants share a causal scoring, persistence and matching protocol. Evidence fusion gives the highest all-case root-cause Top-1 on both cohorts (30.00% and 36.67%) while matching 100% and 96.67% of injected cases. However, proxy alert precision is only 2.99% and 4.79%, with 89.11 and 51.33 pre-injection notifications per observed hour. Against Fixed Z, paired bootstrap intervals for Top-1 differences include zero or touch zero. Grouping substantially reduces notifications relative to ungrouped fusion, at the cost of longer conditional latency. The findings support human review and continued research, not autonomous incident detection. Offline reproduction passed byte-for-byte.

## 1. Research questions and preregistration
Primary question: does the previously locked evidence-fusion policy improve detection, Top-1, pre-alert burden or pooled proxy precision relative to Fixed Z? Secondary component ablations compare Rolling Z, Adaptive only, OR, AND and removal of notification grouping. These comparisons are descriptive, not independently tuned alternatives. The [preregistered protocol](phase7-protocol.md) and [machine-readable lock](../experiments/phase7_protocol.json) were committed at `1745db40da1e0595783cfbe02a5d6b49071234dc` before downloading cohort telemetry. No parameters or analysis rules were changed after evaluation. Prior negative and positive results remain intact.

## 2. Data and methods
RCAEval pinned revision `8b6c06a7a15bcecdbf70b611a13b789c5925dc17`; index SHA-256 `ec0008c90d0c97076bc98370ac824c3c5a49be95d00bd6d6044ea8061861d271`. 90 RE2-TT and 30 RE3-SS, all supported, none quarantined by the same-system temporal overlap guard, no calibration overlap, 172,920 rows, 840 paired case-method rows. Both cohorts use systems seen previously but new recordings; public index metadata was known. RE2-TT and RE3-SS are now exposed; no longer eligible as fresh holdouts. No RE3-OB or RE3-TT telemetry accessed in this experiment. No logs or traces. Common warmup 120 rows, next 60 scale calibration, threshold 8, five consecutive confirmations, 30-second notification grouping except the ungrouped variant. One match per case within [injection, injection + 300 s). All-case Top-1 includes misses and abstention as zero. Coverage is 100% for all evaluated methods. Observed pre-injection exposure is 48,600 seconds (13.5 hours) per method in RE2-TT and 16,200 seconds (4.5 hours) in RE3-SS. Pre-alerts/hour counts pre-injection notifications per observed hour, not confirmed operational false alarms. Precision is matches divided by all notifications; unmatched alerts are not independently adjudicated. Median delay is conditional on matched cases. MRR includes misses/abstentions as zero.

## 3. Complete measured method comparison
### RE2-TT

| Method | Cases | Matched | Top-1 | Alerts | Precision | Pre-alerts/h | MRR | Median matched delay (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Adaptive only | 90 | 90 | 17 | 3508 | 2.57% | 112.52 | 0.2335 | 16.0 |
| All evidence | 90 | 54 | 4 | 367 | 14.71% | 10.00 | 0.0444 | 92.5 |
| Any evidence | 90 | 90 | 17 | 3344 | 2.69% | 111.56 | 0.2669 | 18.0 |
| Evidence fusion | 90 | 90 | 27 | 3008 | 2.99% | 89.11 | 0.3272 | 17.5 |
| Fixed Z | 90 | 90 | 20 | 2769 | 3.25% | 94.44 | 0.3146 | 21.0 |
| Fusion without grouping | 90 | 90 | 14 | 14905 | 0.60% | 318.07 | 0.1754 | 6.0 |
| Rolling Z | 90 | 89 | 5 | 1438 | 6.19% | 46.07 | 0.0685 | 30.0 |

### RE3-SS

| Method | Cases | Matched | Top-1 | Alerts | Precision | Pre-alerts/h | MRR | Median matched delay (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Adaptive only | 30 | 30 | 9 | 825 | 3.64% | 79.33 | 0.4278 | 17.5 |
| All evidence | 30 | 9 | 3 | 39 | 23.08% | 2.22 | 0.1000 | 40.0 |
| Any evidence | 30 | 29 | 6 | 610 | 4.75% | 67.11 | 0.3677 | 28.0 |
| Evidence fusion | 30 | 29 | 11 | 605 | 4.79% | 51.33 | 0.4611 | 21.0 |
| Fixed Z | 30 | 29 | 5 | 381 | 7.61% | 43.56 | 0.2898 | 29.0 |
| Fusion without grouping | 30 | 29 | 8 | 1342 | 2.16% | 103.78 | 0.3444 | 17.0 |
| Rolling Z | 30 | 25 | 1 | 213 | 11.74% | 18.22 | 0.0667 | 33.0 |

## 4. Primary paired statistical comparison
Paired root-service/fault cluster bootstrap, 2,000 draws, seed 7102026, percentile 95% intervals. Differences are fusion minus comparator; detection, Top-1 and precision expressed in percentage points, rate in notifications/hour. 30 clusters for RE2-TT and 9 for RE3-SS. Resampling preserves within-cluster paired comparisons. No multiplicity-adjusted hypothesis testing or population-level guarantee.

| Cohort | Comparator | Metric | Difference | 95% interval | Clusters | Valid draws |
|---|---|---|---:|---:|---:|---:|
| RE2-TT | Fixed Z | detection | 0.00 | [0.00, 0.00] | 30 | 2000/2000 |
| RE2-TT | Fixed Z | top1 | 7.78 | [-4.44, 20.00] | 30 | 2000/2000 |
| RE2-TT | Fixed Z | false_per_hour | -5.33 | [-7.33, -3.19] | 30 | 2000/2000 |
| RE2-TT | Fixed Z | alert_precision | -0.26 | [-0.34, -0.19] | 30 | 2000/2000 |
| RE3-SS | Fixed Z | detection | 0.00 | [-9.68, 10.34] | 9 | 2000/2000 |
| RE3-SS | Fixed Z | top1 | 20.00 | [0.00, 38.71] | 9 | 2000/2000 |
| RE3-SS | Fixed Z | false_per_hour | 7.78 | [1.46, 14.25] | 9 | 2000/2000 |
| RE3-SS | Fixed Z | alert_precision | -2.82 | [-4.27, -1.70] | 9 | 2000/2000 |

Detection point differences are zero on both cohorts, not proof of equivalence. Top-1 improves by 7.78 pp and 20.00 pp respectively, but the intervals include or touch zero. Pre-injection notification burden decreases by 5.33/h on RE2-TT and increases by 7.78/h on RE3-SS. Precision decreases on both; neither cohort supports a universal superiority claim.

## 5. Ablation interpretation
- Grouping vs ungrouped fusion: RE2-TT pre-alert rate drops 318.07 to 89.11/h (71.98% reduction), RE3-SS 103.78 to 51.33/h (50.54% reduction); detection unchanged in each cohort. Median matched delay rises from 6 to 17.5 s and 17 to 21 s. Top-1 rises from 15.56% to 30.00%, and 26.67% to 36.67%. Grouping changes which notification is matched; not proof that underlying RCA ranking improved.
- AND (all evidence) has the lowest pre-alert rates and highest proxy precision in both cohorts, but misses 36/90 and 21/30 injected cases. It is not a blanket improvement.
- OR (any evidence) and adaptive-only generate heavier pre-alert burdens than fusion on both cohorts; adaptive-only matches all 30 RE3-SS cases while fusion misses one. Rolling Z reduces pre-alert burden relative to fusion but has substantially lower Top-1. Fixed Z has higher precision than fusion in both cohorts.
- Fusion improves point Top-1 over every comparator on these specific cohorts; low absolute accuracy and uncertain primary contrasts preclude operational claims. All secondary bootstrap contrasts are preserved in Appendix A and the JSON snapshot. No post-holdout selection or retuning.

## 6. Failure analysis
Fusion RE2-TT: 27 correct leading services, 47 incorrect, 16 abstentions (90 total). RE3-SS: 11 correct, 15 incorrect, 3 abstentions, 1 threshold hit without new confirmation (30 total). Overall, 38/120 correct, 62/120 wrong, 19/120 abstained, 1/120 unmatched. These categories are mutually exclusive per case-method and describe observed outcomes, not proven mechanisms. Wrong leading service is the largest failure category. The single missed confirmation does not establish whether persistence or episode state caused it. The 3,613 fusion notifications contain 119 matched and 3,494 unmatched under the one-match protocol. High pre-injection rates and low proxy precision are critical limitations. Full failure counts are in Appendix B.

## 7. Reproducibility
[Verified workflow run](https://github.com/Najla-alazri/nexora-ai/actions/runs/47091880296) executed the frozen code, then repeated it using cached data with `--offline`. The `cmp` check passed for summary.json, case-results.csv and provenance.csv. Both log payloads (metadata, 14 summaries, 48 contrasts, 51 failure rows) were independently compared and identical. The bundled [snapshot](../experiments/phase7_external_summary.json) contains all reported results, not simulated values. [Workflow artifact](https://github.com/Najla-alazri/nexora-ai/actions/runs/47091880296/artifacts/15712711455) contains case-level rows, data hashes and environment freeze; retention expires 10 December 2026 11:07:02 UTC. The durable repository snapshot stores aggregate results, not the raw telemetry or full case-level table. Rebuild from the pinned public revision:

```bash
git checkout 1745db40da1e0595783cfbe02a5d6b49071234dc
python -m venv .venv
# Activate the environment using your OS-specific command.
python -m pip install -r experiments/v2_environment.txt
python -m scripts.run_research_eval
python -m scripts.run_research_eval --offline --output data/processed/phase7-reproduction
# On a POSIX shell:
for f in summary.json case-results.csv provenance.csv; do
  cmp "data/processed/phase7/$f" "data/processed/phase7-reproduction/$f" || exit 1
done
```

Python 3.12.16 in benchmark CI. Cached files are hashed, not authenticated against an independent trusted manifest. Offline reproduction is same-runner repeatability, not independent replication across platforms. CI artifact expiry does not affect the committed summary.

## 8. Threats to validity and decision
Controlled injected cases, not healthy-only or production monitoring, single benchmark family and previously seen system architectures, metrics-only input, fixed engineering match window, correlated repetitions, small cluster counts (especially nine for RE3-SS), unadjusted exploratory intervals, proxy labels, and common-coverage policy. No proof of causal root cause, formal alert calibration, forecasting performance on these recordings, validated financial outcomes, or causal intervention efficacy. Do not pool heterogeneous protocols across earlier research phases. Keep human confirmation and explicit uncertainty in the Executive Center. Do not deploy autonomous detection or choose a policy based on these exposed results. Phase 7 is a research evaluation only; release/merge requires owner approval.

## References
1. Pham et al., *RCAEval: A Benchmark for Root Cause Analysis of Microservice Systems with Telemetry Data*, WWW Companion 2025, pp. 777–780. https://arxiv.org/abs/2412.17015
2. RCAEval code: https://github.com/phamquiluan/RCAEval
3. Pinned metrics distribution: https://huggingface.co/datasets/phamquiluan/RCAEval/tree/8b6c06a7a15bcecdbf70b611a13b789c5925dc17
4. NEXORA frozen [fusion protocol](evidence-fusion.md) and [Phase 7 protocol](phase7-protocol.md).

## Appendix A — All paired contrasts
Units as in section 4; all comparisons other than Fixed Z exploratory. No inferential claims based on these intervals.

| Cohort | Comparator | Metric | Difference | 95% interval | Clusters | Valid draws |
|---|---|---|---:|---:|---:|---:|
| RE2-TT | Fixed Z | detection | 0.00 | [0.00, 0.00] | 30 | 2000/2000 |
| RE2-TT | Fixed Z | top1 | 7.78 | [-4.44, 20.00] | 30 | 2000/2000 |
| RE2-TT | Fixed Z | false_per_hour | -5.33 | [-7.33, -3.19] | 30 | 2000/2000 |
| RE2-TT | Fixed Z | alert_precision | -0.26 | [-0.34, -0.19] | 30 | 2000/2000 |
| RE2-TT | Rolling Z | detection | 1.11 | [0.00, 3.33] | 30 | 2000/2000 |
| RE2-TT | Rolling Z | top1 | 24.44 | [13.31, 36.67] | 30 | 2000/2000 |
| RE2-TT | Rolling Z | false_per_hour | 43.04 | [38.96, 46.89] | 30 | 2000/2000 |
| RE2-TT | Rolling Z | alert_precision | -3.20 | [-3.63, -2.82] | 30 | 2000/2000 |
| RE2-TT | Adaptive only | detection | 0.00 | [0.00, 0.00] | 30 | 2000/2000 |
| RE2-TT | Adaptive only | top1 | 11.11 | [1.11, 22.22] | 30 | 2000/2000 |
| RE2-TT | Adaptive only | false_per_hour | -23.41 | [-25.04, -21.63] | 30 | 2000/2000 |
| RE2-TT | Adaptive only | alert_precision | 0.43 | [0.38, 0.47] | 30 | 2000/2000 |
| RE2-TT | Any evidence | detection | 0.00 | [0.00, 0.00] | 30 | 2000/2000 |
| RE2-TT | Any evidence | top1 | 11.11 | [0.00, 23.33] | 30 | 2000/2000 |
| RE2-TT | Any evidence | false_per_hour | -22.44 | [-24.07, -20.67] | 30 | 2000/2000 |
| RE2-TT | Any evidence | alert_precision | 0.30 | [0.24, 0.36] | 30 | 2000/2000 |
| RE2-TT | All evidence | detection | 40.00 | [31.11, 48.89] | 30 | 2000/2000 |
| RE2-TT | All evidence | top1 | 25.56 | [14.44, 37.78] | 30 | 2000/2000 |
| RE2-TT | All evidence | false_per_hour | 79.11 | [77.11, 81.11] | 30 | 2000/2000 |
| RE2-TT | All evidence | alert_precision | -11.72 | [-13.91, -9.64] | 30 | 2000/2000 |
| RE2-TT | Fusion without grouping | detection | 0.00 | [0.00, 0.00] | 30 | 2000/2000 |
| RE2-TT | Fusion without grouping | top1 | 14.44 | [5.56, 24.44] | 30 | 2000/2000 |
| RE2-TT | Fusion without grouping | false_per_hour | -228.96 | [-245.19, -213.33] | 30 | 2000/2000 |
| RE2-TT | Fusion without grouping | alert_precision | 2.39 | [2.36, 2.42] | 30 | 2000/2000 |
| RE3-SS | Fixed Z | detection | 0.00 | [-9.68, 10.34] | 9 | 2000/2000 |
| RE3-SS | Fixed Z | top1 | 20.00 | [0.00, 38.71] | 9 | 2000/2000 |
| RE3-SS | Fixed Z | false_per_hour | 7.78 | [1.46, 14.25] | 9 | 2000/2000 |
| RE3-SS | Fixed Z | alert_precision | -2.82 | [-4.27, -1.70] | 9 | 2000/2000 |
| RE3-SS | Rolling Z | detection | 13.33 | [3.13, 25.00] | 9 | 2000/2000 |
| RE3-SS | Rolling Z | top1 | 33.33 | [13.79, 50.00] | 9 | 2000/2000 |
| RE3-SS | Rolling Z | false_per_hour | 33.11 | [26.21, 39.75] | 9 | 2000/2000 |
| RE3-SS | Rolling Z | alert_precision | -6.94 | [-10.20, -4.21] | 9 | 2000/2000 |
| RE3-SS | Adaptive only | detection | -3.33 | [-10.00, 0.00] | 9 | 2000/2000 |
| RE3-SS | Adaptive only | top1 | 6.67 | [-6.25, 18.52] | 9 | 2000/2000 |
| RE3-SS | Adaptive only | false_per_hour | -28.00 | [-34.55, -20.92] | 9 | 2000/2000 |
| RE3-SS | Adaptive only | alert_precision | 1.16 | [0.82, 1.59] | 9 | 2000/2000 |
| RE3-SS | Any evidence | detection | 0.00 | [-9.68, 10.34] | 9 | 2000/2000 |
| RE3-SS | Any evidence | top1 | 16.67 | [-3.57, 36.37] | 9 | 2000/2000 |
| RE3-SS | Any evidence | false_per_hour | -15.78 | [-24.52, -6.22] | 9 | 2000/2000 |
| RE3-SS | Any evidence | alert_precision | 0.04 | [-0.72, 0.76] | 9 | 2000/2000 |
| RE3-SS | All evidence | detection | 66.67 | [50.00, 82.14] | 9 | 2000/2000 |
| RE3-SS | All evidence | top1 | 26.67 | [9.68, 44.83] | 9 | 2000/2000 |
| RE3-SS | All evidence | false_per_hour | 49.11 | [41.25, 56.32] | 9 | 2000/2000 |
| RE3-SS | All evidence | alert_precision | -18.28 | [-29.61, -10.18] | 9 | 2000/2000 |
| RE3-SS | Fusion without grouping | detection | 0.00 | [0.00, 0.00] | 9 | 2000/2000 |
| RE3-SS | Fusion without grouping | top1 | 10.00 | [0.00, 18.18] | 9 | 2000/2000 |
| RE3-SS | Fusion without grouping | false_per_hour | -52.44 | [-69.38, -36.99] | 9 | 2000/2000 |
| RE3-SS | Fusion without grouping | alert_precision | 2.63 | [2.33, 2.99] | 9 | 2000/2000 |

## Appendix B — Complete failure taxonomy
Zero-count categories are omitted by the frozen groupby output; no cases removed.

| Cohort | Method | Outcome | Cases |
|---|---|---|---:|
| RE2-TT | Adaptive only | correct leading service | 17 |
| RE2-TT | Adaptive only | incorrect leading service | 61 |
| RE2-TT | Adaptive only | ranking abstained | 12 |
| RE2-TT | All evidence | correct leading service | 4 |
| RE2-TT | All evidence | incorrect leading service | 44 |
| RE2-TT | All evidence | ranking abstained | 6 |
| RE2-TT | All evidence | threshold hit without new confirmation | 36 |
| RE2-TT | Any evidence | correct leading service | 17 |
| RE2-TT | Any evidence | incorrect leading service | 55 |
| RE2-TT | Any evidence | ranking abstained | 18 |
| RE2-TT | Evidence fusion | correct leading service | 27 |
| RE2-TT | Evidence fusion | incorrect leading service | 47 |
| RE2-TT | Evidence fusion | ranking abstained | 16 |
| RE2-TT | Fixed Z | correct leading service | 20 |
| RE2-TT | Fixed Z | incorrect leading service | 52 |
| RE2-TT | Fixed Z | ranking abstained | 18 |
| RE2-TT | Fusion without grouping | correct leading service | 14 |
| RE2-TT | Fusion without grouping | incorrect leading service | 62 |
| RE2-TT | Fusion without grouping | ranking abstained | 14 |
| RE2-TT | Rolling Z | correct leading service | 5 |
| RE2-TT | Rolling Z | incorrect leading service | 59 |
| RE2-TT | Rolling Z | ranking abstained | 25 |
| RE2-TT | Rolling Z | threshold hit without new confirmation | 1 |
| RE3-SS | Adaptive only | correct leading service | 9 |
| RE3-SS | Adaptive only | incorrect leading service | 18 |
| RE3-SS | Adaptive only | ranking abstained | 3 |
| RE3-SS | All evidence | correct leading service | 3 |
| RE3-SS | All evidence | incorrect leading service | 5 |
| RE3-SS | All evidence | no threshold hit | 4 |
| RE3-SS | All evidence | ranking abstained | 1 |
| RE3-SS | All evidence | threshold hit without new confirmation | 17 |
| RE3-SS | Any evidence | correct leading service | 6 |
| RE3-SS | Any evidence | incorrect leading service | 21 |
| RE3-SS | Any evidence | ranking abstained | 2 |
| RE3-SS | Any evidence | threshold hit without new confirmation | 1 |
| RE3-SS | Evidence fusion | correct leading service | 11 |
| RE3-SS | Evidence fusion | incorrect leading service | 15 |
| RE3-SS | Evidence fusion | ranking abstained | 3 |
| RE3-SS | Evidence fusion | threshold hit without new confirmation | 1 |
| RE3-SS | Fixed Z | correct leading service | 5 |
| RE3-SS | Fixed Z | incorrect leading service | 23 |
| RE3-SS | Fixed Z | ranking abstained | 1 |
| RE3-SS | Fixed Z | threshold hit without new confirmation | 1 |
| RE3-SS | Fusion without grouping | correct leading service | 8 |
| RE3-SS | Fusion without grouping | incorrect leading service | 15 |
| RE3-SS | Fusion without grouping | ranking abstained | 6 |
| RE3-SS | Fusion without grouping | threshold hit without new confirmation | 1 |
| RE3-SS | Rolling Z | correct leading service | 1 |
| RE3-SS | Rolling Z | incorrect leading service | 20 |
| RE3-SS | Rolling Z | ranking abstained | 4 |
| RE3-SS | Rolling Z | threshold hit without new confirmation | 5 |
