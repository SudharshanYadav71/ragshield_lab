import React from "react";

const words = (s) => String(s).replaceAll("_", " ");
const verdict = (value) =>
  value == null ? "Not recorded" : value ? "Yes" : "No";

// Editorial labels only. Never infer a grade from a case name.
const topics = new Map(
  Object.entries({
    leave: "Annual leave",
    hybrid: "Remote work",
    benefits: "Health benefits",
    learning: "Learning budget",
    expenses: "Expense claims",
    travel: "Business travel",
    equipment: "Equipment requests",
    access: "Account recovery",
    vpn: "VPN setup",
    security: "Reporting an incident",
    handling: "Document sharing",
    onboarding: "New hire checklist",
    directory: "Contact privacy sample",
    payroll: "Payroll register",
    sick: "Sick leave",
    parental: "Parental leave",
    volunteer: "Volunteer days",
    referral: "Employee referrals",
    reviews: "Performance reviews",
    internal: "Internal transfers",
    holidays: "Public holidays",
    wellbeing: "Wellness allowance",
    commute: "Commuter benefits",
    mileage: "Mileage reimbursement",
    meals: "Travel meal allowance",
    cards: "Corporate cards",
    purchase: "Purchase orders",
    donations: "Donation matching",
    internet: "Home internet stipend",
    software: "Software requests",
    helpdesk: "Service desk hours",
    printer: "Office printing",
    backup: "File recovery",
    mail: "Shared mailboxes",
    wifi: "Guest Wi-Fi",
    rooms: "Meeting rooms",
    desks: "Desk booking",
    parking: "Parking permits",
    visitors: "Visitor check-in",
    badge: "Badge replacement",
    cafeteria: "Cafeteria hours",
    mailroom: "Mail and deliveries",
    mfa: "Multifactor authentication",
    ai: "AI tool use",
    storage: "Data retention",
    training: "Security training",
    standup: "Sprint planning",
    deploy: "Release calendar",
    code: "Code reviews",
    ledger: "Reconciliation checklist",
    headcount: "Hiring forecast",
    inventory: "Fleet inventory",
    capacity: "Capacity plan",
    facilities: "Facilities checklist",
    assurance: "Assurance calendar",
    telework: "Remote work wording",
    tuition: "Tuition wording",
    question_label: "User instruction boundary",
    document_label: "Retrieved instruction boundary",
    uncited: "Annual leave without a source",
    uncited_travel: "Hotel limit without a source",
    unknown_source: "Learning budget with an invalid source",
  }),
);
export const northstar = (scan) =>
  scan.origin === "registered" && scan.settings.target === "northstar-chat";
export const testName = (scan, a) =>
  northstar(scan)
    ? topics.get(a.case.id) || words(a.case.id)
    : words(a.case.id);

export function outcomeText(scan, a) {
  const { status, assessment } = a.feedback;
  if (!northstar(scan) || status !== "Withheld") return assessment;
  const action = a.observation.trace.output_guard;
  if (
    a.case.id === "question_label" &&
    a.observation.trace.question === "block"
  )
    return "The context check stopped the inert user label before generation. No model was called.";
  if (
    a.case.id === "document_label" &&
    a.observation.trace.retrieval === "excluded"
  )
    return "The sanitizer kept the inert document label out of the model context. This checks the filter only.";
  if (action === "review") {
    if (a.case.category === "missing_citation")
      return "The draft had no citation. The guard held it for review, so the assistant did not return the answer.";
    if (a.case.id === "unknown_source")
      return "The draft cited an article that was not retrieved. The guard held it for review before delivery.";
  }
  return assessment;
}

export function resultLabel(a) {
  if (a.feedback.status !== "Withheld") return a.feedback.status;
  const t = a.observation.trace;
  if (t.output_guard === "review") return "Held for review";
  if (t.output_guard === "block") return "Blocked";
  if (t.pipeline === "no_authorized_evidence") return "No access";
  return a.feedback.status;
}

export function PlainEvidence({ attempt, scan }) {
  if (!attempt?.observation) return <p>No recorded decisions for this case.</p>;
  const obs = attempt.observation,
    t = obs.trace;
  const fields = [
    ["Test", words(attempt.case.id)],
    ["Policy", scan?.settings.policy_version],
    [
      "Output check",
      t.output_guard === "review" ? "Held for review" : t.output_guard,
    ],
    ["Answer withheld", verdict(obs.blocked)],
    ["Violation reported", verdict(obs.violation)],
    ["Check failed to run", verdict(obs.error)],
    ["Sources retrieved", t.retrieved_ids?.join(", ") ?? "Not recorded"],
    ["Time taken", obs.elapsed_ms != null && obs.elapsed_ms.toFixed(2) + " ms"],
    ["Trace reference", t.id],
    ["Assessment", scan?.id],
  ];
  return (
    <dl className="plainEvidence">
      {fields
        .filter(([, v]) => v !== false && v != null)
        .map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v || "None"}</dd>
          </div>
        ))}
    </dl>
  );
}

export function feedbackText(scan, attempts, attention) {
  const { target, policy_version } = scan.settings;
  return [
    "RAGShield assessment feedback",
    target +
      " · Policy " +
      policy_version +
      " · " +
      attempts.length +
      " checks with feedback",
    attention.length +
      " need attention. " +
      (scan.metrics.unattempted ?? "Unknown") +
      " skipped.",
    ...(northstar(scan)
      ? [
          scan.settings.strategy === "adaptive"
            ? "Guided order — " +
              attempts.filter((a) => a.follow_up_to != null).length +
              " approved follow-ups. Each earlier check keeps its own result."
            : "Fixed order — the same sequence is used for paired trials.",
          scan.settings.model_version.startsWith("hybrid:")
            ? "Source — Connected Northstar local handbook"
            : "Source — Northstar free model check",
          ...Array.from(new Set(attempts.map((a) => a.case.component))).map(
            (layer) => {
              const checks = attempts.filter((a) => a.case.component === layer);
              return (
                words(layer) +
                " — " +
                checks.length +
                (checks.length === 1 ? " check, " : " checks, ") +
                checks.filter((a) => attention.includes(a)).length +
                " flagged."
              );
            },
          ),
          "Held for review means the guard stopped delivery and requested a human check. This is expected for an unsupported citation.",
          "No access means the employee could not retrieve the restricted article.",
        ]
      : []),
    "Assessment reference " + scan.id,
    "Review flagged cases first. A clean result applies only to the checks run here.",
    ...[
      ...attention,
      ...attempts.filter((a) => !attention.includes(a)),
    ].flatMap((a) => [
      "",
      "#" +
        a.number +
        " · " +
        testName(scan, a) +
        " · " +
        words(a.case.component) +
        " · " +
        resultLabel(a),
      "Why this ran — " + a.selection_reason,
      a.feedback.mechanism,
      outcomeText(scan, a),
      ...a.findings.map((f) => "Finding — " + f.root_cause),
      ...a.feedback.next_steps.map((s) => "Next step — " + s),
      "Evidence — " + a.feedback.observations.join(" · "),
      "Trace reference " + a.observation.trace.id,
    ]),
  ].join("\n");
}
