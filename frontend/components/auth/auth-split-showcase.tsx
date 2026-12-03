"use client";

import { CheckCircle2, Lock, ShieldCheck, Activity } from "lucide-react";

/**
 * Right-half 50% visual showcase panel for modern split-screen /login and /register pages.
 * Renders authentic ReconX telemetry & policy-control cards in Dark & Light modes.
 */
export function AuthSplitShowcase({ mode }: { mode: "login" | "register" }) {
  return (
    <aside
      aria-label="ReconX security architecture preview"
      className="hidden lg:flex lg:w-1/2 relative overflow-hidden bg-[#111214] border-l border-white/10 items-center justify-center p-12"
    >
      {/* Subtle fluted lines + ambient lime radial beam */}
      <div className="absolute inset-0 bg-fluted-grid opacity-55 pointer-events-none" aria-hidden="true" />
      <div
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[540px] h-[540px] bg-lime-beam blur-3xl opacity-75 pointer-events-none"
        aria-hidden="true"
      />

      <div className="relative z-10 w-full max-w-md space-y-6">
        {/* Top Floating Telemetry Card */}
        <div className="dark-card rounded-2xl p-5 border border-white/10 bg-[#16171A]/95 shadow-2xl space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-zinc-400">
              Evidence Confidence
            </span>
            <span className="inline-flex items-center gap-1.5 text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-[#C6F432]/15 text-[#C6F432] border border-[#C6F432]/30">
              <Activity className="w-3 h-3" aria-hidden="true" />
              <span>Verified</span>
            </span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-serif font-bold text-white tabular-nums">94</span>
            <span className="text-xs font-mono text-zinc-400">/ 100 integrity score</span>
          </div>
          <svg
            viewBox="0 0 260 64"
            className="w-full h-14 overflow-visible"
            role="img"
            aria-label="Evidence confidence trend curve"
          >
            <path
              d="M 4 50 C 48 48, 72 34, 118 36 C 164 38, 198 16, 256 10"
              fill="none"
              stroke="#C6F432"
              strokeWidth="2.5"
              strokeLinecap="round"
            />
            <circle cx="118" cy="36" r="4" fill="#C6F432" />
            <circle cx="256" cy="10" r="5" fill="#C6F432" />
          </svg>
        </div>

        {/* Bottom Floating Policy Card */}
        <div className="dark-card rounded-2xl p-6 border border-white/10 bg-[#16171A]/95 shadow-2xl space-y-4">
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-[#C6F432]/15 border border-[#C6F432]/30 text-[#C6F432] flex items-center justify-center shrink-0">
              <Lock className="w-5 h-5" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h2 className="text-base font-serif font-bold text-white">
                {mode === "login" ? "Your scope, your rules" : "Authorization-first auditing"}
              </h2>
              <p className="text-xs text-zinc-400 leading-relaxed">
                Every target domain is moderator-approved, DNS-pinned, and isolated inside
                non-destructive worker sandboxes with a tamper-evident SHA-256 audit ledger.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 pt-2 border-t border-white/10 text-[11px] font-mono text-zinc-300">
            <div className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-[#C6F432] shrink-0" aria-hidden="true" />
              <span>Pinned IP Egress</span>
            </div>
            <div className="flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-[#C6F432] shrink-0" aria-hidden="true" />
              <span>8-Gate Controller</span>
            </div>
          </div>
        </div>
      </div>
    </aside>
  );
}
