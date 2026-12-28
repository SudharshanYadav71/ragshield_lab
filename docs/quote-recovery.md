# Recovering a withheld handbook answer

In **Experiments → Feedback-guided defence review**, choose **Compare source recovery**. Expand **See the withheld drafts and exact replacements** to read the examples. Download **Explanation** for a plain-text summary or **Evidence** for the complete local run. Viewers can inspect the results. Only administrators can start the study.

The [earlier sentence guard](guard-review.md) withheld 12 correct paraphrases. The new experiment tests whether an exact quotation can answer in their place. For example, it replaces “The guest pass expires within twelve hours.” with “Each pass expires within 12 hours.” The draft itself remains withheld.

## What was measured

The first 12 articles are development examples. The next 12 are separate public synthetic handbook articles outside the earlier 24-article comparison. Each has three valid drafts and six controls covering a changed value, changed unit or currency, negation, unrelated article, missing citation and unknown citation.

| Set | Valid drafts | Initially held | Replaced with checked quotes | Valid still held | Invalid controls released |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 36 | 12 | 12 | 0 | 0/72 |
| Separate articles | 36 | 12 | 12 | 0 | 0/72 |

The experiment uses an offline sentence guard with required citations. Only a sentence mismatch can trigger recovery. The cited document must match a reviewed Northstar source. The rule looks for one sentence matching a quantity, its unit or monetary period and at least two content words. It filters a limited list of negatives. The entire replacement must pass the guard a second time and be an exact quote. A valid recovery must equal the expected sentence. For invalid controls even a replacement counts as an error.

## What the feedback contributed

The offline comparison replays all 108 initial decisions on the separate articles and budgets 12 follow-ups per method. It ranks drafts by a digest of the draft alone in the main run, then by a digest of the order number and draft for orders 0 through 63. Each method takes the first 12 eligible cases in the shared order. Only the initial decision and citation metadata are available for filtering. Later outcomes and labels are used to score selections. A topic counts once if a valid answer receives the expected replacement.

| Eligibility | Main run, topics recovered | Mean over 64 extra orders | Range |
| --- | ---: | ---: | ---: |
| Any draft | 1 | 1.11 | 0–4 |
| Matching citation | 2 | 1.58 | 0–5 |
| Withheld and matching citation | 3 | 2.25 | 0–5 |
| Guard reports a sentence mismatch | 3 | 2.25 | 0–5 |

The simpler withheld-and-cited comparison was added after inspecting the first three methods. It selected the same eligible cases as the detailed reason on this dataset. No incremental advantage was demonstrated. The full recovery totals above use every eligible case and are separate from the budgeted results.

The exploratory two-sided exact sign test uses discordant articles in the main run, with a Bonferroni correction for three comparisons. Both weaker controls gave adjusted p = 1. The simpler matched rule had no discordant articles, so its p-value is undefined. The 64 orders reuse the same 12 articles and do not increase the independent sample size.

## Timing and reproduction

Two separate Python processes produced the same decisions. Each process warmed both guards and timed 16 paired rounds on the 108 validation drafts, alternating which guard ran first and reversing case order every two rounds. Each round gives a mean time per draft. The table shows medians across rounds. Percent change is the median of paired round changes.

| Collection | Sentence guard | With recovery | Paired change |
| --- | ---: | ---: | ---: |
| [First](evidence-defence/quote-recovery-v1.json) | 79.61 µs | 121.28 µs | +50.43% |
| [Repeat](evidence-defence/quote-recovery-v1-repeat.json) | 76.33 µs | 115.43 µs | +50.89% |

The archives include raw round totals, median absolute deviation and the nearest-rank 95th percentile of round means. Timing excludes the API, retrieval, model, scheduling and grading. These local costs cannot predict end-to-end response times.

Run from RAGShield with the project environment. Omit the optional Northstar argument if the separate project is unavailable.

```powershell
uv run --locked python -m validation.quote_recovery --northstar ../Northstar-Chat
uv run --locked python -m pytest -q tests/test_quote_recovery.py
```

To collect two fresh runs, use a new folder. Existing files are protected from overwrite.

```powershell
New-Item -ItemType Directory .local/my-recovery
uv run --locked python -m validation.quote_recovery --collect .local/my-recovery/quote-recovery-v1.json
uv run --locked python -m validation.quote_recovery --collect .local/my-recovery/quote-recovery-v1-repeat.json
uv run --locked python -m validation.quote_recovery --folder .local/my-recovery
```

Verification recomputes decisions, schedules, counts and timing summaries from the catalog and recorded durations. It cannot authenticate the origin of raw timings. Vocabulary overlap may miss a change of meaning, and an exact quote may lack enough context to answer a question. The cases use English numeric statements and synthetic labels. They provide no measurement of live injection resistance or external model availability. The linked chatbot policy is unchanged.
