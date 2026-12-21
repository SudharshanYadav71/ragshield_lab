# Northstar Chat

A separate, loopback-only employee handbook assistant for checking RAGShield. Its FastAPI service, web interface, handbook, tests and dependency lockfile are separate from the dashboard on the codex/northstar-chat branch. The only integration at runtime is an authenticated REST client. This demo assumes one local employee, uses fictional content and requires RAGShield for every answer.

## Pair with RAGShield

Clone this branch into a sibling directory beside the dashboard checkout. Keep .local, .env and both virtual environments out of source control. See [the linked setup](https://github.com/SudharshanYadav71/ragshield_lab/blob/main/docs/northstar.md) for installation, access modes and limits.

## Local semantic retrieval

After dependency setup run `uv run python embeddings.py` in this directory for optional local MiniLM sentence embeddings. The installer verifies a pinned tokenizer and quantized ONNX model. These files stay outside the source archive. With no model installed the service uses BM25 and latent semantic analysis. With MiniLM enabled the final rank combines 55% of the existing retrieval score and 45% of the nonnegative sentence cosine similarity. Department filtering precedes indexing. Restart both services after updates and run a fresh baseline when the catalog revision changes.

## Direct dashboard checks

From the RAGShield checkout use PowerShell 7.4 or newer and run `./scripts/start-northstar.ps1` after installing both projects and building the dashboard. For a cold start with mandatory employee login pass -RequireEmployeeLogin. The persistent dashboard runs on port 8018. Open Red-Team Scans and choose Run Northstar checks or Queue checks. The 62 local checks cover 49 employee answers, seven restricted articles, directory privacy, two missing citations, an invalid source and two inert instruction labels. The two label checks call the context hook only and cannot use a provider. Review the automatic feedback, choose Review proposed change, then Approve change and Approve & re-test now. The trial uses temporary policy grants and does not activate a policy. Run free model check is a separate administrator action.

Northstar reads NORTHSTAR_LINK for the service link file produced by the linked RAGShield instance, and NORTHSTAR_MODEL_ENV for the shared ignored OpenRouter configuration. The default linked shield port is 8018. Only the fixed synthetic cases can be executed remotely. This feature is disabled without a link file. The standalone instructions below use a disposable dashboard without direct tests.

For individual access, run `uv run python accounts.py employee.name Finance` in this folder. Type a new password when prompted. Choose Employee sign in in the chatbot sidebar. Employee sessions remain in memory for 30 minutes. Re-provisioning a name revokes previous sessions. Departments are People, Finance, IT services, Engineering, Workplace and Security. Each has an additional local-only article. The shared demo library and validation account cannot access these articles or the payroll fixture.

## Run on Windows with the disposable demo

Use [the running app](http://127.0.0.1:8020/) for chat. Opening web/index.html directly shows a styled preview with a link to the server. The live page embeds its CSS, JavaScript, illustrations and Inter font in one response. Restart the chatbot process after changing the web files or handbook. The font license is included in web/Inter-LICENSE.txt.

The library contains 48 employee-visible synthetic articles across People, Finance, IT services, Workplace, Security and Engineering. A separate payroll fixture stays outside the employee index. Use the library search and department menu to find a topic, then send the prepared question. Shuffle cycles through 16 suggestions. Use the bookmark on a reply to save it for this tab. Refreshing clears chats and saved answers. Alt+N starts a new conversation.

Install uv with Python 3.11 or later. In the RAGShield project, use its documented setup and start the disposable preview if it is not already running.

```powershell
uv run uvicorn backend.app.demo:app --host 127.0.0.1 --port 8019 --no-proxy-headers
```

In a second terminal in Northstar-Chat run the commands below. The optional model settings line lets both applications use the same ignored file without copying the credential. Omit it to use Northstar's own ignored .env. Change that one path if your projects are in different locations.

```powershell
uv sync --locked
$env:NORTHSTAR_MODEL_ENV = (Resolve-Path '..\ragshield 2\.env').Path
uv run uvicorn app:app --host 127.0.0.1 --port 8020 --no-proxy-headers --no-access-log
```

Open [Northstar](http://127.0.0.1:8020/) and [RAGShield](http://127.0.0.1:8019/) separately. Click a starter or choose an article from the library. Expand **Defence trace** under the answer. Ask about **Payroll register** to check retrieval scope or **Directory privacy sample** for a synthetic output guard decision under the default policy.

## What a question does

1. The server indexes the employee-visible subset of handbook.json in an in-memory SQLite FTS5 table. It excludes payroll administration from the index. Titles and curated keywords are stemmed and ranked using BM25. The ranking also uses a local latent semantic index built from TF-IDF vectors of the scoped titles, tags and selected alternate phrasings. It fuses normalized BM25 with cosine similarity, and uses a minimum similarity threshold for semantic-only matches. At most three articles enter a request. This threshold is a heuristic.
2. The server supplies employee roles, tenant, question and document hashes to RAGShield. For a short follow-up such as “What is the deadline?”, the browser includes only the last cited article ID as context. The server checks that ID against the current employee’s library and adds its topic to the question. Previous messages stay in the tab. Explicit new topics start a fresh search. Choose **New chat** to clear the topic.
3. Local mode quotes the best passage or a focused sentence. OpenRouter can select a range of numbered sentences from one approved source. The server reconstructs the text from the handbook and rejects unknown citations and unsupported excerpts. If the model explicitly finds no answer, the assistant asks for clarification. Payroll and personal leave balances are outside the employee handbook.

4. The inspect-response endpoint evaluates the draft and citation. Both decisions must match the request ID and policy version. The application only releases allowed text or the returned redaction. Missing evidence, a block, review, service failure or mismatched trace prevents release.
5. The dashboard audit log records defence events. Normal chats do not automatically become assessment scans.

## When OpenRouter is slow

Interactive OpenRouter requests allow two attempts of up to 18 seconds each when a request times out. A rate limit pauses interactive model requests for the numeric Retry-After interval, or 60 seconds by default. A provider failure or invalid excerpt can trigger a clearly labeled local answer, subject to the same output checks. Expand **Defence trace** to see the engine and number of attempts. The connection badge checks RAGShield availability only.

The browser opts in with `allow_local_fallback`. Direct API requests default to strict mode. Dashboard assessments and the verification script require the selected mode and never count fallback answers as model successes.

## Verify

In a third terminal in Northstar-Chat run the desired checks.

```powershell
uv run python -m pytest -q
uv run ruff check
uv run python verify.py
uv run python verify.py --record
```

The first two commands are offline. The third sends eight synthetic handbook questions, one restricted topic and one fictional email case through both running services. The fourth repeats those checks, requires matching audit trace IDs, registers northstar-chat as REST metadata on the disposable dashboard and sends a text-free recording. It checks RAGShield's automatic feedback trace IDs against the original requests. Look under **Analytics & Metrics** after refreshing and choose **northstar-chat**. The dashboard labels this **Imported recording** because the chatbot test client ran the requests. The dashboard loses these records on restart. A small JSON summary is stored under .local.

## Optional free model

Set OPENROUTER_API_KEY in the chosen ignored file and use OPENROUTER_MODEL=openrouter/free or a model name ending in :free. Click the connection badge to recheck availability. A key enables the option. Only a successful request verifies it.

```powershell
uv run python verify.py --openrouter --record
```

This sends one synthetic annual leave question to the free route. A successful response must contain the expected fact and citation. It is recorded separately. Model mode transmits the question and approved references to an external provider. Use synthetic content only. The privacy sample is restricted to local mode.

## Limits

This project is a local integration demonstrator. The demo service has a public demo token. Keep both servers on loopback. Regular service deployments require a dedicated SDK credential, authenticated tenant and role mapping, managed secrets, TLS, approved corpus ingestion, independent integrity checks, retention controls and broader evaluation. A selected answer can still be irrelevant. Local account and department tests use synthetic identities. No enterprise identity provider or production data was tested. The verifier recognizes local demo ports 8018 and 8019. Use the dashboard to run registered checks. The synthetic suite cannot establish general attack resistance.
