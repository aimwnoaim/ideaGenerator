import { useEffect, useState } from "react";

type Metric = { name: string; labels: Record<string, string>; value: number };
type Props = { apiBase: string; token: string };

function parseMetrics(text: string): Metric[] {
  return text.split(/\r?\n/).flatMap(line => {
    const match = line.match(/^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+([-+\deE.]+)/);
    if (!match) return [];
    const labels: Record<string, string> = {};
    for (const part of (match[2] ?? "").matchAll(/([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"])*)"/g)) {
      labels[part[1]] = part[2].replaceAll('\\"', '"').replaceAll('\\\\', '\\');
    }
    const value = Number(match[3]);
    return Number.isFinite(value) ? [{ name: match[1], labels, value }] : [];
  });
}

export function MetricsDashboard({ apiBase, token }: Props) {
  const [metrics, setMetrics] = useState<Metric[]>([]);
  const [state, setState] = useState("Loading metrics…");
  useEffect(() => {
    let active = true;
    fetch(`${apiBase}/metrics`, { headers: { Authorization: `Bearer ${token}` } })
      .then(async response => {
        if (!response.ok) throw new Error("Metrics are unavailable");
        const parsed = parseMetrics(await response.text());
        if (active) { setMetrics(parsed); setState(parsed.length ? "Live service metrics" : "No metrics available yet"); }
      })
      .catch(reason => { if (active) setState(reason instanceof Error ? reason.message : "Metrics are offline"); });
    return () => { active = false; };
  }, [apiBase, token]);

  const value = (name: string) => metrics.find(metric => metric.name === name)?.value;
  const format = (number: number | undefined, suffix = "") => number === undefined ? "—" : `${number.toFixed(2)}${suffix}`;
  const agents = metrics.filter(metric => metric.name === "idea_agent_latency_ms" && metric.labels.quantile === "0.95");
  return <section className="profile-form" aria-label="AgentOps dashboard">
    <div className="eyebrow">M13 · AGENTIC OPERATIONS</div><h2>System metrics</h2>
    <p role="status" aria-live="polite">{state}</p>
    <div className="dimension-list">
      <article><strong>Cost per verdict</strong><span>{format(value("idea_cost_per_verdict_usd"), " USD")}</span></article>
      <article><strong>Cache hit rate</strong><span>{format(value("idea_cache_hit_ratio") === undefined ? undefined : value("idea_cache_hit_ratio")! * 100, "%")}</span></article>
      <article><strong>Model fallbacks</strong><span>{format(value("idea_model_fallbacks_total"))}</span></article>
      <article><strong>Approvals</strong><span>{format(value("idea_approvals_total"))}</span></article>
      <article><strong>Blocked injections</strong><span>{format(value("critic_blocked_injections_total"))}</span></article>
    </div>
    <h3>Agent p95 latency</h3>
    {agents.length ? <ul>{agents.map(metric => <li key={metric.labels.agent}><strong>{metric.labels.agent}</strong>: {format(metric.value, " ms")}</li>)}</ul> : <p className="muted">No agent latency samples yet.</p>}
  </section>;
}
