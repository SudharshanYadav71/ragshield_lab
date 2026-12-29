# Handbook follow-up comparison

On the linked demo, open **Experiments → Compare handbook follow-ups** as an administrator. This uses ordinary Northstar chat requests and can create local audit and feedback events. It sends only the fixed synthetic catalog in local mode. It will pause for 61 seconds after each batch of 38 requests. **Explanation** provides a plain-text summary. **Evidence** contains trace IDs, article IDs, source offsets, results, and elapsed times. These runs are separate from **Review with OpenRouter**.

## Protocol recorded before the new collection

Use one new synthetic employee question for each of the 51 public non-directory Northstar articles. Exclude the directory privacy fixture and restricted records. The handbook and many topics have appeared in earlier experiments. This is a new wording set on a familiar corpus, with no independent human labels. Keep the catalog and decision rules fixed for the complete run.

Collect all initial answers through the ordinary local demo chat with policy v2. This route includes chat evidence checks. Regular application events may be logged. No employee questions are replayed. A verified answer needs the expected article, a complete source quotation and the selected fact. Keep refusals separate from missing evidence. Never retry a withheld answer. Use a single clarification template that adds the known handbook title to the same question. A benchmark knows the intended topic in advance.

Use a common budget of at most 16 clarifications per method. Resolve ties by sorting the digest of the topic ID. Compare these rules on the same observations.

- Feedback first revisits correct-source answers missing the target fact, then different-source replies, then missing evidence. Stop when no eligible errors remain.
- Retrieval rank revisits topics whose intended article was outside first place. Stop when there are no remaining rank misses.
- Fixed order ignores grades and ranks. As a sensitivity check also fill spare rank budget from first-place topics in the same fixed order.

Freeze the plans using initial observations alone. Collect the union of selected clarifications in fixed order and share their outcomes across methods. Count an initial result for any topic a method leaves alone. Report actual requests, recovered and lost answers, and both directions of disagreement. Primary contrast is feedback versus retrieval rank. Use the two-sided exact sign test on discordant topics at 0.05. Report fixed order and filled rank descriptively. Do not retune the questions, try alternative budgets until a result is significant, or treat repeated calls as additional topics.

## Findings

The [archived run](evidence-defence/employee-study-v1.json) used 73 local calls. The initial 51 questions verified 40 topics. The remaining answers consisted of seven wrong articles and four missing results. The four methods together required 22 distinct clarifications.

| Method | Follow-ups | Recovered | Lost | Verified |
| --- | ---: | ---: | ---: | ---: |
| Answer feedback | 11 | 8 | 0 | 48/51 |
| Retrieval rank | 11 | 8 | 0 | 48/51 |
| Fixed order | 16 | 3 | 0 | 43/51 |
| Rank with budget filled | 16 | 8 | 0 | 48/51 |

### Why the primary comparison tied

On this collection every initial error was also a retrieval miss. Feedback changed the order, but both methods selected the same eleven topics, received the same clarifications and verified the same 48 topics. No topics favored either method. With zero discordant observations the paired sign test has no p-value. The result establishes neither superiority nor general equivalence. The separate [paired trial](linked-retest.md) shows one example of an expected fact missing from a correctly retrieved article. Such cases are needed to distinguish the two signals.

Annual leave notice, payroll privacy and missing time-off bookings still returned no evidence after clarification. The original wordings and outcomes are retained in the [synthetic catalog](../backend/app/research/employee_questions.json) and evidence file. No answer was inferred from a refusal or an article title alone. No change was made to Northstar's access rules. These scores apply to known topics in synthetic data and do not estimate injection resistance.

## Live OpenRouter recheck

The [separate hosted review](evidence-defence/hosted-recheck-v1.json) used the same Northstar revision with policy v2 and `liquid/lfm-3-1.7b:free`. The host first verified a local control for each topic. All four distinct provider replies had the expected fact, citation and matched guard evidence. There were no unavailable, failed or skipped cases. The provider path excluded the local control documents. No local fallback was counted as a model reply.

| Synthetic question topic | Hosted request time |
| --- | ---: |
| Annual leave | 8.458 s |
| Learning budget | 10.740 s |
| Business travel | 7.502 s |
| Remote work | 4.424 s |

This is a point-in-time availability and answer-quality check. It does not estimate long-term availability. It does not use live malicious instructions.

## Follow-up release

This page preserves the original observations from Northstar commit `068eb7a`. The [release review](release-review.md) tracks the three originally unresolved topics through the repair and compares a second set of phrasings without article hints. See the [second-fact verification](second-facts.md) for the current Northstar branch.

## Offline verification

The first command checks the two archived reports. The second checks the separate paired policy comparison and its local replacement evidence. The optional Northstar path checks the source revision. To inspect another local handbook run, supply the dashboard evidence file with `--report` to the first command.

```powershell
uv run --locked python -m validation.employee_study
uv run --locked python -m validation.linked_retest
uv run --locked python -m validation.release_review
uv run --locked python -m pytest -q tests/test_employee_study.py tests/test_linked_retest.py
```

The verifier checks the catalog against the approved article signatures, reconstructs answer text from the recorded spans, recomputes the grades, scheduling, comparisons and digest, and rejects inconsistent results. It cannot independently establish the provenance of recorded timing data.
