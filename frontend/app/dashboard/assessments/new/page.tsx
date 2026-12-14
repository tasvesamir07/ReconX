"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  ShieldCheck,
  Scan,
  AlertCircle,
  ArrowRight,
  Zap,
  Check,
  ShieldAlert,
  Clock,
  Sparkles,
  Layers
} from "lucide-react";
import { apiRequest, ReconXApiError } from "@/lib/api-client";
import { ApprovedAsset, User } from "@/types";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { SkeletonCard } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { useToast } from "@/components/ui/toast";

export default function NewAssessmentPage() {
  const router = useRouter();
  const { toast } = useToast();
  const [user, setUser] = useState<User | null>(null);
  const [assets, setAssets] = useState<ApprovedAsset[]>([]);
  const [selectedAssetId, setSelectedAssetId] = useState<string>("");
  const [targetUrl, setTargetUrl] = useState<string>("");
  const [preset, setPreset] = useState<"normal" | "moderate" | "ultimate">("moderate");
  const [loading, setLoading] = useState(false);
  const [fetchingAssets, setFetchingAssets] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const userData = await apiRequest<{ user: User }>("/auth/me");
        if (userData.user.platform_role === "MODERATOR" || userData.user.platform_role === "SUPER_ADMIN") {
          router.replace("/dashboard");
          return;
        }
        const orgs = await apiRequest<Array<{ id: string; role?: string }>>("/organizations").catch(() => []);
        const activeOrgId = typeof window !== "undefined" ? localStorage.getItem("reconx_active_org_id") : null;
        const activeOrg =
          activeOrgId && activeOrgId !== "solo"
            ? orgs.find((o) => o.id === activeOrgId)
            : orgs.length > 0 && activeOrgId !== "solo"
            ? orgs[0]
            : null;
        if (activeOrg && (activeOrg.role === "OWNER" || activeOrg.role === "ADMIN")) {
          toast({
            title: "Organization Manager Scope",
            description: "Organization Managers manage team members and view organization reports; Security Analysts launch scans.",
            variant: "warning",
          });
          router.replace("/dashboard");
          return;
        }
        setUser(userData.user);
        const assetsData = await apiRequest<ApprovedAsset[]>("/assets");
        setAssets(assetsData);
        if (assetsData.length > 0) {
          setSelectedAssetId(assetsData[0].id);
          const cleanHost = assetsData[0].canonical_host.replace(/^https?:\/\//i, "").replace(/\/+$/, "");
          setTargetUrl(`https://${cleanHost}`);
        }
      } catch (err: any) {
        if (err?.status === 401 || err?.statusCode === 401 || err?.code === "UNAUTHORIZED") {
          router.replace("/login");
          return;
        }
        if (err?.status === 403 || err?.statusCode === 403 || err?.code === "FORBIDDEN") {
          router.replace("/dashboard");
          return;
        }
        console.error("Failed to fetch initial data:", err);
      } finally {
        setFetchingAssets(false);
      }
    }
    loadData();
  }, []);

  const handleAssetSelect = (assetId: string) => {
    setSelectedAssetId(assetId);
    const asset = assets.find((a) => a.id === assetId);
    if (asset) {
      const cleanHost = asset.canonical_host.replace(/^https?:\/\//i, "").replace(/\/+$/, "");
      setTargetUrl(`https://${cleanHost}`);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const scan = await apiRequest("/scans", {
        method: "POST",
        body: JSON.stringify({
          approved_asset_id: selectedAssetId,
          target_url: targetUrl,
          preset,
        }),
      });
      toast({
        title: "Assessment Launched",
        description: `Target verified against policy. Worker dispatched with preset '${preset}'.`,
        variant: "success",
      });
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("reconx_scan_created", { detail: scan }));
      }
      router.push(`/dashboard/assessments/${scan.id}`);
    } catch (err: any) {
      if (err instanceof ReconXApiError) {
        setError(err.message);
      } else {
        setError("Failed to create assessment. Verify target scope and policy limits.");
      }
    } finally {
      setLoading(false);
    }
  };

  const isOversightRole = user?.platform_role === "MODERATOR" || user?.platform_role === "SUPER_ADMIN";

  if (fetchingAssets) {
    return (
      <div className="max-w-4xl mx-auto grid grid-cols-2 gap-4">
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  if (!user || isOversightRole) {
    return null;
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-ink tracking-tight">Launch Security Assessment</h1>
        <p className="text-muted text-sm mt-1">
          Select an authorized domain and scan preset. Actions are strictly validated by the deterministic policy engine.
        </p>
      </div>

      {isOversightRole && (
        <Card className="p-4 border-warning/30 bg-warning/5 flex items-start space-x-3 text-warning text-xs">
          <ShieldAlert className="w-5 h-5 flex-shrink-0 mt-0.5" size={20} />
          <div className="space-y-1">
            <span className="font-semibold text-ink block">Separation of Duties Notice</span>
            <p className="text-muted leading-relaxed">
              You are signed in as a <strong>{user?.platform_role.replace("_", " ")}</strong>. Under ReconX security governance (Section 09), Platform Administrators and Compliance Moderators have oversight, audit, and log-viewing authority only and <strong>cannot launch scans</strong>. To launch assessments, sign in as a <strong>Security Analyst</strong> (e.g. <span className="font-mono text-accent">analyst@reconx.local</span>). You can monitor running scans and live logs from the Dashboard Overview.
            </p>
          </div>
        </Card>
      )}

      {error && (
        <div className="p-4 rounded-xl bg-danger/10 border border-danger/30 flex items-start space-x-3 text-danger text-sm">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" size={20} />
          <span>{error}</span>
        </div>
      )}

      {fetchingAssets ? (
        <div className="grid grid-cols-2 gap-4">
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : assets.length === 0 ? (
        <EmptyState
          icon={ShieldCheck}
          title="No Approved Assets Available"
          description="Before scanning, you must submit an authorization document and obtain Moderator approval for your domains."
          action={
            <Button
              variant="primary"
              size="sm"
              asChild
              className="min-h-[40px] text-xs sm:text-sm font-semibold transition-all duration-200"
            >
              <Link href="/dashboard/authorizations">Submit Authorization Scope</Link>
            </Button>
          }
        />
      ) : (
        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Asset Selection */}
          <Card className="p-6 space-y-4">
            <div className="flex items-center space-x-3">
              <div className="w-9 h-9 rounded-xl bg-accent/10 border border-accent/20 flex items-center justify-center shrink-0">
                <ShieldCheck className="w-5 h-5 text-accent" size={20} />
              </div>
              <h3 className="font-semibold text-ink text-base">1. Select Approved Domain Scope</h3>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {assets.map((asset) => (
                <div
                  key={asset.id}
                  onClick={() => handleAssetSelect(asset.id)}
                  className={`p-4 rounded-xl border cursor-pointer transition-all duration-200 ${
                    selectedAssetId === asset.id
                      ? "border-accent bg-accent/10 shadow-sm"
                      : "border-line bg-canvas hover:border-line-strong"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm font-semibold text-accent">{asset.canonical_host}</span>
                    {selectedAssetId === asset.id && <Check className="w-5 h-5 text-accent" size={20} />}
                  </div>
                  <div className="text-xs text-muted mt-2">
                    Scope: <span className="capitalize text-ink">{asset.scope_type.replace("_", " ")}</span>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          {/* Target URL */}
          <Card className="p-6 space-y-3">
            <div className="flex items-center space-x-3">
              <div className="w-9 h-9 rounded-xl bg-accent/10 border border-accent/20 flex items-center justify-center shrink-0">
                <Scan className="w-5 h-5 text-accent" size={20} />
              </div>
              <h3 className="font-semibold text-ink text-base">2. Specify Target URL</h3>
            </div>
            <p className="text-xs text-muted leading-relaxed">
              Target host must exactly match or reside within the approved scope above.
            </p>
            <input
              type="url"
              required
              value={targetUrl}
              onChange={(e) => setTargetUrl(e.target.value)}
              placeholder="https://example.com"
              className="w-full font-mono text-sm rounded-lg border border-line bg-elevated px-3.5 py-2.5 text-ink placeholder:text-subtle focus:outline-none focus:border-accent"
            />
          </Card>

          {/* Preset Selection */}
          <Card className="p-6 space-y-4 bg-[#121214] border-white/10">
            <div className="flex items-center space-x-3">
              <div className="w-9 h-9 rounded-xl bg-[#C6F432]/10 border border-[#C6F432]/20 flex items-center justify-center shrink-0">
                <Layers className="w-5 h-5 text-[#C6F432]" size={20} />
              </div>
              <h3 className="font-semibold text-white text-base">3. Choose Assessment Preset</h3>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Normal */}
              <div
                onClick={() => setPreset("normal")}
                className={`p-5 rounded-xl border cursor-pointer transition-all duration-200 ${
                  preset === "normal"
                    ? "border-[#C6F432] bg-[#C6F432]/10 shadow-[0_0_15px_rgba(198,244,50,0.12)] ring-1 ring-[#C6F432]"
                    : "border-white/10 bg-[#121214] hover:border-white/20 hover:bg-[#18181B]"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-base text-white">Normal (Basic Recon)</span>
                  <Badge variant="outline" className="font-mono text-[10px] text-zinc-300 border-white/15 bg-white/5">
                    120s · 8 checks
                  </Badge>
                </div>
                <p className="text-xs text-zinc-400 mt-2 leading-relaxed">
                  Version fingerprinting with CVE matching (NVD / OSV), sensitive-file exposure, TLS, CORS, security headers, cookies and email spoofing protection.
                </p>
                <div className="mt-3 text-[11px] font-mono text-zinc-300 bg-white/5 p-2.5 rounded-lg border border-white/10 flex items-center gap-1.5">
                  <Zap className="w-4 h-4 text-[#C6F432] shrink-0" size={16} />
                  <span>Passive-first · Fast (~30s)</span>
                </div>
              </div>

              {/* Moderate */}
              <div
                onClick={() => setPreset("moderate")}
                className={`p-5 rounded-xl border cursor-pointer transition-all duration-200 relative ${
                  preset === "moderate"
                    ? "border-[#C6F432] bg-[#C6F432]/10 shadow-[0_0_15px_rgba(198,244,50,0.12)] ring-1 ring-[#C6F432]"
                    : "border-white/10 bg-[#121214] hover:border-white/20 hover:bg-[#18181B]"
                }`}
              >
                <span className="absolute -top-2.5 right-4 px-2.5 py-0.5 rounded text-[10px] font-bold bg-[#C6F432] text-[#0B0B0C] shadow-[0_0_8px_rgba(198,244,50,0.4)]">
                  Standard Profile
                </span>
                <div className="flex items-center justify-between">
                  <span className="font-bold text-base text-white">Moderate (Standard Pentest)</span>
                  <Badge variant="outline" className="font-mono text-[10px] text-zinc-300 border-white/15 bg-white/5">
                    300s · 17 checks
                  </Badge>
                </div>
                <p className="text-xs text-zinc-400 mt-2 leading-relaxed">
                  Everything in Normal, plus error disclosure, directory listing, admin and API exposure, open redirect, service versions (nmap -sV) and active CVE verification (Nuclei).
                </p>
                <div className="mt-3 text-[11px] font-mono text-emerald-300 bg-emerald-950/40 p-2.5 rounded-lg border border-emerald-500/30 flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" size={16} />
                  <span>Active verification · In-Depth</span>
                </div>
              </div>

              {/* Ultimate */}
              <div
                onClick={() => setPreset("ultimate")}
                className={`p-5 rounded-xl border cursor-pointer transition-all duration-200 relative ${
                  preset === "ultimate"
                    ? "border-purple-500/80 bg-purple-950/30 shadow-[0_0_20px_rgba(168,85,247,0.25)] ring-1 ring-purple-500/50"
                    : "border-white/10 bg-[#121214] hover:border-purple-500/30 hover:bg-[#18181B]"
                }`}
              >
                <span className="absolute -top-2.5 right-4 px-2.5 py-0.5 rounded text-[10px] font-bold bg-purple-600 text-white shadow-[0_0_8px_rgba(168,85,247,0.5)]">
                  God Mode
                </span>
                <div className="flex items-center justify-between">
                  <span className="font-bold text-base text-purple-300">Ultimate (God Mode Pentest)</span>
                  <Badge variant="outline" className="font-mono text-[10px] text-purple-300 border-purple-500/40 bg-purple-950/40">
                    600s · 22 checks
                  </Badge>
                </div>
                <p className="text-xs text-zinc-400 mt-2 leading-relaxed">
                  Everything in Moderate, at full depth: top-1000 port service scan, every safe Nuclei template, deeper JavaScript library analysis, cache poisoning, WebSocket origin, SRI and WHOIS.
                </p>
                <div className="mt-3 text-[11px] font-mono text-purple-300 bg-purple-950/40 p-2.5 rounded-lg border border-purple-500/30 flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4 text-purple-400 shrink-0" size={16} />
                  <span>Full Depth · Still non-destructive</span>
                </div>
              </div>
            </div>
          </Card>

          {/* Launch Button */}
          <Button
            type="submit"
            size="lg"
            loading={loading}
            disabled={isOversightRole}
            className="w-full min-h-[48px] text-sm sm:text-base font-bold shadow-[0_0_20px_rgba(198,244,50,0.35)] bg-[#C6F432] text-[#0B0B0C] hover:bg-[#B5E327] active:bg-[#A4D21C] transition-all duration-200"
          >
            <Scan className="w-5 h-5 mr-2 text-[#0B0B0C]" size={20} />
            <span className="text-[#0B0B0C] font-bold">
              {isOversightRole
                ? "Scans Must Be Initiated by Security Analysts (Oversight Role)"
                : loading
                ? "Validating Target & Initializing Scan..."
                : "Start Authorized Assessment"}
            </span>
          </Button>
        </form>
      )}
    </div>
  );
}
