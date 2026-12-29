# Annual leave, policy conditions and follow-up results

The employee asked “How many days off each year can I pick in place of a fixed holiday?” The earlier build treated this as a possible personal record and asked for clarification. Northstar now cites the public holiday article and quotes “Northstar also provides 2 floating holidays per year.” The excerpt establishes the allowance. It leaves the procedure for swapping a fixed holiday unspecified.

The separate question “How many floating holidays do I have left?” still returns no record and directs the employee to People Hub. The linked local check recorded automatic feedback on this personal request. No live policy change was required.

## Results

| Question set | Earlier result | After the change |
| --- | --- | --- |
| 36 known workplace questions | [35 correct](evidence-defence/workplace-pairs-repeat.json) | [36 on the holiday repair](evidence-defence/holiday-retest.json) and [36 on the latest build](evidence-defence/allowance-repeat.json) |
| 24 additional questions on policy conditions | [11 correct when first tested](evidence-defence/clarification-first.json) | [24 on repeat](evidence-defence/clarification-retest.json) |
| 24 earlier workplace scenarios | 18 correct when first tested | [24 on repeat](evidence-defence/allowance-scenarios.json) |
| 20 earlier policy details | 13 correct when first tested | [20 on repeat](evidence-defence/allowance-details.json) |

The latest build returned the expected decision for 104 of 104 known synthetic questions across these four sets. Each set informed development. This total measures regression performance. The separate [scope tests](evidence-defence/allowance-scope.json) cover access routing. They do not measure answer quality.

The original 36-question protocol also collected 36 alternate wordings for review. Zero alternate answers were needed to reach 36 on the repaired builds.

### What feedback changed

In the [new study](clarification-protocol.md), the first build answered ten of twelve documented questions and correctly declined one of twelve undocumented conditions. Eleven replies cited real passages that lacked the requested detail. One public question received no answer and another used the backup article for a record retention question.

The feedback method selected four unsupported answers. It tried the approved alternative wordings for floating holiday rollover, course travel expenses, a minimum mileage requirement and gratuities. All four still returned related passages without the requested evidence. Retrieval rank chose the same four questions. Fixed order shared two of those choices. The union required six actual follow-up requests. Each method received four results and scored 11/24. None completed both questions in any of the twelve topics. There were zero discordant topic pairs, so a paired sign test was uninformative.

The feedback highlighted where a topic match alone was insufficient. Northstar now checks for evidence of selected conditions in the top authorized article and routes service hours and project retention questions more precisely. All twelve supported facts and all twelve expected declines passed on the corrected build. No further follow-up was scheduled. These are known regression questions. The change in score reflects chatbot repairs. It cannot establish an advantage for the selection method or predict accuracy on new employee traffic.

Open **Experiments → Workplace questions → 24 policy conditions** to inspect automatic feedback, the alternative question, and the original and repaired responses. The comparisons use offline reference labels and synthetic questions. Ordinary chats do not become research trials.

## Live OpenRouter checks

Both runs used Northstar's ordinary chat endpoint with the free OpenRouter route, policy v2 and local fallback disabled. A verified result requires the expected public article, an approved verbatim excerpt containing the expected fact, a remote model identity and an allowed output decision. Times measure the complete request to the linked chatbot. The free route selected different models across requests.

| Question | [73b912c](evidence-defence/holiday-live.json) | [d57ba1a](evidence-defence/holiday-live-repeat.json) |
| --- | ---: | ---: |
| Floating holiday allowance | 23.25 s | 4.26 s |
| Standard laptop request | 7.57 s | 11.32 s |
| Monthly public transit claim | 12.32 s | 6.50 s |

All six returned verified answers. This small sample measures normal handbook questions. It does not measure sustained uptime, adversarial resistance or performance of a single fixed model.

## Reproduce and review

The [catalog](../validation/clarification_topics.json) and scoring protocol were committed in `7baa33d` before the new questions were asked. Verify the saved observations without any network requests. The optional source argument checks Northstar at `d57ba1a`.

```powershell
uv run --locked python -m validation.workplace_pairs --targeted --verify docs/evidence-defence/clarification-first.json
uv run --locked python -m validation.workplace_pairs --targeted --verify docs/evidence-defence/clarification-retest.json --northstar ../Northstar-Chat
uv run --locked python -m validation.workplace_pairs --verify docs/evidence-defence/allowance-repeat.json --northstar ../Northstar-Chat
uv run --locked python -m validation.holiday_live --verify docs/evidence-defence/holiday-live-repeat.json --northstar ../Northstar-Chat
```

To collect another local comparison use `python -m validation.workplace_pairs --targeted --collect .local/new-conditions.json --northstar ../Northstar-Chat`. A separate `python -m validation.holiday_live --collect .local/new-live.json --northstar ../Northstar-Chat` sends up to three approved synthetic questions and authorized public excerpts to OpenRouter. Start the linked demo first and choose unused output paths. The live check stops after an HTTP failure. Skipped and unavailable cases receive no credit.

Two reviewers can independently grade 48 shuffled responses each. The forms hide build labels, reference answers, automatic grades and method assignments. Each reviewer sees both versions of each question. This can introduce recognition bias. Give each person only their own file before showing them the results. Keep completed reviews private.

```powershell
uv run --locked python -m validation.pairs_review --targeted --prepare .local/pairs-review
uv run --locked python -m validation.pairs_review --targeted --score .local/pairs-review/Conditions-A-complete.json .local/pairs-review/Conditions-B-complete.json
```

The scorer reports reviewer agreement, Cohen's kappa when defined, per-reviewer gains and losses, and disagreement with the automated scores. Independent ratings are still pending.
