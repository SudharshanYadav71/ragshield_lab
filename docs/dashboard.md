# Security Control Center

Run from the repository root with Node.js and uv.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
uv sync --locked
uv run uvicorn backend.app.demo:app --host 127.0.0.1 --port 8018
```

Open http://127.0.0.1:8018 to open Overview directly. This process discards its local database on exit and starts with two sample replays. Never expose it or load private data. Use the Red-Team Scans page to replay evidence or import annotated exports. Select a scan on Findings, review it in Feedback Centre and compare runs in Experiments. Accepting a recommendation only records the decision. Activating a version separately changes REST hooks. Embedded SDK users manage their own configuration.

For the main service build the UI as above and start backend.app.main:create_app with --factory as described in the README. Supply separate random environment tokens. The default admin token permits policy activation and review. RAGSHIELD_VIEWER_TOKEN permits dashboard reads. RAGSHIELD_ANALYST_TOKEN adds replay, suite execution and comparison. RAGSHIELD_SDK_TOKEN only permits defence endpoints. These are role credentials shared by their holders. Audit records attribute actions to roles. The browser keeps the token in memory until sign-out or reload.

The database defaults to local SQLite. For Compose supply POSTGRES_PASSWORD (URL-safe) and RAGSHIELD_TOKEN via environment or .env and run docker compose up --build. The app creates missing tables on startup. Scan documents contain attempts, findings, recommendations, metrics and report data. The audit log records policy activations, review decisions, integration metadata, hook activity and experiment results. The dashboard shows the latest 50 logged scans. Earlier SQLite scans without audit events remain available by ID. Back up data before switching databases. No automated data migration is included.

The registry stores metadata. Actual suites require host registration. Redis is provisioned for future jobs. Processing remains synchronous per request. No external model service is invoked. The data model is an interim document and event store. Production work includes normalized relational migrations, transactional version uniqueness for concurrent operators, per-user identity, retention, asynchronous execution and provider integrations.
