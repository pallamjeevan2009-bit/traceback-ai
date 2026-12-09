import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AxiosError, AxiosHeaders } from "axios";
import { ShieldCheck } from "lucide-react";
import { ModalShell } from "../components/ModalShell";
import { MobileBottomNav } from "../components/MobileBottomNav";
import { AlertBanner, EmptyState, KpiCard, StatusBadge } from "../components/UiPrimitives";
import { AuthProvider } from "../context/AuthContext";
import { getErrorMessage } from "../utils/errors";

describe("getErrorMessage", () => {
  it("extracts detail from AxiosError responses", () => {
    const err = new AxiosError(
      "Request failed",
      "400",
      undefined,
      undefined,
      {
        data: { detail: "Invalid verification token." },
        status: 400,
        statusText: "Bad Request",
        headers: {},
        config: { headers: new AxiosHeaders() },
      }
    );
    expect(getErrorMessage(err)).toBe("Invalid verification token.");
  });

  it("falls back safely for unknown errors", () => {
    expect(getErrorMessage({ unexpected: true }, "Custom fallback")).toBe("Custom fallback");
  });
});

describe("UiPrimitives", () => {
  it("renders KpiCard, StatusBadge, EmptyState, and AlertBanner with accessible roles", () => {
    render(
      <div>
        <KpiCard label="Recovered Items" value={12} icon={ShieldCheck} />
        <StatusBadge label="Very High Match" tone="emerald" />
        <EmptyState message="Nothing found yet." />
        <AlertBanner message="Something failed" variant="error" />
      </div>
    );

    expect(screen.getByText("Recovered Items")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("Very High Match")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Nothing found yet.");
    expect(screen.getByRole("alert")).toHaveTextContent("Something failed");
  });
});

describe("ModalShell accessibility & focus trap", () => {
  it("renders dialog attributes, closes on Escape, and traps Tab navigation", () => {
    const onClose = vi.fn();
    render(
      <ModalShell titleId="test-modal-title" onClose={onClose}>
        <h2 id="test-modal-title">Test Dialog</h2>
        <button type="button">First Button</button>
        <button type="button">Last Button</button>
      </ModalShell>
    );

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAttribute("aria-labelledby", "test-modal-title");

    const first = screen.getByText("First Button");
    const last = screen.getByText("Last Button");
    expect(first).toHaveFocus();

    last.focus();
    fireEvent.keyDown(window, { key: "Tab" });
    expect(first).toHaveFocus();

    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

describe("MobileBottomNav", () => {
  it("renders all 5 mobile navigation destinations", () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/browse"]}>
          <MobileBottomNav />
        </MemoryRouter>
      </AuthProvider>
    );

    expect(screen.getByRole("navigation", { name: "Mobile bottom navigation" })).toBeInTheDocument();
    expect(screen.getByText("Home")).toBeInTheDocument();
    expect(screen.getByText("Browse")).toBeInTheDocument();
    expect(screen.getByText("Lost")).toBeInTheDocument();
    expect(screen.getByText("Found")).toBeInTheDocument();
    expect(screen.getByText("Sign In")).toBeInTheDocument();
  });
});
