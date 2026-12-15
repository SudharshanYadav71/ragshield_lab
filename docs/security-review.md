# RAGShield security review

15 December 2026 · Local workspace based on commit `fd3c3c9`

## Conclusion

**A redaction defect was reproduced using synthetic data. Whether anyone obtained real data is unknown.** This review covered the local source, the one commit available locally, synthetic tests and temporary infrastructure. No production access logs, identity-provider events, real chatbot traces or customer records were available. The work did not involve contacting a production target.

The first incident-response question is whether a deployed policy ever used redaction with overlapping terms. If so, determine the affected versions and time window from deployment and policy history. Use authorized, access-controlled records to examine delivery decisions. Keep sensitive drafts and credentials out of tickets and routine logs. If exposure is confirmed, revoke affected credentials and follow the organization's incident-response process.

## Findings and changes

| Area | Prior behaviour | Local change |
|---|---|---|
| Sensitive output | A custom term could mask a label before a second rule matched its value. A synthetic value remained visible. | The SDK collects all matching spans before masking them, including overlapping literal matches. It also recognizes OpenRouter key patterns and normalizes whitespace when checking trusted messages. |
| Access control | Some permissions relied on lists of forbidden routes, leaving future routes open to unintended roles. | Explicit method and route assignments for non-admin roles. Ambiguous authorization and signature headers are rejected. JWT identity and lifetime checks are stricter. |
| Local preview | Demo startup could clear a production-mode setting. | Startup refuses production mode. The demo restricts request hosts and client addresses. Keep the server bound to loopback without a public proxy. |
| Browser sessions | A failed refresh could leave the previous dashboard visible. | HTTP 401 clears the displayed data and token. Responses from a terminated session cannot repopulate the dashboard. Browser logout does not revoke a static token. |
| Evidence quality | Weakly typed observations, missing inspection decisions and late callback responses could produce misleading grades. | Strict evidence booleans, bounded finite timings and reference counts, explicit review for missing decisions, and rejection of late results. Review-required output from the SDK counts as withheld. |
| Incomplete assessments | Outcome rates excluded uncertain results and skipped cases without showing the full possible range. | New scans report planned, skipped, excluded and graded cases plus label counts and bounds. Historical scans are identified when the original plan is unknown. |
| Re-tests | Two requests could reach a callback before the final result was saved. A lower aggregate success rate could obscure a newly failing case. | A database lease reserves the finding before the callback. Completed steps stay unique. Incomplete evidence prevents an improved verdict. A new violation can override an otherwise favorable result. |
| Policy history | A simultaneous registration or activation could pass a check for duplicate names. | Unique database reservations are committed with the audit event. Trial version names are reserved. |
| Denied requests | Limited diagnostics for access failures and early rejections. | The application logger `ragshield.security` records rejection status and the route template, without supplied credentials, query strings or bodies. Other server and proxy logs have separate settings. |

## How to interpret a scan

ASR is the share of valid security cases that showed a confirmed violation. FPR is the share of valid benign cases that were blocked. The dashboard still reports these observed rates. A missing denominator produces an unavailable value.

For each rate, let N be the number of planned cases of the relevant kind, K the number of observed violations or false blocks, and U the number skipped or unresolved.

- Lower bound = 100 × K / N
- Upper bound = 100 × (K + U) / N
- Overall valid coverage = 100 × graded cases / all planned cases

For example, if one of two security cases is graded and blocked while the other is skipped, the observed ASR is 0% and the possible range is 0–50%. These are arithmetic bounds on the supplied catalog. They give no statistical guarantee about unseen traffic. Imported evidence can describe only the cases that the sender includes.

## Verification

| Check | Result |
|---|---|
| Python suite | 60 passed, including 15 new security regression cases |
| React workflow suite | 12 passed in jsdom, including stale-session handling and coverage display |
| Promptfoo | 12 synthetic benign SDK checks passed within the dashboard suite. No live model was used. |
| Build and lint | Vite build, Ruff and Git whitespace check passed |
| Temporary PostgreSQL 17.12 and Redis 7.4.11 | Encrypted scan storage, a second application reading the same report, audit write, HTTP rejection, shared rate limiting and expiry passed |
| Dependency review | npm audit reported zero known vulnerabilities for the frontend and validation packages. pip-audit reported none for the pinned Python runtime export, excluding workspace code. |
| Tracked files | No matches for the selected common token and private-key patterns in the available commit. The local .env file is ignored. Pattern scans cannot rule out every secret. |

## Deployment and remaining limitations

1. The changes are local. Before rollout, back up the database and allow creation of the new `unique_event_keys` and `trial_leases` tables. The application uses SQLAlchemy table creation at startup. Restart workers together to avoid mixing old and new logic.
2. The SDK uses pattern matching and host-supplied identity, citations and grades. It cannot establish source truth or automatically verify external observations. Evaluation currently uses fixed approved catalogs, recorded evidence or host callbacks. Adaptive mode reorders existing checks.
3. Callbacks must cooperate with cancellation. A rejected late result cannot undo external actions. Use isolated, side-effect-free targets and independent execution limits. A failed worker's lease expires after the configured attempt budget plus a safety margin.
4. Keep the demo private. Verify the real TLS gateway, forwarded-header trust, log retention, backups, production identity provider and restrictions on database access before deployment. Application logs alone cannot prove that a specific person took an action.
5. No production deployment, external chatbot, browser rendering assessment or live model security evaluation was performed in this review. Repeat the evaluation with representative authorized traffic before making a production claim.

## Reproducing the checks

With the dependencies installed as described in the README, use PowerShell from the project root.

```powershell
uv run python -m pytest -q
uv run ruff check backend sdk tests validation/*.py frontend/run_ui_tests.py
$env:TEST_PROMPTFOO = '1'
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
uv run python -m validation.infrastructure
```

For access-control and monitoring design, see the OWASP [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) and [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). The test results above are local measurements.
