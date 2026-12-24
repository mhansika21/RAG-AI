// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ChatWorkspace from "./ChatWorkspace";
import VoiceRecorder from "./VoiceRecorder";

const user = { id: 1, full_name: "Test User", email: "test@example.com", session_id: 1 };
const chat = { id: 3, title: "Notes", updated_at: "2026-01-01T12:00:00" };
const saved = { id: 7, query: "Original question", answer: "**Answer**\n\n| A | B |\n|---|---|\n| 1 | 2 |", timestamp: "2026-01-01T12:00:00" };

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: vi.fn().mockResolvedValue(undefined) } });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("message controls", () => {
  async function open() {
    const api = vi.fn(async (path, options) => {
      if (path === "/chats/user/1") return { chats: [chat] };
      if (path === "/chats/3") return { chat, messages: [saved] };
      if (path === "/queries/7/edit") return { query_id: 7, answer: "Updated answer", sources: [] };
      if (path === "/queries/7/regenerate") return { query_id: 7, answer: "Regenerated answer", sources: [] };
      throw new Error("Unexpected request");
    });
    render(<ChatWorkspace user={user} docs={[]} refresh={vi.fn()} fetchJson={api} apiUrl={x => x} page="qa" setPage={vi.fn()} />);
    await userEvent.click(await screen.findByRole("button", { name: "Notes" }));
    return api;
  }
  it("copies complete Markdown and confirms", async () => {
    await open();
    await userEvent.click(await screen.findByTitle("Copy response"));
    expect(navigator.clipboard.writeText).toHaveBeenCalledWith(saved.answer);
    expect(screen.getByTitle("Copied!")).toBeTruthy();
  });
  it("cancels without saving and saves edits in place", async () => {
    const api = await open();
    await userEvent.click(await screen.findByTitle("Edit message"));
    const field = screen.getByLabelText("Edit your message");
    expect(field.value).toBe(saved.query);
    await userEvent.clear(field);
    await userEvent.type(field, "Changed question");
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByText(saved.query)).toBeTruthy();
    expect(api.mock.calls.some(([path]) => path.includes("/edit"))).toBe(false);
    await userEvent.click(screen.getByTitle("Edit message"));
    await userEvent.clear(screen.getByLabelText("Edit your message"));
    await userEvent.type(screen.getByLabelText("Edit your message"), "Changed question");
    await userEvent.click(screen.getByRole("button", { name: "Save & regenerate" }));
    expect(await screen.findByText("Updated answer")).toBeTruthy();
    expect(screen.getByText("Changed question")).toBeTruthy();
    expect(api).toHaveBeenCalledWith("/queries/7/edit", expect.objectContaining({ method: "POST" }));
    expect(screen.queryByText(saved.query)).toBeNull();
  });
  it("regenerates the saved response", async () => {
    const api = await open();
    await userEvent.click(await screen.findByTitle("Regenerate response"));
    expect(await screen.findByText("Regenerated answer")).toBeTruthy();
    expect(api).toHaveBeenCalledWith("/queries/7/regenerate", expect.objectContaining({ method: "POST" }));
  });
});

describe("voice controls", () => {
  it("releases the microphone and audio context on stop", async () => {
    const stop = vi.fn(), close = vi.fn().mockResolvedValue(undefined), disconnect = vi.fn();
    const track = { stop };
    const stream = { getTracks: () => [track], getAudioTracks: () => [track] };
    Object.defineProperty(navigator, "mediaDevices", { configurable: true, value: { getUserMedia: vi.fn().mockResolvedValue(stream) } });
    const analyser = { frequencyBinCount: 512, getByteFrequencyData: vi.fn() };
    vi.stubGlobal("AudioContext", class {
      state = "running";
      createAnalyser() { return analyser; }
      createMediaStreamSource() { return { connect: vi.fn(), disconnect }; }
      resume() { return Promise.resolve(); }
      close() { return close(); }
    });
    vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
    vi.stubGlobal("requestAnimationFrame", vi.fn(() => 1));
    vi.stubGlobal("cancelAnimationFrame", vi.fn());
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({ setTransform: vi.fn() });
    render(<VoiceRecorder onError={vi.fn()} onTranscript={vi.fn()} />);
    await userEvent.click(screen.getByLabelText("Start microphone"));
    await screen.findByText("Listening...");
    await userEvent.click(screen.getByRole("button", { name: "Stop recording" }));
    await waitFor(() => expect(stop).toHaveBeenCalled());
    expect(close).toHaveBeenCalled();
    expect(disconnect).toHaveBeenCalled();
    expect(screen.queryByRole("img", { name: "Live microphone audio levels" })).toBeNull();
    expect(screen.queryByText("Listening...")).toBeNull();
    vi.unstubAllGlobals();
  });
});
