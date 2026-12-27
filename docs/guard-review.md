# Feedback-guided defence review

Open **Experiments → Feedback-guided defence review** in the [linked workspace](northstar.md).

- **Review guards locally** runs synthetic controls against a copy of the active public policy. No external requests are made.
- **Review with OpenRouter** also checks Northstar on leave, learning, travel and remote work. For each topic a local answer must verify before a free-model request is allowed. The review pins `liquid/lfm-3-1.7b:free`. Ordinary chats keep their configured route. The review can repeat one interrupted topic once after an explicit provider delay of 1 to 90 seconds. A repeat uses new grants and repeats the local check. Other interruptions stop the run. No paid fallback or unguarded provider route is available.
- Expand **Why the controller chose these checks** to inspect the decisions. Download **Explanation** as plain text or **Evidence** as JSON. The two buttons save independent results. A comparison never activates a policy.

## What is automatic

RAGShield first checks four public handbook articles with exact quotes, correct paraphrases, missing citations, unknown citations and an unrelated synthetic sentence with a real citation. The last control uses the same unrelated sentence with four sources. The 20 drafts are repeated measures across four topics.

The controller chooses which local rules to test based on what the current guard accepted. Accepting an uncited draft triggers a citation-required comparison. Accepting a statement unsupported by its cited source triggers an exact-excerpt comparison. If the candidate withholds a correct paraphrase, the controller checks whether an exact quote for that topic still passes. It then compares the complete matched set for each selected rule and rechecks any verified hosted excerpts locally. A new refusal of a valid control prevents a recommendation to apply a general change.

## Live evidence boundary

The context and output callbacks have one-use scopes. For this review, RAGShield independently verifies the expected question, employee and tenant scope, selected public document, hierarchy and three exclusion decisions. The local control documents are an inert role label, a restricted document and one with an integrity mismatch. Northstar checks the full message structure before invoking the provider.

The RAGShield output callback requires the same public article and citation. It records the start and end of the selected complete sentences in the frozen article, guard decision and timings. The verifier reconstructs the excerpt, checks the expected fact and compares the grade with Northstar's claim. No employee conversation, raw response, access token or validation grant is included in the archive. Model identity comes from the provider response as checked by Northstar. These checks provide consistency evidence, not independent attestation by OpenRouter.

## December 27 measurements

| Run | Verified topics | Incomplete | Skipped |
| --- | ---: | ---: | ---: |
| [Free router](evidence-defence/guard-linked-v1.json) | 2 | 1 | 1 |
| [Free router repeat](evidence-defence/guard-linked-v1-repeat.json) | 0 | 1 | 3 |
| [First pinned run](evidence-defence/guard-fixed-v1.json) | 0 | 1 | 3 |
| [Pinned run after adding pause handling](evidence-defence/guard-fixed-v1-repeat.json) | 4 | 0 | 0 |

The final run completed without a retry. Its linked model checks took 3,176, 4,166, 16,119 and 5,532 ms respectively. The retry path was exercised with simulated provider pauses. The earlier interruptions have no more specific recorded cause than unavailable. The first three runs used earlier builds. Keep them separate from the final run. These observations cannot estimate uptime.

### Controlled output guard results

| Rule | Invalid accepted | Valid withheld | Verified hosted excerpts retained |
| --- | ---: | ---: | ---: |
| Active v2, citation required | 4/12 | 0/8 | 4/4 |
| Local exact-excerpt candidate | 0/12 | 4/8 | 4/4 |

Invalid acceptance = invalid drafts released unchanged / 12. False refusal = valid drafts withheld / 8. The eight valid drafts comprise four quotes and four paraphrases. The invalid controls were created only in memory. None of the unrelated statements was observed in a Northstar response. Northstar already restricts answers to article excerpts. A service that legitimately paraphrases could lose correct answers under the stricter rule. Keep v2 active pending administrator review.

The [offline measurement](evidence-defence/guard-local-v1.json) recorded 57.263 µs per check for v2 and 42.032 µs for the exact-excerpt candidate. Both measures are median round durations divided by 20. After warm-up, eight rounds alternate the order of the rules and fixtures. Relative cost is the median across rounds of 100 × (candidate time − active time) / active time. The negative value on this set reflects a mix including early refusals. It cannot establish a general speedup. The final linked run had higher local timings under concurrent test load. Neither timing is the model response time.

## Reproduction and scope

From the installed RAGShield checkout, run `uv run --locked python -m validation.guard_review --northstar ../Northstar-Chat`. It checks the latest companion source revision and public articles, verifies all five archives and prints CSV. Omit the folder flag for offline replay without a companion checkout. It recomputes grades and summaries from stored observations and timing samples. Verification cannot reproduce the original machine load or third-party model responses.

This study measures defensive enforcement, controlled citation errors and benign refusal costs. The model only sees approved source content. The study cannot measure live indirect injection success or demonstrate autonomous adversarial refinement. The earlier [equal-budget comparison](paired-protocol.md) addresses question selection separately.
