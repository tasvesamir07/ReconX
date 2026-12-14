"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Inbox, Trash2, XCircle } from "lucide-react";
import { apiRequest } from "@/lib/api-client";
import { User } from "@/types";
import { formatDateTime } from "@/lib/utils";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { SkeletonTable } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { useToast } from "@/components/ui/toast";

interface DeletionRequestItem {
  id: string;
  scan_id: string;
  scan_target: string;
  organization_id: string | null;
  requested_by: string;
  requester_name: string;
  requester_email: string;
  status: "pending" | "approved" | "rejected";
  reason: string | null;
  reviewed_by: string | null;
  reviewer_name: string | null;
  reviewed_at: string | null;
  created_at: string | null;
}

export default function ModeratorRequestsPage() {
  const router = useRouter();
  const { toast } = useToast();
  const [deletionRequests, setDeletionRequests] = useState<DeletionRequestItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<"all" | "pending" | "approved" | "rejected">("all");
  const [rejectModal, setRejectModal] = useState<DeletionRequestItem | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [submittingId, setSubmittingId] = useState<string | null>(null);

  async function loadRequests() {
    try {
      const sessionData = await apiRequest<{ user: User }>("/auth/me");
      if (
        sessionData.user.platform_role !== "MODERATOR" &&
        sessionData.user.platform_role !== "SUPER_ADMIN"
      ) {
        router.replace("/dashboard");
        return;
      }
      const data = await apiRequest<DeletionRequestItem[]>("/moderation/deletion-requests");
      setDeletionRequests(Array.isArray(data) ? data : []);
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
    loadRequests();
  }, []);

  const handleDecision = async (
    reqId: string,
    decision: "approved" | "rejected",
    reason?: string
  ) => {
    setSubmittingId(reqId);
    try {
      await apiRequest(`/moderation/deletion-requests/${reqId}/decision`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          reason: reason?.trim() || undefined,
        }),
      });
      toast({
        title: decision === "approved" ? "Assessment Deleted" : "Deletion Request Rejected",
        description:
          decision === "approved"
            ? "The assessment has been permanently deleted."
            : "The analyst has been notified of the rejection.",
        variant: decision === "approved" ? "success" : "info",
      });
      setRejectModal(null);
      setRejectReason("");
      await loadRequests();
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("reconx_notifications_refresh"));
      }
    } catch (err: any) {
      toast({
        title: "Action Failed",
        description: err?.message || "Could not process deletion request.",
        variant: "error",
      });
    } finally {
      setSubmittingId(null);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-64 bg-surface rounded-lg animate-pulse" />
        <SkeletonTable rows={4} />
      </div>
    );
  }

  const pendingCount = deletionRequests.filter((r) => r.status === "pending").length;
  const filtered =
    filter === "all"
      ? deletionRequests
      : deletionRequests.filter((r) => r.status === filter);

  return (
    <div className="space-y-6 animate-in">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-ink tracking-tight">
            Scan Deletion Requests
          </h1>
          <p className="text-xs sm:text-sm text-muted mt-1">
            Review analyst requests to delete completed or recorded assessments.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {(["all", "pending", "approved", "rejected"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold capitalize border transition ${
                filter === tab
                  ? "bg-[#C6F432] text-[#0B0B0C] border-[#C6F432]"
                  : "bg-surface border-line text-muted hover:text-ink"
              }`}
            >
              {tab}
              {tab === "pending" ? ` (${pendingCount})` : ""}
            </button>
          ))}
        </div>
      </div>

      <Card className="p-0 overflow-hidden">
        <div className="px-5 py-4 border-b border-line flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Inbox size={18} className="w-[18px] h-[18px] text-[#C6F432]" />
            <h2 className="text-sm sm:text-base font-bold text-ink">
              Deletion Approval Queue
            </h2>
          </div>
          <Badge variant={pendingCount > 0 ? "warning" : "neutral"}>
            {pendingCount} Pending
          </Badge>
        </div>

        {filtered.length === 0 ? (
          <div className="p-10">
            <EmptyState
              icon={CheckCircle2}
              title="No Deletion Requests"
              description={
                filter === "all"
                  ? "No analysts have requested scan deletions yet."
                  : `No ${filter} deletion requests found.`
              }
            />
          </div>
        ) : (
          <div className="divide-y divide-line">
            {filtered.map((dr) => (
              <div
                key={dr.id}
                className="p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 hover:bg-white/[0.02] transition"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-bold text-ink">
                      {dr.scan_target}
                    </span>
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
                    Requested by{" "}
                    <span className="text-ink font-medium">{dr.requester_name}</span>
                    {dr.requester_email ? ` (${dr.requester_email})` : ""} •{" "}
                    {dr.created_at ? formatDateTime(dr.created_at) : ""}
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
                      loading={submittingId === dr.id}
                      onClick={() => handleDecision(dr.id, "approved")}
                      className="min-h-[38px] text-xs font-semibold"
                    >
                      <Trash2 size={14} className="w-[14px] h-[14px] mr-1.5" />
                      Accept &amp; Delete
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={submittingId === dr.id}
                      onClick={() => {
                        setRejectModal(dr);
                        setRejectReason("");
                      }}
                      className="min-h-[38px] text-xs font-semibold text-red-400 hover:text-red-300"
                    >
                      <XCircle size={14} className="w-[14px] h-[14px] mr-1.5" />
                      Reject
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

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
              handleDecision(rejectModal.id, "rejected", rejectReason);
            }}
            className="space-y-4"
          >
            <div>
              <label
                htmlFor="rejectReasonInput"
                className="block text-xs font-semibold text-ink mb-1.5"
              >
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
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setRejectModal(null)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                loading={submittingId === rejectModal.id}
              >
                Confirm Rejection
              </Button>
            </div>
          </form>
        )}
      </Dialog>
    </div>
  );
}
