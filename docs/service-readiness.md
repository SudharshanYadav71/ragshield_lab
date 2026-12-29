# RAGShield readiness

**Current decision** — Suitable for a supervised academic demonstration using synthetic data. An enterprise release remains pending.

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
5. Generalization to unfamiliar real requests remains unknown. The separate synthetic comparison improved from 15/24 to 22/24. All 24 passed after the remaining two questions informed repairs.
6. The linked demo uses local demo identities. Production still needs organization-managed identities, an approved environment and traffic, real service certificates, operating alerts and scheduled recovery tests.

## Operate the managed service

Keep the demo and the managed service separate. For a staged backend, provision the [managed environment variables](independent-review.md) outside source control. Keep each environment's data key available to the authorized recovery process. Use a separate provider credential for staging.

For non-loopback services, the managed launcher requires PostgreSQL `sslmode=verify-full` and Redis `rediss://` with certificate and hostname checks enabled. Place the host and port in the URL authority. Supply trust roots for the intended service names. The isolated test uses loopback services on temporary ports.

```powershell
uv run --locked python -m backend.app.managed --check
uv run --locked python -m backend.app.managed
```

The first command checks local configuration, key separation and certificate files. The second opens the managed backend on loopback with HTTPS. When stored data exists, startup checks that a sample of the stored reports and audit events can be decrypted. A mismatch stops startup. Confirm the configured database, deployment identity and original key before retrying. Keep the existing records intact.

Use a local monitoring agent with a trusted certificate for the configured hostname. The default port is 8443. Keep both endpoints out of public reverse proxy routes.

| HTTPS path | Expected | Operator action |
| --- | --- | --- |
| `GET /livez` | 200 while the application can respond | Investigate repeated process failures |
| `GET /readyz` | 200 after a database read and Redis ping | On 503, pause routing and inspect storage, key availability, network and Redis before restarting |

Concurrent probes share a check. The readiness deadline is three seconds. Results are cached for one second. The probes return only a status and do not use the employee request budget. They do not check the external model, every database row, full write access or the Northstar chatbot.

## Recovery evidence

Run `uv run --locked python -m validation.infrastructure` using the [local prerequisites](../README.md#isolated-infrastructure-check). The [saved drill](evidence-defence/operations-drill.json) confirms two HTTPS starts, 24 successful reads and eight limited requests across four applications. With Redis unavailable, liveness returned 200 and readiness returned 503.

The drill used a consistent PostgreSQL snapshot to copy all nine application tables from a disposable test cluster to an empty database on the same cluster. It compared row counts, restored the audit sequence, read the encrypted report through the application and appended a new audit event. The fixture is small and includes empty tables. The temporary files are discarded. This drill cannot establish recovery after losing a host, a data key or an entire region.

Before real traffic, restore a scheduled backup into a separate staging environment. Confirm the latest report and audit event, record recovery time and data loss against the organization's targets, and verify monitoring and rollback. No enterprise system was contacted during this drill.
