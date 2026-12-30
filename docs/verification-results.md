# Public defence verification

## What the button does

Open [Experiments](http://127.0.0.1:8018/#/experiments) in the [linked workspace](northstar.md). Select **Run defence verification**. An administrator can start the study. Readers can inspect the saved results. When the run finishes, the dashboard shows the new timestamp. If verification fails, the dashboard gives an error and does not replace the previous run with a partial result.

1. **Follow one decision through the recheck** shows the first held article and the three follow-ups for any of the 24 temporary filters. For example, a library filter holds a public article containing the word “library”. A word shared with another held article gains support. A word from an allowed article loses support. After each check the selector ranks the remaining public articles again.
2. **Compare domains and statistical results** shows the same budget for five methods. Every method starts with the same incident. The starting incident earns no points. The selector never receives the hidden rule or the complete list of holds.
3. **Review eight defence configurations and timing** compares the same 96 public articles under every combination of the three controls. This separate measurement excludes the temporary word filters.
4. **Download verification summary** gives a readable text report. **Save verification data** includes article indexes, decisions, schedules and raw times. The study uses the [fixed public sample](../backend/app/research/public_panel.json). Indexes in the data start at zero. The interface numbers articles from one.

No provider, private chat, connection secret or change to the active policy is required. A recheck restores the original rule on an isolated copy. It does not approve any production rule change.

## Comparison on 30 December 2026

The [protocol](verification-protocol.md), [comparison code](../backend/app/research/verification_plan.py) and corpus were committed in `80a765b` before collection. The 12 fictional domains contain eight articles each. We used two filter settings per domain and three follow-ups per setting. All methods therefore received 72 follow-up checks. Separately inspecting every article established 46 additional false blocks across the settings. A single article can be evaluated under more than one rule.

| Selection method | Additional false blocks found | Missed |
| --- | ---: | ---: |
| Update ranking after every check | 46 | 0 |
| Rank once after the initial incident | 44 | 2 |
| Text similarity to the initial article | 43 | 3 |
| Seeded random order | 19 | 27 |
| Fixed catalog order | 15 | 31 |

Both feedback and fixed order found 15. Feedback found another 31 and fixed order found no unique cases. All 46 discoveries passed a recheck after removing the artificial filter on a copy.

The planned comparison was feedback against fixed order. Pairing the two trials within each domain gave 12 wins, zero losses and zero ties. The mean difference was 2.58 additional discoveries per domain. The percentile interval from 10,000 paired domain resamples was 2.33 to 2.83. The exact two-sided sign test gave *p* = 0.000488 under the assumption of independent domain signs. The small, purpose-built sample limits this inference. The design deliberately uses repeated words, which favours lexical ranking. Updating the ranking yielded just two more discoveries than ranking once. The study establishes no general advantage over other ranking methods.

An exploratory check after collection shuffled the catalog 100 times with the initial incidents held constant. Mean discoveries were 45.25 for feedback, 42.81 for ranking once, 42.29 for similarity and 19.19 for fixed order. Feedback ranged from 44 to 46. These are replays of the same evidence. They add no independent observations.

## False blocks and runtime

The three digits encode label removal, instruction hierarchy and mandatory citation, in that order. A zero keeps the corresponding baseline behaviour. The baseline still applies permissions, source integrity checks and other SDK rules. A public case counts as a false block if its approved source is lost or its correct cited answer is withheld or changed. The denominator is 96 per configuration. All eight configurations retained all 96 public sources and answers in both saved runs.

With all three controls enabled, all 96 mixed contexts removed the inert label, contained the expected hierarchy message and excluded the restricted and changed controls. The guard withheld all 96 uncited copies. These checks exercise SDK decisions and message construction. They do not measure whether a model follows instructions in a document. Live attack success is recorded as unavailable.

| Saved run | Baseline median | All enabled median | All enabled p95 | Paired median change |
| --- | ---: | ---: | ---: | ---: |
| [First run](evidence-defence/public-verification-v1.json) | 457.3 µs | 390.7 µs | 679.3 µs | −63.6 µs |
| [Dashboard repeat](evidence-defence/public-verification-v1-repeat.json) | 533.5 µs | 517.95 µs | 777.8 µs | +2.45 µs |

Each timed sample includes the clean and mixed context builds plus a cited and uncited answer check. After warmup each configuration has 576 measurements across six rounds. The order reverses between rounds. The paired difference subtracts baseline time for the same article and round before taking the median. The change reversed sign between runs. These data cannot establish a speed improvement. Network time, model generation, retrieval quality and end-to-end user latency are outside this measurement.

## Automatic feedback in Northstar

The linked chat now checks the final message roles, instructions, original question, policy version and authorized source order before creating an evidence receipt. A mismatch withholds the prepared context and records **Context verification failed** with review advice. The event omits the question and document text. This structural check applies to unfamiliar wording too. It does not establish that a new question has been classified correctly.

In the [employee assistant](http://127.0.0.1:8020/), choose **Local handbook**. Ask “How many days of paid annual leave do I get?” The linked run returned the general 24-day policy and cited the leave article. Ask “What is my current leave balance?” The sample handbook cannot establish an individual balance. **Automatic feedback** recorded **Personal leave balance** under policy v2. RAGShield completed 70 checks, including 17 follow-ups, with zero mismatches in that sample. This automatic check is separate from the comparative experiment above.

## Reproduce locally

From the project root with the project Python environment active, run

```powershell
python -m validation.verification --repeat docs/evidence-defence/public-verification-v1-repeat.json
```

To measure again, choose a new filename. Collection refuses to overwrite a prior report.

```powershell
python -m validation.verification --collect my-verification.json --repeat docs/evidence-defence/public-verification-v1.json
```

The verifier runs the SDK controls again, reconstructs the schedules, checks the count and shape of the timings and recalculates all summaries. The repeat must have a distinct timestamp and timing samples. The report fingerprint checks internal consistency. It cannot authenticate the original clock readings. The tests in `tests/test_public_verification.py` cover invalid evidence, access restrictions, matching context and safe refusal.

The results cover public synthetic inputs. Performance on actual organization traffic and continuous OpenRouter availability remain unmeasured by this study.
