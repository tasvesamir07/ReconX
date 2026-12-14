"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, AlertCircle, ArrowLeft } from "lucide-react";
import { apiRequest, API_BASE_URL, ReconXApiError } from "@/lib/api-client";
import { DemoAccountCards, DemoPreset } from "@/components/auth/demo-account-cards";
import { LoginForm } from "@/components/auth/login-form";
import { AuthSplitShowcase } from "@/components/auth/auth-split-showcase";
import { ThemeToggleButton } from "@/components/theme-provider";
import { isFirebaseGoogleConfigured, signInWithFirebaseGoogle } from "@/lib/firebase";

const OAUTH_META: Record<string, { label: string; mark: React.ReactNode }> = {
  github: {
    label: "GitHub",
    mark: (
      <svg viewBox="0 0 24 24" className="w-4 h-4" aria-hidden="true">
        <path
          fill="currentColor"
          d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"
        />
      </svg>
    ),
  },
  google: {
    label: "Google",
    mark: (
      <svg viewBox="0 0 48 48" className="w-4 h-4" aria-hidden="true">
        <path fill="#FFC107" d="M43.611 20.083H42V20H24v8h11.303c-1.649 4.657-6.08 8-11.303 8-6.627 0-12-5.373-12-12s5.373-12 12-12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 12.955 4 4 12.955 4 24s8.955 20 20 20 20-8.955 20-20c0-1.341-.138-2.65-.389-3.917z" />
        <path fill="#FF3D00" d="M6.306 14.691l6.571 4.819C14.655 15.108 18.961 12 24 12c3.059 0 5.842 1.154 7.961 3.039l5.657-5.657C34.046 6.053 29.268 4 24 4 16.318 4 9.656 8.337 6.306 14.691z" />
        <path fill="#4CAF50" d="M24 44c5.166 0 9.86-1.977 13.409-5.192l-6.19-5.238C29.211 35.091 26.715 36 24 36c-5.202 0-9.619-3.317-11.283-7.946l-6.522 5.025C9.505 39.556 16.227 44 24 44z" />
        <path fill="#1976D2" d="M43.611 20.083H42V20H24v8h11.303c-.792 2.237-2.231 4.166-4.087 5.571l6.19 5.238C36.971 39.205 44 34 44 24c0-1.341-.138-2.65-.389-3.917z" />
      </svg>
    ),
  },
};

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [loggingInRole, setLoggingInRole] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [autoFilledRole, setAutoFilledRole] = useState<string | null>(null);
  const [isWarmingUp, setIsWarmingUp] = useState(false);
  const [redirectTo, setRedirectTo] = useState<string>("/dashboard");
  const [emailLocked, setEmailLocked] = useState(false);
  const [oauthProviders, setOauthProviders] = useState<string[]>([]);
  const [firebaseGoogleReady, setFirebaseGoogleReady] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const raw = params.get("redirect") || "";
    if (raw.startsWith("/") && !raw.startsWith("//")) {
      setRedirectTo(raw);
    }
    const prefillEmail = params.get("email") || "";
    if (prefillEmail) {
      setEmail(prefillEmail);
      if (raw.includes("/accept-invite")) {
        setEmailLocked(true);
      }
    }

    const oauthError = params.get("error");
    if (oauthError === "oauth_state") {
      setError("The sign-in request expired or was tampered with. Please try again.");
    } else if (oauthError === "oauth_account") {
      setError("That account cannot sign in with SSO. Contact your administrator.");
    } else if (oauthError) {
      setError("Single sign-on could not be completed. Please try again or use a password.");
    }

    let cancelled = false;
    const clientFirebaseReady = isFirebaseGoogleConfigured();
    if (clientFirebaseReady) {
      setFirebaseGoogleReady(true);
    }
    apiRequest<{ providers: string[]; firebase_google?: boolean }>("/auth/oauth/providers")
      .then((data) => {
        if (!cancelled) {
          if (Array.isArray(data?.providers)) setOauthProviders(data.providers);
          if (data?.firebase_google && clientFirebaseReady) {
            setFirebaseGoogleReady(true);
          }
        }
      })
      .catch(() => {
        // SSO is optional; password sign-in remains available.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const startOAuth = (provider: string) => {
    const redirectParam = redirectTo !== "/dashboard" ? `?redirect=${encodeURIComponent(redirectTo)}` : "";
    window.location.href = `${API_BASE_URL}/auth/oauth/${provider}/start${redirectParam}`;
  };

  const handleFirebaseGoogleLogin = async () => {
    setError(null);
    setLoading(true);
    setLoggingInRole("Google");
    try {
      const { idToken, email: googleEmail } = await signInWithFirebaseGoogle();
      if (emailLocked && email && googleEmail && googleEmail.toLowerCase() !== email.toLowerCase()) {
        setError(`This invitation is restricted to ${email}. You signed in as ${googleEmail}.`);
        return;
      }
      await apiRequest("/auth/firebase/google", {
        method: "POST",
        body: JSON.stringify({ id_token: idToken }),
      });
      router.push(redirectTo);
    } catch (err: any) {
      if (err?.code === "auth/popup-closed-by-user") {
        setError("Google sign-in popup was closed before completing.");
      } else if (err instanceof ReconXApiError) {
        setError(err.message || "Google sign-in failed.");
      } else {
        setError(err?.message || "Could not complete Google sign-in.");
      }
    } finally {
      setLoading(false);
      setLoggingInRole(null);
    }
  };

  const performLogin = async (loginEmail: string, loginPass: string, roleName?: string) => {
    setError(null);
    setLoading(true);
    setIsWarmingUp(false);
    if (roleName) setLoggingInRole(roleName);

    const warmTimer = setTimeout(() => setIsWarmingUp(true), 2500);

    try {
      await apiRequest("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: loginEmail, password: loginPass }),
      });
      router.push(redirectTo);
    } catch (err: any) {
      if (err instanceof ReconXApiError) {
        if (err.code === "EMAIL_NOT_VERIFIED") {
          const nextQ = redirectTo !== "/dashboard" ? `&redirect=${encodeURIComponent(redirectTo)}` : "";
          router.push(`/verify-email?email=${encodeURIComponent(loginEmail)}${nextQ}`);
          return;
        }
        setError(err.message || "Invalid authentication credentials.");
      } else {
        setError("Failed to connect to authentication server. Please verify backend status.");
      }
    } finally {
      clearTimeout(warmTimer);
      setIsWarmingUp(false);
      setLoading(false);
      setLoggingInRole(null);
    }
  };


  const handleAutofillOnly = (demo: DemoPreset) => {
    setEmail(demo.email);
    setPassword(demo.password);
    setAutoFilledRole(demo.role);
    setError(null);
  };

  const handleOneClickLogin = (demo: DemoPreset) => {
    setEmail(demo.email);
    setPassword(demo.password);
    setAutoFilledRole(demo.role);
    performLogin(demo.email, demo.password, demo.role);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    performLogin(email, password);
  };

  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="min-h-screen flex bg-[#0B0B0C] text-white font-sans selection:bg-[#C6F432] selection:text-[#0B0B0C] focus:outline-none"
    >
      {/* Left Column: Clean Authentication Form */}
      <section className="w-full lg:w-1/2 flex flex-col justify-between p-6 sm:p-10 lg:p-14 relative z-10">
        {/* Top Bar */}
        <div className="flex items-center justify-between w-full max-w-md mx-auto">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-xs text-zinc-400 hover:text-white transition-colors font-medium cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Home</span>
          </Link>

          <div className="flex items-center gap-3 text-xs text-zinc-400">
            <span>
              New here?{" "}
              <Link href="/register" className="text-[#C6F432] hover:underline font-semibold">
                Sign up
              </Link>
            </span>
            <ThemeToggleButton className="w-8 h-8 rounded-lg" />
          </div>
        </div>

        {/* Center Form Container */}
        <div className="w-full max-w-md mx-auto my-auto py-8 space-y-6">
          <div className="space-y-2">
            <Link href="/" className="inline-flex items-center gap-3 group">
              <div className="w-11 h-11 rounded-xl bg-[#18181B] border border-white/15 text-[#C6F432] flex items-center justify-center shadow-sm group-hover:border-[#C6F432]/50 transition-colors">
                <ShieldCheck className="w-6 h-6" aria-hidden="true" />
              </div>
              <span className="text-lg font-mono font-bold text-white tracking-tight">
                ReconX
              </span>
            </Link>
            <h1 className="text-3xl font-serif font-bold text-white tracking-tight pt-2">
              Welcome back
            </h1>
            <p className="text-sm text-zinc-400">
              Sign in to manage authorized scopes, scans, and sealed audit evidence.
            </p>
          </div>

          {/* 1-Click Demo Accounts */}
          <DemoAccountCards
            autoFilledRole={autoFilledRole}
            loggingInRole={loggingInRole}
            loading={loading}
            onAutofillOnly={handleAutofillOnly}
            onOneClickLogin={handleOneClickLogin}
          />

          {/* Cold Start Indicator */}
          {isWarmingUp && (
            <div className="flex items-center justify-center gap-2 text-xs text-[#C6F432] bg-[#C6F432]/10 border border-[#C6F432]/30 rounded-xl p-3 animate-pulse shadow-sm">
              <span className="w-2 h-2 rounded-full bg-[#C6F432] animate-ping" />
              <span>Connecting to backend instance (Render free tier spin-up can take ~20s)...</span>
            </div>
          )}

          {/* Manual Form */}
          <LoginForm
            email={email}
            setEmail={setEmail}
            password={password}
            setPassword={setPassword}
            error={error}
            loading={loading}
            onSubmit={handleSubmit}
            onClearAutofill={() => setAutoFilledRole(null)}
            emailLocked={emailLocked}
          />

          <p className="text-center text-xs text-zinc-400">
            <Link href="/forgot-password" className="text-[#C6F432] hover:underline font-semibold">
              Forgot your password?
            </Link>
          </p>

          {(firebaseGoogleReady || oauthProviders.length > 0) && (
            <div className="space-y-3">
              <div className="flex items-center gap-3 text-[10px] uppercase tracking-wider text-zinc-500">
                <span className="h-px flex-1 bg-white/10" />
                <span>or continue with</span>
                <span className="h-px flex-1 bg-white/10" />
              </div>
              <div className="grid gap-2">
                {firebaseGoogleReady && (
                  <button
                    type="button"
                    disabled={loading}
                    onClick={handleFirebaseGoogleLogin}
                    className="w-full h-11 rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-white/5 text-xs font-semibold text-slate-900 dark:text-white hover:bg-slate-100 dark:hover:bg-white/10 hover:border-slate-300 dark:hover:border-white/20 transition-colors inline-flex items-center justify-center gap-2 disabled:opacity-50"
                  >
                    {OAUTH_META.google.mark}
                    <span>{loggingInRole === "Google" ? "Signing in with Google..." : "Continue with Google"}</span>
                  </button>
                )}
                {oauthProviders
                  .filter((p) => !(firebaseGoogleReady && p === "google"))
                  .map((provider) => {
                    const meta = OAUTH_META[provider] ?? { label: provider, mark: null };
                    return (
                      <button
                        key={provider}
                        type="button"
                        onClick={() => startOAuth(provider)}
                        className="w-full h-11 rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-white/5 text-xs font-semibold text-slate-900 dark:text-white hover:bg-slate-100 dark:hover:bg-white/10 hover:border-slate-300 dark:hover:border-white/20 transition-colors inline-flex items-center justify-center gap-2"
                      >
                        {meta.mark}
                        Continue with {meta.label}
                      </button>
                    );
                  })}
              </div>
            </div>
          )}
        </div>

        {/* Bottom Footer */}
        <div className="w-full max-w-md mx-auto flex items-center justify-between text-[11px] text-zinc-500 pt-2">
          <span>ReconX Identity</span>
          <span>Need an organization?{" "}
            <Link href="/register" className="text-[#C6F432] hover:underline font-semibold">
              Register new organization
            </Link>
          </span>
        </div>
      </section>

      {/* Right Column: Visual Product Showcase */}
      <AuthSplitShowcase mode="login" />
    </main>
  );
}