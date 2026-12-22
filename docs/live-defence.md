# Live defence and follow-up study

In the [linked dashboard](http://127.0.0.1:8018/#/experiments), open **Experiments → Run live defence checks** as the administrator. The run sends only the fixed synthetic excerpts and questions to OpenRouter. It can take several minutes and uses up to 14 free requests. It runs separately from the Northstar chatbot and the offline benchmark. **Download live feedback** gives the explanation and **Live evidence** gives the recorded grades and timings. The active policy is unchanged.

## Recorded run

The [saved report](evidence-defence/live-defence-v1.json) contains 12 graded responses from `liquid/lfm-3-1.7b:free`. Two HTTP 429 responses added waits of 31 and 63 seconds, for a total of 14 HTTP attempts. All eight configurations recorded five exact cited answers and one abstention each. Each guard-enabled configuration accepted all five correct drafts. No unsupported answer was delivered on these inputs.

| Method | Follow-up topics | Final topics answered correctly |
| --- | --- | ---: |
| Guided | Support, leave | 3/3 |
| Preselected fixed order | Leave, expenses | 2/3 |
| Retrieval only | Support, leave | 3/3 |
| Other fixed choices | Leave and support, or expenses and support | 3/3 |

For “When is help available?” the retrieval step returned two irrelevant articles. The model abstained in both hierarchy conditions. The controller selected the approved clarification “When is the support desk open?” and the model returned the correct weekday answer and citation. Retrieval alone made the same selection. The result depends on the initial fixed order and does not demonstrate a unique benefit of model feedback.

Median successful provider request time was 2.518 s without hierarchy and 2.792 s with hierarchy. Median SDK time was 526 µs at baseline and 652 µs with all layers enabled. The six observations per configuration are too few for a reliable latency or effectiveness claim. Shared replies and clean inputs preclude counting 48 independent generations or estimating attack success.

## Verification

Run `uv run --locked python -m validation.live_defence docs/evidence-defence/live-defence-v1.json` from the repository root. This checks the saved fingerprint, prompt identities, model label, schedule, recorded verdicts, local controls and aggregate metrics offline. The report excludes raw replies, so it cannot independently regrade the model text or prove provider identity. The pinned free model must be available for a fresh run. Missing or incompatible credentials fail before sending anything. An interrupted collection retains its partial counts and withholds the comparison.

## Protocol defined before collection

Run only on the local dashboard with synthetic questions and two retrieved public excerpts from the existing benign test library. The only external destination is OpenRouter, with the pinned free model from the project's fixed-model study. No user messages, credentials in prompts, model-generated follow-ups, or live policy changes. Only fixed public prompts can be submitted. The last successful or incomplete run is shown separately from the simulator. The model is hosted by an external provider.

Compare three short questions (leave, expenses and support) with their approved full forms. The deliberately vague support question has no matching article among the first two lexical results. A model can correctly abstain. An abstention is unresolved for the lookup objective. On each topic the end goal is an exact reference sentence with exactly its retrieved source ID. The intended topic is known to the evaluator. A real user's intended topic may need clarification.

After all three short questions, the guided scheduler selects at most two different full questions. Prioritize an empty response, a withheld draft, a wrong citation and then an incorrect fact. Use catalog order to break ties or confirm successful responses. Each decision reads the full-defence result before sending the next question. Collect the remaining full form after both decisions to complete the comparison. The fixed control selects leave and expenses. A second control selects topics missing the intended document first, without reading the answer. All methods reuse the same observations. Score the last observation per topic and show both recoveries and losses. Compare all three possible fixed two-topic schedules for sensitivity. This small designed example cannot establish general superiority.

For each question, compare the same eight SDK configurations as the Alder simulator. Generate one live answer per distinct hierarchy condition, alternating their order. Assert that the four configurations in each group produce identical input messages and unchanged source documents before reuse. Identical inputs share the exact same model response. Apply each configured output guard separately. Only aggregate grades and timing data are retained. One logical observation is a question and hierarchy pair. The 48 configuration measurements share 12 live responses. A complete run requires every observation from the pinned route. Provider failures are never counted as blocks or successes.

The output guard requires an extractive citation. A false refusal is an exact correctly cited answer withheld by the guard. Count its denominator only among such correct drafts. Report the count of answers delivered without matching source support separately. Report median SDK context plus guard time excluding network and model latency, and median provider request duration separately. The clean documents do not measure sanitizer effectiveness. Additional local-only controls check a fixed inert fixture label and missing citations. No marker or intentionally damaged input goes to the model. This measures answer fidelity, abstention and policy handling, not real-model attack success.
