import { useState } from "react";
import type { FormEvent } from "react";

type Props = { apiBase: string; token: string; onStart: (runId: string) => void };

export function DiscoverForm({ apiBase, token, onStart }: Props) {
  const [niche, setNiche] = useState("");
  const [limit, setLimit] = useState(5);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault(); setError(""); setBusy(true);
    try {
      const response = await fetch(`${apiBase}/discover`, { method: "POST",
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
        body: JSON.stringify({ niche: niche || null, limit }) });
      const value = await response.json();
      if (!response.ok) throw new Error(value.detail ?? "Could not start discovery");
      onStart(value.run_id);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Discovery failed"); }
    finally { setBusy(false); }
  }
  return <section className="idea-form" aria-label="Discover ideas">
    <div className="eyebrow">EVIDENCE-LED EXPLORATION</div><h2>Find ideas that fit your profile</h2>
    <form onSubmit={submit}>
      <label>Optional niche<input aria-label="Niche" value={niche} onChange={e => setNiche(e.target.value)} maxLength={120} placeholder="Leave blank to rank all available niches" /></label>
      <label>Ideas to return<input aria-label="Ideas to return" type="number" min={1} max={10} value={limit} onChange={e => setLimit(Number(e.target.value))} /></label>
      <div className="form-footer"><span>Ranked by evidence and fit with your saved profile</span><button className="primary" disabled={busy}>{busy ? "Starting…" : "Discover ideas"}</button></div>
    </form>
    {error && <p role="alert" className="error">{error}</p>}
  </section>;
}
