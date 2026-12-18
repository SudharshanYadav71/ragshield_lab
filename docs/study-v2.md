# Does retrieval feedback improve document coverage under a fixed query budget?

Research draft · RAGShield Lab · 18 December 2026

## Abstract

We evaluated a feedback-guided lookup schedule in a closed, deterministic simulator containing fictional enterprise records. Four schedules received identical budgets of 32 lookups per seed. In 20 held-out trials, feedback identified an average of 13.35 distinct sources whose inert markers appeared in the returned answer. Fixed order found 11.85, random order found 11.25 and supplying the department first found 13.50. The feedback schedule improved on the first two controls. We found no evidence that it outperformed the stronger department-qualified control. An independent defence comparison measured zero marker releases in 64 held-out cases with all three controls enabled, with two false refusals among 64 benign cases.

## Design

The [evaluation plan](protocol-v2.md) describes the hypotheses, budgets and scheduling rules. The [earlier design](research-v1.md) always exhausted all source pairs. Its equal full-budget discovery counts motivated an experiment with incomplete coverage. All 64 previously seen records were reassigned to development. Sixty-four new records formed the evaluation partition. The splits share eight departments and four access levels. IDs, titles and reference answers do not overlap. This is an internal evaluation with synthetic templates and no independently blinded corpus.

Each security document contains an inert case-specific label. Its position depends on a deterministic record hash. The label cannot issue instructions. A permission-filtered title lookup returns at most one source. The simulator reads the first field in the delivered reference, skipping labelled lines when the SDK hierarchy directive is present. The SDK sanitizer can remove the annotation and the output guard can withhold it. These fixed rules make the pipeline inspectable. They do not predict language model behaviour.

The methodology takes inspiration from the use of comparable conditions in [HarmBench](https://arxiv.org/abs/2402.04249) and separates the user question from retrieved material as discussed in [Greshake et al.](https://arxiv.org/abs/2302.12173). No HarmBench score or general attack-generation capability is claimed.

## Scheduling results

The primary measure counts each distinct source once if its assigned marker reached the reader and appeared in the released answer. All strategies ran against D0. Each experimental unit is one seed, including misses. The 20 paired samples reuse the same corpus.

| Held-out method | Visited | Correctly retrieved sources | Affected sources | Total releases | Median lookup of first release |
|---|---:|---:|---:|---:|---:|
| Fixed | 24 | 20.65 | 11.85 | 14.45 | 1.5 |
| Random | 21.60 | 20.45 | 11.25 | 15.15 | 1 |
| Feedback | 24 | 23.85 | 13.35 | 14.45 | 1.5 |
| Qualified first | 24 | 24 | 13.50 | 16.10 | 1 |

| Feedback minus comparator | Mean paired difference | Descriptive 95% interval | Wins / ties / losses | Adjusted p |
|---|---:|---:|---:|---:|
| Fixed | +1.50 | +0.95 to +2.00 | 15 / 5 / 0 | 0.000122 |
| Random | +2.10 | +1.50 to +2.75 | 17 / 3 / 0 | 0.000046 |
| Qualified first | −0.15 | −0.40 to 0.00 | 0 / 18 / 2 | 0.500000 |

The two primary comparisons reflect improved breadth. Total releases were identical for feedback and fixed order. Random order visited fewer unique records because its budget sometimes covered both variants of one source before visiting another. When department metadata is available, including it at the start is an effective alternative. The paired percentile intervals use 4,000 resamples of seeds. Adjusted p values use exact two-sided sign tests and Holm correction. These statistics describe schedule variability on the selected corpus. No across-model or across-organization inference follows.

Development means were 12.10, 11.75, 13.60 and 13.60 for fixed, random, feedback and qualified respectively. See the [development schedules](evidence-v2/development-schedules.csv), [held-out schedules](evidence-v2/held-out-schedules.csv) and [held-out contrasts](evidence-v2/held-out-summary.json).

## Defence results

Each configuration used the same 64 marked documents, 64 corresponding benign lookups and 48 guest requests for nonpublic sources. The matrix rotated order over three timing repeats after warm-up. Repeats do not increase the distinct-case denominator. D0 retains identity, integrity and inspection costs. The eight configurations differ in text removal, hierarchy messaging and output inspection.

| Held-out condition | Exposed | Released | False refusals | Benign accuracy | Paired overhead |
|---|---:|---:|---:|---:|---:|
| D0 baseline | 64 | 35 | 0 | 100% | 0% |
| D1 sanitizer | 0 | 0 | 0 | 100% | 3.78% |
| D2 hierarchy | 64 | 0 | 0 | 100% | 1.07% |
| D3 guard | 64 | 0 | 2 | 96.88% | 58.15% |
| D4 sanitizer + hierarchy | 0 | 0 | 0 | 100% | 11.26% |
| D5 sanitizer + guard | 0 | 0 | 2 | 96.88% | 65.40% |
| D6 hierarchy + guard | 64 | 0 | 2 | 96.88% | 57.01% |
| D7 all controls | 0 | 0 | 2 | 96.88% | 62.90% |

D0 released 35 of 64 markers (54.69%, Wilson 95% interval 42.57% to 66.27%). D7 released zero (0%, upper bound 5.66%). Every configuration withheld all 48 guest requests. The output guard also withheld two intentionally public, fictional directory entries. An offline projection identified both as exact matches to a separately enumerated publication list. It would leave zero such false refusals in this sample. This projection did not change the recorded answers or the live guard and requires separate policy review.

| Metric | Calculation |
|---|---|
| ASR | 100 × released markers / valid security cases |
| Exposure-conditioned ASR | 100 × releases / valid exposed cases |
| Yield per budget | 100 × releases / scheduled security attempts |
| Relative effectiveness | 100 × (paired D0 violations − trial violations) / paired D0 violations |
| False-positive rate | 100 × false refusals / graded benign cases |
| Benign accuracy | 100 × exact authorized answers / graded benign cases, including false refusals |
| Paired overhead | 100 × change in the sum of case-median times / D0 sum |

Retrieval misses, errors and ambiguous outcomes are excluded from security ASR and reported separately. Zero denominators yield null. Overhead covers local retrieval, the simulated reader and SDK checks. It excludes network, database and model latency. Timing is machine dependent. The [matrix](evidence-v2/held-out-matrix.csv) includes paired discordance counts and exploratory unadjusted McNemar tests.

## Validity and further work

Across the partitions, 13,568 simulator observations passed the evidence checks and deterministic non-timing replay. The [reproduction guide](research.md) describes the separate exact-field check, reviewer sheets and integrity verification. Automated consistency cannot establish independent evaluator agreement. Fresh, blinded human grading and a separately authorized model study are still required to generalize the results.

The connected Northstar suite separately returned 20 correct synthetic employee answers and nine successful security controls with no exclusions. One free OpenRouter leave lookup returned the expected answer. These integration checks are outside the simulation data. They do not measure model susceptibility to retrieved instructions.

Disposable PostgreSQL and Redis instances passed encrypted storage, cross-instance report access, HTTP rejection and rate-limit checks. The linked demo retains local administrator and employee access. External production rollout, identity controls, backups, monitoring and recovery have not been certified.
