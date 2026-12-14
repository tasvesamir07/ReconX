"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Shield,
  CheckCircle2,
  XCircle,
  AlertCircle,
  FileText,
  ArrowRight,
  Scan,
  ShieldAlert,
  Globe,
  ExternalLink,
  Download,
} from "lucide-react";
import { API_BASE_URL, apiRequest } from "@/lib/api-client";
import { AuthorizationRequest, User } from "@/types";
import { formatDateTime } from "@/lib/utils";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { SkeletonTable } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { useToast } from "@/components/ui/toast";

export default function ModeratorQueuePage() {
  const router = useRouter();
  const { toast } = useToast();
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [requests, setRequests] = useState<AuthorizationRequest[]>([]);
  const [deletionRequests, setDeletionRequests] = useState<any[]>([]);
  const [docsByAuth, setDocsByAuth] = useState<Record<string, any[]>>({});
  const [loading, setLoading] = useState(true);
  const [decisionModal, setDecisionModal] = useState<AuthorizationRequest | null>(null);
  const [decision, setDecision] = useState<"approved" | "rejected" | "info_requested">("approved");
  const [modAllowSubdomains, setModAllowSubdomains] = useState(false);
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [rejectModal, setRejectModal] = useState<any | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [delSubmittingId, setDelSubmittingId] = useState<string | null>(null);

  async function loadData() {
    try {
      const sessionData = await apiRequest<{ user: User }>("/auth/me");
      if (sessionData.user.platform_role !== "MODERATOR") {
        router.replace("/dashboard");
        return;
      }
      setCurrentUser(sessionData.user);
      const [pendingData, delReqData] = await Promise.all([
        apiRequest<AuthorizationRequest[]>("/moderation/authorizations"),
        apiRequest<any[]>("/moderation/deletion-requests").catch(() => []),
      ]);
      setRequests(pendingData);
      setDeletionRequests(Array.isArray(delReqData) ? delReqData : []);
      const docEntries = await Promise.all(
        (pendingData || []).map(async (r) => {
          const docs = await apiRequest<any[]>(`/authorizations/${r.id}/documents`).catch(() => []);
          return [r.id, docs] as const;
        })
      );
      setDocsByAuth(Object.fromEntries(docEntries));
    } catch (err: any) {
      if (err?.status === 401 || err?.statusCode === 401 || err?.code === "UNAUTHORIZED") {
        router.replace("/login");
        return;
      }
      if (err?.status === 403 || err?.statusCode === 403 || err?.code === "FORBIDDEN") {
        router.replace("/dashboard");
        return;
      }
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  const handleDeletionDecision = async (reqId: string, delDecision: "approved" | "rejected", delReason?: string) => {
    setDelSubmittingId(reqId);
    try {
      await apiRequest(`/moderation/deletion-requests/${reqId}/decision`, {
        method: "POST",
        body: JSON.stringify({
          decision: delDecision,
          reason: delReason?.trim() || undefined,
        }),
      });
      toast({
        title: delDecision === "approved" ? "Assessment Deleted" : "Deletion Request Rejected",
        description:
          delDecision === "approved"
            ? "The assessment has been permanently deleted."
            : "The analyst has been notified of the rejection.",
        variant: delDecision === "approved" ? "success" : "info",
      });
      setRejectModal(null);
      setRejectReason("");
      loadData();
    } catch (err: any) {
      toast({
        title: "Action Failed",
        description: err?.message || "Could not process deletion request.",
        variant: "error",
      });
    } finally {
      setDelSubmittingId(null);
    }
  };

  const handleDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!decisionModal) return;
    setSubmitting(true);

    try {
      await apiRequest(`/moderation/authorizations/${decisionModal.id}/decision`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          reason,
          approved_domains: decisionModal.requested_scope.domains,
          allow_subdomains: modAllowSubdomains,
        }),
      });
      toast({
        title: `Scope ${decision.toUpperCase()}`,
        description: `Decision recorded for ${decisionModal.company_name}.`,
        variant: decision === "approved" ? "success" : "info",
      });
      setDecisionModal(null);
      setReason("");
      if (typeof window !== "undefined") {
        window.dispatchEvent(new Event("reconx_scope_moderated"));
      }
      await loadData();
    } catch (err: any) {
      toast({
        title: "Decision Failed",
        description: err.message || "Could not record moderator decision.",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 max-w-5xl mx-auto">
        <SkeletonTable rows={3} />
      </div>
    );
  }

  if (currentUser?.platform_role !== "MODERATOR") {
    return null;
  }

  return (
    <div className="space-y-8 max-w-5xl mx-auto animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-ink tracking-tight">Compliance Moderator Queue</h1>
        <p className="text-muted text-sm mt-1">
          Review authorization letters, company identity, and approve target domain scope.
        </p>
      </div>

      {/* Info Callout */}
      <Card className="p-5 space-y-2 transition-all duration-200">
        <div className="flex items-center space-x-2.5 text-accent text-xs font-semibold uppercase tracking-wider">
          <div className="w-9 h-9 rounded-xl bg-accent/10 border border-accent/20 flex items-center justify-center shrink-0">
            <Shield className="w-5 h-5 text-accent" size={20} />
          </div>
          <span>Moderator Governance & Separation of Duties</span>
        </div>
        <p className="text-xs text-muted leading-relaxed">
          • <strong>Audit Authority:</strong> Your responsibility as a Compliance Moderator is to inspect company ownership letters and approve or reject target domain scopes.
        </p>
        <p className="text-xs text-muted leading-relaxed">
          • <strong>Separation of Duties (Section 09):</strong> Compliance Moderators audit and approve scopes, but <strong>do not launch security assessments</strong>. Scans are executed by authorized <strong>Security Analysts</strong> once scopes are approved.
        </p>
        <p className="text-xs text-warning leading-relaxed">
          • <strong>4-Eyes Principle:</strong> You cannot approve authorization requests you personally submitted. Another Compliance Moderator or Super Admin must review them.
        </p>
      </Card>

      <Card className="overflow-hidden">
        <div className="p-5 border-b border-line flex items-center space-x-3">
          <div className="w-9 h-9 rounded-xl bg-accent/10 border border-accent/20 flex items-center justify-center shrink-0">
            <FileText className="w-5 h-5 text-accent" size={20} />
          </div>
          <h3 className="font-semibold text-ink text-base">Pending Authorization Submissions</h3>
        </div>

        {loading ? (
          <div className="p-6">
            <SkeletonTable rows={3} />
          </div>
        ) : requests.length === 0 ? (
          <EmptyState
            icon={Shield}
            title="Moderation Queue Clear"
            description="There are currently no authorization requests awaiting compliance review."
          />
        ) : (
          <div className="divide-y divide-line/60">
            {requests.map((req) => {
              const isSelfSubmitted = currentUser?.id === req.requested_by;

              return (
                <div key={req.id} className="p-6 space-y-4 hover:bg-white/[0.02] transition-all duration-200">
                  <div className="flex items-center justify-between">
                    <h4 className="font-semibold text-ink text-lg">{req.company_name}</h4>
                    <span className="text-xs text-muted">Submitted {formatDateTime(req.created_at)}</span>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs text-muted">
                    <div>
                      <span className="text-subtle">Authorized Contact: </span>
                      <span className="text-ink font-medium">
                        {req.employee_name} ({req.contact_email})
                      </span>
                    </div>
                    <div>
                      <span className="text-subtle">Requested Domains: </span>
                      <span className="font-mono text-accent">
                        {req.requested_scope.domains.join(", ")}
                      </span>
                      {req.requested_scope.allow_subdomains && (
                        <span className="ml-1 text-[11px] text-muted">(+ wildcard subdomains)</span>
                      )}
                    </div>
                  </div>

                  {req.ai_flags && req.ai_flags.length > 0 && (
                    <div className="p-3 rounded-lg bg-warning/10 border border-warning/20 text-xs text-warning space-y-1">
                      <strong className="block font-semibold">Advisory AI Document Validation:</strong>
                      {req.ai_flags.map((f, i) => (
                        <div key={i}>• {f.message}</div>
                      ))}
                    </div>
                  )}

                  {/* Uploaded Authorization Documents Viewer */}
                  <div className="p-4 rounded-xl bg-canvas border border-line space-y-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-ink flex items-center gap-2">
                        <FileText className="w-4 h-4 text-[#C6F432]" size={18} />
                        <span>Submitted Authorization Documents ({(docsByAuth[req.id] || []).length})</span>
                      </span>
                      <span className="text-[11px] font-mono text-muted">
                        AI Status: {req.ai_extraction_status || "pending"}
                      </span>
                    </div>

                    {(docsByAuth[req.id] || []).length === 0 ? (
                      <div className="text-xs text-amber-400">
                        No authorization document was uploaded with this submission yet.
                      </div>
                    ) : (
                      <div className="space-y-2">
                        {(docsByAuth[req.id] || []).map((doc) => (
                          <div
                            key={doc.id}
                            className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-lg bg-elevated border border-line text-xs"
                          >
                            <div className="space-y-0.5 min-w-0">
                              <div className="font-semibold text-ink truncate">{doc.original_filename}</div>
                              <div className="text-[11px] text-muted font-mono truncate">
                                {doc.detected_mime_type} • {Math.max(1, Math.round((doc.file_size || 0) / 1024))} KB • SHA-256: {String(doc.sha256_hash || "").slice(0, 12)}...
                              </div>
                            </div>
                            <div className="flex items-center gap-2 shrink-0">
                              <a
                                href={`${API_BASE_URL}/authorizations/${req.id}/documents/${doc.id}/download?inline=1`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 py-2 rounded-lg bg-[#C6F432] text-[#0B0B0C] font-semibold text-xs sm:text-sm hover:bg-[#B5E327] transition-all duration-200"
                              >
                                <ExternalLink className="w-4 h-4" size={18} />
                                <span>View Document</span>
                              </a>
                              <a
                                href={`${API_BASE_URL}/authorizations/${req.id}/documents/${doc.id}/download`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center justify-center gap-1 min-h-[40px] min-w-[40px] px-3 py-2 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-ink font-semibold text-xs sm:text-sm transition-all duration-200"
                                title="Download file"
                              >
                                <Download className="w-4 h-4" size={18} />
                              </a>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {isSelfSubmitted && (
                    <div className="p-3 rounded-lg bg-danger/10 border border-danger/20 text-xs text-danger flex items-center space-x-2">
                      <ShieldAlert className="w-5 h-5 flex-shrink-0" size={20} />
                      <span>
                        <strong>Conflict of Interest Guard:</strong> You submitted this request. Under ReconX policy, another Moderator or Super Admin must review it.
                      </span>
                    </div>
                  )}

                  <div className="pt-2 flex justify-end">
                    {isSelfSubmitted ? (
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled
                        className="min-h-[40px] text-xs sm:text-sm font-semibold transition-all duration-200"
                      >
                        Self-Submitted (Awaiting Another Moderator)
                      </Button>
                    ) : (
                      <Button
                        variant="primary"
                        size="sm"
                        className="min-h-[40px] text-xs sm:text-sm font-semibold transition-all duration-200"
                        onClick={() => {
                          setDecisionModal(req);
                          setModAllowSubdomains(Boolean(req.requested_scope?.allow_subdomains));
                          setReason("");
                        }}
                      >
                        Review & Decide Scope
                      </Button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {/* Scan Deletion Requests (#requests) */}
      <Card id="requests" className="p-0 overflow-hidden scroll-mt-20">
        <div className="px-5 py-4 border-b border-line flex items-center justify-between">
          <div>
            <h2 className="text-sm sm:text-base font-bold text-ink">Scan Deletion Requests</h2>
            <p className="text-xs text-muted mt-0.5">
              Analysts must request moderator approval before deleting completed or recorded assessments.
            </p>
          </div>
          <Badge variant={deletionRequests.some((d) => d.status === "pending") ? "warning" : "success"}>
            {deletionRequests.filter((d) => d.status === "pending").length} Pending
          </Badge>
        </div>

        {deletionRequests.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={CheckCircle2}
              title="No Deletion Requests"
              description="No analysts have requested scan deletions."
            />
          </div>
        ) : (
          <div className="divide-y divide-line">
            {deletionRequests.map((dr) => (
              <div
                key={dr.id}
                className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-white/[0.02] transition"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-bold text-ink">{dr.scan_target}</span>
                    <Badge
                      variant={
                        dr.status === "pending"
                          ? "warning"
                          : dr.status === "approved"
                          ? "success"
                          : "danger"
                      }
                    >
                      {dr.status.toUpperCase()}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted">
                    Requested by <span className="text-ink font-medium">{dr.requester_name}</span>
                    {dr.requester_email ? ` (${dr.requester_email})` : ""} • {formatDateTime(dr.created_at)}
                  </div>
                  {dr.reason && (
                    <div className="text-xs text-muted italic mt-1">
                      Reason: &ldquo;{dr.reason}&rdquo;
                    </div>
                  )}
                </div>

                {dr.status === "pending" && (
                  <div className="flex items-center gap-2 shrink-0">
                    <Button
                      variant="primary"
                      size="sm"
                      loading={delSubmittingId === dr.id}
                      onClick={() => handleDeletionDecision(dr.id, "approved")}
                      className="min-h-[38px] text-xs font-semibold"
                    >
                      Accept &amp; Delete
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={delSubmittingId === dr.id}
                      onClick={() => {
                        setRejectModal(dr);
                        setRejectReason("");
                      }}
                      className="min-h-[38px] text-xs font-semibold text-red-400 hover:text-red-300"
                    >
                      Reject
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Reject Deletion Request Dialog */}
      <Dialog
        open={!!rejectModal}
        onOpenChange={(open) => !open && setRejectModal(null)}
        title={`Reject Deletion: ${rejectModal?.scan_target || ""}`}
        description="Optionally provide a reason explaining why this scan must be retained."
        size="sm"
      >
        {rejectModal && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleDeletionDecision(rejectModal.id, "rejected", rejectReason);
            }}
            className="space-y-4"
          >
            <div>
              <label htmlFor="rejectReasonInput" className="block text-xs font-semibold text-ink mb-1.5">
                Rejection Reason (Optional)
              </label>
              <textarea
                id="rejectReasonInput"
                rows={3}
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="e.g., Audit evidence must be retained until compliance sign-off..."
                className="w-full rounded-lg border border-line bg-elevated px-3 py-2 text-sm text-ink placeholder:text-subtle focus:outline-none focus:border-accent"
              />
            </div>
            <div className="flex items-center justify-end space-x-2 pt-2 border-t border-line">
              <Button type="button" variant="ghost" size="sm" onClick={() => setRejectModal(null)}>
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                loading={delSubmittingId === rejectModal.id}
              >
                Confirm Rejection
              </Button>
            </div>
          </form>
        )}
      </Dialog>

      {/* Decision Dialog */}
      <Dialog
        open={!!decisionModal}
        onOpenChange={(open) => !open && setDecisionModal(null)}
        title={`Review Scope: ${decisionModal?.company_name || ""}`}
        description="Verify target domain ownership and record your formal compliance decision."
        size="md"
      >
        {decisionModal && (
          <form onSubmit={handleDecision} className="space-y-4">
            <div>
              <label htmlFor="decisionSelect" className="block text-xs font-semibold text-ink mb-1.5">Compliance Decision</label>
              <select
                id="decisionSelect"
                value={decision}
                onChange={(e: any) => setDecision(e.target.value)}
                className="w-full rounded-lg border border-line bg-elevated px-3 py-2 text-sm text-ink focus:outline-none focus:border-accent"
              >
                <option value="approved">Approve Target Scope & Expiry</option>
                <option value="rejected">Reject Submission</option>
                <option value="info_requested">Request Additional Information</option>
              </select>
            </div>

            {decision === "approved" && (
              <div className="p-3 rounded-lg bg-canvas border border-line space-y-1">
                <label htmlFor="modAllowSubdomains" className="flex items-center space-x-2 text-xs text-ink cursor-pointer select-none">
                  <input
                    id="modAllowSubdomains"
                    type="checkbox"
                    checked={modAllowSubdomains}
                    onChange={(e) => setModAllowSubdomains(e.target.checked)}
                    className="rounded border-line bg-elevated text-accent focus:ring-accent"
                  />
                  <span>Authorize Wildcard Subdomains (*.{decisionModal.requested_scope.domains.join(", *.")})</span>
                </label>
                <span className="text-[11px] text-muted block pl-5">
                  Allows security analysts to target any subdomain under the approved parent domain(s).
                </span>
              </div>
            )}

            <div>
              <label htmlFor="decisionReason" className="block text-xs font-semibold text-ink mb-1.5">
                Mandatory Review Reason / Audit Note
              </label>
              <textarea
                id="decisionReason"
                required
                minLength={5}
                rows={3}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="State reason for decision (e.g., Company contact verified via registry)..."
                className="w-full rounded-lg border border-line bg-elevated px-3 py-2 text-sm text-ink placeholder:text-subtle focus:outline-none focus:border-accent"
              />
            </div>

            <div className="flex items-center justify-end space-x-3 pt-3 border-t border-line">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setDecisionModal(null)}
                className="min-h-[40px] text-xs sm:text-sm font-semibold transition-all duration-200"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                loading={submitting}
                className="min-h-[40px] text-xs sm:text-sm font-semibold transition-all duration-200"
              >
                Confirm Decision
              </Button>
            </div>
          </form>
        )}
      </Dialog>
    </div>
  );
}
