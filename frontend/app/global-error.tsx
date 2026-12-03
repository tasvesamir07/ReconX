"use client";

import { useEffect } from "react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("ReconX global error:", error);
  }, [error]);

  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#0B0B0C] text-white flex items-center justify-center p-4 font-sans antialiased">
        <div className="max-w-md w-full rounded-2xl border border-white/10 bg-[#121214] p-8 text-center space-y-5 shadow-2xl">
          <h1 className="text-xl font-bold tracking-tight text-white">Application Error</h1>
          <p className="text-sm text-zinc-400">
            ReconX encountered a critical rendering error. Reload the page to restore your session.
          </p>
          {error.digest && (
            <p className="text-[11px] font-mono text-zinc-500">Digest: {error.digest}</p>
          )}
          <button
            type="button"
            onClick={() => reset()}
            className="px-5 py-2.5 rounded-lg bg-[#C6F432] text-[#0B0B0C] font-semibold text-xs hover:bg-[#B5E327] transition-colors"
          >
            Reload application
          </button>
        </div>
      </body>
    </html>
  );
}
