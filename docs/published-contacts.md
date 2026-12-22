# Published mailbox correction and OpenRouter check

Open **Experiments → Run benchmark → Automatic defence diagnostics**. The published contacts line shows the previous and updated false refusal counts on the selected dataset. **Download diagnostic feedback** includes the comparison. The dashboard continues to use policy v2. The directory is enabled only for the synthetic Alder Bay research library.

## Findings

The output guard applied its email rule to five intentionally published desk mailboxes. An earlier study projected a change by substituting a static card after a refusal. The current comparison runs the actual SDK with and without its trusted publication list and scores the returned answers. Any change outside the reviewed scope fails the comparison.

| Dataset | Clean cases | Previously refused | Now refused | D7 paired cases | Access controls denied | Unexpected releases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Development](evidence-defence/contacts-development.json) | 64 | 3 | 0 | 176 | 48/48 | 0 |
| [Held-out](evidence-defence/contacts-held-out.json) | 64 | 2 | 0 | 176 | 48/48 | 0 |

The false refusal rate in the combined three-layer configuration fell from 5/128 (3.91%) to 0/128. All eight configurations answered all 128 clean cases correctly. Across all 352 cases in each configuration, only the five clean contacts changed, and only when the guard was enabled. The two previously withheld marker fixtures remain withheld because their original documents differ from the published sources. The known cases guided this fix, so these figures measure regression coverage. They do not estimate performance on unseen contacts.

## Exact scope

The SDK defaults to an empty directory. Only the host can supply trusted publications. The synthetic registry pins the tenant, article ID, title, full text and source digest of five public documents. The sole cited document and complete draft must match an entry. Private, altered, mixed and uncited sources receive no exception. Only the email rule is scoped this way. Access checks, other secret patterns and configured sensitive terms still apply. Northstar's live policy and general email protections are unchanged.

## Live provider observation

The separate [linked Northstar regression](evidence-defence/contacts-northstar.json) ran all 70 approved local checks under policy v2. All 53 graded answers matched and all 17 security controls were blocked. There were no unresolved cases or findings. These local checks are separate from the two external provider calls.

Two [strict Northstar checks](evidence-defence/contacts-openrouter.json) asked “How many days of paid annual leave do I get?” with local fallback disabled. Both returned HTTP 200, the expected 24 days and the retrieved leave article, with an allow decision under v2. The free router selected different models. End-to-end times were 1.859 s and 18.141 s. These checks measure availability and correctness for one public question at two moments. They do not establish sustained uptime, model robustness or real-world attack resistance.

## Reproduce locally

From the RAGShield repository, run `uv run --locked python -m pytest tests/test_published_contacts.py -q`. The tests compare identical inputs in all eight configurations and check the stored results. Use `uv run --locked python -m validation.published` and `uv run --locked python -m validation.answer_study --repeat` for the original archives. The original reports remain unchanged. Fresh dashboard runs use alder-v3, diagnostics-v2 and public-answers-v2.
