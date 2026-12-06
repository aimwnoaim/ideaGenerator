import { useEffect, useState } from "react";
import type { IdeaSummary, IdeaVersion } from "./types";

type Props = { apiBase: string; token: string; onCompare: (ids: string[]) => void };

export function HistoryPanel({ apiBase, token, onCompare }: Props) {
  const [ideas, setIdeas] = useState<IdeaSummary[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [versions, setVersions] = useState<Record<string, IdeaVersion[]>>({});
  const [message, setMessage] = useState("Loading history…");
  const headers = { Authorization: `Bearer ${token}` };
  useEffect(() => {
    let active = true;
    fetch(`${apiBase}/ideas`, { headers }).then(async response => {
      if (!response.ok) throw new Error("History could not be loaded");
      const value = await response.json(); if (active) { setIdeas(value.ideas); setMessage(""); }
    }).catch(reason => { if (active) setMessage(reason instanceof Error ? reason.message : "History unavailable"); });
    return () => { active = false; };
  }, [apiBase, token]);
  async function showVersions(id: string) {
    if (versions[id]) { setVersions(current => { const next = { ...current }; delete next[id]; return next; }); return; }
    try {
      const response = await fetch(`${apiBase}/ideas/${id}/versions`, { headers });
      if (!response.ok) throw new Error("Versions could not be loaded");
      const value = await response.json(); setVersions(current => ({ ...current, [id]: value.versions }));
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : "Versions unavailable"); }
  }
  function toggle(id: string) {
    setSelected(current => current.includes(id) ? current.filter(item => item !== id) : current.length < 2 ? [...current, id] : current);
  }
  return <section className="profile-form" aria-label="Idea history">
    <div className="section-heading"><div><div className="eyebrow">SAVED RUNS</div><h2>Idea history</h2></div>
      <button className="secondary" disabled={selected.length !== 2} onClick={() => onCompare(selected)}>Compare selected</button></div>
    {ideas.length === 0 ? <p className="muted" role="status">{message || "No completed ideas yet. Validate an idea or run Discover first."}</p> : ideas.map(item => <article className="history-item" key={item.idea_id}>
      <label className="history-select"><input type="checkbox" checked={selected.includes(item.idea_id)} onChange={() => toggle(item.idea_id)} aria-label={`Select ${item.title} for comparison`} />
        <span><strong>{item.title}</strong><small>Version {item.current_version} · {item.verdict.verdict} · {item.verdict.score.toFixed(1)}/100</small></span></label>
      <button className="link-button" onClick={() => void showVersions(item.idea_id)}>{versions[item.idea_id] ? "Hide versions" : "View versions"}</button>
      {versions[item.idea_id]?.map(version => <div className="version-row" key={version.version}><strong>v{version.version}</strong><span>{version.verdict.verdict} · {version.verdict.score.toFixed(1)}</span><span>{version.text}</span></div>)}
    </article>)}
    {message && ideas.length > 0 && <p role="status" className="muted">{message}</p>}
  </section>;
}
