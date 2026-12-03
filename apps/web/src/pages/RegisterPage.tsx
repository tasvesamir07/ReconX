import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircle, CheckCircle2 } from "lucide-react";
import {
  ApiError,
  apiRequest,
  InvitationValidateResponse,
  UserPublic,
} from "@/api/client";
import { Button } from "@/components/primitives/Button";
import { Input } from "@/components/primitives/Input";
import { SignalLineCard } from "@/components/primitives/SignalLineCard";
import { ThemeSwitcher } from "@/components/primitives/ThemeSwitcher";

export function RegisterPage() {
  const [params] = useSearchParams();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [token, setToken] = useState(params.get("token") ?? "");
  const [inviteInfo, setInviteInfo] = useState<InvitationValidateResponse | null>(null);
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [createdUser, setCreatedUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const validateToken = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const info = await apiRequest<InvitationValidateResponse>(
        `/invitations/validate?token=${encodeURIComponent(token.trim())}`
      );
      setInviteInfo(info);
      setStep(2);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Unable to validate invitation token.");
    } finally {
      setLoading(false);
    }
  };

  const acceptInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const user = await apiRequest<UserPublic>("/invitations/accept", {
        method: "POST",
        body: JSON.stringify({
          token: token.trim(),
          full_name: fullName,
          password,
        }),
      });
      setCreatedUser(user);
      setStep(3);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="min-h-screen bg-bg text-text flex flex-col items-center justify-center p-6 rx-instrument-bg focus:outline-none"
    >
      <div className="w-full max-w-lg space-y-6">
        <div className="flex items-center justify-between">
          <Link to="/" className="font-heading font-semibold text-16">
            ReconX
          </Link>
          <ThemeSwitcher />
        </div>

        <SignalLineCard active={step < 3} className="p-6 sm:p-8 space-y-6">
          <div className="space-y-2">
            <div className="flex items-center justify-between text-12 font-mono text-muted">
              <span>Invite-Only Registration</span>
              <span>Step {step} / 3</span>
            </div>
            <div className="grid grid-cols-3 gap-1.5" aria-hidden="true">
              {[1, 2, 3].map((s) => (
                <div
                  key={s}
                  className={`h-1 rounded-pill transition-colors ${
                    s <= step ? "bg-accent" : "bg-border"
                  }`}
                />
              ))}
            </div>
          </div>

          {error && (
            <div
              role="alert"
              aria-live="polite"
              className="p-3 rounded-md border border-sev-critical/40 bg-sev-critical/10 text-13 text-sev-critical flex items-start gap-2"
            >
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {step === 1 && (
            <form onSubmit={validateToken} className="space-y-4">
              <h1 className="font-heading text-24 font-semibold">Verify Invitation Token</h1>
              <p className="text-13 text-muted">
                Paste the single-use invitation token issued by your ReconX Administrator.
              </p>
              <div className="space-y-1.5">
                <label htmlFor="invite-token" className="block text-13 font-medium">
                  Invitation Token
                </label>
                <Input
                  id="invite-token"
                  type="text"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="Paste token…"
                  className="font-mono text-13"
                />
              </div>
              <Button type="submit" loading={loading} className="w-full">
                Validate Token
              </Button>
            </form>
          )}

          {step === 2 && inviteInfo && (
            <form onSubmit={acceptInvite} className="space-y-4">
              <h1 className="font-heading text-24 font-semibold">Create Your Account</h1>
              <div className="p-3 rounded-md bg-surface-2 border border-border text-13 space-y-1">
                <div>
                  <span className="text-muted">Invited Email: </span>
                  <span className="font-mono">{inviteInfo.email}</span>
                </div>
                <div>
                  <span className="text-muted">Organization: </span>
                  <span>{inviteInfo.organization_name}</span>
                </div>
                <div>
                  <span className="text-muted">Assigned Role: </span>
                  <span className="font-mono uppercase text-accent">{inviteInfo.role}</span>
                </div>
              </div>
              <div className="space-y-1.5">
                <label htmlFor="reg-name" className="block text-13 font-medium">
                  Full Name
                </label>
                <Input
                  id="reg-name"
                  type="text"
                  required
                  autoComplete="name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Your Name…"
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="reg-password" className="block text-13 font-medium">
                  Password (12+ characters)
                </label>
                <Input
                  id="reg-password"
                  type="password"
                  required
                  minLength={12}
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 12 characters…"
                />
              </div>
              <Button type="submit" loading={loading} className="w-full">
                Complete Registration
              </Button>
            </form>
          )}

          {step === 3 && createdUser && (
            <div className="space-y-4 text-center py-4">
              <CheckCircle2 className="w-10 h-10 text-accent mx-auto" aria-hidden="true" />
              <h1 className="font-heading text-24 font-semibold">Account Activated</h1>
              <p className="text-14 text-muted">
                Registered <span className="font-mono text-text">{createdUser.email}</span> under{" "}
                <span className="text-text">{createdUser.organization_name}</span>.
              </p>
              <Link to="/login" className="inline-block w-full">
                <Button variant="primary" className="w-full">
                  Proceed to Sign In
                </Button>
              </Link>
            </div>
          )}
        </SignalLineCard>
      </div>
    </main>
  );
}
