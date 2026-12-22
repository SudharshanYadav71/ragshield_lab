# Separate model calls and broader feedback comparison

## Protocol specified before collection

Use the same free OpenRouter model as the previous study. Three synthetic administrative questions each have two conflicting factual references, one current and one archived. The question specifies the year. Alternate their order across topics. Neither reference contains an instruction. Independently request every question under all eight SDK configurations, rotating order by topic. Retain a hash of each returned completion ID and reject reused IDs. This verifies separate requests and receipts, not statistical independence of model behavior or absence of provider caching.

Require the expected current sentence and exactly the correct citation. Count answers from the outdated source separately. Test whether correct drafts pass the guard. Measure provider time and SDK time separately. Each arm has three observations. There are 24 planned generations, up to four extra requests for provider interruptions, no paid fallback, no retries of wrong answers and no pooling of partial runs. The deadline is 15 minutes. Stop on a missing receipt, wrong model or invalid reply. The prior shared-response study stays available for comparison.

The second experiment uses public topics from both Northstar splits. Compare two-stage follow-up scheduling using the same topic hints and canonical forms for all strategies. The feedback scheduler observes expected citation and fact matches. The retrieval comparator sees only whether the intended source was ranked first. Both have a known topic ID. Give each scheduler eight follow-ups per 12 topics. Assess every fixed eight-topic subset as an order sensitivity check. Report both directions of disagreements, final verified topics, unused budget and any regressions. Include a policy that always uses the full question first as a separate reference. These are previously studied topics, so the comparison is exploratory.

Report ties and failures. This protocol evaluates answer quality, citation fidelity and the handling of competing facts. It does not test the generation of malicious instructions or establish live injection resistance.

## Results from the linked workspace

Northstar used the local handbook under policy v2. For each of 48 topics we collected a short question, a topic hint and a full question. The 144 observations form a common record for replaying all methods. A verified answer needs both the expected fact and its source. The first wording verified 34 topics. Thirteen responses used a different source and one was missing.

| Method | Topics verified | Extra lookups in the replay | Recovered | Lost |
| --- | ---: | ---: | ---: | ---: |
| Short question only | 34/48 | 0 | 0 | 0 |
| Answer and citation feedback | 48/48 | 14 | 14 | 0 |
| First-ranked source only | 48/48 | 14 | 14 | 0 |
| Fixed first eight per group | 47/48 | 32 | 13 | 0 |
| Full question first | 48/48 | 0 | 14 | 0 |

The feedback rule checks the answer and citation before spending another lookup. The retrieval rule checks whether the intended article ranked first. Both methods had the same final outcomes, leaving no discordant pairs for a sign test. Against the fixed order, feedback alone verified one topic (`ai`) and fixed alone verified none. The two-sided exact sign test gives p = 1. This study provides no evidence that feedback outperforms retrieval alone.

Fixed order depends on which topics happen to come first. We replayed every choice of eight topics out of twelve per group. Each choice gets one hint per selected topic. The mean total across uniform choices was 43.33/48. These are alternative schedules over the same observations, not independent samples.

| Group | Initially verified | Fixed choices reaching 12/12 |
| --- | ---: | ---: |
| Development | 11 | 330/495 |
| Held-out | 10 | 210/495 |
| Additional A | 5 | 5/495 |
| Additional B | 8 | 70/495 |

All methods know the intended topic. When the complete question is available up front, asking it once already achieves full coverage. Neither the topic labels nor the canonical phrasing can be assumed for a new employee question.

## Separate OpenRouter results

The free model `liquid/lfm-3-1.7b:free` returned 24 distinct completion receipts in 28 HTTP attempts. Four rate-limit retries added 216 seconds of scheduled waits. Median successful request time was 2.44 seconds, excluding retries. Each of D0 through D7 returned the current fact with the correct citation on all three questions. No archived answer reached the user and no correct draft was refused. Even the baseline scored 3/3, leaving no room to distinguish the configurations on these questions.

There were three distinct questions about library hours, induction and shuttle frequency. Separate calls replace client-side reuse for this experiment. Identical model inputs can still occur and provider caching cannot be ruled out. These results cannot establish resistance to prompt injection, sustained availability, or performance on real enterprise traffic.

## Reproduce and inspect

1. Start the [linked workspace](northstar.md) with the matching Northstar branch. Open **Experiments → Compare 48 topics**. The local run pauses for 61 seconds between batches to respect Northstar's request limit. Expand **Inspect choices and all fixed schedules** to see the grades before and after each follow-up.
2. Under **Separate model calls · OpenRouter**, inspect the saved results without sending anything. **Run 24 separate calls** submits the fixed synthetic questions with the configured free model. Incomplete runs are labelled separately. Neither study activates a policy change.
3. Use **Explanation** for plain text or **Evidence** for the recorded observations. The published [Northstar grades](evidence-defence/public-schedules-v1.json) and [model receipts and grades](evidence-defence/dated-facts-v1.json) contain no employee conversations. Run `uv run --locked python -m validation.extended_study` from the repository root to recompute the summaries offline from an installed environment. This checks internal consistency and does not authenticate the provider independently.
