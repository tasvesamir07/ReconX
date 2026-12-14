import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DemoAccountCards, DEMO_PRESETS } from "@/components/auth/demo-account-cards";

describe("DemoAccountCards", () => {
  it("renders all three role presets with accessible sign-in buttons", () => {
    render(<DemoAccountCards loggingInRole={null} loading={false} />);

    for (const preset of DEMO_PRESETS) {
      expect(screen.getByText(preset.role)).toBeInTheDocument();
      expect(
        screen.getByRole("button", { name: `Sign in as ${preset.role}` })
      ).toBeInTheDocument();
    }
  });

  it("triggers autofill and quick-login callbacks", async () => {
    const user = userEvent.setup();
    const onAutofill = vi.fn();
    const onQuickLogin = vi.fn();

    render(
      <DemoAccountCards
        loggingInRole={null}
        loading={false}
        onAutofill={onAutofill}
        onQuickLogin={onQuickLogin}
      />
    );

    await user.click(screen.getByText("Client / Security Analyst"));
    expect(onAutofill).toHaveBeenCalledWith(
      expect.objectContaining({ email: "analyst@reconx.local" })
    );

    await user.click(screen.getByRole("button", { name: "Sign in as Organization Manager" }));
    expect(onQuickLogin).toHaveBeenCalledWith(
      expect.objectContaining({ email: "manager@reconx.local" })
    );

    await user.click(screen.getByRole("button", { name: "Sign in as Compliance Moderator" }));
    expect(onQuickLogin).toHaveBeenCalledWith(
      expect.objectContaining({ email: "moderator@reconx.local" })
    );
  });

  it("disables quick-login buttons and updates aria-label while signing in", () => {
    render(
      <DemoAccountCards loggingInRole="Client / Security Analyst" loading={true} />
    );

    const activeBtn = screen.getByRole("button", {
      name: "Signing in as Client / Security Analyst...",
    });
    expect(activeBtn).toBeDisabled();

    const otherBtn = screen.getByRole("button", {
      name: "Sign in as Platform Super Admin",
    });
    expect(otherBtn).toBeDisabled();
  });
});
