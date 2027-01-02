import React, { useEffect, useRef, useState } from "react";
import {
  LayoutDashboard,
  Plug,
  Shield,
  SlidersHorizontal,
  ScanLine,
  Blocks,
  TriangleAlert,
  BrainCircuit,
  BookOpenCheck,
  ChartColumn,
  FlaskConical,
  FileChartColumn,
  FileText,
  History,
  Settings,
  RefreshCw,
  Plus,
  Menu,
  PanelLeft,
  Search,
  ChevronRight,
  Server,
  X,
  CornerDownLeft,
  ShieldCheck,
  Layers,
} from "lucide-react";
import { sourceLabel } from "./evidence";

const navigation = [
  ["Overview", LayoutDashboard, "Workspace"],
  ["Chatbot Integrations", Plug],
  ["Live Defence", Shield, "Protection"],
  ["Defence Policies", SlidersHorizontal],
  ["Red-Team Scans", ScanLine, "Assessment"],
  ["Plugins & Strategies", Blocks],
  ["Findings", TriangleAlert],
  ["Defence Intelligence", BrainCircuit, "Intelligence"],
  ["Analytics & Metrics", ChartColumn],
  ["Experiments", FlaskConical],
  ["Independent Results", FileChartColumn],
  ["Reports", FileText, "Management"],
  ["Audit Logs", History],
  ["Settings", Settings],
  ["Research Validation", BookOpenCheck, "Research"],
];
export const pages = navigation.map(([name]) => name);
export const link = (i) =>
  "#/" + pages[i].toLowerCase().replaceAll(" ", "-").replace("&-", "");
export const route = () =>
  ["", "#/feedback-centre", "#/automatic-feedback"].includes(location.hash)
    ? 7
    : Math.max(
        0,
        pages.findIndex((_, i) => link(i) === location.hash),
      );

export function Brand() {
  return (
    <div className="brand">
      <svg width="33" height="37" viewBox="0 0 36 40" aria-hidden="true">
        <defs>
          <linearGradient id="crest" x1="0" y1="0" x2=".68" y2="1">
            <stop stopColor="#b9beff" />
            <stop offset=".55" stopColor="#8883ff" />
            <stop offset="1" stopColor="#5850ef" />
          </linearGradient>
        </defs>
        <path
          d="M18 1 34 7v11c0 8.5-5.8 15.5-16 21C7.8 33.5 2 26.5 2 18V7Z"
          fill="url(#crest)"
        />
        <path
          d="M18 6 30 10.5V18c0 6.8-4.2 12-12 16.4C10.2 30 6 24.8 6 18v-7.5Z"
          fill="#11142b"
        />
        <path
          d="m10 14 8-3 8 3-8 3.4zM10 17l8 3.4 8-3.4v3.5l-8 3.4-8-3.4zM12 24l6 2.6 6-2.6-6 6z"
          fill="#a3a6ff"
        />
      </svg>
      <span>RAGShield</span>
    </div>
  );
}

function Jump({ scans, choose, close }) {
  const ref = useRef(null);
  const [query, search] = useState("");
  const [index, highlight] = useState(0);
  const match = (value) =>
    value.toLowerCase().includes(query.trim().toLowerCase());
  const list = [
    ...navigation.map(([title, Icon], i) => ({
      title,
      Icon,
      url: link(i),
      detail: "Page",
    })),
    {
      title: "Automatic feedback",
      Icon: BrainCircuit,
      url: "#/automatic-feedback",
      detail: "Page",
    },
    ...scans.map((s) => ({
      title: s.settings.target + " · " + s.id.slice(0, 8),
      url: link(6),
      Icon: ScanLine,
      detail: sourceLabel(s.origin) + " · " + s.settings.policy_version,
      scan: s.id,
    })),
  ].filter((r) => match([r.title, r.detail, r.scan].join(" ")));
  const visit = (item) => {
    if (!item) return;
    if (item.scan) choose(item.scan);
    location.hash = item.url;
    close();
  };
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  useEffect(() => {
    ref.current
      .querySelector(".highlight")
      ?.scrollIntoView({ block: "nearest" });
  }, [index, query]);
  return (
    <dialog
      ref={ref}
      aria-label="Workspace search"
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="jumpInput">
        <Search size={19} />
        <input
          autoFocus
          role="combobox"
          aria-expanded="true"
          aria-controls="workspace-results"
          aria-autocomplete="list"
          aria-activedescendant={list[index] ? "result-" + index : undefined}
          aria-label="Search pages and scans"
          placeholder="Search pages and scans…"
          value={query}
          onChange={(e) => {
            search(e.target.value);
            highlight(0);
          }}
          onKeyDown={(e) => {
            if (e.nativeEvent.isComposing) return;
            if (e.key === "Enter") visit(list[index]);
            if (["ArrowDown", "ArrowUp"].includes(e.key) && list.length) {
              e.preventDefault();
              highlight(
                (index + (e.key === "ArrowDown" ? 1 : -1) + list.length) %
                  list.length,
              );
            }
          }}
        />
        <button className="iconBtn" aria-label="Close search" onClick={close}>
          <X size={18} />
        </button>
      </div>
      <div
        className="jumpList"
        id="workspace-results"
        role="listbox"
        aria-label="Search results"
      >
        {list.map(({ title, detail, Icon, url, scan }, i) => (
          <button
            role="option"
            id={"result-" + i}
            tabIndex={-1}
            aria-selected={i === index}
            className={i === index ? "highlight" : ""}
            key={scan || url}
            onClick={() => visit(list[i])}
          >
            <Icon size={17} />
            <span>{title}</span>
            <em>{detail}</em>
            {i === index && <CornerDownLeft size={14} />}
          </button>
        ))}
      </div>
      {!list.length && <p role="status">No matching pages or scans.</p>}
    </dialog>
  );
}

export default function Console({
  page,
  open,
  toggle,
  refresh,
  write,
  preview,
  busy,
  data,
  choose,
  children,
}) {
  const [compact, collapse] = useState(false);
  const [searching, search] = useState(false);
  const menu = useRef(null);
  const sidebar = useRef(null);
  useEffect(() => {
    if (!open) return;
    const trigger = menu.current;
    const wide = window.matchMedia("(min-width: 901px)");
    const close = () => toggle(false);
    wide.addEventListener("change", close);
    sidebar.current.querySelector('[aria-current="page"]')?.focus();
    return () => {
      wide.removeEventListener("change", close);
      trigger.focus({ preventScroll: true });
    };
  }, [open, toggle]);
  const label = data.role === "admin" ? "Administrator" : data.role;
  const currentGroup = navigation
    .slice(0, page + 1)
    .reverse()
    .find((entry) => entry[2])[2];
  useEffect(() => {
    function keys(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        search((x) => !x);
      }
      if (e.key === "Escape") toggle(false);
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, [toggle]);
  useEffect(() => {
    document.title = pages[page] + " · RAGShield";
    document.documentElement.scrollTop = 0;
  }, [page]);
  return (
    <div className={compact ? "console compact" : "console"}>
      {open && (
        <button
          aria-label="Close menu"
          className="scrim"
          onClick={() => toggle(false)}
        />
      )}
      <aside
        ref={sidebar}
        id="navigation"
        className={open ? "open" : ""}
        aria-label="Main navigation"
      >
        <Brand />
        <nav>
          {navigation.map(([name, Icon, group], i) => (
            <React.Fragment key={name}>
              {group && <small>{group}</small>}
              <a
                aria-current={i === page ? "page" : undefined}
                className={i === page ? "active" : ""}
                aria-label={name}
                title={name}
                href={link(i)}
                onClick={() => toggle(false)}
              >
                <Icon size={17} />
                <span>{name}</span>
              </a>
            </React.Fragment>
          ))}
        </nav>
        <div
          className="workspaceInfo"
          title={"REST policy " + data.policy.version}
        >
          <Layers size={18} />
          <div>
            Active policy<span>{data.policy.version}</span>
          </div>
          <ShieldCheck size={16} />
        </div>
      </aside>
      <main inert={open}>
        <header>
          <button
            ref={menu}
            className="menu iconBtn"
            aria-expanded={open}
            aria-controls="navigation"
            aria-label="Menu"
            onClick={() => toggle(!open)}
          >
            <Menu size={20} />
          </button>
          <button
            className="sidebarToggle iconBtn"
            aria-label={compact ? "Expand sidebar" : "Collapse sidebar"}
            onClick={() => collapse(!compact)}
          >
            <PanelLeft size={18} />
          </button>
          <div className="mobileBrand">
            <ShieldCheck size={17} />
            RAGShield
          </div>
          <div className="crumb">
            <span>{currentGroup}</span>
            <ChevronRight size={14} />
            {pages[page]}
          </div>
          <button
            className="jumpTrigger"
            aria-label="Search workspace"
            onClick={() => search(true)}
          >
            <Search size={15} />
            <span>Search workspace</span>
            <kbd>Ctrl K</kbd>
          </button>
          <span className="environment">
            <Server size={14} />
            {preview ? "Local demo" : "Workspace"}
          </span>
          <button
            className="iconBtn refresh"
            title="Refresh dashboard"
            aria-label="Refresh"
            disabled={busy}
            onClick={refresh}
          >
            <RefreshCw size={16} />
          </button>
          <a className="identity" href={link(13)} title="Workspace settings">
            <span>{label.slice(0, 2).toUpperCase()}</span>
            <em>{label}</em>
          </a>
        </header>
        <div className="body">
          <div className="title">
            <h1>{pages[page]}</h1>
            {write && [0, 6, 7, 8, 9].includes(page) && (
              <a className="primary" href={link(4)}>
                <Plus size={17} />
                New scan
              </a>
            )}
          </div>
          {children}
        </div>
      </main>
      {searching && (
        <Jump
          scans={data.scans}
          choose={(id) => {
            choose(id);
            toggle(false);
          }}
          close={() => search(false)}
        />
      )}
    </div>
  );
}
