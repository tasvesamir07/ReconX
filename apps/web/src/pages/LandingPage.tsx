import { Link } from "react-router-dom";
import { Activity, FileCheck2, Lock, ShieldCheck } from "lucide-react";
import { Button } from "@/components/primitives/Button";
import { SignalLineCard } from "@/components/primitives/SignalLineCard";
import { ThemeSwitcher } from "@/components/primitives/ThemeSwitcher";

const GUARANTEES = [
  {
    title: "Moderator-Verified Scope",
    description:
      "Every target domain requires a signed authorization letter, AI consistency check, and human Moderator approval before a job can queue.",
    Icon: FileCheck2,
  },
  {
    title: "Deterministic 8-Gate Policy",
    description:
      "No shell strings. Every probe runs as an argv list inside an ephemeral, rootless Docker worker with pinned-IP egress rules.",
    Icon: ShieldCheck,
  },
  {
    title: "Evidence-Cited Reports",
    description:
      "Findings cite immutable evidence IDs, flag uncertain signals in violet, and match NVD versions only above the confidence threshold.",
    Icon: Lock,
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-bg text-text flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-md focus:bg-accent focus:text-accent-ink"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-border/80 bg-bg/90 backdrop-blur-md">
        <div className="max-w-shell mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="w-8 h-8 rounded-md bg-accent/15 border border-accent/40 flex items-center justify-center text-accent">
              <Activity className="w-4 h-4" aria-hidden="true" />
            </span>
            <span className="font-heading font-semibold text-16 tracking-tight">ReconX</span>
          </Link>

          <div className="flex items-center gap-3">
            <ThemeSwitcher />
            <Link
              to="/login"
              className="min-h-[44px] px-4 rounded-md bg-accent text-accent-ink text-14 font-medium inline-flex items-center justify-center hover:opacity-95 transition-opacity"
            >
              Sign In
            </Link>
          </div>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="flex-1 focus:outline-none">
        <section className="max-w-shell mx-auto px-4 sm:px-6 py-16 sm:py-24 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-6">
            <h1 className="font-heading text-32 sm:text-44 font-semibold tracking-tight text-text">
              Authorization-first web security assessments, backed by deterministic evidence.
            </h1>
            <p className="text-16 text-muted max-w-2xl">
              ReconX is an invite-only assessment platform. Clients upload authorization letters,
              Moderators enforce scope and expiry, and isolated Linux workers execute non-destructive
              checks under an 8-gate Python Policy Controller.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link to="/login">
                <Button variant="primary" size="lg">
                  Access Operator Console
                </Button>
              </Link>
              <Link to="/register">
                <Button variant="secondary" size="lg">
                  Accept Invite Token
                </Button>
              </Link>
            </div>
          </div>

          <div className="lg:col-span-5">
            <SignalLineCard active className="p-6 space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-12 font-mono uppercase tracking-wider text-muted">
                  Execution Architecture
                </span>
                <span className="text-12 font-mono text-accent">Outbound Poller</span>
              </div>
              <div className="space-y-2.5 text-13 font-mono">
                <div className="p-3 rounded-sm bg-surface-2 border border-border flex justify-between">
                  <span className="text-muted">Worker Isolation</span>
                  <span className="text-text">--cap-drop=ALL</span>
                </div>
                <div className="p-3 rounded-sm bg-surface-2 border border-border flex justify-between">
                  <span className="text-muted">Egress Policy</span>
                  <span className="text-text">Pinned Target IP Only</span>
                </div>
                <div className="p-3 rounded-sm bg-surface-2 border border-border flex justify-between">
                  <span className="text-muted">Audit Ledger</span>
                  <span className="text-text">SHA-256 Hash Chain</span>
                </div>
              </div>
            </SignalLineCard>
          </div>
        </section>

        <section className="border-t border-border bg-surface/40">
          <div className="max-w-shell mx-auto px-4 sm:px-6 py-14 grid grid-cols-1 md:grid-cols-3 gap-6">
            {GUARANTEES.map(({ title, description, Icon }) => (
              <SignalLineCard key={title} className="p-6 space-y-3">
                <div className="w-10 h-10 rounded-md bg-surface-2 border border-border flex items-center justify-center text-accent">
                  <Icon className="w-5 h-5" aria-hidden="true" />
                </div>
                <h2 className="font-heading text-20 font-semibold text-text">{title}</h2>
                <p className="text-14 text-muted">{description}</p>
              </SignalLineCard>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-border py-6 px-4 sm:px-6">
        <div className="max-w-shell mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-13 text-muted">
          <span>ReconX Security Assessment Platform (SE331 Capstone)</span>
          <div className="flex items-center gap-4">
            <Link to="/login" className="hover:text-text">
              Sign In
            </Link>
            <Link to="/register" className="hover:text-text">
              Invite Registration
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
