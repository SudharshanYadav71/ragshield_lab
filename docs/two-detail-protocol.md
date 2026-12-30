# Two-detail handbook study

## Question

When a user needs two details from the same article, does prioritizing follow-ups using the *answer* resolve more topics than using the *top retrieved article*? This is an ordinary employee support task. Use the first complete run on the linked public v2 MiniLM demo. Keep this study separate from earlier benchmarks. The two component questions have appeared before. The combined requests are new and the authors have seen the articles.

## Before any results

Use all 51 pinned public articles. Take one ordinary question from the plain wording set and the second detail from the second-facts set. Alternate which detail comes first by the pre-existing topic order. Send the pair to local Northstar as a single request. Verify that each released answer has a matched RAGShield citation range. Record the evidence without storing chat bodies. Never retry a refusal. Pause for at most one rate-limit response per batch.

For each answer, compute the fraction of distinct content words from each question that appear in the returned evidence. Use the weaker of the two fractions. The feedback selector reads the verified answer, while the retrieval selector uses the full first retrieved article. They use identical token rules, prioritize missing evidence and break ties in the same topic order. Neither selector reads expected facts, expected article IDs or grades. Include a fixed order and a reference-assisted selector as descriptive controls. The latter knows both facts and prioritizes incomplete answers.

Give each method 12 replacements or the number of eligible topics, whichever is smaller. Exclude withheld topics and retain them as unresolved. Construct one clarification per eligible topic with alternate approved questions, placing the less supported detail first. Share that clarification across arms to isolate the choice of *which* topics to revisit. Freeze plans and clarification fingerprints before sending any further request. Only collect the union of planned clarifications. Count complete replacements even when worse. Stop after one round.

## Analysis

The primary outcome is the number of topics with both reference phrases in a complete verified quotation from the expected article. Report the full answer result, follow-up overlap, gains, losses, and the two-sided exact sign test on feedback-only and retrieval-only successes. Use 0.05 for this primary comparison. The unit is one article. Do not pool wordings, reviewers, studies or additional controls. No differing outcomes means the sign test is uninformative.

Separately model a preview that shows only the first sentence of each initial answer, with a full quotation after clarification. Use the same article ranking, tie order and budget. This secondary display simulation is a sensitivity analysis on the same responses. It supplies no independent evidence about full answers, real employees, statistical superiority or malicious prompt resistance.

Verify the live source check separately with the three ordinary holiday, laptop and transit questions, one per topic, on the configured free OpenRouter route. Require explicit OpenRouter mode, no fallback, a valid source range and the expected fact. Stop after a service error and retain skipped questions. These contacts are outside the local comparison.
