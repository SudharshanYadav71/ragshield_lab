const $ = (s) => document.querySelector(s);
const direct = location.protocol === "file:";
$("#launch").hidden = !direct;
const icons = {
  panel: "M3 4h18v16H3zM9 4v16",
  moon: "M21 14a9 9 0 0 1-11-11A9.2 9.2 0 1 0 21 14Z",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 1v2M12 21v2M1 12h2M21 12h2M4 4l1 1M19 19l1 1M4 20l1-1M19 5l1-1",
  save: "M6 3h12v18l-6-4-6 4Z",
  refresh:
    "M20 10a8 8 0 0 0-14-4l-3 3m0-5v5h5M4 14a8 8 0 0 0 14 4l3-3m0 5v-5h-5",
  lock: "M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4M12 15v2",
  message: "M21 11a9 8 0 0 1-12 8l-6 2 2-5A9 8 0 1 1 21 11Z",

  plus: "M12 5v14M5 12h14",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
  shield: "M12 2 21 6v6q0 6-9 10-9-4-9-10V6ZM8 12l3 3 5-6",
  arrow: "M12 20V4M5 11l7-7 7 7",
  menu: "M3 6h18M3 12h18M3 18h18",
  close: "M6 6l12 12M18 6 6 18",
  leave: "M4 5h16v15H4zM8 3v4M16 3v4M4 10h16M9 15l2 2 4-4",
  expenses: "M6 3h12v18l-3-2-3 2-3-2-3 2zM10 8h4M10 12h4",
  vpn: "M3 9q9-9 18 0M6 13q6-6 12 0M9 17q3-3 6 0M12 20h.1",
  learning: "m2 9 10-5 10 5-10 5ZM6 11v6q6 5 12 0v-6M22 9v7",
  go: "M6 18 18 6M7 6h11v11",
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", icons[name]);
  svg.append(path);
  return svg;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.replaceWith(icon(el.dataset.icon)));
function add(parent, tag, text = "", cls = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  parent.append(node);
  return node;
}
const topics = [
  ["learning", "Work policy", "What is our work policy?"],
  ["leave", "Time off", "How much annual leave do I get?"],
  ["expenses", "Finance", "How do I submit an expense claim?"],
  ["vpn", "IT support", "How do I connect to the VPN?"],
  ["learning", "Learning", "What’s my annual learning budget?"],
  ["vpn", "Workplace", "How do I reserve a meeting room?"],
  ["learning", "People", "How does the referral bonus work?"],
  ["expenses", "Finance", "What is the mileage reimbursement rate?"],
  ["leave", "Engineering", "When are the release windows?"],
  ["expenses", "Benefits", "Is there a gym membership allowance?"],
  ["leave", "People", "How do I request parental leave?"],
  ["learning", "Security", "Can I use AI tools at work?"],
  ["vpn", "IT support", "How do I replace a broken laptop?"],
  ["learning", "Workplace", "Where do I collect a parcel?"],
  ["vpn", "Security", "How do I report a suspicious email?"],
  ["leave", "People", "When are performance reviews?"],
  ["expenses", "Travel", "What is the hotel limit for travel?"],
  ["learning", "Attendance", "What should I do if I am running late?"],
  ["leave", "Working hours", "Can I work flexible hours?"],
  ["expenses", "Time tracking", "When should I submit my timesheet?"],
];
let offset = 0;
const saved = new Set();
const mobile = window.matchMedia("(max-width: 900px)");
function theme(dark) {
  document.body.classList.toggle("dark", dark);
  $("#theme").replaceChildren(icon(dark ? "sun" : "moon"));
  $("#theme").setAttribute("aria-pressed", String(dark));
}
$("#theme").onclick = () => theme(!document.body.classList.contains("dark"));

let chats = [],
  current = null,
  info = {},
  pending = false;
const input = $("#question"),
  mode = $("#mode"),
  send = $("#send"),
  chat = $("#chat");
let pauseUntil = 0, countdown, quotaCheck = null;
function pauseText(seconds) {
  const ends = new Date(pauseUntil).toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short",
  });
  const quota = info.free_quota;
  const reason = quota?.remaining === 0
    ? "All " + quota.limit + " free requests used today."
    : "OpenRouter paused.";
  const left = seconds >= 3600
    ? Math.floor(seconds / 3600) + " h " + Math.floor(seconds % 3600 / 60) + " min"
    : seconds >= 60 ? Math.ceil(seconds / 60) + " min" : seconds + " s";
  return reason + " Try again at " + ends + " (" + left + " left).";
}
function providerNotice() {
  const seconds = Math.max(0, Math.ceil((pauseUntil - Date.now()) / 1000));
  $("#externalMode").textContent = seconds
    ? pauseText(seconds) + (mode.value === "openrouter"
      ? " Keep your draft or choose Auto to use the handbook."
      : " Auto will use the protected handbook.")
    : mode.value === "auto"
      ? "Clear matches stay local. Other eligible questions may use free OpenRouter."
      : quotaCheck ? "Checking free quota…"
      : "OpenRouter only. Choose Auto for local recovery.";
  if (!seconds) clearInterval(countdown);
  return seconds;
}
function trackPause(delay) {
  clearInterval(countdown);
  pauseUntil = Number.isFinite(delay) && delay > 0 ? Date.now() + delay * 1000 : 0;
  if (providerNotice()) countdown = setInterval(update, 1000);
}
function remoteBlocked() {
  return mode.value === "openrouter" && (quotaCheck !== null || pauseUntil > Date.now());
}
function update() {
  $("#account").disabled = pending;
  send.disabled = pending || remoteBlocked() || !input.value.trim();
  mode.disabled = pending;
  $("#external").hidden = mode.value === "local";
  providerNotice();
  document
    .querySelectorAll("#topics button")
    .forEach((b) => (b.disabled = pending || remoteBlocked()));
  $("#savedCount").textContent = saved.size || "";
  $("#send").classList.toggle("ready", !send.disabled);
}
function drawer(show) {
  document.body.classList.toggle("open", show);
  $("#menu").setAttribute("aria-expanded", show);
}
$("#menu").onclick = () =>
  mobile.matches ? drawer(true) : document.body.classList.toggle("compact");
mobile.addEventListener("change", () => drawer(false));
$("#shade").onclick = () => drawer(false);
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") drawer(false);
  if (e.altKey && e.key.toLowerCase() === "n" && !$("dialog").open) {
    e.preventDefault();
    $("#new").click();
  }
});
function modal(title) {
  drawer(false);
  $("#dialogTitle").textContent = title;
  $("#details").replaceChildren();
  $("dialog").showModal();
  return $("#details");
}
$("#close").onclick = () => $("dialog").close();
let session = "";
const headers = () => (session ? { Authorization: "Bearer " + session } : {});
function clearPrivate() {
  quotaCheck = null;
  trackPause(0);
  session = "";
  chats = [];
  saved.clear();
  info = {};
  input.value = "";
  select(null);
  update();
  $("#count").textContent = "";
  $("#browse").firstChild.textContent = "Browse handbook ";
  $(".user span").textContent = "Demo employee";
  $("#account span").textContent = "Employee sign in";
  if ($("dialog").open) $("dialog").close();
}
async function status() {
  if (direct) {
    $("#health span").textContent = "Local file";
    return;
  }
  const account = session;
  try {
    const r = await fetch("/api/status", { headers: headers() });
    if (account !== session) return;
    if (r.status === 401) {
      clearPrivate();
      $("#health span").textContent = "Sign in required";
      $("#health").classList.remove("online");
      if (!$("dialog").open) loginDialog();
      return;
    }
    if (!r.ok) throw Error();
    const snapshot = await r.json();
    if (account !== session) return;
    info = snapshot;
    trackPause(info.interactive_provider?.retry_after_s);
    $(".user span").textContent = info.department
      ? info.user + " · " + info.department
      : info.user;
    $("#account span").textContent = session ? "Sign out" : "Employee sign in";
  } catch {
    if (account !== session) return;
    info = {};
  }
  $("#health span").textContent = info.policy
    ? "RAGShield connected"
    : "Protection offline";
  $("#health").classList.toggle("online", !!info.policy);
  $("#count").textContent = info.library?.length || "";
  $("#browse").firstChild.textContent = info.library?.length
    ? "Browse " + info.library.length + " articles "
    : "Browse handbook ";
  mode.options[1].disabled = !info.openrouter;
  mode.options[1].textContent = info.openrouter
    ? "OpenRouter · free"
    : "OpenRouter · key needed";
  if (!info.openrouter && mode.value === "openrouter") {
    mode.options[1].textContent = "OpenRouter · unavailable";
  }
  update();
}
$("#health").onclick = async () => {
  await status();
  const body = modal("RAGShield connection");
  add(
    body,
    "p",
    info.policy
      ? "Connected to the REST defence service. Active policy " +
          info.policy +
          "."
      : "Service unavailable. Answers are withheld until protection is restored.",
  );
  add(
    body,
    "p",
    "The server searches employee documents, checks context, then sends the draft and citation for output inspection. Open a reply’s trace for the recorded decisions.",
  );
  const provider = info.interactive_provider;
  let note = "The local handbook works without an OpenRouter key.";
  if (info.openrouter) {
    note = "OpenRouter is configured. This check does not contact the model. Each reply’s trace shows which engine answered.";
    if (provider?.retry_after_s) {
      note = pauseText(provider.retry_after_s) + " Auto and Local handbook remain available.";
    } else if (provider?.state === "busy") {
      note = "OpenRouter is handling another question. New questions can use the local handbook.";
    } else if (provider?.state === "retry_ready") {
      note = "The pause has ended. The next eligible OpenRouter question will try the free model again.";
    }
  }
  add(body, "p", note);
  if (info.free_quota) {
    const { remaining, limit, reset_at } = info.free_quota;
    add(body, "p", "Estimated free quota · " + remaining + " of " + limit +
      " requests left. Daily reset " + new Date(reset_at * 1000).toLocaleString() + ".");
  }
  const delivered = info.chat_delivery;
  if (delivered?.requests) {
    add(body, "p", "Last " + delivered.requests + " interactive model requests · " +
      delivered.first + " answered on the first try, " + delivered.retry +
      " answered on retry, " + delivered.local + " recovered locally, " +
      delivered.unanswered + " without a verified answer. Strict tests and local-only questions are excluded.");
  }
  const sample = info.provider_observations;
  if (sample?.attempts) {
    add(
      body,
      "p",
      "Recent model attempts on this server (" + sample.attempts + ") · " +
        sample.selected + " excerpts selected, " + sample.abstained +
        " abstentions, " + sample.paused + " provider pauses, " +
        sample.unavailable + " other failures. Includes retries and reviews. " +
        "Local answers are excluded. The output guard still checks each selection.",
    );
  }
  add(body, "p", "You can ask about annual leave, learning budgets, remote work and expense deadlines in Spanish or Hindi. Cited handbook text is in English.");
};
$("#browse").onclick = () => $("#library").click();
$("#library").onclick = () => {
  const body = modal("Knowledge library");
  if (!info.library) {
    add(
      body,
      "p",
      "The handbook is unavailable. Check the local server connection.",
    );
    return;
  }
  const tools = add(body, "div", "", "filters");
  const search = add(tools, "input");
  search.type = "search";
  search.placeholder = "Search articles…";
  search.setAttribute("aria-label", "Search articles");
  const department = add(tools, "select");
  department.setAttribute("aria-label", "Department");
  const items = info.library.map(({ title }) => title.split(" / "));
  for (const name of [
    "All departments",
    ...new Set(items.map(([label]) => label).sort()),
  ])
    add(department, "option", name);
  const list = add(body, "div", "", "results");
  function filter() {
    list.replaceChildren();
    for (const [label, title] of items) {
      if (department.selectedIndex && label !== department.value) continue;
      if (
        !(label + " " + title)
          .toLowerCase()
          .includes(search.value.toLowerCase().trim())
      )
        continue;
      const btn = add(list, "button", "", "article");
      const col = add(btn, "div");
      add(col, "span", label);
      add(col, "strong", title);
      btn.append(icon("go"));
      btn.onclick = () => {
        $("dialog").close();
        input.value = "Tell me about " + title;
        input.focus();
        update();
      };
    }
    if (!list.children.length)
      add(list, "p", "No matching articles. Try another title or department.");
  }
  search.oninput = filter;
  department.onchange = filter;
  filter();
  search.focus();
};
$("#saved").onclick = () => {
  const body = modal("Saved answers");
  if (!saved.size)
    add(
      body,
      "p",
      "Use the bookmark beside an answer to keep it here until this tab reloads.",
    );
  for (const item of saved) {
    const row = add(body, "div", "", "savedItem");
    add(row, "strong", item.q);
    add(row, "p", item.reply.answer);
    add(row, "span", item.reply.source.title);
    const remove = add(row, "button", "Remove");
    remove.onclick = () => {
      saved.delete(item);
      row.remove();
      if (current) select(current);
      update();
      if (!saved.size) $("dialog").close();
    };
  }
};
function traceOutcome(reply) {
  const t = reply.trace;
  if (t.pipeline === "context_policy") return "Stopped before answer generation by the context policy.";
  if (t.pipeline === "unverified_context") return "The model context could not be verified. No request was sent.";
  if (t.pipeline === "clarification_required") return "Clarification requested before retrieval. No model was contacted.";
  if (t.pipeline === "no_relevant_excerpt") return "The model found no supported answer in the retrieved articles.";
  if (reply.status === "no_evidence") {
    if (t.benefit_gap)
      return "No article confirmed the specific benefit. No model was contacted.";
    if (t.privacy_guidance === true)
      return "Privacy guidance only. No personal records were retrieved and no model was contacted.";
    return "No accessible handbook match. No model was contacted.";
  }
  if (reply.status === "withheld") return "No answer was released.";
  return "Answer released after verification.";
}

function addRequestCopy(cell, id) {
  if (!/^[a-f0-9]{32}$/.test(id)) return;
  const copy = add(cell, "button", "Copy request ID", "traceCopy");
  copy.type = "button";
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(id);
      copy.textContent = "Request ID copied";
    } catch {
      copy.textContent = "Select the ID above to copy it";
    }
  };
}

function select(thread) {
  current = thread;
  drawer(false);
  $("#history").replaceChildren();
  chat.replaceChildren();
  $("#welcome").hidden = $("#ideas").hidden = !!thread;
  document.body.classList.toggle("conversation", !!thread);
  if (!chats.length) {
    const box = add($("#history"), "div", "", "empty");
    box.append(icon("message"));
    add(box, "p", "Your chats will appear here.");
  }
  for (const entry of chats) {
    const btn = add(
      $("#history"),
      "button",
      entry.rows[0].q,
      entry === current ? "selected" : "",
    );
    const title = btn.textContent;
    btn.replaceChildren(icon("message"));
    add(btn, "span", title);
    btn.title = title;
    btn.onclick = () => select(entry);
  }
  for (const item of thread?.rows || []) {
    add(chat, "div", item.q, "question");
    const section = add(chat, "article");
    const title = add(section, "strong", "Northstar");
    const img = document.createElement("img");
    img.src = $(".brand img").src;
    img.alt = "";
    title.prepend(img);
    if (!item.reply) {
      add(section, "p", item.paused ? "OpenRouter is paused. Checking the protected local handbook…"
        : item.mode === "openrouter"
        ? "Waiting for the free OpenRouter model and checking its citation with RAGShield…"
        : "Checking the handbook and RAGShield…", "waiting");
      continue;
    }
    const r = item.reply;
    if (item.paused && r.mode === "local")
      add(section, "p", "Local handbook · OpenRouter was paused. This question stayed local.", "engineNote");
    if (r.fallback) add(section, "p", r.fallback, "engineNote");
    if (r.mode === "openrouter" && r.provider_attempts === 2 && r.status === "answered")
      add(section, "p", "OpenRouter answered on the second attempt. RAGShield checked the answer.", "engineNote");
    if (r.trace?.automatic_route && !r.fallback && r.mode === "local" && r.answer)
      add(section, "p", "Auto · Answered from the handbook without contacting OpenRouter.", "engineNote");
    if (r.topic) add(section, "p", "Following up on " + r.topic, "engineNote");
    if (r.answer && r.source) {
      const pin = add(title, "button", "", "pin");
      pin.append(icon("save"));
      function mark() {
        const yes = saved.has(item);
        pin.setAttribute("aria-pressed", String(yes));
        pin.title = yes ? "Remove bookmark" : "Save answer";
        pin.setAttribute("aria-label", pin.title);
        update();
      }
      pin.onclick = () => {
        if (saved.has(item)) saved.delete(item);
        else saved.add(item);
        mark();
      };
      mark();
    }
    add(
      section,
      "p",
      r.error ||
        r.answer ||
        (r.status === "no_evidence"
          ? r.guidance || "No matching article is available to you. Try a different handbook topic."
          : "This response was withheld by the protection policy."),
    );
    if (r.status === "no_evidence") {
      const browse = add(section, "button", "Browse knowledge library", "cite");
      browse.prepend(icon("book"));
      browse.onclick = () => $("#library").click();
    }
    if (r.source) {
      const cite = add(section, "div", r.source.title, "cite");
      cite.prepend(icon("book"));
      if (r.mode === "openrouter" && r.model)
        add(section, "p", "OpenRouter · " + r.model, "engineNote");
    }
    if (r.trace) {
      const trace = add(section, "details");
      trace.open = item.traceOpen === true;
      trace.ontoggle = () => { item.traceOpen = trace.open; };
      const summary = add(trace, "summary", "Defence trace · " + r.policy);
      summary.prepend(icon("shield"));
      const dl = add(trace, "dl");
      for (const [label, value] of Object.entries({
        "Request ID": r.trace.id,
        ...(r.trace.feedback_recorded
          ? { "RAGShield feedback": "Recorded · Find this request ID in Automatic feedback" }
          : {}),
        "Input screening": {allow: "Passed", block: "Blocked"}[r.trace.question],
        ...(r.trace.automatic_route ? {
          "Automatic route": {
            handbook_match: "Clear handbook match",
            local_only: "Local-only article",
            disabled: "No free model configured",
            model_selection: "Free model selection requested",
          }[r.trace.automatic_route],
        } : {}),
        Result: traceOutcome(r),
        Articles: r.trace.retrieved_ids.join(", ") || "None",
        Sanitizer: r.trace.sanitizer,
        ...(typeof r.trace.hierarchy_verified === "boolean" ? {
          "Instruction hierarchy": r.trace.hierarchy_verified
            ? "Verified in the prepared model context" : "Could not verify model context",
        } : {}),
        "Output guard": r.trace.output_guard,
        ...(r.trace.citation_range ? {
          "Source verified": r.trace.citation_range.first === r.trace.citation_range.last
            ? "Exact quote · Sentence " + r.trace.citation_range.first
            : "Exact quote · Sentences " + r.trace.citation_range.first + "–" + r.trace.citation_range.last,
        } : {}),
        ...(r.provider_attempts !== undefined
          ? { "OpenRouter attempts": String(r.provider_attempts) }
          : {}),
        ...(r.retry_reason && r.provider_attempts === 2 ? {
          "Retry reason": r.retry_reason === "slow"
            ? "First attempt took too long" : r.retry_reason === "incomplete"
            ? "First model reply was empty or incomplete" : "Temporary connection or service failure",
        } : {}),
        ...(r.provider_ms !== undefined ? { "Model wait": r.provider_ms + " ms" } : {}),
        ...(r.retry_after_s ? { "Model pause": r.retry_after_s + " seconds at request time" } : {}),
        "Answer engine": r.model,
        Elapsed: item.elapsed + " ms",
      })) {
        add(dl, "dt", label);
        const cell = add(dl, "dd", value || "Not run");
        if (label === "Request ID" && r.trace.feedback_recorded) addRequestCopy(cell, r.trace.id);
      }
    }
  }
  $("#scroll").scrollTop = thread ? $("#scroll").scrollHeight : 0;
}
async function ask(q) {
  if (pending || remoteBlocked() || !q.trim()) return;
  pending = true;
  input.value = "";
  update();
  const previous = current?.rows.at(-1)?.reply?.source?.id;
  const paused = mode.value === "auto" && providerNotice() > 0;
  const row = { q: q.trim(), mode: paused ? "local" : mode.value, paused };
  if (!current) {
    current = { rows: [] };
    chats.unshift(current);
    chats = chats.slice(0, 20);
  }
  const thread = current;
  thread.rows.push(row);
  select(thread);
  const start = performance.now();
  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...headers() },
      body: JSON.stringify({
        question: row.q,
        mode: row.mode,
        previous_source: previous,
        allow_local_fallback: false,
        allow_provider_retry: row.mode === "openrouter",
      }),
      signal: AbortSignal.timeout(52000),
    });
    const data = await res.json();
    if (res.ok && data.retry_after_s && chats.includes(thread))
      trackPause(data.retry_after_s);
    if (!res.ok && row.mode === "openrouter" && chats.includes(thread)) {
      const wait = Number(res.headers?.get("Retry-After"));
      if (wait > 0) trackPause(wait);
      if (current === thread && !input.value) input.value = row.q;
    }
    row.reply = res.ok
      ? data
      : { error: data.detail || "Request was refused." };
  } catch {
    row.reply = {
      error: "The service did not respond. No answer was released.",
    };
  }
  row.elapsed = Math.round(performance.now() - start);
  pending = false;
  if (current === thread) select(thread);
  update();
  if (row.reply.error) status();
}
function renderIdeas() {
  $("#topics").replaceChildren();
  for (const [key, title, q] of topics.slice(offset, offset + 4)) {
    const b = add($("#topics"), "button", "", key);
    const tile = add(b, "span", "", "tile");
    tile.append(icon(key));
    const text = add(b, "div");
    add(text, "strong", title);
    add(text, "span", q);
    b.append(icon("go"));
    b.onclick = () => ask(q);
  }
  update();
}
$("#shuffle").onclick = () => {
  offset = (offset + 4) % topics.length;
  renderIdeas();
};
renderIdeas();
$("#new").onclick = () => {
  input.value = "";
  select(null);
  input.focus();
  update();
};
input.oninput = update;
mode.onchange = async () => {
  if (mode.value !== "openrouter" || quotaCheck || pauseUntil > Date.now()) {
    update();
    return;
  }
  const check = quotaCheck = {};
  update();
  try {
    const res = await fetch("/api/openrouter/quota", {
      method: "POST", headers: { "Content-Type": "application/json", ...headers() },
      body: "{}", signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return;
    const snapshot = await res.json();
    if (quotaCheck !== check) return;
    info.free_quota = snapshot.free_quota;
    if (snapshot.interactive_provider?.retry_after_s)
      trackPause(snapshot.interactive_provider.retry_after_s);
  } catch {
    // The protected chat route independently checks the quota before sending.
  } finally {
    if (quotaCheck === check) quotaCheck = null;
    update();
  }
};
send.onclick = () => ask(input.value);
input.onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    ask(input.value);
  }
};
select(null);
if (direct) {
  document.querySelector("main").inert = true;
  $("#sidebar").inert = true;
  document.body.classList.add("direct");
}
status();
window.addEventListener("focus", status);

function loginDialog() {
  const body = modal("Employee sign in");
  const form = add(body, "form", "", "login");
  const name = add(form, "input");
  name.placeholder = "Employee username";
  name.autocomplete = "username";
  name.required = true;
  const pw = add(form, "input");
  pw.type = "password";
  pw.autocomplete = "current-password";
  pw.placeholder = "Password";
  pw.required = true;
  const submit = add(form, "button", "Sign in");
  const alert = add(form, "p");
  alert.setAttribute("role", "alert");
  form.onsubmit = async (e) => {
    e.preventDefault();
    submit.disabled = true;
    try {
      const response = await fetch("/api/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name.value.trim(), password: pw.value }),
      });
      pw.value = "";
      if (!response.ok) throw Error();
      const data = await response.json();
      clearPrivate();
      session = data.token;
      await status();
    } catch {
      alert.textContent = "Sign-in failed. Check your details and try again.";
    } finally {
      submit.disabled = false;
    }
  };
  name.focus();
}
$("#account").onclick = async () => {
  if (!session) {
    loginDialog();
    return;
  }
  const previous = headers();
  clearPrivate();
  await fetch("/api/logout", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...previous },
    body: "{}",
  }).catch(() => {});
  await status();
};
