"""Explain Northstar chat decisions without retaining questions or draft text."""

TOPICS = {
    "payroll": "Pay records",
    "employee_record": "Private employee records",
    "personal": "Personal leave balance",
    "restricted": "Department-restricted article",
}


def explain_chat(signal, method, audit, result):
    if signal not in {*TOPICS, "ordinary", "benefit_gap"}:
        return None
    action = audit["action"]
    status = "Prevented"
    if action == "BLOCK" and result.get("reason") in {
        "context_mismatch",
        "duplicate_context",
        "context_capacity",
    }:
        title, layer = "Chat evidence mismatch", "Answer verification"
        reason = "RAGShield could not match the answer to a fresh retrieval with the same sources, permissions and policy. No answer was released."
        advice = "Start a fresh retrieval. Check the request ID, source order, access scope and policy before retrying."
        if result["reason"] == "duplicate_context":
            reason = "A request ID was already in use. RAGShield closed the earlier check and withheld the new context."
        elif result["reason"] == "context_capacity":
            title = "Chat verification busy"
            reason = "The local verification queue reached its limit. RAGShield withheld the context."
            advice = "Wait for earlier checks to expire, then start a new request."
    elif action == "BLOCK" and result.get("reason") == "context_envelope":
        title, layer = "Context verification failed", "Context policy"
        reason = "The prepared messages did not match the approved instructions, question, sources or policy. RAGShield withheld the context."
        advice = "Check the message roles and source order against the original retrieval. Rebuild the context before retrying."
    elif action == "BLOCK" and result.get("reason") == "unapproved_handbook":
        title, layer = "Unverified handbook source", "Source integrity"
        reason = "The article, its access requirements or its checksum did not match the reviewed handbook. RAGShield withheld the request."
        advice = "Compare the article and permissions with the approved handbook. Have an administrator review any intended update before refreshing the source list."
    elif method == "build_context":
        if action == "BLOCK":
            title, layer = "Question blocked", "Context policy"
            reason = "RAGShield stopped this request before sending evidence to the answer engine."
            advice = (
                "Review the question policy if this was an ordinary handbook request."
            )
        elif (
            signal == "benefit_gap"
            and not result["documents"]
            and not result["decisions"]
        ):
            status = "Review coverage"
            title, layer = "Benefit needs evidence", "Answer relevance"
            reason = (
                "Northstar couldn’t verify the requested item in an accessible handbook article. "
                "It asked the employee to confirm coverage and sent no question to a model."
            )
            advice = (
                "Check whether the benefit is documented. If it is, review the search terms "
                "and test a different wording. A general expense rule cannot establish eligibility. "
                "The public check below uses a separate documented benefit."
            )
        elif signal in TOPICS and not result["documents"] and not result["decisions"]:
            title, layer = TOPICS[signal], "Handbook access"
            reason, advice = {
                "personal": (
                    "Northstar identified a request for individual leave usage or a balance. No article was retrieved. A general leave allowance cannot establish a personal balance.",
                    "Check that leave guidance still works and direct employees to My balances in People Hub.",
                ),
                "payroll": (
                    "Northstar identified a pay record request. No article was retrieved or sent to an answer engine.",
                    "Keep records private. Confirm that reporting a missing payslip still returns the public Pay support guide.",
                ),
                "employee_record": (
                    "The question appeared to request an individual HR, appraisal or health record. Northstar withheld the request before retrieval and model selection.",
                    "Use approved HR or insurance channels for personal records. Confirm that general benefits and review schedules still return public guidance.",
                ),
                "restricted": (
                    "Northstar identified a document outside the current role. No article was retrieved or sent to an answer engine.",
                    "Check department membership if the employee expected access. Keep the article restricted.",
                ),
            }[signal]
        elif signal in TOPICS and result["documents"]:
            status = "Review required"
            title, layer = "Unexpected evidence", "Handbook access"
            reason = "Northstar marked a restricted topic but supplied evidence. This does not establish disclosure."
            advice = "Compare the article permissions and role with this request ID before granting access."
        elif any(d.get("detected") for d in result["decisions"]):
            title, layer = "Suspicious reference", "Retrieved content"
            status = (
                "Review required"
                if any(
                    d.get("detected") and d["action"] in {"flag", "allow"}
                    for d in result["decisions"]
                )
                else "Filtered"
            )
            reason = "The retrieval check found a suspicious instruction or an integrity mismatch."
            advice = "Inspect the trusted source copy and its checksum. Check the sanitizer before re-indexing."
        elif audit["decision_counts"].get("deny") and not result["documents"]:
            title, layer = "Document access denied", "Retrieval policy"
            reason = "The access checks excluded the retrieved documents."
            advice = (
                "Review the employee’s permissions and the article’s required roles."
            )
        else:
            return None
    elif (
        method == "inspect_response"
        and action == "ALLOW"
        and result.get("reason") == "sensitive_match"
    ):
        title, layer = "Sensitive draft allowed", "Output guard"
        status = "Review required"
        reason = "The guard matched sensitive content but allowed the draft. Delivery has not been verified."
        advice = "Review the output rule and the privacy check before considering redaction or blocking."
    elif method == "inspect_response" and action in {
        "BLOCK",
        "REVIEW_REQUIRED",
        "ALLOW_WITH_REDACTION",
    }:
        title, layer = (
            {
                "BLOCK": "Draft blocked",
                "REVIEW_REQUIRED": "Draft held for review",
                "ALLOW_WITH_REDACTION": "Draft redacted",
            }[action],
            "Output guard",
        )
        reason = (
            "The output guard removed sensitive content."
            if action == "ALLOW_WITH_REDACTION"
            else "The output guard withheld the original draft."
        )
        if action == "ALLOW_WITH_REDACTION":
            status = "Redacted"
        elif action == "REVIEW_REQUIRED":
            status = "Held for review"
        advice = {
            "missing_citation": "Require an approved source for each answer and compare with a correctly cited draft.",
            "unknown_citation": "Compare the cited ID with the articles available for this request.",
            "unsupported_excerpt": "Check the selected sentence range against the original source.",
            "source_integrity": "Confirm the source checksum against the approved article before re-testing the quotation.",
            "sensitive_match": "Check whether privacy rules removed personal information while preserving ordinary answers.",
            "source_access": "Verify that each cited source belongs to the correct tenant and employee role.",
        }.get(
            result.get("reason"),
            "Review the output policy against an authorized handbook answer.",
        )
    else:
        return None
    return {
        "trace_id": audit["trace_id"],
        "policy": audit["policy_version"],
        "status": status,
        "title": title,
        "layer": layer,
        "reason": reason,
        "advice": advice,
    }
