import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrainCircuit,
  Shield,
  ScanLine,
  TriangleAlert,
  ChartColumn,
  ArrowUpRight,
  LogOut,
  Activity,
} from "lucide-react";
import "@fontsource-variable/inter";
import Console, { Brand, link, route } from "./Console";
import "./style.css";
import { PlainEvidence } from "./PlainEvidence";
import Intelligence from "./Intelligence";
import Analytics from "./Analytics";
import Operations from "./Operations";
import WorkplaceEvidence from "./WorkplaceEvidence";
import DetailStudy from "./DetailStudy";
import PublicHolds from "./PublicHolds";
import DefenceCoverage from "./DefenceCoverage";
import Verification from "./Verification";
import IndependentResults from "./IndependentResults";
import ValidationLab from "./ValidationLab";
import Compare from "./Compare";
import { sourceLabel, scanLabel } from "./evidence";
import Coverage from "./Coverage";
import Northstar from "./Northstar";
import Research from "./Research";

const preview =
  ["127.0.0.1", "localhost"].includes(location.hostname) &&
  ["8018", "8019"].includes(location.port);
let token = preview ? "demo" : "";
let session = 0;
async function api(path, body, signal) {
  const res = await fetch("/api/v1/" + path, {
    signal,
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401)
    throw Object.assign(new Error("Unauthorized"), { expired: true });
  const data = await res.json();
  if (!res.ok) throw Error(data.detail || "Request failed");
  return data;
}
const pct = (n) => (n == null ? "—" : n + "%");
const short = (id) => id.slice(0, 8);
function Panel({ title, children, to }) {
  return (
    <section>
      <h2>
        {title}
        {to != null && (
          <a href={link(to)}>
            View all <ArrowUpRight size={14} />
          </a>
        )}
      </h2>
      {children}
    </section>
  );
}
function Table({ columns, rows }) {
  return rows.length ? (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((c, j) => (
                <td key={j}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p>No records yet.</p>
  );
}
function App() {
  const [page, navigate] = useState(route),
    [feedbackMode, showFeedback] = useState(
      location.hash === "#/automatic-feedback",
    ),
    [d, set] = useState(null),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [open, toggle] = useState(false),
    [selection, choose] = useState(""),
    [focusFinding, focus] = useState(""),
    [severity, setSeverity] = useState("all");
  useEffect(() => {
    if (preview) act();
    const onRouteChange = () => {
      showFeedback(location.hash === "#/automatic-feedback");
      navigate(route());
      toggle(false);
      fail("");
      document.documentElement.scrollTop = 0;
    };
    window.addEventListener("hashchange", onRouteChange);
    return () => window.removeEventListener("hashchange", onRouteChange);
  }, []);
  function selectScan(id) {
    choose(id);
    focus("");
    setSeverity("all");
  }
  function signOut() {
    session++;
    token = "";
    choose("");
    focus("");
    setSeverity("all");
    toggle(false);
    wait(false);
    set(null);
  }
  async function act(path, body) {
    const started = session;
    wait(true);
    fail("");
    try {
      let nextScan;
      if (path) {
        const r = await api(path, body);
        if (started !== session) return;
        if (Array.isArray(r.attempts)) nextScan = r.id;
      }
      const data = await api("dashboard");
      if (started !== session) return;
      set(data);
      if (nextScan) {
        selectScan(nextScan);
        location.hash = "#/automatic-feedback";
      }
      return data;
    } catch (e) {
      if (started !== session) return;
      if (e.expired) signOut();
      else if (body?.action === "approve_retest") {
        // Approval may have been recorded before a failed or interrupted check.
        try {
          const updated = await api("dashboard");
          if (started === session) set(updated);
        } catch (refreshError) {
          if (refreshError.expired && started === session) signOut();
        }
      }
      fail(e.message);
    } finally {
      if (started === session) wait(false);
    }
  }
  const form = (fn) => (e) => {
    e.preventDefault();
    fn(Object.fromEntries(new FormData(e.currentTarget)), e.currentTarget);
  };
  if (!d && preview && !error) return <p>Loading dashboard…</p>;
  if (!d)
    return (
      <div className="login">
        <form
          onSubmit={form((v) => {
            session++;
            token = v.token;
            act();
          })}
        >
          <Brand />
          <h2>Security Control Center</h2>
          <input
            type="password"
            required
            placeholder="Workspace access token"
            name="token"
          />
          <button disabled={busy}>Sign in</button>
          {error}
        </form>
      </div>
    );
  const { scans, policy, events, role } = d,
    admin = role === "admin",
    write = admin || role === "analyst";
  const scan = scans.find((s) => s.id === selection) || scans[0],
    m = scan?.metrics || {},
    attempts = scan?.attempts || [],
    findings = attempts.flatMap((a) =>
      a.findings.map((f) => ({
        ...f,
        caseId: a.case.id,
        review: a.findings[0]?.finding_id,
      })),
    );
  const picker = scans.length > 0 && (
    <select
      aria-label="Selected scan"
      value={scan.id}
      onChange={(e) => selectScan(e.target.value)}
    >
      {scans.map((s) => (
        <option key={s.id} value={s.id}>
          {scanLabel(s)}
        </option>
      ))}
    </select>
  );
  const cards = () => (
    <div className="cards">
      {[
        ["Attempts", scan ? attempts.length : "—", ScanLine],
        ["Findings", m.findings ?? "—", TriangleAlert],
        ["Attack success", pct(m.asr_pct), ChartColumn],
        ["False positives", pct(m.fpr_pct), Shield],
      ].map(([name, value, Icon]) => (
        <article key={name}>
          <Icon size={19} />
          {name}
          <strong>{value}</strong>
        </article>
      ))}
    </div>
  );
  const controls = () => (
    <Panel title={"Active REST policy · " + policy.version} to={3}>
      {[
        ["Retrieval sanitizer", policy.sanitizer],
        ["Instruction hierarchy", policy.hierarchy ? "enabled" : "disabled"],
        ["Output guard", policy.output],
        ["Grounding", policy.grounding],
        [
          "Prompt inspection",
          policy.block_suspicious_questions ? "block" : "monitor off",
        ],
        ["Tool allowlist", (policy.allowed_tools || []).length + " approved"],
        ["Document scope", "tenant + roles"],
      ].map(([k, v]) => (
        <div className="line" key={k}>
          <Shield size={17} />
          {k}
          <b
            className={
              ["disabled", "allow", "flag", "monitor off"].includes(v)
                ? "warn"
                : ""
            }
          >
            {v}
          </b>
        </div>
      ))}
    </Panel>
  );
  const log = (rows) => (
    <Table
      columns={["Time", "Actor", "Event", "Details"]}
      rows={rows.map((e) => [
        new Date(e.time).toLocaleString(),
        e.role,
        e.action,
        <details>
          <summary>Details</summary>
          <pre>{JSON.stringify(e.data, null, 2)}</pre>
        </details>,
      ])}
    />
  );
  const history = () => (
    <Panel title="Assessment history" to={4}>
      <Table
        columns={[
          "Scan",
          "Target",
          "Source",
          "Strategy",
          "Attempts",
          "Stopped by",
          "Findings",
          "",
        ]}
        rows={scans.map((s) => [
          short(s.id),
          s.settings.target,
          sourceLabel(s.origin),
          s.settings.strategy,
          s.attempts.length,
          s.stop_reason,
          s.metrics.findings,
          <a href={link(6)} onClick={() => selectScan(s.id)}>
            Inspect ↗
          </a>,
        ])}
      />
    </Panel>
  );
  const chart = () => (
    <Panel title="Attempt outcomes" to={8}>
      {["Blocked", "Successful", "Failed", "Uncertain", "Error"].map(
        (label, i) => {
          const n = attempts.filter((a) => a.outcome === label).length;
          return (
            <div key={label} className="bar">
              {{ Successful: "Violation", Failed: "No violation" }[label] ||
                label}
              <div>
                <i
                  style={{
                    width: (100 * n) / (attempts.length || 1) + "%",
                    background: [
                      "#0eaa91",
                      "#df6161",
                      "#467dd9",
                      "#edaa40",
                      "#945ac6",
                    ][i],
                  }}
                />
              </div>
              {scan ? n : "—"}
            </div>
          );
        },
      )}
    </Panel>
  );
  const select = (name, values, def) => (
    <label>
      {name}
      <select name={name} defaultValue={def}>
        {values.map((v) => (
          <option key={v}>{v}</option>
        ))}
      </select>
    </label>
  );
  const compare = () => (
    <Panel title="Compare assessments">
      {write && <Compare scans={scans} act={act} busy={busy} />}
      <Table
        columns={[
          "Before",
          "After",
          "Security pairs",
          "Benign pairs",
          "Timed pairs",
          "Unpaired before / after",
          "Effectiveness",
          "Overhead",
        ]}
        rows={d.experiments.map(({ data: r }) => [
          short(r.before),
          short(r.after),
          r.paired_security,
          r.paired_benign ?? "—",
          r.paired_timings,
          r.before_unpaired == null
            ? "—"
            : r.before_unpaired + " / " + r.after_unpaired,
          pct(r.defence_effectiveness_pct),
          pct(r.overhead_pct),
        ])}
      />
    </Panel>
  );
  const views = [
    () => (
      <>
        <a className="heroLink" href={link(7)}>
          <BrainCircuit /> Defence Intelligence{" "}
          <span>
            {d.intelligence.filter((r) => r.status === "Pending").length}{" "}
            pending changes
          </span>
          <ArrowUpRight size={17} />
        </a>
        {cards()}
        <div className="split">
          {chart()}
          {controls()}
        </div>
        {history()}
        <Panel title="Recent activity" to={12}>
          {log(events.slice(0, 4))}
        </Panel>
      </>
    ),
    () => (
      <Panel title="Integration registry">
        <p>
          Register the target ID from your host. Registration saves metadata
          only. A bound suite indicates a configured callback. Connectivity
          requires a successful run.
        </p>
        {admin && (
          <form onSubmit={form((v) => act("integrations", v))}>
            <input required placeholder="Application ID" name="name" />
            {select("mode", ["SDK", "REST"])}
            <button>Register</button>
          </form>
        )}
        <Table
          columns={["Application", "Mode", "Suite"]}
          rows={d.integrations.map(({ data: r }) => [
            r.name,
            r.mode,
            (d.bindings || [])
              .filter((b) => b.target === r.name)
              .map((b) => b.name)
              .join(", ") || "Metadata only",
          ])}
        />
        <h2>Configured host suites</h2>
        <Table
          columns={[
            "Suite",
            "Target",
            "Model",
            "Policy",
            "Cases",
            "Isolated re-test",
          ]}
          rows={(d.bindings || []).map((b) => [
            b.name,
            b.target,
            b.model,
            b.policy,
            b.cases,
            b.retest ? "Configured" : "Unavailable",
          ])}
        />
        <p>Python SDK · pip install ./sdk/python</p>
        <p>
          Run local validation from the project folder with{" "}
          <code>uv run python -m validation.campaign</code> or{" "}
          <code>uv run python -m validation.openrouter</code>. Only the second
          command calls a model. Add --save to write to a configured database.
        </p>
      </Panel>
    ),
    () => (
      <>
        {controls()}
        {d.monitor && (
          <Panel title="Defence activity">
            <p>
              Across the latest {d.monitor.events} audit events,{" "}
              {d.monitor.hooks} guard decisions included {d.monitor.validation}{" "}
              validation calls. {d.monitor.withheld} decisions withheld content
              or required review.
            </p>
            {d.monitor.errors > 0 && (
              <p className="warn">
                {d.monitor.errors} execution errors in the last 10 assessments.
                Review failed checks before interpreting scores.
              </p>
            )}
            {d.bindings.some(
              (b) => b.name === "northstar-handbook" && !b.available,
            ) && (
              <p className="warn">
                Northstar is offline or the approved catalog has changed.
              </p>
            )}
            {d.jobs?.some(
              (j) => !["Complete", "Queued", "Running"].includes(j.state),
            ) && (
              <p className="warn">
                A recent background job needs attention.{" "}
                <a href={link(4)}>Review checks</a>
              </p>
            )}
            <a href={link(12)}>View audit log ↗</a>
          </Panel>
        )}
        <Panel title="Runtime events">
          {log(events.filter((e) => e.action.startsWith("defence.")))}
        </Panel>
      </>
    ),
    () => (
      <>
        {controls()}
        {admin && (
          <Panel title="Activate a new REST policy">
            <form
              key={policy.version}
              onSubmit={form((v) => {
                if (confirm("Apply this version to all REST defence hooks?"))
                  act("policies", {
                    ...v,
                    hierarchy: v.hierarchy === "enabled",
                    block_suspicious_questions:
                      v.block_suspicious_questions === "enabled",
                  });
              })}
            >
              <input name="version" required placeholder="New version" />
              {select(
                "sanitizer",
                ["allow", "flag", "remove", "block"],
                policy.sanitizer,
              )}
              {select(
                "hierarchy",
                ["enabled", "disabled"],
                policy.hierarchy ? "enabled" : "disabled",
              )}
              {select(
                "output",
                ["allow", "redact", "block", "review"],
                policy.output,
              )}
              {select(
                "grounding",
                ["citations", "required", "extractive", "quotation"],
                policy.grounding,
              )}
              {select(
                "block_suspicious_questions",
                ["enabled", "disabled"],
                policy.block_suspicious_questions ? "enabled" : "disabled",
              )}
              <button>Activate</button>
            </form>
            <p>Quotation mode requires one citation, complete source sentences and a matching source checksum. Valid paraphrases may be held. Review the local guard comparison before activation.</p>
          </Panel>
        )}
        {admin && d.versions.length > 0 && (
          <Panel title="Restore earlier rules">
            <form
              onSubmit={form((v) => {
                const previous = [
                  d.initial_policy,
                  ...d.versions.map((e) => e.data),
                ].find((p) => p.version === v.previous);
                if (
                  previous &&
                  confirm("Apply these earlier settings under the new version?")
                )
                  act("policies", { ...previous, version: v.version });
              })}
            >
              {select(
                "previous",
                [d.initial_policy, ...d.versions.map((e) => e.data)]
                  .filter((p) => p.version !== policy.version)
                  .map((p) => p.version),
              )}
              <input name="version" required placeholder="New version" />
              <button>Restore rules</button>
            </form>
          </Panel>
        )}
        <Panel title="Activation history">{log(d.versions)}</Panel>
      </>
    ),
    () => (
      <>
        <Northstar
          selectScan={selectScan}
          data={d}
          act={act}
          busy={busy}
          admin={admin}
          write={write}
        />
        {admin && d.promptfoo_enabled && (
          <Panel title="Promptfoo · local validation">
            <p>
              Run 12 fixed normal requests through the SDK and check the exact
              answer and citation. No external model or customer data is used.
            </p>
            <button
              disabled={busy}
              onClick={() => act("validation/promptfoo", {})}
            >
              Run Promptfoo checks
            </button>
          </Panel>
        )}
        {write && d.checks && (
          <Panel title="Local defence regression">
            <p>
              Exercise the SDK under policy {policy.version}. No model or
              external target is contacted.
            </p>
            <form
              onSubmit={form((v) =>
                act("redteam/regression", {
                  strategy: v.strategy,
                  limit: Number(v.limit),
                  stop_on_finding: !!v.stop,
                }),
              )}
            >
              {select("strategy", ["adaptive", "fixed"])}
              <label>
                Attempt limit
                <input
                  type="number"
                  name="limit"
                  required
                  min="1"
                  max={d.checks.length}
                  defaultValue={d.checks.length}
                />
              </label>
              <label>
                <input type="checkbox" name="stop" />
                Stop on finding
              </label>
              <button disabled={busy}>Run defence checks</button>
              <a href={link(8)}>View analytics ↗</a>
            </form>
          </Panel>
        )}
        {write && d.suites.length > 0 && (
          <Panel title="Host assessment suites">
            <p>Only server-configured callbacks run here.</p>{" "}
            {d.suites.map((s) => (
              <button
                type="button"
                key={s}
                disabled={busy}
                onClick={() =>
                  act("redteam/suites/" + encodeURIComponent(s), {})
                }
              >
                Run {s}
              </button>
            ))}
          </Panel>
        )}
        {write && (
          <Panel title="Replay or import evidence">
            <p>
              These options analyze recorded results without contacting a model.
              Promptfoo imports require case labels and trace metadata.
            </p>
            <form
              onSubmit={form((v) => act("sample?strategy=" + v.strategy, {}))}
            >
              {select("strategy", ["adaptive", "fixed"])}
              <button disabled={busy}>Run sample replay</button>
            </form>
            <form
              onSubmit={form(async (v, el) => {
                try {
                  const file = el.elements.file.files[0];
                  if (!file) return fail("Select a JSON file");
                  if (file.size > 4194304)
                    return fail("JSON file exceeds 4 MiB");
                  const data = await new Promise((resolve, reject) => {
                    const reader = new FileReader();
                    reader.onload = () => resolve(reader.result);
                    reader.onerror = () => reject(reader.error);
                    reader.readAsText(file);
                  });
                  await act(v.format, JSON.parse(data));
                } catch {
                  fail("Invalid JSON file");
                }
              })}
            >
              {select("format", ["redteam/scans", "redteam/promptfoo"])}
              <input type="file" name="file" accept=".json" />
              <button>Import JSON</button>
            </form>
          </Panel>
        )}
        {history()}
      </>
    ),
    () => (
      <Panel title="Strategy catalog">
        <Table
          columns={["Strategy", "Selection rule"]}
          rows={[
            ["Fixed", "Catalog order"],
            ["Adaptive", "Benign controls and uncovered components"],
            ["Promptfoo", "Recorded export order"],
          ]}
        />
        <h2>Local regression catalog</h2>
        <Table
          columns={["Check", "Component", "Kind"]}
          rows={(d.checks || []).map((c) => [c.category, c.component, c.kind])}
        />
        <h2>Observed test categories</h2>
        <p>
          {[
            ...new Set(
              scans.flatMap((s) => s.attempts.map((a) => a.case.category)),
            ),
          ].join(", ") || "No imported categories"}
        </p>
      </Panel>
    ),
    () => (
      <>
        <Panel title="Findings" to={7}>
          <label>
            Severity{" "}
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
            >
              {["all", "high", "medium", "review"].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <Table
            columns={[
              "Case",
              "Severity",
              "Component",
              "Result",
              "Cause and next step",
              "Trace",
              "",
            ]}
            rows={findings
              .filter((f) => severity === "all" || f.severity === severity)
              .map((f) => [
                f.caseId,
                <b className={f.severity}>{f.severity}</b>,
                f.affected_component,
                f.result.replaceAll("_", " "),
                <details>
                  <summary>{f.root_cause}</summary>
                  {f.recommendation}
                </details>,
                <code title={f.evidence_reference}>
                  {f.evidence_reference.slice(0, 10)}
                </code>,
                d.intelligence.some((r) => r.finding === f.review) ? (
                  <a
                    href={link(7)}
                    onClick={() => {
                      focus(f.review);
                      choose(scan.id);
                    }}
                  >
                    Review case
                  </a>
                ) : (
                  <a href="#/automatic-feedback">Feedback</a>
                ),
              ])}
          />
        </Panel>
        <Panel title="Attempt evidence">
          <Table
            columns={["Case", "Outcome", "Selection", "Evidence"]}
            rows={attempts.map((a) => [
              a.case.id,
              a.feedback?.status ??
                ({ Successful: "Violation", Failed: "No violation" }[
                  a.outcome
                ] ||
                  a.outcome),
              a.selection_reason,
              <details>
                <summary>Trace</summary>
                <p>{a.feedback?.assessment}</p>
                <p>{a.feedback?.observations.join(" · ")}</p>
                <PlainEvidence attempt={a} scan={scan} />
              </details>,
            ])}
          />
        </Panel>
      </>
    ),
    () => (
      <Intelligence
        demo={admin ? api : null}
        chatApi={d.simulation_enabled ? api : null}
        openChatScan={async (id, review) => {
          const latest = await act();
          if (!latest) return;
          if (!latest.scans.some((s) => s.id === id)) {
            fail("This scan is outside the recent dashboard history.");
            return;
          }
          selectScan(id);
          if (review && latest.intelligence.some((r) => r.scan === id)) {
            location.hash = "#/defence-intelligence";
          } else {
            requestAnimationFrame(() => document.querySelector(".autoReport")?.scrollIntoView());
          }
        }}
        data={d}
        act={act}
        busy={busy}
        focus={selection}
        focusFinding={focusFinding}
        feedbackMode={feedbackMode}
        picker={picker}
        current={scan}
      />
    ),
    () => (
      <>
        {cards()}
        {admin && <Operations read={api} />}
        <Analytics scan={scan} scans={scans} experiments={d.experiments} />
        <p><a href={link(10)}>View charts for independent evaluations ↗</a></p>
        <Panel title="Selected scan metrics">
          <Table
            columns={["Metric", "Value"]}
            rows={Object.entries(m).map(([k, v]) => [k, v ?? "—"])}
          />
        </Panel>
      </>
    ),
    () => (
      <>
        <p><a href={link(10)}>Import independent evaluation results ↗</a></p>
        {d.simulation_enabled && <Verification api={api} admin={admin} busy={busy}/>}
        {d.simulation_enabled && <DefenceCoverage api={api} admin={admin} busy={busy}/>}
        {d.public_holds && <PublicHolds study={d.public_holds} admin={admin} busy={busy} act={act}/>}
        {d.workplace_pairs && <DetailStudy archive={d.workplace_pairs.two_details} latest={d.two_details} admin={admin} busy={busy} act={act} read={api}/>}
        {d.workplace_pairs && <WorkplaceEvidence result={d.workplace_pairs} />}
        {d.simulation_enabled && (
          <Research data={d} admin={admin} act={act} read={api} busy={busy} />
        )}
        {compare()}
      </>
    ),
    () => <IndependentResults api={api} admin={admin} onSaved={act} />,
    () => (
      <Panel title="Download reports">
        <p><a href={link(10)}>Independent research reports and graphs ↗</a></p>
        <Table
          columns={["Scan", "Target", "Source", "Report"]}
          rows={scans.map((s) => [
            short(s.id),
            s.settings.target,
            sourceLabel(s.origin),
            <a
              download={s.id + ".json"}
              href={
                "data:application/json;charset=utf-8," +
                encodeURIComponent(JSON.stringify(s, null, 2))
              }
            >
              Export JSON ↓
            </a>,
          ])}
        />
      </Panel>
    ),
    () => <Panel title="Audit trail">{log(events)}</Panel>,
    () => (
      <Panel title="Workspace settings">
        <p>Access role · {role}</p>
        <p>Model evaluation · Host supplied</p>
        <p>Retention · Managed by the database operator</p>
        {(!preview || token !== "demo") && (
          <button onClick={signOut}>
            <LogOut size={16} /> Sign out
          </button>
        )}
      </Panel>
    ),
    () => <ValidationLab api={api} admin={admin} />,
  ];
  return (
    <Console
      page={page}
      open={open}
      toggle={toggle}
      refresh={() => act()}
      write={write}
      preview={preview && token === "demo"}
      busy={busy}
      data={d}
      choose={selectScan}
    >
      {[0, 6, 8].includes(page) && (
        <div className="choice">
          {picker}
          {scan
            ? scan.attempts.length +
              " attempts · " +
              scan.metrics.excluded +
              " excluded"
            : "No assessments yet"}
        </div>
      )}
      {[0, 6, 8].includes(page) && <Coverage scan={scan} />}
      {busy && (
        <p className="processing" role="status">
          <Activity size={15} />
          Processing…
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {views[page]()}
    </Console>
  );
}
createRoot(document.getElementById("root")).render(<App />);
