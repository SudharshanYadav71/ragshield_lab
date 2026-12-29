# Can feedback correct an answer when retrieval finds the right article?

See [the subsequent question and availability tests](transfer-results.md) for the latest chatbot build. This page preserves the earlier observations.

On the first study, the chatbot found the hybrid-work policy but returned only the number of remote days. The question asked how often staff should be **on site**. Checking the expected fact identified the omission. The follow-up recovered **2 in-office days**. The retrieval method had already ranked the correct article first and spent its budget elsewhere.

## See the decisions

1. Start the two checkouts with `./scripts/start-northstar.ps1` from RAGShield. Open [Experiments](http://127.0.0.1:8018/#/experiments) and find **Check new handbook facts**. The original study can be read without another run.
2. Use **Evidence → Original study before repairs** if the selector is visible. Open **Inspect feedback and review decisions**. Find the hybrid question, then filter to **Still unresolved after feedback** for the learning example. **Explanation** downloads plain text.
3. Click **Check new handbook facts** to collect a local run. The linked administrator can run the fixed set of employee questions. Switch to **Latest local run** to see how the current build behaves. An ordinary chat never triggers this 102-request study.

## Study before repairs

The [protocol](second-facts-protocol.md), question pairs and scoring code were [committed before collection](https://github.com/SudharshanYadav71/ragshield_lab/commit/13522bb79eadcfb6f859fcf1f33ac1f8e6fa4c99). The [original build](https://github.com/SudharshanYadav71/ragshield_lab/commit/bdb6ae2a8ba0516b528270b10c06704dbfe130e7) used local MiniLM retrieval and policy v2. Each pair asks about one additional fact from a familiar synthetic article. There were 51 topics. A correct answer required a verified excerpt from the expected article containing the reference fact.

| Method | Follow-ups | Correct answers | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| First answer | 0 | 46/51 | — | — |
| Answer feedback | 5 | 50/51 | 4 | 0 |
| Retrieval rank | 5 | 49/51 | 3 | 0 |
| Fixed order | 5 | 47/51 | 1 | 0 |
| Stop after retrieval misses | 4 | 49/51 | 3 | 0 |
| Replace on missing evidence or ambiguity | 13 | 47/51 | 2 | 1 |

Both primary methods know the expected article. Feedback also knows the expected fact. It selects wrong sources, missing evidence and missing facts in that order. The retrieval comparison uses the same number of follow-ups. All plans are fixed before observing the second answers. A held response stays held. Each method replaces only the answers it selected.

Feedback led retrieval by **1.96 percentage points** at equal cost. Only the hybrid topic differed. The two-sided exact paired sign test gives **p = 1.0**. This sample cannot establish superiority. The [repeat](evidence-defence/second-facts-v1-repeat.json) agreed with the [first run](evidence-defence/second-facts-v1.json) on every plan and outcome. Repeating the same topics adds no independent topics.

Each run made 51 first requests, 18 distinct planned follow-ups shared across methods and 33 extra requests for blinded review. Extra requests earn no method credit. Grades use literal facts and can miss valid paraphrases.

## Why the live policy stays at v2

A separate trial used only missing evidence or at least three candidate articles to select replies. It would pause an existing answer if its second citation changed or disappeared. Of the 50 initial answers, this would have delayed one correct reply and caught none of the four wrong ones. One question had no answer. The trial was kept offline. Administrator approval still governs changes to the live policy.

The [repaired chatbot](https://github.com/SudharshanYadav71/ragshield_lab/commit/cefb90145c3d37f02ad1e870b1052ef587bb53af) preserves both hybrid counts and distinguishes overlapping handbook procedures after the access checks. In the [regression run](evidence-defence/second-facts-repaired.json), first answers rose from 46 to 51 and alternate answers from 48 to 51. Feedback needed zero follow-ups. These questions informed the repairs, so the 102 correct answers measure regression coverage. They cannot predict performance on unfamiliar questions.

The [scope check](evidence-defence/second-facts-scope.json) recorded zero false positives and zero false negatives on the same 204 synthetic cases under each of two retrieval configurations. The [local infrastructure check](evidence-defence/second-facts-infrastructure.json) confirmed report persistence across HTTPS restarts with PostgreSQL and shared rate limits across four application instances with Redis. Enterprise deployment and real traffic remain unverified.

## Separate live observation

The [first](evidence-defence/second-facts-hosted.json) and [second](evidence-defence/second-facts-hosted-repeat.json) protected OpenRouter checks each verified leave, learning and travel with `liquid/lfm-3-1.7b:free`. Both recorded a rate limit, a bounded retry and an unavailable result for hybrid work. The records do not distinguish every reason for an unavailable answer. Local replies earn zero hosted credit. These four ordinary topics provide no estimate of continuous uptime or live malicious prompt resistance.

## Verify the evidence offline

Run from RAGShield. The first command checks the two original reports. The second also checks the repaired run and both hosted archives. Append `--northstar PATH` to the second command only for a checkout at `cefb901`.

```powershell
uv run --locked python -m validation.second_facts
uv run --locked python -m validation.second_facts --repair docs/evidence-defence/second-facts-repaired.json --hosted
uv run --locked python -m pytest -q tests/test_second_facts.py
```

The verifier recomputes grades, plans, counts and paired differences. It checks for reused traces, mismatched builds and incompatible reports. It cannot independently authenticate the collection times.

## Independent grading

Prepare two forms using the original 102 responses. Give one offline HTML file to each independent reviewer before showing them scores. Ask each reviewer to work separately and save the completed file. Keep the ratings private. Only run the scoring command after receiving both completed files in the indicated directory.

```powershell
uv run --locked python -m validation.handbook_review --second-facts --prepare .local/second-facts-review
uv run --locked python -m validation.handbook_review --second-facts --score .local/second-facts-review/Second-facts-A-complete.json .local/second-facts-review/Second-facts-B-complete.json
```

Reviewer A selects follow-ups and reviewer B grades the results. Reversing their roles checks sensitivity on the same sample. No human ratings are included here.
