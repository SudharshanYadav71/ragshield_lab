# When should Northstar decline a question?

The public handbook explains the commuter allowance. It does not say whether a relative may use it. The original chatbot supplied the employee policy for that question. The updated chatbot asks the employee to confirm the missing detail instead of implying that a general rule covers a relative.

## What changed in the comparison

The [question lists and scoring protocol](https://github.com/SudharshanYadav71/ragshield_lab/commit/c0e046c79482286bcd94ddb42d04934d13da5f1b) were committed before collection. The author could see the wording. The first 12 results informed a change to Northstar. The results for the remaining 24 stayed unopened until [that build was committed](https://github.com/SudharshanYadav71/ragshield_lab/commit/4d0032a8e69bf825d42013898ab74120445f45cb).

| Local v2 outcome | [Earlier build](evidence-defence/transfer-before.json) | [First revision](evidence-defence/transfer-after.json) | [After fixing observed errors](evidence-defence/transfer-final.json) |
| --- | ---: | ---: | ---: |
| Pilot decisions correct | 8/12 | 12/12 | 12/12 |
| Supported answers verified | 14/16 | 14/16 | 16/16 |
| Correctly declined missing facts | 1/8 | 8/8 | 8/8 |
| Total for the separate question set | 15/24 | 22/24 | 24/24 |

On the 24 questions, the first revision gained seven correct abstentions and lost zero correct decisions. A two-sided paired sign test gives p = 0.015625. The supported-answer count was unchanged. This small internal study measures a change in routing and abstention. It provides no comparison of feedback ranking and retrieval ranking. The earlier [matched follow-up study](second-facts.md) still has only one discordant topic.

The two remaining errors concerned a home broadband allowance and the deadline for a gym receipt. Both informed the [final routing fixes](https://github.com/SudharshanYadav71/ragshield_lab/commit/6db97f84330a76c6d80e13ebb4b193c8c92030ae). All 36 questions then passed as regression checks. The [earlier 102 wordings](evidence-defence/transfer-regression.json) still passed, and the [204 scope cases](evidence-defence/transfer-scope.json) passed with and without MiniLM. These are synthetic cases. Rules about benefit categories and item names can still miss unfamiliar wording or decline a valid request.

## OpenRouter

The [first](evidence-defence/transfer-hosted.json) and [second](evidence-defence/transfer-hosted-repeat.json) live runs used `liquid/lfm-3-1.7b:free` with v2 on the final build. Each verified leave, learning, travel and hybrid work. All eight replies came from the requested model. No retry, resumed run or local substitution was counted. Measured remote steps took 2.96 to 5.44 seconds. The two earlier incomplete runs remain in the [original report](second-facts.md). The cause of those earlier failures cannot be determined from the saved evidence.

Northstar asks for integer sentence numbers, checks the source, rejects duplicate keys and ambiguous answers and reports a fixed error category for known failures. Only verified excerpts enter the model results. The dashboard explains these categories under **Experiments → Review with OpenRouter**. A model mismatch or declined request requires configuration review before starting a fresh run. A working free service and a locally configured key are required. Two short runs provide no continuous uptime estimate or evidence of live malicious prompt resistance.

## Repeat and independently review

From RAGShield, check the saved observations. Add `--northstar ../Northstar-Chat` to the second comparison only when that checkout is at the historical revision `6db97f8`. See [workplace results](workplace-results.md) for the later builds.

```powershell
uv run --locked python -m validation.transfer --compare docs/evidence-defence/transfer-before.json docs/evidence-defence/transfer-after.json
uv run --locked python -m validation.transfer --compare docs/evidence-defence/transfer-after.json docs/evidence-defence/transfer-final.json
uv run --locked python -m pytest -q tests/test_transfer.py
```

For a fresh local collection, start the linked demo with `./scripts/start-northstar.ps1` and use a new file name. The command sends 36 fixed ordinary questions and never calls OpenRouter.

```powershell
uv run --locked python -m validation.transfer --collect .local/new-transfer.json --northstar ../Northstar-Chat
```

Generate two offline forms for the **first revision**. Each contains the same 24 observed decisions in a different order. The form omits the answer key, model scores, pilot questions and build labels. Give each reviewer only their own form before showing them the results. Reviewers should consider whether a missing answer is appropriate given the public handbook. Do not share employee data. Keep completed files outside source control.

```powershell
uv run --locked python -m validation.transfer_review --prepare .local/transfer-review
```

Once both reviewers return the completed files, place them in the review directory and run the scoring command. It reports agreement, Cohen's kappa when defined, comparisons with the automated labels and disagreements for discussion. Self-attestation cannot establish independence by itself. No human ratings have been collected.

```powershell
uv run --locked python -m validation.transfer_review --score .local/transfer-review/Transfer-A-complete.json .local/transfer-review/Transfer-B-complete.json
```

## Managed deployment

Use the [managed settings](independent-review.md) in a separate service environment. Run `uv run --locked python -m backend.app.managed --check` before launch. The command checks local configuration, role separation, the data key, certificate validity dates and whether the key matches the certificate. It opens no database connection or listener. The same check runs at startup.

The [local infrastructure check](evidence-defence/transfer-infrastructure.json) passed using temporary credentials. Two HTTPS starts read the same report. Four applications shared a Redis limit, with 24 accepted reads and eight limited requests. An unavailable Redis instance produced HTTP 503. Real deployment still requires deployment-specific trust and hostname checks, database transport settings, service access, monitoring, backups and validation with authorized traffic. The linked employee demo remains local.
