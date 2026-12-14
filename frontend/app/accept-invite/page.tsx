"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ShieldCheck,
  Building,
  CheckCircle2,
  AlertCircle,
  Lock,
  ArrowRight,
  LogOut,
  Loader2,
  Mail,
} from "lucide-react";
import { apiRequest, ReconXApiError } from "@/lib/api-client";
import { ThemeToggleButton } from "@/components/theme-provider";
import { User } from "@/types";

interface InvitationPreview {
  organization_id: string;
  organization_name: string;
  invited_email: string;
  role: string;
  status: "valid" | "expired" | "accepted" | "revoked";
  expires_at: string;
}

function AcceptInviteContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = (searchParams.get("token") || "").trim();

  const [loading, setLoading] = useState(true);
  const [accepting, setAccepting] = useState(false);
  const [switchingAccount, setSwitchingAccount] = useState(false);
  const [preview, setPreview] = useState<InvitationPreview | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [acceptError, setAcceptError] = useState<string | null>(null);
  const [accepted, setAccepted] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!token) {
        setPreviewError("No invitation token was provided in this link.");
        setLoading(false);
        return;
      }

      try {
        const [invPreview, sessionData] = await Promise.all([
          apiRequest<InvitationPreview>(
            `/organizations/invitations/preview?token=${encodeURIComponent(token)}`
          ),
          apiRequest<{ user: User }>("/auth/me").catch(() => null),
        ]);
        if (!active) return;
        setPreview(invPreview);
        setCurrentUser(sessionData?.user || null);

        if (invPreview.status === "valid") {
          const inviteReturnPath = `/accept-invite?token=${encodeURIComponent(token)}`;
          if (!sessionData?.user) {
            // Take invited user straight to Sign Up with their invited email pre-filled
            router.replace(
              `/register?redirect=${encodeURIComponent(inviteReturnPath)}&email=${encodeURIComponent(invPreview.invited_email)}`
            );
            return;
          }
          if (sessionData.user.email.toLowerCase() === invPreview.invited_email.toLowerCase()) {
            // Auto-accept membership when signed in with the matching invited email
            setAccepting(true);
            try {
              await apiRequest("/organizations/invitations/accept", {
                method: "POST",
                body: JSON.stringify({ token }),
              });
              if (!active) return;
              setAccepted(true);
              setTimeout(() => {
                router.push("/dashboard/team");
              }, 1000);
            } catch (acceptErr: any) {
              if (!active) return;
              setAcceptError(
                acceptErr instanceof ReconXApiError
                  ? acceptErr.message
                  : "Unable to accept invitation. Please verify your account email."
              );
            } finally {
              if (active) setAccepting(false);
            }
          }
        }
      } catch (err: any) {
        if (!active) return;
        setPreviewError(
          err instanceof ReconXApiError
            ? err.message
            : "This invitation link is invalid or could not be verified."
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [token]);

  const returnPath = `/accept-invite?token=${encodeURIComponent(token)}`;
  const emailMatches =
    Boolean(currentUser && preview) &&
    currentUser!.email.toLowerCase() === preview!.invited_email.toLowerCase();

  const handleAccept = async () => {
    if (!token) return;
    setAccepting(true);
    setAcceptError(null);
    try {
      await apiRequest("/organizations/invitations/accept", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
      setAccepted(true);
      setTimeout(() => {
        router.push("/dashboard/team");
      }, 1200);
    } catch (err: any) {
      setAcceptError(
        err instanceof ReconXApiError
          ? err.message
          : "Unable to accept invitation. Please verify your account email."
      );
    } finally {
      setAccepting(false);
    }
  };

  const handleSignOutAndSwitch = async () => {
    setSwitchingAccount(true);
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // Proceed to login even if session already expired
    }
    router.push(`/login?redirect=${encodeURIComponent(returnPath)}`);
  };

  return (
    <div className="w-full max-w-md dark-card rounded-2xl p-6 sm:p-8 space-y-6 shadow-2xl border border-white/10">
      <div className="flex items-center justify-between pb-3 border-b border-white/10">
        <Link href="/" className="inline-flex items-center gap-2 text-white font-semibold text-sm">
          <div className="w-8 h-8 rounded-lg bg-[#18181B] border border-white/15 text-[#C6F432] flex items-center justify-center">
            <ShieldCheck className="w-4 h-4" aria-hidden="true" />
          </div>
          <span>ReconX</span>
        </Link>
        <ThemeToggleButton className="w-8 h-8 rounded-lg" />
      </div>

      {loading ? (
        <div className="py-10 flex flex-col items-center justify-center space-y-3 text-zinc-400 text-sm">
          <Loader2 className="w-6 h-6 animate-spin text-[#C6F432]" />
          <span>Verifying organization invitation...</span>
        </div>
      ) : previewError || !preview ? (
        <div className="space-y-4 text-center py-4">
          <div className="w-12 h-12 rounded-2xl bg-red-500/10 border border-red-500/30 text-red-400 flex items-center justify-center mx-auto">
            <AlertCircle className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-serif font-bold text-white">Invalid Invitation Link</h1>
          <p className="text-xs text-zinc-400 leading-relaxed">{previewError}</p>
          <Link
            href="/login"
            className="inline-flex items-center justify-center gap-2 w-full py-2.5 px-4 rounded-xl bg-[#C6F432] text-[#0B0B0C] font-bold text-sm"
          >
            <span>Go to Sign In</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      ) : preview.status !== "valid" ? (
        <div className="space-y-4 text-center py-4">
          <div className="w-12 h-12 rounded-2xl bg-amber-500/10 border border-amber-500/30 text-amber-400 flex items-center justify-center mx-auto">
            <AlertCircle className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-serif font-bold text-white">
            Invitation {preview.status === "accepted" ? "Already Accepted" : preview.status === "expired" ? "Expired" : "Revoked"}
          </h1>
          <p className="text-xs text-zinc-400 leading-relaxed">
            {preview.status === "accepted"
              ? `This one-time invitation link for ${preview.organization_name} has already been used and is permanently invalidated.`
              : `This invitation for ${preview.organization_name} is ${preview.status}. Please ask your organization administrator for a fresh link.`}
          </p>
          <Link
            href={currentUser ? "/dashboard/team" : "/login"}
            className="inline-flex items-center justify-center gap-2 w-full py-2.5 px-4 rounded-xl bg-white/10 hover:bg-white/15 text-white font-semibold text-sm transition"
          >
            <span>{currentUser ? "Open Team Console" : "Go to Sign In"}</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      ) : accepted ? (
        <div className="space-y-4 text-center py-6">
          <div className="w-12 h-12 rounded-2xl bg-[#C6F432]/15 border border-[#C6F432]/40 text-[#C6F432] flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <h1 className="text-xl font-serif font-bold text-white">Access Granted</h1>
          <p className="text-xs text-zinc-400">
            You have joined <span className="text-white font-semibold">{preview.organization_name}</span> as{" "}
            <span className="text-[#C6F432] font-mono">{preview.role}</span>. Redirecting to Team Console...
          </p>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="space-y-2 text-center">
            <div className="w-12 h-12 rounded-2xl bg-[#C6F432]/15 border border-[#C6F432]/30 text-[#C6F432] flex items-center justify-center mx-auto">
              <Building className="w-6 h-6" />
            </div>
            <h1 className="text-2xl font-serif font-bold text-white">Organization Invitation</h1>
            <p className="text-xs text-zinc-400">
              You have been invited to join{" "}
              <span className="text-white font-semibold">{preview.organization_name}</span> as{" "}
              <span className="text-[#C6F432] font-mono font-semibold">{preview.role}</span>.
            </p>
          </div>

          <div className="p-3.5 rounded-xl bg-white/5 border border-white/10 text-xs space-y-1">
            <div className="flex items-center gap-1.5 text-zinc-400">
              <Mail className="w-3.5 h-3.5 text-[#C6F432]" />
              <span>Authorized Email Address:</span>
            </div>
            <div className="font-mono font-semibold text-white pl-5">{preview.invited_email}</div>
          </div>

          {!currentUser ? (
            <div className="space-y-3">
              <p className="text-xs text-zinc-400 text-center leading-relaxed">
                Sign in or create an account using <span className="text-white font-mono">{preview.invited_email}</span> to
                unlock access. Other email addresses will be denied.
              </p>
              <Link
                href={`/login?redirect=${encodeURIComponent(returnPath)}`}
                className="flex items-center justify-center gap-2 w-full py-2.5 px-4 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-bold text-sm transition"
              >
                <span>Sign In to Accept</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href={`/register?redirect=${encodeURIComponent(returnPath)}&email=${encodeURIComponent(preview.invited_email)}`}
                className="flex items-center justify-center gap-2 w-full py-2.5 px-4 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-white font-semibold text-xs transition"
              >
                <span>Create Account with {preview.invited_email}</span>
              </Link>
            </div>
          ) : !emailMatches ? (
            <div className="space-y-4">
              <div
                className="p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-200 space-y-2"
                role="alert"
              >
                <div className="flex items-center gap-2 font-bold text-red-300">
                  <Lock className="w-4 h-4 shrink-0" />
                  <span>Access Restricted to Invited Email</span>
                </div>
                <p className="leading-relaxed">
                  You are currently signed in as{" "}
                  <span className="font-mono font-semibold text-white">{currentUser.email}</span>, but this
                  invitation was issued exclusively for{" "}
                  <span className="font-mono font-semibold text-white">{preview.invited_email}</span>.
                </p>
              </div>
              <button
                type="button"
                disabled={switchingAccount}
                onClick={handleSignOutAndSwitch}
                className="flex items-center justify-center gap-2 w-full py-2.5 px-4 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 text-white font-semibold text-xs transition"
              >
                {switchingAccount ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <LogOut className="w-4 h-4" />
                )}
                <span>Sign Out &amp; Sign In as {preview.invited_email}</span>
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {acceptError && (
                <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-300 flex items-start gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{acceptError}</span>
                </div>
              )}
              <div className="text-xs text-zinc-400 text-center">
                Signed in as <span className="text-white font-mono">{currentUser.email}</span>
              </div>
              <button
                type="button"
                disabled={accepting}
                onClick={handleAccept}
                className="flex items-center justify-center gap-2 w-full py-3 px-4 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-bold text-sm transition shadow-lg disabled:opacity-50"
              >
                {accepting ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <>
                    <span>Accept Invitation &amp; Join</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function AcceptInvitePage() {
  return (
    <main
      id="main-content"
      tabIndex={-1}
      className="min-h-screen flex items-center justify-center bg-[#0B0B0C] p-6 relative overflow-hidden font-sans selection:bg-[#C6F432] selection:text-[#0B0B0C] focus:outline-none"
    >
      <div className="absolute inset-0 bg-fluted-grid pointer-events-none opacity-40 -z-10" aria-hidden="true" />
      <Suspense fallback={<div className="text-zinc-400 text-sm">Loading invitation...</div>}>
        <AcceptInviteContent />
      </Suspense>
    </main>
  );
}
