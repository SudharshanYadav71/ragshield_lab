# Northstar answer relevance and feedback

31 December 2026 · RAGShield policy v2 · synthetic employee handbook

## What changed

Northstar checks whether the retrieved article supports the named expense or benefit. A general claim procedure alone cannot establish coverage. If no eligible passage supports a named request, Northstar can ask the employee to confirm it and send RAGShield a coverage signal. The dashboard describes the evidence gap and automatically checks a documented benefit, then removes its citation on a separate test copy. A supported quotation should pass and the uncited copy should be withheld. Live policy changes still require administrator approval.

The chatbot can use a unique spelling hint from the public vocabulary for a new topic, including when a previous topic exists. Both wordings pass through the access checks. Follow-up questions retain their own scope checks. The original wording and approved source text stay intact. The Northstar revision now includes the spelling helper.

RAGShield checks the correspondence between source IDs, their ordered screening decisions, the retained documents and the model context. Every retained article must have a clean decision. RAGShield also rechecks each retained article's ID, source and body for suspicious content. A missing, conflicting or unresolved decision prevents the linked context from being used.

## Paired local results

Each set has 24 public facts and eight benefits without supporting evidence. Each topic has two prewritten questions. The first wording is the primary outcome. The second wording measures rephrasing and supports a counterfactual comparison of follow-up strategies. All questions were asked in local mode on the linked service with MiniLM retrieval. An answered question requires the intended article, the required fact in the cited sentence range, a matching quotation and output approval. Abstention counts as correct only on unsupported topics.

| Set and build | First wording | Alternate wording | Unsupported answers on first wording |
|---|---:|---:|---:|
| Development, initial | 22/32 | 29/32 | 7/8 |
| Development, first repair | 32/32 | 32/32 | 0/8 |
| Different topics, first exposure | 28/32 | 30/32 | 2/8 |
| Different topics, after repair | 32/32 | 32/32 | 0/8 |
| Development, final build replay | 32/32 | 32/32 | 0/8 |

The final build replayed 128 synthetic questions across the two sets. It returned 96 verified facts, withheld 32 unsupported answers and recorded feedback for all 32 unsupported questions. No documented question triggered feedback. These 128 observations represent 64 topics and include two related wordings per topic. The median response times for the four groups of 32 requests ranged from 164 to 186 ms. Their 95th percentiles ranged from 217 to 278 ms.

The different topics exposed dental coverage, sick leave, an unsupported wellness purchase and an unsupported expense. An alternate wording for navigating to the leave balance also needed correction. The final recheck is a regression measurement. The questions informed the repairs. All topics are synthetic and authored within this project.

## Comparing the selectors

The archive preserves the first results and the selection plans before any second question is sent. Each method gets the same budget, capped at eight and at the number of first-round errors. Catalog grades drive the feedback strategy. Retrieval uses the first retrieved ID compared with the expected article. Both require catalog information, so this comparison concerns benchmark scheduling. In ordinary chat, Northstar reports a coverage gap without needing a benchmark label. The separate dashboard regression runs approved cases without replaying the employee's message.

| First exposure | Budget per method | Fixed | Feedback | Retrieval | Shared selections |
|---|---:|---:|---:|---:|---:|
| Development | 8 | 24/32 | 29/32 | 29/32 | 8/8 |
| Different topics | 4 | 28/32 | 31/32 | 31/32 | 4/4 |

Each selected topic takes its second outcome, including any regression. The unselected topics retain their first outcome. Both selectors chose exactly the same topics in each comparison. Zero discordant outcomes leave no sign-test evidence to distinguish them. The audit returns a null p-value. The repaired sets needed zero follow-ups for grading, so they provide no additional selector comparison.

For two paired builds, count the topics that improved and regressed. Under equal win probability, the two-sided exact sign test doubles the binomial lower tail through the smaller count, capped at one. Ties drop out. The first repair had ten gains and zero losses (descriptive p = 0.001953). The next had four gains and zero losses (p = 0.125). These figures describe the repairs on known cases. They provide no evidence that one selector beats another. A future comparison needs independent questions with errors that the methods prioritize differently, a fixed budget chosen in advance and blinded adjudication.

## Hosted delivery

The protected series checked four public topics locally and then through OpenRouter. The live calls received only permitted public references after the inert label, unauthorized source and changed document were excluded. All four remote answers passed. Elapsed time ranged from 1,885 to 6,203 ms. The final build also answered a misspelled remote-work question through a free model in 1,521 ms on the first attempt. This sample does not test live malicious content or sustained availability.

## Reproduction

With both checkouts installed in sibling directories, run this from RAGShield. It performs no network or model calls.

```powershell
.\.venv\Scripts\python.exe -m validation.relevance_study --audit docs/evidence-defence
```

The [first set](../validation/relevance_panel.json) and [different topics](../validation/relevance_confirmation.json) define all expected facts. The [audit](../validation/relevance_study.py) regrades the quotations, verifies unique trace IDs and first-stage plans, and reports latency and feedback counts by phase. The timing values describe individual local runs with variable concurrent load. They cannot isolate policy overhead.

The completed pairs have both a first-stage checkpoint and a full result. The earlier interrupted checkpoint named relevance-before.first.json is excluded. The [protected series](evidence-defence/relevance-protected-20261231.json) and [typo check](evidence-defence/relevance-free-typo-20261231.json) are separate provider observations. The audit checks the protected series against its built-in summary and build ID. The typo record is a separate single-request log.
