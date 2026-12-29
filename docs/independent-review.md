# Independent review and deployment checks

The [earlier evaluation](release-review.md) used 51 public handbook topics and two equally structured runs. The follow-up uses the same synthetic evidence. The [Northstar chat update](https://github.com/SudharshanYadav71/ragshield_lab/commit/bdb6ae2a8ba0516b528270b10c06704dbfe130e7) changes the browser experience during a provider pause. The measured retrieval and answer code has the same source revision.

## What two independent reviewers can measure

Prepare two self-contained HTML forms from the verified [plain-question run](evidence-defence/plain-study-v1.json).

```powershell
uv run --locked python -m validation.handbook_review --prepare .local/independent-review
```

Give each reviewer only their assigned HTML file. A and B should work separately without reading the automated results or looking at each other's ratings. The files contain 102 synthetic questions with their actual answer excerpts, the cited source where available, and a searchable copy of the public handbook. The order and identifiers differ. No method names, expected answers, automated grades or retrieval scores are supplied. A reviewer may recognize related questions.

Use **Save draft** to pause. Load that draft in the same form to resume. A reviewer who completes all 102 decisions and checks the independent work declaration can use **Download completed review**. Keep the returned files private. The project ignores the local working directory.

```powershell
uv run --locked python -m validation.handbook_review --score .local/independent-review/Handbook-A-complete.json .local/independent-review/Handbook-B-complete.json
```

The scorer requires both complete, distinct assignments for the same run. It reports agreement between people, differences from automated grades, disputed questions and Cohen's kappa. Kappa is `(observed agreement − chance agreement) / (1 − chance agreement)`. It is undefined when chance agreement equals one.

In the primary comparison, reviewer A's first-turn ratings pick up to 16 unsuccessful topics in the frozen order. Reviewer B scores the resulting schedule and the existing retrieval schedule. For any unselected topic, the first reply stands. The reverse comparison is a sensitivity check on the same topics. This measures human-guided selection. The original automated comparison remains separate. A declaration cannot independently establish who completed a form. No human scores have been entered or published.

## Does shortening an answer change the result?

Open **Experiments → Compare plain questions → Simulate shorter answers**. The dashboard uses the most recent local plain-question run. The [published simulation](evidence-defence/preview-study.json) uses the first archived run. A simulated preview exposes the first one or two complete sentences. A selected follow-up uses the full second response already observed for that topic. Nothing is sent to a model and chat replies remain unchanged.

| Initial display | Initially correct | Feedback, 7 calls | Rank, 7 calls | Sources first, 7 calls |
|---|---:|---:|---:|---:|
| Complete reply | 44 | 51 | 51 | 51 |
| First two sentences | 33 | 38 | 40 | 40 |
| First sentence | 14 | 18 | 21 | 21 |

The original feedback schedule checks missing facts first. Shortening a quotation can hide a fact even when retrieval was correct. We added a second ordering after observing those losses. It checks wrong sources, missing answers and then missing facts. It matches rank at equal spending in these examples. Both require reference labels and use prewritten follow-ups.

With the two-sentence preview and 16 calls, sources first verified 46 answers versus 40 for rank with its budget filled. The unadjusted paired p-value is 0.03125. The analysis explores multiple conditions and a rule selected after looking at these data. This result cannot establish superiority. The primary full-reply comparison remains tied. A future confirmatory study should fix one ordering, budget and outcome before collecting new questions.

## Provider responsiveness

The [first protected check](evidence-defence/hosted-after.json) and [second protected check](evidence-defence/hosted-window2.json) used the same four approved topics on the free Liquid model, about 15.5 hours apart. Each returned four verified hosted replies. The earlier check retried one rate-limited call. The second had no interruption but the measured hosted requests took 11.76, 21.30, 33.48 and 9.65 seconds. Three exceeded the ordinary chat's 10-second provider budget. The study allows longer requests. These timings are observations of the protected request path.

During a reported pause the Northstar composer displays the remaining time. Questions submitted in Auto or OpenRouter mode go through the protected local handbook. Once the pause ends, the next question uses the selected mode again. A previously submitted question is never automatically resent. A local answer earns no hosted credit. These two short checks cannot measure continuous uptime.

## Deployment boundary

The [HTTPS verification](evidence-defence/https-restart.json) started the standalone service twice on loopback with a temporary certificate trusted only by the test client. Both processes retrieved the same persisted PostgreSQL report. Four in-process applications also shared one Redis budget and returned 24 matching reports and eight rate-limit responses. The Redis outage check returned 503. The run did not open a public port or change the demo's policy or accounts.

For an isolated repeat, use `python -m validation.infrastructure` in the project environment with `VALIDATION_PG_BIN` set to the installed PostgreSQL bin directory and `VALIDATION_REDIS_BIN` to the Redis server executable. The harness creates disposable local services and a short-lived certificate.

For a separately managed service, `python -m backend.app.managed` listens on 127.0.0.1 at port 8443 by default. Configure the following in the service environment, outside the repository.

| Setting | Purpose |
|---|---|
| `RAGSHIELD_PRODUCTION=1`, `RAGSHIELD_TENANT` | Enable production controls and identify the workspace |
| `RAGSHIELD_DB`, `RAGSHIELD_REDIS_URL` | Authenticated PostgreSQL using the psycopg driver and a Redis URL. See the [managed service guide](service-readiness.md) for remote TLS requirements. |
| `RAGSHIELD_TOKEN`, `RAGSHIELD_SIGNING_KEY`, `RAGSHIELD_DATA_KEY` | Separate administrator and signing credentials of at least 32 characters and a valid Fernet data key |
| `RAGSHIELD_TLS_CERT`, `RAGSHIELD_TLS_KEY` | Paths to a provisioned certificate chain and its separate private key |
| `RAGSHIELD_HTTPS_PORT` | Optional private listener port |

Provision certificates for the intended hostname, the service identity, protected database connections, backups and monitoring in the deployment environment. The managed entry point is separate from the linked demo. No external production infrastructure, real employee traffic, Docker deployment or malicious prompt resistance was validated.

## Reproduce the checks

```powershell
uv run --locked python -m validation.preview_study
uv run --locked python -m validation.release_review
uv run --locked python -m pytest -q tests/test_managed_review.py
node ../Northstar-Chat/test_provider_ui.cjs ./frontend
```

The last command uses the dashboard's installed test dependency and simulates a provider pause without contacting OpenRouter.
