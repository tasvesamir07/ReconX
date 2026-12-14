"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  Users,
  Mail,
  UserPlus,
  CheckCircle2,
  AlertCircle,
  Key,
  ArrowRight,
  UserMinus,
  Shield,
  Building,
  Lock,
} from "lucide-react";
import { apiRequest, ReconXApiError } from "@/lib/api-client";
import { OrgMember, Organization, User } from "@/types";
import { formatDateTime } from "@/lib/utils";
import { Card } from "@/components/ui/card";
import { SkeletonTable } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { useToast } from "@/components/ui/toast";

export default function TeamManagementPage() {
  const router = useRouter();
  const { toast } = useToast();
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [currentOrgId, setCurrentOrgId] = useState<string>("");
  const [members, setMembers] = useState<OrgMember[]>([]);
  const [emailToInvite, setEmailToInvite] = useState("");
  const [roleToInvite, setRoleToInvite] = useState<"ADMIN" | "ANALYST" | "VIEWER">("ANALYST");
  const [acceptToken, setAcceptToken] = useState("");
  const [loading, setLoading] = useState(false);
  const [fetching, setFetching] = useState(true);
  const [revokingId, setRevokingId] = useState<string | null>(null);
  const [lastInviteLink, setLastInviteLink] = useState<{
    email: string;
    url: string;
    emailSent: boolean;
    subject: string;
    body: string;
  } | null>(null);
  const [inviteSubject, setInviteSubject] = useState("");
  const [inviteTemplate, setInviteTemplate] = useState(
    "Hello,\n\nYou have been invited to join our organization workspace on ReconX.\n\nClick this one-time verification link to accept and activate your access:\n{{INVITE_LINK}}\n\nNote: This link is restricted to your invited email address and can only be used once.\n\nBest regards,\nSecurity Operations Team"
  );

  async function loadData() {
    try {
      const sessionData = await apiRequest<{ user: User }>("/auth/me");
      if (sessionData.user.platform_role === "SUPER_ADMIN") {
        router.replace("/dashboard");
        return;
      }
      setCurrentUser(sessionData.user);
      const orgList = await apiRequest<Organization[]>("/organizations").catch(() => []);
      setOrgs(orgList);
      if (orgList.length > 0) {
        const activeId = currentOrgId || orgList[0].id;
        setCurrentOrgId(activeId);
        const memberList = await apiRequest<OrgMember[]>(`/organizations/${activeId}/members`);
        const filtered = memberList.filter((m) => m.email !== "admin@reconx.local");
        setMembers(filtered);
      } else {
        setMembers([]);
      }
    } catch (err: any) {
      if (err?.status === 401 || err?.statusCode === 401 || err?.code === "UNAUTHORIZED") {
        router.replace("/login");
        return;
      }
      console.error(err);
      setMembers([]);
    } finally {
      setFetching(false);
    }
  }

  useEffect(() => {
    loadData();
  }, [currentOrgId]);

  const activeOrg = orgs.find((o) => o.id === currentOrgId);
  const isOrgModerator =
    activeOrg?.role === "OWNER" ||
    activeOrg?.role === "ADMIN" ||
    currentUser?.platform_role === "MODERATOR";

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isOrgModerator) {
      toast({
        title: "Permission Denied",
        description: "Only an Organization Moderator or Admin can invite new members.",
        variant: "error",
      });
      return;
    }

    if (!currentOrgId) {
      toast({
        title: "No Organization Selected",
        description: "Please select an organization before sending invitations.",
        variant: "warning",
      });
      return;
    }
    setLoading(true);

    try {
      const effectiveSubject =
        inviteSubject.trim() || `Invitation to join ${activeOrg?.name || "ReconX"} on ReconX`;
      const res = await apiRequest<{
        email: string;
        email_sent?: boolean;
        invite_url?: string | null;
      }>(`/organizations/${currentOrgId}/invitations`, {
        method: "POST",
        body: JSON.stringify({
          email: emailToInvite,
          role: roleToInvite,
          custom_subject: effectiveSubject,
          custom_message: inviteTemplate,
        }),
      });
      const finalUrl = res.invite_url || "";
      const renderedBody = inviteTemplate.includes("{{INVITE_LINK}}")
        ? inviteTemplate.replace(/\{\{INVITE_LINK\}\}/g, finalUrl)
        : `${inviteTemplate.trim()}\n\nAccept your one-time invitation link:\n${finalUrl}`;
      setLastInviteLink({
        email: res.email,
        url: finalUrl,
        emailSent: Boolean(res.email_sent),
        subject: effectiveSubject,
        body: renderedBody,
      });
      toast({
        title: res.email_sent ? "Invitation Email Sent" : "One-Time Invite Link Ready",
        description: res.email_sent
          ? `Invitation sent to ${emailToInvite}. You can also open Outlook below.`
          : `Generated one-time link for ${emailToInvite}. Open Outlook or copy the link below.`,
        variant: "success",
      });
      setEmailToInvite("");
    } catch (err: any) {
      toast({
        title: "Invitation Failed",
        description: err instanceof ReconXApiError ? err.message : "Failed to send invitation.",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleAcceptInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);

    try {
      await apiRequest("/organizations/invitations/accept", {
        method: "POST",
        body: JSON.stringify({ token: acceptToken }),
      });
      toast({
        title: "Invitation Accepted",
        description: "You have successfully joined the organization workspace.",
        variant: "success",
      });
      setAcceptToken("");
      await loadData();
    } catch (err: any) {
      toast({
        title: "Acceptance Failed",
        description: err instanceof ReconXApiError ? err.message : "Failed to accept invitation token.",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleRevokeMember = async (member: OrgMember) => {
    if (!isOrgModerator) {
      toast({
        title: "Permission Denied",
        description: "Only Organization Moderators and Admins can revoke access.",
        variant: "error",
      });
      return;
    }

    if (member.role === "OWNER") {
      const ownerCount = members.filter((m) => m.role === "OWNER").length;
      if (ownerCount <= 1) {
        toast({
          title: "Cannot Revoke Owner",
          description: "An organization must retain at least one active Owner.",
          variant: "warning",
        });
        return;
      }
    }

    const confirmed = window.confirm(
      `Revoke access for ${member.display_name} (${member.email})? They will no longer be able to log in or access assessments under ${activeOrg?.name}.`
    );
    if (!confirmed) return;

    setRevokingId(member.user_id);
    try {
      await apiRequest(`/organizations/${currentOrgId}/members/${member.user_id}`, {
        method: "DELETE",
      });
      setMembers((prev) => prev.filter((m) => m.user_id !== member.user_id));
      toast({
        title: "Access Revoked",
        description: `${member.display_name}'s access has been terminated.`,
        variant: "success",
      });
    } catch (err: any) {
      toast({
        title: "Revocation Failed",
        description: err?.message || "Could not revoke member access.",
        variant: "error",
      });
    } finally {
      setRevokingId(null);
    }
  };

  if (fetching) {
    return (
      <div className="space-y-6 max-w-5xl mx-auto">
        <SkeletonTable rows={4} />
      </div>
    );
  }

  if (!currentUser || currentUser.platform_role === "SUPER_ADMIN") {
    return null;
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto animate-fade-in">
      {/* Title */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
            Team & Member Governance
          </h1>
          <p className="text-xs sm:text-sm text-zinc-400 mt-1 max-w-2xl">
            {isOrgModerator
              ? "Organization moderation controls: invite analysts, assign roles, and revoke member permissions."
              : "Organization team directory. View your organization's members and assigned roles."}
          </p>
        </div>
        {orgs.length > 1 && (
          <div className="flex items-center space-x-2 shrink-0">
            <span className="text-xs font-semibold text-zinc-400">Workspace:</span>
            <select
              value={currentOrgId}
              onChange={(e) => setCurrentOrgId(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl border border-white/10 bg-white/5 font-semibold text-zinc-200 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/40"
            >
              {orgs.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Freelancer notice if not in an org */}
      {orgs.length === 0 && !fetching && (
        <div className="p-8 rounded-2xl border border-white/10 dark-card text-center space-y-3 shadow-2xl transition-all duration-200">
          <div className="w-10 h-10 rounded-xl bg-white/5 border border-white/10 flex items-center justify-center mx-auto">
            <Building className="w-5 h-5 text-zinc-400" size={20} />
          </div>
          <h3 className="text-base font-bold text-white">Freelancer Mode Active</h3>
          <p className="text-xs sm:text-sm text-zinc-400 max-w-md mx-auto">
            You are operating in Freelancer / Solo mode. You are not currently part of a corporate organization. You can submit authorization requests directly and run scans independently.
          </p>
        </div>
      )}

      {/* Role Notice for Analysts */}
      {orgs.length > 0 && !isOrgModerator && (
        <div className="p-4 rounded-xl bg-white/5 border border-white/10 text-xs text-zinc-300 flex items-center space-x-2.5">
          <Lock className="w-4 h-4 text-zinc-400 shrink-0" size={18} />
          <span>
            <strong>Analyst View (Read-Only):</strong> You are an authorized Security Analyst in <strong>{activeOrg?.name}</strong>. Only the Organization Moderator can invite new members or revoke permissions.
          </span>
        </div>
      )}

      {/* Moderation Controls: Only visible to Organization Moderator / Admin */}
      {isOrgModerator ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Invite Member */}
          <div className="p-6 rounded-2xl border border-white/10 dark-card shadow-2xl space-y-4 transition-all duration-200 hover:border-white/15">
            <div className="flex items-center space-x-3 font-bold text-white text-sm sm:text-base">
              <div className="w-9 h-9 rounded-xl bg-[#C6F432]/10 border border-[#C6F432]/20 flex items-center justify-center shrink-0">
                <UserPlus className="w-5 h-5 text-[#C6F432]" size={20} />
              </div>
              <span>Invite Security Analyst</span>
            </div>
            <form onSubmit={handleInvite} className="space-y-3">
              <div>
                <label htmlFor="inviteEmail" className="block text-xs font-semibold text-zinc-300 mb-1">
                  Email Address
                </label>
                <input
                  id="inviteEmail"
                  type="email"
                  required
                  value={emailToInvite}
                  onChange={(e) => setEmailToInvite(e.target.value)}
                  placeholder="analyst@company.com"
                  className="w-full rounded-xl border border-white/10 bg-[#18181B] px-3.5 py-2 text-xs sm:text-sm text-white placeholder:text-zinc-500 focus:border-[#C6F432]/50 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/30 transition"
                />
              </div>
              <div>
                <label htmlFor="inviteRole" className="block text-xs font-semibold text-zinc-300 mb-1">
                  Assigned Workspace Role
                </label>
                <select
                  id="inviteRole"
                  value={roleToInvite}
                  onChange={(e: any) => setRoleToInvite(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-[#18181B] px-3.5 py-2 text-xs sm:text-sm text-white focus:border-[#C6F432]/50 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/30 transition"
                >
                  <option value="ANALYST">Security Analyst (Run Scans, View Reports)</option>
                  <option value="ADMIN">Organization Admin (Manage Scopes & Team)</option>
                  <option value="VIEWER">Viewer (Read-Only Deliverables)</option>
                </select>
              </div>
              <div className="p-3 rounded-xl bg-white/5 border border-white/10 text-xs space-y-1">
                <div className="text-zinc-400">
                  <span className="font-semibold text-zinc-200">From (Company / Sender):</span>{" "}
                  <span className="font-mono text-white">{currentUser?.email || "org-admin@company.com"}</span>
                </div>
                <div className="text-zinc-400">
                  <span className="font-semibold text-zinc-200">To (Invitee):</span>{" "}
                  <span className="font-mono text-[#C6F432]">{emailToInvite || "Enter recipient email above"}</span>
                </div>
              </div>
              <div>
                <label htmlFor="inviteSubject" className="block text-xs font-semibold text-zinc-300 mb-1">
                  Email Subject (Editable)
                </label>
                <input
                  id="inviteSubject"
                  type="text"
                  value={inviteSubject}
                  onChange={(e) => setInviteSubject(e.target.value)}
                  placeholder={`Invitation to join ${activeOrg?.name || "ReconX"} on ReconX`}
                  className="w-full rounded-xl border border-white/10 bg-[#18181B] px-3.5 py-2 text-xs sm:text-sm text-white placeholder:text-zinc-500 focus:border-[#C6F432]/50 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/30 transition"
                />
              </div>
              <div>
                <label htmlFor="inviteTemplate" className="block text-xs font-semibold text-zinc-300 mb-1">
                  Email Message Template (Editable, keeps {"{{INVITE_LINK}}"})
                </label>
                <textarea
                  id="inviteTemplate"
                  rows={5}
                  value={inviteTemplate}
                  onChange={(e) => setInviteTemplate(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-[#18181B] px-3.5 py-2 text-xs text-white placeholder:text-zinc-500 focus:border-[#C6F432]/50 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/30 transition"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full min-h-[40px] py-2.5 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] text-xs sm:text-sm font-semibold transition-all duration-200 shadow-[0_0_15px_rgba(198,244,50,0.25)] disabled:opacity-50"
              >
                {loading ? "Generating One-Time Link..." : "Generate One-Time Link & Send"}
              </button>
            </form>

            {lastInviteLink && (
              <div className="p-3.5 rounded-xl bg-[#C6F432]/10 border border-[#C6F432]/30 text-xs space-y-2.5">
                <div className="font-semibold text-[#C6F432] flex items-center gap-1.5">
                  <Mail className="w-4 h-4" size={18} />
                  <span>
                    {lastInviteLink.emailSent
                      ? `Email dispatched to ${lastInviteLink.email}`
                      : `One-Time Invite Ready for ${lastInviteLink.email}`}
                  </span>
                </div>
                {lastInviteLink.url && (
                  <>
                    <p className="text-[11px] text-zinc-300 leading-snug">
                      Restricted to <span className="font-mono text-white">{lastInviteLink.email}</span> and works <strong>once only</strong>.
                    </p>
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        readOnly
                        value={lastInviteLink.url}
                        aria-label="Invitation URL"
                        className="flex-1 font-mono text-[11px] rounded-lg bg-[#0B0B0C]/70 border border-white/15 px-2.5 py-1.5 text-zinc-200"
                      />
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard?.writeText(lastInviteLink.url);
                          toast({ title: "Copied", description: "Invite link copied to clipboard.", variant: "success" });
                        }}
                        className="min-h-[40px] px-3.5 py-2 rounded-lg bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-semibold text-xs sm:text-sm shrink-0 transition-all duration-200"
                      >
                        Copy Link
                      </button>
                    </div>
                    <div className="flex flex-wrap gap-2 pt-1">
                      <a
                        href={`https://outlook.office.com/mail/deeplink/compose?to=${encodeURIComponent(lastInviteLink.email)}&subject=${encodeURIComponent(lastInviteLink.subject)}&body=${encodeURIComponent(lastInviteLink.body)}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 py-1.5 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 border border-sky-400/35 text-sky-300 font-semibold text-xs transition"
                      >
                        <Mail className="w-4 h-4" />
                        <span>Open in Outlook (Web)</span>
                      </a>
                      <a
                        href={`mailto:${encodeURIComponent(lastInviteLink.email)}?subject=${encodeURIComponent(lastInviteLink.subject)}&body=${encodeURIComponent(lastInviteLink.body)}`}
                        className="inline-flex items-center gap-1.5 min-h-[38px] px-3.5 py-1.5 rounded-lg bg-white/10 hover:bg-white/15 border border-white/15 text-white font-semibold text-xs transition"
                      >
                        <Mail className="w-4 h-4" />
                        <span>Open Desktop Mail / Outlook</span>
                      </a>
                    </div>
                  </>
                )}
              </div>
            )}
          </div>

          {/* Accept Token */}
          <div className="p-6 rounded-2xl border border-white/10 dark-card shadow-2xl space-y-4 transition-all duration-200 hover:border-white/15">
            <div className="flex items-center space-x-3 font-bold text-white text-sm sm:text-base">
              <div className="w-9 h-9 rounded-xl bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center shrink-0">
                <Key className="w-5 h-5 text-cyan-400" size={20} />
              </div>
              <span>Redeem Workspace Invitation</span>
            </div>
            <form onSubmit={handleAcceptInvite} className="space-y-3">
              <div>
                <label htmlFor="acceptToken" className="block text-xs font-semibold text-zinc-300 mb-1">
                  64-Character Invitation Token
                </label>
                <input
                  id="acceptToken"
                  type="text"
                  required
                  value={acceptToken}
                  onChange={(e) => setAcceptToken(e.target.value)}
                  placeholder="Paste token received via email..."
                  className="w-full font-mono text-xs rounded-xl border border-white/10 bg-[#18181B] px-3.5 py-2 text-white placeholder:text-zinc-500 focus:border-[#C6F432]/50 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/30 transition"
                />
              </div>
              <p className="text-[11px] text-zinc-500 leading-relaxed font-sans">
                Accepting an invitation binds an account to this organization workspace.
              </p>
              <button
                type="submit"
                disabled={loading}
                className="w-full min-h-[40px] py-2.5 rounded-xl border border-white/15 bg-white/5 hover:bg-white/10 text-white text-xs sm:text-sm font-semibold transition-all duration-200 disabled:opacity-50"
              >
                {loading ? "Joining..." : "Join Organization Workspace"}
              </button>
            </form>
          </div>
        </div>
      ) : null}

      {/* Active Members Table */}
      <div className="rounded-2xl border border-white/10 dark-card shadow-2xl overflow-hidden">
        <div className="p-5 border-b border-white/10 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-xl bg-white/5 border border-white/10 flex items-center justify-center shrink-0">
              <Users className="w-5 h-5 text-[#C6F432]" size={20} />
            </div>
            <div>
              <h3 className="font-bold text-white text-sm sm:text-base">
                Members of {activeOrg ? activeOrg.name : "Workspace"}
              </h3>
              <p className="text-zinc-400 text-xs mt-0.5">Active operators and analysts under this tenant</p>
            </div>
          </div>
          <span className="text-xs font-mono font-semibold text-zinc-300 bg-white/5 px-3 py-1 rounded-lg border border-white/10">
            {members.length} Member{members.length === 1 ? "" : "s"}
          </span>
        </div>

        {fetching ? (
          <div className="p-6">
            <SkeletonTable rows={3} />
          </div>
        ) : members.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No Members Registered"
            description="Invite colleagues or analysts to collaborate on authorized assessments."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm text-zinc-200 min-w-[700px]">
              <thead className="bg-white/[0.02] text-zinc-400 border-b border-white/10 font-semibold text-xs uppercase tracking-wider font-mono">
                <tr>
                  <th className="px-6 py-3.5">User</th>
                  <th className="px-6 py-3.5">Email</th>
                  <th className="px-6 py-3.5">Role</th>
                  <th className="px-6 py-3.5">Joined At</th>
                  {isOrgModerator && <th className="px-6 py-3.5 text-right">Moderator Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {members.map((member) => (
                  <tr key={member.id} className="hover:bg-white/5 transition-all duration-200">
                    <td className="px-6 py-4 font-semibold text-white flex items-center space-x-2.5">
                      <div className="w-7 h-7 rounded-lg bg-[#18181B] text-[#C6F432] border border-white/15 flex items-center justify-center text-[10px] font-bold shrink-0">
                        {member.display_name.slice(0, 2).toUpperCase()}
                      </div>
                      <span className="truncate max-w-[160px]">{member.display_name}</span>
                    </td>
                    <td className="px-6 py-4 font-mono text-xs text-zinc-400">{member.email}</td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border font-mono ${
                          member.role === "OWNER"
                            ? "bg-purple-500/10 text-purple-400 border-purple-500/30"
                            : member.role === "ADMIN"
                            ? "bg-cyan-500/10 text-cyan-400 border-cyan-500/30"
                            : member.role === "ANALYST"
                            ? "bg-[#C6F432]/10 text-[#C6F432] border border-[#C6F432]/30"
                            : "bg-white/5 text-zinc-300 border border-white/10"
                        }`}
                      >
                        {member.role === "OWNER" ? "ORGANIZATION MODERATOR" : member.role}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-xs font-mono text-zinc-400">
                      {formatDateTime(member.joined_at)}
                    </td>
                    {isOrgModerator && (
                      <td className="px-6 py-4 text-right">
                        {member.user_id !== currentUser?.id && (
                          <button
                            onClick={() => handleRevokeMember(member)}
                            disabled={revokingId === member.user_id}
                            className="inline-flex items-center space-x-1.5 min-h-[40px] px-3 py-2 rounded-lg border border-red-500/30 bg-red-500/10 hover:bg-red-500/20 text-red-400 text-xs sm:text-sm font-semibold transition-all duration-200 disabled:opacity-40"
                            title="Revoke member access permanently"
                          >
                            <UserMinus className="w-4 h-4" size={18} />
                            <span>{revokingId === member.user_id ? "Revoking..." : "Revoke Access"}</span>
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
