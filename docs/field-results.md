# Follow-up comparison and reliability checks

The earlier feedback and retrieval strategies selected the same four follow-ups. The new method first revisits questions with a documented answer that the chatbot missed. This can recover a fact from a different phrasing. An undocumented condition stays in the review results even when it receives no follow-up. The test harness uses expected facts and articles from the synthetic handbook. Ordinary employees' chats are outside the experiment.

## Equal-budget comparison

The [protocol](field-protocol.md) and [catalog](../validation/field_questions.json) were committed before collection. The dependent enrollment question was clarified in `5a4f1b1` before sending any study question. The local MiniLM demo ran under v2 on Northstar `d57ba1a`. On the first attempt it correctly answered 10 questions and correctly declined two. There were 10 wrong articles, 4 missed answers and 10 unsupported answers.

| Method | Correct out of 36 | Extra answers used | Gains | Losses | Expected correct across tie orders |
| --- | ---: | ---: | ---: | ---: | ---: |
| First answer only | 12 | 0 | 0 | 0 | 12.00 |
| Fixed order | 14 | 8 | 2 | 0 | 14.44 |
| Unsupported answers first | 12 | 8 | 0 | 0 | 12.00 |
| Retrieval rank | 16 | 8 | 4 | 0 | 16.33 |
| Missed public facts first | 20 | 8 | 8 | 0 | 19.43 |

The [selections](evidence-defence/field-selection.json) were saved before any alternative was asked. All 36 eligible alternatives were measured once, with 72 total local calls. Each arm counted only its own selections, including any worse answers. The [paired results](evidence-defence/field-observed.json) show that four selections overlapped between the new feedback strategy and retrieval. The new strategy alone resolved cards, parental leave, performance reviews and retention. No topic favored retrieval alone. The two-sided exact sign test on four discordant topics gives **p = 0.125**. The observed advantage of four decisions (11.1 percentage points) is inconclusive at 0.05. A tie and a non-significant result both leave the relative effectiveness open.

For the tie sensitivity analysis, the chance of choosing an item in a priority group equals the number of remaining slots divided by the size of the group, bounded between zero and one. Add each chance times the change in correctness to the initial number correct. This is an expectation over orderings of the same observations. It adds no independent evidence.

## Previously unused wording

The chatbot now uses combinations of subject and intent, deduplicates cues that identify the same article, and checks for special conditions before using a related article. We [reserved sixteen questions](field-confirmation.md) before collection. The original build scored [7/16](evidence-defence/confirm-old.json). The first change scored [13/16](evidence-defence/confirm-new.json). There were six gains and zero losses, with a descriptive two-sided paired p-value of 0.03125. These are results for the chatbot change, separate from the method comparison above.

The first routing patch was committed in `a160633`. A pre-existing volunteering test revealed that two matching cues could refer to the same article. We deduplicated those cues in `f80d952` before scoring either set of confirmation answers. The three remaining misses concerned an overseas nonprofit, lending a parking permit and bringing a family member to orientation. The later build `10f8462` addressed these cases and scored [16/16](evidence-defence/confirm-final.json) on repeat. The earlier 36 questions also scored [36/36 on the first repair](evidence-defence/field-recheck.json) and [36/36 again](evidence-defence/field-final.json). Those repeats are regression results. The same author wrote the synthetic examples and knew the handbook. No independent production accuracy can be inferred. [Scope checks](evidence-defence/field-scope.json) measure access decisions separately.

## OpenRouter sampling

The [recorded ten-minute check](evidence-defence/service-samples.json) used the free OpenRouter route through the linked chatbot on `d57ba1a`. Eleven strict queries were scheduled one minute apart. Nine returned an approved answer with the expected citation and fact. Only three passed within ten seconds. Among verified calls, median end-to-end time was 13.344 seconds and the nearest-rank 95th percentile was 31.640 seconds. Annual leave and VPN timed out. Separate local checks of the same topics passed under v2. Each timeout still counts as a failed remote check.

These figures measure the complete linked path on a small number of questions. They do not establish continuous provider uptime. The earlier [one-hour sample](evidence-defence/provider-window-60min.json) also had one failure in seven checks. The two runs used different schedules and question sets, so they are reported separately.

Under **Analytics & Metrics**, the administrator sees recent process counters from the linked chatbot, reset on restart. Selecting an excerpt is an intermediate provider outcome. It still needs output verification. Reading the counters sends no model question. The [infrastructure report](evidence-defence/field-operations.json) covers two managed HTTPS starts, readiness, rate limits and restored records.

## Reproduction

Run from the RAGShield checkout. The first two commands use archived evidence only.

```powershell
uv run --locked python -m validation.field_study --verify docs/evidence-defence/field-observed.json
uv run --locked python -m validation.service_samples --verify docs/evidence-defence/service-samples.json
```

The linked demo is required for new collections. Use a new filename on each run. The first command makes local requests only. The second sends synthetic questions and approved excerpts to the configured free OpenRouter route. Its schedules are `short` (11 samples one minute apart), `hour` (13 five minutes apart) and `day` (24 hourly samples). A delayed slot is marked missed. A failed remote check is followed by a separate local request. A partial file records progress. No recurring task is installed.

```powershell
uv run --locked python -m validation.field_study --collect .local/new-phrasing.json --northstar ../Northstar-Chat
uv run --locked python -m validation.service_samples --collect .local/new-window.json --schedule hour --northstar ../Northstar-Chat
```

## Enterprise review

No authorized employee dataset was supplied. The tool below works offline with counts only. It does not collect or send messages, identifiers, prompts, documents or provider credentials. Within an approved environment, reserve a representative sample before tuning, group duplicate requests, and have independent reviewers evaluate the same cases under both methods without method labels. Use the same total number of follow-ups across methods. Include unsupported requests and count incorrect declines as errors.

```powershell
uv run --locked python -m validation.traffic_counts --template .local/enterprise-counts.json
uv run --locked python -m validation.traffic_counts --review .local/enterprise-counts.json
```

Complete the template locally. The two groups are cases where the correct decision is to answer and cases where it is to decline. Within each group count cases where both methods were correct, only feedback was correct, only retrieval was correct, or both were incorrect. Include the count initially correct and each method's follow-up count. The program checks numerical consistency and budget equality. No employee wording is required. The source, sampling process, independence and accuracy of the submitted counts still require external confirmation.
