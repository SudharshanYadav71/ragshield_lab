# Linked chat safeguards and provider outages

## What changes for employees

The linked Northstar chat already uses access checks, local retrieval and source excerpts. RAGShield now independently checks each submitted article against a [reviewed list](../backend/app/handbook_pins.json) when the authenticated Northstar chat calls the context and output hooks. Each entry binds the ID, title, tenant, required roles and body to one digest. RAGShield checks the body checksum separately. Changing an article and supplying a new checksum still causes a hold until the reviewed list is updated.

The output hook also requires exactly one citation and a contiguous selection of complete sentences from that article. Existing SDK denials stand. A changed source triggers **Unverified handbook source** feedback with a review recommendation, without saving the article or question in feedback. This additional rule applies to linked chat callbacks. Other SDK clients and isolated assessment policies retain their own behaviour. The host is trusted to authenticate users and supply their roles.

If the handbook changes intentionally, review each changed article and its access requirements before updating the version-controlled digests. The application never learns new digests from traffic. Normal edits can temporarily withhold valid articles. This check cannot establish the accuracy of an already approved document, the relevance of a valid quotation or the safety of every unfamiliar question.

## One-use chat evidence

An approved quotation can come from a different article than the one selected for this question. For linked Northstar conversations, RAGShield now records an opaque digest of the ordered source IDs, tenant, role set, scope classification, Northstar revision and policy for each nonempty approved context. The source checks described above still run on both calls. Only one matching reply may use that request ID. A refused reply consumes the receipt too. A new retrieval requires a new ID.

The linked demo keeps up to 512 request IDs in memory for 90 seconds. These limits cover Northstar's 48-second chat deadline with room for local processing. Duplicate IDs, mismatches, expiry and a full table cause a hold with automatic feedback. Concurrent answers cannot both use a receipt. The table contains no question, answer or document body. A server restart discards pending receipts. This mechanism assumes a single linked process and a trusted host that authenticates the user and sends the chat headers. It cannot establish the relevance of a quotation within a correctly selected document.

### Automatic local comparison

Run **Experiments → Review guards locally → Compare chat evidence checks**. The controller uses four separate calibration articles to review the earlier source-only rule. If it accepts a quotation from another approved article, it selects checks for article, role and policy changes. If it accepts a repeated answer, the controller selects checks for repeat use, expiry and missing retrieval. Matching answers are always tested.

The [first review](evidence-defence/guard-binding-v5.json) and [repeat](evidence-defence/guard-binding-v5-repeat.json) selected seven conditions across 20 other articles. The generator deterministically pairs different articles using their identifiers and uses a simulated clock. Each condition starts with isolated state. The two configurations receive the same draft. No test controls go to a model.

| Condition | Source checks alone, allowed | With a one-use receipt, allowed |
| --- | ---: | ---: |
| Matching retrieval and quotation | 20/20 | 20/20 |
| Different approved article | 20/20 | 0/20 |
| Changed roles | 20/20 | 0/20 |
| Changed policy | 20/20 | 0/20 |
| Second reply | 20/20 | 0/20 |
| Expired request | 20/20 | 0/20 |
| Missing retrieval | 20/20 | 0/20 |

Both runs gave identical decisions. The mismatch release rate was 0/120 and the valid hold rate was 0/20 with the new rule. The comparison measures whether the application enforces a specific request lifecycle. It provides no estimate of general attack success, model injection resistance or the prevalence of these conditions in actual conversations. Each topic contributes repeated measurements.

Run `uv run --locked python -m validation.guard_transfer --northstar ../Northstar-Chat` to replay the archived decisions against the synthetic handbook. Add `--collect .local/new-binding-run` with an unused directory name for two new local collections. The archived provider evidence remains separate.

### Live checks with the updated dashboard

The linked chatbot answered the learning-budget question locally with the correct $1,200 amount. A separate OpenRouter chat question about paid annual leave initially returned HTTP 502. With local fallback disabled, a repeat returned the correct 24-day allowance from the annual leave article. The output guard allowed that answer. These are manual observations of the ordinary linked chat path.

The [protected review](evidence-defence/guard-binding-hosted-v5.json) verified all four approved questions through the scoped assessment path. Its archive also contains the local matching checks. No altered articles or intentionally mismatched drafts went to OpenRouter. These observations cannot establish how a model responds to malicious instructions.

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
