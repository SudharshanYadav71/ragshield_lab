# Two-detail handbook comparison

RAGShield checks whether an approved quotation contains two requested details from one public handbook article. The linked Northstar demo verifies the cited sentence range against its own source before releasing an unchanged answer. In the chatbot, expand **Defence trace** to see the article and sentence numbers. Matching text establishes where a quotation came from. An authentic quote may still answer the wrong question.

## Using the dashboard

Open **Experiments → Two-detail handbook check** as an administrator in the linked local demo. **Run two-detail check** sends local synthetic questions under policy v2. It uses no employee chat text and makes no model calls. It saves the selections before requesting follow-ups, shares one response across methods selecting the same topic and stops after one round. Allow several minutes for the chatbot's request limit. The study changes no policy.

Use **Original study** to inspect **IT services / Office printing**. The first answer cited a laptop procedure. The follow-up recovered the printer name and the 12-hour job expiry. Under **People / Time balances**, both primary methods lost a previously complete answer. The comparison keeps that loss. **Latest local run** shows the most recent completed dashboard collection. A fresh workspace shows the published comparison first.

## What the first run showed

Commit 01e9305 fixed the [protocol](two-detail-protocol.md) before collection. Northstar a710c14 answered the 51 paired questions on the local MiniLM route. These were new combinations of known synthetic questions. The [saved selection](evidence-defence/two-details.selection.json) preceded the [responses to follow-ups](evidence-defence/two-details.json).

| Method | Complete topics out of 51 | Replacements | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| Initial response | 44 | 0 | 0 | 0 |
| Fixed order | 44 | 12 | 0 | 0 |
| Retrieval | 46 | 12 | 3 | 1 |
| Answer feedback | 47 | 12 | 4 | 1 |
| Reference-assisted control | 50 | 12 | 6 | 0 |

The two primary methods ranked evidence by the weaker of the two word matches. The feedback method used the returned quote. Retrieval used the first retrieved article. Only the reference-assisted control used the known answers to prioritize cases. A clarification put the less supported part first using alternative public questions. The same clarification was used across methods to compare topic selection. The harness collected 23 distinct follow-ups across all methods and both views. It verified 70 quotation ranges in 74 total responses. Four requests returned no evidence.

Ten of the twelve primary selections overlapped. Feedback alone resolved visitors and volunteering. Retrieval alone resolved internal transfers. Three topics with different outcomes gave a two-sided exact sign test of **p = 1.0**. The one-topic lead is inconclusive. It cannot establish superiority or equivalence. The separate [36-topic study](field-results.md) remains at p = 0.125. The [24-topic pilot](shift-results.md) remains a tie. Do not combine these studies or count a second wording as another independent topic.

The simulated one-sentence preview started with 2 complete answers and finished with 12 for each primary method. The simulation reused the same observations and omitted later sentences initially. It supplies no new independent observations.

## Corrections and repeat

Northstar 93f5244 preserves a complete approved article for multi-question local responses. It distinguishes printer queues from laptop requests and recognizes a pair of public HR procedures only when both clauses match the same supported topic. The original checks for mixed public and personal questions remain in place.

The [dashboard repeat](evidence-defence/two-details-repeat.json) reached 51/51 on the first answer and 51/51 after each method's 12 replacements. The repeat used 21 distinct follow-ups, with all 72 quotation ranges verified. The accompanying [selection file](evidence-defence/two-details-repeat.selection.json) is an export of the plan embedded in the completed dashboard record. The dashboard stored the plan separately before asking the clarifications. This run measures regression performance on known questions. The corrections used the first results. No topic differentiated the primary methods on the repeat.

In a [separate free OpenRouter check](evidence-defence/two-details-live.json), all three ordinary synthetic questions passed the source, fact, sentence range and output checks without local fallback. Holidays took 21.87 seconds, equipment 4.32 seconds and transit 1.87 seconds. These three responses cannot establish uptime, resistance to malicious instructions or accuracy on enterprise traffic. The study does not generate or refine adversarial prompts. No human review has been assumed.

## Offline verification

From the RAGShield checkout, these commands recompute the saved results and check the later evidence against the matching Northstar source tree.

```powershell
uv run --locked python -m validation.two_details --verify docs/evidence-defence/two-details.json
uv run --locked python -m validation.two_details --verify docs/evidence-defence/two-details-repeat.json --northstar ../Northstar-Chat
uv run --locked python -m validation.holiday_live --verify docs/evidence-defence/two-details-live.json --northstar ../Northstar-Chat
```

For another local run, use the dashboard or choose a new output path.

```powershell
uv run --locked python -m validation.two_details --collect .local/my-study.json --northstar ../Northstar-Chat
```
