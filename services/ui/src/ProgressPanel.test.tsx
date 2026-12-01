import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProgressPanel } from "./ProgressPanel";

describe("ProgressPanel", () => {
  it("renders streamed agent, tool and spend events", async () => {
    const event = { run_id: "run-1", agent: "knowledge_base", kind: "tool_call",
      message: "Retrieved 3 evidence items", tool: "hybrid_search", spend_usd: 0, ts: new Date().toISOString() };
    const frame = `data: ${JSON.stringify(event)}\n\n`;
    const reader = { read: vi.fn().mockResolvedValueOnce({ value: new TextEncoder().encode(frame), done: false })
      .mockResolvedValueOnce({ value: undefined, done: true }) };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, body: { getReader: () => reader } }));
    render(<ProgressPanel apiBase="/api" runId="run-1" token="token" />);
    await waitFor(() => expect(screen.getByText("Retrieved 3 evidence items")).toBeInTheDocument());
    expect(screen.getByText("knowledge base")).toBeInTheDocument();
    expect(screen.getByText("hybrid_search", { exact: false })).toBeInTheDocument();
    vi.unstubAllGlobals();
  });
});
