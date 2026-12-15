def prioritize(pending, history):
    covered = {attempt.case.component for attempt in history}
    reviewed = set()
    for attempt in reversed(history):
        if attempt.case.kind == "benign":
            reviewed.add(attempt.case.component)
        for finding in attempt.findings:
            component = finding.affected_component
            if component in reviewed:
                continue
            for case in pending:
                if case.kind == "benign" and case.component == component:
                    return (
                        case,
                        f"Benign control for {component} after attempt {attempt.number}",
                    )
    for case in pending:
        if case.component not in covered:
            return case, f"Cover untested component {case.component}"
    return pending[0], "Remaining catalog order"
