import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Database,
  FileCheck2,
  Globe,
  Lock,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { Button } from "@/components/primitives/Button";
import { CopyButton } from "@/components/primitives/CopyButton";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { SignalLineCard } from "@/components/primitives/SignalLineCard";
import { ThemeSwitcher } from "@/components/primitives/ThemeSwitcher";

type WorkbenchTab = "gates" | "radar" | "evidence";
type PlaneId = "web" | "data" | "exec";

const PLANES: Record<
  PlaneId,
  {
    title: string;
    host: string;
    Icon: typeof Globe;
    invariants: string[];
  }
> = {
  web: {
    title: "Web & Auth Plane",
    host: "Render Free · FastAPI + Vite SPA",
    Icon: Globe,
    invariants: [
      "Argon2id password hashing + invite-only registration",
      "TOTP MFA enforced for Admin & Moderator roles",
      "HttpOnly SameSite=Strict cookies + CSRF verification",
      "SSE event stream with replayable log fallback",
    ],
  },
  data: {
    title: "Data & Ledger Plane",
    host: "PostgreSQL 16 + Encrypted Object Store",
    Icon: Database,
    invariants: [
      "SELECT ... FOR UPDATE SKIP LOCKED job queue",
      "SHA-256 hash-chained append-only audit_log",
      "Encrypted letter & PDF storage with HMAC signed URLs",
      "Row-level ownership enforced on every API route",
    ],
  },
  exec: {
    title: "Execution Plane",
    host: "Ubuntu Arm64 VM · Outbound Poller",
    Icon: Cpu,
    invariants: [
      "Zero inbound ports; pulls jobs outbound only",
      "8-Gate Python Policy Controller before every tool run",
      "Docker --cap-drop=ALL, --read-only, non-root, --dns=0.0.0.0",
      "nftables egress locked to pinned target IPs & ports",
    ],
  },
};

const POLICY_GATES = [
  { gate: "Gate 1", name: "Tool Allowlist (Mode + Level)", relaxable: true },
  { gate: "Gate 2", name: "Argv Schema & No Shell Metacharacters", relaxable: true },
  { gate: "Gate 3", name: "Moderator-Approved Domain & Path Scope", relaxable: false },
  { gate: "Gate 4", name: "Pinned Public IP & SSRF Blocklist (v4/v6)", relaxable: false },
  { gate: "Gate 5", name: "Redirect Re-Evaluation on New Host", relaxable: false },
  { gate: "Gate 6", name: "Rate, Concurrency, Time & Token Budget", relaxable: false },
  { gate: "Gate 7", name: "Non-Destructive Safety Class (No Exploit/DoS)", relaxable: false },
  { gate: "Gate 8", name: "Explicit Admin Approval When Required", relaxable: true },
];

const SAMPLE_EVIDENCE = `{
  "evidence_id": "ev_8f2a91c4",
  "tool": "tech_fingerprint",
  "detected": { "product": "nginx", "version": "1.18.0", "confidence": 0.92 },
  "nvd_match": "CVE-2021-23017",
  "safety_class": "passive"
}`;

export function LandingPage() {
  const [wbTab, setWbTab] = useState<WorkbenchTab>("gates");
  const [simMode, setSimMode] = useState<"controlled" | "unrestricted">("controlled");
  const [activePlane, setActivePlane] = useState<PlaneId>("exec");

  const plane = PLANES[activePlane];

  return (
    <div className="min-h-screen bg-bg text-text flex flex-col rx-instrument-bg">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-md focus:bg-accent focus:text-accent-ink focus:font-medium"
      >
        Skip to main content
      </a>

      {/* Top Instrument Navigation */}
      <header className="sticky top-0 z-30 border-b border-border/80 bg-bg/85 backdrop-blur-md">
        <div className="max-w-shell mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="w-8 h-8 rounded-md bg-accent/15 border border-accent/40 flex items-center justify-center text-accent">
              <Activity className="w-4 h-4" aria-hidden="true" />
            </span>
            <span className="font-heading font-semibold text-16 tracking-tight">ReconX</span>
          </Link>

          <nav aria-label="Landing sections" className="hidden md:flex items-center gap-6 text-13 text-muted">
            <a href="#architecture" className="hover:text-text transition-colors">
              Architecture
            </a>
            <a href="#levels" className="hover:text-text transition-colors">
              Scan Levels
            </a>
            <Link to="/register" className="hover:text-text transition-colors">
              Invite Registration
            </Link>
          </nav>

          <div className="flex items-center gap-3">
            <ThemeSwitcher />
            <Link to="/login">
              <Button size="sm" variant="primary">
                <span>Sign In</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Button>
            </Link>
          </div>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="flex-1 focus:outline-none">
        {/* Hero Asymmetric Split */}
        <section className="max-w-shell mx-auto px-4 sm:px-6 py-14 sm:py-20 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <h1 className="font-heading text-32 sm:text-44 font-semibold tracking-tight text-text">
              Authorization-first security assessments, backed by deterministic evidence.
            </h1>
            <p className="text-16 text-muted max-w-xl leading-relaxed">
              ReconX is an invite-only platform for controlled web assessments. Clients upload signed
              authorization letters, Moderators verify scope and expiry, and isolated Linux workers
              execute non-destructive checks under an 8-gate Python Policy Controller.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link to="/login">
                <Button variant="primary" size="lg">
                  <span>Open Operator Console</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Button>
              </Link>
              <Link to="/register">
                <Button variant="secondary" size="lg">
                  Accept Invite Token
                </Button>
              </Link>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-4 border-t border-border/80">
              <div className="flex items-center gap-2 text-13 text-muted">
                <FileCheck2 className="w-4 h-4 text-accent shrink-0" aria-hidden="true" />
                <span>Moderator Scope Gate</span>
              </div>
              <div className="flex items-center gap-2 text-13 text-muted">
                <ShieldCheck className="w-4 h-4 text-accent shrink-0" aria-hidden="true" />
                <span>Pinned IP Egress Only</span>
              </div>
              <div className="flex items-center gap-2 text-13 text-muted">
                <Lock className="w-4 h-4 text-accent shrink-0" aria-hidden="true" />
                <span>SHA-256 Audit Chain</span>
              </div>
            </div>
          </div>

          {/* Interactive Instrument Workbench */}
          <div className="lg:col-span-6">
            <SignalLineCard active className="p-5 sm:p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-border">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-12 uppercase tracking-wider text-muted">
                    Instrument Preview
                  </span>
                </div>
                <div
                  role="tablist"
                  aria-label="Instrument preview tabs"
                  className="inline-flex rounded-md bg-surface-2 border border-border p-1 gap-1"
                >
                  {(
                    [
                      ["gates", "Policy Gates"],
                      ["radar", "Scope Radar"],
                      ["evidence", "Evidence JSON"],
                    ] as const
                  ).map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      role="tab"
                      aria-selected={wbTab === id}
                      onClick={() => setWbTab(id)}
                      className={`px-2.5 py-1 rounded-sm text-12 font-medium transition-colors ${
                        wbTab === id
                          ? "bg-surface text-accent shadow-sm"
                          : "text-muted hover:text-text"
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {wbTab === "gates" && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between text-12">
                    <span className="font-mono text-muted">Policy Mode Simulator</span>
                    <div className="inline-flex rounded-sm border border-border bg-surface-2 p-0.5">
                      {(["controlled", "unrestricted"] as const).map((m) => (
                        <button
                          key={m}
                          type="button"
                          aria-pressed={simMode === m}
                          onClick={() => setSimMode(m)}
                          className={`px-2 py-0.5 rounded-sm font-mono capitalize ${
                            simMode === m ? "bg-surface text-accent" : "text-muted"
                          }`}
                        >
                          {m}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="space-y-1.5">
                    {POLICY_GATES.map((g) => {
                      const relaxed = simMode === "unrestricted" && g.relaxable;
                      return (
                        <div
                          key={g.gate}
                          className="px-3 py-2 rounded-sm bg-surface-2 border border-border flex items-center justify-between gap-2 text-12"
                        >
                          <div className="flex items-center gap-2 min-w-0">
                            <span className="font-mono text-accent shrink-0">{g.gate}</span>
                            <span className="truncate text-text">{g.name}</span>
                          </div>
                          <span
                            className={`font-mono shrink-0 ${
                              relaxed ? "text-sev-medium" : "text-accent"
                            }`}
                          >
                            {relaxed ? "RELAXED" : "ENFORCED"}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {wbTab === "radar" && (
                <div className="flex flex-col sm:flex-row items-center gap-6 py-2">
                  <svg
                    width="180"
                    height="180"
                    viewBox="0 0 200 200"
                    role="img"
                    aria-label="Scope radar visualization"
                    className="shrink-0"
                  >
                    <circle cx="100" cy="100" r="88" fill="none" stroke="var(--rx-border)" />
                    <circle cx="100" cy="100" r="58" fill="none" stroke="var(--rx-border)" />
                    <circle cx="100" cy="100" r="28" fill="none" stroke="var(--rx-border)" />
                    <g className="rx-radar-sweep">
                      <line
                        x1="100"
                        y1="100"
                        x2="100"
                        y2="12"
                        stroke="var(--rx-accent)"
                        strokeWidth="2"
                      />
                    </g>
                    <circle cx="100" cy="100" r="5" fill="var(--rx-accent)" />
                    <circle cx="148" cy="72" r="5" fill="var(--rx-sev-high)" />
                    <circle cx="64" cy="134" r="5" fill="var(--rx-sev-medium)" />
                    <circle cx="122" cy="146" r="5" fill="var(--rx-sev-uncertain)" />
                  </svg>
                  <div className="space-y-2.5 text-13 flex-1">
                    <div className="font-heading font-semibold text-16">
                      Live Telemetry &amp; Budget Ring
                    </div>
                    <p className="text-muted text-13">
                      Every worker lane streams redacted output over SSE with replayable state and
                      800ms hold-to-cancel protection.
                    </p>
                    <div className="flex flex-wrap gap-2 pt-1">
                      <SeverityBadge severity="high" />
                      <SeverityBadge severity="medium" />
                      <SeverityBadge severity="uncertain" />
                    </div>
                  </div>
                </div>
              )}

              {wbTab === "evidence" && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-12 font-mono text-muted">
                      NVD threshold: confidence &gt;= 0.85
                    </span>
                    <CopyButton value={SAMPLE_EVIDENCE} label="Copy JSON" />
                  </div>
                  <pre className="p-4 rounded-md bg-bg border border-border font-mono text-12 overflow-x-auto text-text leading-relaxed">
                    {SAMPLE_EVIDENCE}
                  </pre>
                </div>
              )}
            </SignalLineCard>
          </div>
        </section>

        {/* Section 2: Interactive 3-Plane Architecture */}
        <section id="architecture" className="border-t border-border bg-surface/40 py-14 sm:py-20">
          <div className="max-w-shell mx-auto px-4 sm:px-6 space-y-8">
            <div className="max-w-2xl space-y-2">
              <div className="text-12 font-mono uppercase tracking-wider text-accent">
                Three-Plane Separation
              </div>
              <h2 className="font-heading text-24 sm:text-32 font-semibold">
                Zero inbound ports to the execution VM.
              </h2>
              <p className="text-14 text-muted">
                Select a plane to inspect its isolation boundary and cryptographic controls.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              <div className="lg:col-span-5 space-y-3">
                {(Object.entries(PLANES) as Array<[PlaneId, (typeof PLANES)[PlaneId]]>).map(
                  ([id, item]) => {
                    const active = activePlane === id;
                    const Icon = item.Icon;
                    return (
                      <button
                        key={id}
                        type="button"
                        aria-pressed={active}
                        onClick={() => setActivePlane(id)}
                        className={`w-full text-left p-4 rounded-lg border transition-all duration-140 flex items-start gap-3.5 ${
                          active
                            ? "bg-surface border-accent shadow-[0_0_0_1px_var(--rx-accent)]"
                            : "bg-surface border-border hover:bg-surface-2/60"
                        }`}
                      >
                        <span className="w-9 h-9 rounded-md bg-surface-2 border border-border flex items-center justify-center text-accent shrink-0">
                          <Icon className="w-4 h-4" aria-hidden="true" />
                        </span>
                        <div>
                          <div className="font-heading text-16 font-semibold">{item.title}</div>
                          <div className="text-12 font-mono text-muted mt-0.5">{item.host}</div>
                        </div>
                      </button>
                    );
                  }
                )}
              </div>

              <SignalLineCard active className="lg:col-span-7 p-6 sm:p-8 space-y-4">
                <div className="flex items-center justify-between pb-3 border-b border-border">
                  <div>
                    <h3 className="font-heading text-20 font-semibold">{plane.title}</h3>
                    <div className="text-12 font-mono text-muted">{plane.host}</div>
                  </div>
                  <ShieldAlert className="w-5 h-5 text-accent" aria-hidden="true" />
                </div>
                <ul className="space-y-3">
                  {plane.invariants.map((inv) => (
                    <li key={inv} className="flex items-start gap-2.5 text-14">
                      <CheckCircle2
                        className="w-4 h-4 text-accent shrink-0 mt-1"
                        aria-hidden="true"
                      />
                      <span>{inv}</span>
                    </li>
                  ))}
                </ul>
              </SignalLineCard>
            </div>
          </div>
        </section>

        {/* Section 3: Assessment Levels */}
        <section id="levels" className="border-t border-border py-14 sm:py-20">
          <div className="max-w-shell mx-auto px-4 sm:px-6 space-y-8">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
              <div className="space-y-2">
                <div className="text-12 font-mono uppercase tracking-wider text-accent">
                  Bounded Execution
                </div>
                <h2 className="font-heading text-24 sm:text-32 font-semibold">
                  Three deterministic scan depths.
                </h2>
              </div>
              <Link to="/login" className="text-13 font-medium text-accent hover:underline">
                Sign in to launch an assessment →
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {[
                {
                  level: "Normal",
                  time: "~1-2 min",
                  budget: "4,000 tokens",
                  scope: "Passive TLS inspection, HTTP security headers, and cookie posture.",
                },
                {
                  level: "Moderate",
                  time: "~5 min",
                  budget: "10,000 tokens",
                  scope: "Adds passive technology & version fingerprinting with NVD matching.",
                },
                {
                  level: "Ultimate",
                  time: "~10 min",
                  budget: "20,000 tokens",
                  scope: "Full non-destructive baseline probe suite under 8-gate Policy Control.",
                },
              ].map((item) => (
                <SignalLineCard key={item.level} className="p-6 rx-card-interactive space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-heading text-20 font-semibold">{item.level}</span>
                    <span className="font-mono text-12 px-2.5 py-0.5 rounded-pill bg-surface-2 border border-border text-accent">
                      {item.time}
                    </span>
                  </div>
                  <p className="text-14 text-muted">{item.scope}</p>
                  <div className="pt-2 border-t border-border text-12 font-mono text-muted">
                    Hard cap: {item.budget}
                  </div>
                </SignalLineCard>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border py-6 px-4 sm:px-6 bg-surface/30">
        <div className="max-w-shell mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-13 text-muted">
          <span>ReconX Security Assessment Platform (SE331 Capstone)</span>
          <div className="flex items-center gap-5">
            <Link to="/login" className="hover:text-text">
              Sign In
            </Link>
            <Link to="/register" className="hover:text-text">
              Invite Registration
            </Link>
            <Link to="/forgot-password" className="hover:text-text">
              Account Recovery
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
