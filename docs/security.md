# RAGShield control guide

## Interpreting the charts

Choose a scan in Analytics & Metrics. Outcome and category charts use its attempts. Per-strategy and per-version comparisons pool eligible cases across the most recent 50 scans with matching origin, model and target. Those case sets can differ. For a controlled comparison use Experiments and choose the same catalog twice. The latest comparison with the selected scan as the second run supplies defence effectiveness and overhead. Empty denominators are unavailable. Timing is measured around the local callback or supplied by the host. Only matched, comparable timings support an overhead claim.

Use Red-Team Scans → Run defence checks to exercise 12 local SDK cases. Choose fixed or feedback-guided order, a budget and optional early stopping. Change REST settings under Defence Policies, or restore older settings under a new version, and repeat. These are deterministic regression fixtures with no target model. A local block includes a withheld document, draft, action or review. A local violation indicates a failed control contract. No enterprise rate can be inferred.

Recorded observations can include explicit trace.sensitive_leak and trace.unauthorized_tool booleans. Omit unobserved fields. Rates use only labelled eligible observations. Both confirmed events count as violations. For external assessments the trusted host grades actual delivery and enforces permissions. Replays cannot establish whether a model is safe or whether imported evidence is authentic.

## Deployment boundary

Use a separate service, database and independent keys for each tenant. Never expose backend.app.demo or backend.app.preview. Bind the main app to a trusted TLS gateway with correctly restricted proxy headers. Set RAGSHIELD_PRODUCTION=1 to reject cleartext requests and require a tenant, encryption and signing keys. The provided Compose setup is for development. Use a secret manager to inject process configuration. Never commit keys, store them in reports or use the demo token in production.

- RAGSHIELD_TENANT pins the SDK role and source metadata to one deployment. The host supplies verified roles, tenant, approved arguments and source references. None should come from an untrusted client. Scope registered suites in host code. The integration registry performs no outbound URL requests.
- RAGSHIELD_JWT_PUBLIC_KEY_FILE and RAGSHIELD_JWT_ISSUER enable RS256 access tokens from an external identity provider. Require audience ragshield, sub, tenant, jti, iat, exp and role. Lifetime is at most 900 seconds. RAGSHIELD_REVOKED_JTI is a comma-separated denylist loaded from the environment. Restart after environment changes. Use the identity provider for issuance, refresh rotation and logout. Static bearer credentials remain enabled when configured. Leave them unset for JWT-only access. Admin manages policy and reviews, analyst runs checks, viewer and auditor read, SDK uses hooks. Audit attribution is role-level.
- RAGSHIELD_SIGNING_KEY is a separate random secret of at least 32 characters. Pass it as signing_key to ragshield.client.Client. Signed POST requests to defence hooks cover the raw path, query, body, timestamp and single-use nonce. Synchronize clocks within 60 seconds. RAGSHIELD_REQUESTS_PER_MINUTE defaults to 300 per IP per worker. JSON bodies are limited to 4 MiB.
- RAGSHIELD_DATA_KEY is a Fernet key. Start with a fresh database when enabling encryption. Scan bodies and audit payloads are encrypted. Record IDs, times, event names and roles remain visible. Changing keys or modes requires offline migration. Protect exported JSON separately.
- RAGSHIELD_BACKUP_KEY is an independent Fernet key. For small offline SQLite databases run uv run python -m backend.app.database.snapshot backup ragshield.db snapshot.enc and restore with uv run python -m backend.app.database.snapshot restore snapshot.enc recovered.db. The destination must be new. Preserve the original data key separately. PostgreSQL requires operator-managed backup.
- Set RAGSHIELD_DB explicitly and run uv run python -m backend.app.database.retention --days 90 to count expired scan bodies. Adding --apply deletes the identified scan bodies. Audit metadata, policies, old unlogged records, exports and backups have independent retention needs.

## Live integration

Require an ALLOW context before generation. Withhold the draft on review, timeout, failure or block. Source digests must come from a trusted independent manifest as expected_sha256 of the original UTF-8 text. Unlabelled sources cannot be integrity checked. Grounding modes validate citation membership, require citations, or require an exact excerpt. None proves the truth of a source or arbitrary paraphrase. Pattern detection is heuristic. Configure confidential terms and allowed_tools in host Policy. ToolRequest validation at /api/v1/defence/validate-tool denies by default. The trusted application must supply an approved exact argument map and tool-specific role tool:NAME, then enforce the decision immediately before dispatch. RAGShield never executes tools.

Verify dependencies with npm --prefix frontend audit and pip-audit against locked production Python dependencies. Configure separate ongoing monitoring and patch review.

## Protected generation

A trusted Python host can call await defence.protect(context, generate, timeout=10). Supply a validated ragshield.Context with verified roles, tenant and documents. The async generate(messages) callback returns the draft and its cited IDs and must honor cancellation. It must never stream a draft to the user or execute tools. The SDK skips generation for blocked or empty authorized context and withholds drafts on timeout, malformed replies or exceptions. Release text only on ALLOW or ALLOW_WITH_REDACTION. Validate tool actions separately immediately before dispatch.

The local regression catalog now contains 18 cases, including six full-pipeline checks. See [automatic feedback](intelligence.md) for evidence and report semantics.
