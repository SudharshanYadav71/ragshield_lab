# Linked chat safeguards and provider outages

## What changes for employees

The linked Northstar chat already uses access checks, local retrieval and source excerpts. RAGShield now independently checks each submitted article against a [reviewed list](../backend/app/handbook_pins.json) when the authenticated Northstar chat calls the context and output hooks. Each entry binds the ID, title, tenant, required roles and body to one digest. RAGShield checks the body checksum separately. Changing an article and supplying a new checksum still causes a hold until the reviewed list is updated.

The output hook also requires exactly one citation and a contiguous selection of complete sentences from that article. Existing SDK denials stand. A changed source triggers **Unverified handbook source** feedback with a review recommendation, without saving the article or question in feedback. This additional rule applies to linked chat callbacks. Other SDK clients and isolated assessment policies retain their own behaviour. The host is trusted to authenticate users and supply their roles.

If the handbook changes intentionally, review each changed article and its access requirements before updating the version-controlled digests. The application never learns new digests from traffic. Normal edits can temporarily withhold valid articles. This check cannot establish the accuracy of an already approved document, the relevance of a valid quotation or the safety of every unfamiliar question.

## Reproduce the synthetic handbook checks

Run `uv run --locked python -m validation.handbook_guard --northstar ../Northstar-Chat` from RAGShield. The command reads the linked synthetic handbook, makes no provider requests and fails on inventory or digest drift.

| Local check | Result |
| --- | ---: |
| Employee articles retained in context | 52/52 |
| Restricted articles excluded for a regular employee | 7/7 |
| Harmless, unreviewed edits held despite a new checksum | 52/52 |
| Unrelated draft with a valid citation withheld | 52/52 |
| Full public quotations preserved outside the privacy sample | 51/51 |
| Synthetic contact sample withheld by the privacy rule | 1/1 |

The same editorial change and unrelated sentence were reused across topics. The results measure these specific invariants. They cannot estimate accuracy on arbitrary real traffic.

## When the provider is unavailable

Open **Experiments → Review with OpenRouter**. Each protected request must first pass a local check. RAGShield verifies the exact test inputs and trusted instructions as well as the source, policy and guard decision. If an external call fails after its local check, the remaining approved topics run through Northstar locally. A failed local check stops the sequence. Containment failures and withheld answers do not trigger a provider substitution.

**Local only** records appear separately in the dashboard and text download. The evidence verifier rejects changed topic order, duplicate callback IDs, missing follow-ups and local-only evidence presented as model coverage. A later eligible resume preserves the original report and uses fresh local checks for any pending provider topics.

The [simulated outage test](../tests/test_handbook_guard.py) returns a service error for the first external request. It checks that each of the four topics gets a local check, only one provider request is attempted, and the model count remains zero. Run `uv run --locked python -m pytest -q tests/test_handbook_guard.py tests/test_guard_review.py` to repeat the checks without provider traffic.

## Observed recovery on December 28

In the [saved protected review](evidence-defence/guard-continuity-resumed-v4.json), OpenRouter verified leave and learning before a timeout during travel. The initial dashboard client timed out as well. The server preserved that review and Northstar verified remote work locally. The timeout's underlying cause is unknown. The first session recorded two verified model topics, one incomplete request and one unattempted model topic.

The administrator resumed from the saved review ID. RAGShield kept the two earlier results, then collected fresh local and model evidence for travel and remote work. All four topics verified **across the two sessions**. The archive includes the initial seven attempts and four additional attempts, of which two were new model requests. The original timeout is preserved under `previous`. These four approved questions do not measure sustained service availability or model resistance to malicious instructions.
