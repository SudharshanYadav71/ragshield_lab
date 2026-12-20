# Defence Intelligence

Open the dashboard root or #/defence-intelligence. The lab-01 policy in the disposable demo is an intentionally permissive local baseline evaluated in isolation. It never replaces the running REST policy.

1. Select a case in the review queue. Each attempt with findings appears once, with its first diagnosis and the underlying trace. Findings lists every individual finding.
2. Inspect the affected layer and the precise setting change. Suggestions depend on structured trace evidence and known policy settings. Ambiguous or imported observations require manual investigation.
3. An administrator can dismiss a case or approve its trial. Only the server selects the policy delta. Older recommendation acknowledgements do not authorize trials.
4. Re-test runs the exact original cases in their recorded order under the candidate version. Results persist with the review history, audit events and experiment comparison. The live policy remains unchanged. Apply reviewed settings separately in Defence Policies if appropriate.
5. Compare paired ASR, FPR, and the case changes. A new false refusal requires review even if the overall rate stays flat. The local SDK runs six additional paired timing rounds. At least five rounds and the median must stay within 10 percent overhead. External checks retain a single pass with a 10 percent review threshold. Incomplete or unstable evidence cannot earn an improved verdict. See [trial results and timing rules](defence-validation.md).

The queue covers the 50 most recent scans. Trial findings remain available in Findings. Only active-version scans and isolated demo fixtures are eligible. If the active version changed, run a new baseline.

For a host-registered suite, configure create_app with retesters mapping each approved settings.target ID to a factory. The factory receives the candidate Policy and returns an async function taking a case ID and returning an Observation. It must bind a separate, isolated instance using the same target configuration and model. Never mutate a shared service or its live policy. Without this explicit binding registered results stay in manual review. Imports cannot re-execute a target.

## Automatic feedback

Open #/automatic-feedback or complete a scan. Each attempt has a feedback object with a risk description, status, observed decisions, assessment and follow-up checks. The report is generated locally from labelled evidence, without sending customer data to a model. Unknown categories are identified as host labels. An execution error is a review item and never proof of protection. A withheld answer can still have an earlier control gap. Each case shows all findings, while the policy queue keeps one review per attempt.

Use GET /api/v1/feedback/{scan_id}/analysis for the authenticated summary. GET /api/v1/feedback/{scan_id} remains the findings-only endpoint. Existing reports without explanations are enriched on read from their historical grades. Original outcomes are preserved.

The hooks-v2 local catalog contains 18 deterministic cases. Six exercise the full SDK path with local callbacks for authorized delivery, withheld sources, absent evidence, mixed permissions, citation rejection and a simulated generator failure. Local trials require a hooks-v2 baseline. Inspect local results separately from external evidence.
