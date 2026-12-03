import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, FileUp, ShieldAlert, Upload } from "lucide-react";
import { ApiError, apiRequest, ApprovedDomainPublic, AuthorizationPublic } from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/primitives/Button";
import { SeverityBadge } from "@/components/primitives/SeverityBadge";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

export function AuthorizationsPage() {
  const [authorizations, setAuthorizations] = useState<AuthorizationPublic[]>([]);
  const [domains, setDomains] = useState<ApprovedDomainPublic[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [company, setCompany] = useState("");
  const [signer, setSigner] = useState("");
  const [domainsInput, setDomainsInput] = useState("");
  const [pathsInput, setPathsInput] = useState("/");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [latestCreated, setLatestCreated] = useState<AuthorizationPublic | null>(null);

  const loadData = useCallback(async () => {
    setLoadingList(true);
    setListError(null);
    try {
      const [authRows, domainRows] = await Promise.all([
        apiRequest<AuthorizationPublic[]>("/authorizations"),
        apiRequest<ApprovedDomainPublic[]>("/domains"),
      ]);
      setAuthorizations(authRows);
      setDomains(domainRows);
    } catch (err) {
      setListError(
        err instanceof ApiError ? err.detail : "Could not load authorizations."
      );
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setSubmitError("Attach a PDF, PNG, JPEG, or TXT authorization letter.");
      return;
    }
    setSubmitError(null);
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("submitted_company", company);
      fd.append("submitted_signer", signer);
      fd.append("submitted_domains", domainsInput);
      fd.append("submitted_paths", pathsInput || "/");
      fd.append("letter", file);

      const created = await apiRequest<AuthorizationPublic>("/authorizations", {
        method: "POST",
        body: fd,
      });
      setLatestCreated(created);
      setFile(null);
      setCompany("");
      setSigner("");
      setDomainsInput("");
      await loadData();
    } catch (err) {
      setSubmitError(err instanceof ApiError ? err.detail : "Upload failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="font-heading text-24 sm:text-32 font-semibold tracking-tight">
            Scope Authorizations
          </h1>
          <p className="text-14 text-muted">
            Upload signed authorization letters. AI extracts letter fields and flags mismatches for
            Moderator verification.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <SignalLineCard active={submitting} className="lg:col-span-7 p-6 space-y-5">
            <h2 className="font-heading text-20 font-semibold">Submit Authorization Letter</h2>
            {submitError && (
              <div
                role="alert"
                aria-live="polite"
                className="p-3 rounded-md border border-sev-critical/40 bg-sev-critical/10 text-13 text-sev-critical flex items-start gap-2"
              >
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{submitError}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label htmlFor="auth-company" className="block text-13 font-medium">
                    Company Name
                  </label>
                  <input
                    id="auth-company"
                    required
                    value={company}
                    onChange={(e) => setCompany(e.target.value)}
                    placeholder="Acme Corp…"
                    className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border text-14"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="auth-signer" className="block text-13 font-medium">
                    Authorized Signer
                  </label>
                  <input
                    id="auth-signer"
                    required
                    value={signer}
                    onChange={(e) => setSigner(e.target.value)}
                    placeholder="CISO / VP Engineering…"
                    className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border text-14"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label htmlFor="auth-domains" className="block text-13 font-medium">
                    Target Domains (comma-separated)
                  </label>
                  <input
                    id="auth-domains"
                    required
                    value={domainsInput}
                    onChange={(e) => setDomainsInput(e.target.value)}
                    placeholder="app.company.com, api.company.com…"
                    className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-13"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="auth-paths" className="block text-13 font-medium">
                    Allowed Paths
                  </label>
                  <input
                    id="auth-paths"
                    value={pathsInput}
                    onChange={(e) => setPathsInput(e.target.value)}
                    placeholder="/, /api…"
                    className="w-full min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-13"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="auth-file" className="block text-13 font-medium">
                  Authorization Letter (PDF, PNG, JPEG, TXT — max 10 MB)
                </label>
                <label
                  htmlFor="auth-file"
                  className="flex flex-col items-center justify-center gap-2 p-6 rounded-md border border-dashed border-border bg-surface-2 hover:border-accent/60 transition-colors cursor-pointer text-center"
                >
                  <FileUp className="w-6 h-6 text-accent" aria-hidden="true" />
                  <span className="text-13 text-text">
                    {file ? file.name : "Choose authorization file…"}
                  </span>
                  <input
                    id="auth-file"
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.txt"
                    className="sr-only"
                    onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                  />
                </label>
              </div>

              <Button type="submit" loading={submitting} className="w-full sm:w-auto">
                <Upload className="w-4 h-4" aria-hidden="true" />
                <span>Submit for Moderator Review</span>
              </Button>
            </form>
          </SignalLineCard>

          {/* Live AI Extraction & Mismatch Panel */}
          <SignalLineCard className="lg:col-span-5 p-6 space-y-4">
            <h2 className="font-heading text-20 font-semibold">AI Extraction &amp; Mismatches</h2>
            {!latestCreated ? (
              <p className="text-13 text-muted">
                Submit a letter to inspect extracted company, signer, domains, expiry date, and any
                form-vs-letter discrepancies flagged for the Moderator.
              </p>
            ) : (
              <div className="space-y-3 text-13">
                <div className="flex items-center justify-between">
                  <span className="text-muted">Extraction Check</span>
                  {latestCreated.ai_extracted?.has_flags ? (
                    <SeverityBadge severity="medium" />
                  ) : (
                    <span className="inline-flex items-center gap-1 text-accent font-medium">
                      <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                      Fields Matched
                    </span>
                  )}
                </div>
                {Array.isArray(latestCreated.ai_extracted?.mismatches) &&
                  latestCreated.ai_extracted.mismatches.length > 0 && (
                    <div className="p-3 rounded-md bg-sev-medium/10 border border-sev-medium/40 space-y-1.5">
                      <div className="font-medium text-sev-medium flex items-center gap-1.5">
                        <ShieldAlert className="w-4 h-4" aria-hidden="true" />
                        <span>Flagged Mismatches</span>
                      </div>
                      {(
                        latestCreated.ai_extracted.mismatches as Array<{
                          field: string;
                          submitted: string;
                          extracted: string;
                        }>
                      ).map((m) => (
                        <div key={m.field} className="font-mono text-12">
                          {m.field}: form=&quot;{m.submitted}&quot; vs letter=&quot;{m.extracted}
                          &quot;
                        </div>
                      ))}
                    </div>
                  )}
              </div>
            )}
          </SignalLineCard>
        </div>

        {/* Authorization Status & Approved Domains */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <SignalLineCard className="p-6 space-y-4">
            <h2 className="font-heading text-20 font-semibold">Submitted Authorizations</h2>
            {loadingList ? (
              <div className="space-y-2">
                <Skeleton className="h-12 w-full" />
                <Skeleton className="h-12 w-full" />
              </div>
            ) : listError ? (
              <div className="text-13 text-sev-critical">{listError}</div>
            ) : authorizations.length === 0 ? (
              <p className="text-13 text-muted">No authorization requests submitted yet.</p>
            ) : (
              <div className="space-y-2.5">
                {authorizations.map((a) => (
                  <div
                    key={a.id}
                    className="p-3 rounded-md bg-surface-2 border border-border flex items-center justify-between gap-3"
                  >
                    <div className="min-w-0">
                      <div className="text-14 font-medium truncate">{a.submitted_company}</div>
                      <div className="text-12 font-mono text-muted truncate">
                        {a.submitted_domains.join(", ")}
                      </div>
                    </div>
                    <span className="text-12 font-mono uppercase px-2.5 py-1 rounded-pill border border-border bg-surface text-text">
                      {a.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </SignalLineCard>

          <SignalLineCard className="p-6 space-y-4">
            <h2 className="font-heading text-20 font-semibold">Approved Domains</h2>
            {loadingList ? (
              <Skeleton className="h-12 w-full" />
            ) : domains.length === 0 ? (
              <p className="text-13 text-muted">No approved domains active.</p>
            ) : (
              <div className="space-y-2.5">
                {domains.map((d) => {
                  const daysLeft = Math.max(
                    0,
                    Math.ceil((new Date(d.expires_at).getTime() - Date.now()) / 86400000)
                  );
                  const pct = Math.min(100, Math.round((daysLeft / 30) * 100));
                  return (
                    <div
                      key={d.id}
                      className="p-3 rounded-md bg-surface-2 border border-border space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-13 font-medium">{d.domain}</span>
                        <span className="text-12 font-mono text-muted">
                          {d.revoked_at ? "REVOKED" : `${daysLeft}d left`}
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-pill bg-border overflow-hidden">
                        <div
                          className={`h-full ${d.revoked_at ? "bg-sev-critical" : "bg-accent"}`}
                          style={{ width: `${d.revoked_at ? 100 : pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </SignalLineCard>
        </div>
      </div>
    </AppShell>
  );
}
