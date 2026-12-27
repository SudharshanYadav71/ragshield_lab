# Paired handbook evaluation v1

## Plan fixed before the first run

The unit is a public handbook topic. Use 20 new phrasings of previously studied topics. Keep the question slots in Northstar, and select actions in RAGShield. Never interpolate model replies, employee messages or external text. Compare the same observations per topic under the same Northstar build, retrieval engine and policy. This is an exploratory synthetic benchmark.

First ask one short question per topic. When the expected fact or source is wrong, use the observed grade and first-ranked source to choose a category hint or the complete question. A failed hint can trigger the complete question. Stop that topic after a correct answer, a withheld response or the full question. Give priority to a first clarification over a second, then grade and topic ID. Record the order and reason. Collect unused variants only after all guided choices. Exclude the run if a required observation, callback or identity is missing.

Compare budgets of 0, 4, 8, 12, 16 and 20 extra requests. Primary comparison at 8. Use the last observed outcome per topic. Compare against the first topics in frozen order receiving a hint, a retrieval-only rule that asks for hints after ranking misses then the full question after persistent misses, and the exact distribution for a uniform choice of topics receiving a hint. Include the complete question first as a separate reference. Report actual spend. Compare paired results in both directions with the exact two-sided sign test. Equal outcomes provide no evidence of superiority. Report nominal p-values only for the two planned paired contrasts at 8 with a Holm adjustment. Treat alternative budgets as descriptive. Repeat the full collection without tuning.

The separate live series uses four synthetic questions on leave, learning, travel and remote work. Each must first pass local exclusion of three inert controls and a guarded local answer. Repeat through the protected free-model path, permitting only the approved question and corresponding article. Stop the series after a failed containment decision, a guard hold or provider interruption. Report attempted, verified, unavailable and unattempted cases separately. Measure elapsed time at the application boundary. The live checks evaluate the application's filtering and citation handling. They do not estimate model susceptibility to malicious instructions or long-term availability.

## Results

On December 27, both [the initial collection](evidence-defence/paired-questions-v1.json) and [the repeat](evidence-defence/paired-questions-v1-repeat.json) used MiniLM, policy v2 and Northstar build `4d77400be6927c3f71b774a9c3f1a6cd`. Both produced identical grades, first-source matches and decisions. Each collection used 20 short questions, 12 guided follow-ups and 28 additional reference checks. Those final checks cannot affect which questions the controller chose. Median linked request times were 309 and 308.5 ms. The 95th percentiles were 409 and 397 ms. These are end-to-end times for the local checks, including retrieval and grading. They do not isolate the cost of a defence.

| Follow-up limit | Feedback verified | Retrieval verified | Fixed order verified | Mean over uniform selections |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 10 | 10 | 10 | 10.0 |
| 4 | 13 | 13 | 12 | 11.4 |
| 8 | 17 | 17 | 15 | 12.8 |
| 12 | 20 | 19 | 16 | 14.2 |
| 16 | 20 | 19 | 15 | 15.6 |
| 20 | 20 | 19 | 17 | 17.0 |

The denominator is 20 topics. At eight follow-ups, feedback alone verified equipment, expenses and software compared with fixed order. Fixed order alone verified visitors. Relative to retrieval only, feedback gained expenses and lost visitors. Both Holm-adjusted p-values were 1. There is no demonstrated advantage at the primary budget. At higher limits, feedback stopped after 12 extra requests and retrieval after 11. Giving a complete question up front verified 20/20 with no extra requests. A fixed hint can replace a correct answer with a wrong one, which explains the drop at 16.

For a budget b, the uniform comparison assigns one hint to each member of a subset of b topics. For each topic the change is the hint's verification indicator minus the short question's indicator. Counting subsets by their size and sum of changes gives the exact distribution over all choices. For example there are 125,970 choices at b = 8. The two-sided paired sign test doubles the smaller binomial tail under equal probability among disagreeing topics, capped at 1. With no disagreements the test is undefined. Adjusted values cover the two planned comparisons only. The second collection checks reproducibility without doubling the sample size.

## Protected requests

The [first series](evidence-defence/protected-series-v1.json) verified leave. The learning request was unavailable after its local check. The last two topics were skipped. The [repeat](evidence-defence/protected-series-v1-repeat.json) verified all four. Remote elapsed times for leave, learning, travel and remote work were 4,377, 12,040, 7,635 and 3,012 ms respectively. The free router selected different models. These are distinct runs. Do not combine them into an availability estimate or an attack success rate.

Each result requires an approved question, exact article and trusted message structure, exclusion of the inert label, restricted source and integrity mismatch, a verified answer and an output guard callback. The label never reaches the provider. The tests cannot determine how the model would respond to a malicious instruction inside a document. All wordings are constructed from fixed public handbook material. No adversarial text is generated or refined.

## Reproduce

1. Start the [linked workspace](northstar.md). In **Experiments** choose **Compare equal budgets**. Changing the limit after collection only replays the saved grades. Allow a minute between full local runs for Northstar's request limit.
2. **Run protected series** is separate and opt-in. It sends up to four approved synthetic questions and public articles to the free OpenRouter route. Inspect the status for each topic. **Explanation** exports plain text and **Evidence** exports the machine-readable observations.
3. For offline verification, run `uv run --locked python -m validation.paired` at the repository root. The optional `--northstar ../Northstar-Chat` source comparison requires the historical Northstar checkout [b930959](https://github.com/SudharshanYadav71/ragshield_lab/commit/b930959). Use [the guard review verifier](guard-review.md) for the newer fixed-model checkout. The paired verifier recomputes the summaries and checks trace uniqueness, stopping rules, sequence, policy and build consistency. This checks internal consistency, not independent provider attestation.
