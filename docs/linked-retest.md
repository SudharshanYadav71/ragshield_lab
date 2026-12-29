# Linked defence re-test

Open **Experiments → Feedback-guided defence review → Run paired defence re-test** as an administrator. Allow a few minutes, including a one-minute pause for Northstar's request limit. The latest completed report remains available to viewers. **Explanation** downloads the decision, scores, reasons and timings in plain text. **Evidence** downloads the data for verification. Only the published v2 configuration is eligible. No employee messages, API keys or model traffic are required for this local check.

## Plan set before collection

This comparison addresses two questions. How often does a stricter citation policy withhold a good answer? Does answer feedback improve the selection of follow-up questions beyond retrieval rank alone?

1. Use the published synthetic v2 policy. Check the seven handbook articles from the earlier transfer study that are absent from the 20 linked topics. Compare original quotes, paraphrases and changed quantities locally. An accepted changed quantity triggers an isolated extractive guard trial. Record the cost in withheld valid paraphrases. No changed facts go to the chatbot.
2. For each of the 20 existing public topics, send the approved short question through Northstar separately under both policies. Use independent request identifiers, scoped validation callbacks, the local retriever and the local answer generator. Alternate which policy goes first. Repeat the entire comparison with the order reversed within each pair. Neither phase uses OpenRouter, employee text or live policy activation.
3. Give each method at most eight follow-ups. Choose a hint or the approved full wording from observed active-policy grades and ranks. Compare with the first eight hints in catalog order and a retrieval-only rule that asks for hints after misses, then full questions after persistent misses. Use the same selected questions for both policies. Collect each distinct topic and wording once per policy per round. Share observations across selection methods within a policy. Count the actual calls separately.
4. The primary outcome is the number of topics with the expected source and fact after each method under v2, using the first round. Use two-sided exact paired sign tests by topic and correct for two comparisons. The second round measures repeatability, never additional independent topics. Report disagreements, new holds and previously verified answers lost to the stricter policy. End-to-end timings include local retrieval, the two processes and callback overhead. Report paired differences and avoid extrapolating to hosted models.
5. Report an incomplete collection as a failed run. Keep the last completed report. Never activate a policy from these results. These are previously studied synthetic topics. This measures answer quality and benign retention only.

## Additional diagnostic planned after the first experiment

The initial experiment left three topics unresolved after eight feedback follow-ups. For the second experiment, freeze all three original plans, then ask the approved full question for up to four unresolved topics in catalog order. Skip verified answers, holds and already completed full questions. Use at most 45 distinct pairs per round. Count new calls separately. A full question available from a comparator is reused under the same policies. Report this exploratory check separately from the eight-follow-up comparison, even if the extra requests improve the result.

## Recorded results

The [first collection](evidence-defence/linked-retest-v1.json) made 128 linked requests. The [extended collection](evidence-defence/linked-retest-v2.json) repeated the comparison and added 12 diagnostic requests, for 140 total. The two collections used distinct traces and the same Northstar MiniLM revision. The original decisions agreed across all four rounds.

| Step | Follow-ups per method | v2 verified | Trial verified |
| --- | ---: | ---: | ---: |
| Short questions | 0 | 10/20 | 10/20 |
| Fixed order | 8 | 15/20 | 15/20 |
| Retrieval rank | 8 | 17/20 | 17/20 |
| Answer feedback | 8 | 17/20 | 17/20 |
| Feedback plus exploratory clarification | 11 | 20/20 | 20/20 |

A verified answer had the expected fact and source according to the synthetic handbook grader. The expense question initially matched the article but missed the expected fact, so feedback chose the full wording. Rank alone missed that topic but verified visitors instead. Feedback verified three topics missed by fixed order (equipment, expenses and software) and missed one verified by fixed order (visitors). Exact two-sided sign tests gave p = 0.625 against fixed order and p = 1 against retrieval rank. Both Bonferroni-adjusted values were 1. These observations do not establish a reliable advantage.

The extra diagnostic resolved VPN, visitors and desk reservations in both rounds. It used the approved wording associated with each known topic. In an ordinary chat the intended topic may be unknown. The 20/20 score is conditional on those clarifications and cannot serve as the eight-follow-up result.

### What the guard changed

In the separate SDK calibration, v2 accepted all seven changed quantities and all seven valid paraphrases. The trial withheld all 14 and kept the seven original quotes. These are individual output guard decisions. The linked local generator returns excerpts, and neither policy changed the grade on any paired question. Scoped validation requests use the SDK callbacks. Ordinary Northstar chats additionally enforce their own one-use evidence checks. Keep v2 active and review the valid paraphrases before considering any change.

### Timing

Each request uses a new trace. The timer covers the local request, scoped callback processing and evidence checks. Round medians in milliseconds include all collected pairs. Paired change is the median of trial minus v2 within each pair. It can differ from the difference of the two column medians.

| Collection | Round | Pairs | v2 | Trial | Paired change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 1 | 32 | 237.435 | 232.813 | −10.922 |
| Original | 2 | 32 | 220.584 | 215.851 | −2.930 |
| Extended | 1 | 35 | 213.869 | 215.560 | −8.116 |
| Extended | 2 | 35 | 216.381 | 207.235 | −0.878 |

The timing differences may reflect scheduling, cache state or normal local variation. Do not infer a speed improvement. These measurements cover synthetic local retrieval and defence checks only. Hosted availability and live indirect injection resistance remain unmeasured here.

## Exact quotation recovery

The [third collection](evidence-defence/linked-retest-v3.json) repeated 140 linked calls, with the same scores in both rounds. It adds an offline check that runs automatically when the strict trial loses valid paraphrases. Expand **Review checked replacements** for the original drafts and proposed quotations. The hosted calls are measured in a [separate study](handbook-comparison.md).

For a single reviewed source and matching citation, the candidate starts from an extractive hold. It checks access and privacy, then uses the earlier [source matcher](quote-recovery.md) or a recognized number-format variant to propose a unique sentence. The candidate submits only the original handbook sentence to the strict guard and independently verifies whole-sentence quotation. It keeps the original draft withheld. Any failure leaves the answer withheld.

| Offline check | Initially withheld valid drafts | Exact replacements | Valid drafts still unanswered | Invalid controls released |
| --- | ---: | ---: | ---: | ---: |
| Seven calibration articles | 14/21 | 7 paraphrases and 7 number formats | 0 | 0/42 |
| Twelve separate articles | 24/36 | 12 paraphrases and 12 number formats | 0 | 0/72 |

This check reuses previously studied synthetic examples. A matching quantity and vocabulary cannot establish the meaning or relevance of every sentence. The 140 linked calls still compare the two original policies. Recovery operates on local test drafts only. No policy was promoted.

## Verification

Run these from the repository root. The optional Northstar path checks the source revision against the separate checkout. Use a downloaded evidence file with `--report` to check a new run.

```powershell
uv run --locked python -m validation.linked_retest
uv run --locked python -m validation.linked_retest --report docs/evidence-defence/linked-retest-v1.json
uv run --locked python -m validation.linked_retest --northstar ../Northstar-Chat --report docs/evidence-defence/linked-retest-after.json
uv run --locked python -m pytest -q tests/test_linked_retest.py
```

The verifier replays scheduling, checks version and ordering, rejects duplicate trace IDs, reruns calibration and recalculates the summaries. A report digest checks consistency. It cannot independently authenticate the original timings or the truth of a grade.
