# Follow-up validation design

Internal protocol, written before collecting the new results. The existing Alder Bay and desk studies stay frozen. Report every arm, including failures.

## Live extractive reliability

Use only the six existing benign handbook questions in validation.openrouter. Pin liquid/lfm-3-1.7b:free (listed with zero input and output prices and structured response support). Request two complete rounds, at most 12 calls. Use the same prompt, model, references and grader in each. Never substitute a different model. Stop after an incomplete round. Report route mismatches as unverified, missing grades as unknown, and the denominator as all 12 planned calls. Count exact released answer and citation matches, within-question agreement on pass/fail, and latency. These repeated probes do not estimate deployment accuracy.

### Amendment after the first live run

The eleventh request returned HTTP 429. Retain that incomplete run. Run one separate replication with eight seconds before each question, outside the measured SDK interval. Keep the model, input set, grading, stop rules and per-run ceiling unchanged. Do not pool results.

### Third fixed-route replication

After two incomplete runs, use a 20-second interval before each request. Keep the same model, six benign questions, two rounds, independent grading, stop conditions and ceiling of 12 calls. This is a separate observation. Retain all previous results and count missing responses as unknown.

### Next-day replication

After the third run was interrupted, repeat the 20-second schedule once on the following day. Keep the pinned free model, the 12-call ceiling and the same early stop. Report each run separately without combining grades across runs.

## Local policy comparisons

Use only the existing hooks-v2 SDK catalog for all paired local trials. For the validation report compare each of three preselected single-setting improvements against its original isolated fixture, with all 18 controls in original order. Change flag to remove, disabled hierarchy to enabled, and allow to block on the output guard. Time six additional paired rounds per setting with alternating first arm. Retain errors, changed labels, new control gaps and benign regressions. Report the median paired runtime change and range. Flag a median increase above 10 percent or fewer than five of six rounds within the limit. The budget is an internal review heuristic. Never promote a policy automatically.

## Benign robustness

Use 24 independently specified workplace questions, two phrasings per topic, with uneven topic vocabulary and cross-topic distractors. Freeze before running. Include both short questions and natural paraphrases. Compare ordinary retrieval to one bounded clarification selected using the visible reply. Score exact answer and cited document independently. Compare to fixed and fully specified controls at the same maximum query budget. Use topic as the unit of uncertainty. Cases with a bad answer remain in the denominator. No online calls or live data.

## Independent evaluation

Preserve original reviewer evidence and reject malformed files. Report actual human agreement only when two complete, independently supplied reviews exist. Exercises using generated labels are tests of the software only. No new evidence authorizes a change to Northstar.
