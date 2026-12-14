"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, Mail, ArrowLeft, AlertCircle, KeyRound, CheckCircle2 } from "lucide-react";
import { apiRequest, ReconXApiError } from "@/lib/api-client";
import { TurnstileWidget } from "@/components/security/turnstile-widget";
import { AuthSplitShowcase } from "@/components/auth/auth-split-showcase";
import { ThemeToggleButton } from "@/components/theme-provider";

const CAPTCHA_SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY;

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (CAPTCHA_SITE_KEY && !captchaToken) {
      setError("Please complete the human verification challenge.");
      return;
    }

    setLoading(true);
    try {
      await apiRequest("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          captcha_token: captchaToken || undefined,
        }),
      });
      setSent(true);
      router.push(`/reset-password?email=${encodeURIComponent(email.trim().toLowerCase())}`);
    } catch (err: any) {
      setError(
        err instanceof ReconXApiError
          ? err.message
          : err?.message || "Could not request a reset code. Please try again."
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
              Reset your password
            </h1>
            <p className="text-sm text-zinc-400">
              Enter the verified email address tied to your account. We will verify your
              registration and send a 6-character alphanumeric OTP code.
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

          {sent && (
            <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-start space-x-2.5 text-emerald-300 text-xs">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5 text-emerald-400" />
              <span>Reset code requested. Redirecting to the reset form…</span>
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
                  placeholder="analyst@domain.com"
                  className="w-full h-12 pl-11 pr-3.5 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition-colors duration-200"
                />
              </div>
            </div>

            <TurnstileWidget onToken={setCaptchaToken} />

            <button
              type="submit"
              disabled={loading}
              className="w-full h-12 rounded-xl bg-[#C6F432] text-[#0B0B0C] font-bold text-sm hover:bg-[#d4ff45] transition-colors disabled:opacity-60 disabled:cursor-not-allowed inline-flex items-center justify-center gap-2"
            >
              <KeyRound className="w-4 h-4" aria-hidden="true" />
              {loading ? "Sending reset code…" : "Send reset code"}
            </button>
          </form>

          <p className="text-xs text-zinc-400">
            Already have a code?{" "}
            <Link href="/reset-password" className="text-[#C6F432] hover:underline font-semibold">
              Enter it here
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
