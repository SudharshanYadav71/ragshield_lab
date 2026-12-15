const labels = {
  registered: "Host callback",
  local: "Local SDK · synthetic",
  sample: "Sample replay",
  replay: "Imported recording",
  promptfoo: "Promptfoo import",
  promptfoo_live: "Promptfoo run · synthetic SDK",
  openrouter: "OpenRouter · synthetic requests",
};
export const sourceLabel = (source) => labels[source] || "Unknown evidence";
export const compatible = (a, b) =>
  a.id !== b.id &&
  a.origin === b.origin &&
  a.settings.target === b.settings.target &&
  a.settings.model_version === b.settings.model_version;
export const scanLabel = (s) =>
  [
    s.id.slice(0, 8),
    sourceLabel(s.origin),
    s.settings.target,
    s.settings.model_version,
    s.settings.policy_version,
    s.settings.strategy,
  ].join(" · ");
