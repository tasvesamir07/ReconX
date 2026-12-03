export default function RootLoading() {
  return (
    <div
      className="min-h-screen bg-[#0B0B0C] flex items-center justify-center p-6"
      role="status"
      aria-label="Loading ReconX"
    >
      <div className="flex flex-col items-center gap-3">
        <div className="w-8 h-8 rounded-full border-2 border-[#C6F432]/20 border-t-[#C6F432] animate-spin" />
        <span className="text-xs font-mono text-zinc-400 tracking-wider uppercase">
          Loading workspace...
        </span>
      </div>
    </div>
  );
}
