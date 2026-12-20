import React, { useEffect } from "react";
import {
  BookOpen,
  FlaskConical,
  ShieldCheck,
  ArrowRight,
  Cloud,
  ExternalLink,
} from "lucide-react";
import "./northstar.css";

export default function Northstar({
  data,
  act,
  busy,
  admin,
  write,
  selectScan,
}) {
  const local = data.bindings?.find((b) => b.name === "northstar-handbook");
  const remote = data.bindings?.find((b) => b.name === "northstar-free");
  const pending = data.jobs?.some((j) =>
    ["Queued", "Running"].includes(j.state),
  );
  useEffect(() => {
    if (!pending || busy) return;
    const timer = setTimeout(() => act(), 2500);
    return () => clearTimeout(timer);
  }, [pending, busy, act]);
  if (!local) return null;
  const launch = (suite) => act("redteam/suites/" + suite.name, {});
  return (
    <section className="northstar">
      <h2>
        <BookOpen size={19} />
        Northstar Chat{" "}
        <b className={local.available ? "good" : "warn"}>
          {local.available ? "Connected" : "Unavailable"}
        </b>
        <a href="http://127.0.0.1:8020/" target="_blank" rel="noreferrer">
          Open chatbot <ExternalLink size={14} />
        </a>
      </h2>
      <p>
        Policy {local.policy} · Synthetic employee handbook · {local.cases}{" "}
        approved checks
      </p>
      <div className="northGrid">
        <div>
          <h3>
            <ShieldCheck size={16} />
            Handbook regression
          </h3>
          <p>
            {local.benign} employee questions, {local.restricted} restricted
            articles, {local.guards} privacy and citation checks and{" "}
            {local.boundaries} inert instruction labels. Local BM25 +{" "}
            {local.engine || "semantic search"}.
          </p>
          {write && local.guided_suite && (
            <p>
              Guided mode moves related employee questions next to the checks
              that prompted them. All {local.cases} cases still run once.
            </p>
          )}
          {write && (
            <div className="jobActions">
              {local.guided_suite && (
                <button
                  disabled={!local.available || busy || pending}
                  onClick={() => launch({ name: local.guided_suite })}
                >
                  <ShieldCheck size={16} /> Run guided checks
                </button>
              )}
              <button
                disabled={!local.available || busy || pending}
                onClick={() => launch(local)}
              >
                <FlaskConical size={16} />
                Run Northstar checks
              </button>
              <button
                className="quiet"
                disabled={!local.available || busy || pending}
                onClick={() => act("assessment-jobs", {})}
              >
                Queue checks
              </button>
            </div>
          )}
        </div>
        <div>
          <h3>
            <Cloud size={16} />
            OpenRouter validation
          </h3>
          <p>
            {remote?.available
              ? "One synthetic leave question and approved excerpts go to a free model. The result is recorded separately."
              : local.available
                ? "Configure a free OpenRouter model and key on the chatbot server."
                : "Start the linked chatbot, then refresh this dashboard."}
          </p>
          {admin && (
            <button
              className="quiet"
              disabled={!remote?.available || busy || pending}
              onClick={() => launch(remote)}
            >
              Run free model check <ArrowRight size={15} />
            </button>
          )}
        </div>
      </div>
      {!!data.jobs?.length && (
        <div className="jobList" aria-live="polite">
          <h3>Background checks</h3>
          {data.jobs.slice(0, 4).map((j) => (
            <div className="line" key={j.id}>
              <code>{j.id.slice(0, 7)}</code>
              <span>
                {new Date(j.created * 1000).toLocaleString()} · {j.policy}
              </span>
              {j.state === "Running" && j.total > 0 && (
                <span>
                  <progress
                    aria-label="Checks completed"
                    value={j.completed}
                    max={j.total}
                  />{" "}
                  {j.completed} / {j.total}
                </span>
              )}
              {j.scan && data.scans.some((s) => s.id === j.scan) && (
                <a
                  href="#/automatic-feedback"
                  onClick={() => selectScan(j.scan)}
                >
                  View feedback ↗
                </a>
              )}
              <b className={j.state === "Complete" ? "good" : "warn"}>
                {j.state}
              </b>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
