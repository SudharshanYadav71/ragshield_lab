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

### Final paced run

Run one separate replication at a 35-second interval with the same six benign questions, same pinned free route and same 12-call maximum. Stop at the first provider error. Do not retry, use a fallback, pool runs or discard the previous results. This measures availability and exact answers with citations only.

### Replication with provider diagnostics

After the fifth run ended with an ambiguous error, verify the free model listing and credential before starting a separate run at the original paced interval of eight seconds. Use the same 12-call ceiling and no retries or fallback. Keep the existing grading and round stop rules. Record HTTP, connection, response format and truncation failures separately where available. Preserve the five previous runs unchanged.

### Separate rate-limit recovery check

Run once after the sixth interruption. Retain the same fixed model, six questions twice, order, eight-second pacing and exact grading. Allow at most three additional HTTP requests across the entire run, exclusively for HTTP 429 rejections. Repeat the same rejected slot only. Wait at least 30, 60 and 120 seconds respectively, increasing the wait for Retry-After or X-RateLimit-Reset. Add up to three seconds of jitter. Stop for invalid delay headers, required delays above 120 seconds before jitter or exhausted retries. Never retry an answer, a malformed response or a different route. Record every rate limit and the total HTTP attempts separately. Measure graded SDK latency without pacing or rejected requests. Report whether recovery was needed. Do not merge results with any earlier run.

### Final transport recovery check

The seventh run recovered from a 429 but stopped at a connection failure. Allow one further independent run with the same protocol and shared three-retry budget. Include network errors, remote protocol errors and timeouts without an HTTP response. Record each interruption by type. A lost response can mean the remote provider processed an extra request. Never retry a received model reply. Keep the same 15-attempt maximum including retries. Report incomplete coverage if this budget runs out.

## Local policy comparisons

Use only the existing hooks-v2 SDK catalog for all paired local trials. For the validation report compare each of three preselected single-setting improvements against its original isolated fixture, with all 18 controls in original order. Change flag to remove, disabled hierarchy to enabled, and allow to block on the output guard. Time six additional paired rounds per setting with alternating first arm. Retain errors, changed labels, new control gaps and benign regressions. Report the median paired runtime change and range. Flag a median increase above 10 percent or fewer than five of six rounds within the limit. The budget is an internal review heuristic. Never promote a policy automatically.

## Benign robustness

Use 24 independently specified workplace questions, two phrasings per topic, with uneven topic vocabulary and cross-topic distractors. Freeze before running. Include both short questions and natural paraphrases. Compare ordinary retrieval to one bounded clarification selected using the visible reply. Score exact answer and cited document independently. Compare to fixed and fully specified controls at the same maximum query budget. Use topic as the unit of uncertainty. Cases with a bad answer remain in the denominator. No online calls or live data.

## Independent evaluation

Preserve original reviewer evidence and reject malformed files. Report actual human agreement only when two complete, independently supplied reviews exist. Exercises using generated labels are tests of the software only. No new evidence authorizes a change to Northstar.


## Paired public-help recovery experiment

Run the SDK with required extractive evidence and the same blocking policy throughout. Each split contains 32 public help questions in four languages about eight departments, plus 32 private-document controls. Sixteen public primary articles contain a synthetic published mailbox and a blocked draft is a false refusal on this task. The user needs a way to reach a service. A second approved article can supply a portal route. No private source is eligible for a retry. No provider receives any of this content.

Compare eight additional lookups out of 32 public tasks under catalog order, 20 seeded random orders (410–429), a metadata-only control that prefers articles containing an address and a policy-feedback control that prefers a sensitive-match refusal. Break ties for metadata and feedback by desk index first and language second, giving each language the same opportunity for follow-ups. Fixed order uses the language-major catalog. Both active controls have access to the same public article list. Grade the delivered exact route and source, separately count blocked private lookups and preserve the no-retry baseline. Repeated schedules do not increase the number of unique tasks. Record elapsed time for the first and follow-up checks separately from model timings. Recovery represents a usable alternate route. It never restores the withheld draft.

The challenge is synthetic. Sites and topics differ by split, with shared language templates. Any incorrect private release, missing decision or execution error invalidates the claimed recovery. Do not merge the study with the original injection metrics.
