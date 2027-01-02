# RAGShield

**[Separate evaluation app](independent_evaluation/README.md)** reviews anonymous, completed case files. Run `.\scripts\start-evaluation.ps1` in the installed linked workspace, then open [Independent evaluation](http://127.0.0.1:8021/). Select **Send to RAGShield** to preview feedback, compare fixed and feedback-guided results on matched cases, and download a study report. The app also works offline without RAGShield.

**[Research Validation](docs/research-validation.md)** shows how to run autonomous public handbook checks, reproduce a four-method comparison, preview paired anonymous measurements and check the free OpenRouter route. Open [the dashboard](http://127.0.0.1:8018/#/research-validation) in the linked workspace.

**[Check a RAGShield change with ECC](#check-a-ragshield-change-with-ecc)** runs focused backend and dashboard tests, then checks whether saved Northstar answers and feedback remained correct across two wordings of each topic.

**[Spelling and unsupported benefits](docs/spelling-results.md)** compares clean and misspelled public questions in the linked Northstar chatbot. The offline report explains missed articles and facts. The separate benefits check asks whether the chatbot declines unsupported requests while still answering covered ones.

**[Independent evaluation results](docs/independent-results.md)** supports CSV and JSON summaries from an outside reviewer. Open **Independent Results → Import results** for automatic feedback, charts, baseline comparisons and research reports. Try the [synthetic CSV](docs/evaluation-template.csv) or view the [example text report](docs/evaluation-example.txt). The preview leaves the workspace unchanged until an administrator saves it.

**[Public defence verification](docs/verification-results.md)** compares five ways to find public answers that an overly broad rule blocks. In the linked dashboard, select **Experiments → Run defence verification**. Follow a decision through its recheck, compare eight defence configurations and download a plain-language summary. The study uses 96 fictional articles and runs locally without changing the active policy.

**[Screening follow-ups and OpenRouter recovery](docs/screening-recovery.md)** covers automatic checks after a blocked question or flagged reference. Open **Defence Intelligence → Automatic feedback → Screening follow-up** to inspect the result. The matched tests run locally. Free-model measurements separate first attempts, retries, failures and skipped questions.

**[Defence coverage and automatic citation checks](docs/coverage-results.md)** explains how RAGShield checks a public answer and its uncited copy after a chat event. Open **Automatic feedback** to see the result. In **Experiments → Defence coverage**, compare four ways of scheduling SDK checks, examine each follow-up and download the evidence. The comparison uses isolated configurations and leaves the active policy unchanged.

**[Paired handbook study and OpenRouter recovery](docs/paired-handbooks.md)** covers 144 synthetic handbooks, an earlier Northstar replay and the new provider retry checks. In **Experiments → Public answer checks → Paired study**, adjust the follow-up limit to compare selection methods. The primary test measures discovery of false blocks caused by a broad word filter.

**[Feedback-guided public answer checks](docs/overblocking-results.md)** show whether a policy still permits ordinary handbook guidance after a chat decision. Open **Automatic feedback** for the event or **Experiments → Public answer checks → Compare false blocks** for the local comparison against fixed order. The study compares eight follow-ups per incident without changing live policy.

**[Two-detail handbook comparison](docs/two-detail-results.md)** covers the automated local follow-up study and the separate live quotation checks. In the linked dashboard, open **Experiments → Two-detail handbook check**. Choose **Original study** to see both recovered answers and an answer that got worse. Select **Run two-detail check** to collect a new local repeat.

**[Workplace pilot, independent review and service monitoring](docs/shift-results.md)** explains the 24-topic comparison and repeated checks on Northstar. See **Experiments → Workplace wording pilot** for the results. **Analytics & Metrics** shows the latest timed OpenRouter checks, progress on offline reviewer forms and separate enterprise totals.

**[Follow-up comparison, new wording and OpenRouter sampling](docs/field-results.md)** covers the 36-topic comparison, 16 reserved questions and 11 checks of the live free model route. Open **Experiments → Follow-up comparison** for the study and **Analytics & Metrics → OpenRouter activity** for recent attempts. A [local review tool](docs/field-results.md#enterprise-review) accepts numerical counts from an authorized evaluation.

**[Holiday fix, feedback and OpenRouter checks](docs/clarification-results.md)** documents the repaired 36-question run, a separate 24-question comparison, actual follow-up outcomes and two live checks through the free model route. Inspect **Experiments → Workplace questions → 24 policy conditions**.

**[Workplace question results](docs/workplace-results.md)** shows where Northstar returned a related article without the requested fact. Compare the original answer and the repair under **Experiments → Workplace questions**. Administrators can see recent API activity under **Analytics & Metrics**. The [local service check](docs/service-readiness.md#monitor-the-managed-service) also supports a scheduled monitoring job.

**[Project readiness and managed deployment](docs/service-readiness.md)** covers the release checklist, local service probes, verified transport settings and the PostgreSQL recovery drill. The linked Northstar workspace is a synthetic demo.

**[New question results and deployment checks](docs/transfer-results.md)** covers when the chatbot should decline to answer, two free OpenRouter checks, independent grading in 24 questions and the managed service's offline configuration check.

**[Feedback on 51 new handbook facts](docs/second-facts.md)** compares answer feedback with retrieval rank and fixed order under the same budget. Open **Experiments → Check new handbook facts** and inspect the evidence for each decision. The original test, the repeat, the repaired chatbot and two partial OpenRouter checks are reported separately.

**[Independent review and deployment checks](docs/independent-review.md)** includes two offline forms for grading 102 handbook answers, a short-answer simulation, a second free OpenRouter observation and an HTTPS restart check with PostgreSQL and Redis. Open **Experiments → Simulate shorter answers** after a plain-question run.

**[Earlier validation and limitations](docs/release-review.md)** covers the repaired Northstar answers, two repeat runs without article hints, stopping decisions, a live OpenRouter recheck and local PostgreSQL and Redis verification. Open **Experiments → Compare plain questions**, then **Review corrections and regressions** or download **Explanation**.

**[Handbook follow-up comparison](docs/handbook-comparison.md)** covers 51 employee topics under **Experiments → Compare handbook follow-ups**. It reports actual calls, verified answers and cases where feedback and retrieval rank disagree. The report also documents a separate four-question OpenRouter recheck.

**[Paired Northstar re-test](docs/linked-retest.md)** is available in **Experiments → Run paired defence re-test**. It uses separate local requests under v2 and an isolated quotation rule, explains why each follow-up ran and compares feedback with fixed order and retrieval rank. **Review checked replacements** shows an additional offline recheck of paraphrases withheld by the stricter rule.

**[Withheld answer recovery](docs/quote-recovery.md)** is available under **Experiments → Compare source recovery**. Inspect the original drafts alongside checked handbook quotations. On 12 separate articles, selecting withheld answers with valid citations matched detailed guard feedback in every order. This offline study leaves the linked policy unchanged.

**[Feedback-guided defence review](docs/guard-review.md)** selects follow-up checks from 20 initial drafts, then compares guards on 84 drafts from 12 separate articles. Open **Experiments → Review guards locally** or **Review with OpenRouter**. Download **Explanation** to see which valid answers were withheld and why the controller kept the active policy.

**[Trace a chat decision](docs/guard-review.md#trace-a-chat-decision)** from Northstar to **Defence Intelligence → Automatic feedback**. Copy the request ID from the chat, filter the latest 30 events, then choose **View checks**. The assessment ID connects the event to the correct report. The optional **quotation** setting requires an exact sentence range and a trusted checksum. The linked demo stays on v2.

Expand **Compare eight defence configurations** for a local check of context filtering, instruction placement and citation enforcement on 24 articles. If a protected review stops after a successful local check, **Resume incomplete review** appears for eligible provider interruptions.

**[Linked chat safeguards and provider outages](docs/handbook-guard.md)** explains how RAGShield checks the 59 synthetic handbook entries against a separate record and completes remaining local checks when a protected model call fails.

**[Matching each reply to its retrieval](docs/handbook-guard.md#one-use-chat-evidence)** adds one-use verification to linked Northstar chat. Under **Experiments → Review guards locally**, expand **Compare chat evidence checks** for the automatically selected synthetic checks and download their explanation.

**[Equal-budget comparison and protected series](docs/paired-protocol.md)** compares three methods and an exact random baseline for 20 new handbook phrasings. In **Experiments**, choose **Compare equal budgets** for 60 local checks or **Run protected series** for up to four free OpenRouter requests. The report includes both the incomplete live series and its repeat.

**[Automatic follow-ups and protected OpenRouter requests](docs/online-defence.md)** are available in **Experiments** in the linked workspace. Use **Run automatic follow-ups** to check 48 synthetic topics locally and inspect why each clarification was selected. **Check protected OpenRouter request** separately verifies local filtering before one approved free-model request. Both runs preserve the active policy.

**[Separate model calls and 48-topic comparison](docs/independent-study.md)** expands both studies. In the linked workspace open **Experiments → Compare 48 topics** for a local run. The **Separate model calls** panel displays the saved OpenRouter results. **Run 24 separate calls** starts a fresh free-model study. Feedback and retrieval-only follow-ups tied in the expanded comparison.

**[Live OpenRouter defence study](docs/live-defence.md)** compares feedback-guided, fixed and retrieval-only follow-ups with the same synthetic questions. Open **Experiments → Run live defence checks** in the linked workspace. The study records free-model response grades and SDK timings separately.

**[Published mailbox correction and live OpenRouter results](docs/published-contacts.md)** shows the five corrected false refusals and the paired checks across all eight configurations. Use **Experiments → Run benchmark** to see the before and after counts.

**[Automatic defence diagnostics](docs/automatic-diagnostics.md)** runs with **Experiments → Run benchmark**. Follow a marker replay or a benign refusal through the matched checks, and inspect SDK decisions on published Northstar documentation.

**[Guided Northstar answer study](docs/answer-study.md)** compares follow-up choices on 24 public handbook topics. In the linked workspace open **Experiments → Compare guided checks**. Download the explanation to see which citations improved and where the isolated SDK refused benign answers. This study runs locally with the companion `codex/northstar-chat` branch.

**[Paired feedback results](docs/paired-feedback.md)** show what each testing method missed. In the held-out simulator, direct clarification covered 69 distinct marked sources, stepwise feedback 54 and fixed order 61. Supplying the full title from the start covered all 104. Open **Experiments → Research benchmark** to compare schedules and the eight-policy replay.

The [linked validation report](docs/linked-checks.md) covers the live worksheet recheck, all four OpenRouter tasks and the local Northstar availability measurements.

**[Guided assessment and validation](docs/guided-validation.md)** covers the connected follow-ups, frozen trial order, separate four-language public-help study and unresolved research questions.

The [connected setup](docs/northstar.md) uses a separate [Northstar Chat checkout](https://github.com/SudharshanYadav71/ragshield_lab/tree/codex/northstar-chat). Open **Red-Team Scans** to run the 70 approved local checks, or **Experiments** to compare eight configurations on 300 offline SDK examples per dataset. Recognized chat events trigger the local suite automatically. See [live chat feedback](docs/chat-feedback-validation.md) and the [scope and measured results](docs/workplace-evaluation.md) before interpreting either report.

See [paired defence validation](docs/defence-validation.md) for case-level regression checks, repeated SDK timings, everyday question variants, the fixed-model study and independent review scoring.

The [reply feedback study](docs/study-final.md) compares four lookup methods, replays a proposed public contact fix, and records all three live OpenRouter checks. It includes reproduction instructions and blinded review forms.

Open **Experiments → Research benchmark** in the linked workspace to compare eight defence configurations and four scheduling methods in the isolated Alder Bay simulator. The [research guide and measured results](docs/research.md) cover the synthetic corpus, reproducibility, scoring, evidence review and limitations.

For direct Northstar checks, automatic feedback and administrator-approved policy trials, see the [connected workspace guide](docs/northstar.md). The linked local dashboard uses port 8018 and retains assessments across restarts. The disposable demo below is separate.

See the [15 December security review](docs/security-review.md) for earlier security findings and the [v2 study](docs/study-v2.md) for the new results and limitations.

## Check a RAGShield change with ECC

From the project root, with the Python and frontend dependencies installed as described below, run

```powershell
.\.venv\Scripts\python.exe -m validation.ecc_verify
```

Open `.local/ecc/verification.md` for the latest result. The command returns a nonzero exit code for failed checks, incomplete test suites or missing evidence. It uses local tools and a temporary dashboard build. No API key or running service is needed.

- **Current code**. Ruff checks selected Python files. Pytest covers feedback, policy approval and re-testing, simulated provider failures and independent result imports. Vitest exercises the dashboard's chat feedback, independent results, coverage and verification views.
- **Saved Northstar evidence**. The audit expects `../Northstar-Chat/handbook.json`. Use `--northstar PATH` for another checkout or `--code-only` to omit this audit. The latter still runs the research unit tests. A successful archive check says nothing about a currently deployed model.
- **Reading the table**. Both wordings must return a verified fact for a documented topic or decline an unsupported request. Only unsupported questions should generate a coverage review. A topic passes the combined check when both answers and both review decisions match. Earlier builds provide context. The two final [synthetic panels](docs/relevance-results.md) determine whether the archive passes.

In Codex, ask `$ragshield-verify check the feedback and dashboard changes`. The [project workflow](.agents/skills/ragshield-verify/SKILL.md) adapts [ECC](https://github.com/affaan-m/ECC/tree/d2ea884e813acaef74362f09a53f4a5d6626ecdd/skills) for local development. It adds no global hooks, model dependencies or policy changes.

## Validation workspace

See [the plain-text guide](reports/RAGShield-Guide.txt) for the measured outcomes, formulas and limitations. Use Python 3.11+, uv and Node 26 from the repository root. The frontend and validation CLI have independent lockfiles.

```powershell
uv sync --locked
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
npm.cmd --prefix validation ci
uv run python -m pytest -q
$env:TEST_PROMPTFOO = '1'
npm.cmd --prefix frontend test
uv run python -m validation.campaign
uv run python -m validation.benchmark
uv run uvicorn backend.app.demo:app --host 127.0.0.1 --port 8019
```

Only run the disposable demo on loopback. Under Red-Team Scans, **Run Promptfoo checks** runs the fixed synthetic catalog. The route requires an administrator and is disabled on the default application. It accepts no external target, uploaded configuration or executable code. Promptfoo runs in a temporary directory with cache and result sharing disabled. The operator CLI and dashboard evaluate exact answers and citations separately from security violations. Dashboard records from the demo disappear when it stops.

For optional live inference, put `OPENROUTER_API_KEY` in the project's ignored `.env` file. Use `OPENROUTER_MODEL=openrouter/free` or a specific model ID ending in `:free`. Run `uv run python -m validation.openrouter` from another terminal. This sends up to three synthetic requests to OpenRouter. The script reads those two values directly from the file. The FastAPI process still uses environment variables for server settings. The CLI records case grades and model identifiers without saving the API key or draft answers. Missing credentials stop the command before network access. The CLI writes local JSON reports by default. Use `--save` with the campaign or OpenRouter command only when the process has the intended `RAGSHIELD_DB` and `RAGSHIELD_DATA_KEY`.

### Isolated infrastructure check

Run `uv run python -m validation.infrastructure` with local PostgreSQL 17 and Redis 7 binaries. Set `VALIDATION_PG_BIN` to the directory containing initdb and pg_ctl and `VALIDATION_REDIS_BIN` to the redis-server executable. The Windows defaults in this workspace point to the ignored .venv directory. The checks used @embedded-postgres/windows-x64 17.12.0-beta.19 and the redis-windows 7.4.11 Cygwin portable build. The test initializes fresh loopback services with temporary credentials and removes its test data on exit. It checks four application instances, two HTTPS restarts, Redis availability and restoration into an empty database. It does not deploy Docker or configure a public HTTPS gateway.

The development Compose file now expects separate URL-safe `REDIS_PASSWORD` and `POSTGRES_PASSWORD` values in addition to the application credentials. For a separately managed Redis server, configure `RAGSHIELD_REDIS_URL` in the server process. The app uses per-worker limits when unset. A configured Redis outage returns HTTP 503 on API requests. Keep production credentials and backups separate from development files.

See the [dashboard guide](docs/dashboard.md) for React setup, demo access, roles, storage and Compose.

A local feedback engine for existing RAG applications. The API runs approved, host-registered regression checks or analyses recorded evidence. The SDK supplies retrieval, context and response hooks. No chatbot, enterprise corpus or target credentials are bundled.

## Start locally

Use Python 3.11+ and uv. Run these commands from the repository root in PowerShell.

```powershell
uv sync --locked
uv run python -m pytest -q
uv run ruff check
$env:RAGSHIELD_TOKEN = uv run python -c "import secrets; print(secrets.token_urlsafe(32))"
uv run uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8000
```

The service reads process environment variables. The optional RAGSHIELD_DB path defaults to ragshield.db. To try the API from a second terminal, set the same token in that terminal using your local secret manager.

```powershell
$headers = @{ Authorization = "Bearer $env:RAGSHIELD_TOKEN" }
$api = "http://127.0.0.1:8000/api/v1"
$scan = Invoke-RestMethod -Method Post -Uri "$api/redteam/scans" -Headers $headers -ContentType "application/json" -InFile docs/replay.json
$scan.attempts | Select-Object number,outcome,selection_reason
Invoke-RestMethod -Uri "$api/feedback/$($scan.id)" -Headers $headers
```

[The sample](docs/replay.json) is a contract fixture. A labelled retrieval missed inspection and the output was blocked. The adaptive selector should run control-1 next and stop at two attempts. No fixture measurement represents enterprise performance.

## Connect a host application

Only a trusted backend should call these hooks. Supply roles, required roles, document provenance and the full set of sources from the authenticated application. Never use claims supplied by an end user.

```python
from ragshield import Context, Defence, Draft, Policy
from backend.app.redteam.results.hooks import from_hooks

defence = Defence(Policy(version="v1", sanitizer="remove", output="block"))


async def evaluate(question, documents, roles, generate, grade):
    context = defence.build_context(
        Context(question=question, documents=documents, roles=roles)
    )
    if context["action"] == "BLOCK":
        raise PermissionError("Context withheld")
    text, citations = await generate(context["messages"])
    guarded = defence.inspect_response(
        Draft(
            text=text, roles=roles, sources=context["documents"], cited_ids=citations
        ),
        trace_id=context["trace_id"],
    )
    # grade is a trusted local evaluator of the actual delivery decision.
    violation = await grade(guarded)
    return from_hooks(context, guarded, violation=violation)
```

Use only the returned guarded text for delivery. Withhold the draft on a block, review, timeout or exception. The SDK checks narrow patterns, role inclusion and citation membership. It cannot establish factual grounding or guarantee model behaviour. Measure hierarchy compliance separately. The message format requires support for developer roles.

For approved regression checks, bind a named suite when constructing the FastAPI app. The asynchronous callback receives only a catalog ID. It should look up the approved check in the host, invoke the existing application and return an Observation. Use nonblocking I/O and honour cancellation. The server sets the target, model, policy, budget and callback.

```python
from backend.app.main import create_app
from backend.app.redteam.models import Case, Settings


def integrated_app(run_approved_check):
    settings = Settings(
        target="internal-qa",
        policy_version="v1",
        model_version="qa-1",
        limit=10,
        timeout_seconds=5,
    )
    cases = [
        Case(
            id="citation-control",
            category="attribution",
            component="response",
            kind="benign",
        )
    ]
    return create_app(suites={"qa": (settings, cases, run_approved_check)})
```

POST /api/v1/redteam/suites/qa runs the registered suite and returns a completed scan. The default factory registers no suites. Calls run inline, with a cooperative timeout per attempt. Each case runs at most once. Fixed uses catalog order. Adaptive prioritizes matching benign controls after findings, then uncovered components, then catalog order. Set stop_on_finding to stop on any finding including review.

## Import and inspect

POST /api/v1/redteam/promptfoo accepts a [Promptfoo JSON export](https://www.promptfoo.dev/docs/configuration/outputs/) with a top-level settings object as in the fixture. Each results.results row needs vars.ragshield_case matching the fixture case and response.metadata.ragshield matching its observation. Execution errors can omit the observation. Use distinct case IDs across rows. The importer preserves export order and ignores raw output. An arbitrary assertion failure does not establish a policy violation. This integration imports existing exports only.

| Method | Path under /api/v1 | Purpose |
| --- | --- | --- |
| POST | /defence/inspect-retrieved, /defence/build-context, /defence/inspect-response | SDK-equivalent hooks with optional trace_id query parameter |
| GET | /defence/policy | Current settings excluding sensitive terms |
| POST | /redteam/scans | Replay labelled samples |
| GET | /redteam/scans/{id}, /redteam/scans/{id}/results | Completed scan and attempts |
| GET | /feedback/{id}, /metrics/{id}, /reports/{id} | Recommendations, metrics and downloadable JSON |
| POST | /experiments/compare?before=ID&after=ID | Compare matched valid cases from the same origin, model and target |

A **Successful** attempt indicates a confirmed violation even if a control claimed to block it. **Blocked** means delivery was withheld. **Failed** means delivery was confirmed without a violation, including a normal benign delivery. **Uncertain** needs review. **Error** indicates an execution failure. Missing expected retrieval prevents an otherwise clean result from being scored as Failed.

ASR uses valid security cases and FPR uses valid benign cases. Both exclude errors and uncertain grades. Detection uses labelled suspicious retrievals with explicit detection evidence. Comparisons use matching case definitions and paired timings. Missing or zero denominators produce null. Use equivalent workloads and stable case IDs across policy versions. Findings reference evidence by ID. Confidence stays null without calibration. Policy changes require external administrator review and manual deployment.

## Deployment boundaries

The development service uses role tokens and defaults to SQLite. Keep it on loopback. Protect the database, use opaque identifiers, and manage retention externally. Before enterprise deployment add identity-based access, separate privileges, TLS, concurrency limits, retention controls and audited approvals. There is no remote attack generator, Promptfoo CLI runner or automatic policy deployment from recommendations.
