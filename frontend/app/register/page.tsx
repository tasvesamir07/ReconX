"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ShieldCheck,
  User,
  Lock,
  Mail,
  Eye,
  EyeOff,
  AlertCircle,
  ArrowLeft,
  Building,
  Phone,
  Scan,
  Users,
  CheckCircle2,
} from "lucide-react";
import { apiRequest, ReconXApiError } from "@/lib/api-client";
import { TurnstileWidget } from "@/components/security/turnstile-widget";
import { AuthSplitShowcase } from "@/components/auth/auth-split-showcase";
import { ThemeToggleButton } from "@/components/theme-provider";

const CAPTCHA_SITE_KEY = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY;

export default function RegisterPage() {
  const router = useRouter();
  const [accountType, setAccountType] = useState<"analyst" | "moderator">("analyst");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [organizationName, setOrganizationName] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (accountType === "moderator" && (!organizationName.trim() || organizationName.trim().length < 2)) {
      setError("Please specify your Organization or Company name.");
      return;
    }

    if (CAPTCHA_SITE_KEY && !captchaToken) {
      setError("Please complete the human verification challenge.");
      return;
    }

    setLoading(true);

    try {
      await apiRequest("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          password,
          display_name: displayName.trim(),
          phone_number: phoneNumber.trim() || null,
          account_type: accountType,
          organization_name: accountType === "moderator" ? organizationName.trim() : null,
          captcha_token: captchaToken || undefined,
        }),
      });
      router.push(`/verify-email?email=${encodeURIComponent(email.trim().toLowerCase())}`);
    } catch (err: any) {
      if (err instanceof ReconXApiError) {
        setError(err.message);
      } else {
        setError(err?.message || "Registration failed. Please check network connectivity.");
      }
    } finally {
      setLoading(false);
    }
  };

  const hasMinLen = password.length >= 8;
  const hasNumOrSymbol = /[0-9!@#$%^&*(),.?":{}|<>_\-+=]/.test(password);
  const hasMixedCase = /[a-z]/.test(password) && /[A-Z]/.test(password);

  return (
    <main id="main-content" tabIndex={-1} className="min-h-screen flex bg-[#0B0B0C] font-sans selection:bg-[#C6F432] selection:text-[#0B0B0C] focus:outline-none">
      {/* Left 50% Form Column */}
      <div className="w-full lg:w-1/2 flex flex-col justify-between p-6 sm:p-10 lg:p-12 overflow-y-auto">
        <div className="w-full max-w-xl mx-auto flex items-center justify-between pb-4 border-b border-white/10">
          <Link
            href="/"
            className="inline-flex items-center space-x-1.5 text-xs font-semibold text-zinc-400 hover:text-white transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Home</span>
          </Link>
          <div className="flex items-center space-x-3">
            <span className="text-xs text-zinc-400 hidden sm:inline">
              Already registered?{" "}
              <Link href="/login" className="font-semibold text-[#C6F432] hover:underline">
                Sign In
              </Link>
            </span>
            <ThemeToggleButton className="w-8 h-8 rounded-lg" />
          </div>
        </div>

        <div className="w-full max-w-xl mx-auto my-auto py-8 space-y-6 text-white">
          <div className="space-y-1.5">
            <h1 className="text-3xl font-serif font-bold text-white tracking-tight">Sign Up</h1>
            <p className="text-xs sm:text-sm text-zinc-400 font-sans">
              Select your account tier to begin authorized web security auditing.
            </p>
          </div>

        {/* 1. Account Tier Selector Tabs */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => setAccountType("analyst")}
            aria-pressed={accountType === "analyst"}
            className={`p-4 rounded-xl border text-left transition relative flex flex-col justify-between ${
              accountType === "analyst"
                ? "border-[#C6F432] bg-[#18181B] ring-1 ring-[#C6F432]/60 shadow-sm"
                : "border-white/10 bg-[#121214] hover:border-white/20 hover:bg-[#18181B]"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="w-8 h-8 rounded-lg bg-[#C6F432]/10 text-[#C6F432] flex items-center justify-center">
                <Scan className="w-4 h-4" />
              </div>
              {accountType === "analyst" && (
                <CheckCircle2 className="w-4 h-4 text-[#C6F432]" />
              )}
            </div>
            <div className="mt-3">
              <div className="font-bold text-xs sm:text-sm text-white">Security Analyst (Freelancer / Team)</div>
              <div className="text-[11px] text-zinc-400 mt-1 leading-snug">
                Work independently in Freelancer mode or join an organization. Run assessments and view verified audit reports.
              </div>
            </div>
          </button>

          <button
            type="button"
            onClick={() => setAccountType("moderator")}
            aria-pressed={accountType === "moderator"}
            className={`p-4 rounded-xl border text-left transition relative flex flex-col justify-between ${
              accountType === "moderator"
                ? "border-[#C6F432] bg-[#18181B] ring-1 ring-[#C6F432]/60 shadow-sm"
                : "border-white/10 bg-[#121214] hover:border-white/20 hover:bg-[#18181B]"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="w-8 h-8 rounded-lg bg-[#C6F432]/10 text-[#C6F432] flex items-center justify-center">
                <Building className="w-4 h-4" />
              </div>
              {accountType === "moderator" && (
                <CheckCircle2 className="w-4 h-4 text-[#C6F432]" />
              )}
            </div>
            <div className="mt-3">
              <div className="font-bold text-xs sm:text-sm text-white">Organization Owner (Team Lead)</div>
              <div className="text-[11px] text-zinc-400 mt-1 leading-snug">
                Establish your corporate workspace, invite and manage team analysts, and submit domain scopes for compliance review.
              </div>
            </div>
          </button>
        </div>

        {error && (
          <div
            className="p-3.5 rounded-xl bg-red-500/10 border border-red-500/30 flex items-start space-x-2.5 text-red-300 text-xs animate-in"
            role="alert"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-red-400" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Organization Name (If Moderator) */}
          {accountType === "moderator" && (
            <div className="p-3.5 rounded-xl bg-[#C6F432]/5 border border-[#C6F432]/20 space-y-2 animate-in">
              <label htmlFor="orgName" className="block text-xs font-bold text-[#C6F432]">
                Organization / Company Name *
              </label>
              <div className="relative">
                <Building className="w-4 h-4 text-[#C6F432]/70 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="orgName"
                  type="text"
                  required
                  value={organizationName}
                  onChange={(e) => setOrganizationName(e.target.value)}
                  placeholder="e.g. Meridian Security Corp"
                  className="w-full pl-9 pr-3.5 py-2 text-xs sm:text-sm rounded-xl border border-white/10 bg-[#0B0B0C]/60 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition"
                />
              </div>
              <p className="text-[10px] text-zinc-400 leading-snug">
                Your organization workspace will be created with you as the Lead Moderator / Owner. You can invite your security analysts afterwards.
              </p>
            </div>
          )}

          {/* Full Name */}
          <div>
            <label htmlFor="displayName" className="block text-xs font-semibold text-zinc-300 mb-1">
              Full Name / Operator Identity *
            </label>
            <div className="relative">
              <User className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="displayName"
                type="text"
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="e.g. Alex Morgan"
                className="w-full pl-9 pr-3.5 py-2 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition"
              />
            </div>
            {/* Live Password Strength Checklist */}
            <ul className="mt-2 space-y-1 text-[11px] font-mono">
              <li className={`flex items-center gap-1.5 ${hasMinLen ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least 8 characters</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasNumOrSymbol ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least one number (0-9) or symbol</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasMixedCase ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>Lowercase (a-z) and uppercase (A-Z)</span>
              </li>
            </ul>
          </div>

          {/* Email */}
          <div>
            <label htmlFor="email" className="block text-xs font-semibold text-zinc-300 mb-1">
              Email Address *
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@domain.com"
                className="w-full pl-9 pr-3.5 py-2 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition"
              />
            </div>
            {/* Live Password Strength Checklist */}
            <ul className="mt-2 space-y-1 text-[11px] font-mono">
              <li className={`flex items-center gap-1.5 ${hasMinLen ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least 8 characters</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasNumOrSymbol ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least one number (0-9) or symbol</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasMixedCase ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>Lowercase (a-z) and uppercase (A-Z)</span>
              </li>
            </ul>
          </div>

          {/* Phone Number */}
          <div>
            <label htmlFor="phone" className="block text-xs font-semibold text-zinc-300 mb-1">
              Phone Number <span className="text-zinc-400 font-normal">(Optional)</span>
            </label>
            <div className="relative">
              <Phone className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="phone"
                type="tel"
                value={phoneNumber}
                onChange={(e) => setPhoneNumber(e.target.value)}
                placeholder="+1 (555) 019-2834"
                className="w-full pl-9 pr-3.5 py-2 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition"
              />
            </div>
            {/* Live Password Strength Checklist */}
            <ul className="mt-2 space-y-1 text-[11px] font-mono">
              <li className={`flex items-center gap-1.5 ${hasMinLen ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least 8 characters</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasNumOrSymbol ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least one number (0-9) or symbol</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasMixedCase ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>Lowercase (a-z) and uppercase (A-Z)</span>
              </li>
            </ul>
          </div>

          {/* Password */}
          <div>
            <label htmlFor="password" className="block text-xs font-semibold text-zinc-300 mb-1">
              Password (Min 8 characters) *
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full pl-9 pr-10 py-2 text-xs sm:text-sm rounded-xl border border-white/10 bg-white/5 text-white placeholder:text-zinc-600 focus:outline-none focus:border-[#C6F432]/60 focus:ring-1 focus:ring-[#C6F432]/40 transition"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-zinc-300 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F432]/60 rounded-md p-0.5"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
              >
                {showPassword ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}
              </button>
            </div>
            {/* Live Password Strength Checklist */}
            <ul className="mt-2 space-y-1 text-[11px] font-mono">
              <li className={`flex items-center gap-1.5 ${hasMinLen ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least 8 characters</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasNumOrSymbol ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>At least one number (0-9) or symbol</span>
              </li>
              <li className={`flex items-center gap-1.5 ${hasMixedCase ? "text-emerald-400" : "text-zinc-400"}`}>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                <span>Lowercase (a-z) and uppercase (A-Z)</span>
              </li>
            </ul>
          </div>

          <TurnstileWidget onToken={setCaptchaToken} />

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-bold text-xs sm:text-sm transition shadow-[0_0_20px_rgba(198,244,50,0.2)] disabled:opacity-50 mt-2"
          >
            {loading
              ? "Creating Account..."
              : accountType === "moderator"
              ? "Create Organization & Owner Account"
              : "Create Security Analyst Account"}
          </button>
        </form>

        <div className="text-center text-xs text-zinc-400 pt-1">
          Already registered?{" "}
          <Link href="/login" className="font-semibold text-[#C6F432] hover:underline">
            Sign In here
          </Link>
        </div>
        </div>
        <div className="w-full max-w-xl mx-auto text-[11px] font-mono text-zinc-500">
          Authorized Web Security Platform
        </div>
      </div>

      {/* Right 50% Visual Showcase */}
      <AuthSplitShowcase mode="register" />
    </main>
  );
}
