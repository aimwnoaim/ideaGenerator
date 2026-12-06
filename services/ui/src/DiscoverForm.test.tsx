import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DiscoverForm } from "./DiscoverForm";

describe("DiscoverForm", () => {
  it("starts a profile-aware discovery run", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ run_id: "run_discover1" }) });
    vi.stubGlobal("fetch", fetchMock);
    const onStart = vi.fn();
    render(<DiscoverForm apiBase="/api" token="token" onStart={onStart} />);
    fireEvent.change(screen.getByLabelText("Niche"), { target: { value: "education" } });
    fireEvent.click(screen.getByRole("button", { name: "Discover ideas" }));
    await waitFor(() => expect(onStart).toHaveBeenCalledWith("run_discover1"));
    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toEqual({ niche: "education", limit: 5 });
    vi.unstubAllGlobals();
  });
});
