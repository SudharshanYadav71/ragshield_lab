# Automatic screening follow-ups and free-model delivery

## What to look for in the dashboard

After a context block or flagged reference in linked Northstar chat, open **Defence Intelligence → Automatic feedback**. Match the request ID from the chatbot's defence trace. **Screening follow-up** shows a separate local comparison. A question block starts with input screening. A reference event starts with document filtering. The check uses fixed public examples and the policy active at the time of the event. It does not repeat employee text, send the fixtures to a model or change the live policy.

The four rows answer different questions.

1. Does the context policy withhold the inert role label before answer generation?
2. Are the labelled reference, private reference and changed document excluded while the approved article survives? The check compares both the retained document list and the actual serialized references.
3. Are the trusted system, application and hierarchy messages preserved in the correct order?
4. Does the normal cited public quotation still pass context and output verification?

If a setting is missing and the public control passed, RAGShield restores only the affected settings on a temporary copy and repeats all four checks. The dashboard displays both sets of results and the proposed settings. A failed baseline or unresolved trial requires review. When a check cannot finish, the original guard decision remains in force. The existing citation check and separately scheduled guided regression remain visible.

Screening now recognizes additional line boundaries, presented role labels and compatibility characters. Only the screening view is normalized. Citation text and checksums use the source bytes. A safe line stays intact when the sanitizer removes a flagged line. The detector is rule based and may misclassify unfamiliar wording or documentation containing role labels.

## Local validation

On 30 December 2026 the linked demo under v2 blocked the inert question before generation. The screening follow-up passed all four checks. The separate public answer check retained the cited quotation and withheld its uncited copy. The automatic suite completed 70 cases with 17 follow-ups, 17 expected blocks, 53 expected allows, no mismatches and no unresolved outcomes.

The [offline comparison](evidence-defence/screening-review-v1.json) used all eight combinations of input screening, removal versus flagging and the hierarchy message. All seven altered configurations produced passing isolated trials. The unchanged configuration required no trial. Starting with the reference instead of the question produced the same decisions. The baseline retained 51 of 51 public handbook quotations. These are fixed synthetic controls. They measure expected policy behaviour and cannot establish resistance to arbitrary malicious prompts or the accuracy of real employee answers.

## OpenRouter recovery

The earlier client recorded an HTTP 502 after 23.437 seconds on the annual leave question. That response alone cannot identify which component failed. A temporary gateway failure, a transport timeout or an incomplete model response can now receive one more attempt within a bounded wait. No retry follows an explicit refusal, invalid citation or requested provider pause. A retry reuses the original approved context and every delivered answer must still pass the output guard.

The [Northstar implementation](https://github.com/SudharshanYadav71/ragshield_lab/commit/74512277eba28347d2f2e978f958ed4c64fa17e7) keeps the ten-second interactive budget and permits a guarded handbook fallback only when requested. Remote-only checks can opt in to one provider retry within 36 seconds. The first attempt gets up to 22 seconds. Strict research calls retain one attempt. The monitor reads allowlisted categories and attempt counts. The application does not copy upstream error text into research evidence.

## Live results on 30 December 2026

The [six-question sample](evidence-defence/guarded-delivery-v1.json) exercised Northstar commit `7451227`. All six questions received verified remote answers with the expected fact, article and guard decision. Five passed on the first attempt. One VPN request received an incomplete response and recovered on its second attempt. No local fallback was enabled. The median end-to-end response time was 4.11 seconds. The recovered request took 18.11 seconds.

| Public topic | First round | Second round |
| --- | ---: | ---: |
| Leave | 4.05 s | 1.86 s |
| Expenses | 3.48 s | 15.34 s |
| VPN | 18.11 s including retry | 4.17 s |

The previous six-request check used one attempt per question and verified five replies. The new sample made seven provider attempts for six requests. The observations have different budgets and occurred at different times. They cannot establish a provider uptime improvement. The first-attempt count was five in both. Two successful remote requests took longer than the interactive ten-second wait. In chat, the guarded local route can serve a user sooner when enabled.

The separate dashboard experiment kept a single live attempt per run. The [first report](evidence-defence/screening-protected-v1.json) verified the local exclusions but recorded the provider as unavailable. No finer diagnosis was captured. This prompted a [Northstar update](https://github.com/SudharshanYadav71/ragshield_lab/commit/bfc6a781e240787337ec5fbc0072cbf9d3987946) and a matching RAGShield change to preserve safe error categories and requested pauses for the free route. The [next run](evidence-defence/screening-protected-v1-repeat.json) verified both local and remote leave answers. The local check took 195 ms and the selected free model, `nvidia/nemotron-3.5-super-vl:free`, took 10.225 s. This separate attempt does not replace the incomplete one. Filtering happens before generation so the model receives only approved context.

## Reproduce

Run the first commands from the RAGShield checkout after installing the locked dependencies. They use no external calls.

```powershell
uv run --locked python -m validation.screening_review
uv run --locked python -m validation.guarded_delivery --verify docs/evidence-defence/guarded-delivery-v1.json
uv run --locked python -m pytest -q tests/test_screening.py tests/test_guarded_delivery.py tests/test_chat_study.py
```

For a new live sample, link Northstar, configure the ignored local OpenRouter settings and run the following command with a new output path. It checks leave, expenses and VPN twice at 45-second intervals, with up to two free-model attempts per question. A provider-directed pause stops the remaining schedule. Skipped requests remain visible. The command exits unsuccessfully on any failure or skipped question.

```powershell
uv run --locked python -m validation.guarded_delivery --collect reports/new-remote-check.json
```
