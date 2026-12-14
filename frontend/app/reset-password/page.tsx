"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, Mail, ArrowLeft, AlertCircle, Lock, KeyRound, Eye, EyeOff, CheckCircle2 } from "lucide-react";
import { apiRequest, ReconXApiError } from "@/lib/api-client";
import { AuthSplitShowcase } from "@/components/auth/auth-split-showcase";
import { ThemeToggleButton } from "@/components/theme-provider";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [complete, setComplete] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const prefill = params.get("email");
    if (prefill) setEmail(prefill);
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (otp.trim().length !== 6) {
      setError("Enter the 6-character alphanumeric code from your email.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);
    try {
      await apiRequest("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          otp: otp.trim(),
          new_password: password,
        }),
      });
      setComplete(true);
      setTimeout(() => router.push("/login"), 1200);
    } catch (err: any) {
      setError(
        err instanceof ReconXApiError
          ? err.message
          : err?.message || "Could not reset the password. Request a new code and try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="min-h-screen flex bg-[#0B0B0C] text-white font-sans selection:bg-[#C6F432] selection:text-[#0B0B0C] focus:outline-none"
    >
      <section className="w-full lg:w-1/2 flex flex-col justify-between p-6 sm:p-10 lg:p-14 relative z-10">
        <div className="flex items-center justify-between w-full max-w-md mx-auto">
          <Link
            href="/login"
            className="inline-flex items-center gap-2 text-xs text-zinc-400 hover:text-white transition-colors font-medium"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Sign In</span>
          </Link>
          <ThemeToggleButton className="w-8 h-8 rounded-lg" />
        </div>

        <div className="w-full max-w-md mx-auto my-auto py-8 space-y-6">
          <div className="space-y-2">
            <Link href="/" className="inline-flex items-center gap-3 group">
              <div className="w-11 h-11 rounded-xl bg-[#18181B] border border-white/15 text-[#C6F432] flex items-center justify-center shadow-sm group-hover:border-[#C6F432]/50 transition-colors">
                <ShieldCheck className="w-6 h-6" aria-hidden="true" />
              </div>
              <span className="text-lg font-mono font-bold text-white tracking-tight">ReconX</span>
            </Link>
            <h1 className="text-3xl font-serif font-bold text-white tracking-tight pt-2">
              Choose a new password
            </h1>
            <p className="text-sm text-zinc-400">
              Enter the one-time code sent to your email and set a new operator
              password. All other sessions are revoked.
            </p>
          </div>

          {error && (
            <div
              className="p-3.5 rounded-xl bg-red-500/10 border border-red-500/30 flex items-start space-x-2.5 text-red-300 text-xs"
              role="alert"
            >
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-red-400" />
              <span>{error}</span>
            </div>
          )}

          {complete && (
            <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-start space-x-2.5 text-emerald-300 text-xs">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-emerald-400" />
              <span>Password updated. Redirecting to sign in…</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="email" className="block text-xs font-semibold text-zinc-300 mb-1">
                Email Address *
              </label>
              <div className="relative">
                <Mail
                  className="w-5 h-5 text-zinc-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  size={20}
                  aria-hidden="true"
                />
                <input
                  id="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full h-12 pl-11 pr-3.5 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition-colors duration-200"
                />
              </div>
            </div>

            <div>
              <label htmlFor="otp" className="block text-xs font-semibold text-zinc-300 mb-1">
                6-Character Alphanumeric Reset Code *
              </label>
              <div className="relative">
                <KeyRound
                  className="w-5 h-5 text-zinc-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  size={20}
                  aria-hidden="true"
                />
                <input
                  id="otp"
                  type="text"
                  pattern="[A-Za-z0-9]{6}"
                  maxLength={6}
                  required
                  autoComplete="one-time-code"
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))}
                  placeholder="A7K9M2"
                  className="w-full h-12 pl-11 pr-3.5 text-sm tracking-[0.4em] font-mono rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition-colors duration-200"
                />
              </div>
            </div>

            <div>
              <label htmlFor="password" className="block text-xs font-semibold text-zinc-300 mb-1">
                New Password (Min 8 characters) *
              </label>
              <div className="relative">
                <Lock
                  className="w-5 h-5 text-zinc-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  size={20}
                  aria-hidden="true"
                />
                <input
                  id="password"
                  type={showPassword ? "text" : "password"}
                  required
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full h-12 pl-11 pr-12 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition-colors duration-200"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((value) => !value)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-white"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div>
              <label htmlFor="confirm" className="block text-xs font-semibold text-zinc-300 mb-1">
                Confirm New Password *
              </label>
              <div className="relative">
                <Lock
                  className="w-5 h-5 text-zinc-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  size={20}
                  aria-hidden="true"
                />
                <input
                  id="confirm"
                  type={showPassword ? "text" : "password"}
                  required
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full h-12 pl-11 pr-3.5 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition-colors duration-200"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading || complete}
              className="w-full h-12 rounded-xl bg-[#C6F432] text-[#0B0B0C] font-bold text-sm hover:bg-[#d4ff45] transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {loading ? "Updating password…" : "Update password"}
            </button>
          </form>

          <p className="text-xs text-zinc-400">
            Need a new code?{" "}
            <Link href="/forgot-password" className="text-[#C6F432] hover:underline font-semibold">
              Request another
            </Link>
          </p>
        </div>

        <div className="w-full max-w-md mx-auto text-[11px] text-zinc-500 pt-2">
          <span>ReconX Identity</span>
        </div>
      </section>

      <AuthSplitShowcase mode="login" />
    </main>
  );
}
