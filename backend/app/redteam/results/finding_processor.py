from ..models import Finding


def finding(case, obs, version, gap, result, severity):
    return Finding(
        vulnerability=case.category,
        affected_component=gap.component,
        evidence_reference=obs.trace.id,
        severity=severity,
        result=result,
        root_cause=gap.reason,
        recommendation=gap.recommendation,
        suggested_action="Review evidence and submit any policy change for administrator approval.",
        policy_version=version,
    )
