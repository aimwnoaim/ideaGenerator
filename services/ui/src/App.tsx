import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { LoginForm } from "./LoginForm";
import { ProfileForm } from "./ProfileForm";
import { ProgressPanel } from "./ProgressPanel";
import type { Verdict } from "./types";
import { VerdictCard } from "./VerdictCard";

export function App() {
  const [apiBase, setApiBase] = useState("/api");
  const [token, setToken] = useState(() => localStorage.getItem("idea-token") ?? "");
  const [idea, setIdea] = useState("");
  const [runId, setRunId] = useState("");
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { fetch("/config.json").then(r => r.json()).then(c => setApiBase(c.apiBaseUrl)).catch(() => setApiBase("/api")); }, []);
  const saveToken = (value: string) => { localStorage.setItem("idea-token", value); setToken(value); };
  const onVerdict = useCallback((value: unknown) => setVerdict(value as Verdict), []);

  async function startValidation(event: FormEvent) {
    event.preventDefault(); setError(""); setVerdict(null);
    try {
      const response = await fetch(`${apiBase}/validate`, { method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ idea }) });
      const data = await response.json(); if (!response.ok) throw new Error(data.detail ?? "Could not start run");
      setRunId(data.run_id);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Request failed"); }
  }

  if (!token) return <main className="shell auth-shell"><header className="brand"><span className="brand-mark">i</span><span>idea / validator</span><span className="version">CS4032 · M1</span></header><LoginForm apiBase={apiBase} onLogin={saveToken} /></main>;

  return <main className="shell">
    <header className="brand"><span className="brand-mark">i</span><span>idea / validator</span><nav><button className="nav-active">Validate</button><button disabled title="Phase 1 history placeholder">History</button><button disabled title="Phase 1 compare placeholder">Compare</button></nav><button className="link-button signout" onClick={() => { localStorage.removeItem("idea-token"); setToken(""); }}>Sign out</button></header>
    <section className="welcome"><div className="eyebrow">IDEA VALIDATION STUDIO</div><h1>Make your next build <em>count.</em></h1><p>Bring an idea. We’ll gather evidence and show what supports it, what challenges it, and where the uncertainty remains.</p></section>
    <ProfileForm apiBase={apiBase} token={token} />
    <section className="idea-form">
      <div className="eyebrow">START WITH A QUESTION</div><h2>What are you thinking of building?</h2>
      <form onSubmit={startValidation}><textarea value={idea} onChange={e => setIdea(e.target.value)} minLength={5} maxLength={10000} required placeholder="Describe the idea, who it helps, and the problem it solves…" /><div className="form-footer"><span>{idea.length}/10,000 characters</span><button className="primary">Run validation <span aria-hidden="true">↗</span></button></div></form>
      {error && <p role="alert" className="error">{error}</p>}
    </section>
    {runId && <div className="results-grid"><ProgressPanel apiBase={apiBase} runId={runId} token={token} onVerdict={onVerdict} />
      <VerdictCard verdict={verdict} />
    </div>}
    <footer className="page-footer">A project guide, not a promise of success. Every score should lead back to evidence.</footer>
  </main>;
}
