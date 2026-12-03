import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "@/theme/ThemeProvider";
import { HoldButton } from "./Button";
import { SeverityBadge } from "./SeverityBadge";
import { SignalLineCard } from "./SignalLineCard";
import { ThemeSwitcher } from "./ThemeSwitcher";

describe("Phase 2 Design System Primitives", () => {
  it("ThemeSwitcher toggles html.light and html.dark cleanly", () => {
    render(
      <ThemeProvider>
        <ThemeSwitcher />
      </ThemeProvider>
    );

    fireEvent.click(screen.getByRole("button", { name: /light theme/i }));
    expect(document.documentElement.classList.contains("light")).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: /dark theme/i }));
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });

  it("SeverityBadge renders explicit text labels alongside icons", () => {
    render(
      <div>
        <SeverityBadge severity="critical" />
        <SeverityBadge severity="uncertain" />
      </div>
    );
    expect(screen.getByText("Critical")).toBeInTheDocument();
    expect(screen.getByText("Uncertain")).toBeInTheDocument();
  });

  it("HoldButton requires full hold duration before confirming", () => {
    vi.useFakeTimers();
    const onConfirm = vi.fn();
    render(<HoldButton label="Cancel Scan" holdDurationMs={800} onConfirm={onConfirm} />);

    const btn = screen.getByRole("button", { name: /Cancel Scan/i });
    fireEvent.pointerDown(btn);
    act(() => {
      vi.advanceTimersByTime(200);
    });
    fireEvent.pointerUp(btn);
    expect(onConfirm).not.toHaveBeenCalled();

    fireEvent.pointerDown(btn);
    act(() => {
      vi.advanceTimersByTime(900);
    });
    expect(onConfirm).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
  });

  it("SignalLineCard toggles active signal line attribute", () => {
    const { container } = render(
      <SignalLineCard active>
        <div>Active Scan</div>
      </SignalLineCard>
    );
    const line = container.querySelector(".rx-signal-line");
    expect(line).toHaveAttribute("data-active", "true");
  });
});
