import { useEffect, useState } from "react";
import type { ProgressEvent, RunStatus } from "./types";

type Props = { apiBase: string; runId: string; token: string; onVerdict?: (verdict: unknown) => void; onRunStatus?: (status: RunStatus) => void };

export function ProgressPanel({ apiBase, runId, token, onVerdict, onRunStatus }: Props) {
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [state, setState] = useState("Connecting to agents");
  useEffect(() => {
    const controller = new AbortController();
    async function follow() {
      try {
        const response = await fetch(`${apiBase}/runs/${runId}/events`, {
          headers: { Authorization: `Bearer ${token}` }, signal: controller.signal,
        });
        if (!response.ok || !response.body) throw new Error("Progress stream unavailable");
        const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = "";
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split("\n\n"); buffer = frames.pop() ?? "";
          for (const frame of frames) {
            const line = frame.split("\n").find(item => item.startsWith("data: "));
            if (!line || frame.includes("event: end")) continue;
            const event = JSON.parse(line.slice(6)) as ProgressEvent;
            setEvents(current => [...current, event]);
            if (event.kind === "run_complete") {
              setState("Run complete");
              for (let attempt = 0; attempt < 40; attempt += 1) {
                const response = await fetch(`${apiBase}/runs/${runId}`, { headers: { Authorization: `Bearer ${token}` } });
                const run = await response.json() as RunStatus;
                if (run.status !== "running") { if (run.result) onVerdict?.(run.result); onRunStatus?.(run); break; }
                await new Promise(resolve => setTimeout(resolve, 250));
              }
            } else if (event.kind === "run_error") {
              setState("Run failed");
              const response = await fetch(`${apiBase}/runs/${runId}`, { headers: { Authorization: `Bearer ${token}` } });
              onRunStatus?.(await response.json() as RunStatus);
            }
            else setState(`Working · ${event.agent}`);
          }
        }
      } catch (error) { if (!controller.signal.aborted) setState(error instanceof Error ? error.message : "Stream ended"); }
    }
    void follow(); return () => controller.abort();
  }, [apiBase, runId, token, onVerdict, onRunStatus]);
  const spend = events.reduce((total, item) => total + item.spend_usd, 0);
  return <section className="progress-panel" aria-label="Live progress">
    <div className="section-heading"><div><div className="eyebrow">LIVE RUN · {runId}</div><h2>Agents at work</h2></div><span className="live-pill">{state}</span></div>
    <div className="progress-list" role="log" aria-live="polite">
      {events.length === 0 ? <p className="muted">Waiting for the first event…</p> : events.map((item, index) =>
        <article className="progress-event" key={`${item.run_id}-${index}`}>
          <span className="event-icon">{item.kind === "tool_call" ? "↗" : item.kind === "run_complete" ? "✓" : "✳"}</span>
          <div><strong>{item.agent.replaceAll("_", " ")}</strong><p>{item.message}{item.tool ? <span className="tool"> · {item.tool}</span> : null}</p></div>
          <span className="spend">${item.spend_usd.toFixed(3)}</span>
        </article>)}
    </div>
    <footer className="spend-footer"><span>Live spend</span><strong>${spend.toFixed(3)}</strong></footer>
  </section>;
}
