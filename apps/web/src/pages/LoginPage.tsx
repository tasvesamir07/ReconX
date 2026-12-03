import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity, AlertCircle, KeyRound, ShieldCheck } from "lucide-react";
import { ApiError, apiRequest, LoginResponse } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Button } from "@/components/primitives/Button";
import { CopyButton } from "@/components/primitives/CopyButton";
import { SignalLineCard } from "@/components/primitives/SignalLineCard";
import { ThemeSwitcher } from "@/components/primitives/ThemeSwitcher";

export function LoginPage() {
  const navigate = useNavigate();
  const { setUser } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [totpCode, setTotpCode] = useState("");
  const [mfaStep, setMfaStep] = useState<"none" | "verify" | "setup">("none");
  const [provisioningUri, setProvisioningUri] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [serverWaking, setServerWaking] = useState(true);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      if (active) setServerWaking(true);
    }, 800);

    apiRequest<{ status: string }>("/health")
      .then(() => {
        if (active) setServerWaking(false);
      })
      .catch(() => {
        if (active) setServerWaking(true);
      })
      .finally(() => clearTimeout(timer));

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      if (mfaStep === "setup") {
        const res = await apiRequest<LoginResponse>("/auth/mfa/verify-setup", {
          method: "POST",
          body: JSON.stringify({ email, password, totp_code: totpCode }),
        });
        if (res.user) {
          setUser(res.user);
          navigate("/dashboard");
        }
        return;
      }

      const res = await apiRequest<LoginResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          totp_code: mfaStep === "verify" ? totpCode : undefined,
        }),
      });

      if (res.mfa_setup_required) {
        setMfaStep("setup");
        setProvisioningUri(res.provisioning_uri ?? null);
        return;
      }

      if (res.mfa_required) {
        setMfaStep("verify");
        return;
      }

      if (res.user) {
        setUser(res.user);
        navigate("/dashboard");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError("Unable to reach the ReconX API. Please retry in a moment.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-bg text-text grid grid-cols-1 lg:grid-cols-12">
      <div className="hidden lg:flex lg:col-span-5 bg-surface border-r border-border p-10 flex-col justify-between">
        <Link to="/" className="flex items-center gap-2.5">
          <span className="w-8 h-8 rounded-md bg-accent/15 border border-accent/40 flex items-center justify-center text-accent">
            <Activity className="w-4 h-4" aria-hidden="true" />
          </span>
          <span className="font-heading font-semibold text-16">ReconX</span>
        </Link>

        <div className="space-y-4">
          <h1 className="font-heading text-32 font-semibold tracking-tight">
            Invite-Only Security Assessment Console
          </h1>
          <p className="text-14 text-muted">
            Sessions are bound to HttpOnly SameSite=Strict cookies with CSRF protection. Admin and
            Moderator accounts enforce TOTP multi-factor authentication.
          </p>
        </div>

        <div className="text-12 font-mono text-muted">
          {serverWaking
            ? "Connecting to Render Web Plane…"
            : "API Plane Online · Argon2id + TOTP Ready"}
        </div>
      </div>

      <main
        id="main-content"
        tabIndex={-1}
        className="lg:col-span-7 flex flex-col justify-center items-center p-6 sm:p-10 focus:outline-none"
      >
        <div className="w-full max-w-md space-y-6">
          <div className="flex items-center justify-between">
            <Link to="/" className="lg:hidden font-heading font-semibold text-16 text-text">
              ReconX
            </Link>
            <div className="ml-auto">
              <ThemeSwitcher />
            </div>
          </div>

          <SignalLineCard active={mfaStep !== "none"} className="p-6 sm:p-8 space-y-6">
            <div className="space-y-1">
              <h2 className="font-heading text-24 font-semibold">
                {mfaStep === "setup"
                  ? "Enroll TOTP Authenticator"
                  : mfaStep === "verify"
                    ? "Enter 6-Digit MFA Code"
                    : "Sign In to ReconX"}
              </h2>
              <p className="text-13 text-muted">
                {mfaStep === "setup"
                  ? "Add this provisioning URI to your authenticator app, then enter the 6-digit code."
                  : mfaStep === "verify"
                    ? "Verification required for privileged operator access."
                    : "Use your invited organization email and password."}
              </p>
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

            <form onSubmit={handleSubmit} className="space-y-4">
              {mfaStep === "none" ? (
                <>
                  <div className="space-y-1.5">
                    <label htmlFor="login-email" className="block text-13 font-medium text-text">
                      Work Email
                    </label>
                    <input
                      id="login-email"
                      name="email"
                      type="email"
                      required
                      autoComplete="email"
                      spellCheck={false}
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="analyst@company.com…"
                      className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border text-14 text-text placeholder:text-muted"
                    />
                  </div>
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <label htmlFor="login-password" className="block text-13 font-medium text-text">
                        Password
                      </label>
                      <Link to="/forgot-password" className="text-12 text-accent hover:underline">
                        Forgot password?
                      </Link>
                    </div>
                    <input
                      id="login-password"
                      name="password"
                      type="password"
                      required
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your password…"
                      className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border text-14 text-text placeholder:text-muted"
                    />
                  </div>
                </>
              ) : (
                <div className="space-y-4">
                  {mfaStep === "setup" && provisioningUri && (
                    <div className="p-3 rounded-md bg-surface-2 border border-border space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-12 font-mono text-muted flex items-center gap-1.5">
                          <ShieldCheck className="w-3.5 h-3.5 text-accent" aria-hidden="true" />
                          Provisioning URI
                        </span>
                        <CopyButton value={provisioningUri} label="Copy URI" />
                      </div>
                      <code className="block text-12 font-mono break-all text-text">
                        {provisioningUri}
                      </code>
                    </div>
                  )}

                  <div className="space-y-1.5">
                    <label htmlFor="login-totp" className="block text-13 font-medium text-text">
                      6-Digit Authenticator Code
                    </label>
                    <input
                      id="login-totp"
                      name="totp_code"
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      required
                      maxLength={6}
                      value={totpCode}
                      onChange={(e) => setTotpCode(e.target.value)}
                      placeholder="123456…"
                      className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-16 tracking-widest text-text"
                    />
                  </div>
                </div>
              )}

              <Button type="submit" loading={submitting} className="w-full">
                <KeyRound className="w-4 h-4" aria-hidden="true" />
                <span>{mfaStep === "none" ? "Sign In" : "Verify & Continue"}</span>
              </Button>
            </form>

            <div className="pt-4 border-t border-border text-13 text-muted text-center">
              Have an invitation token?{" "}
              <Link to="/register" className="text-accent font-medium hover:underline">
                Accept Invite
              </Link>
            </div>
          </SignalLineCard>
        </div>
      </main>
    </div>
  );
}
