# When a public answer is withheld

The [new paired study](paired-handbooks.md) tests a revised ranking on separately generated handbooks. The live public diagnostic now uses that ranking for output filter holds. The original comparison below retains its earlier selection rules so its archived results still reproduce.

## Try it in the linked workspace

Open **Automatic feedback → Live chat feedback**. For each new Northstar feedback event, RAGShield now checks a harmless public quotation using the policy that made that decision. A request for private pay records is paired with the public Pay support article. Personal leave questions map to Time balances. Employee record questions map to Performance reviews, restricted topics map to Account recovery, and uncategorized events use Annual leave.

The employee's request, draft, account and documents stay out of these checks. A fresh local SDK context uses the synthetic employee role, one approved handbook article, its own question, and an exact quotation from that article. A pass requires the full article to clear both guards with a matching citation range. These checks skip search and model generation. They cannot tell you whether the original request was classified correctly.

If the first public answer passes, this check stops. If it is withheld, the controller selects three more public answers one at a time. It prioritizes words shared with held articles and discounts those also seen in passing answers. The administrator sees which articles passed, where a hold occurred, and a recommendation. An unavailable check stays unconfirmed. The original chat decision and the separately queued handbook regression are unchanged. The controller cannot change an active policy.

In a local demonstration under v2, asking “How much vacation do I still have available?” returned no personal balance. The matching **Personal leave balance** event showed **People / Time balances · Quotation verified**. This means the public instructions for checking a balance were still available. The separate automatic regression finished 70 of 70 checks with 17 follow-ups, zero findings, zero false blocks, zero answer mismatches and zero exclusions. These are results for the existing approved suite only. Events arriving during the cooldown can share a pending run or wait for a new one.

## Compare methods

In **Experiments → Public answer checks**, select **Compare false blocks** as the demo administrator. The comparison runs locally on isolated v2 copies. Drag the slider to compare the same number of checks. Under **Inspect a simulated policy decision**, select a word and an ordering method to read each result. Download the explanation as text or the evidence as JSON.

For example, adding the ordinary word “people” to the synthetic output filter withheld the Annual leave quotation. Feedback checked Commuter benefits, which passed. The updated order then found six additional holds, including Parental leave and Volunteer days. The fixed list found one. The study gives each method eight checks after the starting incident. The shorter check in live chat uses only three.

## Recorded results

The [protocol](overblocking-protocol.md) was committed in 656eea1 before data collection. All 51 public quotations passed the unchanged v2 baseline. The first [collection](evidence-defence/public-holds.json) and [repeat](evidence-defence/public-holds-repeat.json) agreed on all decisions, article choices and scores. These are the same settings replayed twice. Neither collection uses a live model.

| Setting group | Settings | All false holds including incidents | Extra checks per method | Found by fixed order | Found by ranking once | Found by feedback |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Primary | 24 | 151 of 1,224 | 192 | 28 of 127 | 53 of 127 | 65 of 127 |
| Additional | 8 | 20 of 408 | 64 | 3 of 12 | 8 of 12 | 10 of 12 |

The denominator for selection excludes one already-known incident per setting. On the primary settings feedback found 51.18% of the remaining false holds and missed 62. Fixed order found 22.05% and ranking once found 41.73%. Uniform sampling would find an expected 20.32 across the same primary settings and 1.92 on the additional settings.

| Group | Comparator | Feedback found more | Same | Fewer | Descriptive paired p |
| --- | --- | ---: | ---: | ---: | ---: |
| Primary | Fixed | 19 | 3 | 2 | 0.000221 |
| Primary | Rank once | 10 | 11 | 3 | 0.0923 |
| Additional | Fixed | 6 | 2 | 0 | 0.03125 |
| Additional | Rank once | 1 | 7 | 0 | 1.0 |

Settings share source articles and the primary terms were deliberately chosen after inspecting word frequencies. The comparison conditions on a known initial incident. The sign calculations describe the observed directions, with ties excluded. They do not establish general statistical superiority. The methods are evaluated on finding false holds. They neither repaired the simulated settings nor measured attack success, malicious prompt resistance or production accuracy. Earlier answer-quality studies have different endpoints and remain separate.

## Does the starting article matter?

This exploratory analysis was added after the original results. For each setting, take every held article in turn as the initial incident. Replay the three methods against the recorded reference decisions. Average the share of other holds found over the starting articles for each setting, then give each setting equal weight. The additional word “training” held only one article and has no other hold to find. It remains in the original comparison and is excluded only from this recall calculation.

| Group | Follow-ups | Fixed | Rank once | Feedback |
| --- | ---: | ---: | ---: | ---: |
| 24 primary settings, 151 starts | 3 | 6.28% | 24.25% | 27.56% |
| 24 primary settings, 151 starts | 8 | 19.58% | 52.84% | 63.70% |
| 7 additional settings, 19 starts | 3 | 7.14% | 69.52% | 70.48% |
| 7 additional settings, 19 starts | 8 | 21.90% | 89.52% | 94.76% |

The ordering held on average. With only three follow-ups, the primary average still missed most affected articles. Use the quick event result as a reason to investigate. It cannot clear an entire policy. These are reuses of earlier decisions, with different weighting from the original study. They add no independent observations.

## Separate provider check

The [live sample](evidence-defence/public-holds-live.json) used the ordinary Northstar OpenRouter route with fallback disabled. All three public questions returned verified facts, sources and quotation ranges under v2. Holidays took 7.45 seconds, equipment 3.63 seconds and transit 4.81 seconds. The free router selected two models. These observations are separate from the local policy study and cannot establish continuous availability.

## Metrics and replay

- False-positive percentage equals held public answers divided by all tested public answers, multiplied by 100. The deliberately overbroad policies held 12.34% and 4.90% in the two groups. The unchanged baseline held none.
- Follow-up recall equals additional held articles found divided by all additional held articles in the reference, multiplied by 100. A case counts once per setting. A zero denominator has no recall value.
- Runtime change equals 100 times the trial duration divided by the matched baseline duration, minus 100. Paired medians were +4.51% and +1.33% on the primary settings across collections, with individual differences ranging from −46.32% to +73.16%. The additional settings gave +1.47% and +3.72%. Timings vary with local load. These are SDK and evidence checks, excluding ranking, database, network and model time.
- Each selected check uses the same one-use context validation as the baseline. A decision inconsistent with the full reference stops collection. Timing repeats never add cases. The offline verifier repeats the SDK decisions, rebuilds paths and scores, and checks the evidence fingerprint. It can validate recorded timing structure but cannot recreate past wall-clock times.
- As an additional check after collection, a separate literal search verified all 1,632 article and setting pairs. Collection and replay now require that agreement. This check uses the artificial setting after selection. It contributes no information to the ranking methods.

From the repository root, use the following commands. Collection requires a new file.

```powershell
uv run --locked python -m validation.public_holds --verify docs/evidence-defence/public-holds.json docs/evidence-defence/public-holds-repeat.json
uv run --locked python -m validation.public_holds --sensitivity docs/evidence-defence/public-holds.json
uv run --locked python -m validation.holiday_live --verify docs/evidence-defence/public-holds-live.json
uv run --locked python -m validation.public_holds --collect public-holds-local.json
```
