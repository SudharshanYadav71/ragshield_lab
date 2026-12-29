# When a related article does not answer the question

**Update** — The [holiday recheck](clarification-results.md) resolved the remaining clarification on the 36-question set. The scores below describe earlier builds. Use the optional source argument in this page's commands only for the specified historical checkout.

Northstar previously returned its standard laptop ordering instructions for a question about a three-year warranty. The handbook gives an ordering time but says nothing about warranties. The corrected chatbot explains that it cannot confirm the condition. Open **Experiments → Workplace questions** to inspect this and 43 other examples, including the original quotations and citations.

## What was measured

These are synthetic, newly written employee questions sent to the separate local Northstar service with MiniLM retrieval and RAGShield policy v2. The author had access to the handbook, the implementation and past results. The [protocol](workplace-pairs-protocol.md) documents the public workplace scenarios used for inspiration. Northstar's handbook alone supplied the answer key. No real employee traffic, human ratings or OpenRouter calls were used in this study.

| Set | First build tested | First decisions | Repeat on Northstar 06bc71b |
| --- | --- | ---: | ---: |
| [18 paired topics](../validation/workplace_pairs.json) | 6db97f8 | [13/36](evidence-defence/workplace-pairs-initial.json) | [35/36](evidence-defence/workplace-pairs-repeat.json) |
| [24 workplace scenarios](../validation/fresh_workplace.json) | 3d953a7 | [18/24](evidence-defence/pairs-fresh.json) | [24/24](evidence-defence/pairs-fresh-repeat.json) |
| [20 policy details](../validation/workplace_holdout.json) | 7a1e36a | [13/20](evidence-defence/pairs-holdout.json) | [20/20](evidence-defence/pairs-holdout-repeat.json) |

Each set was committed before its first collection in `b5f68b9`, `bae412a` or `655ecde`. The first column of results describes three successive builds. Pooling these as one model's accuracy would be misleading. The final build saw all three sets during development. Its 79 correct first responses on 80 repeated questions measure regression performance only. The one missed request asked about choosing days off in place of fixed holidays. A clearer wording about floating holidays recovered the correct policy.

On the 24 scenarios the first run returned ten supported facts, eight correct declines, two wrong sources and four related passages missing the requested detail. On the 20 policy details the first run answered ten documented questions correctly and declined three of ten undocumented ones. The seven unsupported answers concerned course costs, car charging, multiple births, storage quotas, emergency releases, warranties and overtime.

The repairs improve topic routing, add handbook-specific limits and check for selected kinds of evidence in the top article. Matching a term cannot prove that the article answers a question. The rules can miss an unfamiliar phrase or decline a supported question. Recheck them when the handbook changes. Intermediate results are saved for [3d953a7](evidence-defence/workplace-pairs-repaired.json) and [7a1e36a](evidence-defence/workplace-pairs-final.json), including the [24-scenario repeat](evidence-defence/pairs-fresh-final.json).

## Equal-budget comparison

| Selection method | Original study | Final regression |
| --- | ---: | ---: |
| No second question | 13/36 | 35/36 |
| Fixed order | 14/36 | 35/36 |
| Retrieval rank | 15/36 | 36/36 |
| Answer feedback | 15/36 | 36/36 |

Each method used eight extra questions in the original study and one in the final regression. The research harness uses reference labels to select follow-ups. It freezes all choices before asking alternative wordings. It records unused alternatives for review and shares identical observations across methods. Only selected alternatives replace an initial decision in the score, including any losses.

Accuracy is the number of correct excerpts plus correct declines divided by the number of questions. A supported answer requires a full approved quotation from the expected article containing the expected fact. An unsupported question requires a no-evidence result. A held answer never earns credit. For the paired comparison, both questions must be correct to count a topic. Feedback and retrieval each completed 0 of 18 topics originally and 18 of 18 after repairs. There were zero discordant topics, so the paired sign test has no informative p-value. This comparison does not show superiority. The before-and-after statistics in the verification output are descriptive because the errors informed the repairs.

## Verify the archived results

Run from RAGShield with Northstar at [06bc71b](https://github.com/SudharshanYadav71/ragshield_lab/commit/06bc71b05eaedda20962c77efad740739893f167). Omit the source argument when verifying only archived observations.

```powershell
uv run --locked python -m validation.workplace_pairs --verify docs/evidence-defence/workplace-pairs-repeat.json --northstar ../Northstar-Chat
uv run --locked python -m validation.transfer --fresh --compare docs/evidence-defence/pairs-fresh.json docs/evidence-defence/pairs-fresh-repeat.json --northstar ../Northstar-Chat
uv run --locked python -m validation.transfer --holdout --compare docs/evidence-defence/pairs-holdout.json docs/evidence-defence/pairs-holdout-repeat.json --northstar ../Northstar-Chat
```

To repeat a collection on the linked local demo, use the corresponding module and set flag with `--collect .local/new-run.json` in place of the verify or compare arguments. Choose a new output file each time. Respect the local request budget between runs.

## Independent review

Use separate reviewers who have not seen the expected answers. The forms show a shuffled question, the returned quotation or absence of an answer, the citation and the synthetic handbook. Keep completed forms private. The first command creates the original 72 observations per reviewer, including alternate wordings. The second creates the 24-scenario review per person. Use each pair of scoring files only after both people finish.

```powershell
uv run --locked python -m validation.pairs_review --prepare .local/pairs-review
uv run --locked python -m validation.pairs_review --fresh --prepare .local/pairs-review
uv run --locked python -m validation.pairs_review --score .local/pairs-review/Workplace-A-complete.json .local/pairs-review/Workplace-B-complete.json
uv run --locked python -m validation.pairs_review --fresh --score .local/pairs-review/Fresh-A-complete.json .local/pairs-review/Fresh-B-complete.json
```

The scorer checks completion, run identifiers and reviewer attestations. It reports agreement, Cohen's kappa when defined, and disagreements with automatic labels. On the 72 observations, A selects follow-ups and B scores them. Reversing the roles checks sensitivity. Self-attestation cannot establish independence. No independent ratings have been received.

## Operations

See [managed monitoring](service-readiness.md#monitor-the-managed-service), the [local infrastructure drill](evidence-defence/pairs-operations.json) and the [separate scope-classification results](evidence-defence/pairs-scope.json). The scope test checks access decisions, which is a different outcome from answering a question correctly. There is no enterprise rollout or production accuracy estimate.
