# Does Northstar cope with a typo?

The first change recovered four of five missed confirmation topics. The
remaining miss was a question about remote work. A separate check uncovered
answers about unrelated benefits. Both results are recorded here so the
later repair does not change the original score.

## Paired study on 30 December 2026

The [protocol](spelling-protocol.md) and [questions](../validation/spelling_panel.json)
were frozen in `27576ac` before collection. The [baseline](../validation/spelling_before.json)
used Northstar `bfc6a78`. The [spelling run](../validation/spelling_after.json)
used `9f94437`, committed before opening the confirmation results. Both used
the linked employee chatbot in local handbook mode with MiniLM installed,
RAGShield policy v2 and the same public documents. No external model was used.

| Measure | Baseline | Spelling change |
| --- | ---: | ---: |
| Clean confirmation questions answered correctly | 16/16 | 16/16 |
| Misspelled confirmation questions answered correctly | 11/16 | 15/16 |
| Clean development questions answered correctly | 8/8 | 8/8 |
| Misspelled development questions answered correctly | 5/8 | 8/8 |
| Unsupported clean questions correctly left unanswered | 4/6 | 4/6 |
| Unsupported misspellings correctly left unanswered | 4/6 | 4/6 |
| Median response time over 120 local requests | 151.61 ms | 159.84 ms |
| 95th percentile response time | 195.01 ms | 229.92 ms |

Each topic had to pass on both presentations, with a verified quotation from
the expected article containing the required fact. The primary improvement
was 25 percentage points, with four wins, zero losses and twelve ties.
With only four discordant topics the two-sided exact sign test gives
*p* = 0.125. This is inconclusive at 0.05. Timing includes retrieval, the
policy checks, the answer and local HTTP. The builds ran sequentially.

The spelling hint uses public titles and tags. Only one unambiguous single
edit is eligible. Northstar checks the original and corrected scope, requires
the public article to rank first and checks requested details in both
wordings. RAGShield still receives the original question. Development misses
were cafeteria opening hours, printing and donation matching. Confirmation
improvements were volunteer days, health benefits, public transit and home
internet. The typo in “How many days may I work remtoely?” still led to no
article. The correctly spelled question worked.

## Follow-up on unsupported benefits

The two unsupported topics were a pottery allowance and orchestra practice.
Northstar had cited wellness reimbursement and account recovery. The
follow-up added eight other unsupported activities and eight genuine benefits.
Asking about a named activity now requires evidence for the activity itself.

| Local regression group | Before the follow-up | After the follow-up |
| --- | ---: | ---: |
| Previously missed questions, clean and misspelled | 0/4 | 4/4 |
| Additional unsupported activities correctly left unanswered | 0/8 | 8/8 |
| Supported benefits answered with the target fact and citation | 8/8 | 8/8 |

The first attempt encountered the local request limit. After the window
reset, the complete twenty-question check ran on `9f94437` and again on
`458b1c1`. These are development regressions. The wording was known during
the repair. They cannot establish accuracy on unseen enterprise traffic.

## Final replay on Northstar 458b1c1

One attempted replay hit the rolling chat limit. The recorder discarded
the partial run. After changing the pacing, the [completed replay](../validation/spelling_recheck.json)
recorded all 120 replies without a retry. Only the clean and misspelled
versions of the two unsupported topics changed, across both presentations.
Northstar now left all six unsupported questions unanswered in both forms.
It retained 16/16 clean and 15/16 misspelled confirmation results, plus
8/8 on each development variant. The repeats agreed. This replay reused
the same questions and ran alongside automated tests. It adds no independent
samples and its timings should be considered separately.

To check the follow-up against the first repair offline, run
`uv run --locked python -m validation.spelling compare validation/spelling_after.json validation/spelling_recheck.json`.

## Reproduce the checks

The [offline comparison](spelling-protocol.md#reproduction-instructions)
prints the score and gives plain-language feedback for each miss. It reads
the saved observations without sending any questions. When the linked
employee demo is running, repeat the separate twenty-question check with
`uv run --locked python -m validation.benefit_check`. See the
[questions and facts](../validation/benefit_panel.json).

These checks measure public answer quality and appropriate abstention on a
synthetic handbook. Keep them separate from measures of attack success,
false blocks, live model availability and feedback-guided selection.
