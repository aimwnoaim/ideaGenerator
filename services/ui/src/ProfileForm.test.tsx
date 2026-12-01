import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProfileForm } from "./ProfileForm";

describe("ProfileForm", () => {
  it("loads defaults and saves the student's project constraints", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ status: 404, ok: false })
      .mockResolvedValueOnce({ ok: true, json: async () => ({ profile_version: 1 }) });
    vi.stubGlobal("fetch", fetchMock);
    render(<ProfileForm apiBase="/api" token="token" />);
    await screen.findByText("Save your starting profile.");
    fireEvent.change(screen.getByLabelText("Hours per week"), { target: { value: "14" } });
    fireEvent.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("version 1"));
    expect(JSON.parse(fetchMock.mock.calls[1][1].body as string).hours_per_week).toBe(14);
    vi.unstubAllGlobals();
  });
});
