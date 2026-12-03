import React, { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, Clock, ScanSearch, ShieldCheck } from "lucide-react";
import {
  ApiError,
  apiRequest,
  ApprovedDomainPublic,
  ScanCreateRequest,
  ScanPublic,
} from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/primitives/Button";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

const LEVEL_CARDS: Array<{
  id: NonNullable<ScanCreateRequest["level"]>;
  title: string;
  duration: string;
  description: string;
}> = [
  {
    id: "normal",
    title: "Normal",
    duration: "~1-2 min",
    description: "Passive TLS, security headers, and cookie posture checks.",
  },
  {
    id: "moderate",
    title: "Moderate",
    duration: "~5 min",
    description: "Adds passive technology & version fingerprinting across approved paths.",
  },
  {
    id: "ultimate",
    title: "Ultimate",
    duration: "~10 min",
    description: "Full non-destructive baseline probe suite under 8-gate Policy Controller.",
  },
];

export function NewScanPage() {
  const [domains, setDomains] = useState<ApprovedDomainPublic[]>([]);
  const [loadingDomains, setLoadingDomains] = useState(true);
  const [selectedDomainId, setSelectedDomainId] = useState("");
  const [targetUrl, setTargetUrl] = useState("");
  const [level, setLevel] = useState<NonNullable<ScanCreateRequest["level"]>>("normal");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [queuedScan, setQueuedScan] = useState<ScanPublic | null>(null);

  useEffect(() => {
    apiRequest<ApprovedDomainPublic[]>("/domains")
      .then((rows) => {
        const active = rows.filter(
          (d) => !d.revoked_at && new Date(d.expires_at).getTime() > Date.now()
        );
        setDomains(active);
        if (active[0]) {
          setSelectedDomainId(active[0].id);
          setTargetUrl(`https://${active[0].domain}/`);
        }
      })
      .catch(() => undefined)
      .finally(() => setLoadingDomains(false));
  }, []);

  const selectedDomain = useMemo(
    () => domains.find((d) => d.id === selectedDomainId) ?? null,
    [domains, selectedDomainId]
  );

  const scopeValidation = useMemo(() => {
    if (!selectedDomain || !targetUrl.trim()) return { valid: false, message: "" };
    try {
      const parsed = new URL(targetUrl.trim());
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
        return { valid: false, message: "Only http:// or https:// URLs are permitted." };
      }
      const host = parsed.hostname.toLowerCase();
      const allowed = selectedDomain.domain.toLowerCase();
      if (host !== allowed && !host.endsWith(`.${allowed}`)) {
        return {
          valid: false,
          message: `Host '${host}' is outside approved domain '${allowed}'.`,
        };
      }
      return { valid: true, message: `In scope for ${selectedDomain.domain}` };
    } catch {
      return { valid: false, message: "Enter a valid URL." };
    }
  }, [selectedDomain, targetUrl]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDomainId) return;
    setError(null);
    setSubmitting(true);
    try {
      const scan = await apiRequest<ScanPublic>("/scans", {
        method: "POST",
        body: JSON.stringify({
          approved_domain_id: selectedDomainId,
          target_url: targetUrl.trim(),
          level,
        }),
      });
      setQueuedScan(scan);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to enqueue scan.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="font-heading text-24 sm:text-32 font-semibold tracking-tight">
            Launch Security Assessment
          </h1>
          <p className="text-14 text-muted">
            Target URLs are validated against Moderator-approved scope and DNS-pinned at intake.
          </p>
        </div>

        {loadingDomains ? (
          <Skeleton className="h-48 w-full" />
        ) : domains.length === 0 ? (
          <SignalLineCard className="p-6 space-y-3">
            <div className="text-16 font-heading font-semibold">No Approved Domains Active</div>
            <p className="text-14 text-muted">
              Submit an authorization letter and wait for Moderator approval before launching a scan.
            </p>
            <Link to="/dashboard/authorizations">
              <Button variant="primary">Go to Authorizations</Button>
            </Link>
          </SignalLineCard>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-6">
            {error && (
              <div
                role="alert"
                className="p-3 rounded-md border border-sev-critical/40 bg-sev-critical/10 text-13 text-sev-critical flex items-center gap-2"
              >
                <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}

            <SignalLineCard active={submitting} className="p-6 space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label htmlFor="scan-domain" className="block text-13 font-medium">
                    Approved Domain Scope
                  </label>
                  <select
                    id="scan-domain"
                    value={selectedDomainId}
                    onChange={(e) => {
                      const nextId = e.target.value;
                      setSelectedDomainId(nextId);
                      const found = domains.find((d) => d.id === nextId);
                      if (found) setTargetUrl(`https://${found.domain}/`);
                    }}
                    className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-13"
                  >
                    {domains.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.domain}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="scan-url" className="block text-13 font-medium">
                    Target URL
                  </label>
                  <input
                    id="scan-url"
                    type="url"
                    required
                    value={targetUrl}
                    onChange={(e) => setTargetUrl(e.target.value)}
                    placeholder="https://app.company.com/…"
                    className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-13"
                  />
                  {scopeValidation.message && (
                    <div
                      className={`text-12 flex items-center gap-1.5 ${
                        scopeValidation.valid ? "text-accent" : "text-sev-critical"
                      }`}
                    >
                      <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>{scopeValidation.message}</span>
                    </div>
                  )}
                </div>
              </div>
            </SignalLineCard>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {LEVEL_CARDS.map((card) => {
                const active = level === card.id;
                return (
                  <button
                    key={card.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setLevel(card.id)}
                    className={`text-left rounded-lg border p-5 transition-[border-color,background-color] duration-140 ${
                      active
                        ? "bg-surface border-accent shadow-[0_0_0_1px_var(--rx-accent)]"
                        : "bg-surface border-border hover:bg-surface-2/60"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-heading text-16 font-semibold">{card.title}</span>
                      <span className="inline-flex items-center gap-1 text-12 font-mono text-muted">
                        <Clock className="w-3.5 h-3.5" aria-hidden="true" />
                        {card.duration}
                      </span>
                    </div>
                    <p className="text-13 text-muted mt-2">{card.description}</p>
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-4">
              <Button type="submit" loading={submitting} disabled={!scopeValidation.valid}>
                <ScanSearch className="w-4 h-4" aria-hidden="true" />
                <span>Enqueue Assessment</span>
              </Button>
            </div>
          </form>
        )}

        {queuedScan && (
          <SignalLineCard active className="p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="w-5 h-5 text-accent" aria-hidden="true" />
              <div>
                <div className="text-14 font-medium">
                  Assessment Queued · Position #{queuedScan.queue_position ?? 1}
                </div>
                <div className="text-12 font-mono text-muted">
                  Pinned IPs: {queuedScan.pinned_ips.join(", ")} · ID: {queuedScan.id}
                </div>
              </div>
            </div>
            <Link to={`/dashboard/scans/${queuedScan.id}`}>
              <Button variant="primary">Open Live Monitor</Button>
            </Link>
          </SignalLineCard>
        )}
      </div>
    </AppShell>
  );
}
