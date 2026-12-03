import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { SignalLineCard } from "@/components/primitives/SignalLineCard";
import { ThemeSwitcher } from "@/components/primitives/ThemeSwitcher";

export function ForgotPasswordPage() {
  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="min-h-screen bg-bg text-text flex items-center justify-center p-6 rx-instrument-bg focus:outline-none"
    >
      <div className="w-full max-w-md space-y-6">
        <div className="flex justify-end">
          <ThemeSwitcher />
        </div>
        <SignalLineCard className="p-6 sm:p-8 space-y-4">
          <div className="w-10 h-10 rounded-md bg-surface-2 border border-border flex items-center justify-center text-accent">
            <ShieldAlert className="w-5 h-5" aria-hidden="true" />
          </div>
          <h1 className="font-heading text-24 font-semibold">Account Recovery</h1>
          <p className="text-14 text-muted">
            Because ReconX is invite-only and binds privileged roles to TOTP MFA, password and MFA
            resets are issued directly by your organization Administrator via a new single-use
            recovery token.
          </p>
          <Link
            to="/login"
            className="inline-flex min-h-[44px] px-4 rounded-md bg-surface-2 border border-border text-14 font-medium items-center justify-center hover:border-accent/50"
          >
            Back to Sign In
          </Link>
        </SignalLineCard>
      </div>
    </main>
  );
}
