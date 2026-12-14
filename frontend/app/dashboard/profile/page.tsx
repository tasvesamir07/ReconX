"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  User,
  Shield,
  Mail,
  Building,
  Calendar,
  CheckCircle2,
  Lock,
  Activity,
  Key,
  ShieldCheck,
  FileCheck2,
  Scan,
  Phone,
  FileText,
  Camera,
  Save,
  Sparkles,
} from "lucide-react";
import { apiRequest } from "@/lib/api-client";
import { User as UserType, Organization, Scan as ScanType } from "@/types";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { CountryPhoneInput } from "@/components/ui/phone-input";
import { useToast } from "@/components/ui/toast";

export default function UserProfilePage() {
  const router = useRouter();
  const { toast } = useToast();
  const [user, setUser] = useState<UserType | null>(null);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [scans, setScans] = useState<ScanType[]>([]);
  const [displayName, setDisplayName] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [bio, setBio] = useState("");
  const [updating, setUpdating] = useState(false);
  const [loading, setLoading] = useState(true);

  // Change Password + Email OTP state
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [otpRequested, setOtpRequested] = useState(false);
  const [requestingOtp, setRequestingOtp] = useState(false);
  const [changingPassword, setChangingPassword] = useState(false);

  useEffect(() => {
    async function loadProfile() {
      try {
        const [userData, orgList, scanList] = await Promise.all([
          apiRequest<{ user: UserType }>("/auth/me"),
          apiRequest<Organization[]>("/organizations").catch(() => []),
          apiRequest<ScanType[]>("/scans").catch(() => []),
        ]);
        setUser(userData.user);
        setDisplayName(userData.user.display_name || "");
        setPhoneNumber(userData.user.phone_number || "");
        setBio(userData.user.bio || "");
        setOrgs(orgList);
        setScans(scanList);
      } catch (err: any) {
        if (err?.status === 401 || err?.statusCode === 401) {
          router.replace("/login");
          return;
        }
        console.error("Failed to load profile:", err);
      } finally {
        setLoading(false);
      }
    }
    loadProfile();
  }, [router]);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!displayName.trim() || displayName.trim().length < 2) {
      toast({
        title: "Invalid Name",
        description: "Display name must be at least 2 characters.",
        variant: "error",
      });
      return;
    }

    setUpdating(true);
    try {
      const res = await apiRequest<UserType | { status: string; user: UserType }>("/auth/profile", {
        method: "PUT",
        body: JSON.stringify({
          display_name: displayName.trim(),
          phone_number: phoneNumber.trim() || null,
          bio: bio.trim() || null,
        }),
      });
      setUser((res as any)?.user ?? (res as UserType));
      if (typeof window !== "undefined") {
        window.dispatchEvent(new Event("reconx_profile_updated"));
      }
      toast({
        title: "Profile Saved",
        description: "Your identity details and phone number have been updated.",
        variant: "success",
      });
    } catch (err: any) {
      toast({
        title: "Update Failed",
        description: err?.message || "Could not save profile changes.",
        variant: "error",
      });
    } finally {
      setUpdating(false);
    }
  };

  const handleRequestPasswordOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentPassword || !newPassword || !confirmPassword) {
      toast({
        title: "Missing Fields",
        description: "Enter your current password and both new password fields.",
        variant: "error",
      });
      return;
    }
    if (newPassword.length < 8) {
      toast({
        title: "Weak Password",
        description: "New password must be at least 8 characters.",
        variant: "error",
      });
      return;
    }
    if (newPassword !== confirmPassword) {
      toast({
        title: "Password Mismatch",
        description: "New password and confirmation do not match.",
        variant: "error",
      });
      return;
    }
    setRequestingOtp(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/change-password/request-otp", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setOtpRequested(true);
      toast({
        title: "OTP Sent",
        description: res.message || `Verification OTP sent to ${user?.email}.`,
        variant: "success",
      });
    } catch (err: any) {
      toast({
        title: "Verification Failed",
        description: err?.message || "Could not send password change OTP.",
        variant: "error",
      });
    } finally {
      setRequestingOtp(false);
    }
  };

  const handleConfirmPasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!otpCode.trim() || otpCode.trim().length !== 6) {
      toast({
        title: "Invalid OTP",
        description: "Enter the 6-character OTP sent to your email.",
        variant: "error",
      });
      return;
    }
    setChangingPassword(true);
    try {
      const res = await apiRequest<{ message: string }>("/auth/change-password/confirm", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
          otp: otpCode.trim().toUpperCase(),
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setOtpCode("");
      setOtpRequested(false);
      toast({
        title: "Password Updated",
        description: res.message || "Your password has been changed.",
        variant: "success",
      });
    } catch (err: any) {
      toast({
        title: "Password Change Failed",
        description: err?.message || "Could not verify OTP or update password.",
        variant: "error",
      });
    } finally {
      setChangingPassword(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 max-w-4xl mx-auto">
        <Skeleton className="h-10 w-48 rounded-lg" />
        <Skeleton className="h-64 rounded-2xl" />
        <Skeleton className="h-48 rounded-2xl" />
      </div>
    );
  }

  const initials = displayName
    ? displayName.split(" ").map((n) => n[0]).join("").slice(0, 2).toUpperCase()
    : "RX";

  const roleLabel =
    user?.platform_role === "SUPER_ADMIN"
      ? "Platform Super Admin"
      : user?.platform_role === "MODERATOR"
      ? "Compliance Moderator"
      : "Security Analyst";

  return (
    <div className="space-y-6 max-w-4xl mx-auto animate-fade-in pb-12">
      {/* Title */}
      <div>
        <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
          Operator Profile & Security Identity
        </h1>
        <p className="text-xs sm:text-sm text-zinc-400 mt-1">
          Complete identity credentials, emergency phone contact, platform governance roles, and cryptographic activity footprint.
        </p>
      </div>

      {/* Main Profile Header Card */}
      <div className="rounded-2xl border border-white/10 dark-card p-6 sm:p-8 shadow-2xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6 pb-6 border-b border-white/10">
          <div className="flex items-center space-x-4">
            <div className="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-[#18181B] text-[#C6F432] border border-slate-200 dark:border-white/15 flex items-center justify-center font-bold text-xl shadow-md shrink-0">
              {initials}
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h2 className="text-lg sm:text-xl font-bold text-white">{displayName || user?.display_name}</h2>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#C6F432]/10 text-[#C6F432] border border-[#C6F432]/30 flex items-center space-x-1 font-mono">
                  <CheckCircle2 className="w-[14px] h-[14px] text-[#C6F432] shrink-0" />
                  <span>Active</span>
                </span>
              </div>
              <p className="text-xs sm:text-sm text-zinc-400 font-mono mt-0.5">{user?.email}</p>
              <div className="flex items-center space-x-2 mt-2">
                <span className="px-2 py-0.5 rounded-md text-xs font-mono font-bold bg-white/5 text-zinc-300 border border-white/10 uppercase">
                  {roleLabel}
                </span>
              </div>
            </div>
          </div>

          <div className="sm:text-right text-xs text-zinc-400 font-mono space-y-1">
            <div>
              <span className="text-zinc-500">Account ID: </span>
              <span>{user?.id.slice(0, 12)}...</span>
            </div>
            <div>
              <span className="text-zinc-500">Registered: </span>
              <span>
                {user?.created_at
                  ? new Date(user.created_at).toLocaleDateString("en-US", {
                      month: "short",
                      day: "numeric",
                      year: "numeric",
                    })
                  : "N/A"}
              </span>
            </div>
            <div>
              <span className="text-zinc-500">Email Verification: </span>
              <span className="text-[#C6F432] font-semibold">Verified</span>
            </div>
          </div>
        </div>

        {/* Profile Details Edit Form */}
        <form onSubmit={handleSaveProfile} className="mt-6 space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-zinc-300 mb-1.5">
                Full Name / Display Name
              </label>
              <input
                type="text"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="e.g. Alex Vance"
                className="w-full px-3.5 py-2 text-xs sm:text-sm rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#18181B] focus:border-[#C6F432]/50 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/30 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-zinc-500 transition"
                required
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-300 mb-1.5">
                Direct Phone Number (For Emergency Alerts)
              </label>
              <CountryPhoneInput
                id="profilePhone"
                value={phoneNumber}
                onChange={setPhoneNumber}
                placeholder="+880 1XXX-XXXXXX"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-zinc-300 mb-1.5">
              Professional Bio & Security Focus
            </label>
            <textarea
              rows={3}
              value={bio}
              onChange={(e) => setBio(e.target.value)}
              placeholder="e.g. Lead Penetration Tester specialized in OWASP Top 10, Cloud Infrastructure, and TLS Security Audits."
              className="w-full px-3.5 py-2 text-xs sm:text-sm rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#18181B] focus:border-[#C6F432]/50 focus:outline-none focus:ring-1 focus:ring-[#C6F432]/30 text-slate-900 dark:text-white placeholder:text-slate-400 dark:placeholder:text-zinc-500 transition"
            />
          </div>

          <div className="flex items-center justify-end pt-2">
            <button
              type="submit"
              disabled={updating}
              className="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] text-xs sm:text-sm font-bold transition disabled:opacity-50 shadow-[0_0_15px_rgba(198,244,50,0.25)]"
            >
              <Save className="w-[18px] h-[18px]" size={18} />
              <span>{updating ? "Saving Details..." : "Save Profile Details"}</span>
            </button>
          </div>
        </form>
      </div>

      {/* Change Password with Email OTP Verification */}
      <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white dark:dark-card p-6 shadow-2xl space-y-5">
        <div className="flex items-center justify-between border-b border-slate-200 dark:border-white/10 pb-3">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#C6F432]/15 flex items-center justify-center text-[#C6F432]">
              <Key className="w-[18px] h-[18px]" size={18} />
            </div>
            <div>
              <h3 className="font-bold text-base text-slate-900 dark:text-white">
                Change Password &amp; Email OTP Verification
              </h3>
              <p className="text-xs text-slate-500 dark:text-zinc-400">
                Requires your current password, two matching new passwords, and a 6-character OTP sent to {user?.email}.
              </p>
            </div>
          </div>
        </div>

        <form onSubmit={otpRequested ? handleConfirmPasswordChange : handleRequestPasswordOtp} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 dark:text-zinc-300 flex items-center space-x-1.5">
                <Lock className="w-[16px] h-[16px] text-slate-400 dark:text-zinc-500 shrink-0" />
                <span>Current Password</span>
              </label>
              <input
                type="password"
                required
                value={currentPassword}
                disabled={otpRequested}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder="Enter current password"
                className="w-full px-3.5 py-2.5 text-xs sm:text-sm rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#18181B] focus:border-[#C6F432]/50 focus:outline-none text-slate-900 dark:text-white disabled:opacity-60"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 dark:text-zinc-300 flex items-center space-x-1.5">
                <Lock className="w-[16px] h-[16px] text-slate-400 dark:text-zinc-500 shrink-0" />
                <span>New Password</span>
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={newPassword}
                disabled={otpRequested}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full px-3.5 py-2.5 text-xs sm:text-sm rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#18181B] focus:border-[#C6F432]/50 focus:outline-none text-slate-900 dark:text-white disabled:opacity-60"
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 dark:text-zinc-300 flex items-center space-x-1.5">
                <Lock className="w-[16px] h-[16px] text-slate-400 dark:text-zinc-500 shrink-0" />
                <span>Confirm New Password</span>
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={confirmPassword}
                disabled={otpRequested}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter new password"
                className="w-full px-3.5 py-2.5 text-xs sm:text-sm rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-[#18181B] focus:border-[#C6F432]/50 focus:outline-none text-slate-900 dark:text-white disabled:opacity-60"
              />
            </div>
          </div>

          {otpRequested && (
            <div className="p-4 rounded-xl bg-[#C6F432]/10 border border-[#C6F432]/30 space-y-2">
              <label className="text-xs font-bold text-slate-900 dark:text-[#C6F432] block">
                Enter 6-Character Email OTP
              </label>
              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
                <input
                  type="text"
                  maxLength={6}
                  required
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value.toUpperCase())}
                  placeholder="e.g. 5SABB2"
                  className="sm:w-48 px-3.5 py-2.5 text-sm font-mono font-bold tracking-widest uppercase rounded-xl border border-slate-300 dark:border-white/20 bg-white dark:bg-[#18181B] text-slate-900 dark:text-white focus:border-[#C6F432] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => {
                    setOtpRequested(false);
                    setOtpCode("");
                  }}
                  className="px-3 py-2 rounded-xl border border-slate-300 dark:border-white/15 text-xs font-semibold text-slate-700 dark:text-zinc-300 hover:bg-slate-100 dark:hover:bg-white/10 transition"
                >
                  Edit Passwords
                </button>
              </div>
            </div>
          )}

          <div className="flex items-center justify-end pt-1">
            {!otpRequested ? (
              <button
                type="submit"
                disabled={requestingOtp}
                className="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] text-xs sm:text-sm font-bold transition disabled:opacity-50 shadow-[0_0_15px_rgba(198,244,50,0.25)]"
              >
                <Mail className="w-[18px] h-[18px]" size={18} />
                <span>{requestingOtp ? "Sending OTP..." : "Send Verification OTP"}</span>
              </button>
            ) : (
              <button
                type="submit"
                disabled={changingPassword}
                className="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] text-xs sm:text-sm font-bold transition disabled:opacity-50 shadow-[0_0_15px_rgba(198,244,50,0.25)]"
              >
                <ShieldCheck className="w-[18px] h-[18px]" size={18} />
                <span>{changingPassword ? "Updating Password..." : "Verify OTP & Change Password"}</span>
              </button>
            )}
          </div>
        </form>
      </div>

      {/* Organization Memberships & Mode */}
      <div className="rounded-2xl border border-white/10 dark-card p-6 shadow-2xl space-y-4">
        <div className="flex items-center space-x-2">
          <Building className="w-[20px] h-[20px] text-zinc-300" size={20} />
          <h3 className="font-bold text-base text-white">Workspace & Tenant Affiliations</h3>
        </div>

        {user?.platform_role === "SUPER_ADMIN" ? (
          <div className="p-4 rounded-xl bg-white/5 border border-white/10 text-xs sm:text-sm text-zinc-300 flex items-center justify-between">
            <div>
              <div className="font-semibold text-white">Platform Root Operator</div>
              <div className="text-xs text-zinc-400 mt-0.5">
                Super Admin operates globally without attachment to any single corporate tenant.
              </div>
            </div>
            <span className="px-2.5 py-1 rounded-md text-xs font-mono font-bold bg-[#C6F432] text-[#0B0B0C]">
              Global Oversight
            </span>
          </div>
        ) : orgs.length === 0 ? (
          <div className="p-4 rounded-xl bg-[#C6F432]/10 border border-[#C6F432]/30 text-xs sm:text-sm text-zinc-200 flex items-center justify-between">
            <div>
              <div className="font-semibold text-[#C6F432]">Personal Workspace (Freelancer / Solo Mode)</div>
              <div className="text-xs text-zinc-400 mt-0.5">
                Active in individual practitioner mode. You can execute assessments against approved personal scopes.
              </div>
            </div>
            <span className="px-2.5 py-1 rounded-md text-xs font-mono font-bold bg-[#C6F432] text-[#0B0B0C]">
              Solo Analyst
            </span>
          </div>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-white/5">
            {orgs.map((org) => (
              <div key={org.id} className="py-3 flex items-center justify-between">
                <div>
                  <div className="text-sm font-bold text-white">{org.name}</div>
                  <div className="text-xs font-mono text-zinc-400">Slug: {org.slug}</div>
                </div>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-white/5 text-zinc-300 border border-white/10 uppercase">
                  Role: {org.role || "Member"}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Cryptographic Footprint Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-5 rounded-2xl border border-white/10 dark-card shadow-sm">
          <div className="flex items-center space-x-2 text-zinc-400 text-xs font-semibold">
            <Scan className="w-[18px] h-[18px] text-[#C6F432]" size={18} />
            <span>Assessments Executed</span>
          </div>
          <div className="text-2xl font-bold font-mono text-white mt-3">
            {scans.length}
          </div>
          <div className="text-[11px] text-zinc-500 mt-1">Bound to immutable audit ledger</div>
        </div>

        <div className="p-5 rounded-2xl border border-white/10 dark-card shadow-sm">
          <div className="flex items-center space-x-2 text-zinc-400 text-xs font-semibold">
            <FileCheck2 className="w-[18px] h-[18px] text-cyan-400" size={18} />
            <span>Reports Generated</span>
          </div>
          <div className="text-2xl font-bold font-mono text-white mt-3">
            {scans.filter((s) => s.has_report || s.status === "completed").length}
          </div>
          <div className="text-[11px] text-zinc-500 mt-1">Available for permanent retrieval</div>
        </div>

        <div className="p-5 rounded-2xl border border-white/10 dark-card shadow-sm">
          <div className="flex items-center space-x-2 text-zinc-400 text-xs font-semibold">
            <ShieldCheck className="w-[18px] h-[18px] text-[#C6F432]" size={18} />
            <span>Security Standing</span>
          </div>
          <div className="text-2xl font-bold font-mono text-[#C6F432] mt-3">
            100%
          </div>
          <div className="text-[11px] text-zinc-500 mt-1">Zero policy or SSRF violations</div>
        </div>
      </div>
    </div>
  );
}