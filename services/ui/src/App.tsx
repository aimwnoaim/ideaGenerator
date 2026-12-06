import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ComparePanel } from "./ComparePanel";
import { DiscoverForm } from "./DiscoverForm";
import { DiscoveryResults } from "./DiscoveryResults";
import { HistoryPanel } from "./HistoryPanel";
import { LoginForm } from "./LoginForm";
import { MetricsDashboard } from "./MetricsDashboard";
import { ProfileForm } from "./ProfileForm";
import { ProgressPanel } from "./ProgressPanel";
import type { DiscoveryIdea, RunStatus, Verdict } from "./types";
import { VerdictCard } from "./VerdictCard";

type View = "validate" | "discover" | "history" | "compare" | "dashboard";

export function App() {
  const [apiBase, setApiBase] = useState("/api");
  const [token, setToken] = useState(() => localStorage.getItem("idea-token") ?? "");
  const [view, setView] = useState<View>("validate");
  const [idea, setIdea] = useState("");
  const [runId, setRunId] = useState("");
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [discovered, setDiscovered] = useState<DiscoveryIdea[]>([]);
  const [discoveryStatus, setDiscoveryStatus] = useState("");
  const [discovering, setDiscovering] = useState(false);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    fetch("/config.json").then(r => r.json()).then(c => { if (active) setApiBase(c.apiBaseUrl); }).catch(() => { if (active) setApiBase("/api"); });
    return () => { active = false; };
  }, []);
  const saveToken = (value: string) => { localStorage.setItem("idea-token", value); setToken(value); };
  const onVerdict = useCallback((value: unknown) => setVerdict(value as Verdict), []);
  const onRunStatus = useCallback((status: RunStatus) => {
    if (status.discovery) {
      setDiscovered(status.discovery.ideas);
      setDiscoveryStatus(status.discovery.status);
      setDiscovering(false);
    }
    if (status.status === "failed") setDiscovering(false);
    if (status.error) setError(status.error);
  }, []);
  const headers = { Authorization: `Bearer ${token}`, "Content-Type": "application/json" };

  async function startValidation(event: FormEvent) {
    event.preventDefault(); setError(""); setVerdict(null); setDiscovered([]); setBusy(true);
    try {
      const response = await fetch(`${apiBase}/validate`, { method: "POST", headers, body: JSON.stringify({ idea }) });
      const data = await response.json(); if (!response.ok) throw new Error(data.detail ?? "Could not start run");
      setRunId(data.run_id);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Request failed"); }
    finally { setBusy(false); }
  }

  async function challenge(claim: string, evidenceIds: string[], dimension: string) {
    const response = await fetch(`${apiBase}/ideas/${verdict?.idea_id}/challenge`, {
      method: "POST", headers, body: JSON.stringify({ claim, evidence_ids: evidenceIds, dimension }),
    });
    const data = await response.json(); if (!response.ok) throw new Error(data.detail ?? "Challenge failed");
    if (data.verdict) setVerdict(data.verdict as Verdict);
    return data.reason as string;
  }

  async function whatIf(change: string) {
    if (!verdict) return;
    const response = await fetch(`${apiBase}/ideas/${verdict.idea_id}/whatif`, { method: "POST", headers, body: JSON.stringify({ change }) });
    const data = await response.json(); if (!response.ok) throw new Error(data.detail ?? "What-if could not be applied");
    setVerdict(data as Verdict);
  }

  if (!token) return <main className="shell auth-shell"><header className="brand"><span className="brand-mark">i</span><span>idea / validator</span><span className="version">CS4032 · M1</span></header><LoginForm apiBase={apiBase} onLogin={saveToken} /></main>;

  return <main className="shell">
    <header className="brand"><span className="brand-mark">i</span><span>idea / validator</span>
      <nav aria-label="Main navigation">
        {(["validate", "discover", "history", "compare", "dashboard"] as View[]).map(item => <button key={item} className={view === item ? "nav-active" : ""} onClick={() => setView(item)}>{item[0].toUpperCase() + item.slice(1)}</button>)}
      </nav>
      <button className="link-button signout" onClick={() => { localStorage.removeItem("idea-token"); setToken(""); }}>Sign out</button>
    </header>
    <section className="welcome"><div className="eyebrow">IDEA VALIDATION STUDIO</div><h1>Make your next build <em>count.</em></h1><p>Bring an idea. We’ll gather evidence and show what supports it, what challenges it, and where the uncertainty remains.</p></section>
    <ProfileForm apiBase={apiBase} token={token} />
    {view === "validate" && <section className="idea-form">
      <div className="eyebrow">START WITH A QUESTION</div><h2>What are you thinking of building?</h2>
      <form onSubmit={startValidation}><label>Idea<textarea aria-label="Idea" value={idea} onChange={e => setIdea(e.target.value)} minLength={5} maxLength={10000} required placeholder="Describe the idea, who it helps, and the problem it solves…" /></label><div className="form-footer"><span>{idea.length}/10,000 characters</span><button className="primary" disabled={busy}>{busy ? "Starting…" : "Run validation ↗"}</button></div></form>
    </section>}
    {view === "discover" && <DiscoverForm apiBase={apiBase} token={token} onStart={id => { setRunId(id); setDiscovered([]); setDiscoveryStatus("running"); setDiscovering(true); setError(""); }} />}
    {view === "history" && <HistoryPanel apiBase={apiBase} token={token} onCompare={ids => { setCompareIds(ids); setView("compare"); }} />}
    {view === "dashboard" && <MetricsDashboard apiBase={apiBase} token={token} />}
    {view === "compare" && <>{compareIds.length === 2 ? <ComparePanel apiBase={apiBase} token={token} ideaIds={compareIds} /> : <HistoryPanel apiBase={apiBase} token={token} onCompare={setCompareIds} />}{compareIds.length === 2 && <button className="secondary" onClick={() => setView("history")}>Choose different ideas</button>}</>}
    {error && <p role="alert" className="error">{error}</p>}
    {runId && <div className="results-grid"><ProgressPanel apiBase={apiBase} runId={runId} token={token} onVerdict={onVerdict} onRunStatus={onRunStatus} />
      {view === "discover" ? <DiscoveryResults ideas={discovered} status={discovering ? "running" : discoveryStatus} onChallenge={challenge} onWhatIf={whatIf} /> : <VerdictCard verdict={verdict} onChallenge={challenge} onWhatIf={whatIf} />}
    </div>}
    <footer className="page-footer">A project guide, not a promise of success. Every score should lead back to evidence.</footer>
  </main>;
}
