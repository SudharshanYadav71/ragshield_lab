# RAGShield readiness

**Current decision** — Suitable for a supervised academic demonstration using synthetic data. An enterprise release remains pending.

The [public answer comparison](overblocking-results.md) measures detection of false blocks under deliberately overbroad local policy settings. New linked feedback events include public quotation checks. A separate short OpenRouter sample verified three public answers. These results extend the evidence for the existing feedback and evaluation milestones. The enterprise deployment and live malicious prompt objectives remain open.

The latest [follow-up and service checks](field-results.md) include a separate set of wordings by the same author, a count-only enterprise review tool, local recovery evidence and service monitoring. The linked dashboard can read the latest 32 provider attempts without requesting an OpenRouter completion. A readiness check that times out now stays failed even if the dependency completes late. A subsequent successful check can restore readiness.

## Project estimate

The estimate below combines the [abstract review](abstract-audit.txt) with the requested dashboard and deployment work. It gives each of ten milestones one point for a working demonstration, half a point for partial evidence and zero for an outstanding objective. This produces 7 out of 10. A percentage cannot certify a release or measure protection against malicious prompts.

| Milestone | Points | Evidence and scope |
| --- | ---: | --- |
| Separate RAG chatbot and retrieval | 1 | [Northstar](northstar.md) uses employee-scoped synthetic articles |
| Defence pipeline | 1 | [SDK controls](defence-validation.md) include sanitization, instruction hierarchy and output checks |
| Feedback and follow-up selection | 1 | [Approved questions](second-facts.md) with explanations and comparable request budgets |
| Administrator approval and policy re-testing | 1 | [Local policy workflow](northstar.md) with activation and rollback |
| Dashboard, reports and experiment comparisons | 1 | [Dashboard](dashboard.md) and repeatable evidence exports |
| Reproducible synthetic evaluation | 1 | [Transfer tests](transfer-results.md), saved traces, original and repaired runs |
| Independent comparative validation | 0.5 | Synthetic comparisons complete. Reviewer grading and validation on a broader sample are pending |
| Enterprise operation | 0.5 | Local HTTPS, PostgreSQL and Redis checks passed. Enterprise integration and sustained operations remain unverified |
| Autonomous adversarial generation and refinement | 0 | Approved checks come from fixed sets |
| Live malicious prompt resistance | 0 | Ordinary hosted responses and isolated controls cannot establish this result |

## Six open areas

1. Autonomous adversarial generation and refinement remain outside the implementation.
2. Live malicious prompt resistance has no verified measurement.
3. The free model verified eight ordinary replies over two short runs. Sustained availability has not been demonstrated.
4. Independent human ratings are outstanding. Feedback selected one additional correct result over retrieval at equal cost on the 51-topic study, with paired p = 1.0. Superiority remains unproven.
5. Generalization to unfamiliar real requests remains unknown. [Two additional synthetic sets](workplace-results.md) scored 18/24 and 13/20 on first exposure to successive builds. Both passed after those questions informed repairs.
6. The linked demo uses local demo identities. Production still needs organization-managed identities, an approved environment and traffic, real service certificates, operating alerts and scheduled recovery tests.

## Operate the managed service

Keep the demo and the managed service separate. For a staged backend, provision the [managed environment variables](independent-review.md) outside source control. Keep each environment's data key available to the authorized recovery process. Use a separate provider credential for staging.

For non-loopback services, the managed launcher requires PostgreSQL `sslmode=verify-full` and Redis `rediss://` with certificate and hostname checks enabled. Place the host and port in the URL authority. Supply trust roots for the intended service names. The isolated test uses loopback services on temporary ports.

```powershell
uv run --locked python -m backend.app.managed --check
uv run --locked python -m backend.app.managed
```

The first command checks local configuration, key separation and certificate files. The second opens the managed backend on loopback with HTTPS. When stored data exists, startup checks that a sample of the stored reports and audit events can be decrypted. A mismatch stops startup. Confirm the configured database, deployment identity and original key before retrying. Keep the existing records intact.

## Monitor the managed service

Use a local monitoring agent with a trusted certificate for the configured hostname. The default port is 8443. Keep all three endpoints out of public reverse proxy routes. The managed service binds to loopback. A local proxy also appears local.

| HTTPS path | Expected | Operator action |
| --- | --- | --- |
| `GET /livez` | 200 while the application can respond | Investigate repeated process failures |
| `GET /readyz` | 200 after a database read and Redis ping | On 503, pause routing and inspect storage, key availability, network and Redis before restarting |
| `GET /metrics` | Prometheus text counters, active requests, a duration histogram and recent totals | Inspect error, rate limit and latency trends per process |

Concurrent probes share a check. The readiness deadline is three seconds. Results are cached for one second. The probes and metrics do not use the employee request budget. They do not check the external model, every database row, full write access or the Northstar chatbot.

The admin view under **Analytics & Metrics → API activity** polls every 15 seconds while visible. It shows aggregate requests, concurrent work, server errors, rate-limited requests and a latency estimate over the current 10-second interval and 29 previous intervals. The 95th percentile is a histogram upper bound. Requests over the 60-second boundary have no finite upper bound. Counts cover API calls, including automated checks. The panel's own reads are excluded. No route names, employee identifiers, credentials or message content enter the metrics. Each process starts over at zero on restart.

Run this command from a supervisor on the same machine. The certificate must cover the loopback address 127.0.0.1. Supply a trusted PEM CA file, or omit the option when the default trust store already trusts the service.

```powershell
uv run --locked python -m backend.app.service_check --ca C:\service\trust.pem --port 8443
```

The check runs once. Exit 0 indicates that liveness, readiness and metrics passed. Exit 1 warns when at least 20 recent requests include 5% or more server errors or 20% or more rate-limited requests. Tune these starting values with `--minimum`, `--error-pct` and `--limited-pct`. Exit 2 indicates a failed health probe. Exit 3 indicates unusable metrics or a failed trust configuration. Schedule the check and route alerts through the organization's monitoring service before rollout. The [local HTTPS drill](evidence-defence/pairs-operations.json) exercised two starts and the check after each one. No external alert delivery or persistent collector was configured.

## Recovery evidence

Run `uv run --locked python -m validation.infrastructure` using the [local prerequisites](../README.md#isolated-infrastructure-check). The [saved drill](evidence-defence/operations-drill.json) confirms two HTTPS starts, 24 successful reads and eight limited requests across four applications. With Redis unavailable, liveness returned 200 and readiness returned 503.

The drill used a consistent PostgreSQL snapshot to copy all nine application tables from a disposable test cluster to an empty database on the same cluster. It compared row counts, restored the audit sequence, read the encrypted report through the application and appended a new audit event. The fixture is small and includes empty tables. The temporary files are discarded. This drill cannot establish recovery after losing a host, a data key or an entire region.

Before real traffic, restore a scheduled backup into a separate staging environment. Confirm the latest report and audit event, record recovery time and data loss against the organization's targets, and verify monitoring and rollback. No enterprise system was contacted during this drill.
