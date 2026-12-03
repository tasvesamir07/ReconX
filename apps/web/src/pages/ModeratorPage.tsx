import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Clock, ExternalLink, Shield } from "lucide-react";
import {
  ApiError,
  apiRequest,
  ApprovedDomainPublic,
  AuthorizationPublic,
  ModeratorReviewRequest,
} from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import { Button, HoldButton } from "@/components/primitives/Button";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

export function ModeratorPage() {
  const [queue, setQueue] = useState<AuthorizationPublic[]>([]);
  const [domains, setDomains] = useState<ApprovedDomainPublic[]>([]);
  const [selected, setSelected] = useState<AuthorizationPublic | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [scopeDomains, setScopeDomains] = useState("");
  const [scopePaths, setScopePaths] = useState("/");
  const [expiresDays, setExpiresDays] = useState(30);
  const [note, setNote] = useState("");
  const [checkSigner, setCheckSigner] = useState(false);
  const [checkScope, setCheckScope] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [q, d] = await Promise.all([
        apiRequest<AuthorizationPublic[]>("/moderator/queue"),
        apiRequest<ApprovedDomainPublic[]>("/domains"),
      ]);
      setQueue(q);
      setDomains(d);
      if (q[0]) {
        setSelected(q[0]);
        setScopeDomains(q[0].submitted_domains.join(", "));
        setScopePaths(q[0].submitted_paths.join(", "));
      } else {
        setSelected(null);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load Moderator workspace.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const submitDecision = async (decision: ModeratorReviewRequest["decision"]) => {
    if (!selected) return;
    if (decision === "approve" && (!checkSigner || !checkScope)) {
      setActionError("Complete both verification checklist items before approving.");
      return;
    }
    if (note.trim().length < 5) {
      setActionError("Reviewer note (minimum 5 characters) is required.");
      return;
    }
    setActionError(null);
    setSubmitting(true);
    try {
      await apiRequest<AuthorizationPublic>(`/moderator/authorizations/${selected.id}/review`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          reviewer_note: note.trim(),
          approved_domains: scopeDomains
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          allowed_paths: scopePaths
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          expires_in_days: expiresDays,
        }),
      });
      setNote("");
      setCheckSigner(false);
      setCheckScope(false);
      await loadWorkspace();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.detail : "Review submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRevoke = async (domainId: string) => {
    await apiRequest(`/moderator/domains/${domainId}/revoke`, {
      method: "POST",
      body: JSON.stringify({ reason: "Revoked by Moderator from scope workspace." }),
    });
    await loadWorkspace();
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h1 className="font-heading text-24 sm:text-32 font-semibold tracking-tight">
              Moderator Review Workspace
            </h1>
            <p className="text-14 text-muted">
              Verify authorization letters, resolve AI-flagged mismatches, set domain scope/expiry,
              or revoke active domains.
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-pill border border-border bg-surface text-12 font-mono">
            <Shield className="w-3.5 h-3.5 text-accent" aria-hidden="true" />
            <span>{queue.length} Pending</span>
          </span>
        </div>

        {loading ? (
          <Skeleton className="h-64 w-full" />
        ) : error ? (
          <div className="p-4 rounded-md border border-sev-critical/40 bg-sev-critical/10 text-14 text-sev-critical">
            {error}
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* SLA Queue */}
            <SignalLineCard className="lg:col-span-4 p-4 space-y-3">
              <h2 className="font-heading text-16 font-semibold">Review Queue</h2>
              {queue.length === 0 ? (
                <p className="text-13 text-muted">Queue clear. No pending letters.</p>
              ) : (
                <div className="space-y-2">
                  {queue.map((item) => {
                    const active = selected?.id === item.id;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => {
                          setSelected(item);
                          setScopeDomains(item.submitted_domains.join(", "));
                          setScopePaths(item.submitted_paths.join(", "));
                        }}
                        className={`w-full text-left p-3 rounded-md border transition-colors ${
                          active
                            ? "bg-surface-2 border-accent/60"
                            : "bg-surface border-border hover:bg-surface-2/60"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-14 font-medium truncate">
                            {item.submitted_company}
                          </span>
                          {Boolean(item.ai_extracted?.has_flags) && <SeverityBadge severity="medium" />}
                        </div>
                        <div className="flex items-center gap-1.5 text-12 font-mono text-muted mt-1">
                          <Clock className="w-3 h-3" aria-hidden="true" />
                          <span>{new Date(item.created_at).toLocaleDateString()}</span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </SignalLineCard>

            {/* Review Workspace */}
            <SignalLineCard active={Boolean(selected)} className="lg:col-span-8 p-6 space-y-5">
              {!selected ? (
                <p className="text-14 text-muted">Select a pending authorization to review.</p>
              ) : (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border">
                    <div>
                      <h2 className="font-heading text-20 font-semibold">
                        {selected.submitted_company}
                      </h2>
                      <div className="text-12 font-mono text-muted">ID: {selected.id}</div>
                    </div>
                    {selected.signed_letter_url && (
                      <a
                        href={selected.signed_letter_url}
                        target="_blank"
                        rel="noreferrer"
                        className="min-h-[36px] px-3 rounded-md border border-border bg-surface-2 text-13 font-medium inline-flex items-center gap-1.5 hover:border-accent/60"
                      >
                        <span>Download Signed Letter</span>
                        <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
                      </a>
                    )}
                  </div>

                  {/* Extracted vs Submitted Comparison */}
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-13 border-collapse">
                      <thead>
                        <tr className="border-b border-border text-muted">
                          <th className="py-2 pr-4">Field</th>
                          <th className="py-2 pr-4">Client Form</th>
                          <th className="py-2">AI Extracted</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border/60">
                        <tr>
                          <td className="py-2 pr-4 font-medium">Company</td>
                          <td className="py-2 pr-4">{selected.submitted_company}</td>
                          <td className="py-2 font-mono">
                            {String(selected.ai_extracted?.extracted_company ?? "Not detected")}
                          </td>
                        </tr>
                        <tr>
                          <td className="py-2 pr-4 font-medium">Signer</td>
                          <td className="py-2 pr-4">{selected.submitted_signer}</td>
                          <td className="py-2 font-mono">
                            {String(selected.ai_extracted?.extracted_signer ?? "Not detected")}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>

                  {/* Scope Editor */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div className="sm:col-span-2 space-y-1.5">
                      <label htmlFor="mod-domains" className="block text-13 font-medium">
                        Approved Domains
                      </label>
                      <input
                        id="mod-domains"
                        value={scopeDomains}
                        onChange={(e) => setScopeDomains(e.target.value)}
                        className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-13"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label htmlFor="mod-expiry" className="block text-13 font-medium">
                        Expiry (Days)
                      </label>
                      <input
                        id="mod-expiry"
                        type="number"
                        min={1}
                        max={365}
                        value={expiresDays}
                        onChange={(e) => setExpiresDays(Number(e.target.value))}
                        className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-13"
                      />
                    </div>
                  </div>

                  {/* Mandatory Checklist */}
                  <div className="space-y-2 p-3 rounded-md bg-surface-2 border border-border text-13">
                    <label className="flex items-center gap-2.5 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checkSigner}
                        onChange={(e) => setCheckSigner(e.target.checked)}
                        className="w-4 h-4 accent-[var(--rx-accent)]"
                      />
                      <span>Verified authorized signer identity matches letter</span>
                    </label>
                    <label className="flex items-center gap-2.5 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checkScope}
                        onChange={(e) => setCheckScope(e.target.checked)}
                        className="w-4 h-4 accent-[var(--rx-accent)]"
                      />
                      <span>Verified domains &amp; expiry match written authorization</span>
                    </label>
                  </div>

                  {actionError && (
                    <div
                      role="alert"
                      className="p-3 rounded-md border border-sev-critical/40 bg-sev-critical/10 text-13 text-sev-critical flex items-center gap-2"
                    >
                      <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                      <span>{actionError}</span>
                    </div>
                  )}

                  <div className="space-y-3 pt-2 border-t border-border">
                    <label htmlFor="mod-note" className="block text-13 font-medium">
                      Reviewer Note (Required)
                    </label>
                    <textarea
                      id="mod-note"
                      rows={2}
                      value={note}
                      onChange={(e) => setNote(e.target.value)}
                      placeholder="Record verification rationale…"
                      className="w-full p-3 rounded-md bg-surface-2 border border-border text-14"
                    />
                    <div className="flex flex-wrap items-center gap-3">
                      <Button
                        variant="primary"
                        loading={submitting}
                        onClick={() => void submitDecision("approve")}
                      >
                        Approve Scope
                      </Button>
                      <Button
                        variant="secondary"
                        loading={submitting}
                        onClick={() => void submitDecision("request_info")}
                      >
                        Request Info
                      </Button>
                      <Button
                        variant="danger"
                        loading={submitting}
                        onClick={() => void submitDecision("reject")}
                      >
                        Reject Letter
                      </Button>
                    </div>
                  </div>
                </>
              )}
            </SignalLineCard>
          </div>
        )}

        {/* Active Domains & Revocation */}
        <SignalLineCard className="p-6 space-y-4">
          <h2 className="font-heading text-20 font-semibold">Approved Domains Store</h2>
          {domains.length === 0 ? (
            <p className="text-13 text-muted">No approved domains.</p>
          ) : (
            <div className="space-y-2.5">
              {domains.map((d) => (
                <div
                  key={d.id}
                  className="p-3 rounded-md bg-surface-2 border border-border flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <div className="font-mono text-14 font-medium">{d.domain}</div>
                    <div className="text-12 text-muted">
                      Expires {new Date(d.expires_at).toLocaleDateString()} · Paths:{" "}
                      {d.allowed_paths.join(", ")}
                    </div>
                  </div>
                  {d.revoked_at ? (
                    <SeverityBadge severity="critical" />
                  ) : (
                    <HoldButton
                      label="Revoke Domain"
                      holdingLabel="Revoking…"
                      onConfirm={() => void handleRevoke(d.id)}
                    />
                  )}
                </div>
              ))}
            </div>
          )}
        </SignalLineCard>
      </div>
    </AppShell>
  );
}
