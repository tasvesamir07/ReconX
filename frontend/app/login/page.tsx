"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, AlertCircle, ArrowLeft } from "lucide-react";
import { apiRequest, ReconXApiError } from "@/lib/api-client";
import { DemoAccountCards, DemoPreset } from "@/components/auth/demo-account-cards";
import { LoginForm } from "@/components/auth/login-form";
import { AuthSplitShowcase } from "@/components/auth/auth-split-showcase";
import { ThemeToggleButton } from "@/components/theme-provider";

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

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const raw = params.get("redirect") || "";
    if (raw.startsWith("/") && !raw.startsWith("//")) {
      setRedirectTo(raw);
    }
  }, []);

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
            <Link href="/" className="inline-flex items-center gap-2.5 group">
              <div className="w-9 h-9 rounded-xl bg-[#18181B] border border-white/15 text-[#C6F432] flex items-center justify-center shadow-sm group-hover:border-[#C6F432]/50 transition-colors">
                <ShieldCheck className="w-5 h-5" aria-hidden="true" />
              </div>
              <span className="text-sm font-mono font-semibold text-white tracking-tight">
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
          />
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