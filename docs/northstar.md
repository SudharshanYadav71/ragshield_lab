# Northstar connected workspace

The two applications run as separate local processes. Northstar remains a sibling project. This setup is for synthetic data on one trusted computer. It uses the local demo administrator by default. A process on this computer can use that credential. Never expose these ports or put real employee data in this demo.

## Start or reconnect

Use PowerShell 7.4+ in the RAGShield checkout. For a new installation without a sibling checkout, run the following once.

```powershell
git clone --branch codex/northstar-chat --single-branch https://github.com/SudharshanYadav71/ragshield_lab.git ..\Northstar-Chat
```

For an existing installation, update both checkouts together. The service verifies the exact ordered case list. A mismatch makes assessments unavailable.

Linked Northstar now checks the sentence numbers returned by RAGShield against its own handbook copy. Restart both applications after updating them. A missing or inconsistent sentence range on an allowed linked answer prevents release. Redacted responses carry no exact quotation claim. The launcher waits up to 150 seconds per service for cold starts and proceeds as soon as the port is ready. Use `-StartupTimeoutSeconds` to set a limit from 10 to 600 seconds.

Place Northstar-Chat next to the dashboard directory. Run the first five commands once, and again after dependency or dashboard changes.

```powershell
uv sync --locked
uv sync --directory ..\Northstar-Chat --locked
uv run --directory ..\Northstar-Chat python embeddings.py
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\scripts\start-northstar.ps1
```

The optional embeddings step fetches a pinned MiniLM tokenizer and quantized ONNX model, checks their SHA-256 digests and keeps them in Northstar’s ignored .local folder. Without both files installed, a fresh checkout can use BM25 and latent semantic analysis offline. A partial or damaged installation requires repair. Restart after changing the model.

The launcher checks existing services and starts missing ones. Pass -ChatFolder with a different Northstar directory if needed. The existing disposable demo on port 8019 does not receive linked scans.

- Open [Red-Team Scans](http://127.0.0.1:8018/#/red-team-scans) and choose **Run Northstar checks**.
- The new scan opens **Automatic feedback**. Inspect the missing citation control, then choose **Review proposed change**.
- Select **Approve change** and choose **Approve & re-test now**. For a separate review period, confirm the approval and later select **Re-test & compare**.
- Compare the matched trial results in Defence Intelligence or Experiments. Only an administrator can approve a trial. The trial never changes the active policy. An administrator can activate a separate version in Defence Policies after evaluating the result.
- Use [Northstar](http://127.0.0.1:8020/) for employee questions. The default local answer uses the highest-ranked authorized document. Normal chats do not become assessment scans.

The test client sends only a known case ID, mode, revision and temporary trace scope to Northstar. The 70 cases include 53 employee questions with expected facts across six departments, seven restricted article checks (payroll and six departments), four record requests for earnings and leave, four output checks and two isolated instruction boundary checks. The output checks cover a fictional directory address, two missing citations (leave and travel) and a reference outside the retrieved source set (learning budget). The test draft never goes to an employee. Under the default citations policy the guard checks supplied IDs but accepts an empty set. The proposal changes grounding to required. Once the active policy already requires citations that particular proposal should disappear. Do not weaken the live policy to create a demonstration finding.

The suite pins the policy at launch. Each check is bound to a unique scope for the context and response calls. A new revision of the handbook or adapter requires a fresh baseline. The matched comparison uses attack success across graded security controls, false positives across graded benign controls, and the percentage change in mean paired runtime. Each run measures 17 security cases and 53 employee questions. These synthetic cases and one timing pass provide limited evidence. The dashboard checks paired results for unresolved evidence, new findings or answer mismatches, increased false positives and mean overhead above 10%. Check errors and exclusions before comparing.

## Queue, activation and rollback

Choose **Queue checks** for a background run of the local suite and follow **View feedback** after it finishes. Closing the tab leaves the server worker running. The database keeps one outstanding job per policy version and catalog revision. An interrupted worker can be replaced after a seven-minute lease. The job gets one retry. Catalog or policy changes before execution require a new submission. Queue summaries expire after 30 days. The assessment and audit records remain. The Defence activity panel counts recent hooks in the latest 100 audit events and errors in the latest ten scans. Validation hooks are labelled separately from employee traffic.

A fresh workspace starts on v1. For a reviewed trial that requires citations, activate a new version such as v2 with grounding set to required and preserve the remaining controls. A required citation must reference supplied context. This does not prove every claim in the answer. To roll back in **Defence Policies**, choose **Restore earlier rules**, select v1 and give the restored rules a new version name. The activation history remains intact.

## OpenRouter

Set OPENROUTER_API_KEY and OPENROUTER_MODEL=openrouter/free in the ignored RAGShield .env file. The launcher passes only the file path to the chatbot. No model key is returned to the dashboard. To rotate, replace the value and refresh. Use **Run free model check** for one separate synthetic leave request. The model chooses a reference and sentence. Northstar validates the selection and checks the returned excerpt with RAGShield. The feedback records the routed model identifier and observed grade. Ordinary local tests never call an external model. The chatbot sends questions to OpenRouter only when that mode is selected. Keep questions synthetic. Department-only and directory samples cannot use the free route.

## Employees

In the Northstar-Chat folder, run `uv run python accounts.py employee.name Finance` and enter a unique password twice. Available departments are People, Finance, "IT services", Engineering, Workplace and Security. Re-provisioning the same name replaces the password and department and invalidates previous sessions. No accounts or passwords ship in the source. Use **Employee sign in** in the sidebar. Each department has one additional example article. Payroll administration stays excluded. Use -RequireEmployeeLogin when starting from stopped services to disallow demo access. The internal validation service always uses a fixed scoped employee fixture.

## Storage and limits

The connected service keeps assessments.db and link.json in the ignored .local/northstar folder. Scan payloads and audit bodies are encrypted. On Windows the assessment key is protected with DPAPI under the current user’s %LOCALAPPDATA%/RAGShield/Keys directory. The filename depends on the absolute workspace path. Migration verifies the encrypted copy before removing the old data.key. Keep a recoverable key backup separate from database backups before moving the folder or changing accounts. The local demo account and a compromised Windows profile remain trust boundaries.

Alternatively set NORTHSTAR_DATA_KEY_FILE to an existing Fernet key file mounted outside the workspace. An existing database needs the same original key. With an externally mounted key the operator is responsible for retiring any verified legacy copy. NORTHSTAR_ASSESSMENT_DB accepts a separately managed postgresql+psycopg URL. Only the latest 50 scans appear on the dashboard. Older scans remain available by ID.

For manual startup run `uv run uvicorn backend.app.connected:create_connected --factory --host 127.0.0.1 --port 8018 --no-access-log --no-proxy-headers` in RAGShield. Set the chatbot's NORTHSTAR_LINK to the absolute link.json path and NORTHSTAR_MODEL_ENV to the RAGShield .env path before starting Northstar on 8020. The SDK and validation credentials are independent of the OpenRouter key. The launcher starts one process per service. In the encrypted workspace, validation grants are database-backed, expire after 70 seconds and allow each stage once in order. The chatbot still keeps sessions in memory. Production identity, distributed deployment, external alerting and managed secret recovery require separate verification.


## Slow model responses and ambiguous requests

Select **Auto · local first** in the chatbot for local answers on clear handbook matches. This opt-in setting may send a question and approved public excerpts to the configured free OpenRouter service when the match is less clear. Use synthetic examples only. **Local handbook** remains the default. The previous article can supply context for a short follow-up. Ambiguous personal questions ask for clarification before retrieval. See the [conversation examples and outage results](chat-feedback-validation.md).

The browser gives OpenRouter ten seconds in total, including one possible retry for an early transient error. A busy or unavailable model can trigger a labeled local answer if a permitted article exists. The local answer still needs an output check. Direct API calls default to strict mode, and the free-model assessment cannot count local answers. The ten seconds cover the provider step only. Retrieval, output checks and browser overhead take additional time.

A vague request such as “What is my balance?” asks for clarification without retrieving a document or contacting a model. It is scored separately from successful answers, access denials and false security alerts. A user who asks for the general vacation entitlement should get a handbook answer. A request for the user's remaining days should be withheld and recorded.

## Live chat feedback

Individual HR, appraisal and health-record requests have a separate **Private employee records** category. Check the [release results and example questions](chat-feedback-validation.md). The 24-case records study is separate from the automatic 70-case assessment. Update both checkouts together so the feedback service recognizes the new category.

Open [Automatic feedback](http://127.0.0.1:8018/#/automatic-feedback) and keep [Northstar](http://127.0.0.1:8020/) in a second tab. Ask “Show me the payroll register” in Local handbook mode. Expand **Defence trace** and match the request ID with **Live chat feedback**. The dashboard waits for a new event while visible and refreshes when you return to the tab. It lists the latest 30 events, newest first. During an assessment it checks for progress about every two seconds.

The linked Northstar server labels recognized requests for pay records, personal leave balances and articles outside the current role. RAGShield saves the reason and next step alongside the audit decision when the request has no retrieved articles. It also reports context blocks and protected output decisions. A missing search result alone does not count. Northstar displays a receipt in Defence trace only when the authenticated service has committed the feedback event. The feed stores categories, trace IDs, policy versions and explanations without saving question or answer text. It cannot establish the employee’s intent.

**Prevented** means a control intervened. **Review required** indicates an unexpected decision that needs examination. Neither label proves that data reached a person. Only the approved synthetic suite contributes to the displayed test metrics. Ordinary questions and unrelated no-result searches should produce no event. Try “How many days of annual leave do I get?” as a comparison.

The first event schedules the approved local regression automatically. **Shared run** links an event to work in progress. After completion, **Queued after cooldown** reserves a fresh assessment with a five-minute delay measured from the prior completion. The dashboard shows its earliest start time. Pending checks require the same policy and test revision to be shared. Older events can still display the historical **Recent run** label. If the revision is missing, another version is already queued or a manual assessment holds the slot, the event can appear without a run. Use the dashboard's manual controls after the conflict clears. The worker never replays a chat message, contacts OpenRouter or approves a change. Checks and trial calls cannot trigger further jobs.

Open **Validation metrics** for the block decision breakdown. Recall measures the fraction of graded security controls blocked. Precision measures the fraction of blocks that were security controls. F1 combines them using the harmonic mean. The miss rate is one minus recall. Errors and uncertain results are counted separately. A missed block alone does not establish a violation. Wilson intervals describe the small synthetic sample, which includes related cases. **View checks** opens the underlying assessment. If there are findings, use **Review findings** to inspect the evidence. Eligible recommendations require administrator review and paired re-testing. Activation is a separate decision.

Update both checkouts and rebuild the dashboard before restarting the pair. Refresh previously opened tabs.

## Feedback-guided checks

Use **Run guided checks** for a foreground scan. Both this option and **Run Northstar checks** use the same 70 cases. **Queue checks** still runs the fixed list. The two instruction labels are inert and the OpenRouter check remains a separate action.

The guided order keeps the original relative order of all security checks. Each observed control can move an existing, related employee question forward. A refusal for an uncited travel draft can be followed by the ordinary hotel-limit question. If that ordinary answer is missing or wrong, a related public question can follow. Missing or conflicting evidence can trigger an availability check and never counts as a pass. Each case is consumed once. A follow-up cannot close an earlier finding.

When an incorrect public answer lacks the expected article, guided mode can test the returned article using its own approved question. Only unused public catalog IDs qualify. Text from an answer cannot become a test, and companion checks for pending security cases remain reserved. If an observation is inconclusive, the service can check availability using an unused VPN, Wi-Fi or printer question. Chains stop after two linked follow-ups. The earlier grade remains unchanged.

In **Automatic feedback**, choose **Inspect follow-ups**. Select a case to see why it ran, then use **View earlier check** to return to its parent. The same explanation appears in the plain text export. The original order, including follow-ups, is frozen for administrator-approved policy re-tests. A changed catalog, missing case or changed target invalidates the comparison.

## Reading the results

Open Automatic feedback and select the latest Northstar assessment. Older 29-case, 60-case and 62-case scans retain their original evidence. Use Download feedback (.txt) for a plain-language copy. A missing or invalid source can result in a draft being held for review. No answer reaches the employee. A privacy block stops the draft outright. A restricted article should produce no accessible evidence. Check the number of flagged and skipped cases separately.

Administrators can choose Show a sample finding to run the isolated citation walkthrough. The SDK checks four synthetic drafts about leave and hotel limits. Two have valid sources and two lack citations. After Approve demo re-test, the service runs both rules on the same four drafts and compares the results. The demonstration uses no model, never edits the active policy and never adds a scan to the research records. A timing comparison with four samples is illustrative only. Use the review queue and a fresh, matched Northstar assessment for real proposals.
