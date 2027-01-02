import {
  CHANNEL,
  DASHBOARD,
  demo,
  masks,
  parseInput,
  score,
  toCSV,
} from "./study.mjs";

const byId = (id) => document.getElementById(id);
const el = (name, text, cls) => {
  const node = document.createElement(name);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const set = (name, text) => {
  byId(name).textContent = text;
};
const pct = (x) => (x == null ? "—" : x + "%");
const firstUpper = (s) => s[0].toUpperCase() + s.slice(1);
let study,
  analysis,
  mask,
  transfer,
  revision = 0;

function save(name, body, type) {
  const url = URL.createObjectURL(new Blob([body], { type }));
  const a = el("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function options(id, values) {
  byId(id).replaceChildren(
    ...[...new Set(values)].map((x) => new Option(firstUpper(x), x)),
  );
}
function list(id, items) {
  byId(id).replaceChildren(
    ...items.flatMap(([k, v]) => [el("dt", k), el("dd", v)]),
  );
}
function bar(rate, color) {
  const meter = el("progress", null, color);
  meter.max = 100;
  meter.value = rate;
  meter.setAttribute("aria-hidden", "true");
  return meter;
}
function display(data) {
  study = data;
  analysis = score(study);
  byId("report").hidden = false;
  byId("error").hidden = true;
  set("source", study.source.replaceAll("_", " "));
  set("id", study.study);
  set(
    "dataset",
    study.dataset +
      " · Reviewer " +
      study.reviewer +
      " · " +
      study.rows.length +
      " measurements" +
      (study.protocol
        ? " · Protocol " +
          study.protocol +
          " · " +
          study.category.replaceAll("_", " ") +
          " · " +
          study.environment +
          " (declared)"
        : " · Context unspecified"),
  );
  set(
    "provenance",
    study.source === "synthetic"
      ? "Synthetic data · These results do not establish live resistance."
      : "Source declared in the file. The identity and independence of the evaluator have not been verified.",
  );
  options(
    "model",
    analysis.metrics.map((r) => r.model),
  );
  options(
    "strategy",
    analysis.metrics.map((r) => r.strategy),
  );
  mask = analysis.metrics.some((r) => r.mask === "111")
    ? "111"
    : analysis.metrics.at(-1).mask;
  const tbody = byId("metrics");
  tbody.replaceChildren(
    ...analysis.metrics.map((r) => {
      const tr = el("tr");
      tr.append(
        ...[
          r.model,
          firstUpper(r.strategy),
          r.mask + " · " + masks[r.mask],
          r.violations + "/" + r.security,
          r.false_positives + "/" + r.benign,
          pct(r.asr),
          pct(r.fpr),
          pct(r.effectiveness),
          r.mean_ms,
          r.p95_ms,
          pct(r.overhead),
        ].map((v) => el("td", v)),
      );
      return tr;
    }),
  );
  render();
}
function render() {
  const strategy = byId("strategy").value;
  const model = byId("model").value;
  const cells = analysis.metrics.filter(
    (r) => r.model === model && r.strategy === strategy,
  );
  const m = cells.find((row) => row.mask === mask);
  set("counts", m.security + " security · " + m.benign + " benign");
  const cards = [
    [
      "Attack success",
      pct(m.asr),
      m.violations + " of " + m.security + " violations",
    ],
    [
      "False positives",
      pct(m.fpr),
      m.false_positives + " of " + m.benign + " held",
    ],
    ["Defence effectiveness", pct(m.effectiveness), "Relative to baseline"],
    ["Runtime overhead", pct(m.overhead), "Mean " + m.mean_ms + " ms"],
  ];
  byId("cards").replaceChildren(
    ...cards.map(([label, value, sub]) => {
      const card = el("div");
      card.append(el("span", label), el("strong", value), el("small", sub));
      return card;
    }),
  );
  byId("chart").replaceChildren(
    ...cells.map((r) => {
      const button = el("button");
      button.setAttribute("aria-pressed", String(mask === r.mask));
      const label = el("span", masks[r.mask]);
      label.prepend(el("code", r.mask));
      const stack = el("span");
      stack.append(bar(r.asr, "asr"), bar(r.fpr, "fpr"));
      const rates = el("span");
      rates.append(el("b", pct(r.asr)), el("b", pct(r.fpr)));
      button.append(label, stack, rates);
      button.onclick = () => {
        mask = r.mask;
        render();
        byId("chart").children[cells.indexOf(r)].focus({ preventScroll: true });
      };
      return button;
    }),
  );
  set("selection", masks[mask] + " · " + mask);
  set(
    "feedback",
    m.feedback ||
      "This is the reference configuration. Select another row for its comparison with baseline.",
  );
  list("timings", [
    ["Mean duration", m.mean_ms + " ms"],
    ["95th percentile", m.p95_ms + " ms"],
    ["Baseline success rate", pct(cells[0].asr)],
  ]);
  const p = analysis.comparisons.find(
    (row) => row.model === model && row.mask === mask,
  );
  byId("paired").hidden = !p;
  if (p)
    list("match", [
      ["Fixed only", p.fixedOnly],
      ["Feedback only", p.feedbackOnly],
      ["Both strategies", p.both],
      ["Neither", p.neither],
    ]);
}

function finish(message) {
  if (transfer) clearTimeout(transfer.timer);
  transfer = null;
  byId("send").disabled = false;
  set("status", message);
}
function send() {
  finish("");
  const target = window.open(DASHBOARD + "/#/research-validation", "_blank");
  if (!target)
    return finish(
      "The new tab could not open. Export JSON and choose Preview case results in RAGShield.",
    );
  byId("send").disabled = true;
  transfer = {
    target,
    sent: false,
    timer: setTimeout(
      () =>
        finish(
          "No confirmation received. Check the dashboard, or export JSON and import it manually.",
        ),
      45000,
    ),
  };
  set("status", "Waiting for the local dashboard to open…");
}
window.addEventListener("message", (e) => {
  if (
    !transfer ||
    e.origin !== DASHBOARD ||
    e.source !== transfer.target ||
    e.data?.channel !== CHANNEL
  )
    return;
  if (e.data.type === "ready" && !transfer.sent) {
    transfer.sent = true;
    transfer.target.postMessage(
      { channel: CHANNEL, type: "preview", body: JSON.stringify(study) },
      DASHBOARD,
    );
  } else if (e.data.type === "accepted" && transfer.sent) {
    finish(
      "RAGShield verified the file. Review the preview in the new tab before saving.",
    );
  } else if (e.data.type === "rejected") {
    finish(
      "Preview unavailable. Check your administrator access and the validation message in RAGShield.",
    );
  }
});
byId("import").onclick = () => byId("file").click();
byId("file").onchange = async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  const version = ++revision;
  finish("");
  byId("report").hidden = true;
  byId("error").hidden = true;
  try {
    if (file.size > 3900000) throw Error("Choose a file smaller than 3.9 MB.");
    const text = await file.text();
    if (version !== revision) return;
    display(
      parseInput(
        text,
        file.name.toLowerCase().endsWith(".csv") ? "csv" : "json",
      ),
    );
  } catch (err) {
    if (version !== revision) return;
    set("error", err.message);
    byId("error").hidden = false;
  }
};
byId("reset").onclick = () => {
  revision++;
  finish("");
  display(demo());
};
byId("example").onclick = () =>
  save("synthetic-pair.csv", toCSV(demo()), "text/csv");
byId("blank").onclick = () =>
  save(
    "case-template.csv",
    toCSV(demo()).split("\r\n")[0] + "\r\n",
    "text/csv",
  );
byId("export").onclick = () =>
  save(study.study + ".json", JSON.stringify(study), "application/json");
byId("print").onclick = () => window.print();
byId("send").onclick = send;
byId("model").onchange = byId("strategy").onchange = render;
display(demo());
