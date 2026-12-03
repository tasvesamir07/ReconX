import Link from "next/link";
import { ShieldAlert, ArrowLeft } from "lucide-react";

export default function NotFound() {
  return (
    <div className="min-h-screen flex items-center justify-center px-4 py-16 bg-[#0B0B0C] text-white">
      <div className="max-w-md w-full rounded-2xl border border-white/10 bg-[#121214] p-8 text-center space-y-5 shadow-2xl">
        <div className="w-12 h-12 rounded-xl bg-[#C6F432]/10 border border-[#C6F432]/30 text-[#C6F432] flex items-center justify-center mx-auto">
          <ShieldAlert className="w-6 h-6" aria-hidden="true" />
        </div>
        <div className="space-y-2">
          <div className="text-xs font-mono uppercase tracking-widest text-[#C6F432]">404 · Not Found</div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Resource not in scope</h1>
          <p className="text-sm text-zinc-400 leading-relaxed">
            The requested page or assessment record does not exist or has been moved.
          </p>
        </div>
        <div className="pt-2">
          <Link
            href="/"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-[#C6F432] text-[#0B0B0C] font-semibold text-xs hover:bg-[#B5E327] transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to ReconX</span>
          </Link>
        </div>
      </div>
    </div>
  );
}
