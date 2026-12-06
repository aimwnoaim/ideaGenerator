import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { HistoryPanel } from "./HistoryPanel";

const savedIdea = { idea_id: "idea_1", title: "Campus planner", current_version: 1, verdict: { verdict: "GO", score: 78 } };

describe("HistoryPanel", () => {
  it("loads saved ideas, exposes their versions, and selects two for comparison", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: async () => ({ ideas: [savedIdea, { ...savedIdea, idea_id: "idea_2", title: "Study planner" }] }) })
      .mockResolvedValueOnce({ ok: true, json: async () => ({ versions: [{ version: 1, text: "Initial idea", run_id: "run_1", verdict: { verdict: "GO", score: 78 } }] }) });
    vi.stubGlobal("fetch", fetchMock);
    const onCompare = vi.fn();
    render(<HistoryPanel apiBase="/api" token="token" onCompare={onCompare} />);
    await screen.findByText("Campus planner");
    fireEvent.click(screen.getAllByRole("button", { name: "View versions" })[0]);
    expect(await screen.findByText("Initial idea")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Select Campus planner for comparison"));
    fireEvent.click(screen.getByLabelText("Select Study planner for comparison"));
    fireEvent.click(screen.getByRole("button", { name: "Compare selected" }));
    await waitFor(() => expect(onCompare).toHaveBeenCalledWith(["idea_1", "idea_2"]));
    vi.unstubAllGlobals();
  });
});
