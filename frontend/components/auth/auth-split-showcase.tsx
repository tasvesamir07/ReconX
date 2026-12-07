"use client";

import { CheckCircle2, Lock, ShieldCheck, Activity, FileCheck2, Radar } from "lucide-react";

/**
 * Right-half 50% visual showcase panel for modern split-screen /login and /register pages.
 * Renders a layered product & telemetry preview matching ReconX's dark/lime identity.
 */
export function AuthSplitShowcase({ mode }: { mode: "login" | "register" }) {
  return (
    <aside
      aria-label="ReconX security architecture preview"
      className="hidden lg:flex lg:w-1/2 relative overflow-hidden bg-[#070708] border-l border-white/10 items-center justify-center p-10 xl:p-14"
    >
      {/* Layered Ambient Backdrop: Fluted Grid + Angled Lime Accent Shapes */}
      <div className="absolute inset-0 bg-fluted-grid opacity-60 pointer-events-none" aria-hidden="true" />
      <div
        className="absolute -top-24 -right-24 w-[480px] h-[480px] rounded-full bg-[#C6F432]/15 blur-3xl pointer-events-none"
        aria-hidden="true"
      />
      <div
        className="absolute -bottom-32 -left-16 w-[440px] h-[440px] rounded-full bg-[#C6F432]/10 blur-3xl pointer-events-none"
        aria-hidden="true"
      />

      <div className="relative z-10 w-full max-w-lg space-y-5 motion-safe:animate-in">
        {/* Top Kicker */}
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#C6F432]/10 border border-[#C6F432]/25 text-[#C6F432] text-[11px] font-mono">
            <Radar
              className="w-4 h-4 transition-transform duration-200 hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0"
              size={16}
              aria-hidden="true"
            />
            <span>Authorized Security Operations</span>
          </div>
          <h2 className="text-2xl xl:text-3xl font-serif font-bold text-white tracking-tight">
            {mode === "login"
              ? "Deterministic scanning, sealed evidence."
              : "Scope-gated auditing from day one."}
          </h2>
        </div>

        {/* Staggered Floating Cards Row */}
        <div className="grid grid-cols-12 gap-4 items-stretch">
          {/* Evidence Confidence Card */}
          <div className="col-span-7 dark-card rounded-2xl p-5 border border-white/15 bg-[#16181C]/95 shadow-2xl space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase tracking-wider text-zinc-400">
                Evidence Confidence
              </span>
              <span className="inline-flex items-center gap-1.5 text-[10px] font-mono px-2.5 py-0.5 rounded-full bg-[#C6F432]/15 text-[#C6F432] border border-[#C6F432]/30">
                <Activity
                  className="w-4 h-4 transition-transform duration-200 hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0"
                  size={16}
                  aria-hidden="true"
                />
                <span>Auto-seal</span>
              </span>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-serif font-bold text-white tabular-nums">94</span>
              <span className="text-xs font-mono text-zinc-400">/ 100 integrity</span>
            </div>
            <svg
              viewBox="0 0 220 56"
              className="w-full h-12 overflow-visible"
              role="img"
              aria-label="Evidence confidence trend curve"
            >
              <path
                d="M 4 44 C 42 42, 66 28, 104 30 C 142 32, 174 14, 214 8"
                fill="none"
                stroke="#C6F432"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
              <circle cx="104" cy="30" r="3.5" fill="#C6F432" />
              <circle cx="214" cy="8" r="4.5" fill="#C6F432" />
            </svg>
          </div>

          {/* Mini Assessment Queue Card */}
          <div className="col-span-5 dark-card rounded-2xl p-4 border border-white/15 bg-[#16181C]/95 shadow-2xl flex flex-col justify-between">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase tracking-wider text-zinc-400">
                Queue
              </span>
              <div className="w-8 h-8 rounded-lg bg-[#C6F432]/10 border border-[#C6F432]/25 flex items-center justify-center transition-transform duration-200 hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0">
                <FileCheck2 className="w-5 h-5 text-[#C6F432]" size={20} aria-hidden="true" />
              </div>
            </div>
            <div className="space-y-2 my-2">
              <div className="flex items-center justify-between text-[11px] px-2.5 py-1.5 rounded-lg bg-white/5 border border-white/10">
                <span className="font-mono text-zinc-200 truncate">acme.com</span>
                <span className="text-[#C6F432] font-mono text-[10px]">Sealed</span>
              </div>
              <div className="flex items-center justify-between text-[11px] px-2.5 py-1.5 rounded-lg bg-white/5 border border-white/10">
                <span className="font-mono text-zinc-200 truncate">api.acme</span>
                <span className="text-zinc-400 font-mono text-[10px]">Active</span>
              </div>
            </div>
            <span className="text-[10px] font-mono text-zinc-400">SHA-256 hash chain</span>
          </div>
        </div>

        {/* Bottom Policy & Governance Card */}
        <div className="dark-card rounded-2xl p-5 border border-white/15 bg-[#16181C]/95 shadow-2xl space-y-4">
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-[#C6F432]/15 border border-[#C6F432]/30 text-[#C6F432] flex items-center justify-center shrink-0 transition-transform duration-200 hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0">
              <Lock className="w-5 h-5" size={20} aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h3 className="text-base font-serif font-bold text-white">
                {mode === "login" ? "Your scope, your rules" : "Authorization-first auditing"}
              </h3>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Every target domain is moderator-approved, DNS-pinned, and isolated inside
                non-destructive worker sandboxes with a tamper-evident audit ledger.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5 pt-3 border-t border-white/10 text-[11px] font-mono text-zinc-300">
            <div className="flex items-center gap-2">
              <CheckCircle2
                className="w-4 h-4 text-[#C6F432] shrink-0 transition-transform duration-200 hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0"
                size={16}
                aria-hidden="true"
              />
              <span>Pinned IP Egress</span>
            </div>
            <div className="flex items-center gap-2">
              <ShieldCheck
                className="w-4 h-4 text-[#C6F432] shrink-0 transition-transform duration-200 hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0"
                size={16}
                aria-hidden="true"
              />
              <span>8-Gate Controller</span>
            </div>
          </div>
        </div>
      </div>
    </aside>
  );
}
